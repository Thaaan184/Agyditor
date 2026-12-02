import importlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parent.parent


def _env_with_bin() -> dict[str, str]:
    env = os.environ.copy()
    env["PATH"] = f"{ROOT / 'bin'};{env.get('PATH', '')}"
    env["HYPERFRAMES_FFMPEG_PATH"] = str(ROOT / "bin" / "ffmpeg.exe")
    env["HYPERFRAMES_FFPROBE_PATH"] = str(ROOT / "bin" / "ffprobe.exe")
    return env


def test_ffmpeg_ffprobe_and_ytdlp_binaries():
    for exe, flag in (("ffmpeg.exe", "-version"), ("ffprobe.exe", "-version"), ("yt-dlp.exe", "--version")):
        bin_path = ROOT / "bin" / exe
        assert bin_path.exists(), f"bin/{exe} missing"
        res = subprocess.run([str(bin_path), flag], capture_output=True, text=True, check=False)
        assert res.returncode == 0, f"{exe} {flag} failed: {res.stderr}"


def test_weftcut_desktop_and_mcp_cli():
    weftcut_cli = ROOT / "bin" / "weftcut.exe"
    assert weftcut_cli.exists(), "bin/weftcut.exe missing"
    ver = subprocess.run([str(weftcut_cli), "--version"], capture_output=True, text=True, check=False)
    assert ver.returncode == 0, f"weftcut --version failed: {ver.stderr}"
    cfg = subprocess.run([str(weftcut_cli), "print-config"], capture_output=True, text=True, check=False)
    assert cfg.returncode == 0, f"weftcut print-config failed: {cfg.stderr}"
    assert "mcp" in cfg.stdout.lower()

    local_app = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "WeftCut" / "WeftCut.exe"
    d_app = ROOT / "tools" / "WeftCut" / "WeftCut.exe"
    assert d_app.exists() or local_app.exists(), "WeftCut.exe desktop app not found"


def test_onetake_official_repo_and_motion_suite():
    onetake_dir = ROOT / ".agents" / "skills" / "onetake"
    for rel in ("SKILL.md", "lib/motion.js", "scripts/render.py", "scripts/sfx_palette.py", "scripts/probe.py", "scripts/test_motion.js"):
        assert (onetake_dir / rel).exists(), f"Missing OneTake file: {rel}"

    res = subprocess.run(
        ["node", str(onetake_dir / "scripts" / "test_motion.js")],
        capture_output=True,
        text=True,
        env=_env_with_bin(),
        check=False,
    )
    assert res.returncode == 0, f"OneTake test_motion.js failed:\n{res.stdout}\n{res.stderr}"
    assert "ALL PASS" in res.stdout


def test_hyperframes_official_cli_and_skills():
    for skill in ("hyperframes", "hyperframes-cli", "hyperframes-registry"):
        assert (ROOT / ".agents" / "skills" / skill / "SKILL.md").exists(), f"Missing HyperFrames skill: {skill}"

    res = subprocess.run(
        "npx hyperframes --version",
        shell=True,
        capture_output=True,
        text=True,
        env=_env_with_bin(),
        check=False,
    )
    assert res.returncode == 0, f"npx hyperframes --version failed: {res.stderr}"
    assert res.stdout.strip() != ""

    doc = subprocess.run(
        "npx hyperframes doctor --json",
        shell=True,
        capture_output=True,
        text=True,
        env=_env_with_bin(),
        check=False,
    )
    assert doc.returncode == 0, f"hyperframes doctor failed: {doc.stderr}"
    payload = json.loads(doc.stdout[doc.stdout.find("{") :])
    checks = {c["name"]: c for c in payload["checks"]}
    assert checks["FFmpeg"]["ok"] is True, checks["FFmpeg"]
    assert checks["FFprobe"]["ok"] is True, checks["FFprobe"]
    assert checks["Chrome"]["ok"] is True, checks["Chrome"]
    assert payload["_meta"].get("skillsOutdated", 0) == 0
    assert payload["_meta"].get("skillsMissing", 0) == 0


def test_kasta_1_video_and_threejs_skills():
    assert (ROOT / ".agents" / "skills" / "ffmpeg-skill" / "SKILL.md").exists()
    assert (ROOT / ".agents" / "skills" / "claude-shorts" / "SKILL.md").exists()

    barty_skills = (
        "explainer-default",
        "explainer-engaging",
        "explainer-high-energy",
        "motion-broll",
        "object-separation",
        "sound-effects",
    )
    for skill in barty_skills:
        p = ROOT / ".agents" / "skills" / skill / "SKILL.md"
        assert p.exists(), f"Missing Barty-Bart skill: {skill}"
        assert p.read_text(encoding="utf-8").startswith("---"), f"Missing frontmatter in {skill}"

    threejs_skills = (
        "threejs-animation",
        "threejs-asset-pipeline",
        "threejs-fundamentals",
        "threejs-geometry",
        "threejs-interaction",
        "threejs-lighting",
        "threejs-loaders",
        "threejs-materials",
        "threejs-performance",
        "threejs-postprocessing",
        "threejs-react-three-fiber",
        "threejs-shaders",
        "threejs-textures",
    )
    for skill in threejs_skills:
        p = ROOT / ".agents" / "skills" / skill / "SKILL.md"
        assert p.exists(), f"Missing Three.js skill: {skill}"


def test_kasta_2_adapted_skills_for_windows_and_free_audio():
    ghost = (ROOT / ".agents" / "skills" / "ghost-editor" / "SKILL.md").read_text(encoding="utf-8")
    assert "Windows & Option A Local Studio Adaptation" in ghost
    assert "bin/ffmpeg.exe" in ghost
    assert "faster-whisper" in ghost

    mvd = (ROOT / ".agents" / "skills" / "motion-video-director" / "SKILL.md").read_text(encoding="utf-8")
    assert "Windows & 100% Free Local Audio Adaptation" in mvd
    assert "NO Paid ElevenLabs" in mvd
    assert "faster-whisper" in mvd


def test_weftcut_and_custom_skills_present():
    driving = ROOT / ".agents" / "skills" / "driving-weftcut"
    assert (driving / "SKILL.md").exists()
    assert (driving / "references" / "mcp.md").exists()
    assert (driving / "references" / "motif-authoring.md").exists()
    assert (ROOT / ".agents" / "skills" / "editing-gaming-clips" / "SKILL.md").exists()
    assert (ROOT / ".agents" / "skills" / "managing-video-brand" / "SKILL.md").exists()
    directing = ROOT / ".agents" / "skills" / "directing-agy-video"
    assert (directing / "SKILL.md").exists()
    assert (directing / "references" / "studio-catalog.md").exists()
    dir_txt = (directing / "SKILL.md").read_text(encoding="utf-8")
    assert dir_txt.startswith("---") and "name: directing-agy-video" in dir_txt
    assert "Mode A" in dir_txt and "Mode B" in dir_txt
    assert "Creative Brief Q&A" in dir_txt


def test_python_audio_and_vision_dependencies():
    for mod in ("numpy", "scipy", "PIL", "matplotlib", "fontTools", "brotli", "cv2", "playwright", "faster_whisper", "librosa"):
        assert importlib.import_module(mod) is not None


def test_authored_studio_files_antislop_clean():
    authored_paths = (
        "README.md",
        "GEMINI.md",
        "DESIGN.md",
        ".agents/skills/managing-video-brand/SKILL.md",
        ".agents/skills/managing-video-brand/resources/video-design-tokens.json",
        ".agents/skills/managing-video-brand/resources/style-profiles.md",
        ".agents/skills/driving-weftcut/SKILL.md",
        ".agents/skills/editing-gaming-clips/SKILL.md",
        ".agents/skills/directing-agy-video/SKILL.md",
        ".agents/skills/directing-agy-video/references/studio-catalog.md",
        "studio_kit/motion_primitives.js",
        "studio_kit/keyframe_rig.js",
        "studio_kit/optical_stage.js",
        "studio_kit/occlusion_cutout.py",
        "studio_kit/demo_showcase.html",
        "studio_kit/render_showcase.py",
        "studio_kit/demo_showcase_v2.html",
        "studio_kit/render_showcase_v2.py",
        "references/transitions_study/TRANSITIONS_GUIDE.md",
        "references/transitions_study_v2/TRANSITIONS_V2_GUIDE.md",
        "references/text_motion_study/TEXT_MOTION_GUIDE.md",
        "references/depth_optical_study/DEPTH_OPTICS_ARCHITECTURE.md",
        "references/sound_cinematography_study/SOUND_CINEMA_ARCHITECTURE.md",
        "references/editorial_classup_study/EDITORIAL_CLASSUP_GUIDE.md",
        "references/narrative_typography_study/NARRATIVE_TYPOGRAPHY_SAFEZONE_GUIDE.md",
        "references/kmn_style_study/SLIDE_RAMP_MANIPULATION_GUIDE.md",
        "references/veo_flow_bridge_study/VEO_FLOW_PIPELINE_GUIDE.md",
        "references/rotoscope_local_study/LOCAL_ROTOSCOPE_GUIDE.md",
        "references/functional_upgrades_v9/STUDIO_V9_FUNCTIONAL_UPGRADES.md",
        "references/v10_craft_and_broll_study/STUDIO_V10_CRAFT_MOTION_BROLL_GUIDE.md",
        "references/v11_dom_tracking_review_study/STUDIO_V11_DOM_TRACKING_REVIEW_GUIDE.md",
        "references/v12_empirical_overhaul/EMPIRICAL_AUDIT_V12_GUIDE.md",
        "studio_kit/transition_engine.py",
        "studio_kit/craft_gate.py",
        "studio_kit/audio_dedup.py",
        "studio_kit/visual_overlays.py",
        "studio_kit/inframe_fx.py",
        "studio_kit/build_sound_index.py",
        "studio_kit/organize_sound_library.py",
        "studio_kit/beat_sheet.py",
        "studio_kit/broll_planner.py",
        "studio_kit/takes_dom.py",
        "studio_kit/motion_tracker.py",
        "studio_kit/review_viewer.py",
        "studio_kit/review_viewer.html",
        "studio_kit/acoustic_audit.py",
        "studio_kit/sound_engine.py",
        "studio_kit/context_router.py",
        "studio_kit/color_grade.py",
        "studio_kit/safe_zones.py",
        "studio_kit/rotoscope_engine.py",
        "studio_kit/slide_ramp_engine.py",
        "studio_kit/veo_bridge.py",
        "studio_kit/checkpoint_manager.py",
        "studio_kit/stock_fetcher.py",
        "studio_kit/brand_vars.py",
        "studio_kit/brands/default.json",
        "studio_kit/tactile_scene_kit.html",
        "studio_kit/narrative_composer.py",
        "studio_kit/narrative_showcase_beat_sheet.json",
    )
    for rel in authored_paths:
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "\u2014" not in text, f"Forbidden em dash in {rel}"
        assert "\u2013" not in text, f"Forbidden en dash in {rel}"

    gemini_text = (ROOT / "GEMINI.md").read_text(encoding="utf-8")
    design_text = (ROOT / "DESIGN.md").read_text(encoding="utf-8")
    for text in (gemini_text, design_text):
        for tool in ("WeftCut", "HyperFrames", "OneTake", "Three.js", "ghost-editor", "motion-video-director", "studio_kit"):
            assert tool in text, f"Missing {tool} reference"

    tokens = json.loads(
        (ROOT / ".agents" / "skills" / "managing-video-brand" / "resources" / "video-design-tokens.json").read_text(
            encoding="utf-8"
        )
    )
    assert "Segoe UI" not in json.dumps(tokens), "Unbundled Segoe UI fallback must not appear in video tokens"
    for family, rel_font in tokens["typography"]["local_font_files"].items():
        font_path = ROOT / rel_font
        assert font_path.exists() and font_path.stat().st_size > 1000, f"Missing bundled font {family}: {rel_font}"


