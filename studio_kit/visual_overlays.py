"""Local Visual Overlay Library & Procedural FX Generator (`D:\\Clip\\Edit\\Visuals`).

Provides zero-cost, 100% local CC0-safe procedural textures/bumpers AND indexed
green-screen / black-screen / alpha overlays with ready-to-compose FFmpeg filter chains:
- 35mm film grain loop (`softlight`)
- Warm light-leak / film-burn wipe (`screen`)
- TV Rusak / Please Stand By SMPTE bumper (`opaque_bumper`, includes 1kHz tone)
- Anime radial speed-lines RGBA overlay (`alpha` via `qtrle` `.mov`)
- Chroma green-screen / black-screen downloaded meme clips + drop-in folder for custom PNG cutouts
"""
from __future__ import annotations

import argparse
import json
import math
import os
import pathlib
import re
import subprocess
import sys
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
FFMPEG = str(ROOT / "bin" / "ffmpeg.exe")
FFPROBE = str(ROOT / "bin" / "ffprobe.exe")
VISUAL_LIB = pathlib.Path(os.environ.get("AGY_VISUAL_OVERLAY_DIR", r"D:\Clip\Edit\Visuals"))
OUT_INDEX = ROOT / "studio_kit" / "visual_overlay_index.json"
VIDEO_EXTS = {".mp4", ".mov", ".webm", ".mkv", ".avi", ".png", ".webp"}


def _open_yuv_writer(out_mp4: pathlib.Path, width: int, height: int, fps: int, *, crf: int = 16) -> subprocess.Popen[bytes]:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        FFMPEG, "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{width}x{height}", "-r", str(fps), "-i", "-",
        "-an", "-c:v", "libx264", "-preset", "fast", "-crf", str(crf),
        "-pix_fmt", "yuv420p",
        "-color_range", "tv", "-colorspace", "bt709",
        "-color_primaries", "bt709", "-color_trc", "bt709",
        "-video_track_timescale", "15360",
        str(out_mp4),
    ]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def _close_writer(proc: subprocess.Popen[bytes], label: str) -> None:
    if proc.stdin:
        proc.stdin.close()
    err = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"FFmpeg encode failed ({rc}) for {label}: {err}")


