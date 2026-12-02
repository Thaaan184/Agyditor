"""In-Frame Comedic & Action FX Toolkit for AGY Local Video Studio (Studio v13).

Keeps real gameplay or talking-head footage alive without external stock-photo filler:
1. `apply_snap_zoom_shake`: `emilOut` snap zoom + damped XY impact shake on kills/whiffs.
2. `apply_comedic_freeze_bw`: freezes exact comedic frame, shifts to high-contrast B&W + radial vignette + slow zoom.
3. `apply_triggered_rage`: red-channel rage tint + vignette + high-frequency micro-shake.
4. `apply_handheld_drift`: multi-harmonic organic camera float replacing static holds or linear Ken Burns.
5. `apply_inframe_fx`: declarative dispatcher wired into `narrative_composer.py`.

All outputs enforce strict `yuv420p` TV `bt709` `15360` stream parity.
"""
from __future__ import annotations

import json
import math
import pathlib
import subprocess
import sys
from typing import Any

import cv2
import numpy as np

_STUDIO_DIR = pathlib.Path(__file__).resolve().parent
if str(_STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(_STUDIO_DIR))
import transition_engine  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
FFPROBE = str(ROOT / "bin" / "ffprobe.exe")


def _probe_video_geometry(video_path: str | pathlib.Path) -> tuple[int, int, float, int]:
    res = subprocess.run(
        [
            FFPROBE, "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height,r_frame_rate",
            "-show_entries", "format=duration",
            "-of", "json", str(video_path),
        ],
        capture_output=True, text=True, check=True,
    )
    data = json.loads(res.stdout or "{}")
    st = (data.get("streams") or [{}])[0]
    fmt = data.get("format") or {}
    w = int(st.get("width", 1920))
    h = int(st.get("height", 1080))
    r_str = str(st.get("r_frame_rate", "30/1"))
    if "/" in r_str:
        n, d = r_str.split("/", 1)
        fps = int(round(float(n) / max(1.0, float(d))))
    else:
        fps = int(round(float(r_str)))
    dur = float(fmt.get("duration", 1.0) or 1.0)
    return w, h, dur, max(1, fps)


def _crop_zoom_offset(
    frame: np.ndarray,
    *,
    zoom: float = 1.0,
    dx_px: float = 0.0,
    dy_px: float = 0.0,
) -> np.ndarray:
    """Scale around center + subpixel XY shift with reflected edges so edges never go black."""
    h, w = frame.shape[:2]
    z = max(1.0, float(zoom))
    if abs(z - 1.0) < 1e-4 and abs(dx_px) < 0.05 and abs(dy_px) < 0.05:
        return frame
    cx, cy = w * 0.5, h * 0.5
    mat = np.array(
        [[z, 0.0, cx * (1.0 - z) + float(dx_px)], [0.0, z, cy * (1.0 - z) + float(dy_px)]],
        dtype=np.float32,
    )
    return cv2.warpAffine(frame, mat, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)


def _radial_vignette_mask(w: int, h: int, strength: float = 0.65) -> np.ndarray:
    xs = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
    ys = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
    r2 = np.clip(xs * xs * 0.85 + ys * ys * 0.95, 0.0, 2.0)
    mask = np.clip(1.0 - float(strength) * (r2 ** 1.15), 0.12, 1.0)
    return mask[:, :, None]


def apply_snap_zoom_shake(
    in_mp4: str | pathlib.Path,
    out_mp4: str | pathlib.Path,
    *,
    hit_s: float = 0.0,
    zoom_peak: float = 1.25,
    shake_px: float = 12.0,
    fx_dur_s: float = 0.45,
    fps: int | None = None,
    size: tuple[int, int] | None = None,
) -> dict[str, Any]:
    """Ease-out snap zoom (1.0 -> zoom_peak -> 1.0) paired with damped impact XY shake."""
    pw, ph, dur_s, pfps = _probe_video_geometry(in_mp4)
    w, h = size or (pw, ph)
    use_fps = fps or pfps
    n_fr = max(2, int(round(dur_s * use_fps)))
    frames = transition_engine._read_frames_bgr(in_mp4, 0.0, n_fr, (w, h), use_fps)

    out_p = pathlib.Path(out_mp4)
    proc = transition_engine._open_ffmpeg_writer(out_p, w, h, use_fps)
    hit_f = int(round(hit_s * use_fps))
    fx_fr = max(4, int(round(fx_dur_s * use_fps)))

    try:
        for i, fr in enumerate(frames):
            rel = i - hit_f
            if 0 <= rel < fx_fr:
                u = rel / float(max(1, fx_fr - 1))
                # Quick punch up on first 22% using _ae_whip_out, smooth damped return
                if u < 0.22:
                    z_u = transition_engine._ae_whip_out(u / 0.22)
                else:
                    z_u = max(0.0, 1.0 - transition_engine._ae_whip_out((u - 0.22) / 0.78))
                zoom = 1.0 + (float(zoom_peak) - 1.0) * z_u
                decay = math.exp(-5.2 * u)
                dx = math.sin(rel * 1.9) * float(shake_px) * decay
                dy = math.cos(rel * 2.4) * float(shake_px) * 0.72 * decay
                out_fr = _crop_zoom_offset(fr, zoom=zoom, dx_px=dx, dy_px=dy)
            else:
                out_fr = fr
            assert proc.stdin is not None
            proc.stdin.write(out_fr.tobytes())
    finally:
        transition_engine._close_ffmpeg_writer(proc, "snap_zoom_shake")
    return {"fx": "snap_zoom_shake", "frames": n_fr, "out_mp4": str(out_p)}


