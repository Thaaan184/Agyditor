# AGY Local Video Studio: Calibrated Catalog (`studio_kit/` & `references/`)

Read this file on demand whenever you need exact module paths, exported function names, LUT presets, sound packs, Motif folders, or craft study guides without bloating `GEMINI.md`.

---

## 1. Core Python & JS Modules (`studio_kit/`)

| Module | Role & Key Exports |
|---|---|
| `studio_kit/context_router.py` | `route_context(brief)` auto-selects editorial profile (`cinematic-essay`, `podcast-collage-short`, `creator-editorial`, `kinetic-reel-typography`, `narrative-film`, `mograph-pro`, `gaming-montage`, `gaming-comedic`, `talking-head-reel`), loudness target, LUT preset, and typography mode. |
| `studio_kit/beat_sheet.py` | `validate_beat_sheet(sheet)` / `validate_beat_sheet_file(path)`: zero-waste pre-render gate (`visual_subject` anti-placeholder, `narrative_purpose`, `broll_justification`, `visual_cause`/`contrast_rule`, `shot_cv >= 0.20`, `VALID_PLATFORMS`, Flow-of-Motion vector check, Transition Restraint `<=55%`, context-aware flat-text & `>60%` highlight-overuse warnings, plus v10 `motion_intensity`, `placement_pattern` rotation, `narrative_source` on roto beats, and `broll_confirmation_required` gate). |
| `studio_kit/broll_planner.py` | v10 Structured B-Roll Spotting & Anti-Overuse Gate: 7 canonical `BROLL_TYPES`, `build_broll_spotting_plan` + `render_spotting_markdown` (Two-Column AV script), strict `SOURCE_PRIORITY_ORDER` (`user_raw_footage` -> `local_diagram_ui` -> `free_stock_fetcher` -> `veo_frame_filler_last_resort`), genre ratio & `>=1.5s` hold checks, Mute-Watch arc validation, and mandatory `approve_broll_plan` with per-slot `Opsi 2`. |
| `studio_kit/takes_dom.py` | v11 Zero-Bloat Local Rough-Cut & DOM-for-Video: `analyze_take` (`faster-whisper` `int8` + `librosa.effects.split`), `build_takes_packed_md` (`takes_packed.md` with inline `[GAP]`/`[FILLER]` markers), `render_timeline_view` (composite filmstrip + waveform PNG), `render_rough_cut` (`30ms` FFmpeg `afade` micro-fades), and optional `whisperx`/`auto-editor` detector (`detect_optional_accelerators`). |
| `studio_kit/motion_tracker.py` | v11 Local 2D Point & Planar Object Tracker (`OpenCV` `PyrLK` + `RANSAC` `estimateAffinePartial2D`): `track_point_or_bbox` exporting normalized/pixel tracks, `keyframe_rig_tracks` for `keyframe_rig.js`, and `track_qa_sheet.jpg`, plus `load_selection_targets` bridging `selection.json` to tracking and `rotoscope_engine.py sam2`. |
| `studio_kit/review_viewer.py` & `review_viewer.html` | v11 Single-command Local Frame-Annotation Server (`127.0.0.1` + HTTP `Range` streaming): frame-stepping keyboard UX (`Space`, arrows, `B` box, `P` pin, `S` save) persisting `<project_dir>/selection.json` with auto-exported `motion_tracker.py` and `SAM 2.1` coordinates. |
| `studio_kit/safe_zones.py` | `PLATFORM_DANGER_ZONES` (`yt_shorts`, `tiktok`, `ig_reels`, `universal_vertical`, `youtube_16x9`, `valorant_16x9`, `apex_16x9`), `check_rect_against_platform(...)`, `find_clean_negative_space(...)`, live Playwright `audit_html_safe_zones(...)` & `audit_html_stage_complete(...)`, and `draw_platform_ui_ghost(...)`. |
| `studio_kit/color_grade.py` | Clean-plate filmic grading BEFORE crisp text overlays. 5 generated `.cube` 3D LUTs in `studio_kit/luts/` (`luda_filmic_warm`, `gaku_filmic_teal`, `editorial_tungsten_clean`, `collage_punch_clean`, `neutral_rec709`) using `HSV Channel-2 Density` + planar RGB (`format=gbrp`) halation via `build_ffmpeg_grade_chain(...)`. |
| `studio_kit/sound_engine.py` | `SoundEngine5Stem`: 5 coherent buses (`voice`, `ambience`, `foley`, 3-layer `transitions`, `music`), Room/Great Hall IRs, 9-band voice carving, `detect_musical_key(...)`, `extract_beat_grid(...)`, `snap_time_to_beat(...)`, `detect_action_onsets(...)`, `pick_varied_asset(..., prefer_indo_meme=...)`, `check_harmonic_clashes()`, `get_library_usage_report()`, and `silence_pockets`. |
| `studio_kit/audio_dedup.py` | Dual SHA-256 + 16-bin temporal MFCC sequence & RMS envelope deduplication (`compute_sha256`, `compute_acoustic_fingerprint`, `is_acoustic_duplicate`, `dedup_staging_folder`) preventing redundant imports into `D:\Clip\Edit\Sound`. |
| `studio_kit/sound_palette_index.json` | Unified local sound index (`404+` measured assets) linking `D:\Clip\Edit\Sound` (`01_Music_BGM` .. `07_Anime_Voice_SFX`, incl. deduplicated `indo_meme_2026` pack with key/BPM across all `music_bed`/`meme_music` tracks) with workspace packs across 6+ palettes. Built via `studio_kit/build_sound_index.py`. |
| `studio_kit/acoustic_audit.py` | `audit_media(path, beat_sheet_path, profile)`: post-render spectral & dynamic gate across 4 profiles (`cinematic_essay` `-24..-16.5 LUFS / LRA >= 4.5`, `podcast_collage_short` `-14.5..-8 LUFS`, `narrative_voice_film` `-18.5..-13 LUFS / mud <= 48% / voice >= 18%`, `mograph_sfx` `mud < 35% / detail+air >= 4%`). |
| `studio_kit/motion_primitives.js` | Pure `f(t)` closed-form curves & primitives (`window.AGYMotion` / `require`): `CURVES`, `spring`, `appleFollowerChar`, `ghostEchoPair`, `rollingSlotColumn`, `spatial3DCameraWord`, `foregroundOcclusionWipe`, `cutoutFrameHoldSlide`, `smoothMaskReveal`, `angledSplitZoom`, `splitSCurveHandoff`, `asymmetricCaptionLayout`, `matchCutSplitWipe`, `camera2DTypographyState`, `narrativeClusterWord`, `goldenTypeScale`. Must stay byte-identical across all 6 `studio_kit/motifs/*/motion_primitives.js`. |
| `studio_kit/keyframe_rig.js` | v2/v9 4-axis spatial camera & curve engine (`evalTrack`, `aeWhipOut` ~17% influence, `resolveCameraState` `35mm` DoF, `projectWorldToScreen`, `solveDollyZoomFov`, `buildSpiralWordLayout`, `popOvershootTrack`, `flashStrobeEval`, `toWeftCutLayerPlan`) + deterministic AE procedural expressions (`smoothNoise1D`, `wiggle`, `posterizeTime`, `valueAtTime`, `loopOut` cycle/pingpong/offset/continue, multi-level `resolveLayerTree` parenting). |
| `studio_kit/checkpoint_manager.py` | v9 project auto-checkpoint (`r001`..), SHA-256 content-addressed `media_store/` rollback, post-render `get_finalization_warning`, and `compact` downgrade to JSON-only (`projects/*/checkpoints/`). |
| `studio_kit/stock_fetcher.py` | v9 hybrid cached stock B-roll & photo fetcher on `D:` (`tools/stock_cache/`): zero-key Wikimedia Commons + Openverse, optional `.env` Pexels + Pixabay, and automatic `attribution_log.json`. |
| `studio_kit/brand_vars.py` | v9 multi-profile Brand Kit (`studio_kit/brands/*.json`), strict fail-fast `{{var}}` substitution (`UnresolvedBrandVariableError`), and `safe_zones.py`-verified watermark placement (`compute_safe_watermark_rect`). |
| `studio_kit/optical_stage.js` | Offline GLSL optical passes & Three.js `r186` helpers (`studio_kit/vendor/three_optical.bundle.js`): `MotionTileWhipShader`, `OpticalRadialMatchShader`, `FlashCutoutStrobeShader`, `createCylinderRibbonTexture`, `glowSignaturePath`. |
| `studio_kit/occlusion_cutout.py` | Local `Smart Two-Tier Occlusion` subject isolation via `rembg` / Chrome for single still Pop-Up anchor cutouts & flash silhouettes. |
| `studio_kit/rotoscope_engine.py` | Commercial-safe GTX 1650 (4 GB VRAM) local video rotoscoping in `tools/roto_venv` (cache in `tools/roto_cache` on `D:`): `route_rotoscope`, `run_rvm_matting` (`MobileNetV3` GPL-3.0 FP16, `148.3 MiB` VRAM, smooth human hair alpha), `run_sam2_matting` (`sam2.1-hiera-tiny` Apache-2.0 `float16` + CPU offload + 45f chunking, `758.7 MiB` VRAM, arbitrary objects), `refine_mask_guided` (OpenCV Guided Filter edge feathering), `make_click_grid_preview`, plus v10 `evaluate_matte_quality` & `audit_matte_video` (flags `GHOSTED_MATTE`, `CRAMPED_NEGATIVE_SPACE`, `TEMPORAL_FLICKER`, and text occlusion levels with `Opsi 2` fallbacks), exporting `matte.mp4` + straight-RGBA `foreground_alpha.mov` + `roto_qa_sheet.jpg`. |
| `studio_kit/slide_ramp_engine.py` | Gaku Lange Slide Technique (`kmnYxvGxLVE`) & Footage Manipulation Engine: `5-6` frame S-curve speed ramp (`100% -> 1000-1500%`), free local RSMB (`apply_optical_flow_rsmb` via OpenCV `DISOpticalFlow`), `apply_synthetic_whip_slide` (mirror-edge overscan), default `Full-Window 2.5D Parallax` (`ParallaxSession` pooled `rembg` + Telea inpaint, FG `1.55x` vs BG `1.0x`), `render_occlusion_matte_wipe`, local 360 barrel roll (`render_barrel_roll_transition` `The ROLL`), and multi-clip `render_slide_sequence`. |
| `studio_kit/veo_bridge.py` | v10 Micro Frame-Filler Bridge (`Google Flow Veo 3.1` + `$0` local router): `route_transition_engine` (auto-routes cross-world pairs to `$0` local `slide_ramp_engine.py`), `check_filler_eligibility` (HSV + luma + edge continuity check with `Opsi 2` local fallback), `validate_filler_prompt`, `prepare_bridge` (supports First-Frame-only `extend_handle` `0.5-1.5s` and anchored `inbetween_filler` `0.35-1.0s` + mandatory credit gate), and `stitch_bridge` with `detect_internal_hard_cuts` and 6-panel `seam_audit_sheet.jpg`. |
| `studio_kit/tactile_scene_kit.html` | Multi-aspect (`16:9` & `9:16`) Playwright overlay engine (`window.__setPlan`, `window.__seek`) supporting Speaker Captions, Cutting Mat, Prompt Cards, A/B Tags, NLE Stereo Waveform Pills & Music Dip Strip, Luda Letterbox, marksoy Collage Cards, Maciek 3-Tier Captions, Gaku Social Bubbles, plus v5 Engines (`narrative_cluster`, `camera_2d_canvas`, `explainer_visual_diagram`: `anatomy_ruler` / `flanking_word_field` / `chapter_slam`) and `--debug-safe-zone` HUD. |
| `studio_kit/transition_engine.py` | v12/v13 Real Video-to-Video Masking, Occlusion, Cutout & Optical Transition Compositor (`render_occlusion_wipe`, `render_cutout_slide_in`, `render_flash_cutout_strobe`, `render_directional_whip_blur`, `render_angled_mask_wipe`, `render_depth_text_sandwich`, `assemble_timeline_with_transitions` `0 ms` frame-conserving concat, `normalize_stream_parity`). |
| `studio_kit/inframe_fx.py` | v13 In-Frame Comedic & Action FX (`apply_snap_zoom_shake`, `apply_comedic_freeze_bw`, `apply_triggered_rage`, `apply_handheld_drift`, `apply_inframe_fx`) replacing dead static holds and stock-photo filler. |
| `studio_kit/visual_overlays.py` & `visual_overlay_index.json` | v13 Local Visual Overlay Library (`D:\Clip\Edit\Visuals`): 35mm film grain (`softlight`), warm light-leak burn (`screen`), SMPTE TV Rusak bumper (`opaque_bumper`), anime speed lines (`alpha` + 60fps green screen), green-screen meme clips (`chroma_green`), and `memes_indo_cutouts/` drop-in folder via `build_overlay_ffmpeg_filter(...)`. |
| `studio_kit/craft_gate.py` | v12 Anti-Bootstrap DOM Auditor & Video Stillness Gate: `audit_dom_editorial_craft` (bans web cards over footage, SVG/DOM text clipping, internal pipeline meta-jargon, heavy `border-left` stripes, and frozen motion) + `audit_video_stillness` (OpenCV frame-diff PPT detector). Wired into `safe_zones.audit_html_stage_complete(...)`. |
| `studio_kit/narrative_composer.py` | v13 Unified Multi-Aspect Composer (`--beat-sheet`, `--aspects`, `--preview-animatic`, `--debug-safe-zone`) integrating `beat_sheet.py`, `broll_planner.py`, `sound_engine.py` (with J/L-cuts), `transition_engine.py`, `inframe_fx.py`, `visual_overlays.py`, per-beat `color_grade.py`, Playwright dirty-frame screenshot caching, `audit_html_stage_complete`, `audit_video_stillness`, `audit_sfx_diversity`, and `audit_beat_grid_alignment`. |