def test_studio_kit_primitives_and_sfx():
    sfx_dir = ROOT / "studio_kit" / "sfx"
    for name in ("click.ogg", "impact.ogg", "pop.ogg", "riser.ogg", "tick.ogg", "whoosh.ogg"):
        assert (sfx_dir / name).exists(), f"Missing studio SFX: {name}"

    res = subprocess.run(
        [
            "node",
            "-e",
            (
                "const m = require('./studio_kit/motion_primitives.js');"
                "if (Math.abs(m.CURVES.appleOut(1) - 1) > 1e-5) throw new Error('appleOut');"
                "if (m.spring(0, {from:-100, to:0}) !== -100) throw new Error('spring');"
                "if (m.appleFollowerChar(0.0, 0, 0).blurPx < 5) throw new Error('appleFollower');"
                "if (m.ghostEchoPair(0.1, 0).ghost.opacity <= 0) throw new Error('ghostEcho');"
                "if (!m.rollingSlotColumn(1.2, 0, 0).settled) throw new Error('rollingSlot');"
                "if (m.spatial3DCameraWord(0, -400, {focalZ:0}).dofBlurPx <= 0) throw new Error('spatial3D');"
                "if (!m.foregroundOcclusionWipe(0.2, 0).clipPathPolygon.includes('polygon')) throw new Error('wipe');"
                "if (m.smoothMaskReveal(0.25, 0).edgeBlurPx <= 0) throw new Error('smoothMask');"
                "if (!m.angledSplitZoom(0.12, 0).clipPolygon.includes('polygon')) throw new Error('splitZoom');"
                "const sc = m.splitSCurveHandoff(1.05, 1.0, {durOutS:0.24, durInS:0.34}); if (sc.outgoing.opacity !== 0 || sc.incoming.opacity <= 0) throw new Error('splitS');"
                "const ac = m.asymmetricCaptionLayout(['OKAY', 'GUYS SO', 'THIS'], 1); if (ac[1].tier !== 'hero' || ac[1].scale <= 1.2) throw new Error('asym');"
                "if (m.matchCutSplitWipe(0.5, 0, {durationS:0.36}).splitPct < 49) throw new Error('matchSplit');"
                "const c2d = m.camera2DTypographyState(0.95, [{t:0,x:0,y:0,zoom:1},{t:1.0,x:200,y:80,zoom:1.3}], {preBeatLeadS:0.083, transitionS:0.28}); if (c2d.stopIndex !== 1 || c2d.camX <= 0) throw new Error('cam2d');"
                "const ncw = m.narrativeClusterWord(1.15, 1.0); if (!ncw.visible || ncw.opacity <= 0.5) throw new Error('clusterWord');"
                "const gts = m.goldenTypeScale(16); if (gts.bodyPx !== 16 || gts.headlinePx < 40 || gts.gridUnitPx !== 8) throw new Error('goldenScale');"
                "const sr = m.slideSpeedRampState(1.98, 2.0, {rampDurationS:0.20, peakSpeed:12.0}); if (!sr.active || sr.speedMult <= 8.0 || Math.abs(sr.fgShiftPx) <= Math.abs(sr.bgShiftPx)) throw new Error('slideRamp');"
            ),
        ],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, f"studio_kit/motion_primitives.js test failed: {res.stderr}"


def test_starter_motifs_contract_and_self_contained():
    motifs_root = ROOT / "studio_kit" / "motifs"
    expected = (
        "apple-follower-reveal",
        "ghost-echo-kinetic",
        "rolling-cylinder-slot",
        "kinetic-3d-spatial",
        "cylinder-3d-orbit",
        "signature-glow-trim",
    )
    root_primitives = (ROOT / "studio_kit" / "motion_primitives.js").read_text(encoding="utf-8")
    root_rig = (ROOT / "studio_kit" / "keyframe_rig.js").read_text(encoding="utf-8")
    root_optics = (ROOT / "studio_kit" / "optical_stage.js").read_text(encoding="utf-8")
    three_bundle = ROOT / "studio_kit" / "vendor" / "three_optical.bundle.js"
    assert three_bundle.exists() and three_bundle.stat().st_size > 200_000, "Missing offline three_optical.bundle.js"
    assert "cdn.jsdelivr.net" not in three_bundle.read_text(encoding="utf-8"), "CDN URL leaked in three_optical.bundle.js"

    allowed_prop_types = {"string", "color", "number", "enum", "media"}

    for name in expected:
        mdir = motifs_root / name
        manifest_path = mdir / "manifest.json"
        index_path = mdir / "index.html"
        assert manifest_path.exists() and index_path.exists(), f"Missing Motif files for {name}"

        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert manifest.get("name"), f"Empty Motif name in {name}"
        size = manifest.get("size")
        assert isinstance(size, list) and len(size) == 2 and all(1 <= s <= 8192 for s in size), f"Bad size in {name}"
        assert manifest.get("default_duration_s", 0) >= 3.0, f"Title/overlay hold too short in {name}"
        for rel_font in manifest.get("fonts", []):
            assert (mdir / rel_font).exists(), f"Missing bundled Motif font {rel_font} in {name}"
        for prop_key, spec in manifest.get("props_schema", {}).items():
            assert spec.get("type") in allowed_prop_types, f"Invalid prop type {prop_key} in {name}"
            assert "default" in spec, f"Missing default for {prop_key} in {name}"

        html = index_path.read_text(encoding="utf-8")
        assert "motif.define" in html, f"Missing motif.define in {name}"
        assert "document.fonts.load" in html, f"Missing explicit document.fonts.load in {name}"
        assert "background: transparent" in html, f"Motif canvas must default transparent in {name}"
        assert "\u2014" not in html and "\u2013" not in html, f"Forbidden dash in {name}"
        ext_urls = [u for u in re.findall(r"https?://[^\s\"'<>]+", html) if u != "http://www.w3.org/2000/svg"]
        assert not ext_urls, f"Forbidden external URLs {ext_urls} in {name}"
        for bad in ("<nav", "<header", "<button", "Segoe UI"):
            assert bad not in html, f"Forbidden web/external pattern '{bad}' in {name}"

        assert (mdir / "motion_primitives.js").read_text(encoding="utf-8") == root_primitives, (
            f"motion_primitives.js drifted in {name}"
        )
        if (mdir / "keyframe_rig.js").exists():
            assert (mdir / "keyframe_rig.js").read_text(encoding="utf-8") == root_rig, (
                f"keyframe_rig.js drifted in {name}"
            )
        if (mdir / "optical_stage.js").exists():
            assert (mdir / "optical_stage.js").read_text(encoding="utf-8") == root_optics, (
                f"optical_stage.js drifted in {name}"
            )


def test_v2_keyframe_rig_optics_and_occlusion_tools():
    res = subprocess.run(
        [
            "node",
            "-e",
            (
                "const rig = require('./studio_kit/keyframe_rig.js');"
                "const opt = require('./studio_kit/optical_stage.js');"
                "const cam = rig.resolveCameraState({ positionTrack: [{u:0,v:[0,0,7],ease:'aeWhipOut'},{u:1,v:[0,0,3.5]}], focalLengthMm: 35, aperturePx: 64 }, 0.5, 2.0, 9/16);"
                "const p1 = rig.projectWorldToScreen([0, 0, 1.0], cam, 1080, 1920);"
                "if (!p1.visible || p1.scale <= 0) throw new Error('projection');"
                "if (Math.abs(rig.solveDollyZoomFov(4, 40, 2) - 70.96) > 1.5) throw new Error('dolly');"
                "if (rig.evalTrack(rig.popOvershootTrack(0, 0.34, 1.06), 0.23, 1.0) <= 1.02) throw new Error('pop');"
                "if (!rig.flashStrobeEval(0.02, 0, 0.32, 3).active) throw new Error('flash');"
                "if (rig.toWeftCutLayerPlan({foregroundCutout:'a.png',transitionAdjustment:'MotionTileWhip'}).length !== 4) throw new Error('sandwich');"
                "if (!opt.MotionTileWhipShader.fragmentShader.includes('uMirrorEdges')) throw new Error('mt');"
                "if (!opt.OpticalRadialMatchShader.fragmentShader.includes('uChromatic')) throw new Error('radial');"
                "if (!opt.FlashCutoutStrobeShader.fragmentShader.includes('uInvertMix')) throw new Error('strobe');"
            ),
        ],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, f"v2 rig/optics Node test failed: {res.stderr}"
    assert importlib.import_module("rembg") is not None


def test_baseline_showcase_render_artifacts():
    ffprobe = ROOT / "bin" / "ffprobe.exe"
    for fname, sheet_name, min_dur in (
        ("baseline_showcase.mp4", "showcase_sheet.jpg", 8.0),
        ("showcase_v2_depth_optics.mp4", "showcase_v2_sheet.jpg", 8.5),
    ):
        mp4 = ROOT / "studio_kit" / "renders" / fname
        sheet = ROOT / "studio_kit" / "renders" / sheet_name
        assert mp4.exists() and mp4.stat().st_size > 100_000, f"Missing rendered {fname}"
        assert sheet.exists() and sheet.stat().st_size > 20_000, f"Missing sheet {sheet_name}"

        probe = subprocess.run(
            [
                str(ffprobe),
                "-v",
                "error",
                "-show_entries",
                "format=duration:stream=codec_type,codec_name,width,height,r_frame_rate",
                "-of",
                "json",
                str(mp4),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        data = json.loads(probe.stdout)
        streams = {s["codec_type"]: s for s in data["streams"]}
        assert streams["video"]["width"] == 1080
        assert streams["video"]["height"] == 1920
        assert streams["video"]["r_frame_rate"] == "60/1"
        assert streams["audio"]["codec_name"] == "aac"
        assert float(data["format"]["duration"]) >= min_dur


def test_v3_sound_palette_index_and_zero_waste_beat_sheet():
    import sys

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import beat_sheet

    idx_path = ROOT / "studio_kit" / "sound_palette_index.json"
    assert idx_path.exists(), "Missing studio_kit/sound_palette_index.json"
    idx = json.loads(idx_path.read_text(encoding="utf-8"))
    assert idx["total_assets"] >= 145
    assert idx["by_spectrum_role"]["room_bed"] >= 3
    assert idx["by_spectrum_role"]["sub_low"] >= 10
    assert idx["by_spectrum_role"]["high_air"] >= 10

    nar_sheet = beat_sheet.validate_beat_sheet_file(ROOT / "studio_kit" / "narrative_showcase_beat_sheet.json")
    assert nar_sheet["ok"] is True, nar_sheet
    assert nar_sheet["metrics"]["shot_cv"] >= 0.25
    assert nar_sheet["metrics"]["causal_sfx_count"] >= 5

    bad_sheet = {
        "title": "Bad Test",
        "profile": "narrative-film",
        "sound_palette": "organic-cinema",
        "beats": [
            {
                "id": "b1",
                "t_start": 0.0,
                "t_end": 4.0,
                "shot_type": "b_roll",
                "visual_subject": "Floating amber prism on cyberpunk grid",
                "narrative_purpose": "Valid visual beat purpose here",
                "audio_intent": {"strategy": "dry"},
            },
            {
                "id": "b2",
                "t_start": 4.0,
                "t_end": 8.0,
                "shot_type": "kinetic_card",
                "narrative_purpose": "Missing visual subject on beat two",
                "audio_intent": {"strategy": "dry"},
            },
            {
                "id": "b3",
                "t_start": 8.0,
                "t_end": 12.0,
                "shot_type": "kinetic_card",
                "visual_subject": "Real desk typing footage closeup",
                "narrative_purpose": "Closing beat without dynamic rest",
                "audio_intent": {"strategy": "dry"},
            },
        ],
        "silence_pockets": [],
        "sound_cues": [{"id": "c1", "intensity": "hero", "raw_sine": True, "layers": []}],
    }
    res = beat_sheet.validate_beat_sheet(bad_sheet)
    assert res["ok"] is False
    joined = "\n".join(res["errors"])
    assert "broll_justification" in joined
    assert "abstract placeholder" in joined
    assert "visual_subject" in joined
    assert "raw sine" in joined
    assert "visual_cause" in joined
    assert "hero cue" in joined

    monotony_sheet = {
        "title": "Monotony Check",
        "profile": "narrative-film",
        "sound_palette": "organic-cinema",
        "beats": [
            {
                "id": f"m{i}",
                "t_start": float(i * 2),
                "t_end": float((i + 1) * 2),
                "shot_type": "kinetic_card",
                "visual_subject": f"Tactile craft card number {i}",
                "narrative_purpose": "Repeating card without rhythm change.",
                "on_screen_copy": "This is effortless not just fast, it's magic.",
                "audio_intent": {"strategy": "dry"},
            }
            for i in range(4)
        ],
        "silence_pockets": [{"t0": 3.0, "t1": 3.5}],
        "sound_cues": [],
    }
    mres = beat_sheet.validate_beat_sheet(monotony_sheet)
    assert mres["ok"] is False
    mjoined = "\n".join(mres["errors"])
    assert "monotony" in mjoined.lower()
    assert "effortless" in mjoined.lower()
    assert any("negative parallelism" in w.lower() for w in mres["warnings"])


def test_v3_sound_engine_carving_and_hall_tail(tmp_path):
    import sys

    import numpy as np
    import soundfile as sf

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import sound_engine

    # Extract real 2.2s human voice clip from bundled ffmpeg-skill demo video
    vo_clip = tmp_path / "vo_sample.wav"
    ffmpeg = str(ROOT / "bin" / "ffmpeg.exe")
    subprocess.run(
        [
            ffmpeg,
            "-y",
            "-v",
            "error",
            "-t",
            "2.2",
            "-i",
            str(ROOT / ".agents" / "skills" / "ffmpeg-skill" / "demos" / "footage" / "veo_talk_en.mp4"),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "48000",
            str(vo_clip),
        ],
        check=True,
    )

    eng = sound_engine.SoundEngine5Stem(dur_s=4.5, profile="editorial-clean")
    eng.add_room_tone("se/ambience__fs-329569-roomtone-bedroom-yew", gain_db=-34.0)
    eng.add_voice(vo_clip, start_s=0.35)
    eng.add_music_bed(
        segments=[{"start_s": 0.0, "end_s": 3.4, "src_offset_s": 0.0, "lead_in_reverse": False, "hall_tail": True}],
        gain_db=-16.0,
        loop_end_rise_s=0.6,
    )
    eng.add_silence_pocket(3.45, 3.95, fade_ms=25.0)
    eng.add_layered_transition(t_s=2.45, pre_lap_ms=100.0)
    plan = eng.render_mix(tmp_path / "out_stems", target_lufs=-16.0, export_stems=True)

    assert Path(plan["master_wav"]).exists()
    for sname in ("stem_voice.wav", "stem_ambience.wav", "stem_foley.wav", "stem_transitions.wav", "stem_music.wav"):
        assert Path(plan["stems"][sname]).exists()

    # Confirm 9-band voice carving actually attenuated music mid pocket during speech vs silence
    mus, _ = sf.read(plan["stems"]["stem_music.wav"], dtype="float64")
    active_rms = float(np.sqrt(np.mean(mus[int(0.6 * 48000) : int(2.2 * 48000)] ** 2)))
    assert active_rms > 0.0
    pocket_rms = float(np.sqrt(np.mean(mus[int(3.55 * 48000) : int(3.85 * 48000)] ** 2)))
    assert pocket_rms < active_rms * 0.25


def test_declarative_composer_music_dip_and_overlay_plan(tmp_path):
    import sys

    import numpy as np
    import soundfile as sf

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import narrative_composer

    custom_sheet = {
        "title": "Custom Project",
        "profile": "narrative-film",
        "sound_palette": "organic-cinema",
        "duration_s": 4.0,
        "bpm": 100.0,
        "beats": [
            {
                "id": "c1",
                "t_start": 0.0,
                "t_end": 1.6,
                "shot_type": "visual_proof",
                "visual_subject": "Harbor city dusk footage",
                "narrative_purpose": "Establish setting cleanly.",
                "audio_intent": {"strategy": "ambience"},
            },
            {
                "id": "c2",
                "t_start": 1.6,
                "t_end": 4.0,
                "shot_type": "tactile_diagram",
                "visual_subject": "Craft cutting mat cards",
                "narrative_purpose": "Explain cut structure.",
                "audio_intent": {"strategy": "music dip"},
            },
        ],
        "silence_pockets": [],
        "sound_cues": [
            {
                "id": "room",
                "bus": "ambience",
                "contrast_rule": "room_tone_bed",
                "layers": [{"asset": "se/ambience__fs-426767-apartment-room-tone-wav", "spectrum_role": "room_bed"}],
            }
        ],
        "music_plan": {
            "enabled": True,
            "gain_db": -16.0,
            "dips": [{"t0": 2.2, "t1": 3.4, "db": -12.0, "fade_ms": 120.0}],
        },
        "overlays": {
            "wave_badges": [{"t0": 0.2, "t1": 1.2, "label": "Custom Wave", "bus": "ambience"}],
            "music_dip_ui": {"t0": 2.0, "t1": 3.8, "sample_t0": 1.6, "sample_t1": 3.9},
        },
    }
    plan, ov = narrative_composer.build_narrative_audio(custom_sheet, tmp_path / "custom_audio")
    assert Path(plan["master_wav"]).exists()
    assert ov["waveBadges"][0]["label"] == "Custom Wave"
    assert len(ov["waveBadges"][0]["bars"]) == 28
    assert len(ov["musicDipUi"]["bars"]) == 48

    mus, _ = sf.read(plan["stems"]["stem_music.wav"], dtype="float64")
    pre_dip = float(np.sqrt(np.mean(mus[int(0.5 * 48000) : int(1.4 * 48000)] ** 2)))
    in_dip = float(np.sqrt(np.mean(mus[int(2.45 * 48000) : int(3.15 * 48000)] ** 2)))
    assert in_dip < pre_dip * 0.40


def test_v3_acoustic_audit_catches_v2_mud_and_passes_narrative_dual_aspect():
    import sys

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import acoustic_audit

    v2_res = acoustic_audit.audit_media(
        ROOT / "studio_kit" / "renders" / "showcase_v2_depth_optics.mp4",
        profile="mograph_sfx",
    )
    assert v2_res["ok"] is False
    v2_fail_text = " ".join(v2_res["failures"])
    assert "mud" in v2_fail_text.lower()
    assert "clarity & air" in v2_fail_text.lower()

    ffprobe = ROOT / "bin" / "ffprobe.exe"
    beat_path = ROOT / "studio_kit" / "narrative_showcase_beat_sheet.json"
    for stem, exp_w, exp_h in (
        ("narrative_cinema_16x9", 1920, 1080),
        ("narrative_shorts_9x16", 1080, 1920),
    ):
        mp4 = ROOT / "studio_kit" / "renders" / f"{stem}.mp4"
        sheet = ROOT / "studio_kit" / "renders" / f"{stem}_sheet.jpg"
        arc = ROOT / "studio_kit" / "renders" / f"{stem}_audio_arc.png"
        assert mp4.exists() and mp4.stat().st_size > 200_000, f"Missing {mp4}"
        assert sheet.exists() and sheet.stat().st_size > 20_000, f"Missing {sheet}"
        assert arc.exists() and arc.stat().st_size > 20_000, f"Missing {arc}"

        probe = subprocess.run(
            [
                str(ffprobe), "-v", "error",
                "-show_entries", "format=duration:stream=codec_type,codec_name,width,height,r_frame_rate",
                "-of", "json", str(mp4),
            ],
            capture_output=True, text=True, check=True,
        )
        pdata = json.loads(probe.stdout)
        streams = {s["codec_type"]: s for s in pdata["streams"]}
        assert streams["video"]["width"] == exp_w
        assert streams["video"]["height"] == exp_h
        assert streams["video"]["r_frame_rate"] == "30/1"
        assert streams["audio"]["codec_name"] == "aac"
        assert float(pdata["format"]["duration"]) >= 22.0

        aud = acoustic_audit.audit_media(
            mp4,
            beat_sheet_path=beat_path,
            profile="narrative_voice_film",
            has_bgm=True,
        )
        assert aud["ok"] is True, aud
        assert aud["metrics"]["band_pct"]["mud_100_350"] <= 48.0
        assert aud["metrics"]["band_pct"]["voice_350_2500"] >= 18.0
        assert aud["metrics"]["detail_air_pct"] >= 2.5
        assert aud["metrics"]["dynamics"]["dead_digital_zero_pct"] <= 28.0
        assert aud["metrics"]["pocket_checks"][0]["drop_db"] >= 8.0


def test_v4_editorial_classup_router_luts_tonal_sfx_and_flow(tmp_path):
    import sys

    import numpy as np
    import soundfile as sf

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import acoustic_audit
    import beat_sheet
    import color_grade
    import context_router
    import sound_engine

    # 1. Context Router auto-selects distinct editorial profiles
    assert context_router.route_context("cinematic documentary essay")["profile"] == "cinematic-essay"
    assert context_router.route_context("podcast collage short clip")["profile"] == "podcast-collage-short"
    assert context_router.route_context("youtube breakdown tutorial")["profile"] == "creator-editorial"
    assert context_router.route_context("kinetic reels typography captions")["profile"] == "kinetic-reel-typography"
    for prof in ("cinematic_essay", "podcast_collage_short", "narrative_voice_film", "mograph_sfx"):
        assert prof in acoustic_audit.PROFILE_THRESHOLDS

    # 2. Color Grading 3D .cube LUTs + HSV Ch-2 Density + Halation filtergraph + visual proof sheets
    for preset in ("luda_filmic_warm", "gaku_filmic_teal", "editorial_tungsten_clean", "collage_punch_clean", "neutral_rec709"):
        lut = ROOT / "studio_kit" / "luts" / f"{preset}.cube"
        assert lut.exists() and lut.stat().st_size > 200_000, f"Missing LUT {lut}"
    # Verify lifted blacks & cool cyan-teal split + planar gbrp halation filtergraph
    black_out = color_grade.apply_grade_array(np.array([[[0.0, 0.0, 0.0]]]), "luda_filmic_warm")
    assert float(black_out.mean()) > 0.015 and black_out[0, 0, 2] > black_out[0, 0, 0], "Expected lifted cool black floor"
    chain = color_grade.build_ffmpeg_grade_chain("gaku_filmic_teal", in_label="a", out_label="b")
    assert "lut3d=" in chain and "format=gbrp" in chain and "blend=all_mode=screen" in chain
    assert (ROOT / "studio_kit" / "renders" / "color_grade_proof_sheet.jpg").exists()
    assert (ROOT / "studio_kit" / "renders" / "editorial_styles_proof_sheet.jpg").exists()

    # 3. 24 Free Multiply Sound Tonal SFX + 120 Creator Meme SFX + unified D:\Clip\Edit\Sound library
    idx = json.loads((ROOT / "studio_kit" / "sound_palette_index.json").read_text(encoding="utf-8"))
    assert idx["total_assets"] >= 290
    assert idx["by_pack"]["multiply-sound-tonal"] == 24
    assert idx["by_pack"]["creator-meme-pack"] >= 115
    if Path(r"D:\Clip\Edit\Sound\07_Anime_Voice_SFX\Rie_Kugimiya_VoiceFan\manifest.json").exists():
        assert idx["by_pack"].get("anime-voicefan-kugimiya", 0) == 61
        assert idx["total_assets"] >= 350

    eng = sound_engine.SoundEngine5Stem(dur_s=4.5, profile="organic-cinema")
    if Path(r"D:\Clip\Edit\Sound\07_Anime_Voice_SFX\Rie_Kugimiya_VoiceFan\manifest.json").exists():
        anime_hits = eng.search_assets("chachaan", pack="anime-voicefan-kugimiya", limit=5)
        assert anime_hits and anime_hits[0]["id"] == "anime/01_chachaan_reveal_chime"
        eng.add_asset_cue("anime/01_chachaan_reveal_chime", t_s=0.4, bus="foley", gain_db=-12.0, max_dur_s=1.0)
    eng.add_music_bed(None, gain_db=-18.0, root_hz=146.83, bpm=100.0)
    assert eng.active_music_key in ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
    picked = eng.add_tonal_sfx("tonal_hit", t_s=1.8, auto_match_music=True, gain_db=-8.0, max_dur_s=1.8)
    assert picked.startswith("tonal/")
    eng.add_filter_sweep("music", t0=0.2, t1=1.4, sweep_type="lowpass_open", f_start=320.0, f_end=14000.0)
    plan = eng.render_mix(tmp_path / "tonal_test", target_lufs=-16.0, export_stems=True)
    assert Path(plan["master_wav"]).exists()
    tr_sig, _ = sf.read(plan["stems"]["stem_transitions.wav"], dtype="float64")
    assert float(np.max(np.abs(tr_sig))) > 0.01

    # 4. Flow-of-Motion collision & Transition Restraint warnings in beat_sheet.py
    flow_sheet = {
        "title": "Flow Check",
        "profile": "creator-editorial",
        "sound_palette": "organic-cinema",
        "beats": [
            {
                "id": f"f{i}",
                "t_start": float(i * (1.2 if i % 2 == 0 else 2.2)),
                "t_end": float(i * (1.2 if i % 2 == 0 else 2.2) + (1.0 if i % 2 == 0 else 2.0)),
                "shot_type": "visual_proof",
                "visual_subject": f"Real street clip {i}",
                "narrative_purpose": "Demonstrate flow warning cleanly.",
                "motion_vector": "pan_left" if i % 2 == 0 else "pan_right",
                "transition_in": "dissolve",
                "audio_intent": {"strategy": "ambience"},
            }
            for i in range(5)
        ],
        "silence_pockets": [{"t0": 2.0, "t1": 2.4}],
        "sound_cues": [],
    }
    fres = beat_sheet.validate_beat_sheet(flow_sheet)
    wjoined = "\n".join(fres["warnings"]).lower()
    assert "flow-of-motion clash" in wjoined
    assert "transition restraint" in wjoined


def test_v5_safe_zones_and_narrative_typography_engines():
    import sys
    from playwright.sync_api import sync_playwright

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import beat_sheet
    import safe_zones

    # 1. Unit checks for Universal Vertical Safe Zone collision guard
    bottom_bad = safe_zones.check_rect_against_platform(
        {"x": 120, "y": 1650, "width": 700, "height": 110},
        1080,
        1920,
        platform="universal_vertical",
    )
    assert bottom_bad["safe"] is False
    assert any(v["zone"] == "bottom_caption_ui" for v in bottom_bad["violations"])

    right_bad = safe_zones.check_rect_against_platform(
        {"x": 910, "y": 960, "width": 140, "height": 120},
        1080,
        1920,
        platform="universal_vertical",
    )
    assert right_bad["safe"] is False
    assert any(v["zone"] == "right_action_buttons" for v in right_bad["violations"])

    chest_ok = safe_zones.check_rect_against_platform(
        {"x": 100, "y": 940, "width": 720, "height": 180},
        1080,
        1920,
        platform="universal_vertical",
    )
    assert chest_ok["safe"] is True, chest_ok

    # 2. Live Playwright DOM bounding-box audit across BOTH 9:16 and 16:9 engines
    kit_url = (ROOT / "studio_kit" / "tactile_scene_kit.html").resolve().as_uri()
    plan_9x16 = {
        "aspect": "9x16",
        "narrativeClusters": [
            {
                "t0": 0.0,
                "t1": 2.0,
                "topPct": 50,
                "words": [
                    {"w": "kata", "role": "connector", "t0": 0.0},
                    {"w": "KUNCI", "role": "brush_red", "t0": 0.2},
                    {"w": "AMAN", "role": "oval_red", "t0": 0.4},
                ],
            }
        ],
        "maciekCaptions": [{"t0": 2.0, "t1": 4.0, "lead": "STAY", "hero": "SAFE", "tail": "ABOVE 30%"}],
        "ludaLetterbox": {
            "t0": 4.0,
            "t1": 6.0,
            "actHtml": "ACT I",
            "captions": [{"t0": 4.0, "t1": 6.0, "html": "Quiet frame"}],
        },
        "abTags": [{"t0": 4.0, "t1": 6.0, "label": "SAFE CHECK", "style": "full"}],
    }
    plan_16x9 = {
        "aspect": "16x9",
        "explainerDiagrams": [
            {"t0": 0.0, "t1": 2.0, "mode": "anatomy_ruler", "headlineHtml": "Golden <em>Scale</em>", "bodyText": "Clean grid."},
            {
                "t0": 2.0,
                "t1": 4.0,
                "mode": "flanking_word_field",
                "leftWords": [{"text": "LEFT", "t0": 2.1}],
                "rightWords": [{"text": "RIGHT", "t0": 2.2}],
            },
            {"t0": 4.0, "t1": 6.0, "mode": "chapter_slam", "theme": "crimson", "kicker": "CH 01", "headlineHtml": "SHOW"},
        ],
    }
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel="chrome",
            headless=True,
            args=["--use-gl=angle", "--use-angle=d3d11", "--enable-webgl", "--ignore-gpu-blocklist"],
        )
        c9 = browser.new_context(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
        p9 = c9.new_page()
        p9.goto(kit_url, wait_until="load")
        p9.evaluate("() => document.fonts.ready")
        p9.evaluate("(cfg) => window.__setPlan(cfg)", plan_9x16)
        aud9 = safe_zones.audit_html_safe_zones(p9, [1.0, 3.0, 5.0], width=1080, height=1920, platform="universal_vertical")
        assert aud9["ok"] is True and aud9["checked_elements"] >= 5, aud9
        c9.close()

        c16 = browser.new_context(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
        p16 = c16.new_page()
        p16.goto(kit_url, wait_until="load")
        p16.evaluate("() => document.fonts.ready")
        p16.evaluate("(cfg) => window.__setPlan(cfg)", plan_16x9)
        aud16 = safe_zones.audit_html_safe_zones(p16, [1.0, 3.0, 5.0], width=1920, height=1080, platform="youtube_16x9")
        assert aud16["ok"] is True and aud16["checked_elements"] >= 3, aud16
        c16.close()
        browser.close()

    # 3. Context-aware narrative emphasis balance (no false alarm on cinematic-essay; catches flat streak & >60% overuse)
    def _make_text_sheet(profile: str, emph_list: list[str] | None = None) -> dict:
        return {
            "title": "Typo Balance Test",
            "profile": profile,
            "target_platform": "universal_vertical",
            "sound_palette": "organic-cinema",
            "beats": [
                {
                    "id": f"tb{i}",
                    "t_start": float(i * 2.0),
                    "t_end": float(i * 2.0 + (1.4 if i % 2 == 0 else 2.6)),
                    "shot_type": "visual_proof",
                    "visual_subject": f"Talking head explanation clip {i}",
                    "narrative_purpose": "Explain key story point clearly.",
                    "on_screen_copy": "Every single word matters when viewers read captions quickly.",
                    "emphasis_words": emph_list if emph_list is not None else [],
                    "audio_intent": {"strategy": "voice"},
                }
                for i in range(3)
            ],
            "silence_pockets": [{"t0": 2.0, "t1": 2.4}],
            "sound_cues": [],
        }

    cine_res = beat_sheet.validate_beat_sheet(_make_text_sheet("cinematic-essay"))
    assert not any("flat text warning" in w.lower() for w in cine_res["warnings"]), cine_res["warnings"]

    flat_res = beat_sheet.validate_beat_sheet(_make_text_sheet("creator-editorial"))
    assert any("flat text warning" in w.lower() for w in flat_res["warnings"]), flat_res["warnings"]

    over_res = beat_sheet.validate_beat_sheet(
        _make_text_sheet("creator-editorial", emph_list=["Every", "single", "word", "matters", "when", "viewers", "read"])
    )
    assert any("highlight overuse" in w.lower() for w in over_res["warnings"]), over_res["warnings"]

    # 4. Visual proof sheets & token contract exist
    for fname in ("safe_zone_typo_proof_9x16.jpg", "narrative_typo_longform_proof_16x9.jpg"):
        p = ROOT / "studio_kit" / "renders" / fname
        assert p.exists() and p.stat().st_size > 20_000, f"Missing visual proof sheet {fname}"
    tokens = json.loads(
        (ROOT / ".agents" / "skills" / "managing-video-brand" / "resources" / "video-design-tokens.json").read_text(
            encoding="utf-8"
        )
    )
    assert "platform_safe_zones" in tokens and "universal_vertical" in tokens["platform_safe_zones"]


def test_v7_gsap_emil_skills_and_antislop_pixel():
    # 1. Curated workspace GSAP & Emil Kowalski motion skills
    gsap_skills = ("gsap-core", "gsap-timeline", "gsap-plugins", "gsap-utils", "gsap-performance")
    emil_skills = ("choreograph", "animation-vocabulary", "improve-animations", "review-animations")
    for skill in (*gsap_skills, *emil_skills):
        p = ROOT / ".agents" / "skills" / skill / "SKILL.md"
        assert p.exists(), f"Missing curated motion skill: {skill}"
        assert p.read_text(encoding="utf-8").startswith("---"), f"Missing YAML frontmatter in {skill}"

    # 2. Offline local gsap package + free Webflow plugins
    res = subprocess.run(
        [
            "node",
            "-e",
            (
                "const fs = require('fs');"
                "const { gsap } = require('gsap');"
                "if (!gsap || !gsap.version) throw new Error('gsap missing');"
                "const files = new Set(fs.readdirSync('./node_modules/gsap'));"
                "for (const req of ['SplitText.js','DrawSVGPlugin.js','MorphSVGPlugin.js','CustomEase.js','Flip.js','MotionPathPlugin.js']) {"
                "  if (!files.has(req)) throw new Error('missing plugin ' + req);"
                "}"
            ),
        ],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, f"Offline gsap verification failed: {res.stderr}"

    # 3. Global antislop v4+ with antislop-pixel (when present on host)
    global_antislop = Path.home() / ".gemini" / "config" / "skills" / "antislop"
    if global_antislop.exists():
        ver = (global_antislop / "VERSION").read_text(encoding="utf-8").strip()
        major = int(ver.split(".")[0])
        assert major >= 4, f"Expected antislop v4+, got {ver}"
        assert (global_antislop.parent / "antislop-pixel" / "SKILL.md").exists(), "Missing global antislop-pixel skill"


def test_v7_veo_bridge_and_barrel_roll(tmp_path):
    import sys
    import cv2
    import numpy as np

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import slide_ramp_engine as sre
    import veo_bridge as vb

    assert vb.route_transition_engine("the_roll")["engine"] == "local_free"
    assert vb.route_transition_engine("the_whip")["engine"] == "local_free"
    assert vb.route_transition_engine("the_arc")["engine"] == "google_flow_veo_3_1"

    w, h, fps = 320, 180, 24.0
    frame_a = np.full((h, w, 3), (45, 95, 190), dtype=np.uint8)
    cv2.rectangle(frame_a, (60, 40), (140, 140), (240, 220, 180), -1)
    frame_b = np.full((h, w, 3), (175, 120, 40), dtype=np.uint8)
    cv2.circle(frame_b, (210, 90), 42, (230, 245, 250), -1)

    # 1. Verify local 360 barrel roll preserves bright corners (zero black edges)
    roll_frames = sre.render_barrel_roll_transition([frame_a] * 8, [frame_b] * 8, transition_frames=12, rsmb_strength=0.4)
    assert len(roll_frames) == 12
    for rf in roll_frames:
        assert rf.shape == (h, w, 3)
        tl_mean = float(rf[:12, :12].mean())
        br_mean = float(rf[-12:, -12:].mean())
        assert tl_mean > 20.0 and br_mean > 20.0, f"Black corner detected in barrel roll: tl={tl_mean}, br={br_mean}"

    # 2. Write 3 synthetic MP4s: clip_a, veo_raw (3 static start frames + morph + 3 static end frames), clip_b
    def _write_mp4(frames, path):
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        vw = cv2.VideoWriter(str(path), fourcc, fps, (w, h))
        try:
            for f in frames:
                vw.write(f)
        finally:
            vw.release()

    clip_a_p = tmp_path / "clip_a.mp4"
    clip_b_p = tmp_path / "clip_b.mp4"
    veo_p = tmp_path / "veo_raw.mp4"
    _write_mp4([frame_a] * 12, clip_a_p)
    _write_mp4([frame_b] * 12, clip_b_p)
    morph = [
        cv2.addWeighted(frame_a, 1.0 - (i / 15.0), frame_b, i / 15.0, 0)
        for i in range(1, 16)
    ]
    _write_mp4([frame_a] * 4 + morph + [frame_b] * 4, veo_p)

    # 3. Prepare bridge -> endpoint PNGs + preview + gated manifest
    prep = vb.prepare_bridge(
        clip_a_p,
        clip_b_p,
        tmp_path / "prep",
        style="the_arc",
        bridge_id="b01",
        subject_hint="person at desk",
    )
    assert Path(prep["start_frame_png"]).exists()
    assert Path(prep["end_frame_png"]).exists()
    assert Path(prep["endpoints_preview_jpg"]).exists()
    assert Path(prep["manifest_path"]).exists()
    assert prep["credit_gate"]["requires_user_approval"] is True

    # 4. Stitch bridge -> trims static entry/exit frames, welds MP4, produces 6-tile seam audit sheet
    out_mp4 = tmp_path / "welded.mp4"
    stitched = vb.stitch_bridge(
        clip_a_p,
        veo_p,
        clip_b_p,
        out_mp4,
        start_frame_png=prep["start_frame_png"],
        end_frame_png=prep["end_frame_png"],
        target_bridge_s=0.6,
        lut_preset="gaku_filmic_teal",
    )
    assert Path(stitched["out_mp4"]).exists()
    assert Path(stitched["seam_audit_sheet"]).exists()
    assert stitched["trim_info"]["trim_in_frames"] >= 1
    assert stitched["trim_info"]["trim_out_frames"] >= 1
    probed = vb.probe_video(out_mp4)
    assert probed["width"] == w and probed["height"] == h and probed["duration_s"] > 1.0


def test_v8_local_rotoscope_router_and_guided_filter(tmp_path):
    import sys
    import cv2
    import numpy as np

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import rotoscope_engine as re_mod
    import veo_bridge as vb

    assert re_mod.route_rotoscope("human")["engine"] == "rvm_mobilenetv3"
    assert re_mod.route_rotoscope("human", multi_person=True)["engine"] == "sam2_1_hiera_tiny"
    assert re_mod.route_rotoscope("object")["engine"] == "sam2_1_hiera_tiny"

    assert vb.route_transition_engine("the_set")["engine"] == "local_free"
    assert vb.route_transition_engine("the_set", relighting_required=True)["engine"] == "google_flow_veo_3_1"

    # Verify OpenCV Guided Filter produces intermediate smooth alpha along high-contrast boundaries
    frame = np.zeros((160, 240, 3), dtype=np.uint8)
    frame[:, :] = (30, 40, 50)
    frame[40:120, 70:170] = (210, 220, 230)
    hard_mask = np.zeros((160, 240), dtype=np.uint8)
    hard_mask[40:120, 70:170] = 255
    refined = re_mod.refine_mask_guided(frame, hard_mask, radius=5, eps=1e-3, feather_px=0.8)
    assert refined.shape == (160, 240)
    assert int(refined[80, 120]) == 255
    assert int(refined[10, 10]) == 0
    assert np.any((refined > 0) & (refined < 255)), "Expected smooth edge alpha band from Guided Filter"

    # Verify click grid preview helper on synthetic video
    clip_p = tmp_path / "grid_src.mp4"
    vw = cv2.VideoWriter(str(clip_p), cv2.VideoWriter_fourcc(*"mp4v"), 24.0, (320, 180))
    try:
        vw.write(cv2.resize(frame, (320, 180)))
    finally:
        vw.release()
    grid_meta = re_mod.make_click_grid_preview(clip_p, tmp_path / "grid.jpg", frame_idx=0, work_width=480)
    assert Path(grid_meta["out_jpg"]).exists() and grid_meta["width"] == 480

    # Verify visual proof sheets & CUDA venv when configured on Drive D:
    assert (ROOT / "studio_kit" / "renders" / "roto_rvm_proof_sheet.jpg").exists()
    assert (ROOT / "studio_kit" / "renders" / "roto_sam2_proof_sheet.jpg").exists()
    if re_mod.ROTO_VENV_PY.exists():
        cuda_chk = subprocess.run(
            [str(re_mod.ROTO_VENV_PY), "-c", "import torch; assert torch.cuda.is_available()"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert cuda_chk.returncode == 0, f"roto_venv CUDA check failed: {cuda_chk.stderr}"


def test_v6_slide_ramp_and_footage_manipulation_engine():
    import sys
    import numpy as np

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import slide_ramp_engine as sre

    # 1. S-curve 5-6 frame speed profile peaks cleanly at 1000-1500% (12.0x)
    prof = sre.build_scurve_speed_profile(24, ramp_frames=6, peak_speed=12.0, ramp_side="both")
    assert len(prof) == 24
    assert prof[0]["speed_mult"] == 12.0 and prof[-1]["speed_mult"] == 12.0
    assert prof[12]["speed_mult"] == 1.0

    mapped = sre.map_scurve_source_indices(45, 24, ramp_frames=6, peak_speed=12.0, ramp_side="out")
    assert mapped[0]["src_frame"] == 0.0 and mapped[-1]["src_frame"] <= 44.0

    # 2. Optical-flow motion detector + free RSMB + synthetic mirror-edge whip + occlusion wipe
    h, w = 180, 320
    base = np.zeros((h, w, 3), dtype=np.uint8)
    base[:, :, 0] = 50
    base[40:140, 110:210] = (40, 180, 240)
    shifted = np.roll(base, -14, axis=1)

    det_static = sre.estimate_dominant_motion_vector([base, base, base])
    assert det_static["motion_class"] == "static"

    rsmb_out = sre.apply_optical_flow_rsmb(base, shifted, strength=1.5, num_samples=7, work_width=160)
    assert rsmb_out.shape == shifted.shape and not np.array_equal(rsmb_out, shifted)

    whip_out = sre.apply_synthetic_whip_slide(base, slide_px=-64.0, norm_vel=0.85)
    assert whip_out.shape == base.shape and float(whip_out.mean()) > 10.0  # zero black edge collapse

    clip_b = np.full((h, w, 3), (200, 120, 60), dtype=np.uint8)
    wipe_out = sre.render_occlusion_matte_wipe(base, clip_b, progress_u=0.5, direction="right")
    assert wipe_out.shape == base.shape

    # 3. Visual proof sheet from real footage exists
    proof = ROOT / "studio_kit" / "renders" / "slide_ramp_proof_sheet.jpg"
    assert proof.exists() and proof.stat().st_size > 20_000, f"Missing {proof}"


def test_v9_checkpoint_manager_full_restore_and_compact(tmp_path):
    import sys

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import checkpoint_manager as cm

    proj_dir = tmp_path / "demo_proj"
    proj_dir.mkdir(parents=True, exist_ok=True)
    clip_file = proj_dir / "clip_a.mp4"
    clip_orig_bytes = b"ORIGINAL_VIDEO_BYTES_V1" * 2048
    clip_file.write_bytes(clip_orig_bytes)

    bk_file = proj_dir / "brand.json"
    bk_file.write_text('{"name":"demo","vars":{"brand":"Demo"}}', encoding="utf-8")

    bs_file = proj_dir / "beat_sheet.json"
    sheet_v1 = {
        "duration_s": 4.0,
        "beats": [{"source": str(clip_file), "t0": 0.0, "t1": 4.0}],
        "audio_clips": [],
        "music_plan": {"enabled": False},
    }
    bs_file.write_text(json.dumps(sheet_v1, indent=2), encoding="utf-8")

    r1 = cm.create_checkpoint(bs_file, label="initial_full", project_dir=proj_dir, mode="full", brand_kit_path=bk_file)
    assert r1["rev_id"] == "r001" and r1["mode"] == "full" and r1["media_count"] == 1

    # Second revision sharing identical media should deduplicate in media_store
    bs_file.write_text(json.dumps({"duration_s": 5.0, "beats": sheet_v1["beats"]}, indent=2), encoding="utf-8")
    r2 = cm.create_checkpoint(bs_file, label="second_full", project_dir=proj_dir, mode="full", brand_kit_path=bk_file)
    assert r2["rev_id"] == "r002"
    blobs = list((proj_dir / "checkpoints" / "media_store").iterdir())
    assert len(blobs) == 1, "SHA-256 deduplication should store identical media once"

    # Mutate both beat_sheet and source media, then rewind to r001
    clip_file.write_bytes(b"CORRUPTED_OVERWRITE")
    bs_file.write_text('{"duration_s": 99.0}', encoding="utf-8")

    warn_before = cm.get_finalization_warning(proj_dir)
    assert warn_before["has_heavy_media_backups"] is True and warn_before["media_store_bytes"] == len(clip_orig_bytes)

    restored = cm.restore_checkpoint(proj_dir, "r001", restore_media=True)
    assert restored["restored_rev_id"] == "r001"
    assert restored["restored_media_count"] == 1
    assert restored["safety_checkpoint"]["label"] == "pre_restore_r001"
    assert clip_file.read_bytes() == clip_orig_bytes
    assert json.loads(bs_file.read_text(encoding="utf-8"))["duration_s"] == 4.0

    # Compact to lightweight Option 1 JSON-only after editorial is finished
    comp = cm.compact_checkpoints(proj_dir)
    assert comp["ok"] is True and comp["bytes_freed"] == len(clip_orig_bytes)
    assert not (proj_dir / "checkpoints" / "media_store").exists()
    warn_after = cm.get_finalization_warning(proj_dir)
    assert warn_after["has_heavy_media_backups"] is False and warn_after["full_revisions"] == 0


def test_v9_stock_fetcher_providers_cache_and_attribution(tmp_path):
    import sys

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import stock_fetcher as sf

    # 1. Verify .env parsing & provider gating
    env_file = tmp_path / ".env"
    env_file.write_text("# comment\nPEXELS_API_KEY=demo_pexels_123\n", encoding="utf-8")
    provs = sf.get_available_providers(env_file)
    assert provs["wikimedia"]["enabled"] is True and provs["wikimedia"]["requires_key"] is False
    assert provs["openverse"]["enabled"] is True and provs["openverse"]["requires_key"] is False
    assert provs["pexels"]["enabled"] is True
    assert provs["pixabay"]["enabled"] is False

    # 2. Deterministic offline mock HTTP fetcher verifies normalization, disk cache hit, download, attribution
    calls = {"count": 0}

    def fake_http(url: str, headers, timeout_s: float) -> bytes:
        calls["count"] += 1
        if "commons.wikimedia.org" in url:
            return json.dumps({
                "query": {
                    "pages": {
                        "101": {
                            "pageid": 101,
                            "title": "File:Studio_Camera.jpg",
                            "imageinfo": [{
                                "url": "https://upload.wikimedia.org/studio_camera.jpg",
                                "thumburl": "https://upload.wikimedia.org/thumb.jpg",
                                "width": 1920,
                                "height": 1080,
                                "mime": "image/jpeg",
                                "descriptionurl": "https://commons.wikimedia.org/wiki/File:Studio_Camera.jpg",
                                "extmetadata": {
                                    "LicenseShortName": {"value": "CC BY-SA 4.0"},
                                    "Artist": {"value": "<span>Jane Doe</span>"},
                                },
                            }],
                        }
                    }
                }
            }).encode("utf-8")
        if "api.openverse.org" in url:
            return json.dumps({
                "results": [{
                    "id": "ov-99",
                    "title": "Film Lens",
                    "url": "https://cdn.example.org/lens.png",
                    "thumbnail": "https://cdn.example.org/lens_thumb.png",
                    "width": 1280,
                    "height": 720,
                    "license": "cc0",
                    "license_version": "1.0",
                    "creator": "Open Artist",
                    "foreign_landing_url": "https://openverse.org/image/ov-99",
                }]
            }).encode("utf-8")
        return b"FAKE_IMAGE_PAYLOAD"

    cache_dir = tmp_path / "stock_cache"
    res1 = sf.search_stock("camera", providers=["wikimedia", "openverse", "pixabay"], limit=4, cache_dir=cache_dir, env_path=env_file, http_fetcher=fake_http)
    assert res1["cache_hit"] is False and res1["count"] == 2
    assert "pixabay" in res1["skipped_providers"]
    assert calls["count"] == 2

    res2 = sf.search_stock("camera", providers=["wikimedia", "openverse", "pixabay"], limit=4, cache_dir=cache_dir, env_path=env_file, http_fetcher=fake_http)
    assert res2["cache_hit"] is True and res2["count"] == 2
    assert calls["count"] == 2, "Second identical search should serve directly from disk cache"

    dl1 = sf.download_stock_asset(res1["items"][0], cache_dir=cache_dir, http_fetcher=fake_http)
    assert dl1["ok"] is True and dl1["cache_hit"] is False and Path(dl1["cached_path"]).exists()
    dl2 = sf.download_stock_asset(res1["items"][0], cache_dir=cache_dir, http_fetcher=fake_http)
    assert dl2["cache_hit"] is True

    attr_log = json.loads((cache_dir / "attribution_log.json").read_text(encoding="utf-8"))
    assert len(attr_log["assets"]) == 1


def test_v9_brand_vars_strict_resolution_and_safe_watermark(tmp_path):
    import sys
    import pytest
    from playwright.sync_api import sync_playwright

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import brand_vars as bv
    import safe_zones as sz

    assert "default" in bv.list_brand_kits()
    kit = bv.load_brand_kit("default")
    assert kit["palette"]["ground"] == "#F4EFE6"

    sample_sheet = {
        "target_platform": "universal_vertical",
        "brand_vars": {"episode": "EP-09"},
        "watermark": {"enabled": True, "corner": "top_right", "opacity": 0.78},
        "overlays": {
            "prompt_cards": [{"t0": 0.0, "t1": 2.0, "kicker": "{{channel}}", "headline_html": "{{brand}} {{episode}}"}],
        },
    }
    resolved = bv.apply_brand_kit_to_sheet(sample_sheet, kit, overrides={"episode": "EP-10"}, strict=True, aspect="9x16")
    card = resolved["overlays"]["prompt_cards"][0]
    assert card["kicker"] == "@agystudio" and card["headline_html"] == "AGY Studio EP-10"
    assert resolved["overlays"]["watermark"]["enabled"] is True
    assert resolved["overlays"]["watermark"]["text"] == "AGY Studio"

    # Unresolved variable must fail fast
    bad_sheet = {"overlays": {"prompt_cards": [{"kicker": "{{missing_key}}"}]}}
    with pytest.raises(bv.UnresolvedBrandVariableError) as exc_info:
        bv.apply_brand_kit_to_sheet(bad_sheet, kit, strict=True)
    assert "missing_key" in exc_info.value.missing_keys

    # Every corner must stay strictly inside safe zones for vertical & 16x9
    for plat, w, h in (("universal_vertical", 1080, 1920), ("youtube_16x9", 1920, 1080)):
        for corner in ("top_left", "top_right", "bottom_left", "bottom_right"):
            rect = bv.compute_safe_watermark_rect(plat, w, h, corner=corner)
            assert rect["safe_ok"] is True
            assert sz.check_rect_against_platform(rect["rect_px"], w, h, platform=plat)["safe"] is True

    # Live Playwright DOM safe-zone check of #brand-watermark in tactile_scene_kit.html
    html_uri = (ROOT / "studio_kit" / "tactile_scene_kit.html").as_uri()
    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel="chrome",
            headless=True,
            args=["--use-gl=angle", "--use-angle=d3d11", "--enable-webgl", "--ignore-gpu-blocklist"],
        )
        try:
            page = browser.new_page(viewport={"width": 1080, "height": 1920})
            page.goto(html_uri)
            page.evaluate("async () => { await document.fonts.ready; }")
            wm_plan = {
                "aspect": "9x16",
                "speakerCaptions": [],
                "brandTheme": resolved["overlays"]["brand_theme"],
                "watermark": resolved["overlays"]["watermark"],
            }
            page.evaluate("(p) => window.__setPlan(p)", wm_plan)
            audit = sz.audit_html_safe_zones(page, [0.5], width=1080, height=1920, platform="universal_vertical", selectors=["#brand-watermark"])
            assert audit["ok"] and audit["checked_elements"] >= 1, f"Playwright watermark safe-zone failed: {audit['violations']}"
        finally:
            browser.close()


def test_v9_keyframe_rig_ae_expressions_and_parent_tree():
    rig_js = (ROOT / "studio_kit" / "keyframe_rig.js").as_posix()
    script = f"""
    const assert = require('assert');
    const R = require('{rig_js}');

    // 1. Deterministic wiggle (identical seed/t => bit-identical, distinct t => varies)
    const w1a = R.wiggle(1.25, 2.5, 18, 2, 7, 2);
    const w1b = R.wiggle(1.25, 2.5, 18, 2, 7, 2);
    const w2 = R.wiggle(1.85, 2.5, 18, 2, 7, 2);
    assert.deepStrictEqual(w1a, w1b);
    assert.notStrictEqual(w1a[0], w2[0]);
    assert.ok(Math.abs(w1a[0]) <= 18 && Math.abs(w1a[1]) <= 18);

    // 2. posterizeTime & valueAtTime
    assert.strictEqual(R.posterizeTime(1.09, 12), Math.floor(1.09 * 12) / 12);
    const track = [{{ t: 0, v: 0, ease: 'linear' }}, {{ t: 1, v: 100 }}];
    assert.ok(Math.abs(R.valueAtTime(track, 0.75, 2.0, 0.25) - 50) < 1e-6);

    // 3. loopOut modes (cycle, pingpong, offset, continue)
    assert.ok(Math.abs(R.loopOut(track, 1.25, 2.0, 'cycle') - 25) < 1e-6);
    assert.ok(Math.abs(R.loopOut(track, 1.25, 2.0, 'pingpong') - 75) < 1e-6);
    assert.ok(Math.abs(R.loopOut(track, 1.25, 2.0, 'offset') - 125) < 1e-6);
    assert.ok(Math.abs(R.loopOut(track, 1.5, 2.0, 'continue') - 150) < 2.0);

    // 4. Multi-level parent-child hierarchy (grandparent -> parent -> child)
    const tree = R.resolveLayerTree([
      {{ id: 'gp', position: [100, 50], scale: [2, 2], rotationDeg: 0, opacity: 0.8 }},
      {{ id: 'parent', parent: 'gp', position: [10, 0], scale: [1, 1], rotationDeg: 90, opacity: 0.5 }},
      {{ id: 'child', parent: 'parent', position: [5, 0], scale: [0.5, 0.5], rotationDeg: 0, opacity: 1.0 }}
    ], 0.5, 2.0);
    // gp=(100,50) scale 2 => parent world=(120,50) rot 90; child local (5,0) rotated 90 deg at scale 2 => world=(120, 60)
    assert.ok(Math.abs(tree.parent.position[0] - 120) < 1e-4);
    assert.ok(Math.abs(tree.child.position[0] - 120) < 1e-4);
    assert.ok(Math.abs(tree.child.position[1] - 60) < 1e-4);
    assert.ok(Math.abs(tree.child.scale[0] - 1.0) < 1e-4);
    assert.ok(Math.abs(tree.child.rotationDeg - 90) < 1e-4);
    assert.ok(Math.abs(tree.child.opacity - 0.4) < 1e-4);

    // 5. Cycle guard must throw
    assert.throws(() => R.resolveLayerTree([
      {{ id: 'a', parent: 'b' }},
      {{ id: 'b', parent: 'a' }}
    ], 0, 1), /Cyclic parent layer reference/);
    console.log('V9_RIG_OK');
    """
    proc = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"Node keyframe_rig v9 test failed: {proc.stderr}"
    assert "V9_RIG_OK" in proc.stdout


def test_v10_veo_micro_frame_filler_eligibility_extend_and_hard_cut(tmp_path):
    import sys
    import cv2
    import numpy as np

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import veo_bridge as vb

    # 1. Cross-world pair (different color, luma, geometry, no shared anchor) -> rejected with Opsi 2 local_free
    img_dark_room = np.full((180, 320, 3), (30, 65, 25), dtype=np.uint8)
    cv2.rectangle(img_dark_room, (110, 20), (210, 175), (80, 120, 50), -1)
    img_bright_garage = np.full((180, 320, 3), (220, 215, 210), dtype=np.uint8)
    cv2.line(img_bright_garage, (10, 160), (310, 40), (40, 40, 45), 6)

    p_a = tmp_path / "room.png"
    p_b = tmp_path / "garage.png"
    cv2.imwrite(str(p_a), img_dark_room)
    cv2.imwrite(str(p_b), img_bright_garage)

    cross_route = vb.route_transition_engine("the_arc", same_subject=False, same_space=False, shared_anchor=False)
    assert cross_route["engine"] == "local_free"
    assert cross_route["requires_veo_credits"] is False

    elig_bad = vb.check_filler_eligibility(p_a, p_b, same_subject=False, same_space=False, shared_anchor=False)
    assert elig_bad["eligible"] is False
    assert elig_bad["recommended_engine"] == "local_free"
    assert elig_bad["option_2_fallback"]["engine"] == "local_free"

    # Same-space pair -> eligible
    img_room_2 = img_dark_room.copy()
    cv2.rectangle(img_room_2, (115, 22), (215, 175), (85, 125, 55), -1)
    p_a2 = tmp_path / "room2.png"
    cv2.imwrite(str(p_a2), img_room_2)
    elig_ok = vb.check_filler_eligibility(p_a, p_a2, same_subject=True, same_space=True)
    assert elig_ok["eligible"] is True

    # 2. Prompt audit catches magic VFX triggers and approves physical camera prompt
    bad_p = vb.validate_filler_prompt("Golden flame flares across lens and blooms into another room.")
    assert bad_p["ok"] is False and "flares across" in bad_p["flagged_terms"]
    good_p = vb.validate_filler_prompt(vb.FILLER_MODE_PROMPTS["extend_handle"])
    assert good_p["ok"] is True

    # 3. Prepare First-Frame-only extend_handle + stitch leading clean slice + detect internal hard cut
    w, h, fps = 320, 180, 24.0

    def _write_mp4(frames, path):
        vw = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
        try:
            for fr in frames:
                vw.write(fr)
        finally:
            vw.release()

    clip_a_p = tmp_path / "clip_a.mp4"
    veo_clean_p = tmp_path / "veo_clean.mp4"
    _write_mp4([img_dark_room] * 12, clip_a_p)
    smooth_frames = [
        cv2.addWeighted(img_dark_room, 1.0 - (i / 120.0), img_room_2, i / 120.0, 0)
        for i in range(96)
    ]
    _write_mp4(smooth_frames, veo_clean_p)

    prep_ext = vb.prepare_bridge(clip_a_p, None, tmp_path / "ext_prep", filler_mode="extend_handle")
    assert prep_ext["filler_mode"] == "extend_handle"
    assert prep_ext["end_frame_png"] is None
    assert prep_ext["credit_gate"]["requires_user_approval"] is True

    assert vb.detect_internal_hard_cuts(smooth_frames, fps=fps)["verdict"] == "PASS"
    broken_frames = smooth_frames[:24] + [img_bright_garage] * 24
    cut_audit = vb.detect_internal_hard_cuts(broken_frames, fps=fps)
    assert cut_audit["has_internal_cut"] is True
    assert cut_audit["verdict"] == "REJECT_INTERNAL_CUT"

    ext_out = tmp_path / "extended.mp4"
    stitched_ext = vb.stitch_bridge(
        clip_a_p,
        veo_clean_p,
        None,
        ext_out,
        start_frame_png=prep_ext["start_frame_png"],
        target_bridge_s=1.0,
        max_filler_s=1.0,
        filler_mode="extend_handle",
    )
    assert stitched_ext["filler_mode"] == "extend_handle"
    assert 20 <= stitched_ext["bridge_frames_out"] <= 26
    assert Path(stitched_ext["seam_audit_sheet"]).exists()


def test_v10_rotoscope_matte_quality_and_motion_creativity_audit(tmp_path):
    import sys
    import cv2
    import numpy as np

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import rotoscope_engine as re_mod
    import beat_sheet

    # 1. Ghosted matte + unreadable text occlusion -> flagged with Opsi 2
    ghosted_frame = np.full((180, 320), 240, dtype=np.uint8)
    ghosted_frame[0:72, :] = 110  # 40% semi-transparent ghosting + 60% opaque core
    res_bad = re_mod.evaluate_matte_quality([ghosted_frame] * 4, text_bbox_norm=(0.1, 0.5, 0.9, 0.95))
    assert "GHOSTED_MATTE" in res_bad["warning_codes"]
    assert "HIGH_TEXT_OCCLUSION" in res_bad["warning_codes"]
    assert res_bad["metrics"]["occlusion_status"] == "HIGH_OCCLUSION_UNREADABLE"
    assert len(res_bad["option_2_suggestions"]) >= 3

    # 2. Clean matte with stylistic <=30% text overlap -> clean
    clean_frame = np.zeros((180, 320), dtype=np.uint8)
    clean_frame[30:170, 90:180] = 255  # centered slim subject (~22% total coverage)
    res_style = re_mod.evaluate_matte_quality([clean_frame] * 4, text_bbox_norm=(0.1, 0.1, 0.9, 0.35))
    assert res_style["metrics"]["occlusion_status"] == "STYLISTIC_OK"
    assert res_style["quality_score"] >= 90

    matte_p = tmp_path / "matte.mp4"
    vw = cv2.VideoWriter(str(matte_p), cv2.VideoWriter_fourcc(*"mp4v"), 24.0, (320, 180))
    try:
        bgr = cv2.cvtColor(clean_frame, cv2.COLOR_GRAY2BGR)
        for _ in range(8):
            vw.write(bgr)
    finally:
        vw.release()
    vid_audit = re_mod.audit_matte_video(matte_p, text_bbox_norm=(0.1, 0.1, 0.9, 0.35))
    assert vid_audit["post_work_summary"]["verdict"] == "CLEAN"

    # 3. beat_sheet soft warnings for depth_sandwich overuse, placement monotony, and unmotivated roto
    sheet = {
        "title": "Motion Creativity Check",
        "profile": "creator-editorial",
        "sound_palette": "editorial-clean",
        "motion_intensity": "hero_hook_only",
        "silence_pockets": [{"t0": 3.0, "t1": 3.4}],
        "beats": [
            {
                "id": "b1",
                "t_start": 0.0,
                "t_end": 2.2,
                "shot_type": "freeze_roto",
                "visual_subject": "Mechanic holding polisher in workshop",
                "narrative_purpose": "Hook statement introducing paint depth",
                "placement_pattern": "depth_sandwich",
                "audio_intent": {"strategy": "voice_lead"},
            },
            {
                "id": "b2",
                "t_start": 2.2,
                "t_end": 5.5,
                "shot_type": "a_roll",
                "visual_subject": "Close shot of black clearcoat surface",
                "narrative_purpose": "Explain clearcoat thickness vs gloss",
                "placement_pattern": "depth_sandwich",
                "narrative_source": "video_context",
                "audio_intent": {"strategy": "carved_bgm"},
            },
            {
                "id": "b3",
                "t_start": 5.5,
                "t_end": 9.2,
                "shot_type": "a_roll",
                "visual_subject": "Wide angle of car wash bay exit",
                "narrative_purpose": "Wrap final durability result calmly",
                "placement_pattern": "depth_sandwich",
                "narrative_source": "scene_geometry",
                "audio_intent": {"strategy": "hall_tail"},
            },
        ],
        "sound_cues": [{"id": "c1", "visual_cause": "Polisher trigger engages on fender"}],
    }
    bres = beat_sheet.validate_beat_sheet(sheet)
    assert bres["ok"] is True  # soft warnings stay non-blocking until post-review
    joined_w = "\n".join(bres["warnings"])
    assert "Unmotivated rotoscope/cutout" in joined_w
    assert "Placement monotony" in joined_w
    assert "Depth-sandwich overuse" in joined_w


def test_v10_broll_planner_spotting_anti_overuse_and_approval_gate(tmp_path):
    import sys

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import broll_planner as bp
    import beat_sheet

    slots = [
        {
            "id": "s1",
            "t_start": 1.0,
            "t_end": 2.1,  # <1.5s strobe warning
            "a_roll_line": "Look at the paint swirl damage under inspection light.",
            "broll_type": "insert_macro",
            "visual_description": "Macro shot of black clearcoat swirl marks under halogen beam.",
            "narrative_purpose": "Prove clearcoat scratches before any polishing starts.",
            "audio_bridge": "l_cut",
            "source_tier": "user_raw_footage",
            "option_2_alternative": "Hold wide shot of crew pointing light onto hood.",
        },
        {
            "id": "s2",
            "t_start": 2.2,
            "t_end": 5.2,
            "a_roll_line": "Compound cutting needs low speed before wiping clean.",
            "broll_type": "insert_macro",
            "visual_description": "Close shot of rotary pad spreading compound evenly.",
            "narrative_purpose": "Show controlled pad speed backing the spoken rule.",
            "audio_bridge": "room_tone_bed",
            "source_tier": "user_raw_footage",
            "option_2_alternative": "Cut back to speaker holding the polisher.",
        },
        {
            "id": "s3",
            "t_start": 5.3,
            "t_end": 8.0,
            "a_roll_line": "Microfiber buffing removes leftover oils safely.",
            "broll_type": "insert_macro",
            "visual_description": "Tight microfiber towel wipe revealing clean reflection.",
            "narrative_purpose": "Demonstrate clean wipe pass without pushing pressure.",
            "audio_bridge": "j_cut",
            "source_tier": "free_stock_fetcher",
            "option_2_alternative": "Show tactile paper diagram of towel fold technique.",
        },
        {
            "id": "s4",
            "t_start": 8.1,
            "t_end": 11.1,
            "a_roll_line": "Notice how deep the black metallic clarity looks now.",
            "broll_type": "insert_macro",
            "visual_description": "Slow pan across finished door reflection.",
            "narrative_purpose": "Confirm visual payoff matching the closing line.",
            "audio_bridge": "l_cut",
            "source_tier": "local_diagram_ui",
            "option_2_alternative": "End directly on clean garage exterior wide shot.",
        },
    ]

    built = bp.build_broll_spotting_plan(
        "My Bun B-Roll Spot Check",
        "talking-head-reel",
        16.0,
        slots,
        mute_watch_story_arc="Swirl defect leads into careful polishing, towel wipe, and clear reflection reveal.",
        out_dir=tmp_path,
    )
    assert Path(built["plan_json_path"]).exists()
    assert Path(built["plan_md_path"]).exists()
    audit_pre = built["audit"]
    assert audit_pre["ok"] is True
    assert audit_pre["ready_for_edit"] is False
    assert audit_pre["requires_user_confirmation"] is True
    assert "STROBE_TOO_SHORT" in audit_pre["warning_codes"]
    assert "CONSECUTIVE_BROLL_OVERUSE" in audit_pre["warning_codes"]
    assert "SINGLE_BROLL_TYPE_MONOTONY" in audit_pre["warning_codes"]
    assert "BROLL_RATIO_OVERUSE" in audit_pre["warning_codes"]

    approved = bp.approve_broll_plan(built["plan_json_path"], use_option_2_slots=["s3"], reviewer_note="ACC with Opsi 2 on s3")
    assert approved["audit"]["ready_for_edit"] is True
    assert approved["audit"]["requires_user_confirmation"] is False
    s3 = next(x for x in approved["plan"]["slots"] if x["id"] == "s3")
    assert s3["active_choice"] == "option_2"
    assert "ACTIVE: OPSI 2" in Path(approved["plan_md_path"]).read_text(encoding="utf-8")

    # Verify beat_sheet enforces hard confirmation gate when broll_confirmation_required=True
    gated_sheet = {
        "title": "B-Roll Gate Check",
        "profile": "creator-editorial",
        "sound_palette": "editorial-clean",
        "broll_confirmation_required": True,
        "broll_plan_approved": False,
        "silence_pockets": [{"t0": 2.0, "t1": 2.4}],
        "beats": [
            {
                "id": "b1",
                "t_start": 0.0,
                "t_end": 2.5,
                "shot_type": "a_roll",
                "visual_subject": "Host intro in bay",
                "narrative_purpose": "Introduce inspection check",
                "audio_intent": {"strategy": "voice_lead"},
            },
            {
                "id": "b2",
                "t_start": 2.5,
                "t_end": 6.0,
                "shot_type": "b_roll",
                "visual_subject": "Macro halogen swirl shot",
                "narrative_purpose": "Prove surface defect visually",
                "broll_justification": "Directly proves spoken swirl claim from b1.",
                "audio_intent": {"strategy": "l_cut"},
            },
            {
                "id": "b3",
                "t_start": 6.0,
                "t_end": 10.5,
                "shot_type": "a_roll",
                "visual_subject": "Host closing verdict",
                "narrative_purpose": "Deliver takeaway cleanly",
                "audio_intent": {"strategy": "hall_tail"},
            },
        ],
        "sound_cues": [{"id": "c1", "visual_cause": "Switch clicks inspection beam"}],
    }
    res_blocked = beat_sheet.validate_beat_sheet(gated_sheet)
    assert res_blocked["ok"] is False
    assert any("B-roll confirmation gate" in e for e in res_blocked["errors"])
    gated_sheet["broll_plan_approved"] = True
    assert beat_sheet.validate_beat_sheet(gated_sheet)["ok"] is True


def test_v11_takes_dom_packed_md_timeline_view_and_microfade_roughcut(tmp_path):
    import sys
    import wave
    import numpy as np

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import takes_dom as td

    # 1. Generate synthetic 3.6s MP4 with active audio tone in [0.1..1.1] and [2.2..3.3] + clear silence gap [1.1..2.2]
    sr = 16000
    dur_s = 3.6
    t = np.linspace(0.0, dur_s, int(sr * dur_s), endpoint=False)
    env = np.where(((t >= 0.1) & (t <= 1.1)) | ((t >= 2.2) & (t <= 3.3)), 0.45, 0.0)
    pcm = (np.sin(2.0 * np.pi * 240.0 * t) * env * 32767.0).astype(np.int16)

    wav_src = tmp_path / "speech_sim.wav"
    with wave.open(str(wav_src), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())

    vid_src = tmp_path / "take_01.mp4"
    subprocess.run(
        [
            str(ROOT / "bin" / "ffmpeg.exe"),
            "-y",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=#1B3B2B:s=320x180:r=24:d=3.6",
            "-i",
            str(wav_src),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(vid_src),
        ],
        check=True,
    )

    acc = td.detect_optional_accelerators()
    assert acc["faster_whisper"] is True and acc["librosa"] is True and acc["ffmpeg"] is True

    fake_words = [
        {"word": "Halo", "start": 0.15, "end": 0.45, "prob": 0.98},
        {"word": "semua", "start": 0.50, "end": 0.95, "prob": 0.96},
        {"word": "umm", "start": 2.25, "end": 2.45, "prob": 0.90},
        {"word": "lanjut", "start": 2.55, "end": 3.20, "prob": 0.97},
    ]
    analyzed = td.analyze_take(vid_src, words=fake_words, work_dir=tmp_path / "dom_work", transcribe_if_missing=False)
    assert len(analyzed["silence_gaps"]) >= 1
    assert len(analyzed["keep_segments"]) >= 2
    assert len(analyzed["filler_hits"]) == 1 and analyzed["filler_hits"][0]["word"] == "umm"

    packed_md = tmp_path / "takes_packed.md"
    md_text = td.build_takes_packed_md([analyzed], out_md=packed_md)
    assert packed_md.exists()
    assert "[GAP" in md_text and '[FILLER: "umm"' in md_text
    assert "\u2014" not in md_text and "\u2013" not in md_text

    tlv = td.render_timeline_view(
        vid_src,
        tmp_path / "timeline_view.png",
        words=analyzed["words"],
        silence_gaps=analyzed["silence_gaps"],
        filler_hits=analyzed["filler_hits"],
        num_thumbs=6,
        wav_path=analyzed["wav_path"],
    )
    assert Path(tlv["out_png"]).exists() and Path(tlv["out_png"]).stat().st_size > 10_000

    cut = td.render_rough_cut(vid_src, analyzed["keep_segments"], tmp_path / "rough_cut.mp4", audio_fade_s=0.03)
    assert Path(cut["out_mp4"]).exists()
    assert cut["removed_s"] > 0.5
    assert cut["output_duration_s"] < 3.0


def test_v11_motion_tracker_point_bbox_and_keyframe_rig_export(tmp_path):
    import sys
    import cv2
    import numpy as np

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import motion_tracker as mt

    w, h, fps = 320, 180, 24.0
    vid_p = tmp_path / "moving_target.mp4"
    vw = cv2.VideoWriter(str(vid_p), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    try:
        for i in range(18):
            frame = np.full((h, w, 3), (35, 38, 44), dtype=np.uint8)
            cx = int(75 + i * 7)
            cy = int(90 - i * 1)
            # High-contrast textured target moving smoothly left-to-right
            cv2.rectangle(frame, (cx - 22, cy - 22), (cx + 22, cy + 22), (240, 235, 220), -1)
            cv2.rectangle(frame, (cx - 12, cy - 12), (cx + 12, cy + 12), (25, 90, 210), -1)
            cv2.circle(frame, (cx, cy), 5, (18, 18, 22), -1)
            vw.write(frame)
    finally:
        vw.release()

    res = mt.track_point_or_bbox(
        vid_p,
        init_point_norm=(75 / w, 90 / h),
        box_size_norm=0.16,
        smooth_alpha=0.8,
        out_dir=tmp_path / "track_out",
        track_id="target_01",
    )
    assert res["frame_count"] == 18
    assert res["mean_confidence"] >= 0.5
    assert Path(res["track_json_path"]).exists()
    assert Path(res["qa_sheet_path"]).exists()
    # Target moved noticeably right (+119 px across 17 steps)
    assert res["frames"][-1]["cx_px"] - res["frames"][0]["cx_px"] > 70.0
    rig = res["keyframe_rig_tracks"]
    assert len(rig["x"]) == 18 and len(rig["y"]) == 18 and len(rig["scale"]) == 18 and len(rig["rotationDeg"]) == 18


def test_v11_review_viewer_http_range_selection_and_tracker_sam2_bridge(tmp_path):
    import sys
    import threading
    import urllib.request
    import cv2
    import numpy as np

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import review_viewer as rv
    import motion_tracker as mt

    w, h, fps = 320, 180, 24.0
    vid_p = tmp_path / "review_clip.mp4"
    vw = cv2.VideoWriter(str(vid_p), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    try:
        for i in range(12):
            frame = np.full((h, w, 3), (40 + i * 6, 60, 85), dtype=np.uint8)
            cv2.rectangle(frame, (90 + i * 4, 50), (150 + i * 4, 130), (245, 220, 170), -1)
            vw.write(frame)
    finally:
        vw.release()

    server, info = rv.create_review_server(vid_p, project_dir=tmp_path, host="127.0.0.1", port=0)
    th = threading.Thread(target=server.serve_forever, daemon=True)
    th.start()
    try:
        base = info["url"].rstrip("/")
        with urllib.request.urlopen(f"{base}/") as r_html:
            assert r_html.status == 200
            html = r_html.read().decode("utf-8")
            assert "AGY Frame Review" in html

        with urllib.request.urlopen(f"{base}/api/meta") as r_meta:
            meta = json.loads(r_meta.read().decode("utf-8"))
            assert meta["width"] == w and meta["height"] == h

        # Verify HTTP Range streaming returns 206 Partial Content
        req_rng = urllib.request.Request(f"{base}/video", headers={"Range": "bytes=0-1023"})
        with urllib.request.urlopen(req_rng) as r_vid:
            assert r_vid.status == 206
            assert "bytes 0-" in r_vid.headers.get("Content-Range", "")
            assert len(r_vid.read()) > 0

        # Persist mixed annotations via POST /api/selection
        payload = {
            "annotations": [
                {
                    "id": "a1",
                    "frame": 0,
                    "time_s": 0.0,
                    "tag": "track_object",
                    "note": "Pin callout to moving bright panel",
                    "bbox_norm": [0.25, 0.25, 0.50, 0.75],
                    "point_norm": [0.375, 0.5],
                },
                {
                    "id": "a2",
                    "frame": 0,
                    "time_s": 0.0,
                    "tag": "sam2_include",
                    "note": "Subject center",
                    "point_norm": [0.375, 0.5],
                },
                {
                    "id": "a3",
                    "frame": 0,
                    "time_s": 0.0,
                    "tag": "sam2_exclude",
                    "note": "Background wall",
                    "point_norm": [0.05, 0.05],
                },
                {
                    "id": "a4",
                    "frame": 4,
                    "time_s": 0.167,
                    "tag": "use_opsi_2",
                    "note": "Move title to upper-left corner",
                    "point_norm": [0.2, 0.2],
                },
            ]
        }
        req_post = urllib.request.Request(
            f"{base}/api/selection",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req_post) as r_post:
            assert r_post.status == 200
            saved = json.loads(r_post.read().decode("utf-8"))
            assert len(saved["annotations"]) == 4

        sel_file = tmp_path / "selection.json"
        assert sel_file.exists()

        # Verify selection.json bridges cleanly into SAM 2.1 + motion_tracker.py + revision queue
        targets = mt.load_selection_targets(sel_file, sam2_work_width=960)
        assert len(targets["tracker_targets"]) == 1
        assert targets["sam2_export"]["labels"] == [1, 0]
        assert len(targets["sam2_export"]["points_work_px"]) == 2
        assert len(targets["revision_notes"]) == 1

        tgt = targets["tracker_targets"][0]
        tr_res = mt.track_point_or_bbox(
            vid_p,
            init_bbox_norm=tgt["bbox_norm"],
            start_frame=tgt["frame"],
            out_dir=tmp_path / "sel_track",
        )
        assert tr_res["frame_count"] == 12
        assert Path(tr_res["qa_sheet_path"]).exists()
    finally:
        server.shutdown()
        server.server_close()
        th.join(timeout=3.0)







def test_v12_transition_engine_and_stream_parity(tmp_path):
    """Verify real OpenCV/FFmpeg video transitions and yuv420p TV bt709 stream parity."""
    import subprocess
    import sys

    import cv2
    import numpy as np
    from PIL import Image, ImageDraw

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import craft_gate
    import transition_engine as te

    w, h, fps = 320, 180, 24

    def _make_vid(path: Path, color_a: tuple[int, int, int], moving: bool = True) -> Path:
        proc = te._open_ffmpeg_writer(path, w, h, fps)
        try:
            for i in range(24):
                fr = np.full((h, w, 3), color_a, dtype=np.uint8)
                if moving:
                    cx = 30 + i * 10
                    cv2.circle(fr, (cx % w, h // 2), 28, (240, 220, 40), -1)
                proc.stdin.write(fr.tobytes())
        finally:
            te._close_ffmpeg_writer(proc, path.name)
        return path

    clip_a = _make_vid(tmp_path / "a.mp4", (30, 60, 140), moving=True)
    clip_b = _make_vid(tmp_path / "b.mp4", (40, 130, 50), moving=True)

    # Moving matte video for occlusion wipe & depth sandwich
    matte_p = tmp_path / "matte.mp4"
    proc_m = te._open_ffmpeg_writer(matte_p, w, h, fps)
    try:
        for i in range(24):
            m = np.zeros((h, w, 3), dtype=np.uint8)
            x0 = int((i / 23.0) * (w - 60))
            m[:, x0 : x0 + 60] = 255
            proc_m.stdin.write(m.tobytes())
    finally:
        te._close_ffmpeg_writer(proc_m, "matte")

    # Clean alpha cutout PNG
    cut_p = tmp_path / "cutout.png"
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle([100, 40, 220, 165], radius=16, fill=(230, 90, 30, 255))
    im.save(cut_p)

    # Text overlay RGBA PNG for depth sandwich
    txt_p = tmp_path / "text_ov.png"
    ti = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(ti).rectangle([40, 60, 280, 120], fill=(250, 250, 250, 255))
    ti.save(txt_p)

    r_whip = te.render_directional_whip_blur(clip_a, clip_b, tmp_path / "whip.mp4", dur_s=0.35, fps=fps, size=(w, h))
    r_mask = te.render_angled_mask_wipe(clip_a, clip_b, tmp_path / "mask.mp4", dur_s=0.35, fps=fps, size=(w, h))
    r_occ = te.render_occlusion_wipe(clip_a, clip_b, matte_p, tmp_path / "occ.mp4", dur_s=0.35, fps=fps, size=(w, h))
    r_slide = te.render_cutout_slide_in(clip_a, clip_b, cut_p, tmp_path / "slide.mp4", dur_s=0.35, mode="popup_overshoot", fps=fps, size=(w, h))
    r_flash = te.render_flash_cutout_strobe(clip_a, clip_b, cut_p, tmp_path / "flash.mp4", dur_s=0.35, fps=fps, size=(w, h))
    r_depth = te.render_depth_text_sandwich(clip_a, matte_p, txt_p, tmp_path / "depth.mp4", dur_s=0.5, fps=fps, size=(w, h))

    ffprobe = str(ROOT / "bin" / "ffprobe.exe")
    for res in (r_whip, r_mask, r_occ, r_slide, r_flash, r_depth):
        p = Path(res["out_mp4"])
        assert p.exists() and p.stat().st_size > 1000
        out = subprocess.check_output(
            [ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=pix_fmt,time_base", "-of", "csv=p=0", str(p)],
            text=True,
        ).strip()
        assert "yuv420p" in out and "1/15360" in out, out

    # Video stillness detector: moving clip passes, frozen static clip fails
    static_vid = _make_vid(tmp_path / "static.mp4", (244, 239, 230), moving=False)
    st_bad = craft_gate.audit_video_stillness(static_vid, sample_step_s=0.2, max_dead_static_pct=15.0)
    assert st_bad["ok"] is False and st_bad["metrics"]["dead_static_pct"] >= 90.0, st_bad

    st_ok = craft_gate.audit_video_stillness(clip_a, sample_step_s=0.2, max_dead_static_pct=15.0)
    assert st_ok["ok"] is True, st_ok


def test_v12_craft_gate_anti_bootstrap_and_overflow(tmp_path):
    """Verify craft_gate catches Bootstrap cards, meta-jargon, and SVG box text overflow."""
    import sys
    from playwright.sync_api import sync_playwright

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import craft_gate
    import safe_zones

    bad_html = tmp_path / "bad_stage.html"
    bad_html.write_text(
        """<!doctype html><html><body style="margin:0;width:1280px;height:720px;background:transparent;">
        <div id="webCard" style="position:absolute;left:120px;top:120px;background:rgba(24,24,27,0.9);border-radius:12px;padding:24px;color:#fff;">
          SILENCE POCKET 0.45s + beat_sheet.py
        </div>
        <svg width="400" height="160" style="position:absolute;left:120px;top:300px;">
          <g id="nodeClip"><rect x="0" y="0" width="120" height="60" fill="#111"></rect>
          <text x="16" y="36" fill="#fff" font-size="24">Level 3A HUD Anchor Overflow</text></g>
        </svg>
        <script>window.__seek = function(){};</script></body></html>""",
        encoding="utf-8",
    )

    clean_html = tmp_path / "clean_stage.html"
    clean_html.write_text(
        """<!doctype html><html><body style="margin:0;width:1280px;height:720px;background:transparent;">
        <div id="title" style="position:absolute;left:140px;top:240px;font-size:64px;font-weight:900;color:#fff;text-shadow:0 8px 24px #000;">
          SATU PELURU
        </div>
        <script>window.__seek = function(t){ document.getElementById('title').style.transform = 'translateY(' + (t*12) + 'px)'; };</script></body></html>""",
        encoding="utf-8",
    )

    with sync_playwright() as pw:
        br = pw.chromium.launch(
            channel="chrome",
            headless=True,
            args=["--use-gl=angle", "--use-angle=d3d11", "--enable-webgl", "--ignore-gpu-blocklist"],
        )
        pg = br.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
        pg.goto(bad_html.resolve().as_uri(), wait_until="load")
        bad_res = craft_gate.audit_dom_editorial_craft(pg, [0.5], allow_web_cards=False, allow_technical_jargon=False)
        codes = {v["code"] for v in bad_res["violations"]}
        assert bad_res["ok"] is False
        assert "BOOTSTRAP_WEB_CARD" in codes
        assert "META_PIPELINE_JARGON" in codes
        assert "TEXT_CLIP_OVERFLOW" in codes

        pg.goto(clean_html.resolve().as_uri(), wait_until="load")
        ok_res = safe_zones.audit_html_stage_complete(
            pg,
            [0.0, 1.0],
            width=1280,
            height=720,
            platform="youtube_16x9",
            selectors=["#title"],
            allow_web_cards=False,
            allow_technical_jargon=False,
            require_motion=True,
        )
        assert ok_res["ok"] is True, ok_res
        br.close()


def test_v12_audio_beat_grid_anti_repetition_and_harmonic_clash(tmp_path):
    """Verify beat-grid snapper, non-repeating local SFX rotation, and harmonic BGM clash guard."""
    import sys

    import numpy as np
    import soundfile as sf

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import acoustic_audit
    import sound_engine

    # Synthetic 120 BPM click-track (beats every 0.50s)
    sr = 22050
    y = np.zeros(sr * 6, dtype=np.float32)
    for b in np.arange(0.0, 5.8, 0.5):
        idx = int(b * sr)
        t_p = np.arange(int(0.04 * sr)) / sr
        y[idx : idx + len(t_p)] += (np.sin(2 * np.pi * 110 * t_p) * np.exp(-t_p * 55)).astype(np.float32)
    click_wav = tmp_path / "clicks_120bpm.wav"
    sf.write(str(click_wav), y, sr)

    grid = sound_engine.extract_beat_grid(click_wav)
    assert len(grid["beat_times"]) >= 6, grid
    snap = sound_engine.snap_time_to_beat(grid["beat_times"][2] + 0.08, grid["beat_times"], max_shift_s=0.18)
    assert snap["snapped"] is True and abs(snap["snapped_s"] - grid["beat_times"][2]) < 0.01

    aligned = acoustic_audit.audit_beat_grid_alignment(click_wav, grid["beat_times"][1:5])
    assert aligned["ok"] is True, aligned
    offbeat = acoustic_audit.audit_beat_grid_alignment(click_wav, [t + 0.22 for t in grid["beat_times"][1:5]])
    assert offbeat["ok"] is False, offbeat

    # Auto layered transitions must rotate varied local SFX without repeating back-to-back
    eng = sound_engine.SoundEngine5Stem(10.0, profile="gaming-montage")
    p1 = eng.add_layered_transition(t_s=2.0)
    p2 = eng.add_layered_transition(t_s=5.0)
    p3 = eng.add_layered_transition(t_s=8.0)
    assert len({p1["mid_body"], p2["mid_body"], p3["mid_body"]}) >= 2, (p1, p2, p3)
    div_ok = acoustic_audit.audit_sfx_diversity(eng.events_log)
    assert div_ok["ok"] is True, div_ok

    # Harmonic clash guard detects overlapping tracks without silence pocket/dip
    eng._music_spans.append({"t0": 0.0, "t1": 6.0, "source": "song_a.mp3", "key": "F#", "kind": "music_bed"})
    eng._music_spans.append({"t0": 2.0, "t1": 4.5, "source": "song_b.mp3", "key": "C", "kind": "musical_sting"})
    clashes = eng.check_harmonic_clashes()
    assert len(clashes) == 1
    div_clash = acoustic_audit.audit_sfx_diversity(eng.events_log, harmonic_clashes=clashes)
    assert div_clash["ok"] is False

    # Adding a -28 dB music dip clears the clash cleanly
    eng.add_music_dip(1.9, 4.6, db=-28.0)
    assert len(eng.check_harmonic_clashes()) == 0


def test_v12_beat_sheet_and_broll_anti_ppt_gates():
    """Verify beat_sheet and broll_planner reject PPT bloat, meta-jargon, SFX spam, and stock-photo memes."""
    import sys

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import beat_sheet
    import broll_planner

    bad_sheet = {
        "title": "Failed PPT Test",
        "profile": "gaming-montage",
        "sound_palette": "gaming-montage",
        "beats": [
            {
                "id": f"b{i}",
                "t_start": float(i * 4.0),
                "t_end": float(i * 4.0 + (3.2 if i % 2 == 0 else 4.8)),
                "shot_type": "tactile_diagram" if i < 3 else "a_roll",
                "visual_subject": "Orbiting boxes on empty green grid" if i == 0 else "Gameplay clip real footage",
                "narrative_purpose": "Demonstrate anti-PPT gate catches bloat.",
                "on_screen_copy": "SAM 2.1 + beat_sheet.py SILENCE POCKET" if i == 1 else "Clean copy",
                "transition_in": "whip_pan" if i == 2 else "cut",
                "transition_engine": "hard_cut" if i == 2 else "whip_blur",
                "audio_intent": {"strategy": "sfx"},
            }
            for i in range(4)
        ],
        "silence_pockets": [{"t0": 6.0, "t1": 6.4}],
        "sound_cues": [
            {
                "id": f"h{k}",
                "t_s": float(2.0 + k * 3.0),
                "bus": "transitions",
                "intensity": "hero",
                "visual_cause": "Repeated cut transition",
                "layers": [
                    {"asset": "ge/whoosh-2", "spectrum_role": "mid_body"},
                    {"asset": "se/impact__kenney-impact-impactsoft-heavy-000", "spectrum_role": "sub_low"},
                ],
            }
            for k in range(3)
        ],
    }
    res = beat_sheet.validate_beat_sheet(bad_sheet)
    joined = "\n".join(res["errors"])
    assert res["ok"] is False
    assert "meta-jargon" in joined.lower()
    assert "orbiting boxes" in joined.lower()
    assert "transition parity" in joined.lower()
    assert "anti-ppt slide ratio" in joined.lower()
    assert "sfx repetition slop" in joined.lower()

    bad_broll = broll_planner.build_broll_spotting_plan(
        title="Bad Stock Meme Test",
        profile="gaming-comedic",
        total_video_duration_s=60.0,
        mute_watch_story_arc="Comedic gaming clips with authentic reactions.",
        slots=[
            {
                "id": "s1",
                "t_start": 5.0,
                "t_end": 8.0,
                "a_roll_line": "Whiff moment",
                "broll_type": "reaction_breather",
                "visual_description": "Victorian woman shocked stock photo",
                "narrative_purpose": "Reaction gag on whiff moment.",
                "source_tier": "free_stock_fetcher",
                "audio_bridge": "hard_beat",
                "option_2_alternative": "Snap zoom on crosshair fail",
            },
            {
                "id": "s2",
                "t_start": 20.0,
                "t_end": 30.0,
                "a_roll_line": "Clutch round",
                "broll_type": "ambient_atmospheric",
                "visual_description": "Static clouds JPEG panning",
                "narrative_purpose": "Mood breather between clips.",
                "source_tier": "free_stock_fetcher",
                "media_kind": "static_photo",
                "audio_bridge": "j_cut",
                "option_2_alternative": "Hold native gameplay frame",
            },
        ],
    )
    baud = bad_broll["audit"]
    bjoined = "\n".join(baud["errors"])
    assert baud["ok"] is False
    assert "GENERIC_STOCK_AS_MEME" in bjoined
    assert "STATIC_PHOTO_BROLL_OVERUSE" in bjoined

    # Gaming profile with 0 external stock B-roll passes cleanly without sparse penalty
    zero_broll = broll_planner.build_broll_spotting_plan(
        title="Pure Gameplay No External Stock",
        profile="gaming-montage",
        total_video_duration_s=60.0,
        mute_watch_story_arc="Full edge-to-edge 60fps Apex and Valorant gameplay flow.",
        slots=[],
    )
    zaud = zero_broll["audit"]
    assert zaud["ok"] is True and "BROLL_RATIO_SPARSE" not in zaud["warning_codes"], zaud

    # Verify v12 guide, animation plans, and synced motion_primitives exist
    assert (ROOT / "references" / "v12_empirical_overhaul" / "EMPIRICAL_AUDIT_V12_GUIDE.md").exists()
    assert (ROOT / "animation-plans" / "README.md").exists()
    root_mp = (ROOT / "studio_kit" / "motion_primitives.js").read_text(encoding="utf-8")
    assert "milyhyaPopScale" in root_mp and "emilOut" in root_mp
    for mdir in (ROOT / "studio_kit" / "motifs").iterdir():
        if mdir.is_dir():
            assert (mdir / "motion_primitives.js").read_text(encoding="utf-8") == root_mp


def test_v13_audio_dedup_and_indo_meme_index(tmp_path):
    """Verify dual SHA-256 + temporal acoustic dedup, indo_meme_2026 indexing, and zero missing keys on music tracks."""
    import sys

    import numpy as np
    import soundfile as sf

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import audio_dedup

    sr = 22050
    t = np.linspace(0.0, 1.2, int(sr * 1.2), endpoint=False)
    sig_a = (0.4 * np.sin(2 * np.pi * 440.0 * t) * np.exp(-1.5 * t)).astype(np.float32)
    # Chirp sweeping steeply for clear temporal difference
    sig_b = (0.4 * np.sin(2 * np.pi * (220.0 + 900.0 * t) * t) * (t / 1.2)).astype(np.float32)

    lib_dir = tmp_path / "lib"
    stg_dir = tmp_path / "stg"
    dst_dir = tmp_path / "dest"
    lib_dir.mkdir()
    stg_dir.mkdir()

    sf.write(str(lib_dir / "ref_a.wav"), sig_a, sr)
    sf.write(str(stg_dir / "exact_dup.wav"), sig_a, sr)
    # Slightly gain-scaled & noise-dithered re-render -> should still trigger acoustic duplicate!
    sf.write(str(stg_dir / "acoustic_dup.wav"), (sig_a * 0.72).astype(np.float32), sr)
    sf.write(str(stg_dir / "unique_b.wav"), sig_b, sr)

    rep = audio_dedup.dedup_staging_folder(stg_dir, lib_dir, dst_dir, remove_staging_files=False)
    assert rep["kept_count"] == 1, rep
    assert rep["skipped_exact_count"] == 1, rep
    assert rep["skipped_acoustic_count"] == 1, rep
    assert (dst_dir / "unique-b.wav").exists()

    idx = json.loads((ROOT / "studio_kit" / "sound_palette_index.json").read_text(encoding="utf-8"))
    assert idx["total_assets"] >= 400
    missing_keys = [
        a["id"] for a in idx["assets"]
        if a.get("category") in ("music_bed", "meme_music") and not a.get("musical_key")
    ]
    assert missing_keys == [], f"Music entries missing musical_key: {missing_keys}"
    indo_tagged = [a for a in idx["assets"] if "indo-meme" in a.get("tags", [])]
    assert len(indo_tagged) >= 35, f"Expected >=35 indo-meme assets, got {len(indo_tagged)}"


def test_v13_visual_overlay_library():
    """Verify D:\\Clip\\Edit\\Visuals overlays + index + filter chain generation across all 5 blend modes."""
    import sys

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import visual_overlays

    idx_path = ROOT / "studio_kit" / "visual_overlay_index.json"
    assert idx_path.exists(), "Missing studio_kit/visual_overlay_index.json"
    data = json.loads(idx_path.read_text(encoding="utf-8"))
    assert data["total_overlays"] >= 8, data
    for mode in ("softlight", "screen", "chroma_green", "alpha", "opaque_bumper"):
        assert data["by_blend_mode"].get(mode, 0) >= 1, f"Missing blend_mode={mode} in visual_overlay_index.json"

    for q, exp_str in (
        ("film_grain", "softlight"),
        ("light_leak", "screen"),
        ("ishowspeed", "colorkey="),
        ("speedlines_radial_alpha", "colorchannelmixer=aa="),
        ("tv_rusak", "overlay=x=0:y=0"),
    ):
        hits = visual_overlays.search_overlays(q, limit=1)
        assert hits, f"Expected overlay hit for '{q}'"
        flt = visual_overlays.build_overlay_ffmpeg_filter(hits[0], base_label="base", ov_input_idx=1, out_label="vout", dur_s=1.2)
        assert exp_str in flt, flt

    assert (ROOT / "studio_kit" / "renders" / "visual_overlays_proof_sheet.jpg").exists()


def test_v13_sound_engine_fixes_and_onsets(tmp_path):
    """Verify auto_duck_music_db forwarding, meme_music clash guard, detect_action_onsets, and beat_sheet overlap check."""
    import sys

    import numpy as np
    import soundfile as sf

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import beat_sheet
    import sound_engine

    # 1. detect_action_onsets locates high-energy transients chronologically
    sr = 22050
    y = np.zeros(sr * 3, dtype=np.float32)
    for t_hit in (0.60, 1.85):
        i0 = int(t_hit * sr)
        tp = np.arange(int(0.06 * sr)) / sr
        y[i0 : i0 + len(tp)] += (0.85 * np.sin(2 * np.pi * 150 * tp) * np.exp(-tp * 38)).astype(np.float32)
    hit_wav = tmp_path / "hits.wav"
    sf.write(str(hit_wav), y, sr)
    onsets = sound_engine.detect_action_onsets(hit_wav, top_k=4)
    assert len(onsets) >= 2, onsets
    assert any(abs(o["t_s"] - 0.60) < 0.08 for o in onsets), onsets
    assert any(abs(o["t_s"] - 1.85) < 0.08 for o in onsets), onsets

    # 2. apply_beat_sheet_cues forwards auto_duck_music_db & tracks meme_music against active BGM
    meme_music_assets = sound_engine.SoundEngine5Stem(4.0).search_assets(category="meme_music", limit=3)
    assert meme_music_assets, "Need at least one meme_music asset indexed"
    mm = meme_music_assets[0]
    p_mm = sound_engine.SoundEngine5Stem._asset_path(mm)
    if mm["duration_s"] >= 0.8 and p_mm.exists():
        eng = sound_engine.SoundEngine5Stem(5.0, profile="gaming-comedic")
        eng.add_music_bed(None, gain_db=-18.0, root_hz=110.0, bpm=110.0)
        eng.apply_beat_sheet_cues({
            "sound_cues": [{
                "id": "duck_test",
                "t_s": 1.2,
                "bus": "foley",
                "visual_cause": "Punchline meme song cut in with auto ducking.",
                "auto_duck_music_db": -26.0,
                "layers": [{"asset": mm["id"], "spectrum_role": "full_spectrum"}],
            }]
        })
        assert any(dp["db"] <= -24.0 for dp in eng.music_dips), eng.music_dips
        assert eng.check_harmonic_clashes() == []

    # 3. Indo-meme preference & library usage report
    eng2 = sound_engine.SoundEngine5Stem(6.0, profile="gaming-comedic")
    pick = eng2.pick_varied_asset("", prefer_indo_meme=True)
    assert "indo-meme" in pick.get("tags", []) or "indo_meme_2026" in str(pick.get("library_path", "")).lower(), pick
    eng2.add_asset_cue(pick["id"], t_s=1.0, bus="foley", gain_db=-10.0, max_dur_s=0.8)
    rep = eng2.get_library_usage_report()
    assert rep["indo_meme_hits"] == 1 and rep["library_pool_size"] >= 400, rep

    # 4. beat_sheet.py catches music_plan segment conflicts and missing audio_clips when validate_paths=True
    bad_mp = {
        "title": "Music Overlap Test",
        "profile": "gaming-comedic",
        "sound_palette": "comedic-dry",
        "beats": [
            {
                "id": "b1", "t_start": 0.0, "t_end": 2.0, "shot_type": "a_roll",
                "visual_subject": "Gameplay clip one real footage",
                "narrative_purpose": "Show gameplay opening beat clearly.",
                "audio_intent": {"strategy": "bgm"},
            },
            {
                "id": "b2", "t_start": 2.0, "t_end": 5.5, "shot_type": "a_roll",
                "visual_subject": "Gameplay clip two real footage",
                "narrative_purpose": "Continue action beat cleanly.",
                "audio_intent": {"strategy": "bgm"},
            },
            {
                "id": "b3", "t_start": 5.5, "t_end": 9.0, "shot_type": "a_roll",
                "visual_subject": "Gameplay clip three real footage",
                "narrative_purpose": "Resolve sequence with outro motion.",
                "audio_intent": {"strategy": "bgm"},
            },
        ],
        "silence_pockets": [{"t0": 6.0, "t1": 6.4}],
        "sound_cues": [],
        "music_plan": {
            "enabled": True,
            "segments": [
                {"start_s": 0.0, "end_s": 4.0, "track_path": "a.mp3"},
                {"start_s": 2.0, "end_s": 7.0, "track_path": "b.mp3"},
            ],
        },
        "audio_clips": [{"src": "nonexistent_missing_audio_999.mp4", "t_s": 0.0, "dur_s": 1.0}],
    }
    bres = beat_sheet.validate_beat_sheet(bad_mp, validate_paths=True)
    btxt = "\n".join(bres["errors"]).lower()
    assert "music plan overlap conflict" in btxt
    assert "missing source file" in btxt


def test_v13_zero_drift_transitions_and_inframe_fx(tmp_path):
    """Verify exact 0ms frame conservation across real video transitions and all 4 inframe_fx modes."""
    import sys

    import cv2
    import numpy as np

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import inframe_fx
    import transition_engine as te

    w, h, fps = 320, 180, 30

    def _make_clip(p: Path, color: tuple[int, int, int], n_frames: int) -> Path:
        proc = te._open_ffmpeg_writer(p, w, h, fps)
        try:
            for i in range(n_frames):
                fr = np.full((h, w, 3), color, dtype=np.uint8)
                cv2.rectangle(fr, (20 + i * 3, 40), (70 + i * 3, 120), (245, 220, 80), -1)
                proc.stdin.write(fr.tobytes())
        finally:
            te._close_ffmpeg_writer(proc, p.name)
        return p

    c1 = _make_clip(tmp_path / "c1.mp4", (30, 50, 120), 45)
    c2 = _make_clip(tmp_path / "c2.mp4", (40, 120, 60), 45)
    c3 = _make_clip(tmp_path / "c3.mp4", (110, 40, 90), 45)

    # All 4 in-frame FX preserve geometry & frame count
    for cfg in (
        {"kind": "snap_zoom_shake", "hit_s": 0.2, "zoom_peak": 1.25, "fx_dur_s": 0.4},
        {"kind": "comedic_freeze_bw", "freeze_at_s": 0.4, "hold_s": 0.7},
        {"kind": "triggered_rage", "start_s": 0.1, "fx_dur_s": 0.6, "intensity": 0.6},
        {"kind": "handheld_drift", "amp_px": 5.0},
    ):
        fx_out = tmp_path / f"fx_{cfg['kind']}.mp4"
        res_fx = inframe_fx.apply_inframe_fx(c1, fx_out, cfg, fps=fps, size=(w, h))
        assert fx_out.exists() and res_fx["frames"] == 45

    asm = te.assemble_timeline_with_transitions(
        segments=[{"mp4": c1, "dur_s": 1.5}, {"mp4": c2, "dur_s": 1.5}, {"mp4": c3, "dur_s": 1.5}],
        transitions=[
            {"after_index": 0, "engine": "whip_blur", "dur_s": 0.3, "direction": "left"},
            {"after_index": 1, "engine": "angled_mask", "dur_s": 0.4, "angle_deg": 24.0},
        ],
        out_mp4=tmp_path / "assembled.mp4",
        size=(w, h),
        fps=fps,
    )
    assert asm["expected_frames"] == 135
    assert asm["drift_frames"] <= 1, asm
    assert asm["transitions_rendered"] == 2


def test_v13_hud_safe_zones_boxless_stage_and_review_viewer(tmp_path):
    """Verify gaming HUD safe zones, negative-space finder, boxless JS wiring, review_viewer motion, and composer animatic."""
    import sys

    import numpy as np
    from playwright.sync_api import sync_playwright

    sys.path.insert(0, str(ROOT / "studio_kit"))
    import narrative_composer
    import safe_zones

    # 1. Gaming HUD danger zones catch crosshair & minimap collisions
    bad_crosshair = safe_zones.check_rect_against_platform(
        {"x": 880, "y": 480, "width": 180, "height": 120}, 1920, 1080, platform="valorant_16x9",
    )
    assert bad_crosshair["safe"] is False
    assert any(v["zone"] == "crosshair_center" for v in bad_crosshair["violations"])

    bad_minimap = safe_zones.check_rect_against_platform(
        {"x": 120, "y": 90, "width": 220, "height": 110}, 1920, 1080, platform="apex_16x9",
    )
    assert bad_minimap["safe"] is False
    assert any(v["zone"] == "minimap_top_left" for v in bad_minimap["violations"])

    # find_clean_negative_space places caption in clean HUD-free region
    frame = np.full((360, 640, 3), 24, dtype=np.uint8)
    pocket = safe_zones.find_clean_negative_space(frame, platform="valorant_16x9")
    assert 0.0 <= pocket["x_pct"] <= 90.0 and pocket["penalty_score"] < 100.0, pocket

    # 2. Live Playwright verify tactile_scene_kit.html boxless default, milyhyaPopScale, trackedCallouts, & seek state
    kit_url = (ROOT / "studio_kit" / "tactile_scene_kit.html").resolve().as_uri()
    test_plan = {
        "aspect": "16x9",
        "speakerCaptions": [
            {
                "t0": 0.1,
                "t1": 1.6,
                "speakerGlow": "rgba(217, 119, 6, 0.55)",
                "words": [{"w": "GAS", "t0": 0.1}, {"w": "TERUS", "t0": 0.4}],
            }
        ],
        "trackedCallouts": [
            {
                "t0": 0.5,
                "t1": 2.0,
                "label": "CLUTCH SHOT",
                "keyframes": [{"t": 0.5, "v": [68, 36]}, {"t": 1.8, "v": [74, 34]}],
            }
        ],
    }
    with sync_playwright() as pw:
        br = pw.chromium.launch(
            channel="chrome", headless=True,
            args=["--use-gl=angle", "--use-angle=d3d11", "--enable-webgl", "--ignore-gpu-blocklist"],
        )
        pg = br.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
        pg.goto(kit_url, wait_until="load")
        pg.evaluate("() => document.fonts.ready")
        pg.evaluate("(p) => window.__setPlan(p)", test_plan)
        st_empty = pg.evaluate("() => window.__seek(0.0)")
        st_active = pg.evaluate("() => window.__seek(0.6)")
        has_boxless = pg.evaluate("() => document.getElementById('speaker-pill').classList.contains('is-boxless')")
        has_tracked = pg.evaluate("() => document.querySelectorAll('#layer-tracked-callouts .tracked-callout').length")
        stage_aud = safe_zones.audit_html_stage_complete(
            pg, [0.6, 1.2], width=1280, height=720, platform="youtube_16x9",
            selectors=["#speaker-pill", "#tracked-callout-0"],
        )
        br.close()

    assert st_empty["empty"] is True
    assert st_active["empty"] is False and st_active["sig"] != "EMPTY"
    assert has_boxless is True
    assert has_tracked == 1
    assert stage_aud["ok"] is True, stage_aud

    # 3. review_viewer.html Plan 001 physical motion & reduced-motion rules
    rv_html = (ROOT / "studio_kit" / "review_viewer.html").read_text(encoding="utf-8")
    assert "cubic-bezier(0.23, 1, 0.32, 1)" in rv_html
    assert "scale(0.97)" in rv_html
    assert "@media (hover: hover) and (pointer: fine)" in rv_html
    assert "@media (prefers-reduced-motion: reduce)" in rv_html

    # 4. End-to-end narrative_composer --preview-animatic with dirty-frame caching, inframe_fx & real whip_blur
    anim_sheet = {
        "title": "Animatic Wiring Smoke Test",
        "profile": "gaming-montage",
        "sound_palette": "gaming-montage",
        "audio_audit_profile": "narrative_voice_film",
        "color_grade": {"preset": "neutral_rec709"},
        "duration_s": 6.6,
        "music_plan": {
            "enabled": True,
            "gain_db": -26.0,
            "bpm": 120.0,
            "dips": [
                {"t0": 0.0, "t1": 1.3, "db": -16.0, "fade_ms": 60.0},
            ],
        },
        "silence_pockets": [
            {"t0": 3.2, "t1": 5.2, "duck_music_db": -52.0, "duck_ambience_db": -20.0},
        ],
        "beats": [
            {
                "id": "ab1", "t_start": 0.0, "t_end": 1.4, "shot_type": "a_roll",
                "visual_subject": "Night skyline establishing clip",
                "narrative_purpose": "Establish opening tempo over real clip.",
                "clip_source": ".agents/skills/ffmpeg-skill/demos/footage/real_city.mp4",
                "clip_in_s": 0.4,
                "inframe_fx": {"kind": "handheld_drift", "amp_px": 4.0},
                "audio_intent": {"strategy": "bgm"},
            },
            {
                "id": "ab2", "t_start": 1.4, "t_end": 4.4, "shot_type": "a_roll",
                "visual_subject": "Rain street clip with whip blur and 35mm grain",
                "narrative_purpose": "Verify real transition and inframe zoom wiring.",
                "clip_source": ".agents/skills/ffmpeg-skill/demos/footage/veo_rain.mp4",
                "clip_in_s": 0.5,
                "transition_in": "whip_pan",
                "transition_engine": "whip_blur",
                "transition_dur_s": 0.25,
                "inframe_fx": {"kind": "snap_zoom_shake", "hit_s": 0.15, "zoom_peak": 1.2, "fx_dur_s": 0.35},
                "visual_overlay": {"query": "film_grain", "opacity": 0.45},
                "audio_intent": {"strategy": "transitions"},
            },
            {
                "id": "ab3", "t_start": 4.4, "t_end": 6.6, "shot_type": "a_roll",
                "visual_subject": "Harbor twilight closing motion clip",
                "narrative_purpose": "Resolve cleanly onto real footage.",
                "clip_source": ".agents/skills/ffmpeg-skill/demos/footage/real_sea.mp4",
                "clip_in_s": 0.8,
                "transition_in": "mask_wipe",
                "transition_engine": "angled_mask",
                "transition_dur_s": 0.25,
                "audio_intent": {"strategy": "bgm"},
            },
        ],
        "audio_clips": [
            {"src": ".agents/skills/ffmpeg-skill/demos/footage/veo_pause_en.mp4", "src_start_s": 0.02, "dur_s": 1.24, "t_s": 1.4, "bus": "voice", "target_rms_db": -16.0, "hp_hz": 135.0, "fade_ms": 14.0},
        ],
        "sound_cues": [
            {
                "id": "c_room", "t_s": 0.0, "bus": "ambience", "palette": "universal-room",
                "contrast_rule": "room_tone_bed",
                "layers": [{"asset": "se/ambience__fs-426767-apartment-room-tone-wav", "spectrum_role": "room_bed"}],
            },
            {
                "id": "c_whip", "t_s": 1.4, "bus": "transitions", "intensity": "hero", "gain_db": -1.0,
                "visual_cause": "Camera whips left into rain street.",
                "layers": [
                    {"asset": "auto", "spectrum_role": "mid_body"},
                    {"asset": "auto", "spectrum_role": "high_air"},
                ],
            },
            {
                "id": "c_keys", "t_s": 2.0, "bus": "foley", "gain_db": -2.0,
                "visual_cause": "Crisp mechanical clicks mark UI pop-in.",
                "layers": [{"asset": "se/typing__fs-447909-keyboard-typing", "spectrum_role": "high_air", "max_dur_s": 1.1}],
            },
            {
                "id": "c_cut2", "t_s": 5.3, "bus": "transitions", "intensity": "hero", "gain_db": -1.0,
                "visual_cause": "Mask wipe reveals twilight harbor after silent contrast.",
                "layers": [
                    {"asset": "auto", "spectrum_role": "mid_body"},
                    {"asset": "auto", "spectrum_role": "high_air"},
                ],
            },
        ],
        "overlays": {
            "speaker_captions": [
                {"t0": 0.2, "t1": 1.4, "words": [{"w": "SATU", "t0": 0.2}, {"w": "BARIS", "t0": 0.5}]}
            ]
        },
    }
    bs_path = tmp_path / "animatic_sheet.json"
    bs_path.write_text(json.dumps(anim_sheet, indent=2), encoding="utf-8")
    res = narrative_composer.run_pipeline(
        bs_path, ["16x9"], out_dir=tmp_path / "anim_out", enable_checkpoint=False, preview_animatic=True,
    )
    d16 = res["deliverables"]["16x9"]
    assert Path(d16["mp4"]).exists()
    assert d16["resolution"] == "640x360" and d16["fps"] == 15
    assert d16["audit_ok"] is True, d16
    assert d16["overlay_cache"]["frames_cached"] > 0, d16["overlay_cache"]

