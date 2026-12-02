"""Real Video-to-Video Masking, Occlusion, Cutout & Optical Transition Engine (Studio v12).

Eliminates raw hard-cut concat theater by implementing six real physics-driven
footage-to-footage transitions extracted from our 45 studied YouTube references:
1. 3-Layer Foreground Occlusion Wipe (`XLMHpphSxJQ`): moving SAM 2.1 / RVM matte reveals Clip B.
2. Cutout Frame-Hold Slide-In (`wkbAl3Y2DnM`) & Bottom-Anchored Pop-Up Overshoot (`AkvzW2O0UeA`).
3. Varo Flash Cutout Strobe (`dHAx3HSVDLA`): blurred white silhouette strobe pulsing onto the cut.
4. Motion-Tile Mirror-Edge Directional Whip (`uSFLQ5bfKps`): `BORDER_REFLECT_101` + velocity blur.
5. Feathered Diagonal / Geometric Mask Wipe (`rK6t1utoWrc` & `ruwVARuOkqA`): smooth bezier mask + counter-zoom.
6. 3-Layer SAM 2.1 / RVM Depth-Sandwich Compositor (`ZcmcHeWWAuI` / `tP8QuxWBliA`): real text behind subject.

All outputs enforce uniform stream parity (`h264 High, yuv420p TV bt709, timescale 15360`)
so FFmpeg concat never hits `yuvj420p` color-range drift or filtergraph resets.
"""
from __future__ import annotations

import math
import pathlib
import subprocess
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
FFMPEG = str(ROOT / "bin" / "ffmpeg.exe")
FFPROBE = str(ROOT / "bin" / "ffprobe.exe")


def _ae_whip_out(u: float) -> float:
    """Strong exponential whip-out curve matching After Effects ~17% influence."""
    x = max(0.0, min(1.0, float(u)))
    return 1.0 - ((1.0 - x) ** 3.8)


def _smooth_s_curve(u: float) -> float:
    """Asymmetric S-curve accelerating cleanly through midpoint 0.5."""
    x = max(0.0, min(1.0, float(u)))
    if x < 0.5:
        return 0.5 * ((2.0 * x) ** 3.0)
    return 1.0 - 0.5 * ((2.0 * (1.0 - x)) ** 3.0)


def _pop_overshoot_scale(u: float, peak: float = 1.06) -> float:
    """Bottom-anchored Pop-Up curve (0.12 -> 1.06 -> 1.00) per Darshan G Bhat (AkvzW2O0UeA)."""
    x = max(0.0, min(1.0, float(u)))
    if x < 0.68:
        k = _ae_whip_out(x / 0.68)
        return 0.12 + (peak - 0.12) * k
    k = (x - 0.68) / 0.32
    return peak - (peak - 1.0) * (1.0 - (1.0 - k) ** 2.0)


def _open_ffmpeg_writer(
    out_mp4: pathlib.Path,
    width: int,
    height: int,
    fps: int,
    *,
    crf: int = 16,
    preset: str = "fast",
) -> subprocess.Popen[bytes]:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        FFMPEG,
        "-y",
        "-v",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{width}x{height}",
        "-r",
        str(fps),
        "-i",
        "-",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        preset,
        "-crf",
        str(crf),
        "-pix_fmt",
        "yuv420p",
        "-color_range",
        "tv",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-video_track_timescale",
        "15360",
        str(out_mp4),
    ]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def _close_ffmpeg_writer(proc: subprocess.Popen[bytes], label: str) -> None:
    if proc.stdin:
        proc.stdin.close()
    err = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"FFmpeg encode failed ({rc}) for {label}: {err}")


def _read_frames_bgr(
    video_path: str | pathlib.Path,
    start_s: float,
    n_frames: int,
    size: tuple[int, int],
    fps: int,
) -> list[np.ndarray]:
    """Decode exact frame count at target size & fps cleanly via FFmpeg pipe."""
    w, h = size
    dur_s = max(0.05, (n_frames + 2) / float(fps))
    cmd = [
        FFMPEG,
        "-v",
        "error",
        "-ss",
        f"{max(0.0, start_s):.4f}",
        "-t",
        f"{dur_s:.4f}",
        "-i",
        str(video_path),
        "-vf",
        f"fps={fps},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1",
        "-frames:v",
        str(n_frames),
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-",
    ]
    raw = subprocess.check_output(cmd)
    frame_bytes = w * h * 3
    frames: list[np.ndarray] = []
    for i in range(0, len(raw) - frame_bytes + 1, frame_bytes):
        frames.append(np.frombuffer(raw[i : i + frame_bytes], dtype=np.uint8).reshape((h, w, 3)).copy())
    if not frames:
        raise RuntimeError(f"Decoded 0 frames from {video_path} at t={start_s:.2f}s")
    while len(frames) < n_frames:
        frames.append(frames[-1].copy())
    return frames[:n_frames]