---

## 2. Six Self-Contained Starter WeftCut Motifs (`studio_kit/motifs/`)

All 6 follow `motif.define({ async setup(props, ctx), frame(t, ctx) })` with bundled local `./fonts/`, transparent background, and zero external URLs:

1. `apple-follower-reveal`: Per-character left-to-right stagger with `6px -> 0px` blur resolve & per-glyph shadow.
2. `ghost-echo-kinetic`: `20%` trailing ghost expansion + `[0.38, 0, 0, 1]` kinetic phrase swap.
3. `rolling-cylinder-slot`: Clipped vertical reel columns with SVG directional Y blur at mid-velocity.
4. `kinetic-3d-spatial`: 3D spiral/planar word layout with `35mm` DoF rack-focus + Mixed-Voice contrast.
5. `cylinder-3d-orbit`: Offline Three.js `r186` beveled extruded typography + orbital cylinder ribbon + `SpotLight` shadows.
6. `signature-glow-trim`: Per-glyph vector Trim-Path stroke reveal + glowing bloom nib emitter.

---

## 3. Bundled Offline Fonts (`studio_kit/fonts/`)

Never fall back to `Segoe UI`. Load via `@font-face` + `await document.fonts.load(...)`:
- Display Sans: `InterTight-Latin.woff2`, `InterTight-Italic.woff2`, `Inter.ttf`, `Archivo.ttf`, `Geist.ttf`
- Editorial Serif: `InstrumentSerif.ttf`, `Fraunces.ttf`
- Condensed Impact: `Oswald-Latin.woff2`, `Montserrat-Latin.woff2`
- Technical Mono: `JetBrainsMono-Latin.woff2`, `GeistMono.ttf`

