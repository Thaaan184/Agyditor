"""Modular Multi-Aspect Narrative Video & 5-Stem Audio Composer (Data-Driven).

Builds narrative films from ANY valid `beat_sheet.json` in 16:9 horizontal, 9:16 portrait,
or BOTH from one declarative pipeline:
1. Pre-render `studio_kit/beat_sheet.py` causality, copywriting & monotony validation.
2. Declarative 5-stem audio via `sound_engine.py` (`apply_beat_sheet_cues`, `audio_clips`,
   `music_plan` with dips/Great Hall tails, and adaptive 9-band voice carving).
3. Optional `faster-whisper` (`int8`) word-timestamp auto-captioning + live WAV peak bar
   extraction into `overlay_plan` for genuine NLE waveform pop-ups & music dip strips.
4. Per-beat non-monotonous camera motion (`zoom_start`->`zoom_end`, `speed`, `transition_in`).
5. Crisp 30fps RGBA overlays in headless Windows Chrome (`ANGLE D3D11`) + FFmpeg assembly.
6. Post-render `acoustic_audit.py` + audio arc PNG & exact-frame contact sheets.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
from typing import Any

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT / "studio_kit") not in sys.path:
    sys.path.insert(0, str(ROOT / "studio_kit"))

import acoustic_audit  # noqa: E402
import beat_sheet  # noqa: E402
import brand_vars  # noqa: E402
import broll_planner  # noqa: E402
import checkpoint_manager  # noqa: E402
import color_grade  # noqa: E402
import craft_gate  # noqa: E402
import inframe_fx  # noqa: E402
import safe_zones  # noqa: E402
import sound_engine  # noqa: E402
import transition_engine  # noqa: E402
import visual_overlays  # noqa: E402

FFMPEG = str(ROOT / "bin" / "ffmpeg.exe")
FFPROBE = str(ROOT / "bin" / "ffprobe.exe")
HTML_STAGE = ROOT / "studio_kit" / "tactile_scene_kit.html"

ASPECT_PRESETS: dict[str, tuple[int, int, str]] = {
    "16x9": (1920, 1080, "narrative_cinema_16x9"),
    "9x16": (1080, 1920, "narrative_shorts_9x16"),
}

CHROME_GPU_ARGS = [
    "--use-gl=angle",
    "--use-angle=d3d11",
    "--enable-webgl",
    "--ignore-gpu-blocklist",
]


def auto_transcribe_words(audio_or_video: str | pathlib.Path, *, t_offset: float = 0.0, device: str = "cpu") -> list[dict[str, Any]]:
    """Extract word-level caption timings cleanly using local faster-whisper (int8)."""
    from faster_whisper import WhisperModel

    src = pathlib.Path(audio_or_video)
    if not src.is_absolute():
        src = ROOT / src
    model = WhisperModel("base", device=device, compute_type="int8")
    segments, _ = model.transcribe(str(src), word_timestamps=True)
    words: list[dict[str, Any]] = []
    for seg in segments:
        for w in (seg.words or []):
            words.append({
                "w": w.word.strip(),
                "t0": round(float(w.start) + t_offset, 3),
                "t1": round(float(w.end) + t_offset, 3),
            })
    return words


def build_overlay_plan(sheet: dict[str, Any], eng: sound_engine.SoundEngine5Stem, out_audio_dir: pathlib.Path) -> dict[str, Any]:
    """Assemble the complete overlay_plan JSON for tactile_scene_kit.html from beat-sheet + live stems."""
    ov = sheet.get("overlays", {})
    bus_map = {
        "ambience": eng.ambience,
        "foley": eng.foley,
        "transitions": eng.transitions,
        "voice": eng.voice,
    }

    wave_badges = []
    for wb in ov.get("wave_badges", []):
        bus_key = str(wb.get("bus", "ambience"))
        arr = bus_map.get(bus_key, eng.ambience)
        if wb.get("mix_transitions"):
            arr = arr + eng.transitions * 0.4
        bars = sound_engine.extract_waveform_bars(arr, float(wb["t0"]), float(wb["t1"]), bars=int(wb.get("bars_count", 28)))
        wave_badges.append({
            "t0": float(wb["t0"]),
            "t1": float(wb["t1"]),
            "label": str(wb.get("label", "")),
            "bars": bars,
        })

    music_dip_ui = None
    dip_cfg = ov.get("music_dip_ui")
    if dip_cfg:
        stem_mus = pathlib.Path(out_audio_dir) / "stems" / "stem_music.wav"
        mus_arr = sound_engine.load_stereo(stem_mus) if stem_mus.exists() else eng.music
        bars = sound_engine.extract_waveform_bars(
            mus_arr,
            float(dip_cfg.get("sample_t0", dip_cfg["t0"])),
            float(dip_cfg.get("sample_t1", dip_cfg["t1"])),
            bars=int(dip_cfg.get("bars_count", 48)),
        )
        music_dip_ui = {
            "t0": float(dip_cfg["t0"]),
            "t1": float(dip_cfg["t1"]),
            "headerLeft": str(dip_cfg.get("header_left", "STEM_MUSIC.WAV")),
            "headerRight": str(dip_cfg.get("header_right", "MUSIC DIPS FOR THE CUT")),
            "bars": bars,
        }

    return {
        "speakerCaptions": ov.get("speaker_captions", []),
        "cuttingMat": ov.get("cutting_mat"),
        "promptCards": ov.get("prompt_cards", []),
        "abTags": ov.get("ab_tags", []),
        "waveBadges": wave_badges,
        "musicDipUi": music_dip_ui,
        "closingTitle": ov.get("closing_title"),
        "ludaLetterbox": ov.get("luda_letterbox"),
        "collageCards": ov.get("collage_cards", []),
        "maciekCaptions": ov.get("maciek_captions", []),
        "socialBubbles": ov.get("social_bubbles", []),
        "narrativeClusters": ov.get("narrative_clusters", []),
        "camera2dCanvas": ov.get("camera_2d_canvas"),
        "explainerDiagrams": ov.get("explainer_diagrams", []),
        "trackedCallouts": ov.get("tracked_callouts", []),
        "brandTheme": ov.get("brand_theme"),
        "watermark": ov.get("watermark"),
        "debugSafeZone": bool(sheet.get("debug_safe_zone", False)),
    }


def _has_audio_stream(media_path: str | pathlib.Path) -> bool:
    p = pathlib.Path(media_path)
    if not p.is_absolute():
        p = ROOT / p
    if not p.exists():
        return False
    res = subprocess.run(
        [FFPROBE, "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_type", "-of", "default=nw=1:nk=1", str(p)],
        capture_output=True, text=True,
    )
    return res.returncode == 0 and bool((res.stdout or "").strip())


def build_narrative_audio(sheet: dict[str, Any], out_audio_dir: pathlib.Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """Compose the 5-stem 48kHz mix strictly from declarative beat-sheet fields."""
    dur_s = float(sheet["duration_s"])
    eng = sound_engine.SoundEngine5Stem(
        dur_s,
        profile=sheet.get("sound_palette", "organic-cinema"),
        t60=float(sheet.get("room_ir_t60_s", 1.05)),
    )

    # 1. Load music bed FIRST so detect_musical_key sets eng.active_music_key for tonal SFX harmony
    mp = sheet.get("music_plan") or {}
    if mp.get("enabled", True):
        eng.add_music_bed(
            mp.get("track_path"),
            gain_db=float(mp.get("gain_db", -20.5)),
            root_hz=float(mp.get("root_hz", 146.83)),
            bpm=float(mp.get("bpm", sheet.get("bpm", 100.0))),
            reverse_lead_in_s=float(mp.get("reverse_lead_in_s", 0.0)),
            loop_end_rise_s=float(mp.get("loop_end_rise_s", 0.0)),
            segments=mp.get("segments"),
        )
        for dp in mp.get("dips", []):
            eng.add_music_dip(
                float(dp["t0"]),
                float(dp["t1"]),
                db=float(dp.get("db", -10.0)),
                fade_ms=float(dp.get("fade_ms", 180.0)),
            )

    # 2. Declarative sound_cues, key-matched tonal_cues, filter_sweeps & silence_pockets
    eng.apply_beat_sheet_cues(sheet)

    # 3. Declarative real-footage / dialogue audio clips + optional per-beat J-cut / L-cut bridges
    for ac in sheet.get("audio_clips", []):
        eng.add_source_clip_audio(
            ac["src"],
            src_start_s=float(ac.get("src_start_s", 0.0)),
            dur_s=float(ac["dur_s"]),
            t_s=float(ac["t_s"]),
            bus=str(ac.get("bus", "ambience")),
            target_rms_db=float(ac.get("target_rms_db", -22.0)),
            pre_lap_ms=float(ac.get("pre_lap_ms", 0.0)),
            pan=float(ac.get("pan", 0.0)),
            hp_hz=float(ac.get("hp_hz", 120.0)),
            lp_hz=ac.get("lp_hz"),
            fade_ms=float(ac.get("fade_ms", 28.0)),
            send=float(ac.get("send", 0.14)),
        )

    for beat in sheet.get("beats", []):
        if not beat.get("clip_source"):
            continue
        j_s = max(0.0, float(beat.get("j_cut_s", 0.0)))
        l_s = max(0.0, float(beat.get("l_cut_s", 0.0)))
        if not (beat.get("include_source_audio") or j_s > 0.0 or l_s > 0.0):
            continue
        if not _has_audio_stream(beat["clip_source"]):
            continue
        b0 = float(beat["t_start"])
        b1 = float(beat["t_end"])
        clip_in = float(beat.get("clip_in_s", 0.0))
        lead = min(j_s, b0, clip_in)
        span_d = (b1 - b0) + lead + l_s
        if span_d <= 0.05:
            continue
        eng.add_source_clip_audio(
            beat["clip_source"],
            src_start_s=max(0.0, clip_in - lead),
            dur_s=span_d,
            t_s=max(0.0, b0 - lead),
            bus=str(beat.get("source_audio_bus", "ambience")),
            target_rms_db=float(beat.get("source_audio_rms_db", -22.0)),
            pre_lap_ms=0.0,
            hp_hz=float(beat.get("source_audio_hp_hz", 110.0)),
            fade_ms=65.0,
        )

    plan = eng.render_mix(
        out_audio_dir,
        target_lufs=float(mp.get("target_lufs", -16.0)),
        target_peak_db=float(mp.get("target_peak_db", -5.4)),
        export_stems=True,
    )
    overlay_data = build_overlay_plan(sheet, eng, out_audio_dir)
    return plan, overlay_data


def _link_or_copy(src: pathlib.Path, dst: pathlib.Path) -> None:
    if dst.exists():
        dst.unlink()
    try:
        os.link(src, dst)
    except OSError:
        shutil.copyfile(src, dst)


def _render_overlay_pngs(
    overlay_dir: pathlib.Path,
    *,
    width: int,
    height: int,
    fps: int,
    dur_s: float,
    overlay_plan: dict[str, Any],
    platform: str | None = None,
    enforce_safe_zones: bool = True,
    allow_web_cards: bool = False,
    allow_technical_jargon: bool = False,
) -> dict[str, Any]:
    if overlay_dir.exists():
        shutil.rmtree(overlay_dir)
    overlay_dir.mkdir(parents=True, exist_ok=True)
    n_frames = max(1, int(round(dur_s * fps)))
    url = HTML_STAGE.as_uri()
    sz_report: dict[str, Any] = {"ok": True}

    blank_png = overlay_dir / "_blank.png"
    Image.new("RGBA", (width, height), (0, 0, 0, 0)).save(blank_png)

    taken = 0
    cached = 0
    prev_sig: str | None = None
    prev_path: pathlib.Path | None = None

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=CHROME_GPU_ARGS)
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
        page.goto(url, wait_until="load")
        page.evaluate("() => document.fonts.ready")
        page.evaluate(
            """() => Promise.all([
                document.fonts.load('800 42px "Inter Tight"'),
                document.fonts.load('italic 400 42px "Instrument Serif"'),
                document.fonts.load('700 16px "JetBrains Mono"')
            ])"""
        )
        page.evaluate("(p) => window.__setPlan(p)", overlay_plan)

        # Pre-render Platform Safe-Zone + Anti-Bootstrap Craft DOM Gate across timeline checkpoints
        plat = platform or ("universal_vertical" if height > width else "youtube_16x9")
        sample_ts = [round((k + 0.5) * dur_s / 14.0, 2) for k in range(14)]
        sz_report = safe_zones.audit_html_stage_complete(
            page,
            sample_ts,
            width=width,
            height=height,
            platform=plat,
            allow_web_cards=allow_web_cards,
            allow_technical_jargon=allow_technical_jargon,
        )
        if enforce_safe_zones and not sz_report["ok"]:
            browser.close()
            raise RuntimeError(f"HTML stage gate failed ({plat}): {json.dumps(sz_report)[:600]}")

        for fi in range(n_frames):
            t = fi / float(fps)
            state = page.evaluate("(tt) => window.__seek(tt)", t)
            frame_p = overlay_dir / f"ov_{fi:05d}.png"
            if isinstance(state, dict) and state.get("empty"):
                _link_or_copy(blank_png, frame_p)
                cached += 1
            elif isinstance(state, dict) and state.get("sig") and state["sig"] == prev_sig and prev_path is not None:
                _link_or_copy(prev_path, frame_p)
                cached += 1
            else:
                page.screenshot(path=str(frame_p), omit_background=True, type="png")
                taken += 1
                if isinstance(state, dict) and state.get("sig"):
                    prev_sig = str(state["sig"])
                    prev_path = frame_p
        browser.close()

    return {
        "audit": sz_report,
        "total_frames": n_frames,
        "screenshots_taken": taken,
        "frames_cached": cached,
    }


def _needs_advanced_assembly(sheet: dict[str, Any]) -> bool:
    for beat in sheet.get("beats", []):
        tr_eng = str(beat.get("transition_engine", "")).strip().lower()
        if tr_eng and tr_eng not in ("hard_cut", "none"):
            return True
        if beat.get("inframe_fx") or beat.get("visual_overlay") or beat.get("color_grade") or beat.get("match_exposure"):
            return True
        if beat.get("shot_type") == "depth_sandwich" or (beat.get("matte_clip") and beat.get("depth_text_rgba")):
            return True
    return False


def _measure_mean_luma(video_path: pathlib.Path) -> float:
    import cv2
    import numpy as np

    cap = cv2.VideoCapture(str(video_path))
    n_fr = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, n_fr // 2))
    ok, frame = cap.read()
    cap.release()
    if not ok or frame is None:
        return 115.0
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    return float(np.mean(gray))


def _render_single_beat_clip(
    beat: dict[str, Any],
    *,
    out_mp4: pathlib.Path,
    width: int,
    height: int,
    fps: int,
    global_grade: dict[str, Any] | str | None = None,
    ref_luma: float | None = None,
    preview_animatic: bool = False,
) -> pathlib.Path:
    """Render a single beat to normalized mp4 with per-beat grade, depth sandwich, inframe_fx, and visual_overlay."""
    t0, t1 = float(beat["t_start"]), float(beat["t_end"])
    bdur = max(0.1, t1 - t0)
    tmp_dir = out_mp4.parent / f"_b_{beat.get('id', 'seg')}"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    crf = "26" if preview_animatic else "16"
    preset = "ultrafast" if preview_animatic else "fast"

    raw_clip = tmp_dir / "raw.mp4"
    if beat.get("shot_type") == "match_cut_split" and beat.get("split_left") and beat.get("split_right"):
        n_fr = max(1, int(round(bdur * fps)))
        left_cfg, right_cfg = beat["split_left"], beat["split_right"]
        half_w = width // 2
        flt = (
            f"[0:v]fps={fps},scale={half_w}:{height}:force_original_aspect_ratio=increase,crop={half_w}:{height},setsar=1,trim=end_frame={n_fr},setpts=PTS-STARTPTS[l];"
            f"[1:v]fps={fps},scale={width - half_w}:{height}:force_original_aspect_ratio=increase,crop={width - half_w}:{height},setsar=1,trim=end_frame={n_fr},setpts=PTS-STARTPTS[r];"
            f"[l][r]hstack=inputs=2,scale=out_range=tv,format=yuv420p[vout]"
        )
        subprocess.run(
            [
                FFMPEG, "-y", "-v", "error",
                "-ss", f"{float(left_cfg.get('in_s', 0.0)):.3f}", "-t", f"{bdur + 0.35:.3f}", "-i", str(ROOT / left_cfg["src"]),
                "-ss", f"{float(right_cfg.get('in_s', 0.0)):.3f}", "-t", f"{bdur + 0.35:.3f}", "-i", str(ROOT / right_cfg["src"]),
                "-filter_complex", flt, "-map", "[vout]", "-an",
                "-c:v", "libx264", "-preset", preset, "-crf", crf, "-pix_fmt", "yuv420p",
                "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                "-video_track_timescale", "15360", str(raw_clip),
            ],
            check=True,
        )
    elif beat.get("matte_clip") and beat.get("depth_text_rgba"):
        transition_engine.render_depth_text_sandwich(
            str(ROOT / beat["clip_source"]),
            str(ROOT / beat["matte_clip"]) if not pathlib.Path(beat["matte_clip"]).is_absolute() else beat["matte_clip"],
            str(ROOT / beat["depth_text_rgba"]) if not pathlib.Path(beat["depth_text_rgba"]).is_absolute() else beat["depth_text_rgba"],
            raw_clip,
            dur_s=bdur,
            base_start_s=float(beat.get("clip_in_s", 0.0)),
            matte_start_s=float(beat.get("matte_in_s", 0.0)),
            fps=fps,
            size=(width, height),
        )
    elif "clip_segments" in beat or "clip_source" in beat:
        sub_segs = beat.get("clip_segments") or [{
            "src": beat["clip_source"],
            "in_s": float(beat.get("clip_in_s", 0.0)),
            "dur_s": bdur,
            "zoom_start": float(beat.get("zoom_start", beat.get("zoom", 1.0))),
            "zoom_end": beat.get("zoom_end"),
            "crop_x": float(beat.get("crop_x", 0.5)),
            "speed": float(beat.get("speed", 1.0)),
        }]
        s_in: list[str] = []
        s_fl: list[str] = []
        s_refs: list[str] = []
        for si, cs in enumerate(sub_segs):
            sd = float(cs["dur_s"])
            n_fr = max(1, int(round(sd * fps)))
            spd = max(0.25, min(4.0, float(cs.get("speed", 1.0))))
            z0 = float(cs.get("zoom_start", cs.get("zoom", 1.0)))
            z1 = float(cs.get("zoom_end", z0) if cs.get("zoom_end") is not None else z0)
            cx = float(cs.get("crop_x", 0.5))
            s_in.extend(["-ss", f"{float(cs['in_s']):.3f}", "-t", f"{sd * spd + 0.35:.3f}", "-i", str(ROOT / cs["src"])])
            ch = [f"[{si}:v]"]
            if abs(spd - 1.0) > 1e-3:
                ch.append(f"setpts=PTS/{spd:.4f},")
            ch.append(f"fps={fps},")
            if width < height:
                ch.append(f"crop=trunc(ih*9/16/2)*2:ih:(iw-ow)*{cx:.3f}:0,")
            if abs(z1 - z0) > 1e-3 and n_fr > 2:
                max_z = max(z0, z1, 1.06)
                zw, zh = int(round(width * max_z)), int(round(height * max_z))
                ch.append(f"scale={zw}:{zh}:force_original_aspect_ratio=increase,crop={zw}:{zh}:(iw-{zw})/2:(ih-{zh})/2,")
                dz = z1 - z0
                ch.append(f"zoompan=z='{z0:.4f}+({dz:.4f})*(in/{max(1, n_fr - 1)})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={width}x{height}:fps={fps},")
            else:
                zw, zh = int(round(width * z0)), int(round(height * z0))
                ch.append(f"scale={zw}:{zh}:force_original_aspect_ratio=increase,crop={width}:{height}:(iw-{width})/2:(ih-{height})/2,")
            ch.append(f"setsar=1,trim=end_frame={n_fr},setpts=PTS-STARTPTS,format=yuv420p[sv{si}]")
            s_fl.append("".join(ch))
            s_refs.append(f"[sv{si}]")
        concat_s = f"{''.join(s_refs)}concat=n={len(sub_segs)}:v=1:a=0,scale=out_range=tv,format=yuv420p[vout]" if len(sub_segs) > 1 else f"{s_refs[0]}scale=out_range=tv,format=yuv420p[vout]"
        subprocess.run(
            [
                FFMPEG, "-y", "-v", "error", *s_in,
                "-filter_complex", ";".join(s_fl + [concat_s]), "-map", "[vout]", "-an",
                "-c:v", "libx264", "-preset", preset, "-crf", crf, "-pix_fmt", "yuv420p",
                "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                "-video_track_timescale", "15360", str(raw_clip),
            ],
            check=True,
        )
    else:
        n_fr = max(1, int(round(bdur * fps)))
        matte_hex = str(beat.get("matte_color", "#F4EFE6"))
        subprocess.run(
            [
                FFMPEG, "-y", "-v", "error",
                "-f", "lavfi", "-i", f"color=c={matte_hex}:s={width}x{height}:r={fps}",
                "-vf", f"trim=end_frame={n_fr},setpts=PTS-STARTPTS,scale=out_range=tv,format=yuv420p",
                "-an", "-c:v", "libx264", "-preset", preset, "-crf", crf, "-pix_fmt", "yuv420p",
                "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                "-video_track_timescale", "15360", str(raw_clip),
            ],
            check=True,
        )

    cur_clip = raw_clip

    # Optional per-beat color grade + exposure shot-matching (only on video/split footage, never solid mattes)
    beat_grade = beat.get("color_grade") if beat.get("color_grade") is not None else global_grade
    if isinstance(beat_grade, str):
        beat_grade = {"preset": beat_grade}
    has_footage = ("clip_source" in beat or "clip_segments" in beat or beat.get("shot_type") == "match_cut_split")
    grade_filters: list[str] = []
    if has_footage and beat.get("match_exposure") and ref_luma is not None:
        cur_lum = _measure_mean_luma(cur_clip)
        delta_b = max(-0.12, min(0.12, (ref_luma - cur_lum) / 255.0 * 0.65))
        if abs(delta_b) > 0.015:
            grade_filters.append(f"[0:v]eq=brightness={delta_b:.3f}[eq_in]")
    if has_footage and isinstance(beat_grade, dict) and beat_grade.get("preset") and beat_grade["preset"] != "neutral_rec709":
        in_lbl = "eq_in" if grade_filters else "0:v"
        if in_lbl == "0:v":
            grade_filters.append("[0:v]null[eq_in]")
            in_lbl = "eq_in"
        grade_filters.append(
            color_grade.build_ffmpeg_grade_chain(
                str(beat_grade["preset"]),
                in_label=in_lbl,
                out_label="v_gr",
                enable_halation=beat_grade.get("halation"),
                enable_vignette=beat_grade.get("vignette"),
            )
        )
    elif grade_filters:
        grade_filters.append("[eq_in]null[v_gr]")

    if grade_filters:
        graded_p = tmp_dir / "graded.mp4"
        subprocess.run(
            [
                FFMPEG, "-y", "-v", "error", "-i", str(cur_clip),
                "-filter_complex", ";".join(grade_filters), "-map", "[v_gr]", "-an",
                "-c:v", "libx264", "-preset", preset, "-crf", crf, "-pix_fmt", "yuv420p",
                "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                "-video_track_timescale", "15360", str(graded_p),
            ],
            check=True,
        )
        cur_clip = graded_p

    # Optional in-frame comedic / action FX (snap_zoom_shake, comedic_freeze_bw, triggered_rage, handheld_drift)
    if beat.get("inframe_fx"):
        fx_p = tmp_dir / "fx.mp4"
        inframe_fx.apply_inframe_fx(cur_clip, fx_p, beat["inframe_fx"], fps=fps, size=(width, height))
        cur_clip = fx_p

    # Optional local visual overlay from D:\Clip\Edit\Visuals
    vo_cfg = beat.get("visual_overlay")
    if vo_cfg:
        if isinstance(vo_cfg, str):
            vo_cfg = {"query": vo_cfg}
        hits = visual_overlays.search_overlays(str(vo_cfg.get("query", "")), limit=1)
        if hits:
            ov_meta = hits[0]
            ov_path = pathlib.Path(ov_meta["abs_path"])
            if ov_path.exists():
                ov_out = tmp_dir / "vo.mp4"
                flt = visual_overlays.build_overlay_ffmpeg_filter(
                    ov_meta,
                    base_label="0:v",
                    ov_input_idx=1,
                    out_label="v_ov",
                    width=width,
                    height=height,
                    fps=fps,
                    opacity=float(vo_cfg.get("opacity", 0.82)),
                    t_start=float(vo_cfg.get("t_offset_s", 0.0)),
                    dur_s=float(vo_cfg.get("dur_s", bdur)),
                    scale_frac=float(vo_cfg.get("scale_frac", 1.0)),
                )
                ov_cmd = [FFMPEG, "-y", "-v", "error", "-i", str(cur_clip)]
                if ov_path.suffix.lower() in {".png", ".webp"}:
                    ov_cmd.extend(["-loop", "1", "-t", f"{bdur:.3f}", "-i", str(ov_path)])
                else:
                    ov_cmd.extend(["-stream_loop", "-1", "-t", f"{bdur:.3f}", "-i", str(ov_path)])
                ov_cmd.extend([
                    "-filter_complex", flt, "-map", "[v_ov]", "-an",
                    "-t", f"{bdur:.3f}",
                    "-c:v", "libx264", "-preset", preset, "-crf", crf, "-pix_fmt", "yuv420p",
                    "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                    "-video_track_timescale", "15360", str(ov_out),
                ])
                subprocess.run(ov_cmd, check=True)
                cur_clip = ov_out

    shutil.copy2(str(cur_clip), str(out_mp4))
    shutil.rmtree(tmp_dir, ignore_errors=True)
    return out_mp4


def _assemble_aspect_video(
    sheet: dict[str, Any],
    *,
    aspect_key: str,
    master_wav: pathlib.Path,
    overlay_dir: pathlib.Path,
    out_mp4: pathlib.Path,
    fps: int = 30,
    width: int | None = None,
    height: int | None = None,
    preview_animatic: bool = False,
) -> pathlib.Path:
    def_w, def_h, _ = ASPECT_PRESETS[aspect_key]
    width = width or def_w
    height = height or def_h
    preset_enc = "ultrafast" if preview_animatic else "medium"
    crf_enc = "26" if preview_animatic else "17"

    if _needs_advanced_assembly(sheet):
        adv_dir = out_mp4.parent / f"_adv_{aspect_key}"
        if adv_dir.exists():
            shutil.rmtree(adv_dir)
        adv_dir.mkdir(parents=True, exist_ok=True)
        try:
            beats = sheet["beats"]
            seg_items: list[dict[str, Any]] = []
            tr_items: list[dict[str, Any]] = []
            ref_luma: float | None = None
            global_grade = sheet.get("color_grade")

            for bi, beat in enumerate(beats):
                bdur = max(0.1, float(beat["t_end"]) - float(beat["t_start"]))
                seg_mp4 = adv_dir / f"beat_{bi:03d}.mp4"
                _render_single_beat_clip(
                    beat,
                    out_mp4=seg_mp4,
                    width=width,
                    height=height,
                    fps=fps,
                    global_grade=global_grade,
                    ref_luma=ref_luma,
                    preview_animatic=preview_animatic,
                )
                if ref_luma is None and ("clip_source" in beat or "clip_segments" in beat):
                    ref_luma = _measure_mean_luma(seg_mp4)
                seg_items.append({"mp4": seg_mp4, "dur_s": bdur})

                if bi > 0:
                    eng_name = str(beat.get("transition_engine", "")).strip().lower()
                    if not eng_name and str(beat.get("transition_in", "")).strip().lower() in ("fade", "dissolve"):
                        eng_name = "dissolve"
                    if eng_name and eng_name not in ("hard_cut", "none"):
                        tr_items.append({
                            "after_index": bi - 1,
                            "engine": eng_name,
                            "dur_s": float(beat.get("transition_dur_s", 0.36)),
                            "direction": str(beat.get("transition_direction", "left")),
                            "angle_deg": float(beat.get("transition_angle_deg", 22.0)),
                            "matte_clip": beat.get("transition_matte_clip"),
                            "cutout_rgba_path": beat.get("transition_cutout_rgba"),
                        })

            base_mp4 = adv_dir / "base_timeline.mp4"
            transition_engine.assemble_timeline_with_transitions(
                seg_items, tr_items, base_mp4, size=(width, height), fps=fps, work_dir=adv_dir / "tr_work",
            )

            out_mp4.parent.mkdir(parents=True, exist_ok=True)
            filt = (
                f"[0:v]settb=1/{fps},setpts=N/({fps}*TB)[base];"
                f"[1:v]format=rgba,settb=1/{fps},setpts=N/({fps}*TB)[ov];"
                f"[base][ov]overlay=0:0:eof_action=pass:format=auto,scale=out_range=tv,format=yuv420p[vout]"
            )
            subprocess.run(
                [
                    FFMPEG, "-y", "-v", "error",
                    "-i", str(base_mp4),
                    "-framerate", str(fps), "-i", str(overlay_dir / "ov_%05d.png"),
                    "-i", str(master_wav),
                    "-filter_complex", filt,
                    "-map", "[vout]", "-map", "2:a",
                    "-c:v", "libx264", "-preset", preset_enc, "-crf", crf_enc, "-pix_fmt", "yuv420p",
                    "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                    "-t", f"{float(sheet['duration_s']):.3f}",
                    str(out_mp4),
                ],
                check=True,
            )
            return out_mp4
        finally:
            shutil.rmtree(adv_dir, ignore_errors=True)

    inputs: list[str] = []
    f_lines: list[str] = []
    seg_refs: list[str] = []
    inp_idx = 0
    seg_cnt = 0

    def _add_clip_filter(
        src_path: str,
        in_s: float,
        seg_d: float,
        zoom_start: float = 1.0,
        zoom_end: float | None = None,
        crop_x: float = 0.5,
        speed: float = 1.0,
        transition_in: str | None = None,
        transition_dur_s: float = 0.25,
    ) -> None:
        nonlocal inp_idx, seg_cnt
        n_fr = max(1, int(round(seg_d * fps)))
        z0 = float(zoom_start)
        z1 = float(zoom_end) if zoom_end is not None else z0
        spd = max(0.25, min(4.0, float(speed)))
        src_need = seg_d * spd + 0.35
        inputs.extend(["-ss", f"{in_s:.3f}", "-t", f"{src_need:.3f}", "-i", str(ROOT / src_path)])
        vref = f"v{seg_cnt}"

        chain = [f"[{inp_idx}:v]"]
        if abs(spd - 1.0) > 1e-3:
            chain.append(f"setpts=PTS/{spd:.4f},")
        chain.append(f"fps={fps},")

        if width < height:
            chain.append(f"crop=trunc(ih*9/16/2)*2:ih:(iw-ow)*{crop_x:.3f}:0,")

        if abs(z1 - z0) > 1e-3 and n_fr > 2:
            # Smooth progressive push-in or pull-out motion to avoid static-shot monotony
            max_z = max(z0, z1, 1.06)
            zw, zh = int(round(width * max_z)), int(round(height * max_z))
            if width < height:
                chain.append(f"scale={zw}:{zh},")
            else:
                chain.append(f"scale={zw}:{zh}:force_original_aspect_ratio=increase,crop={zw}:{zh}:(iw-{zw})/2:(ih-{zh})/2,")
            dz = z1 - z0
            z_expr = f"({z0:.4f}+({dz:.4f})*(on/{max(1, n_fr - 1)}))/{max_z:.4f}"
            chain.append(
                f"zoompan=z='{z0:.4f}+({dz:.4f})*(in/{max(1, n_fr - 1)})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={width}x{height}:fps={fps},"
            )
            del z_expr
        else:
            zw, zh = int(round(width * z0)), int(round(height * z0))
            if width < height:
                chain.append(f"scale={zw}:{zh},crop={width}:{height}:(iw-{width})/2:(ih-{height})/2,")
            else:
                chain.append(f"scale={zw}:{zh}:force_original_aspect_ratio=increase,crop={width}:{height}:(iw-{width})/2:(ih-{height})/2,")

        chain.append(f"setsar=1,trim=end_frame={n_fr},setpts=PTS-STARTPTS")
        if transition_in in ("fade", "dissolve") and seg_d > transition_dur_s:
            chain.append(f",fade=t=in:st=0:d={transition_dur_s:.3f}")
        chain.append(f",format=yuv420p[{vref}]")

        f_lines.append("".join(chain))
        seg_refs.append(f"[{vref}]")
        inp_idx += 1
        seg_cnt += 1

    for beat in sheet["beats"]:
        t0, t1 = float(beat["t_start"]), float(beat["t_end"])
        bdur = t1 - t0
        tr_in = beat.get("transition_in")
        tr_dur = float(beat.get("transition_dur_s", 0.25))
        if beat.get("shot_type") == "match_cut_split" and beat.get("split_left") and beat.get("split_right"):
            # Gaku Lange Trend 3: Horizon/trajectory Match-Cut Split Screen (hstack)
            n_fr = max(1, int(round(bdur * fps)))
            left_cfg, right_cfg = beat["split_left"], beat["split_right"]
            half_w = width // 2
            li, ri = inp_idx, inp_idx + 1
            inputs.extend(["-ss", f"{float(left_cfg.get('in_s', 0.0)):.3f}", "-t", f"{bdur + 0.35:.3f}", "-i", str(ROOT / left_cfg["src"])])
            inputs.extend(["-ss", f"{float(right_cfg.get('in_s', 0.0)):.3f}", "-t", f"{bdur + 0.35:.3f}", "-i", str(ROOT / right_cfg["src"])])
            vref = f"v{seg_cnt}"
            f_lines.append(
                f"[{li}:v]fps={fps},scale={half_w}:{height}:force_original_aspect_ratio=increase,crop={half_w}:{height},setsar=1,trim=end_frame={n_fr},setpts=PTS-STARTPTS[{vref}_l];"
                f"[{ri}:v]fps={fps},scale={width - half_w}:{height}:force_original_aspect_ratio=increase,crop={width - half_w}:{height},setsar=1,trim=end_frame={n_fr},setpts=PTS-STARTPTS[{vref}_r];"
                f"[{vref}_l][{vref}_r]hstack=inputs=2,format=yuv420p[{vref}]"
            )
            seg_refs.append(f"[{vref}]")
            inp_idx += 2
            seg_cnt += 1
        elif "clip_segments" in beat:
            for idx_cs, cs in enumerate(beat["clip_segments"]):
                z0 = float(cs.get("zoom_start", cs.get("zoom", 1.0)))
                z1 = cs.get("zoom_end", z0)
                _add_clip_filter(
                    cs["src"], float(cs["in_s"]), float(cs["dur_s"]),
                    zoom_start=z0, zoom_end=z1,
                    crop_x=float(cs.get("crop_x", 0.5)),
                    speed=float(cs.get("speed", 1.0)),
                    transition_in=tr_in if idx_cs == 0 else None,
                    transition_dur_s=tr_dur,
                )
        elif "clip_source" in beat:
            z0 = float(beat.get("zoom_start", beat.get("zoom", 1.0)))
            z1 = beat.get("zoom_end", z0)
            _add_clip_filter(
                beat["clip_source"], float(beat.get("clip_in_s", 0.0)), bdur,
                zoom_start=z0, zoom_end=z1,
                crop_x=float(beat.get("crop_x", 0.5)),
                speed=float(beat.get("speed", 1.0)),
                transition_in=tr_in,
                transition_dur_s=tr_dur,
            )
        else:
            n_fr = max(1, int(round(bdur * fps)))
            vref = f"v{seg_cnt}"
            matte_hex = str(beat.get("matte_color", "#F4EFE6"))
            f_lines.append(
                f"color=c={matte_hex}:s={width}x{height}:r={fps},setsar=1,trim=end_frame={n_fr},setpts=PTS-STARTPTS,format=yuv420p[{vref}]"
            )
            seg_refs.append(f"[{vref}]")
            seg_cnt += 1

    ov_idx = inp_idx
    inputs.extend(["-framerate", str(fps), "-i", str(overlay_dir / "ov_%05d.png")])
    au_idx = ov_idx + 1
    inputs.extend(["-i", str(master_wav)])

    # Clean-Plate Grading Rule (PuoI9paASys): apply filmic LUT/halation strictly BEFORE crisp PNG overlay!
    grade_cfg = sheet.get("color_grade")
    if isinstance(grade_cfg, str):
        grade_cfg = {"preset": grade_cfg}
    if isinstance(grade_cfg, dict) and grade_cfg.get("preset") and grade_cfg["preset"] != "neutral_rec709":
        concat_line = f"{''.join(seg_refs)}concat=n={seg_cnt}:v=1:a=0,settb=1/{fps},setpts=N/({fps}*TB)[base_raw]"
        grade_line = color_grade.build_ffmpeg_grade_chain(
            str(grade_cfg["preset"]),
            in_label="base_raw",
            out_label="base",
            enable_halation=grade_cfg.get("halation"),
            enable_vignette=grade_cfg.get("vignette"),
        )
        post_lines = [concat_line, grade_line]
    else:
        post_lines = [f"{''.join(seg_refs)}concat=n={seg_cnt}:v=1:a=0,settb=1/{fps},setpts=N/({fps}*TB)[base]"]

    ov_line = f"[{ov_idx}:v]format=rgba,settb=1/{fps},setpts=N/({fps}*TB)[ov];[base][ov]overlay=0:0:eof_action=pass:format=auto,format=yuv420p[vout]"
    filt = ";".join(f_lines + post_lines + [ov_line])

    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        FFMPEG, "-y", "-v", "error",
        *inputs,
        "-filter_complex", filt,
        "-map", "[vout]",
        "-map", f"{au_idx}:a",
        "-c:v", "libx264", "-preset", preset_enc, "-crf", crf_enc, "-pix_fmt", "yuv420p",
        "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-t", f"{float(sheet['duration_s']):.3f}",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True)
    return out_mp4


def _build_contact_sheet(mp4_path: pathlib.Path, out_jpg: pathlib.Path, times: list[float], cols: int = 4, fps: int = 30) -> pathlib.Path:
    frames = [max(0, int(round(t * fps))) for t in times]
    select_expr = "+".join(f"eq(n\\,{f})" for f in frames)
    rows = max(1, (len(times) + cols - 1) // cols)
    vf = f"select='{select_expr}',scale=480:-1,tile={cols}x{rows}"
    subprocess.run(
        [FFMPEG, "-y", "-v", "error", "-i", str(mp4_path), "-vf", vf, "-frames:v", "1", str(out_jpg)],
        check=True,
    )
    return out_jpg


def run_pipeline(
    beat_sheet_path: pathlib.Path,
    aspects: list[str],
    *,
    out_dir: pathlib.Path,
    debug_safe_zone: bool = False,
    brand_kit: str | pathlib.Path | None = None,
    var_overrides: dict[str, str] | None = None,
    enable_checkpoint: bool = True,
    checkpoint_mode: str = "full",
    checkpoint_dir: pathlib.Path | None = None,
    preview_animatic: bool = False,
) -> dict[str, Any]:
    raw_sheet = json.loads(beat_sheet_path.read_text(encoding="utf-8"))
    resolved_brand_ref = brand_kit or raw_sheet.get("brand_kit")
    resolved_brand_path: pathlib.Path | None = None
    active_kit: dict[str, Any] | None = None

    if resolved_brand_ref is not None or raw_sheet.get("brand_vars") or var_overrides:
        active_kit = brand_vars.load_brand_kit(resolved_brand_ref)
        sheet = brand_vars.apply_brand_kit_to_sheet(
            raw_sheet,
            active_kit,
            overrides=var_overrides,
            strict=True,
            aspect=aspects[0] if aspects else "16x9",
        )
        if resolved_brand_ref is not None:
            cand_bk = pathlib.Path(resolved_brand_ref)
            if cand_bk.exists():
                resolved_brand_path = cand_bk
            else:
                def_bk = ROOT / "studio_kit" / "brands" / f"{resolved_brand_ref}.json"
                if def_bk.exists():
                    resolved_brand_path = def_bk
    else:
        sheet = raw_sheet

    sheet_check = beat_sheet.validate_beat_sheet(sheet, validate_paths=True)
    if not sheet_check["ok"]:
        raise RuntimeError(f"Beat-sheet validation failed: {sheet_check['errors']}")
    if sheet.get("broll_plan"):
        broll_aud = broll_planner.audit_broll_plan(sheet["broll_plan"])
        if not broll_aud["ok"]:
            raise RuntimeError(f"B-roll plan audit failed: {broll_aud['errors']}")
    if debug_safe_zone:
        sheet["debug_safe_zone"] = True
    dur_s = float(sheet["duration_s"])
    fps = 15 if preview_animatic else int(sheet.get("fps", 30))

    cp_info: dict[str, Any] | None = None
    cp_root = checkpoint_dir or out_dir
    if enable_checkpoint:
        cp_info = checkpoint_manager.create_checkpoint(
            beat_sheet_path,
            label="pre_render",
            project_dir=cp_root,
            mode=checkpoint_mode,
            brand_kit_path=resolved_brand_path,
        )

    audio_dir = out_dir / "narrative_audio"
    mix_plan, overlay_base = build_narrative_audio(sheet, audio_dir)
    master_wav = pathlib.Path(mix_plan["master_wav"])

    results: dict[str, Any] = {
        "beat_sheet_metrics": sheet_check["metrics"],
        "mix_lufs": mix_plan["lufs_i"],
        "mix_peak_db": mix_plan["peak_dbfs"],
        "checkpoint": cp_info,
        "deliverables": {},
    }

    sheet_times = sheet.get("contact_sheet_times") or [
        round((i + 0.5) * dur_s / 16.0, 2) for i in range(16)
    ]

    for asp in aspects:
        if asp not in ASPECT_PRESETS:
            raise ValueError(f"Unsupported aspect '{asp}'. Use one of {list(ASPECT_PRESETS)}")
        full_w, full_h, stem_name = ASPECT_PRESETS[asp]
        w, h = (640, 360) if (preview_animatic and asp == "16x9") else ((360, 640) if preview_animatic else (full_w, full_h))
        out_prefix = str(sheet.get("output_prefix", "")).strip()
        final_stem = f"{out_prefix}_{asp}" if out_prefix else stem_name
        if preview_animatic:
            final_stem = f"{final_stem}_animatic"
        ov_dir = out_dir / f"_ov_{asp}"
        ov_plan = dict(overlay_base)
        ov_plan["aspect"] = asp
        plat_key = "universal_vertical" if asp == "9x16" else str(sheet.get("target_platform") or "youtube_16x9")
        if asp == "16x9" and plat_key == "universal_vertical":
            plat_key = "youtube_16x9"
        if ov_plan.get("watermark") and ov_plan["watermark"].get("enabled"):
            wm_cfg = dict(ov_plan["watermark"])
            wm_rect = brand_vars.compute_safe_watermark_rect(
                plat_key,
                w,
                h,
                corner=str(wm_cfg.get("corner", "top_right")),
            )
            wm_cfg.update({
                "left_pct": wm_rect["left_pct"],
                "top_pct": wm_rect["top_pct"],
                "width_pct": wm_rect["width_pct"],
                "height_pct": wm_rect["height_pct"],
                "platform": wm_rect["platform"],
            })
            ov_plan["watermark"] = wm_cfg
        ov_info = _render_overlay_pngs(
            ov_dir,
            width=w,
            height=h,
            fps=fps,
            dur_s=dur_s,
            overlay_plan=ov_plan,
            platform=plat_key,
            allow_web_cards=bool(sheet.get("allow_web_cards", False)),
            allow_technical_jargon=bool(sheet.get("allow_technical_jargon", False)),
        )

        mp4_path = out_dir / f"{final_stem}.mp4"
        _assemble_aspect_video(
            sheet,
            aspect_key=asp,
            master_wav=master_wav,
            overlay_dir=ov_dir,
            out_mp4=mp4_path,
            fps=fps,
            width=w,
            height=h,
            preview_animatic=preview_animatic,
        )
        shutil.rmtree(ov_dir, ignore_errors=True)

        arc_png = out_dir / f"{final_stem}_audio_arc.png"
        audit = acoustic_audit.audit_media(
            mp4_path,
            beat_sheet_path=beat_sheet_path,
            out_png=arc_png,
            profile=sheet.get("audio_audit_profile", "narrative_voice_film"),
            has_bgm=bool(sheet.get("music_plan", {}).get("enabled", True)),
            check_cuts=True,
        )
        if not preview_animatic and not audit["ok"]:
            raise RuntimeError(f"Acoustic audit failed for {mp4_path}: {audit['failures']}")

        stillness_res = craft_gate.audit_video_stillness(
            mp4_path,
            max_dead_static_pct=float(sheet.get("max_dead_static_pct", 15.0)),
            max_near_static_pct=float(sheet.get("max_near_static_pct", 35.0)),
        )
        if not preview_animatic and sheet.get("enforce_stillness", True) and not stillness_res["ok"]:
            raise RuntimeError(f"Visual stillness gate failed for {mp4_path}: {stillness_res['failures']}")

        sfx_div_res = acoustic_audit.audit_sfx_diversity(
            mix_plan.get("events", []),
            harmonic_clashes=mix_plan.get("harmonic_clashes"),
        )
        if not preview_animatic and not sfx_div_res["ok"]:
            raise RuntimeError(f"SFX diversity/clash gate failed for {mp4_path}: {sfx_div_res['failures']}")

        stem_mus = audio_dir / "stems" / "stem_music.wav"
        cut_ts = [float(b["t_start"]) for b in sheet["beats"] if float(b.get("t_start", 0.0)) > 0.05]
        beat_grid_res = acoustic_audit.audit_beat_grid_alignment(
            stem_mus if stem_mus.exists() else mp4_path,
            cut_ts,
        )
        if not preview_animatic and sheet.get("enforce_beat_grid", False) and not beat_grid_res["ok"]:
            raise RuntimeError(f"Beat-grid alignment failed for {mp4_path}: {beat_grid_res['failures']}")

        sheet_jpg = out_dir / f"{final_stem}_sheet.jpg"
        _build_contact_sheet(mp4_path, sheet_jpg, sheet_times, cols=4, fps=fps)

        results["deliverables"][asp] = {
            "mp4": str(mp4_path),
            "resolution": f"{w}x{h}",
            "fps": fps,
            "preview_animatic": preview_animatic,
            "overlay_cache": {
                "screenshots_taken": ov_info["screenshots_taken"],
                "frames_cached": ov_info["frames_cached"],
            },
            "contact_sheet": str(sheet_jpg),
            "audio_arc": str(arc_png),
            "audit_ok": audit["ok"],
            "stillness_audit": stillness_res["metrics"],
            "sfx_diversity_audit": sfx_div_res["metrics"],
            "beat_grid_audit": beat_grid_res["metrics"],
            "lufs_i": audit["metrics"]["loudness"]["lufs_i"],
            "peak_dbfs": audit["metrics"]["loudness"]["peak_dbfs"],
            "mud_pct": audit["metrics"]["band_pct"]["mud_100_350"],
            "voice_pct": audit["metrics"]["band_pct"]["voice_350_2500"],
            "detail_air_pct": audit["metrics"]["detail_air_pct"],
        }

    if enable_checkpoint:
        results["finalization_warning"] = checkpoint_manager.get_finalization_warning(cp_root)

    return results


def main() -> int:
    ap = argparse.ArgumentParser(description="Declarative multi-aspect narrative video & 5-stem audio pipeline.")
    ap.add_argument("--beat-sheet", default=str(ROOT / "studio_kit" / "narrative_showcase_beat_sheet.json"))
    ap.add_argument("--aspects", default="16x9,9x16", help="Comma-separated aspect keys: 16x9, 9x16")
    ap.add_argument("--out-dir", default=str(ROOT / "studio_kit" / "renders"))
    ap.add_argument("--debug-safe-zone", action="store_true", help="Overlay translucent platform safe-zone grid for layout review")
    ap.add_argument("--brand", default=None, help="Brand profile name in studio_kit/brands/ or JSON path")
    ap.add_argument("--var", action="append", default=[], help="Override {{variable}} as key=value")
    ap.add_argument("--no-checkpoint", action="store_true", help="Disable automatic pre-render checkpoint snapshot")
    ap.add_argument("--checkpoint-mode", choices=("full", "json_only"), default="full")
    ap.add_argument("--preview-animatic", action="store_true", help="Render fast 360p 15fps rough animatic with final audio for quick pacing checks")
    args = ap.parse_args()

    ov_vars: dict[str, str] = {}
    for item in args.var:
        if "=" in item:
            k, v = item.split("=", 1)
            ov_vars[k.strip()] = v.strip()

    res = run_pipeline(
        pathlib.Path(args.beat_sheet),
        [x.strip() for x in args.aspects.split(",") if x.strip()],
        out_dir=pathlib.Path(args.out_dir),
        debug_safe_zone=args.debug_safe_zone,
        brand_kit=args.brand,
        var_overrides=ov_vars or None,
        enable_checkpoint=not args.no_checkpoint,
        checkpoint_mode=args.checkpoint_mode,
        preview_animatic=args.preview_animatic,
    )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
