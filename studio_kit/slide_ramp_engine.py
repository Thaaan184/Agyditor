"""Gaku Lange Slide Transition, Creative S-Curve Speed Ramp & Footage Manipulation Engine.

Derived from empirical breakdown of kmnYxvGxLVE ("Slide Transition TUTORIAL - How to SPEED RAMP Creatively")
and engineered for real-world client/creator footage that was NOT shot on a 60fps gimbal:

1. S-Curve Speed Ramp (100% -> 1000-1500% over 5-6 frames at 30fps) with automatic motion-direction check.
2. Free local RSMB replacement using OpenCV DISOpticalFlow per-pixel vector-guided motion blur.
3. Synthetic Digital Whip-Slide (112-120% overscan + BORDER_REFLECT_101 mirror edges + subtle chroma split).
4. Full-Window 2.5D Parallax Masking (default) via pooled rembg session + Telea background inpainting,
   sliding foreground 1.55x faster than background to manufacture real spatial depth on static footage.
5. Foreground Occlusion Matte Wipe for clashing motion directions where whip-slide alone would jar.
"""
from __future__ import annotations

import math
import pathlib
import subprocess
from typing import Any

import cv2
import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
FFMPEG = str(ROOT / "bin" / "ffmpeg.exe")
VALID_MODES = ("full_parallax", "seam_parallax", "whip_only", "native_ramp", "occlusion_wipe")