def generate_film_grain_loop(
    out_mp4: pathlib.Path | None = None,
    *,
    dur_s: float = 4.0,
    fps: int = 30,
    size: tuple[int, int] = (1920, 1080),
    seed: int = 101,
) -> pathlib.Path:
    """Generate a seamless 35mm organic monochrome emulsion grain loop centered at 128 luma."""
    target = pathlib.Path(out_mp4) if out_mp4 else (VISUAL_LIB / "textures" / "film_grain_35mm_loop.mp4")
    w, h = size
    n_fr = max(12, int(round(dur_s * fps)))
    rng = np.random.default_rng(seed)

    # Half-res grain upsampled + light 1.5px clump gives genuine 35mm silver-halide texture
    gw, gh = max(320, w // 2), max(180, h // 2)
    proc = _open_yuv_writer(target, w, h, fps, crf=15)
    try:
        for _ in range(n_fr):
            fine = rng.normal(0.0, 18.0, (gh, gw)).astype(np.float32)
            clump = cv2.GaussianBlur(fine, (3, 3), 0.85)
            grain_1c = np.clip(128.0 + fine * 0.45 + clump * 0.75, 0, 255).astype(np.uint8)
            full_1c = cv2.resize(grain_1c, (w, h), interpolation=cv2.INTER_LINEAR)
            bgr = cv2.cvtColor(full_1c, cv2.COLOR_GRAY2BGR)
            assert proc.stdin is not None
            proc.stdin.write(bgr.tobytes())
    finally:
        _close_writer(proc, "film_grain_35mm_loop")
    return target


def generate_light_leak_wipe(
    out_mp4: pathlib.Path | None = None,
    *,
    dur_s: float = 1.5,
    fps: int = 30,
    size: tuple[int, int] = (1920, 1080),
) -> pathlib.Path:
    """Generate an organic sweeping warm amber/crimson film-burn light-leak wipe on black."""
    target = pathlib.Path(out_mp4) if out_mp4 else (VISUAL_LIB / "transitions" / "light_leak_warm_burn.mp4")
    w, h = size
    n_fr = max(12, int(round(dur_s * fps)))

    # Work on compact 480x270 light field then upscale smoothly for fast organic bokeh lobes
    lw, lh = max(160, w // 4), max(90, h // 4)
    xs = np.linspace(0.0, 1.0, lw, dtype=np.float32)[None, :]
    ys = np.linspace(0.0, 1.0, lh, dtype=np.float32)[:, None]

    proc = _open_yuv_writer(target, w, h, fps, crf=15)
    try:
        for i in range(n_fr):
            u = i / float(max(1, n_fr - 1))
            # Bell envelope peaks right around cut midpoint u=0.5
            env = math.sin(u * math.pi) ** 1.25
            sweep_x = -0.25 + 1.50 * u
            d1 = ((xs - sweep_x) / 0.34) ** 2 + ((ys - 0.45) / 0.52) ** 2
            d2 = ((xs - (sweep_x + 0.16)) / 0.24) ** 2 + ((ys - (0.65 - 0.35 * u)) / 0.40) ** 2
            d3 = ((xs - (sweep_x - 0.12)) / 0.28) ** 2 + ((ys - 0.22) / 0.32) ** 2

            lobe1 = np.exp(-d1 * 1.4) * env * 1.15
            lobe2 = np.exp(-d2 * 1.8) * env * 0.95
            lobe3 = np.exp(-d3 * 2.1) * (env ** 1.4) * 0.85

            # BGR channels: hot core -> amber -> crimson edge burn
            r_f = np.clip(lobe1 * 255.0 + lobe2 * 235.0 + lobe3 * 180.0, 0, 255)
            g_f = np.clip(lobe1 * 145.0 + lobe2 * 78.0 + lobe3 * 210.0, 0, 255)
            b_f = np.clip(lobe1 * 38.0 + lobe2 * 22.0 + lobe3 * 95.0, 0, 255)
            small_bgr = np.stack([b_f, g_f, r_f], axis=-1).astype(np.uint8)
            full_bgr = cv2.resize(small_bgr, (w, h), interpolation=cv2.INTER_CUBIC)
            assert proc.stdin is not None
            proc.stdin.write(full_bgr.tobytes())
    finally:
        _close_writer(proc, "light_leak_warm_burn")
    return target


def _load_pil_font(font_size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for cand in (
        ROOT / "studio_kit" / "fonts" / "InstrumentSerif.ttf",
        ROOT / "studio_kit" / "fonts" / "InterTight-Latin.woff2",
        ROOT / "studio_kit" / "fonts" / "JetBrainsMono-Latin.woff2",
    ):
        if cand.exists():
            try:
                return ImageFont.truetype(str(cand), font_size)
            except Exception:
                continue
    return ImageFont.load_default()


def generate_tv_rusak_bumper(
    out_mp4: pathlib.Path | None = None,
    *,
    dur_s: float = 2.5,
    fps: int = 30,
    size: tuple[int, int] = (1920, 1080),
    seed: int = 42,
) -> pathlib.Path:
    """Generate TV Rusak / Please Stand By SMPTE color-bar bumper with static burst + 1 kHz tone."""
    target = pathlib.Path(out_mp4) if out_mp4 else (VISUAL_LIB / "bumpers" / "tv_rusak_please_stand_by.mp4")
    target.parent.mkdir(parents=True, exist_ok=True)
    w, h = size
    n_fr = max(18, int(round(dur_s * fps)))
    rng = np.random.default_rng(seed)

    # Build SMPTE 75% color bars plate + subtle CRT scanlines + clean centered plate
    smpte_img = Image.new("RGB", (w, h), (18, 18, 22))
    draw = ImageDraw.Draw(smpte_img)
    top_colors = [
        (191, 191, 191),
        (191, 191, 0),
        (0, 191, 191),
        (0, 191, 0),
        (191, 0, 191),
        (191, 0, 0),
        (0, 0, 191),
    ]
    bar_w = w / 7.0
    top_h = int(h * 0.67)
    mid_h = int(h * 0.75)
    for idx, col in enumerate(top_colors):
        draw.rectangle([int(idx * bar_w), 0, int((idx + 1) * bar_w) + 1, top_h], fill=col)

    mid_colors = [
        (0, 0, 191),
        (19, 19, 19),
        (191, 0, 191),
        (19, 19, 19),
        (0, 191, 191),
        (19, 19, 19),
        (191, 191, 191),
    ]
    for idx, col in enumerate(mid_colors):
        draw.rectangle([int(idx * bar_w), top_h, int((idx + 1) * bar_w) + 1, mid_h], fill=col)

    bot_colors = [
        (0, 33, 76),
        (255, 255, 255),
        (50, 0, 106),
        (19, 19, 19),
        (9, 9, 9),
        (28, 28, 28),
        (19, 19, 19),
    ]
    for idx, col in enumerate(bot_colors):
        draw.rectangle([int(idx * bar_w), mid_h, int((idx + 1) * bar_w) + 1, h], fill=col)

    # Dark center slate with crisp typography
    slate_w, slate_h = int(w * 0.56), int(h * 0.20)
    sx0 = (w - slate_w) // 2
    sy0 = (h - slate_h) // 2
    draw.rectangle([sx0, sy0, sx0 + slate_w, sy0 + slate_h], fill=(16, 16, 20), outline=(245, 240, 230), width=4)
    font_main = _load_pil_font(max(36, int(h * 0.068)))
    label = "PLEASE STAND BY"
    tb = draw.textbbox((0, 0), label, font=font_main)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    draw.text(((w - tw) // 2, (h - th) // 2 - tb[1] // 2), label, font=font_main, fill=(248, 246, 240))

    smpte_bgr = cv2.cvtColor(np.asarray(smpte_img, dtype=np.uint8), cv2.COLOR_RGB2BGR)
    # Apply subtle CRT scanlines across SMPTE plate
    scan = np.ones((h, 1, 1), dtype=np.float32)
    scan[1::2, 0, 0] = 0.84
    smpte_bgr = np.clip(smpte_bgr.astype(np.float32) * scan, 0, 255).astype(np.uint8)

    temp_vid = target.with_name(target.stem + "_tmp_vid.mp4")
    static_frames = max(6, int(round(0.35 * fps)))
    proc = _open_yuv_writer(temp_vid, w, h, fps, crf=16)
    try:
        for i in range(n_fr):
            if i < static_frames:
                noise_small = rng.integers(15, 245, (h // 3, w // 3), dtype=np.uint8)
                noise_1c = cv2.resize(noise_small, (w, h), interpolation=cv2.INTER_NEAREST)
                frame = cv2.cvtColor(noise_1c, cv2.COLOR_GRAY2BGR)
            else:
                # Subtle horizontal sync micro-jitter on first 4 frames after static
                jitter_x = int(rng.integers(-6, 7)) if i < static_frames + 4 else 0
                if jitter_x != 0:
                    frame = np.roll(smpte_bgr, jitter_x, axis=1)
                else:
                    frame = smpte_bgr
            assert proc.stdin is not None
            proc.stdin.write(frame.tobytes())
    finally:
        _close_writer(proc, "tv_rusak_video")

    # Mux clean 1 kHz SMPTE beep (-18 dBFS) + static burst audio
    sr = 48000
    n_samples = int(round(dur_s * sr))
    t = np.arange(n_samples) / sr
    tone = 0.12 * np.sin(2.0 * math.pi * 1000.0 * t)
    static_n = min(n_samples, int(round(0.35 * sr)))
    tone[:static_n] = 0.10 * rng.standard_normal(static_n)
    fade_n = min(n_samples // 10, int(0.015 * sr))
    if fade_n > 1:
        tone[:fade_n] *= np.linspace(0.0, 1.0, fade_n)
        tone[-fade_n:] *= np.linspace(1.0, 0.0, fade_n)

    import soundfile as sf
    temp_wav = target.with_name(target.stem + "_tmp_aud.wav")
    sf.write(str(temp_wav), np.stack([tone, tone], axis=1).astype(np.float32), sr, subtype="PCM_16")
    try:
        subprocess.run(
            [
                FFMPEG, "-y", "-v", "error",
                "-i", str(temp_vid), "-i", str(temp_wav),
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                "-shortest", str(target),
            ],
            check=True,
        )
    finally:
        temp_vid.unlink(missing_ok=True)
        temp_wav.unlink(missing_ok=True)
    return target


def generate_anime_speedlines_alpha(
    out_mov: pathlib.Path | None = None,
    *,
    dur_s: float = 2.0,
    fps: int = 30,
    size: tuple[int, int] = (1920, 1080),
    seed: int = 77,
) -> pathlib.Path:
    """Generate radial comic/anime speed-lines RGBA overlay (.mov qtrle) with clear center zone."""
    target = pathlib.Path(out_mov) if out_mov else (VISUAL_LIB / "anime_fx" / "anime_speedlines_radial_alpha.mov")
    target.parent.mkdir(parents=True, exist_ok=True)
    w, h = size
    n_fr = max(12, int(round(dur_s * fps)))
    rng = np.random.default_rng(seed)

    # Vectorized radial mask keeps central hero zone (>= 38% radius) 100% clear
    cx, cy = w * 0.5, h * 0.5
    diag = math.hypot(w * 0.5, h * 0.5)
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    rad = np.sqrt(((xs - cx) / max(1.0, w * 0.5)) ** 2 + ((ys - cy) / max(1.0, h * 0.5)) ** 2)
    radial_fade = np.clip((rad - 0.38) / 0.38, 0.0, 1.0) ** 1.3

    n_spokes = 150
    spoke_angles = np.linspace(0.0, 2.0 * math.pi, n_spokes, endpoint=False)
    spoke_widths = rng.uniform(0.008, 0.022, n_spokes)
    spoke_inner = rng.uniform(0.36, 0.68, n_spokes)
    spoke_phase = rng.integers(0, 6, n_spokes)

    cmd = [
        FFMPEG, "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgba",
        "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
        "-an", "-c:v", "qtrle", "-pix_fmt", "argb",
        str(target),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        step_idx = -1
        cached_bytes: bytes = b""
        for i in range(n_fr):
            cur_step = i // 2
            if cur_step != step_idx or not cached_bytes:
                step_idx = cur_step
                canvas = np.zeros((h, w), dtype=np.uint8)
                for s_i in range(n_spokes):
                    ang = float(spoke_angles[s_i] + rng.uniform(-0.012, 0.012))
                    r_in = float(spoke_inner[s_i] * diag * (0.94 + 0.08 * ((cur_step + spoke_phase[s_i]) % 3 == 0)))
                    r_out = diag * 1.15
                    hw = float(spoke_widths[s_i])
                    p_tip = [int(round(cx + math.cos(ang) * r_in)), int(round(cy + math.sin(ang) * r_in))]
                    p_l = [int(round(cx + math.cos(ang - hw) * r_out)), int(round(cy + math.sin(ang - hw) * r_out))]
                    p_r = [int(round(cx + math.cos(ang + hw) * r_out)), int(round(cy + math.sin(ang + hw) * r_out))]
                    cv2.fillConvexPoly(canvas, np.array([p_tip, p_l, p_r], dtype=np.int32), 255, lineType=cv2.LINE_AA)

                a_u8 = np.clip(canvas.astype(np.float32) * radial_fade, 0, 255).astype(np.uint8)
                rgba = np.empty((h, w, 4), dtype=np.uint8)
                rgba[:, :, 0] = 250
                rgba[:, :, 1] = 250
                rgba[:, :, 2] = 252
                rgba[:, :, 3] = a_u8
                cached_bytes = rgba.tobytes()
            assert proc.stdin is not None
            proc.stdin.write(cached_bytes)
    finally:
        _close_writer(proc, "anime_speedlines_radial_alpha")
    return target


def ensure_dropin_folders(visual_lib: pathlib.Path = VISUAL_LIB) -> None:
    """Create standard category directories + clean drop-in readme for custom Indonesian meme PNGs."""
    for sub in ("textures", "transitions", "bumpers", "anime_fx", "greenscreen_memes", "memes_indo_cutouts"):
        (visual_lib / sub).mkdir(parents=True, exist_ok=True)
    readme = visual_lib / "memes_indo_cutouts" / "README.txt"
    if not readme.exists():
        readme.write_text(
            "AGY Video Studio Drop-In Visual Overlays\n"
            "Taruh file PNG/WEBP transparan atau MP4/MOV green-screen meme lokal lo di folder ini.\n"
            "Jalankan 'python studio_kit/visual_overlays.py --build-index' agar otomatis terindeks.\n",
            encoding="utf-8",
        )


def generate_all_procedural_overlays(visual_lib: pathlib.Path = VISUAL_LIB) -> list[pathlib.Path]:
    """Generate all 4 core local CC0-safe overlays into VISUAL_LIB."""
    ensure_dropin_folders(visual_lib)
    outputs = [
        generate_film_grain_loop(visual_lib / "textures" / "film_grain_35mm_loop.mp4"),
        generate_light_leak_wipe(visual_lib / "transitions" / "light_leak_warm_burn.mp4"),
        generate_tv_rusak_bumper(visual_lib / "bumpers" / "tv_rusak_please_stand_by.mp4"),
        generate_anime_speedlines_alpha(visual_lib / "anime_fx" / "anime_speedlines_radial_alpha.mov"),
    ]
    return outputs


def _probe_media(path: pathlib.Path) -> dict[str, Any]:
    if path.suffix.lower() in {".png", ".webp"}:
        with Image.open(path) as im:
            w, h = im.size
            has_alpha = "A" in im.getbands()
        return {"width": int(w), "height": int(h), "duration_s": 0.0, "fps": 0.0, "has_alpha": bool(has_alpha), "kind": "image"}

    try:
        res = subprocess.run(
            [
                FFPROBE, "-v", "error", "-select_streams", "v:0",
                "-show_entries", "stream=width,height,r_frame_rate,pix_fmt",
                "-show_entries", "format=duration",
                "-of", "json", str(path),
            ],
            capture_output=True, text=True, check=True,
        )
        data = json.loads(res.stdout or "{}")
        st = (data.get("streams") or [{}])[0]
        fmt = data.get("format") or {}
        r_str = str(st.get("r_frame_rate", "30/1"))
        if "/" in r_str:
            num, den = r_str.split("/", 1)
            fps = float(num) / max(1.0, float(den))
        else:
            fps = float(r_str)
        pix = str(st.get("pix_fmt", ""))
        return {
            "width": int(st.get("width", 1920)),
            "height": int(st.get("height", 1080)),
            "duration_s": round(float(fmt.get("duration", 0.0) or 0.0), 3),
            "fps": round(fps, 2),
            "has_alpha": ("rgba" in pix or "argb" in pix or "yuva" in pix),
            "kind": "video",
        }
    except Exception:
        return {"width": 1920, "height": 1080, "duration_s": 0.0, "fps": 30.0, "has_alpha": False, "kind": "video"}


def _infer_overlay_metadata(path: pathlib.Path, visual_lib: pathlib.Path, meta: dict[str, Any]) -> dict[str, Any]:
    rel = path.relative_to(visual_lib)
    parts = [p.lower() for p in rel.parts]
    top = parts[0] if len(parts) > 1 else "misc"
    low = path.stem.lower()

    if meta.get("has_alpha") or "_alpha" in low:
        blend_mode = "alpha"
    elif "grain" in low or top == "textures":
        blend_mode = "softlight"
    elif "tv_rusak" in low or "stand_by" in low or top == "bumpers":
        blend_mode = "opaque_bumper"
    elif "_bs" in low or "film_burn" in low or "light_leak" in low or top == "transitions":
        blend_mode = "screen"
    elif "_gs" in low or "green_screen" in low or "greenscreen" in top or "speed_lines" in low:
        blend_mode = "chroma_green"
    else:
        blend_mode = "alpha" if path.suffix.lower() in {".png", ".webp", ".mov"} else "chroma_green"

    tags = [top, blend_mode]
    for kw in ("grain", "35mm", "light", "leak", "burn", "tv", "smpte", "anime", "speedlines", "speed_lines",
               "explosion", "nangis", "shocking", "ishowspeed", "jojo", "indo", "meme", "bumper"):
        if kw in low and kw not in tags:
            tags.append(kw)

    slug = re.sub(r"[^a-z0-9]+", "-", low).strip("-") or "overlay"
    return {
        "id": f"vis/{top}/{slug}",
        "category": top,
        "blend_mode": blend_mode,
        "abs_path": str(path).replace("\\", "/"),
        "rel_path": str(rel).replace("\\", "/"),
        "tags": tags,
        **meta,
    }


def build_visual_overlay_index(
    visual_lib: pathlib.Path = VISUAL_LIB,
    out_index: pathlib.Path = OUT_INDEX,
) -> dict[str, Any]:
    """Scan visual_lib, probe all visual overlays, and save studio_kit/visual_overlay_index.json."""
    ensure_dropin_folders(visual_lib)
    items: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for p in sorted(visual_lib.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in VIDEO_EXTS:
            continue
        rel_parts = p.relative_to(visual_lib).parts
        if rel_parts and rel_parts[0].startswith("_"):
            continue
        if "_tmp_" in p.name:
            continue
        probe = _probe_media(p)
        entry = _infer_overlay_metadata(p, visual_lib, probe)
        if entry["id"] in seen_ids:
            entry["id"] = f"{entry['id']}-{len(seen_ids)}"
        seen_ids.add(entry["id"])
        items.append(entry)

    by_cat: dict[str, int] = {}
    by_mode: dict[str, int] = {}
    for it in items:
        by_cat[it["category"]] = by_cat.get(it["category"], 0) + 1
        by_mode[it["blend_mode"]] = by_mode.get(it["blend_mode"], 0) + 1

    payload = {
        "version": 1,
        "visual_library_dir": str(visual_lib).replace("\\", "/"),
        "total_overlays": len(items),
        "by_category": by_cat,
        "by_blend_mode": by_mode,
        "overlays": items,
    }
    out_index.parent.mkdir(parents=True, exist_ok=True)
    out_index.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def search_overlays(
    query: str = "",
    *,
    category: str | None = None,
    blend_mode: str | None = None,
    limit: int = 12,
    index_path: pathlib.Path = OUT_INDEX,
) -> list[dict[str, Any]]:
    """Query indexed overlays from studio_kit/visual_overlay_index.json."""
    if not index_path.exists():
        return []
    data = json.loads(index_path.read_text(encoding="utf-8"))
    q = query.strip().lower()
    toks = [t for t in re.split(r"[\s/_-]+", q) if t]
    scored: list[tuple[float, dict[str, Any]]] = []
    for ov in data.get("overlays", []):
        if category and ov.get("category") != category:
            continue
        if blend_mode and ov.get("blend_mode") != blend_mode:
            continue
        hay = " ".join([
            str(ov.get("id", "")),
            str(ov.get("category", "")),
            str(ov.get("blend_mode", "")),
            " ".join(ov.get("tags", [])),
        ]).lower()
        if not q:
            score = 1.0
        elif q in hay:
            score = 5.0
        else:
            hits = sum(1 for tok in toks if tok in hay)
            if hits == 0:
                continue
            score = 2.0 * hits / max(len(toks), 1)
        scored.append((score, ov))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [item for _, item in scored[:limit]]


def build_overlay_ffmpeg_filter(
    overlay_meta: dict[str, Any] | str,
    *,
    base_label: str = "base",
    ov_input_idx: int = 1,
    out_label: str = "vout",
    width: int = 1920,
    height: int = 1080,
    fps: int = 30,
    opacity: float = 0.85,
    t_start: float = 0.0,
    dur_s: float | None = None,
    scale_frac: float = 1.0,
    pos_xy: tuple[str, str] = ("(W-w)/2", "(H-h)/2"),
) -> str:
    """Build ready-to-wire FFmpeg filter_complex string for softlight, screen, chroma_green, alpha, or opaque_bumper."""
    if isinstance(overlay_meta, str):
        hits = search_overlays(overlay_meta, limit=1)
        if not hits:
            cand = pathlib.Path(overlay_meta)
            meta = {"blend_mode": "chroma_green", "abs_path": str(cand)}
        else:
            meta = hits[0]
    else:
        meta = overlay_meta

    mode = str(meta.get("blend_mode", "alpha"))
    op = max(0.05, min(1.0, float(opacity)))
    sw = max(32, int(round(width * scale_frac)) // 2 * 2)
    sh = max(32, int(round(height * scale_frac)) // 2 * 2)
    t_end = (t_start + float(dur_s)) if dur_s is not None else 9999.0
    enable_expr = f"enable='between(t,{t_start:.3f},{t_end:.3f})'" if dur_s is not None else ""
    ov_lbl = f"ov_{ov_input_idx}"
    base_safe = re.sub(r"[^a-zA-Z0-9_]", "_", base_label)

    if mode == "softlight":
        prep = (
            f"[{ov_input_idx}:v]fps={fps},scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},setsar=1,format=gbrp[{ov_lbl}];"
        )
        en = f":{enable_expr}" if enable_expr else ""
        return (
            prep
            + f"[{base_label}]format=gbrp[{base_safe}_rgb];"
            + f"[{base_safe}_rgb][{ov_lbl}]blend=all_mode=softlight:all_opacity={op:.2f}:shortest=1{en},"
            + f"scale=out_range=tv,format=yuv420p[{out_label}]"
        )

    if mode == "screen":
        prep = (
            f"[{ov_input_idx}:v]fps={fps},scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},setsar=1,setpts=PTS+{t_start:.3f}/TB,format=gbrp[{ov_lbl}];"
        )
        en = f":{enable_expr}" if enable_expr else ""
        return (
            prep
            + f"[{base_label}]format=gbrp[{base_safe}_rgb];"
            + f"[{base_safe}_rgb][{ov_lbl}]blend=all_mode=screen:all_opacity={op:.2f}:shortest=1{en},"
            + f"scale=out_range=tv,format=yuv420p[{out_label}]"
        )

    if mode == "chroma_green":
        en = f":{enable_expr}" if enable_expr else ""
        px, py = pos_xy
        return (
            f"[{ov_input_idx}:v]fps={fps},scale={sw}:{sh}:force_original_aspect_ratio=decrease,"
            f"colorkey=0x00D800:0.30:0.12,despill=green,format=rgba,"
            f"colorchannelmixer=aa={op:.2f},setpts=PTS+{t_start:.3f}/TB[{ov_lbl}];"
            f"[{base_label}][{ov_lbl}]overlay=x={px}:y={py}:eof_action=pass:format=auto{en},"
            f"format=yuv420p[{out_label}]"
        )

    if mode == "opaque_bumper":
        en = f":{enable_expr}" if enable_expr else ""
        return (
            f"[{ov_input_idx}:v]fps={fps},scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},setsar=1,setpts=PTS+{t_start:.3f}/TB,format=yuv420p[{ov_lbl}];"
            f"[{base_label}][{ov_lbl}]overlay=x=0:y=0:eof_action=pass{en},format=yuv420p[{out_label}]"
        )

    # Default: true RGBA alpha overlay
    en = f":{enable_expr}" if enable_expr else ""
    px, py = pos_xy
    return (
        f"[{ov_input_idx}:v]fps={fps},scale={sw}:{sh}:force_original_aspect_ratio=decrease,"
        f"format=rgba,colorchannelmixer=aa={op:.2f},setpts=PTS+{t_start:.3f}/TB[{ov_lbl}];"
        f"[{base_label}][{ov_lbl}]overlay=x={px}:y={py}:eof_action=pass:format=auto{en},"
        f"format=yuv420p[{out_label}]"
    )


def build_contact_sheet(
    visual_lib: pathlib.Path = VISUAL_LIB,
    out_jpg: pathlib.Path = ROOT / "studio_kit" / "renders" / "visual_overlays_proof_sheet.jpg",
) -> pathlib.Path:
    """Render a compact visual proof grid showing 1 mid-frame per asset in VISUAL_LIB."""
    idx_data = build_visual_overlay_index(visual_lib)
    overlays = idx_data.get("overlays", [])
    tiles: list[Image.Image] = []
    font = _load_pil_font(20)
    tw, th = 480, 270
    for ov in overlays:
        p = pathlib.Path(ov["abs_path"])
        tile = Image.new("RGB", (tw, th), (24, 24, 27))
        if ov["kind"] == "image":
            try:
                im = Image.open(p).convert("RGBA").resize((tw, th), Image.Resampling.LANCZOS)
                bg = Image.new("RGBA", (tw, th), (28, 30, 36, 255))
                tile = Image.alpha_composite(bg, im).convert("RGB")
            except Exception:
                pass
        elif ov.get("has_alpha") or p.suffix.lower() == ".mov":
            # Composite RGBA frame onto dark charcoal via FFmpeg so alpha geometry renders visibly
            try:
                cmd = [
                    FFMPEG, "-v", "error", "-i", str(p),
                    "-vf", f"select=eq(n\\,6),scale={tw}:{th}",
                    "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgba", "-",
                ]
                raw = subprocess.check_output(cmd)
                if len(raw) >= tw * th * 4:
                    fg = Image.frombytes("RGBA", (tw, th), raw[: tw * th * 4])
                    bg = Image.new("RGBA", (tw, th), (24, 26, 32, 255))
                    tile = Image.alpha_composite(bg, fg).convert("RGB")
            except Exception:
                pass
        else:
            cap = cv2.VideoCapture(str(p))
            n_fr = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            best_frame = None
            best_score = -1.0
            # Sample candidate positions to capture peak action / non-blank frame cleanly
            fracs = (0.12, 0.25, 0.40, 0.55, 0.72, 0.85, 0.92) if n_fr > 6 else (0.0,)
            for fr_frac in fracs:
                target_f = max(0, min(max(0, n_fr - 1), int(round(n_fr * fr_frac))))
                cap.set(cv2.CAP_PROP_POS_FRAMES, target_f)
                ok, frame = cap.read()
                if not ok or frame is None:
                    continue
                score = float(np.std(cv2.resize(frame, (80, 45)).astype(np.float32)))
                if score > best_score:
                    best_score = score
                    best_frame = frame
            cap.release()
            if best_frame is not None:
                rgb = cv2.cvtColor(cv2.resize(best_frame, (tw, th)), cv2.COLOR_BGR2RGB)
                tile = Image.fromarray(rgb)
        d = ImageDraw.Draw(tile)
        d.rectangle([0, th - 34, tw, th], fill=(12, 12, 14))
        d.text((10, th - 27), f"{p.stem} [{ov['blend_mode']}]", font=font, fill=(248, 250, 252))
        tiles.append(tile)

    cols = 3
    rows = max(1, (len(tiles) + cols - 1) // cols)
    sheet = Image.new("RGB", (cols * tw, rows * th), (15, 15, 18))
    for i, tile in enumerate(tiles):
        r, c = divmod(i, cols)
        sheet.paste(tile, (c * tw, r * th))
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_jpg, quality=92)
    return out_jpg


def main() -> int:
    ap = argparse.ArgumentParser(description="AGY Local Visual Overlay Library Generator & Indexer")
    ap.add_argument("--generate-all", action="store_true", help="Generate all 4 core procedural overlays")
    ap.add_argument("--build-index", action="store_true", help="Build visual_overlay_index.json")
    ap.add_argument("--proof-sheet", action="store_true", help="Build visual_overlays_proof_sheet.jpg")
    args = ap.parse_args()

    if args.generate_all:
        outs = generate_all_procedural_overlays()
        print("GENERATED:", [str(p) for p in outs])
    if args.build_index or not (args.generate_all or args.proof_sheet):
        res = build_visual_overlay_index()
        print(json.dumps({"total_overlays": res["total_overlays"], "by_category": res["by_category"], "by_blend_mode": res["by_blend_mode"]}, indent=2))
    if args.proof_sheet:
        ps = build_contact_sheet()
        print("PROOF_SHEET:", str(ps))
    return 0


if __name__ == "__main__":
    sys.exit(main())