---

## 4. Studied Craft Guides (`references/`)

Update this table whenever Mode B absorbs a new batch of user references:

| Version | Study Guide Path | Core Mechanics Extracted |
|---|---|---|
| v1 | `references/transitions_study/TRANSITIONS_GUIDE.md` | 4 physical transitions (`foregroundOcclusionWipe`, `cutoutFrameHoldSlide`, `smoothMaskReveal`, `angledSplitZoom`). |
| v1 | `references/text_motion_study/TEXT_MOTION_GUIDE.md` | Per-glyph stagger, ghost echo, rolling slot columns, Mixed-Voice contrast, 180-360 deg shutter blur. |
| v2 | `references/transitions_study_v2/TRANSITIONS_V2_GUIDE.md` | Pop-Up overshoot (`0 -> 106 -> 100%`), Varo Flash Cutout strobe, Motion Tile Mirror Whip, Null-Rig radial optical match. |
| v2 | `references/depth_optical_study/DEPTH_OPTICS_ARCHITECTURE.md` | 3D Z separation, `35mm` DoF rack-focus, Dolly Zoom, `aeWhipOut` speed-graph (~17% influence), 3-layer occlusion sandwich. |
| v3 | `references/sound_cinematography_study/SOUND_CINEMA_ARCHITECTURE.md` | 5-stem separation, Room IR + Great Hall tails, 9-band voice carving, `visual_cause` causality, silence pockets, acoustic audit profiles. |
| v4 | `references/editorial_classup_study/EDITORIAL_CLASSUP_GUIDE.md` | Context routing (`Luda`, `marksoy`, `Gaku Lange`, `Herman Huang`, `Maciek Sulima`, `Jacob Nordin`), Flow-of-Motion, Transition Restraint, `HSV Ch-2` `.cube` LUTs + planar halation, 24 key-matched tonal WAVs, EQ sweeps. |
| v5 | `references/narrative_typography_study/NARRATIVE_TYPOGRAPHY_SAFEZONE_GUIDE.md` | Universal platform UI safe-zone contract (`safe_zones.py`), 3 narrative typography modes (`narrative_cluster`, `camera_2d_canvas` `-83ms` lead, `explainer_visual_diagram` `1.618x`/`8pt` + face-clearing `flanking_word_field`), context-aware highlight balance (`<=60%`). |
| v6 | `references/kmn_style_study/SLIDE_RAMP_MANIPULATION_GUIDE.md` | Gaku Lange Slide Technique (`kmnYxvGxLVE`): `5-6` frame S-curve `100% -> 1000-1500%` speed ramp, free OpenCV `DISOpticalFlow` RSMB blur, Synthetic Whip-Slide mirror-edge overscan, Full-Window 2.5D `rembg` Parallax + Telea clean-plate inpainting for static/non-gimbal footage, and Occlusion Matte Wipe. |
| v7 | `references/veo_flow_bridge_study/VEO_FLOW_PIPELINE_GUIDE.md` | 6-phase Hybrid Local + Google Flow Veo 3.1 pipeline via Chrome `--autoConnect` MCP (`veo_bridge.py`, credit approval gate, auto static-seam trim, bell ramp + LUT welding) plus local 360 barrel roll (`render_barrel_roll_transition`). |
| v8 | `references/rotoscope_local_study/LOCAL_ROTOSCOPE_GUIDE.md` | Commercial-safe GTX 1650 GPU local rotoscope stack (`tools/roto_venv` CUDA + `rotoscope_engine.py`: RVM `MobileNetV3` `148.3 MiB` + SAM 2.1 Tiny `float16` `758.7 MiB` + OpenCV Guided Filter) cutting Google Flow dependency to zero for human/object cutouts and `the_set` swaps. |
| v9 | `references/functional_upgrades_v9/STUDIO_V9_FUNCTIONAL_UPGRADES.md` | Workflow ergonomics upgrades: SHA-256 deduplicated `checkpoint_manager.py` with post-project `compact` warning, hybrid local-cached `stock_fetcher.py`, fail-fast multi-profile `brand_vars.py` + safe-zone watermark, and deterministic AE expressions (`wiggle`, `loopOut`, `posterizeTime`, `valueAtTime`) + multi-level `resolveLayerTree` parenting in `keyframe_rig.js`. |
| v10 | `references/v10_craft_and_broll_study/STUDIO_V10_CRAFT_MOTION_BROLL_GUIDE.md` | Micro Frame-Filler Veo discipline (`check_filler_eligibility`, `extend_handle`, `inbetween_filler`, `detect_internal_hard_cuts`), 5-pattern motion creativity + matte/occlusion auditing (`evaluate_matte_quality`) with `Opsi 2` fallbacks, and structured Two-Column AV B-Roll pipeline (`broll_planner.py`, anti-overuse heuristics, mandatory pre-edit confirmation gate). |
| v11 | `references/v11_dom_tracking_review_study/STUDIO_V11_DOM_TRACKING_REVIEW_GUIDE.md` | 20-repo GitHub audit (Option A local-first synthesis), zero-bloat DOM-for-Video rough-cut (`takes_dom.py`: `takes_packed.md`, `timeline_view.png`, `30ms` `afade`), OpenCV 2D object tracker (`motion_tracker.py` -> `keyframe_rig.js`), and local HTTP `Range` frame-annotation viewer (`review_viewer.py` -> `selection.json`). |
| v12 | `references/v12_empirical_overhaul/EMPIRICAL_AUDIT_V12_GUIDE.md` | Empirical post-mortem of `showcase_v11_master` against all 45 YouTube references + MILYHYA/Windah Indo craft: `transition_engine.py` (6 real video transitions + SAM 2.1 depth sandwich), `craft_gate.py` (DOM anti-Bootstrap/overflow/meta-jargon + OpenCV stillness audit), `sound_engine.py` beat-grid snapper + local 339-SFX anti-repetition + harmonic clash guard, `broll_planner.py` static-photo/stock-meme bans, box-less `tactile_scene_kit.html`, and 5-Phase Pre-Edit Protocol. |