def _clamp01(x: float) -> float:
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def _scurve(u: float) -> float:
    """Smooth quintic S-curve (zero 1st and 2nd derivatives at endpoints)."""
    x = _clamp01(u)
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def build_scurve_speed_profile(
    num_frames: int,
    *,
    ramp_frames: int = 6,
    peak_speed: float = 12.0,
    ramp_side: str = "both",
) -> list[dict[str, float]]:
    """Build per-output-frame speed multiplier & normalized velocity profile.

    Matches Gaku Lange's 5-6 frame S-curve ramp (100% -> 1000-1500% at 30fps)
    on clip exit ('out'), entry ('in'), or both ('both').
    """
    n = max(1, int(num_frames))
    rf = max(2, min(n // 2 if ramp_side == "both" else n, int(ramp_frames)))
    pk = max(1.0, float(peak_speed))
    rows: list[dict[str, float]] = []

    for i in range(n):
        vel_in = 0.0
        vel_out = 0.0
        if ramp_side in ("in", "both") and i < rf:
            # Enter fast at frame 0 -> decelerate smoothly to 1.0x by frame rf
            vel_in = 1.0 - _scurve(i / max(1, rf))
        if ramp_side in ("out", "both") and i >= n - rf:
            # Accelerate smoothly from 1.0x -> peak right at the final frame n-1
            u = (i - (n - rf)) / max(1, rf - 1)
            vel_out = _scurve(u)
        norm_v = max(vel_in, vel_out)
        spd = 1.0 + (pk - 1.0) * norm_v
        rows.append({
            "frame": float(i),
            "speed_mult": round(spd, 4),
            "norm_vel": round(norm_v, 4),
            "vel_in": round(vel_in, 4),
            "vel_out": round(vel_out, 4),
        })
    return rows


def map_scurve_source_indices(
    src_frame_count: int,
    out_frames: int,
    *,
    ramp_frames: int = 6,
    peak_speed: float = 12.0,
    ramp_side: str = "both",
    reverse_tail: bool = False,
) -> list[dict[str, float]]:
    """Integrate the S-curve speed profile into exact source frame indices [0..src_frame_count-1]."""
    profile = build_scurve_speed_profile(
        out_frames, ramp_frames=ramp_frames, peak_speed=peak_speed, ramp_side=ramp_side
    )
    speeds = np.array([r["speed_mult"] for r in profile], dtype=np.float64)
    cum = np.cumsum(speeds)
    cum = cum - cum[0]
    total_span = max(1e-6, float(cum[-1]))
    max_idx = max(0, int(src_frame_count) - 1)

    mapped: list[dict[str, float]] = []
    for i, row in enumerate(profile):
        frac = float(cum[i] / total_span) if out_frames > 1 else 0.0
        src_idx = frac * max_idx
        if reverse_tail and row["vel_out"] > 0.05:
            # Ping-pong reverse on the outgoing whip tail when source motion opposes target direction
            src_idx = max(0.0, max_idx - (src_idx - (max_idx * 0.72)))
        mapped.append({
            **row,
            "src_frame": round(max(0.0, min(float(max_idx), src_idx)), 3),
        })
    return mapped


def estimate_dominant_motion_vector(frames_bgr: list[np.ndarray]) -> dict[str, Any]:
    """Measure median camera/scene optical flow across sample frames to detect static vs moving footage."""
    if len(frames_bgr) < 2:
        return {"dx_px": 0.0, "dy_px": 0.0, "speed_px": 0.0, "motion_class": "static", "direction": "none"}

    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST)
    step = max(1, len(frames_bgr) // 8)
    dxs: list[float] = []
    dys: list[float] = []

    def _to_small_gray(img: np.ndarray) -> np.ndarray:
        h, w = img.shape[:2]
        scale = 320.0 / max(1, w)
        small = cv2.resize(img, (320, max(64, int(round(h * scale)))), interpolation=cv2.INTER_AREA)
        return cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)

    for idx in range(0, len(frames_bgr) - step, step):
        g0 = _to_small_gray(frames_bgr[idx])
        g1 = _to_small_gray(frames_bgr[idx + step])
        flow = dis.calc(g0, g1, None)
        dxs.append(float(np.median(flow[:, :, 0])) / step)
        dys.append(float(np.median(flow[:, :, 1])) / step)

    dx = float(np.median(dxs)) if dxs else 0.0
    dy = float(np.median(dys)) if dys else 0.0
    mag = math.hypot(dx, dy)

    if mag < 0.85:
        mclass, mdir = "static", "none"
    elif abs(dx) >= abs(dy) * 1.25:
        mclass = "horizontal_pan"
        # Pixel flow left means camera panned right
        mdir = "right" if dx < 0 else "left"
    else:
        mclass = "vertical_or_mixed"
        mdir = "down" if dy < 0 else "up"

    return {
        "dx_px": round(dx, 3),
        "dy_px": round(dy, 3),
        "speed_px": round(mag, 3),
        "motion_class": mclass,
        "direction": mdir,
    }


def apply_optical_flow_rsmb(
    prev_bgr: np.ndarray,
    curr_bgr: np.ndarray,
    *,
    strength: float = 1.0,
    num_samples: int = 9,
    work_width: int = 480,
) -> np.ndarray:
    """Free local RSMB replacement using OpenCV DISOpticalFlow per-pixel directional blur.

    Integrates pixel colors along each pixel's measured optical-flow motion vector so
    fast-moving areas streak smoothly along their real trajectory while static areas stay crisp.
    """
    if strength <= 0.02 or num_samples < 3:
        return curr_bgr.copy()

    h, w = curr_bgr.shape[:2]
    scale = min(1.0, float(work_width) / max(1, w))
    sw = max(64, int(round(w * scale)))
    sh = max(64, int(round(h * scale)))

    g0 = cv2.cvtColor(cv2.resize(prev_bgr, (sw, sh), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    g1 = cv2.cvtColor(cv2.resize(curr_bgr, (sw, sh), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)

    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    flow_small = dis.calc(g0, g1, None)
    # Upsample flow to full frame and scale displacement back to full pixel units
    flow_x = cv2.resize(flow_small[:, :, 0], (w, h), interpolation=cv2.INTER_LINEAR) * (w / float(sw)) * float(strength)
    flow_y = cv2.resize(flow_small[:, :, 1], (w, h), interpolation=cv2.INTER_LINEAR) * (h / float(sh)) * float(strength)

    # Cap extreme outlier vectors so thin edges never explode
    max_shift = max(w, h) * 0.14
    flow_x = np.clip(flow_x, -max_shift, max_shift).astype(np.float32)
    flow_y = np.clip(flow_y, -max_shift, max_shift).astype(np.float32)

    grid_x, grid_y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    acc = np.zeros((h, w, 3), dtype=np.float32)
    taps = int(num_samples)
    for k in range(taps):
        alpha = (k / float(taps - 1)) - 0.5  # centered shutter [-0.5 .. +0.5]
        mx = grid_x + flow_x * alpha
        my = grid_y + flow_y * alpha
        sampled = cv2.remap(curr_bgr, mx, my, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
        acc += sampled.astype(np.float32)

    return np.clip(acc / float(taps), 0, 255).astype(np.uint8)


def _build_shutter_kernel_1d(length_px: float) -> np.ndarray:
    """Build a continuous cosine-tapered 1D shutter kernel (zero discrete multi-tap stepping)."""
    k = max(3, int(round(abs(length_px))) | 1)
    xs = np.linspace(-1.0, 1.0, k, dtype=np.float32)
    # Soft shutter ramp-in/out avoids harsh box-filter ringing while staying 100% continuous
    weights = 0.55 + 0.45 * np.cos(xs * math.pi)
    weights /= float(weights.sum())
    return weights.reshape(1, k)


def _apply_directional_streak(img: np.ndarray, shift_x: float, shift_y: float = 0.0, taps: int = 9) -> np.ndarray:
    """Continuous 1D shutter blur for horizontal whips (zero ghost stepping), or multi-tap for angled vectors."""
    mag = math.hypot(shift_x, shift_y)
    if mag < 2.0:
        return img
    if abs(shift_y) < 0.5:
        kernel = _build_shutter_kernel_1d(min(img.shape[1] * 0.16, abs(shift_x)))
        out = cv2.filter2D(img, ddepth=cv2.CV_32F, kernel=kernel, borderType=cv2.BORDER_REFLECT_101)
        return np.clip(out, 0, 255).astype(np.uint8) if img.dtype == np.uint8 else out
    h, w = img.shape[:2]
    acc = np.zeros((h, w, img.shape[2]), dtype=np.float32)
    n_taps = max(int(taps), min(31, int(round(mag / 2.0)) | 1))
    for i in range(n_taps):
        frac = (i / float(n_taps - 1)) - 0.5
        M = np.array([[1.0, 0.0, shift_x * frac], [0.0, 1.0, shift_y * frac]], dtype=np.float32)
        acc += cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101).astype(np.float32)
    res = acc / float(n_taps)
    return np.clip(res, 0, 255).astype(np.uint8) if img.dtype == np.uint8 else res


def _apply_subtle_chroma(bgr: np.ndarray, px: float) -> np.ndarray:
    """Optical horizontal RGB chromatic dispersion at peak whip velocity."""
    if abs(px) < 0.6:
        return bgr
    h, w = bgr.shape[:2]
    out = bgr.copy()
    m_pos = np.array([[1.0, 0.0, px], [0.0, 1.0, 0.0]], dtype=np.float32)
    m_neg = np.array([[1.0, 0.0, -px], [0.0, 1.0, 0.0]], dtype=np.float32)
    out[:, :, 2] = cv2.warpAffine(bgr[:, :, 2], m_pos, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    out[:, :, 0] = cv2.warpAffine(bgr[:, :, 0], m_neg, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    return out


def apply_synthetic_whip_slide(
    frame_bgr: np.ndarray,
    *,
    slide_px: float,
    norm_vel: float,
    overscan: float = 1.14,
    blur_scale: float = 0.42,
    chroma_max_px: float = 2.6,
) -> np.ndarray:
    """Manufacture a gimbal-like horizontal whip-slide on static footage via overscan + mirror edges."""
    h, w = frame_bgr.shape[:2]
    sc = max(1.0, float(overscan))
    tx = slide_px + (w * (1.0 - sc) * 0.5)
    ty = h * (1.0 - sc) * 0.5
    M = np.array([[sc, 0.0, tx], [0.0, sc, ty]], dtype=np.float32)
    warped = cv2.warpAffine(frame_bgr, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)

    streak_px = math.copysign(min(w * 0.14, abs(slide_px) * blur_scale + norm_vel * w * 0.075), slide_px if abs(slide_px) > 1e-3 else 1.0)
    if norm_vel > 0.05:
        warped = _apply_directional_streak(warped, streak_px, 0.0, taps=11)
        if norm_vel > 0.45:
            warped = _apply_subtle_chroma(warped, math.copysign(chroma_max_px * ((norm_vel - 0.45) / 0.55), streak_px))
    return warped


class ParallaxSession:
    """Pooled rembg session + clean-plate background inpainter for Full-Window 2.5D Parallax."""

    def __init__(self, model_name: str = "u2netp", mask_short_side: int = 480):
        self.model_name = model_name
        self.mask_short_side = max(256, int(mask_short_side))
        self._session: Any = None

    def _ensure_session(self) -> Any:
        if self._session is None:
            from rembg import new_session

            self._session = new_session(self.model_name)
        return self._session

    def extract_fg_bg_layers(self, frame_bgr: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Separate subject foreground, soft anti-halo alpha [0..1], and Telea-inpainted background."""
        from rembg import remove

        h, w = frame_bgr.shape[:2]
        scale = min(1.0, float(self.mask_short_side) / float(min(h, w)))
        sw, sh = max(64, int(round(w * scale))), max(64, int(round(h * scale)))
        rgb_small = cv2.cvtColor(cv2.resize(frame_bgr, (sw, sh), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)
        rgba_small = remove(Image.fromarray(rgb_small), session=self._ensure_session()).convert("RGBA")
        alpha_small = np.asarray(rgba_small.split()[-1], dtype=np.uint8)

        # Clean foreground mask: slight erode (1px) + feather to eliminate bright cutout halos
        k_erode = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        alpha_clean = cv2.erode(alpha_small, k_erode, iterations=1)
        alpha_full = cv2.resize(alpha_clean, (w, h), interpolation=cv2.INTER_LINEAR)
        alpha_full = cv2.GaussianBlur(alpha_full, (5, 5), 1.2)
        alpha_f = (alpha_full.astype(np.float32) / 255.0)[:, :, None]

        # Build clean-plate background by dilating subject mask and running Telea inpaint at working res
        k_dil = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
        hole_small = cv2.dilate((alpha_small > 24).astype(np.uint8) * 255, k_dil, iterations=1)
        bgr_small = cv2.resize(frame_bgr, (sw, sh), interpolation=cv2.INTER_AREA)
        bg_inpaint_small = cv2.inpaint(bgr_small, hole_small, inpaintRadius=6, flags=cv2.INPAINT_TELEA)
        bg_inpaint = cv2.resize(bg_inpaint_small, (w, h), interpolation=cv2.INTER_LINEAR)
        # Keep true crisp pixels outside the dilated subject hole so background stays tack-sharp
        hole_full = cv2.GaussianBlur(cv2.resize(hole_small, (w, h), interpolation=cv2.INTER_LINEAR), (9, 9), 2.5)
        hole_f = (hole_full.astype(np.float32) / 255.0)[:, :, None]
        bg_clean = np.clip(frame_bgr.astype(np.float32) * (1.0 - hole_f) + bg_inpaint.astype(np.float32) * hole_f, 0, 255).astype(np.uint8)

        return frame_bgr, alpha_f, bg_clean

    def render_25d_parallax_frame(
        self,
        frame_bgr: np.ndarray,
        *,
        bg_shift_px: float,
        norm_vel: float,
        fg_multiplier: float = 1.55,
        overscan: float = 1.12,
        cached_layers: tuple[np.ndarray, np.ndarray, np.ndarray] | None = None,
    ) -> np.ndarray:
        """Render one Full-Window 2.5D parallax frame where subject slides faster than background."""
        fg_src, alpha_f, bg_clean = cached_layers if cached_layers is not None else self.extract_fg_bg_layers(frame_bgr)
        h, w = frame_bgr.shape[:2]
        sc = max(1.0, float(overscan))

        # 1. Background moves at 1.0x slide velocity with mirror-edge overscan
        bg_tx = bg_shift_px + (w * (1.0 - sc) * 0.5)
        ty = h * (1.0 - sc) * 0.5
        m_bg = np.array([[sc, 0.0, bg_tx], [0.0, sc, ty]], dtype=np.float32)
        bg_warp = cv2.warpAffine(bg_clean, m_bg, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
        if norm_vel > 0.04:
            bg_blur = math.copysign(min(w * 0.11, norm_vel * w * 0.055), bg_shift_px if abs(bg_shift_px) > 1e-3 else 1.0)
            bg_warp = _apply_directional_streak(bg_warp, bg_blur, 0.0, taps=9)

        # 2. Foreground subject + alpha move at fg_multiplier (1.55x) with subtle scale depth boost
        fg_shift = bg_shift_px * float(fg_multiplier)
        fg_sc = sc * (1.0 + 0.03 * norm_vel)
        fg_tx = fg_shift + (w * (1.0 - fg_sc) * 0.5)
        fg_ty = h * (1.0 - fg_sc) * 0.5
        m_fg = np.array([[fg_sc, 0.0, fg_tx], [0.0, fg_sc, fg_ty]], dtype=np.float32)

        premult = np.concatenate([fg_src.astype(np.float32) * alpha_f, alpha_f * 255.0], axis=2)
        fg_warp_rgba = cv2.warpAffine(premult, m_fg, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
        if norm_vel > 0.04:
            fg_blur = min(w * 0.14, norm_vel * w * 0.075)
            if fg_blur >= 2.0:
                # Continuous 1D shutter convolution on premultiplied RGBA (zero stepping ghost!)
                kernel = _build_shutter_kernel_1d(fg_blur)
                fg_warp_rgba = cv2.filter2D(fg_warp_rgba, ddepth=cv2.CV_32F, kernel=kernel, borderType=cv2.BORDER_CONSTANT)

        a_out = np.clip(fg_warp_rgba[:, :, 3:4] / 255.0, 0.0, 1.0)
        fg_rgb_premult = fg_warp_rgba[:, :, :3]
        comp = np.clip(bg_warp.astype(np.float32) * (1.0 - a_out) + fg_rgb_premult, 0, 255).astype(np.uint8)
        if norm_vel > 0.55:
            comp = _apply_subtle_chroma(comp, math.copysign(2.0 * ((norm_vel - 0.55) / 0.45), fg_shift))
        return comp


def render_occlusion_matte_wipe(
    clip_a_bgr: np.ndarray,
    clip_b_bgr: np.ndarray,
    progress_u: float,
    *,
    direction: str = "right",
    band_width_frac: float = 0.12,
    counter_zoom: float = 0.055,
) -> np.ndarray:
    """Feathered dark foreground occlusion bar wipe for clashing camera directions."""
    u = _scurve(progress_u)
    h, w = clip_a_bgr.shape[:2]
    dir_sign = 1.0 if direction == "right" else -1.0

    # Counter-zoom Clip A slightly out and Clip B into 1.0
    sc_a = 1.0 + counter_zoom * u
    sc_b = 1.0 + counter_zoom * (1.0 - u)
    ma = np.array([[sc_a, 0.0, w * (1.0 - sc_a) * 0.5], [0.0, sc_a, h * (1.0 - sc_a) * 0.5]], dtype=np.float32)
    mb = np.array([[sc_b, 0.0, w * (1.0 - sc_b) * 0.5], [0.0, sc_b, h * (1.0 - sc_b) * 0.5]], dtype=np.float32)
    fa = cv2.warpAffine(clip_a_bgr, ma, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    fb = cv2.warpAffine(clip_b_bgr, mb, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)

    xs = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :, None]
    edge = u if dir_sign > 0 else (1.0 - u)
    feather = max(0.03, band_width_frac * 0.45)
    if dir_sign > 0:
        mask_b = np.clip((edge - xs + feather * 0.5) / feather, 0.0, 1.0)
    else:
        mask_b = np.clip((xs - edge + feather * 0.5) / feather, 0.0, 1.0)

    blended = fa.astype(np.float32) * (1.0 - mask_b) + fb.astype(np.float32) * mask_b

    # Soft dark foreground silhouette pillar passing right across the cut seam
    dist = np.abs(xs - edge)
    pillar = np.exp(-((dist / max(0.02, band_width_frac * 0.55)) ** 2)) * math.sin(u * math.pi)
    dark_pillar = blended * (1.0 - 0.88 * pillar)
    return np.clip(dark_pillar, 0, 255).astype(np.uint8)


def _read_clip_frames(
    video_path: pathlib.Path,
    *,
    start_s: float = 0.0,
    dur_s: float = 2.0,
    fps: int = 30,
    size: tuple[int, int] = (1280, 720),
    hflip: bool = False,
) -> list[np.ndarray]:
    """Decode exact CFR BGR frames from a source clip via bundled FFmpeg."""
    w, h = size
    vf = f"fps={fps},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"
    if hflip:
        vf += ",hflip"
    cmd = [
        FFMPEG, "-v", "error",
        "-ss", f"{max(0.0, start_s):.3f}",
        "-t", f"{max(0.2, dur_s):.3f}",
        "-i", str(video_path),
        "-vf", vf,
        "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-",
    ]
    raw = subprocess.check_output(cmd)
    frame_bytes = w * h * 3
    n = len(raw) // frame_bytes
    return [np.frombuffer(raw[i * frame_bytes : (i + 1) * frame_bytes], dtype=np.uint8).reshape((h, w, 3)).copy() for i in range(n)]


def render_slide_sequence(
    clips: list[dict[str, Any]],
    out_mp4: pathlib.Path,
    *,
    mode: str = "full_parallax",
    direction: str = "right",
    ramp_frames: int = 6,
    peak_speed: float = 12.0,
    rsmb_strength: float = 1.0,
    fg_multiplier: float = 1.55,
    fps: int = 30,
    size: tuple[int, int] = (1280, 720),
) -> dict[str, Any]:
    """Render a multi-clip Gaku Lange Slide Transition sequence with Full-Window 2.5D Parallax default.

    Each clip dict supports: {path, start_s, src_dur_s, out_dur_s, direction (optional), mode (optional)}.
    """
    if mode not in VALID_MODES:
        raise ValueError(f"Unknown mode '{mode}'. Choose from {VALID_MODES}")
    if not clips:
        raise ValueError("clips list must not be empty")

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    w, h = size
    parallax_sess = ParallaxSession() if any((c.get("mode") or mode) in ("full_parallax", "seam_parallax") for c in clips) else None

    proc = subprocess.Popen(
        [
            FFMPEG, "-y", "-v", "error",
            "-f", "rawvideo", "-pix_fmt", "bgr24",
            "-s", f"{w}x{h}", "-r", str(fps),
            "-i", "-",
            "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            str(out_mp4),
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )

    clip_reports: list[dict[str, Any]] = []
    total_written = 0
    try:
        for idx, c in enumerate(clips):
            c_mode = str(c.get("mode") or mode)
            c_dir = str(c.get("direction") or direction)
            dir_sign = -1.0 if c_dir == "right" else 1.0  # camera moves right -> image content slides left
            src_frames = _read_clip_frames(
                pathlib.Path(c["path"]),
                start_s=float(c.get("start_s", 0.0)),
                dur_s=float(c.get("src_dur_s", 2.0)),
                fps=fps,
                size=size,
                hflip=bool(c.get("hflip", False)),
            )
            if not src_frames:
                raise RuntimeError(f"Decoded 0 frames from {c['path']}")

            motion_info = estimate_dominant_motion_vector(src_frames)
            out_n = max(ramp_frames * 2 + 2, int(round(float(c.get("out_dur_s", 1.2)) * fps)))
            ramp_side = "out" if idx == 0 else ("in" if idx == len(clips) - 1 else "both")
            rev_tail = bool(c.get("auto_reverse_clash", False)) and motion_info["direction"] not in ("none", c_dir)

            mapping = map_scurve_source_indices(
                len(src_frames),
                out_n,
                ramp_frames=ramp_frames,
                peak_speed=peak_speed,
                ramp_side=ramp_side,
                reverse_tail=rev_tail,
            )

            prev_out: np.ndarray | None = None
            for fi, row in enumerate(mapping):
                s_idx = int(round(row["src_frame"]))
                raw_f = src_frames[s_idx]
                nv = float(row["norm_vel"])

                # Compute signed slide travel across entry (enters from opposite side) and exit (flies out)
                if row["vel_in"] > row["vel_out"]:
                    shift_px = -dir_sign * row["vel_in"] * (w * 0.24)
                else:
                    shift_px = dir_sign * row["vel_out"] * (w * 0.24)

                if c_mode == "full_parallax":
                    assert parallax_sess is not None
                    # Full-Window 2.5D parallax: subtle continuous horizontal drift + amplified ramp travel
                    drift_px = dir_sign * ((fi / max(1, out_n - 1)) - 0.5) * (w * 0.045)
                    frame_out = parallax_sess.render_25d_parallax_frame(
                        raw_f,
                        bg_shift_px=drift_px + shift_px,
                        norm_vel=nv,
                        fg_multiplier=fg_multiplier,
                    )
                elif c_mode == "seam_parallax" and nv > 0.04:
                    assert parallax_sess is not None
                    frame_out = parallax_sess.render_25d_parallax_frame(
                        raw_f,
                        bg_shift_px=shift_px,
                        norm_vel=nv,
                        fg_multiplier=fg_multiplier,
                    )
                elif c_mode in ("whip_only", "seam_parallax"):
                    frame_out = apply_synthetic_whip_slide(raw_f, slide_px=shift_px, norm_vel=nv)
                else:
                    # native_ramp: preserve genuine camera motion + OpenCV DISOpticalFlow RSMB
                    frame_out = raw_f.copy()
                    if prev_out is not None and nv > 0.05 and rsmb_strength > 0.0:
                        frame_out = apply_optical_flow_rsmb(
                            prev_out, frame_out, strength=rsmb_strength * (0.4 + 0.9 * nv), num_samples=9
                        )

                # Blend real optical-flow RSMB on top of native/whip motion during high velocity
                if c_mode != "native_ramp" and prev_out is not None and nv > 0.12 and rsmb_strength > 0.0:
                    frame_out = apply_optical_flow_rsmb(
                        prev_out, frame_out, strength=rsmb_strength * 0.45 * nv, num_samples=7
                    )

                prev_out = raw_f
                assert proc.stdin is not None
                proc.stdin.write(frame_out.tobytes())
                total_written += 1

            clip_reports.append({
                "clip": str(c["path"]),
                "mode": c_mode,
                "detected_motion": motion_info,
                "out_frames": out_n,
                "ramp_side": ramp_side,
            })
    finally:
        if proc.stdin:
            proc.stdin.close()
        stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"FFmpeg encode failed ({rc}): {stderr}")

    return {
        "out_mp4": str(out_mp4),
        "total_frames": total_written,
        "duration_s": round(total_written / float(fps), 3),
        "mode": mode,
        "clips": clip_reports,
    }


def _rotate_overscan_bgr(frame: np.ndarray, angle_deg: float, zoom_extra: float = 1.0) -> np.ndarray:
    """Rotate frame with diagonal mirror-edge overscan (zero black corners) and crop back to (h, w)."""
    h, w = frame.shape[:2]
    diag = math.hypot(w, h)
    # Minimal uniform scale so rotated frame covers original box, scaled smoothly for lens punch
    cover_scale = max(diag / max(1.0, float(w)), diag / max(1.0, float(h)), 1.45) * max(1.0, float(zoom_extra))
    ow = int(math.ceil(w * cover_scale))
    oh = int(math.ceil(h * cover_scale))
    resized = cv2.resize(frame, (ow, oh), interpolation=cv2.INTER_CUBIC)
    mat = cv2.getRotationMatrix2D((ow * 0.5, oh * 0.5), angle_deg, 1.0)
    rot = cv2.warpAffine(
        resized,
        mat,
        (ow, oh),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REFLECT_101,
    )
    x0 = max(0, (ow - w) // 2)
    y0 = max(0, (oh - h) // 2)
    return rot[y0 : y0 + h, x0 : x0 + w]


def render_barrel_roll_transition(
    frames_a: list[np.ndarray],
    frames_b: list[np.ndarray],
    *,
    transition_frames: int = 14,
    direction: int = 1,
    rsmb_strength: float = 0.45,
    chroma_px: float = 2.0,
) -> list[np.ndarray]:
    """Local $0 360-degree barrel-roll transition (The ROLL) with mirror-edge overscan and RSMB.

    Sweeps 0 -> 180 deg across the outgoing clip tail and 180 -> 360 deg into the incoming clip head
    using a quintic S-curve, eliminating black corners via BORDER_REFLECT_101 overscan.
    """
    if not frames_a or not frames_b:
        raise ValueError("frames_a and frames_b must both be non-empty")

    n = max(4, int(transition_frames))
    half = n // 2
    tail_n = max(2, half)
    head_n = max(2, n - tail_n)
    dir_sign = 1.0 if int(direction) >= 0 else -1.0

    out_frames: list[np.ndarray] = []
    prev_out: np.ndarray | None = None

    for i in range(n):
        u = i / max(1, n - 1)
        curve_u = _scurve(u)
        angle_deg = dir_sign * (360.0 * curve_u)
        # Angular speed envelope peaks near u=0.5 (hand-off midpoint)
        ang_vel = math.sin(math.pi * _clamp01(u)) ** 1.25
        zoom_punch = 1.0 + 0.14 * ang_vel

        if i < tail_n:
            src_idx = min(len(frames_a) - 1, int(round((i / max(1, tail_n - 1)) * (len(frames_a) - 1))))
            base_f = frames_a[src_idx]
        else:
            hi = i - tail_n
            src_idx = min(len(frames_b) - 1, int(round((hi / max(1, head_n - 1)) * (len(frames_b) - 1))))
            base_f = frames_b[src_idx]

        spun = _rotate_overscan_bgr(base_f, angle_deg, zoom_extra=zoom_punch)

        # Subtle lateral directional smear + chroma split around midpoint cut (90..270 deg)
        if ang_vel > 0.15 and chroma_px > 0.0:
            shift = int(round(ang_vel * float(chroma_px) * dir_sign))
            if shift != 0:
                b, g, r = cv2.split(spun)
                r = np.roll(r, shift, axis=1)
                b = np.roll(b, -shift, axis=1)
                spun = cv2.merge([b, g, r])

        if prev_out is not None and ang_vel > 0.15 and rsmb_strength > 0.0:
            spun = apply_optical_flow_rsmb(
                prev_out,
                spun,
                strength=float(rsmb_strength) * (0.35 + 0.85 * ang_vel),
                num_samples=7,
            )

        prev_out = spun
        out_frames.append(spun)

    return out_frames
