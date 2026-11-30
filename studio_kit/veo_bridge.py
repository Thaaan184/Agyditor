"""Google Flow Veo 3.1 Micro Frame-Filler & Local Seam-Welding Engine.

Connects local AGY studio footage prep and clean post-welding with pre-logged-in
Google Flow (Chrome DevTools MCP --autoConnect) under strict user credit gating:

1. Decision Router & Continuity Gate (check_filler_eligibility): routes camera-physics
   transitions (The WHIP, The CRASH, The ROLL) and cross-world pairs (different subject
   and space) to $0 local slide_ramp_engine.py first, reserving Veo 3.1 strictly as a
   micro frame-filler (extend_handle, inbetween_filler, motion_vector_bridge).
2. Deterministic Local Prep (prepare_bridge): probes clips, extracts lossless boundary
   PNGs, runs continuity scoring and VFX-prompt auditing, and emits a manifest with
   explicit requires_user_approval=True credit gate plus ready Opsi 2 local fallback.
3. Micro Frame-Filler Welding (stitch_bridge): detects static seams and internal hard
   cuts (detect_internal_hard_cuts), slices only the clean micro window (or remaps a
   tight in-between bridge), applies optional OpenCV DISOpticalFlow RSMB blur and .cube
   LUT grading, and renders a 6-panel seam_audit_sheet.jpg.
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
FILLER_MODES = {"extend_handle", "inbetween_filler", "motion_vector_bridge"}

BANNED_VFX_PROMPT_TERMS = (
    "blooms into",
    "flares across",
    "magically",
    "explodes into",
    "cartoon flame",
    "fireball",
    "morphs into another person",
)

# Approximate Google Flow UI credit consumption per generation (for budget warning only)
FLOW_CREDIT_ESTIMATES = {
    "veo_3_1_lite": 10,
    "veo_3_1_fast": 20,
    "veo_3_1_quality": 100,
}

FILLER_MODE_PROMPTS: dict[str, str] = {
    "extend_handle": (
        "Continue the exact opening frame forward in real time with subtle natural physical camera motion only. "
        "Preserve the exact subject anatomy, face, hands, props, clothing, background architecture, and practical lighting "
        "from the opening frame. Zero extra hands or invented props, zero artificial flames or VFX flares, zero internal cuts, "
        "zero on-screen text."
    ),
    "inbetween_filler": (
        "Generate only the short missing physical camera motion bridging the exact opening frame into the exact ending frame "
        "within the same subject and room geometry. Preserve exact subject anatomy, clothing, props, and practical lighting; "
        "zero extra hands or invented props, zero artificial flames or magic VFX flares, zero internal cuts, zero on-screen text."
    ),
    "motion_vector_bridge": (
        "Carry a continuous unbroken physical camera move along the matching motion trajectory from the exact opening frame "
        "into the exact ending frame across the shared anchor surface. Preserve real-world optics and natural shutter blur; "
        "zero extra hands or invented props, zero artificial VFX flares, zero internal cuts, zero on-screen text."
    ),
}

BRIDGE_STYLE_PROMPTS: dict[str, str] = {
    "the_set": (
        "Locked-off camera focused sharply on the main subject from the opening frame while the surrounding "
        "room environment, architecture, and practical lighting adjust smoothly into the exact ending frame "
        "location, maintaining realistic clothing, facial identity, and shadows, zero extra props, zero internal cuts, zero on-screen text."
    ),
    "the_seamless": (
        "Smooth single-take continuous camera push passing naturally through the foreground frame into the "
        "exact geometry, framing, and lighting of the final frame like an unbroken physical camera move, "
        "natural motion blur, zero invented VFX, zero cuts, zero text."
    ),
    "the_arc": (
        "Smooth orbital 180-degree camera arc circling steadily around the central subject while revealing "
        "the new scene and lighting of the final frame cleanly, true parallax depth, subtle shutter blur, zero extra props, zero cuts, zero text."
    ),
    "the_crash": (
        "Fast foreground vehicle or architectural object whips rapidly across the lens close to camera, "
        "wiping cleanly from the opening scene into the exact framing and lighting of the ending frame."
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


def _norm_filler_mode(filler_mode: str | None) -> str:
    tok = (filler_mode or "inbetween_filler").strip().lower().replace("-", "_").replace(" ", "_")
    return tok if tok in FILLER_MODES else "inbetween_filler"


def _local_option_2_fallback(reason: str) -> dict[str, Any]:
    return {
        "engine": "local_free",
        "module": "studio_kit/slide_ramp_engine.py",
        "technique": "6-frame optical-flow whip/flash or 2.5D parallax ($0, 0 Flow credits)",
        "reason": reason,
    }


def validate_filler_prompt(prompt_text: str) -> dict[str, Any]:
    """Audit Veo prompt for hallucination-prone magic VFX phrases."""
    lower = (prompt_text or "").lower()
    flagged = [term for term in BANNED_VFX_PROMPT_TERMS if term in lower]
    guidance = (
        "Replace magic VFX phrasing with pure physical camera motion and strict prop/anatomy lock."
        if flagged
        else "Prompt keeps physical camera discipline without magic VFX triggers."
    )
    return {"ok": len(flagged) == 0, "flagged_terms": flagged, "guidance": guidance}


def route_transition_engine(
    style: str,
    *,
    same_location: bool = False,
    relighting_required: bool = False,
    same_subject: bool | None = None,
    same_space: bool | None = None,
    shared_anchor: bool | None = None,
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
    if same_subject is False and same_space is False and shared_anchor is False:
        return {
            "style": norm,
            "engine": "local_free",
            "module": "studio_kit/slide_ramp_engine.py",
            "requires_veo_credits": False,
            "reason": "Cross-world clip pair (different subject, room, and anchor) risks AI hallucination and internal hard cuts; use $0 local optical-flow whip/flash instead.",
            "option_2_fallback": _local_option_2_fallback("6-frame DISOpticalFlow whip-zoom + practical exposure flash."),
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
            "reason": "Micro frame-filler bridges unseen 3D camera path or set geometry between anchored Clip A and Clip B.",
        }
    return {
        "style": norm,
        "engine": "google_flow_veo_3_1",
        "module": "studio_kit/veo_bridge.py + chrome-devtools-mcp",
        "requires_veo_credits": True,
        "reason": "Custom micro frame-filler bridge via Frames to Video (requires user credit approval).",
    }


def check_filler_eligibility(
    start_frame_png: str | pathlib.Path,
    end_frame_png: str | pathlib.Path | None = None,
    *,
    filler_mode: str = "inbetween_filler",
    same_subject: bool = False,
    same_space: bool = False,
    shared_anchor: bool = False,
) -> dict[str, Any]:
    """Pre-flight visual and anchor gate determining whether Veo Flow is suited as a micro frame-filler."""
    mode = _norm_filler_mode(filler_mode)
    if mode == "extend_handle" or end_frame_png is None:
        return {
            "eligible": True,
            "filler_mode": "extend_handle",
            "risk": "low",
            "recommended_engine": "google_flow_veo_3_1",
            "recommended_slice_s": [0.5, 1.5],
            "warnings": [],
            "metrics": {"mode": "first_frame_only"},
            "option_2_fallback": _local_option_2_fallback(
                "Local optical-flow slow-mo or 2.5D parallax handle extension in slide_ramp_engine.py."
            ),
        }

    img_a = cv2.imread(str(start_frame_png))
    img_b = cv2.imread(str(end_frame_png))
    if img_a is None or img_b is None:
        raise FileNotFoundError("Could not read start_frame_png or end_frame_png for eligibility check.")

    sm_a = cv2.resize(img_a, (160, 90), interpolation=cv2.INTER_AREA)
    sm_b = cv2.resize(img_b, (160, 90), interpolation=cv2.INTER_AREA)

    hsv_a = cv2.cvtColor(sm_a, cv2.COLOR_BGR2HSV)
    hsv_b = cv2.cvtColor(sm_b, cv2.COLOR_BGR2HSV)
    hist_a = cv2.calcHist([hsv_a], [0, 1], None, [24, 16], [0, 180, 0, 256])
    hist_b = cv2.calcHist([hsv_b], [0, 1], None, [24, 16], [0, 180, 0, 256])
    cv2.normalize(hist_a, hist_a, 0, 1, cv2.NORM_MINMAX)
    cv2.normalize(hist_b, hist_b, 0, 1, cv2.NORM_MINMAX)
    hsv_corr = max(0.0, min(1.0, float(cv2.compareHist(hist_a, hist_b, cv2.HISTCMP_CORREL))))

    gray_a = cv2.cvtColor(sm_a, cv2.COLOR_BGR2GRAY)
    gray_b = cv2.cvtColor(sm_b, cv2.COLOR_BGR2GRAY)
    luma_sim = max(0.0, 1.0 - min(1.0, abs(float(gray_a.mean()) - float(gray_b.mean())) / 128.0))

    k3 = np.ones((3, 3), dtype=np.uint8)
    edge_a = cv2.dilate(cv2.Canny(gray_a, 60, 160), k3) > 0
    edge_b = cv2.dilate(cv2.Canny(gray_b, 60, 160), k3) > 0
    union = int(np.sum(edge_a | edge_b))
    inter = int(np.sum(edge_a & edge_b))
    edge_overlap = float(inter / union) if union > 0 else 0.0

    continuity_score = round(0.45 * hsv_corr + 0.30 * luma_sim + 0.25 * edge_overlap, 3)
    has_declared_anchor = bool(same_subject or same_space or shared_anchor)
    warnings: list[str] = []

    if not has_declared_anchor and continuity_score < 0.45:
        warnings.append(
            f"Cross-world mismatch (continuity_score={continuity_score} < 0.45 and no shared subject/space/anchor): "
            "Veo is likely to hallucinate extra props or insert a mid-clip hard cut."
        )
        return {
            "eligible": False,
            "filler_mode": mode,
            "risk": "high_hallucination",
            "recommended_engine": "local_free",
            "recommended_slice_s": [0.0, 0.0],
            "warnings": warnings,
            "metrics": {
                "continuity_score": continuity_score,
                "hsv_hist_corr": round(hsv_corr, 3),
                "luma_similarity": round(luma_sim, 3),
                "edge_overlap": round(edge_overlap, 3),
                "has_declared_anchor": False,
            },
            "option_2_fallback": _local_option_2_fallback(
                "Use 6-frame DISOpticalFlow whip/zoom + 2-frame practical light flash ($0) instead of spending Flow credits."
            ),
        }

    risk = "low"
    if has_declared_anchor and continuity_score < 0.22:
        risk = "medium_verify_lighting"
        warnings.append(
            f"Low visual continuity ({continuity_score} < 0.22) even with declared anchor; keep slice <= 0.8s and check Opsi 2 if lighting shifts abruptly."
        )

    return {
        "eligible": True,
        "filler_mode": mode,
        "risk": risk,
        "recommended_engine": "google_flow_veo_3_1",
        "recommended_slice_s": [0.35, 1.0],
        "warnings": warnings,
        "metrics": {
            "continuity_score": continuity_score,
            "hsv_hist_corr": round(hsv_corr, 3),
            "luma_similarity": round(luma_sim, 3),
            "edge_overlap": round(edge_overlap, 3),
            "has_declared_anchor": has_declared_anchor,
        },
        "option_2_fallback": _local_option_2_fallback(
            "Local slide_ramp_engine.py optical-flow bridge or rotoscope_engine.py occlusion wipe ($0)."
        ),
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


def _write_single_preview(start_png: pathlib.Path, preview_jpg: pathlib.Path) -> pathlib.Path:
    a = cv2.imread(str(start_png))
    if a is None:
        raise RuntimeError("Could not read start PNG for single-frame preview")
    tw = 540
    th = max(240, int(round(tw * (a.shape[0] / max(1, a.shape[1])))))
    a_rs = cv2.resize(a, (tw, th), interpolation=cv2.INTER_AREA)
    cv2.rectangle(a_rs, (10, 10), (315, 42), (18, 18, 22), -1)
    cv2.putText(a_rs, "START (Extend Handle)", (18, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (245, 240, 232), 2, cv2.LINE_AA)
    preview_jpg.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(preview_jpg), a_rs, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
    return preview_jpg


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
    clip_b: str | pathlib.Path | None,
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
    filler_mode: str = "inbetween_filler",
    same_subject: bool = False,
    same_space: bool = False,
    shared_anchor: bool = False,
) -> dict[str, Any]:
    """Prepare micro frame-filler PNGs, continuity audit, preview, prompt, and approval-gated manifest."""
    mode = _norm_filler_mode(filler_mode)
    if clip_b is None:
        mode = "extend_handle"

    pa = probe_video(clip_a)
    pb = probe_video(clip_b) if clip_b is not None else None
    w = int(width or pa["width"])
    h = int(height or pa["height"])
    target_fps = float(fps or pa["fps"] or 30.0)
    norm_style = _norm_style(style)
    route = route_transition_engine(
        norm_style,
        same_subject=same_subject if clip_b is not None else True,
        same_space=same_space if clip_b is not None else True,
        shared_anchor=shared_anchor if clip_b is not None else True,
    )

    odir = pathlib.Path(out_dir)
    odir.mkdir(parents=True, exist_ok=True)
    start_png = extract_boundary_frame(clip_a, which="last", width=w, height=h, out_png=odir / f"{bridge_id}_start_frame.png")

    if mode == "extend_handle" or clip_b is None:
        end_png = None
        preview_jpg = _write_single_preview(start_png, odir / f"{bridge_id}_endpoints_preview.jpg")
    else:
        end_png = extract_boundary_frame(clip_b, which="first", width=w, height=h, out_png=odir / f"{bridge_id}_end_frame.png")
        preview_jpg = _write_endpoints_preview(start_png, end_png, odir / f"{bridge_id}_endpoints_preview.jpg")

    eligibility = check_filler_eligibility(
        start_png,
        end_png,
        filler_mode=mode,
        same_subject=same_subject,
        same_space=same_space,
        shared_anchor=shared_anchor,
    )

    if custom_prompt.strip():
        prompt_text = custom_prompt.strip()
    else:
        if mode == "extend_handle":
            base_prompt = FILLER_MODE_PROMPTS["extend_handle"]
        elif mode == "motion_vector_bridge":
            base_prompt = FILLER_MODE_PROMPTS["motion_vector_bridge"]
        else:
            base_prompt = BRIDGE_STYLE_PROMPTS.get(norm_style, FILLER_MODE_PROMPTS["inbetween_filler"])
        hint = subject_hint.strip()
        prompt_text = f"{base_prompt} Subject & scene note: {hint}" if hint else base_prompt

    prompt_audit = validate_filler_prompt(prompt_text)
    tier_key = tier if tier in FLOW_CREDIT_ESTIMATES else "veo_3_1_fast"
    est_credits = FLOW_CREDIT_ESTIMATES[tier_key]

    if end_png is None:
        mcp_steps = [
            "1. list_pages -> select pre-logged-in Google Flow tab (pause immediately if login or CAPTCHA appears).",
            "2. take_snapshot -> switch from Image (Nano Banana) to Video (Veo 3.1) -> Frames to Video (Start Frame only).",
            f"3. upload_file -> upload Start Frame ONLY: {start_png.resolve()}",
            "4. fill -> paste the physical camera continuation prompt above.",
            "5. PAUSE for explicit user credit approval -> after ACC, click Generate and slice only the first 0.5-1.5s.",
        ]
    else:
        mcp_steps = [
            "1. list_pages -> select pre-logged-in Google Flow tab (pause immediately if login or CAPTCHA appears).",
            "2. take_snapshot -> verify Video (Veo 3.1) mode, not Image/Nano Banana, and select Frames to Video.",
            f"3. upload_file -> upload Start Frame: {start_png.resolve()}",
            f"4. upload_file -> upload End Frame: {end_png.resolve()}",
            "5. fill -> paste the approved camera-physics filler prompt above.",
            "6. PAUSE for explicit user credit approval -> after ACC, click Generate and extract only the clean 0.35-1.0s slice.",
        ]

    manifest = {
        "bridge_id": bridge_id,
        "style": norm_style,
        "filler_mode": mode,
        "route": route,
        "eligibility": eligibility,
        "prompt_audit": prompt_audit,
        "recommended_slice_s": eligibility["recommended_slice_s"],
        "option_2_fallback": eligibility["option_2_fallback"],
        "clip_a": pa,
        "clip_b": pb,
        "target_spec": {"width": w, "height": h, "fps": target_fps},
        "start_frame_png": str(start_png.resolve()),
        "end_frame_png": str(end_png.resolve()) if end_png else None,
        "endpoints_preview_jpg": str(preview_jpg.resolve()),
        "prompt": prompt_text,
        "credit_gate": {
            "requires_user_approval": True,
            "tier": tier_key,
            "est_flow_credits": est_credits,
            "note": "Approximate UI estimate only; confirm directly with user before clicking Generate in Google Flow.",
        },
        "chrome_mcp_steps": mcp_steps,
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


def detect_internal_hard_cuts(
    veo_frames: list[np.ndarray],
    *,
    fps: float = 30.0,
    spike_ratio: float = 3.2,
    min_abs_diff: float = 24.0,
) -> dict[str, Any]:
    """Detect abrupt internal hard cuts inside a generated Veo clip so broken splices are caught before stitching."""
    if len(veo_frames) < 5:
        return {
            "has_internal_cut": False,
            "cut_frame_indices": [],
            "cut_timestamps_s": [],
            "median_mad": 0.0,
            "max_mad": 0.0,
            "verdict": "PASS",
        }
    grays = [
        cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY), (160, 90), interpolation=cv2.INTER_AREA).astype(np.float32)
        for f in veo_frames
    ]
    diffs = [float(np.mean(np.abs(grays[i] - grays[i - 1]))) for i in range(1, len(grays))]
    median_mad = float(np.median(diffs)) if diffs else 0.0
    threshold = max(float(min_abs_diff), float(spike_ratio) * max(1.0, median_mad))
    cuts = [
        i + 1
        for i, d in enumerate(diffs)
        if 2 <= (i + 1) <= (len(veo_frames) - 2) and d >= threshold
    ]
    return {
        "has_internal_cut": len(cuts) > 0,
        "cut_frame_indices": cuts,
        "cut_timestamps_s": [round(c / max(1.0, float(fps)), 3) for c in cuts],
        "median_mad": round(median_mad, 3),
        "max_mad": round(float(max(diffs)) if diffs else 0.0, 3),
        "verdict": "REJECT_INTERNAL_CUT" if cuts else "PASS",
    }


def _write_seam_audit_sheet(
    frames_a: list[np.ndarray],
    bridge_frames: list[np.ndarray],
    frames_b: list[np.ndarray] | None,
    out_jpg: pathlib.Path,
) -> pathlib.Path:
    end_tile_label = "B first" if frames_b else "Ext tail"
    end_tile_frame = frames_b[0] if frames_b else bridge_frames[-1]
    picks = [
        ("A -2f", frames_a[max(0, len(frames_a) - 3)]),
        ("A last", frames_a[-1]),
        ("Veo in", bridge_frames[0]),
        ("Veo mid", bridge_frames[len(bridge_frames) // 2]),
        ("Veo out", bridge_frames[-1]),
        (end_tile_label, end_tile_frame),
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
    clip_b: str | pathlib.Path | None,
    out_mp4: str | pathlib.Path,
    *,
    start_frame_png: str | pathlib.Path | None = None,
    end_frame_png: str | pathlib.Path | None = None,
    target_bridge_s: float = 1.4,
    speed_ramp_bridge: bool = True,
    apply_rsmb: bool = True,
    lut_preset: str | None = None,
    audit_sheet_path: str | pathlib.Path | None = None,
    filler_mode: str = "inbetween_filler",
    max_filler_s: float | None = None,
    reject_internal_cut: bool = False,
) -> dict[str, Any]:
    """Trim static seams, audit internal hard cuts, slice/ramp micro frame-filler, weld clip, and write audit sheet."""
    mode = _norm_filler_mode(filler_mode)
    if clip_b is None:
        mode = "extend_handle"

    pa = probe_video(clip_a)
    w = int(pa["width"])
    h = int(pa["height"])
    fps = float(pa["fps"] or 30.0)

    frames_a = _read_normalized_frames(clip_a, w, h, fps)
    veo_raw = _read_normalized_frames(veo_mp4, w, h, fps)
    frames_b = _read_normalized_frames(clip_b, w, h, fps) if clip_b is not None else []

    trim_info = detect_static_seam_trim(
        veo_raw,
        start_frame_png=start_frame_png,
        end_frame_png=end_frame_png if clip_b is not None else None,
        fps=fps,
    )
    end_slice = len(veo_raw) - (trim_info["trim_out_frames"] if clip_b is not None else 0)
    bridge_core = veo_raw[trim_info["trim_in_frames"] : end_slice]
    if not bridge_core:
        bridge_core = veo_raw[:]

    internal_cut_audit = detect_internal_hard_cuts(bridge_core, fps=fps)
    warnings: list[str] = []
    if internal_cut_audit["has_internal_cut"]:
        warnings.append(
            f"Internal hard cut detected in Veo clip at frames {internal_cut_audit['cut_frame_indices']} "
            f"({internal_cut_audit['cut_timestamps_s']}s); avoid squashing full AI clip and inspect Opsi 2 local transition."
        )
        if reject_internal_cut:
            raise RuntimeError(f"Veo internal hard cut detected: {internal_cut_audit['cut_timestamps_s']}s")

    effective_bridge_s = float(target_bridge_s)
    if max_filler_s is not None:
        effective_bridge_s = min(effective_bridge_s, float(max_filler_s))

    if mode == "extend_handle":
        cap_s = min(effective_bridge_s, float(max_filler_s if max_filler_s is not None else 1.5))
        keep_n = max(4, min(len(bridge_core), int(round(cap_s * fps))))
        if internal_cut_audit["cut_frame_indices"]:
            first_cut = internal_cut_audit["cut_frame_indices"][0]
            if first_cut >= 4:
                keep_n = min(keep_n, first_cut)
        bridge_out = [f.copy() for f in bridge_core[:keep_n]]
        norm_vels = [0.0] * len(bridge_out)
    elif speed_ramp_bridge:
        out_n = max(8, int(round(effective_bridge_s * fps)))
        bridge_out, norm_vels = _remap_bell_ramp(bridge_core, out_n, peak_mult=2.8)
    else:
        bridge_out = [f.copy() for f in bridge_core]
        norm_vels = [math.sin(math.pi * (i / max(1, len(bridge_out) - 1))) for i in range(len(bridge_out))]

    if apply_rsmb and mode != "extend_handle" and len(bridge_out) >= 3:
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
    _write_seam_audit_sheet(frames_a, bridge_out, frames_b or None, sheet_path)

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
        "filler_mode": mode,
        "trim_info": trim_info,
        "internal_cut_audit": internal_cut_audit,
        "warnings": warnings,
        "option_2_fallback": _local_option_2_fallback("Replace Veo slice with local slide_ramp_engine.py optical-flow whip/flash or 2.5D parallax ($0)."),
        "bridge_frames_out": len(bridge_out),
        "total_frames": len(all_frames),
        "duration_s": round(len(all_frames) / max(1.0, fps), 3),
        "lut_preset": lut_preset,
    }


def _main() -> None:
    parser = argparse.ArgumentParser(description="AGY Local <-> Google Flow Veo 3.1 Micro Frame-Filler")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_elig = sub.add_parser("check-eligibility", help="Check if two boundary frames qualify for Veo micro frame-filler")
    p_elig.add_argument("start_frame")
    p_elig.add_argument("end_frame", nargs="?", default=None)
    p_elig.add_argument("--filler-mode", default="inbetween_filler")
    p_elig.add_argument("--same-subject", action="store_true")
    p_elig.add_argument("--same-space", action="store_true")
    p_elig.add_argument("--shared-anchor", action="store_true")

    p_prep = sub.add_parser("prepare", help="Extract endpoint frames & build approval-gated manifest")
    p_prep.add_argument("clip_a")
    p_prep.add_argument("clip_b")
    p_prep.add_argument("out_dir")
    p_prep.add_argument("--style", default="the_arc")
    p_prep.add_argument("--filler-mode", default="inbetween_filler")
    p_prep.add_argument("--bridge-id", default="bridge_01")
    p_prep.add_argument("--subject-hint", default="")
    p_prep.add_argument("--tier", default="veo_3_1_fast")
    p_prep.add_argument("--same-subject", action="store_true")
    p_prep.add_argument("--same-space", action="store_true")
    p_prep.add_argument("--shared-anchor", action="store_true")

    p_ext = sub.add_parser("extend", help="Prepare First-Frame-only extend_handle manifest (0.5-1.5s continuation)")
    p_ext.add_argument("clip_a")
    p_ext.add_argument("out_dir")
    p_ext.add_argument("--bridge-id", default="extend_01")
    p_ext.add_argument("--subject-hint", default="")
    p_ext.add_argument("--tier", default="veo_3_1_fast")

    p_stitch = sub.add_parser("stitch", help="Trim static seams, audit internal cuts, and weld micro frame-filler")
    p_stitch.add_argument("clip_a")
    p_stitch.add_argument("veo_mp4")
    p_stitch.add_argument("clip_b")
    p_stitch.add_argument("out_mp4")
    p_stitch.add_argument("--start-frame", default=None)
    p_stitch.add_argument("--end-frame", default=None)
    p_stitch.add_argument("--target-bridge-s", type=float, default=1.4)
    p_stitch.add_argument("--max-filler-s", type=float, default=None)
    p_stitch.add_argument("--filler-mode", default="inbetween_filler")
    p_stitch.add_argument("--reject-internal-cut", action="store_true")
    p_stitch.add_argument("--lut-preset", default=None)

    args = parser.parse_args()
    if args.cmd == "check-eligibility":
        res = check_filler_eligibility(
            args.start_frame,
            args.end_frame,
            filler_mode=args.filler_mode,
            same_subject=args.same_subject,
            same_space=args.same_space,
            shared_anchor=args.shared_anchor,
        )
    elif args.cmd == "prepare":
        res = prepare_bridge(
            args.clip_a,
            args.clip_b,
            args.out_dir,
            style=args.style,
            bridge_id=args.bridge_id,
            subject_hint=args.subject_hint,
            tier=args.tier,
            filler_mode=args.filler_mode,
            same_subject=args.same_subject,
            same_space=args.same_space,
            shared_anchor=args.shared_anchor,
        )
    elif args.cmd == "extend":
        res = prepare_bridge(
            args.clip_a,
            None,
            args.out_dir,
            style="the_arc",
            bridge_id=args.bridge_id,
            subject_hint=args.subject_hint,
            tier=args.tier,
            filler_mode="extend_handle",
        )
    else:
        res = stitch_bridge(
            args.clip_a,
            args.veo_mp4,
            None if args.clip_b in ("NONE", "none", "-") else args.clip_b,
            args.out_mp4,
            start_frame_png=args.start_frame,
            end_frame_png=args.end_frame,
            target_bridge_s=args.target_bridge_s,
            lut_preset=args.lut_preset,
            filler_mode=args.filler_mode,
            max_filler_s=args.max_filler_s,
            reject_internal_cut=args.reject_internal_cut,
        )
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    _main()