def apply_comedic_freeze_bw(
    in_mp4: str | pathlib.Path,
    out_mp4: str | pathlib.Path,
    *,
    freeze_at_s: float = 0.5,
    hold_s: float = 1.5,
    zoom_end: float = 1.14,
    fps: int | None = None,
    size: tuple[int, int] | None = None,
) -> dict[str, Any]:
    """Hold exact comedic frame in high-contrast B&W with dark vignette and dramatic slow zoom."""
    pw, ph, dur_s, pfps = _probe_video_geometry(in_mp4)
    w, h = size or (pw, ph)
    use_fps = fps or pfps
    n_fr = max(2, int(round(dur_s * use_fps)))
    frames = transition_engine._read_frames_bgr(in_mp4, 0.0, n_fr, (w, h), use_fps)

    f0 = min(n_fr - 1, max(0, int(round(freeze_at_s * use_fps))))
    hold_fr = max(4, int(round(hold_s * use_fps)))
    vig = _radial_vignette_mask(w, h, strength=0.72)

    freeze_bgr = frames[f0]
    gray = cv2.cvtColor(freeze_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    # High-contrast B&W look (punch shadows & highlights slightly)
    gray_hc = np.clip((gray - 120.0) * 1.24 + 118.0, 0, 255)
    bw_bgr = np.repeat(gray_hc[:, :, None], 3, axis=2)
    bw_vig = np.clip(bw_bgr * vig, 0, 255).astype(np.uint8)

    out_p = pathlib.Path(out_mp4)
    proc = transition_engine._open_ffmpeg_writer(out_p, w, h, use_fps)
    try:
        for i in range(n_fr):
            if f0 <= i < min(n_fr, f0 + hold_fr):
                u = (i - f0) / float(max(1, hold_fr - 1))
                zoom = 1.02 + (float(zoom_end) - 1.02) * transition_engine._ae_whip_out(u * 0.85)
                out_fr = _crop_zoom_offset(bw_vig, zoom=zoom)
            else:
                out_fr = frames[i]
            assert proc.stdin is not None
            proc.stdin.write(out_fr.tobytes())
    finally:
        transition_engine._close_ffmpeg_writer(proc, "comedic_freeze_bw")
    return {"fx": "comedic_freeze_bw", "frames": n_fr, "freeze_frame": f0, "out_mp4": str(out_p)}


def apply_triggered_rage(
    in_mp4: str | pathlib.Path,
    out_mp4: str | pathlib.Path,
    *,
    start_s: float = 0.0,
    fx_dur_s: float = 1.2,
    intensity: float = 0.55,
    fps: int | None = None,
    size: tuple[int, int] | None = None,
) -> dict[str, Any]:
    """Red-channel rage wash, dark vignette, and erratic high-frequency shake."""
    pw, ph, dur_s, pfps = _probe_video_geometry(in_mp4)
    w, h = size or (pw, ph)
    use_fps = fps or pfps
    n_fr = max(2, int(round(dur_s * use_fps)))
    frames = transition_engine._read_frames_bgr(in_mp4, 0.0, n_fr, (w, h), use_fps)

    s0 = max(0, int(round(start_s * use_fps)))
    fx_fr = max(4, int(round(fx_dur_s * use_fps)))
    amt = max(0.15, min(1.0, float(intensity)))
    vig = _radial_vignette_mask(w, h, strength=0.68)
    rng = np.random.default_rng(1337)

    out_p = pathlib.Path(out_mp4)
    proc = transition_engine._open_ffmpeg_writer(out_p, w, h, use_fps)
    try:
        for i, fr in enumerate(frames):
            if s0 <= i < min(n_fr, s0 + fx_fr):
                dx = float(rng.uniform(-11.0, 11.0)) * amt
                dy = float(rng.uniform(-9.0, 9.0)) * amt
                shaken = _crop_zoom_offset(fr, zoom=1.08 + 0.06 * amt, dx_px=dx, dy_px=dy).astype(np.float32)
                # Boost R channel, suppress B/G for authentic rage crimson wash
                shaken[:, :, 2] = np.clip(shaken[:, :, 2] * (1.0 + 0.45 * amt) + 42.0 * amt, 0, 255)
                shaken[:, :, 1] = shaken[:, :, 1] * (1.0 - 0.52 * amt)
                shaken[:, :, 0] = shaken[:, :, 0] * (1.0 - 0.58 * amt)
                out_fr = np.clip(shaken * vig, 0, 255).astype(np.uint8)
            else:
                out_fr = fr
            assert proc.stdin is not None
            proc.stdin.write(out_fr.tobytes())
    finally:
        transition_engine._close_ffmpeg_writer(proc, "triggered_rage")
    return {"fx": "triggered_rage", "frames": n_fr, "out_mp4": str(out_p)}


def apply_handheld_drift(
    in_mp4: str | pathlib.Path,
    out_mp4: str | pathlib.Path,
    *,
    amp_px: float = 6.0,
    zoom_margin: float = 1.04,
    seed: int = 7,
    fps: int | None = None,
    size: tuple[int, int] | None = None,
) -> dict[str, Any]:
    """Subtle organic multi-harmonic camera float replacing dead static frames or linear Ken Burns."""
    pw, ph, dur_s, pfps = _probe_video_geometry(in_mp4)
    w, h = size or (pw, ph)
    use_fps = fps or pfps
    n_fr = max(2, int(round(dur_s * use_fps)))
    frames = transition_engine._read_frames_bgr(in_mp4, 0.0, n_fr, (w, h), use_fps)

    out_p = pathlib.Path(out_mp4)
    proc = transition_engine._open_ffmpeg_writer(out_p, w, h, use_fps)
    phase = float(seed) * 0.73
    try:
        for i, fr in enumerate(frames):
            t = i / float(use_fps)
            dx = float(amp_px) * (0.65 * math.sin(1.1 * t + phase) + 0.35 * math.sin(2.7 * t + phase * 1.4))
            dy = float(amp_px) * (0.65 * math.cos(0.95 * t + phase * 0.6) + 0.35 * math.sin(2.3 * t + phase))
            out_fr = _crop_zoom_offset(fr, zoom=zoom_margin, dx_px=dx, dy_px=dy)
            assert proc.stdin is not None
            proc.stdin.write(out_fr.tobytes())
    finally:
        transition_engine._close_ffmpeg_writer(proc, "handheld_drift")
    return {"fx": "handheld_drift", "frames": n_fr, "out_mp4": str(out_p)}


def apply_inframe_fx(
    in_mp4: str | pathlib.Path,
    out_mp4: str | pathlib.Path,
    fx_cfg: dict[str, Any] | str,
    *,
    fps: int | None = None,
    size: tuple[int, int] | None = None,
) -> dict[str, Any]:
    """Declarative dispatcher for beat-sheet `inframe_fx` configs."""
    cfg = {"kind": fx_cfg} if isinstance(fx_cfg, str) else dict(fx_cfg)
    kind = str(cfg.get("kind", "handheld_drift")).strip().lower()
    if kind == "snap_zoom_shake":
        return apply_snap_zoom_shake(
            in_mp4, out_mp4,
            hit_s=float(cfg.get("hit_s", 0.0)),
            zoom_peak=float(cfg.get("zoom_peak", 1.25)),
            shake_px=float(cfg.get("shake_px", 12.0)),
            fx_dur_s=float(cfg.get("fx_dur_s", 0.45)),
            fps=fps, size=size,
        )
    if kind == "comedic_freeze_bw":
        return apply_comedic_freeze_bw(
            in_mp4, out_mp4,
            freeze_at_s=float(cfg.get("freeze_at_s", 0.35)),
            hold_s=float(cfg.get("hold_s", 1.4)),
            zoom_end=float(cfg.get("zoom_end", 1.14)),
            fps=fps, size=size,
        )
    if kind == "triggered_rage":
        return apply_triggered_rage(
            in_mp4, out_mp4,
            start_s=float(cfg.get("start_s", 0.0)),
            fx_dur_s=float(cfg.get("fx_dur_s", 1.2)),
            intensity=float(cfg.get("intensity", 0.55)),
            fps=fps, size=size,
        )
    if kind == "handheld_drift":
        return apply_handheld_drift(
            in_mp4, out_mp4,
            amp_px=float(cfg.get("amp_px", 6.0)),
            zoom_margin=float(cfg.get("zoom_margin", 1.04)),
            seed=int(cfg.get("seed", 7)),
            fps=fps, size=size,
        )
    raise ValueError(f"Unknown inframe_fx kind '{kind}'")