def _apply_directional_blur(frame: np.ndarray, angle_deg: float, ksize: int) -> np.ndarray:
    k = int(ksize)
    if k < 3:
        return frame
    if k % 2 == 0:
        k += 1
    k = min(k, 51)
    kernel = np.zeros((k, k), dtype=np.float32)
    kernel[k // 2, :] = 1.0
    rot = cv2.getRotationMatrix2D((k / 2.0 - 0.5, k / 2.0 - 0.5), angle_deg, 1.0)
    kernel = cv2.warpAffine(kernel, rot, (k, k))
    s = float(kernel.sum())
    if s > 1e-6:
        kernel /= s
    return cv2.filter2D(frame, -1, kernel, borderType=cv2.BORDER_REFLECT_101)


def _zoom_crop(frame: np.ndarray, scale: float) -> np.ndarray:
    if abs(scale - 1.0) < 1e-4:
        return frame
    h, w = frame.shape[:2]
    if scale > 1.0:
        cw = max(2, int(round(w / scale)))
        ch = max(2, int(round(h / scale)))
        x0 = (w - cw) // 2
        y0 = (h - ch) // 2
        return cv2.resize(frame[y0 : y0 + ch, x0 : x0 + cw], (w, h), interpolation=cv2.INTER_LINEAR)
    nw = max(2, int(round(w * scale)))
    nh = max(2, int(round(h * scale)))
    small = cv2.resize(frame, (nw, nh), interpolation=cv2.INTER_LINEAR)
    pad_x = (w - nw) // 2
    pad_y = (h - nh) // 2
    return cv2.copyMakeBorder(
        small,
        pad_y,
        h - nh - pad_y,
        pad_x,
        w - nw - pad_x,
        cv2.BORDER_REFLECT_101,
    )


def _composite_rgba_on_bgr(bg_bgr: np.ndarray, fg_rgba: np.ndarray, alpha_mult: float = 1.0) -> np.ndarray:
    alpha = (fg_rgba[:, :, 3:4].astype(np.float32) / 255.0) * float(max(0.0, min(1.0, alpha_mult)))
    fg_bgr = fg_rgba[:, :, 2::-1].astype(np.float32)
    out = bg_bgr.astype(np.float32) * (1.0 - alpha) + fg_bgr * alpha
    return np.clip(out, 0, 255).astype(np.uint8)


def normalize_stream_parity(
    in_mp4: str | pathlib.Path,
    out_mp4: str | pathlib.Path,
    *,
    size: tuple[int, int] = (1920, 1080),
    fps: int = 60,
    crf: int = 16,
) -> pathlib.Path:
    """Normalize any act or stage clip into strict yuv420p TV-range bt709 parity for clean concat."""
    out_p = pathlib.Path(out_mp4)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    w, h = size
    vf = (
        f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={w}:{h},fps={fps},setsar=1,scale=out_range=tv:flags=lanczos,format=yuv420p"
    )
    subprocess.run(
        [
            FFMPEG,
            "-y",
            "-v",
            "error",
            "-i",
            str(in_mp4),
            "-vf",
            vf,
            "-color_range",
            "tv",
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            str(crf),
            "-pix_fmt",
            "yuv420p",
            "-video_track_timescale",
            "15360",
            "-an",
            str(out_p),
        ],
        check=True,
    )
    return out_p


def render_directional_whip_blur(
    clip_a: str | pathlib.Path,
    clip_b: str | pathlib.Path,
    out_mp4: str | pathlib.Path,
    *,
    a_start_s: float = 0.0,
    b_start_s: float = 0.0,
    dur_s: float = 0.36,
    direction: str = "left",
    fps: int = 60,
    size: tuple[int, int] = (1920, 1080),
    max_blur_px: int = 31,
) -> dict[str, Any]:
    """Motion-Tile Mirror-Edge Seamless Whip Pan (`uSFLQ5bfKps`) with velocity motion blur."""
    w, h = size
    n_fr = max(6, int(round(dur_s * fps)))
    frames_a = _read_frames_bgr(clip_a, a_start_s, n_fr, size, fps)
    frames_b = _read_frames_bgr(clip_b, b_start_s, n_fr, size, fps)

    dir_map = {"left": (-1, 0, 0.0), "right": (1, 0, 0.0), "up": (0, -1, 90.0), "down": (0, 1, 90.0)}
    dx_sign, dy_sign, blur_angle = dir_map.get(direction.lower(), (-1, 0, 0.0))

    out_p = pathlib.Path(out_mp4)
    proc = _open_ffmpeg_writer(out_p, w, h, fps)
    try:
        for i in range(n_fr):
            u = i / float(max(1, n_fr - 1))
            s = _smooth_s_curve(u)
            s_prev = _smooth_s_curve(max(0.0, u - 1.0 / max(1, n_fr - 1)))
            vel = min(1.0, abs(s - s_prev) * n_fr * 0.42)
            blur_k = int(round(vel * max_blur_px))

            # Tile Clip A and Clip B edge-to-edge along motion axis with reflected edges
            if dx_sign != 0:
                shift_px = int(round(s * w)) * dx_sign
                if dx_sign < 0:
                    strip = np.concatenate([frames_a[i], frames_b[i]], axis=1)
                    x0 = min(w, max(0, -shift_px))
                    canvas = strip[:, x0 : x0 + w]
                else:
                    strip = np.concatenate([frames_b[i], frames_a[i]], axis=1)
                    x0 = min(w, max(0, w - shift_px))
                    canvas = strip[:, x0 : x0 + w]
            else:
                shift_px = int(round(s * h)) * dy_sign
                if dy_sign < 0:
                    strip = np.concatenate([frames_a[i], frames_b[i]], axis=0)
                    y0 = min(h, max(0, -shift_px))
                    canvas = strip[y0 : y0 + h, :]
                else:
                    strip = np.concatenate([frames_b[i], frames_a[i]], axis=0)
                    y0 = min(h, max(0, h - shift_px))
                    canvas = strip[y0 : y0 + h, :]

            if blur_k >= 3:
                canvas = _apply_directional_blur(canvas, blur_angle, blur_k)
            assert proc.stdin is not None
            proc.stdin.write(canvas.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "directional_whip_blur")
    return {"transition": "whip_blur", "direction": direction, "frames": n_fr, "out_mp4": str(out_p)}


def render_angled_mask_wipe(
    clip_a: str | pathlib.Path,
    clip_b: str | pathlib.Path,
    out_mp4: str | pathlib.Path,
    *,
    a_start_s: float = 0.0,
    b_start_s: float = 0.0,
    dur_s: float = 0.45,
    angle_deg: float = 22.0,
    feather_px: float = 28.0,
    counter_zoom: float = 0.05,
    fps: int = 60,
    size: tuple[int, int] = (1920, 1080),
) -> dict[str, Any]:
    """Feathered diagonal mask reveal (`rK6t1utoWrc` & `ruwVARuOkqA`) with counter-zoom continuity."""
    w, h = size
    n_fr = max(6, int(round(dur_s * fps)))
    frames_a = _read_frames_bgr(clip_a, a_start_s, n_fr, size, fps)
    frames_b = _read_frames_bgr(clip_b, b_start_s, n_fr, size, fps)

    rad = math.radians(angle_deg)
    xs = np.linspace(0.0, float(w), w, dtype=np.float32)
    ys = np.linspace(0.0, float(h), h, dtype=np.float32)
    proj = xs[None, :] * math.cos(rad) + ys[:, None] * math.sin(rad)
    p_min, p_max = float(proj.min()), float(proj.max())
    span = max(1.0, p_max - p_min)
    feath = max(4.0, float(feather_px))

    out_p = pathlib.Path(out_mp4)
    proc = _open_ffmpeg_writer(out_p, w, h, fps)
    try:
        for i in range(n_fr):
            u = i / float(max(1, n_fr - 1))
            prog = _smooth_s_curve(u)
            edge = p_min - feath + prog * (span + 2.0 * feath)
            mask = np.clip((edge - proj) / feath, 0.0, 1.0)[:, :, None]

            fa = _zoom_crop(frames_a[i], 1.0 + counter_zoom * prog)
            fb = _zoom_crop(frames_b[i], 1.0 + counter_zoom * (1.0 - prog))
            blended = (fa.astype(np.float32) * (1.0 - mask) + fb.astype(np.float32) * mask).astype(np.uint8)
            assert proc.stdin is not None
            proc.stdin.write(blended.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "angled_mask_wipe")
    return {"transition": "angled_mask", "angle_deg": angle_deg, "frames": n_fr, "out_mp4": str(out_p)}


def render_occlusion_wipe(
    clip_a: str | pathlib.Path,
    clip_b: str | pathlib.Path,
    matte_clip: str | pathlib.Path,
    out_mp4: str | pathlib.Path,
    *,
    a_start_s: float = 0.0,
    b_start_s: float = 0.0,
    matte_start_s: float = 0.0,
    dur_s: float = 0.50,
    sweep_direction: str = "left_to_right",
    fps: int = 60,
    size: tuple[int, int] = (1920, 1080),
) -> dict[str, Any]:
    """3-Layer Foreground Occlusion Wipe (`XLMHpphSxJQ`) revealing Clip B behind a moving matte."""
    w, h = size
    n_fr = max(6, int(round(dur_s * fps)))
    frames_a = _read_frames_bgr(clip_a, a_start_s, n_fr, size, fps)
    frames_b = _read_frames_bgr(clip_b, b_start_s, n_fr, size, fps)
    frames_m = _read_frames_bgr(matte_clip, matte_start_s, n_fr, size, fps)

    xs = np.arange(w, dtype=np.float32)[None, :]
    out_p = pathlib.Path(out_mp4)
    proc = _open_ffmpeg_writer(out_p, w, h, fps)
    try:
        for i in range(n_fr):
            u = i / float(max(1, n_fr - 1))
            prog = _smooth_s_curve(u)
            m_gray = frames_m[i][:, :, 0].astype(np.float32) / 255.0
            # Locate trailing edge of foreground matte or sweep cleanly with matte priority
            cols = np.where(m_gray.mean(axis=0) > 0.06)[0]
            if len(cols) >= 4:
                edge_x = float(cols.min()) if sweep_direction == "left_to_right" else float(cols.max())
            else:
                edge_x = prog * w if sweep_direction == "left_to_right" else (1.0 - prog) * w

            if sweep_direction == "left_to_right":
                reveal = np.clip((edge_x - xs) / 16.0, 0.0, 1.0)
            else:
                reveal = np.clip((xs - edge_x) / 16.0, 0.0, 1.0)

            # Layer 1 (Clip B) revealed behind trailing edge, Layer 2 (Clip A) ahead, Layer 3 foreground occluder on top
            bg = frames_a[i].astype(np.float32) * (1.0 - reveal[:, :, None]) + frames_b[i].astype(np.float32) * reveal[:, :, None]
            fg_alpha = m_gray[:, :, None]
            comp = bg * (1.0 - fg_alpha) + frames_a[i].astype(np.float32) * fg_alpha
            assert proc.stdin is not None
            proc.stdin.write(np.clip(comp, 0, 255).astype(np.uint8).tobytes())
    finally:
        _close_ffmpeg_writer(proc, "occlusion_wipe")
    return {"transition": "occlusion_wipe", "frames": n_fr, "out_mp4": str(out_p)}


def render_cutout_slide_in(
    clip_a: str | pathlib.Path,
    clip_b: str | pathlib.Path,
    cutout_rgba_path: str | pathlib.Path,
    out_mp4: str | pathlib.Path,
    *,
    a_start_s: float = 0.0,
    b_start_s: float = 0.0,
    dur_s: float = 0.45,
    mode: str = "slide_in",
    direction: str = "right",
    fps: int = 60,
    size: tuple[int, int] = (1920, 1080),
) -> dict[str, Any]:
    """Cutout Frame-Hold Slide-In (`wkbAl3Y2DnM`) or Pop-Up Anchor Overshoot (`AkvzW2O0UeA`)."""
    w, h = size
    n_fr = max(6, int(round(dur_s * fps)))
    frames_a = _read_frames_bgr(clip_a, a_start_s, n_fr, size, fps)
    frames_b = _read_frames_bgr(clip_b, b_start_s, n_fr, size, fps)

    cut_pil = Image.open(cutout_rgba_path).convert("RGBA").resize((w, h), Image.Resampling.LANCZOS)
    cut_rgba = np.asarray(cut_pil, dtype=np.uint8)
    ys, xs = np.where(cut_rgba[:, :, 3] > 20)
    ax = float((xs.min() + xs.max()) * 0.5) if len(xs) else w * 0.5
    ay = float(ys.max()) if len(ys) else float(h)

    snap_frame = max(2, int(round(n_fr * 0.78)))
    out_p = pathlib.Path(out_mp4)
    proc = _open_ffmpeg_writer(out_p, w, h, fps)
    try:
        for i in range(n_fr):
            if i >= snap_frame:
                canvas = frames_b[i]
            else:
                u = i / float(max(1, snap_frame - 1))
                base = frames_a[i]
                if mode == "popup_overshoot":
                    sc = _pop_overshoot_scale(u, peak=1.06)
                    mat = np.array(
                        [[sc, 0.0, ax * (1.0 - sc)], [0.0, sc, ay * (1.0 - sc)]],
                        dtype=np.float32,
                    )
                    warped = cv2.warpAffine(cut_rgba, mat, (w, h), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
                    canvas = _composite_rgba_on_bgr(base, warped)
                else:
                    ease = _ae_whip_out(u)
                    dx = (1.0 - ease) * (w if direction == "right" else -w)
                    mat = np.array([[1.0, 0.0, dx], [0.0, 1.0, 0.0]], dtype=np.float32)
                    warped = cv2.warpAffine(cut_rgba, mat, (w, h), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
                    canvas = _composite_rgba_on_bgr(base, warped)
            assert proc.stdin is not None
            proc.stdin.write(canvas.tobytes())
    finally:
        _close_ffmpeg_writer(proc, f"cutout_{mode}")
    return {"transition": f"cutout_{mode}", "frames": n_fr, "snap_frame": snap_frame, "out_mp4": str(out_p)}


def render_flash_cutout_strobe(
    clip_a: str | pathlib.Path,
    clip_b: str | pathlib.Path,
    cutout_rgba_path: str | pathlib.Path,
    out_mp4: str | pathlib.Path,
    *,
    a_start_s: float = 0.0,
    b_start_s: float = 0.0,
    dur_s: float = 0.42,
    fps: int = 60,
    size: tuple[int, int] = (1920, 1080),
) -> dict[str, Any]:
    """Varo Flash Cutout Strobe (`dHAx3HSVDLA`) with rhythmic blurred white silhouette pulses."""
    w, h = size
    n_fr = max(6, int(round(dur_s * fps)))
    frames_a = _read_frames_bgr(clip_a, a_start_s, n_fr, size, fps)
    frames_b = _read_frames_bgr(clip_b, b_start_s, n_fr, size, fps)

    cut_pil = Image.open(cutout_rgba_path).convert("RGBA").resize((w, h), Image.Resampling.LANCZOS)
    alpha = cut_pil.split()[-1]
    white_sil = Image.new("RGBA", (w, h), (255, 255, 255, 0))
    white_sil.putalpha(alpha)
    white_sil = white_sil.filter(ImageFilter.GaussianBlur(radius=6.0))
    sil_rgba = np.asarray(white_sil, dtype=np.uint8)

    cut_idx = max(3, int(round(n_fr * 0.72)))
    out_p = pathlib.Path(out_mp4)
    proc = _open_ffmpeg_writer(out_p, w, h, fps)
    try:
        for i in range(n_fr):
            u = i / float(max(1, n_fr - 1))
            if i < cut_idx:
                pulse = 0.5 + 0.5 * math.sin(u * math.pi * 6.0)
                base = _zoom_crop(frames_a[i], 1.0 + 0.04 * (i / float(cut_idx)))
                canvas = _composite_rgba_on_bgr(base, sil_rgba, alpha_mult=0.88 * pulse)
            else:
                decay = 1.0 - (i - cut_idx) / float(max(1, n_fr - cut_idx))
                base = _zoom_crop(frames_b[i], 1.0 + 0.04 * decay)
                canvas = _composite_rgba_on_bgr(base, sil_rgba, alpha_mult=0.45 * decay)
            assert proc.stdin is not None
            proc.stdin.write(canvas.tobytes())
    finally:
        _close_ffmpeg_writer(proc, "flash_cutout_strobe")
    return {"transition": "flash_cutout", "frames": n_fr, "cut_frame": cut_idx, "out_mp4": str(out_p)}


def render_depth_text_sandwich(
    base_clip: str | pathlib.Path,
    matte_clip: str | pathlib.Path,
    text_overlay_rgba: str | pathlib.Path,
    out_mp4: str | pathlib.Path,
    *,
    dur_s: float,
    base_start_s: float = 0.0,
    matte_start_s: float = 0.0,
    fps: int = 60,
    size: tuple[int, int] = (1920, 1080),
) -> dict[str, Any]:
    """Composite real 3-layer SAM 2.1 / RVM Depth Sandwich: [Base Footage] -> [Text] -> [Foreground Matte]."""
    w, h = size
    out_p = pathlib.Path(out_mp4)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    ov_p = pathlib.Path(text_overlay_rgba)
    is_img = ov_p.suffix.lower() in {".png", ".webp"}
    ov_args = ["-loop", "1", "-t", f"{dur_s:.4f}", "-i", str(ov_p)] if is_img else ["-i", str(ov_p)]

    filt = (
        f"[0:v]fps={fps},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,format=rgba[bg];"
        f"[1:v]fps={fps},scale={w}:{h}:flags=lanczos,setsar=1,format=gray[m];"
        f"[2:v]fps={fps},scale={w}:{h}:flags=lanczos,setsar=1,format=rgba[txt];"
        f"[bg][txt]overlay=0:0:shortest=1:format=auto[bg_txt];"
        f"[bg][m]alphamerge[fg];"
        f"[bg_txt][fg]overlay=0:0:shortest=1:format=auto,scale=out_range=tv:flags=lanczos,format=yuv420p[vout]"
    )
    subprocess.run(
        [
            FFMPEG,
            "-y",
            "-v",
            "error",
            "-ss",
            f"{max(0.0, base_start_s):.4f}",
            "-t",
            f"{dur_s:.4f}",
            "-i",
            str(base_clip),
            "-ss",
            f"{max(0.0, matte_start_s):.4f}",
            "-t",
            f"{dur_s:.4f}",
            "-i",
            str(matte_clip),
            *ov_args,
            "-filter_complex",
            filt,
            "-map",
            "[vout]",
            "-t",
            f"{dur_s:.4f}",
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "16",
            "-pix_fmt",
            "yuv420p",
            "-color_range",
            "tv",
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-video_track_timescale",
            "15360",
            str(out_p),
        ],
        check=True,
    )
    return {"transition": "depth_sandwich", "dur_s": round(dur_s, 3), "out_mp4": str(out_p)}


def _probe_stream_frames_and_dur(mp4_path: str | pathlib.Path) -> tuple[int, float]:
    import json

    res = subprocess.run(
        [
            FFPROBE, "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=nb_frames,r_frame_rate",
            "-show_entries", "format=duration",
            "-of", "json", str(mp4_path),
        ],
        capture_output=True, text=True, check=True,
    )
    data = json.loads(res.stdout or "{}")
    st = (data.get("streams") or [{}])[0]
    fmt = data.get("format") or {}
    dur = float(fmt.get("duration", 0.0) or 0.0)
    nb = st.get("nb_frames")
    if nb is not None and str(nb).isdigit():
        return int(nb), dur
    r_str = str(st.get("r_frame_rate", "30/1"))
    if "/" in r_str:
        n, d = r_str.split("/", 1)
        fps = float(num_val := float(n)) / max(1.0, float(d))
        del num_val
    else:
        fps = float(r_str)
    return int(round(dur * fps)), dur


def assemble_timeline_with_transitions(
    segments: list[dict[str, Any]],
    transitions: list[dict[str, Any]],
    out_mp4: str | pathlib.Path,
    *,
    size: tuple[int, int] = (1920, 1080),
    fps: int = 30,
    work_dir: str | pathlib.Path | None = None,
) -> dict[str, Any]:
    """Assemble pre-rendered clips with real video transitions and exact 0ms A/V frame conservation.

    For every boundary `i -> i+1` using a transition of `tr_frames` frames:
    - Trims `head_cut = tr_frames // 2` frames from end of segment `i`.
    - Trims `tail_cut = tr_frames - head_cut` frames from start of segment `i+1`.
    Because `(frames_i - head_cut) + tr_frames + (frames_{i+1} - tail_cut) == frames_i + frames_{i+1}`,
    the assembled video duration matches the timeline audio track to the exact frame.
    """
    import shutil
    import tempfile

    if not segments:
        raise ValueError("assemble_timeline_with_transitions requires >= 1 segment.")

    out_p = pathlib.Path(out_mp4)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    own_tmp = work_dir is None
    tmp_root = pathlib.Path(work_dir) if work_dir else pathlib.Path(
        tempfile.mkdtemp(dir=str(out_p.parent), prefix="_tr_asm_")
    )
    tmp_root.mkdir(parents=True, exist_ok=True)

    try:
        # 1. Normalize all input segments onto identical yuv420p TV bt709 timescale parity
        norm_segs: list[dict[str, Any]] = []
        for idx, seg in enumerate(segments):
            np_path = tmp_root / f"seg_{idx:03d}.mp4"
            normalize_stream_parity(seg["mp4"], np_path, size=size, fps=fps)
            nf, dur = _probe_stream_frames_and_dur(np_path)
            if seg.get("dur_s") is not None:
                expected_f = max(2, int(round(float(seg["dur_s"]) * fps)))
            else:
                expected_f = nf
            norm_segs.append({
                "path": np_path,
                "frames": min(nf, expected_f) if expected_f < nf else nf,
                "dur_s": dur,
            })

        total_expected = sum(s["frames"] for s in norm_segs)
        tr_by_boundary: dict[int, dict[str, Any]] = {
            int(tr["after_index"]): tr
            for tr in transitions
            if 0 <= int(tr.get("after_index", -1)) < len(norm_segs) - 1
        }

        head_trim = [0] * len(norm_segs)  # frames trimmed from start of seg[i]
        tail_trim = [0] * len(norm_segs)  # frames trimmed from end of seg[i]
        rendered_tr: dict[int, pathlib.Path] = {}

        for b_idx, tr in sorted(tr_by_boundary.items()):
            eng_name = str(tr.get("engine", "hard_cut")).strip().lower()
            if eng_name in ("", "hard_cut", "none"):
                continue
            seg_a = norm_segs[b_idx]
            seg_b = norm_segs[b_idx + 1]
            req_frames = max(6, int(round(float(tr.get("dur_s", 0.36)) * fps)))
            max_allow_a = max(2, int(seg_a["frames"] * 0.45))
            max_allow_b = max(2, int(seg_b["frames"] * 0.45))
            # Ensure head_cut + tail_cut fit strictly inside each neighboring segment
            half_cap = min(max_allow_a, max_allow_b) * 2
            tr_frames = min(req_frames, half_cap)
            if tr_frames < 4:
                continue
            head_cut = tr_frames // 2
            tail_cut = tr_frames - head_cut
            tail_trim[b_idx] = head_cut
            head_trim[b_idx + 1] = tail_cut

            tr_dur_real = tr_frames / float(fps)
            a_start_s = max(0.0, (seg_a["frames"] - head_cut) / float(fps))
            b_start_s = 0.0
            tr_out = tmp_root / f"tr_{b_idx:03d}.mp4"

            if eng_name == "angled_mask":
                render_angled_mask_wipe(
                    seg_a["path"], seg_b["path"], tr_out,
                    a_start_s=a_start_s, b_start_s=b_start_s,
                    dur_s=tr_dur_real,
                    angle_deg=float(tr.get("angle_deg", 22.0)),
                    feather_px=float(tr.get("feather_px", 28.0)),
                    fps=fps, size=size,
                )
            elif eng_name == "occlusion_wipe" and tr.get("matte_clip"):
                render_occlusion_wipe(
                    seg_a["path"], seg_b["path"], tr["matte_clip"], tr_out,
                    a_start_s=a_start_s, b_start_s=b_start_s,
                    dur_s=tr_dur_real,
                    sweep_direction=str(tr.get("direction", "left_to_right")),
                    fps=fps, size=size,
                )
            elif eng_name in ("cutout_slide", "popup_overshoot") and tr.get("cutout_rgba_path"):
                render_cutout_slide_in(
                    seg_a["path"], seg_b["path"], tr["cutout_rgba_path"], tr_out,
                    a_start_s=a_start_s, b_start_s=b_start_s,
                    dur_s=tr_dur_real,
                    mode="popup_overshoot" if eng_name == "popup_overshoot" else "slide_in",
                    direction=str(tr.get("direction", "right")),
                    fps=fps, size=size,
                )
            elif eng_name == "flash_cutout" and tr.get("cutout_rgba_path"):
                render_flash_cutout_strobe(
                    seg_a["path"], seg_b["path"], tr["cutout_rgba_path"], tr_out,
                    a_start_s=a_start_s, b_start_s=b_start_s,
                    dur_s=tr_dur_real, fps=fps, size=size,
                )
            elif eng_name in ("slide_ramp", "barrel_roll"):
                import slide_ramp_engine
                slide_ramp_engine.render_slide_ramp_transition(
                    seg_a["path"], seg_b["path"], tr_out,
                    a_start_s=a_start_s, b_start_s=b_start_s,
                    dur_s=tr_dur_real,
                    direction=str(tr.get("direction", "left")),
                    mode="barrel_roll" if eng_name == "barrel_roll" else "whip_slide",
                    fps=fps, size=size,
                )
            elif eng_name == "dissolve":
                # Smooth linear cross-dissolve preserving exact frame count
                n_fr = tr_frames
                fa = _read_frames_bgr(seg_a["path"], a_start_s, n_fr, size, fps)
                fb = _read_frames_bgr(seg_b["path"], b_start_s, n_fr, size, fps)
                proc = _open_ffmpeg_writer(tr_out, size[0], size[1], fps)
                try:
                    for k in range(n_fr):
                        u = k / float(max(1, n_fr - 1))
                        bl = cv2.addWeighted(fa[k], 1.0 - u, fb[k], u, 0.0)
                        assert proc.stdin is not None
                        proc.stdin.write(bl.tobytes())
                finally:
                    _close_ffmpeg_writer(proc, "dissolve_transition")
            else:
                # Default high-craft physics fallback: Motion-Tile Whip Blur
                render_directional_whip_blur(
                    seg_a["path"], seg_b["path"], tr_out,
                    a_start_s=a_start_s, b_start_s=b_start_s,
                    dur_s=tr_dur_real,
                    direction=str(tr.get("direction", "left")),
                    fps=fps, size=size,
                )
            rendered_tr[b_idx] = tr_out

        # 2. Trim bodies and concat in strict chronological order
        concat_parts: list[pathlib.Path] = []
        w, h = size
        for i, seg in enumerate(norm_segs):
            start_f = head_trim[i]
            end_f = max(start_f, seg["frames"] - tail_trim[i])
            if end_f > start_f:
                body_p = tmp_root / f"body_{i:03d}.mp4"
                vf = (
                    f"trim=start_frame={start_f}:end_frame={end_f},"
                    f"setpts=PTS-STARTPTS,scale=out_range=tv,format=yuv420p"
                )
                subprocess.run(
                    [
                        FFMPEG, "-y", "-v", "error", "-i", str(seg["path"]),
                        "-vf", vf,
                        "-color_range", "tv", "-colorspace", "bt709",
                        "-color_primaries", "bt709", "-color_trc", "bt709",
                        "-c:v", "libx264", "-preset", "fast", "-crf", "16",
                        "-pix_fmt", "yuv420p", "-video_track_timescale", "15360",
                        "-an", str(body_p),
                    ],
                    check=True,
                )
                concat_parts.append(body_p)
            if i in rendered_tr:
                concat_parts.append(rendered_tr[i])

        list_txt = tmp_root / "concat_list.txt"
        list_txt.write_text(
            "\n".join(f"file '{str(p.resolve()).replace(chr(39), '')}'" for p in concat_parts),
            encoding="utf-8",
        )
        subprocess.run(
            [
                FFMPEG, "-y", "-v", "error",
                "-f", "concat", "-safe", "0", "-i", str(list_txt),
                "-c", "copy", str(out_p),
            ],
            check=True,
        )
        actual_frames, actual_dur = _probe_stream_frames_and_dur(out_p)
        return {
            "out_mp4": str(out_p),
            "expected_frames": total_expected,
            "actual_frames": actual_frames,
            "drift_frames": abs(actual_frames - total_expected),
            "duration_s": round(actual_dur, 4),
            "transitions_rendered": len(rendered_tr),
        }
    finally:
        if own_tmp:
            shutil.rmtree(tmp_root, ignore_errors=True)