---

## 5. Motion, GSAP & UI-Reference Skill Pack (Curated Option A Additions)

| Component | Scope & Version | Purpose in Video Pipeline |
|---|---|---|
| `antislop-pixel` (`miqdadbadjuber/anti-slop`) | Global (`~/.gemini/config/skills/antislop*`, `v4.0.1`) | Reconstructs real web/app UI or extracts measured `design.md` tokens from screenshots, recordings, or URLs for SaaS/product demo videos. |
| `gsap` (local npm) | Workspace `package.json` (`3.15.1`, offline) | Offline GSAP core + free Webflow plugins (`SplitText`, `DrawSVGPlugin`, `MorphSVGPlugin`, `CustomEase`, `Flip`, `MotionPathPlugin`) driven deterministically via `tl.time(t)` in HyperFrames and WeftCut Motifs. |
| `gsap-core`, `gsap-timeline`, `gsap-plugins`, `gsap-utils`, `gsap-performance` | Workspace `.agents/skills/` (MIT, GreenSock) | Official video-relevant GSAP skill modules (skipping web-only `ScrollTrigger`/Vue/Angular bloat). |
| `choreograph`, `animation-vocabulary`, `improve-animations`, `review-animations` | Workspace `.agents/skills/` (MIT, Emil Kowalski) | Multi-element entrance choreography, easing/spring vocabulary, and sluggish-animation audit without conflicting with `antislop` or `DESIGN.md`. |
