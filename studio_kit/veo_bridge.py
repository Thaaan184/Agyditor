"""Google Flow Veo 3.1 Hybrid Transition Bridge & Local Seam-Welding Engine.

Connects local AGY studio footage prep and seamless post-welding with pre-logged-in
Google Flow (Chrome DevTools MCP --autoConnect) under strict user credit gating:

1. Decision Router: routes camera-physics transitions (The WHIP, The CRASH, The ROLL)
   to $0 local slide_ramp_engine.py first, reserving Veo 3.1 (Frames to Video) for
   environment/geometry morphs (The SET, The SEAMLESS, The ARC).
2. Deterministic Local Prep (prepare_bridge): probes clips, extracts lossless matched-aspect
   boundary PNGs (Clip A last frame + Clip B first frame), generates a 2-panel side-by-side
   preview JPEG, builds a camera-physics prompt, and emits a manifest with explicit
   requires_user_approval=True credit gate.
3. Seamless Local Welding (stitch_bridge): detects and trims frozen duplicate entry/exit
   frames from downloaded Veo MP4s, remaps the bridge through a bell/S-curve velocity ramp
   with optional OpenCV DISOpticalFlow RSMB blur, optionally applies unified .cube LUT
   color grading across the whole sequence, and renders a 6-panel seam_audit_sheet.jpg.
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import subprocess
import sys
from typing import Any

import cv2
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
FFMPEG = str(ROOT / "bin" / "ffmpeg.exe")
FFPROBE = str(ROOT / "bin" / "ffprobe.exe")
STUDIO_DIR = ROOT / "studio_kit"
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

import color_grade  # noqa: E402
import slide_ramp_engine as sre  # noqa: E402

LOCAL_FREE_TRANSITIONS = {"the_whip", "the_crash", "the_roll"}
VEO_GENERATIVE_TRANSITIONS = {"the_set", "the_seamless", "the_arc"}

# Approximate Google Flow UI credit consumption per generation (for budget warning only)
FLOW_CREDIT_ESTIMATES = {
    "veo_3_1_lite": 10,
    "veo_3_1_fast": 20,
    "veo_3_1_quality": 100,
}

BRIDGE_STYLE_PROMPTS: dict[str, str] = {
    "the_set": (
        "Locked-off camera focused sharply on the main subject from the opening frame while the surrounding "
        "room environment, architecture, and practical lighting transform smoothly into the exact ending frame "
        "location, maintaining realistic clothing, facial identity, and shadows, zero on-screen text."
    ),
    "the_seamless": (
        "Smooth single-take continuous camera push passing naturally through the foreground frame into the "
        "exact geometry, framing, and lighting of the final frame like an unbroken physical camera move, "
        "natural motion blur, zero cuts, zero text."
    ),
    "the_arc": (
        "Smooth orbital 180-degree camera arc circling steadily around the central subject while revealing "
        "the new scene and lighting of the final frame cleanly, true parallax depth, subtle shutter blur, zero text."
    ),
    "the_crash": (
        "Fast foreground vehicle or architectural object whips rapidly across the lens close to camera, "
        "wiping naturally from the opening scene into the exact framing and lighting of the ending frame."
    ),
    "the_whip": (
        "Fast horizontal whip-pan accelerating smoothly out of the first frame and decelerating cleanly into "
        "the exact framing of the ending frame with natural directional shutter blur, zero text."
    ),
    "the_roll": (
        "Smooth 360-degree barrel-roll camera rotation pivoting around the optical center from the first "
        "frame straight into the exact framing of the ending frame, crisp edges, zero text."
    ),
}


def _norm_style(style: str) -> str:
    tok = (style or "the_arc").strip().lower().replace("-", "_").replace(" ", "_")
    if tok in ("whip", "crash", "roll", "set", "seamless", "arc"):
        tok = f"the_{tok}"
    return tok


def route_transition_engine(
    style: str,
    *,
    same_location: bool = False,
    relighting_required: bool = False,
) -> dict[str, Any]:
    """Decide whether a transition runs $0 locally via slide_ramp/rotoscope or needs Google Flow Veo 3.1."""
    norm = _norm_style(style)
    if norm in LOCAL_FREE_TRANSITIONS:
        return {
            "style": norm,
            "engine": "local_free",
            "module": "studio_kit/slide_ramp_engine.py + studio_kit/rotoscope_engine.py",
            "requires_veo_credits": False,
            "reason": "Camera physics, occlusion matte, or 360 barrel roll renders cleanly at $0 locally.",
        }
    if norm == "the_set":
        if same_location or not relighting_required:
            return {
                "style": norm,
                "engine": "local_free",
                "module": "studio_kit/rotoscope_engine.py + studio_kit/color_grade.py",
                "requires_veo_credits": False,
                "reason": "Local RVM/SAM2 rotoscoping + clean background replacement handles The SET at $0 without Flow credits.",
            }
        return {
            "style": norm,
            "engine": "google_flow_veo_3_1",
            "module": "studio_kit/veo_bridge.py + chrome-devtools-mcp",
            "requires_veo_credits": True,
            "reason": "Dramatic relighting/reflection morph across mismatched rooms justifies Google Flow Veo 3.1.",
        }
    if norm in VEO_GENERATIVE_TRANSITIONS:
        return {
            "style": norm,
            "engine": "google_flow_veo_3_1",
            "module": "studio_kit/veo_bridge.py + chrome-devtools-mcp",
            "requires_veo_credits": True,
            "reason": "Transition invents unseen 3D camera path or set geometry between Clip A and Clip B.",
        }
    return {
        "style": norm,
        "engine": "google_flow_veo_3_1",
        "module": "studio_kit/veo_bridge.py + chrome-devtools-mcp",
        "requires_veo_credits": True,
        "reason": "Custom generative endpoint bridge via Frames to Video (requires user credit approval).",
    }


def probe_video(path: str | pathlib.Path) -> dict[str, Any]:
    p = pathlib.Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Video not found: {p}")
    res = subprocess.run(
        [
            FFPROBE,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,r_frame_rate,avg_frame_rate,nb_frames:format=duration",
            "-of",
            "json",
            str(p),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    info = json.loads(res.stdout)
    st = (info.get("streams") or [{}])[0]
    rate_str = st.get("avg_frame_rate") or st.get("r_frame_rate") or "30/1"
    if "/" in rate_str:
        num, den = rate_str.split("/", 1)
        fps = float(num) / max(1.0, float(den))
    else:
        fps = float(rate_str)
    dur = float((info.get("format") or {}).get("duration") or 0.0)
    return {
        "path": str(p.resolve()),
        "width": int(st.get("width") or 1920),
        "height": int(st.get("height") or 1080),
        "fps": round(fps, 3),
        "duration_s": round(dur, 4),
    }


def extract_boundary_frame(
    video_path: str | pathlib.Path,
    *,
    which: str,
    width: int,
    height: int,
    out_png: str | pathlib.Path,
) -> pathlib.Path:
    """Extract lossless cover-cropped boundary frame ('first' or 'last') for Veo Frames to Video."""
    src = pathlib.Path(video_path)
    out = pathlib.Path(out_png)
    out.parent.mkdir(parents=True, exist_ok=True)
    vf = (
        f"scale={int(width)}:{int(height)}:force_original_aspect_ratio=increase,"
        f"crop={int(width)}:{int(height)},setsar=1"
    )
    if which == "first":
        cmd = [FFMPEG, "-y", "-v", "error", "-i", str(src), "-vf", vf, "-frames:v", "1", str(out)]
        subprocess.run(cmd, check=True)
        return out

    # Last frame: seek near EOF cleanly then keep the very final decoded frame via OpenCV/FFmpeg
    probe = probe_video(src)
    tail_ss = max(0.0, float(probe["duration_s"]) - 0.5)
    cap = cv2.VideoCapture(str(src))
    try:
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if total > 0:
            cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, total - 1))
        ok, frame = cap.read()
        if not ok:
            cap.set(cv2.CAP_PROP_POS_MSEC, tail_ss * 1000.0)
            last_good = None
            while True:
                ok_loop, f_loop = cap.read()
                if not ok_loop:
                    break
                last_good = f_loop
            frame = last_good
        if frame is None:
            raise RuntimeError(f"Failed to read last frame from {src}")
    finally:
        cap.release()

    # Exact aspect-fill center crop to (width, height)
    sh, sw = frame.shape[:2]
    scale = max(float(width) / max(1, sw), float(height) / max(1, sh))
    rw = max(int(width), int(round(sw * scale)))
    rh = max(int(height), int(round(sh * scale)))
    resized = cv2.resize(frame, (rw, rh), interpolation=cv2.INTER_CUBIC)
    x0 = max(0, (rw - int(width)) // 2)
    y0 = max(0, (rh - int(height)) // 2)
    cropped = resized[y0 : y0 + int(height), x0 : x0 + int(width)]
    cv2.imwrite(str(out), cropped)
    return out


def _write_endpoints_preview(start_png: pathlib.Path, end_png: pathlib.Path, preview_jpg: pathlib.Path) -> pathlib.Path:
    a = cv2.imread(str(start_png))
    b = cv2.imread(str(end_png))
    if a is None or b is None:
        raise RuntimeError("Could not read endpoint PNGs for preview")
    tw = 540
    th = max(240, int(round(tw * (a.shape[0] / max(1, a.shape[1])))))
    a_rs = cv2.resize(a, (tw, th), interpolation=cv2.INTER_AREA)
    b_rs = cv2.resize(b, (tw, th), interpolation=cv2.INTER_AREA)
    for img, lbl in ((a_rs, "START (Clip A Last)"), (b_rs, "END (Clip B First)")):
        cv2.rectangle(img, (10, 10), (265, 42), (18, 18, 22), -1)
        cv2.putText(img, lbl, (18, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (245, 240, 232), 2, cv2.LINE_AA)
    gap = np.full((th, 12, 3), (24, 24, 27), dtype=np.uint8)
    sheet = np.hstack([a_rs, gap, b_rs])
    preview_jpg.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(preview_jpg), sheet, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
    return preview_jpg


def prepare_bridge(
    clip_a: str | pathlib.Path,
    clip_b: str | pathlib.Path,
    out_dir: str | pathlib.Path,
    *,
    style: str = "the_arc",
    bridge_id: str = "bridge_01",
    width: int | None = None,
    height: int | None = None,
    fps: float | None = None,
    subject_hint: str = "",
    custom_prompt: str = "",
    tier: str = "veo_3_1_fast",
) -> dict[str, Any]:
    """Prepare endpoint PNGs, preview sheet, prompt, and approval-gated Flow MCP manifest."""
    pa = probe_video(clip_a)
    pb = probe_video(clip_b)
    w = int(width or pa["width"])
    h = int(height or pa["height"])
    target_fps = float(fps or pa["fps"] or 30.0)
    norm_style = _norm_style(style)
    route = route_transition_engine(norm_style)

    odir = pathlib.Path(out_dir)
    odir.mkdir(parents=True, exist_ok=True)
    start_png = extract_boundary_frame(clip_a, which="last", width=w, height=h, out_png=odir / f"{bridge_id}_start_frame.png")
    end_png = extract_boundary_frame(clip_b, which="first", width=w, height=h, out_png=odir / f"{bridge_id}_end_frame.png")
    preview_jpg = _write_endpoints_preview(start_png, end_png, odir / f"{bridge_id}_endpoints_preview.jpg")

    if custom_prompt.strip():
        prompt_text = custom_prompt.strip()
    else:
        base_prompt = BRIDGE_STYLE_PROMPTS.get(norm_style, BRIDGE_STYLE_PROMPTS["the_arc"])
        hint = subject_hint.strip()
        prompt_text = f"{base_prompt} Subject & scene note: {hint}" if hint else base_prompt

    tier_key = tier if tier in FLOW_CREDIT_ESTIMATES else "veo_3_1_fast"
    est_credits = FLOW_CREDIT_ESTIMATES[tier_key]

    manifest = {
        "bridge_id": bridge_id,
        "style": norm_style,
        "route": route,
        "clip_a": pa,
        "clip_b": pb,
        "target_spec": {"width": w, "height": h, "fps": target_fps},
        "start_frame_png": str(start_png.resolve()),
        "end_frame_png": str(end_png.resolve()),
        "endpoints_preview_jpg": str(preview_jpg.resolve()),
        "prompt": prompt_text,
        "credit_gate": {
            "requires_user_approval": True,
            "tier": tier_key,
            "est_flow_credits": est_credits,
            "note": "Approximate UI estimate only; confirm directly with user before clicking Generate in Google Flow.",
        },
        "chrome_mcp_steps": [
            "1. list_pages -> select pre-logged-in Google Flow tab (pause immediately if login or CAPTCHA appears).",
            "2. take_snapshot -> select Video / Frames to Video mode and target model (Veo 3.1 Fast or Quality).",
            f"3. upload_file -> upload Start Frame: {start_png.resolve()}",
            f"4. upload_file -> upload End Frame: {end_png.resolve()}",
            "5. fill -> paste the approved transition prompt above.",
            "6. PAUSE for explicit user credit approval -> after ACC, click Generate, wait for completion, and save MP4.",
        ],
    }
    manifest_path = odir / f"{bridge_id}_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    manifest["manifest_path"] = str(manifest_path.resolve())
    return manifest


def _read_normalized_frames(
    video_path: str | pathlib.Path,
    width: int,
    height: int,
    target_fps: float,
) -> list[np.ndarray]:
    probe = probe_video(video_path)
    cap = cv2.VideoCapture(str(video_path))
    raw: list[np.ndarray] = []
    try:
        while True:
            ok, f = cap.read()
            if not ok:
                break
            sh, sw = f.shape[:2]
            if sw != width or sh != height:
                sc = max(float(width) / max(1, sw), float(height) / max(1, sh))
                rw = max(width, int(round(sw * sc)))
                rh = max(height, int(round(sh * sc)))
                rs = cv2.resize(f, (rw, rh), interpolation=cv2.INTER_CUBIC)
                x0 = max(0, (rw - width) // 2)
                y0 = max(0, (rh - height) // 2)
                f = rs[y0 : y0 + height, x0 : x0 + width]
            raw.append(f)
    finally:
        cap.release()
    if not raw:
        raise RuntimeError(f"Decoded 0 frames from {video_path}")
    src_fps = float(probe["fps"] or target_fps)
    if abs(src_fps - target_fps) <= 0.6:
        return raw
    dur = len(raw) / max(1.0, src_fps)
    out_n = max(1, int(round(dur * target_fps)))
    return [raw[min(len(raw) - 1, int(round(i * (len(raw) - 1) / max(1, out_n - 1))))] for i in range(out_n)]


def detect_static_seam_trim(
    veo_frames: list[np.ndarray],
    start_frame_png: str | pathlib.Path | None = None,
    end_frame_png: str | pathlib.Path | None = None,
    *,
    fps: float = 30.0,
    max_trim_s: float = 0.45,
    diff_thresh: float = 3.5,
) -> dict[str, int]:
    """Detect frozen duplicate frames at Veo entry/exit compared to boundary frames."""
    total = len(veo_frames)
    max_trim_each = max(0, min(total // 3, int(round(max_trim_s * fps))))

    def _small_gray(bgr: np.ndarray) -> np.ndarray:
        return cv2.resize(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), (160, 90), interpolation=cv2.INTER_AREA).astype(np.float32)

    trim_in = 0
    if max_trim_each > 0 and total > 10:
        ref_start = None
        if start_frame_png and pathlib.Path(start_frame_png).exists():
            img = cv2.imread(str(start_frame_png))
            if img is not None:
                ref_start = _small_gray(img)
        if ref_start is None:
            ref_start = _small_gray(veo_frames[0])
        for idx in range(min(max_trim_each, total - 8)):
            mae = float(np.mean(np.abs(_small_gray(veo_frames[idx]) - ref_start)))
            if mae <= diff_thresh:
                trim_in = idx + 1
            else:
                break

    trim_out = 0
    remaining = total - trim_in
    if max_trim_each > 0 and remaining > 10:
        ref_end = None
        if end_frame_png and pathlib.Path(end_frame_png).exists():
            img = cv2.imread(str(end_frame_png))
            if img is not None:
                ref_end = _small_gray(img)
        if ref_end is None:
            ref_end = _small_gray(veo_frames[-1])
        for step in range(min(max_trim_each, remaining - 8)):
            idx = total - 1 - step
            mae = float(np.mean(np.abs(_small_gray(veo_frames[idx]) - ref_end)))
            if mae <= diff_thresh:
                trim_out = step + 1
            else:
                break

    # Always preserve at least 8 interior motion frames
    if total - trim_in - trim_out < 8:
        trim_in = min(trim_in, max(0, (total - 8) // 2))
        trim_out = min(trim_out, max(0, total - 8 - trim_in))

    return {"trim_in_frames": int(trim_in), "trim_out_frames": int(trim_out), "total_frames": int(total)}


def _remap_bell_ramp(frames: list[np.ndarray], out_frames: int, *, peak_mult: float = 3.2) -> tuple[list[np.ndarray], list[float]]:
    """Remap interior Veo bridge frames with gentle acceleration into peak mid-motion and smooth settle."""
    n = max(4, int(out_frames))
    if len(frames) <= 2:
        return [frames[0]] * n, [0.0] * n
    vels = []
    for i in range(n):
        u = i / max(1, n - 1)
        bell = math.sin(math.pi * u) ** 1.4
        vels.append(1.0 + (float(peak_mult) - 1.0) * bell)
    cum = np.cumsum(np.array(vels, dtype=np.float64))
    cum = cum - cum[0]
    span = max(1e-6, float(cum[-1]))
    out: list[np.ndarray] = []
    norm_vels: list[float] = []
    for i in range(n):
        idx = min(len(frames) - 1, int(round((cum[i] / span) * (len(frames) - 1))))
        out.append(frames[idx].copy())
        norm_vels.append(float((vels[i] - 1.0) / max(1e-6, peak_mult - 1.0)))
    return out, norm_vels


def _write_seam_audit_sheet(
    frames_a: list[np.ndarray],
    bridge_frames: list[np.ndarray],
    frames_b: list[np.ndarray],
    out_jpg: pathlib.Path,
) -> pathlib.Path:
    picks = [
        ("A -2f", frames_a[max(0, len(frames_a) - 3)]),
        ("A last", frames_a[-1]),
        ("Veo in", bridge_frames[0]),
        ("Veo mid", bridge_frames[len(bridge_frames) // 2]),
        ("Veo out", bridge_frames[-1]),
        ("B first", frames_b[0]),
    ]
    tw = 320
    th = max(180, int(round(tw * (picks[0][1].shape[0] / max(1, picks[0][1].shape[1])))))
    tiles = []
    for lbl, img in picks:
        t = cv2.resize(img, (tw, th), interpolation=cv2.INTER_AREA)
        cv2.rectangle(t, (6, 6), (128, 30), (18, 18, 22), -1)
        cv2.putText(t, lbl, (12, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (245, 240, 232), 1, cv2.LINE_AA)
        tiles.append(t)
    row1 = np.hstack(tiles[:3])
    row2 = np.hstack(tiles[3:])
    sheet = np.vstack([row1, row2])
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_jpg), sheet, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
    return out_jpg


def stitch_bridge(
    clip_a: str | pathlib.Path,
    veo_mp4: str | pathlib.Path,
    clip_b: str | pathlib.Path,
    out_mp4: str | pathlib.Path,
    *,
    start_frame_png: str | pathlib.Path | None = None,
    end_frame_png: str | pathlib.Path | None = None,
    target_bridge_s: float = 1.4,
    speed_ramp_bridge: bool = True,
    apply_rsmb: bool = True,
    lut_preset: str | None = None,
    audit_sheet_path: str | pathlib.Path | None = None,
) -> dict[str, Any]:
    """Trim static entry/exit frames from Veo MP4, ramp + RSMB bridge, weld A->Veo->B, and write audit sheet."""
    pa = probe_video(clip_a)
    w = int(pa["width"])
    h = int(pa["height"])
    fps = float(pa["fps"] or 30.0)

    frames_a = _read_normalized_frames(clip_a, w, h, fps)
    veo_raw = _read_normalized_frames(veo_mp4, w, h, fps)
    frames_b = _read_normalized_frames(clip_b, w, h, fps)

    trim_info = detect_static_seam_trim(
        veo_raw,
        start_frame_png=start_frame_png,
        end_frame_png=end_frame_png,
        fps=fps,
    )
    end_slice = len(veo_raw) - trim_info["trim_out_frames"]
    bridge_core = veo_raw[trim_info["trim_in_frames"] : end_slice]

    if speed_ramp_bridge:
        out_n = max(8, int(round(float(target_bridge_s) * fps)))
        bridge_out, norm_vels = _remap_bell_ramp(bridge_core, out_n, peak_mult=2.8)
    else:
        bridge_out = [f.copy() for f in bridge_core]
        norm_vels = [math.sin(math.pi * (i / max(1, len(bridge_out) - 1))) for i in range(len(bridge_out))]

    if apply_rsmb and len(bridge_out) >= 3:
        rsmb_frames: list[np.ndarray] = [bridge_out[0]]
        for i in range(1, len(bridge_out)):
            nv = norm_vels[i]
            if nv > 0.25:
                rsmb_frames.append(
                    sre.apply_optical_flow_rsmb(
                        bridge_out[i - 1],
                        bridge_out[i],
                        strength=0.45 * nv,
                        num_samples=5,
                    )
                )
            else:
                rsmb_frames.append(bridge_out[i])
        bridge_out = rsmb_frames

    out_path = pathlib.Path(out_mp4)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet_path = pathlib.Path(audit_sheet_path) if audit_sheet_path else out_path.with_name(f"{out_path.stem}_seam_audit.jpg")
    _write_seam_audit_sheet(frames_a, bridge_out, frames_b, sheet_path)

    all_frames = [*frames_a, *bridge_out, *frames_b]
    tmp_raw = out_path.with_name(f".{out_path.stem}_raw_tmp.mp4")

    cmd_enc = [
        FFMPEG,
        "-y",
        "-v",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{w}x{h}",
        "-r",
        f"{fps}",
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "17",
        "-pix_fmt",
        "yuv420p",
        str(tmp_raw if lut_preset else out_path),
    ]
    proc = subprocess.Popen(cmd_enc, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        assert proc.stdin is not None
        for fr in all_frames:
            proc.stdin.write(fr.tobytes())
    finally:
        if proc.stdin:
            proc.stdin.close()
        stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        rc = proc.wait()
        if rc != 0:
            tmp_raw.unlink(missing_ok=True)
            raise RuntimeError(f"FFmpeg bridge encode failed ({rc}): {stderr}")

    if lut_preset:
        try:
            grade_graph = f"[0:v]null[src];{color_grade.build_ffmpeg_grade_chain(lut_preset, in_label='src', out_label='graded')}"
            subprocess.run(
                [
                    FFMPEG,
                    "-y",
                    "-v",
                    "error",
                    "-i",
                    str(tmp_raw),
                    "-filter_complex",
                    grade_graph,
                    "-map",
                    "[graded]",
                    "-c:v",
                    "libx264",
                    "-preset",
                    "medium",
                    "-crf",
                    "16",
                    "-pix_fmt",
                    "yuv420p",
                    str(out_path),
                ],
                check=True,
            )
        finally:
            tmp_raw.unlink(missing_ok=True)

    return {
        "out_mp4": str(out_path.resolve()),
        "seam_audit_sheet": str(sheet_path.resolve()),
        "trim_info": trim_info,
        "bridge_frames_out": len(bridge_out),
        "total_frames": len(all_frames),
        "duration_s": round(len(all_frames) / max(1.0, fps), 3),
        "lut_preset": lut_preset,
    }


def _main() -> None:
    parser = argparse.ArgumentParser(description="AGY Local <-> Google Flow Veo 3.1 Transition Bridge")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_prep = sub.add_parser("prepare", help="Extract endpoint frames & build approval-gated manifest")
    p_prep.add_argument("clip_a")
    p_prep.add_argument("clip_b")
    p_prep.add_argument("out_dir")
    p_prep.add_argument("--style", default="the_arc")
    p_prep.add_argument("--bridge-id", default="bridge_01")
    p_prep.add_argument("--subject-hint", default="")
    p_prep.add_argument("--tier", default="veo_3_1_fast")

    p_stitch = sub.add_parser("stitch", help="Trim static seams, speed-ramp, and weld Clip A -> Veo MP4 -> Clip B")
    p_stitch.add_argument("clip_a")
    p_stitch.add_argument("veo_mp4")
    p_stitch.add_argument("clip_b")
    p_stitch.add_argument("out_mp4")
    p_stitch.add_argument("--start-frame", default=None)
    p_stitch.add_argument("--end-frame", default=None)
    p_stitch.add_argument("--target-bridge-s", type=float, default=1.4)
    p_stitch.add_argument("--lut-preset", default=None)

    args = parser.parse_args()
    if args.cmd == "prepare":
        res = prepare_bridge(
            args.clip_a,
            args.clip_b,
            args.out_dir,
            style=args.style,
            bridge_id=args.bridge_id,
            subject_hint=args.subject_hint,
            tier=args.tier,
        )
    else:
        res = stitch_bridge(
            args.clip_a,
            args.veo_mp4,
            args.clip_b,
            args.out_mp4,
            start_frame_png=args.start_frame,
            end_frame_png=args.end_frame,
            target_bridge_s=args.target_bridge_s,
            lut_preset=args.lut_preset,
        )
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    _main()
