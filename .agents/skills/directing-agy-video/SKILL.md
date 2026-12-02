---
name: directing-agy-video
description: >-
  Master end-to-end production runbook and continuous reference-learning protocol for AGY Local Video Studio
  (studio_kit/). Use at the start of any new chat room when planning, editing, grading, sound-designing,
  or rendering videos across 16:9 or 9:16, AND whenever the user shares new YouTube/video editing references
  or style insights to upgrade studio capabilities.
---

# Directing AGY Video Production & Absorbing New Insights

## When to Activate
- **Mode A (Video Production / Editing):** Whenever the user asks to edit raw footage, build a short/reel, produce a long-form explainer or cinematic essay, add captions/motion graphics, or mix sound/color.
- **Mode B (Reference Study / Insight Ingestion):** Whenever the user shares reference links (YouTube, Shorts, Reels, breakdowns) and asks to learn their pacing, transitions, typography, grading, or sound design for future edits.

For the full file index of `studio_kit/` modules, 6 starter Motifs, 5 `.cube` LUTs, 404+ indexed SFX assets (unified at `D:\Clip\Edit\Sound` incl. deduplicated `indo_meme_2026` + workspace packs), local visual overlays (`D:\Clip\Edit\Visuals` via `visual_overlays.py`), `inframe_fx.py`, offline `gsap` (`3.15.1` + free plugins), curated GSAP/Emil motion skills, and v1-v12 study guides, read [references/studio-catalog.md](./references/studio-catalog.md).

## Anti-Conflict Skill Hierarchy (UI, Motion & Video)
- **Design & UI Extraction (`antislop` + `antislop-pixel` v4.0.1, global):** Use ONLY when reconstructing real app/SaaS UI from screenshots, screen recordings, or live URLs, or extracting `design.md` brand tokens before animation. Never run `antislop-ui` simultaneously as a competing art director over a locked client reference.
- **Deterministic Video Animation (`gsap-core`, `gsap-timeline`, `gsap-plugins`, `gsap-utils`, `gsap-performance` + local offline `gsap`):** Use inside HyperFrames & WeftCut Motifs via `gsap.timeline({ paused: true })` scrubbed purely by `tl.time(t)` (zero free-running timers), unlocking offline `SplitText`, `DrawSVGPlugin`, `MorphSVGPlugin`, `CustomEase`, `Flip`, and `MotionPathPlugin`.
- **Microinteraction & Timing Audit (`choreograph`, `animation-vocabulary`, `improve-animations`, `review-animations`):** Use to tighten multi-element entrance overlap, choose intentional easing/spring curves, and audit sluggish animations without overriding `DESIGN.md` visual identity.

---

## Mode A: End-to-End Video Production Runbook (Studio v12: Cinema-First, Zero-PPT)

Execute every pre-edit phase strictly in order BEFORE rendering frame 1. Never jump straight to HTML cards, never let automated validators substitute for human taste, and never ship a video that looks like a Bootstrap deck.

### Phase 0: Creative Brief, Cultural Context & Reference Anchor Q&A (STOP & Align)
1. **Mandatory Creative Brief Q&A (skip already-answered points; wait for user ACC):**
   - **Audience & Cultural Register:** Who watches this (Indo gaming squad, creator editorial, client promo, cinematic short)? Lock authentic meme/humor culture (e.g., MILYHYA/Windah Indo stings, clean cutouts, snap-zooms; NEVER Western stock portraits in Polaroid frames).
   - **Core Story & Emotional Arc:** What is the real narrative/hook/payoff? ("Show, don't tell": zero meta-labels describing editing tools on screen unless the user explicitly asked for a software tutorial.)
   - **Platform & Aspect (`safe_zones.py`):** `universal_vertical` (`9:16`), `youtube_16x9`, or dual aspect.
   - **Reference Vibe & Pacing:** Map directly to one primary profile in `studio_kit/context_router.py` and name 1-3 exact anchors from our 45 studied YouTube references (e.g., Gaku Lange `EWqrpI1IAyI`/`kmnYxvGxLVE`, Herman Huang `FZS0olGLPIw`/`tzfzkTAQsnE`, Luda `NFm2Xjx61Q8`, Daniel Do `ZcmcHeWWAuI`/`hRjZf_sg9GQ`, PeeJ ENT `G-DHQAzulyU`, MILYHYA/Windah).
   - **Music, Audio & SFX Direction:** Confirm exact song/BGM genre (picked FIRST before cutting!), dialogue/comms language, and whether local SFX from `D:\Clip\Edit\Sound\03..07` (404+ indexed assets incl. `06_Memes_Comedy_Gaming\indo_meme_2026`) should drive transitions/comedy.
   - **Motion, Rotoscope & B-Roll Boundaries:** Confirm `motion_intensity` (`balanced_5_pattern`, `hero_hook_only`, `minimal_no_roto`) and whether external B-roll is genuinely needed (`0%` stock B-roll is encouraged whenever raw footage carries the full story).
   - **Brand Kit & Deliverable:** Brand JSON (`studio_kit/brands/*.json`), watermark on/off, output path.

### Phase 1: Footage & Local Asset Recon (See Every Frame Before Writing Any Beat)
2. **Inspect Raw Footage & Lock Exact Action Timestamps:**
   - Generate dense contact sheets (`prep/sheets/`) of ALL user raw clips and inspect them via `read_file` to log exact high-energy moments, dead air, camera motion vectors (`pan_left`, `push_in`, `static_reset`), and privacy-sensitive frames.
   - For dialogue/talking-head clips, run `studio_kit/takes_dom.py` (`analyze_take` CPU `int8` -> `takes_packed.md` -> `render_rough_cut` with `30ms` fades) BEFORE designing any visuals.
   - Audit available local SFX in `D:\Clip\Edit\Sound\03..07` via `sound_engine.search_assets(...)` and local visual overlays in `D:\Clip\Edit\Visuals` (`visual_overlays.search_overlays(...)`) so every planned scene rotates diverse local assets; use `sound_engine.detect_action_onsets(...)` on raw gameplay clips to pinpoint exact kill/scream peaks.

### Phase 2: Music-First & Beat-Grid Lock (`sound_engine.py`)
3. **Select Music Track(s) FIRST & Extract Real Beat Grid:**
   - Follow Kristian Ruvino (`MlaidhI2034`) & Gaku Lange (`RAWhQycgvNY`): select real music tracks FIRST (never synthesize fake BGM), run `sound_engine.detect_musical_key(...)` AND `sound_engine.extract_beat_grid(...)` (`librosa.beat.beat_track`) for every track segment.
   - Snap all planned scene cuts, speed-ramp peaks, and hero impacts via `sound_engine.snap_time_to_beat(...)` (target mean error `<= 40 ms`, hard gate `<= 65 ms`). Never use lazy hand-typed integer timestamps (`15.0, 70.0, 135.0`).
   - Map intentional `silence_pockets` (`0.35-0.65s`) and `music_dips` (`-28 dB`) around every comedic punchline or musical meme sting so two songs NEVER overlap in competing keys (`check_harmonic_clashes()` must return `0`).

### Phase 3: Zero-PPT Storyboard, Context-Matched B-Roll & Transition Blueprint
4. **Enforce Footage-First & Match-Cut B-Roll Gate (`broll_planner.py`):**
   - **Zero-PPT Rule:** Real footage is the default canvas. Tactile craft paper / cutting mat is ONLY allowed inside explicit tutorial/explainer breakdowns. Entertainment, gaming, montage, and showcase edits stay `>= 80%` real footage (`non_footage_ratio <= 0.15-0.25` per profile).
   - If B-roll is used, draft Two-Column AV Spotting Plan via `broll_planner.py` classifying each slot (`primary_literal`, `secondary_metaphor`, `wallpaper_grounded`, `atmospheric_opening`) with a concrete `scene_match_link` (one of Herman Huang's 6 Match-Cut Bridges: Graphic, Action, Sound, Color, Idea, Direction). Hard bans: zero generic Openverse/Wikimedia portraits as memes (`GENERIC_STOCK_AS_MEME`), zero static JPEGs >4.0s or >10% total (`STATIC_PHOTO_BROLL_OVERUSE`). Obtain user ACC before slicing/fetching.
5. **Declare & Verify Real Transitions + Active Roto (`beat_sheet.py`):**
   - Every stylized `transition_in` MUST specify its real `transition_engine` (`occlusion_wipe`, `cutout_slide`, `popup_overshoot`, `flash_cutout`, `whip_blur`, `angled_mask`, `slide_ramp`, `barrel_roll`, `depth_sandwich`, `veo_micro_filler`). Hard-cut audio lies are forbidden.
   - Every rotoscope matte (`rotoscope_engine.py`: RVM FP16 for humans, SAM 2.1 Tiny FP16 for objects) MUST be actively composited via `transition_engine.render_depth_text_sandwich` or `render_occlusion_wipe` with `evaluate_matte_quality` passing, NEVER pasted as a static before/after slide!
   - Validate `beat_sheet.json` via `beat_sheet.validate_beat_sheet(...)` (`0` errors: anti-PPT ratio, zero meta-jargon, `unique_sfx_ratio >= 45%`, no 3x consecutive hero SFX spam, Flow-of-Motion & Transition Restraint, `shot_cv >= 0.20`). Save pre-render checkpoint via `checkpoint_manager.py`.

### Phase 4: 5-Stem Local-SFX Audio Mix & Clean-Plate Visual Assembly
6. **Build 5-Stem Mix First (`sound_engine.py` + `acoustic_audit.py`):**
   - Mix `voice`, `ambience` room tone, tactile `foley`, 3-layer `transitions` (using `pick_varied_asset()` / `"auto"` rotation across `D:\Clip\Edit\Sound\03..07`, zero 3-file starter recycling!), and `music` (9-band voice carving, J/L-cut bridges, Great Hall `T60=2.6s` tails, LPF perspective sweeps, `auto_duck_music_db` under stings).
   - Run `audit_beat_grid_alignment` + `audit_sfx_diversity` (`0` harmonic clashes, `unique_ratio >= 0.45`) BEFORE rendering heavy video frames.
7. **Clean-Plate Grade, Real Transitions & Anti-Bootstrap DOM Audit (`color_grade.py`, `transition_engine.py`, `craft_gate.py`):**
   - Grade raw footage FIRST via `color_grade.py` BEFORE compositing box-less overlays (`is-boxless`, `narrative_cluster`, `camera_2d_canvas` `-83ms` pre-shift, `milyhyaPopScale`, `trackedCallouts` via `keyframe_rig.js`, or `D:\Clip\Edit\Visuals\` overlays via `visual_overlays.py`). For quick pacing checks, run `narrative_composer.py --preview-animatic` (`360p 15fps`) first.
   - Run live Playwright `safe_zones.audit_html_stage_complete(...)` across ALL overlay stages (`0` safe-zone collisions incl. `valorant_16x9`/`apex_16x9` + `find_clean_negative_space`, `0` `BOOTSTRAP_WEB_CARD`, `0` `TEXT_CLIP_OVERFLOW`, `0` `META_PIPELINE_JARGON`).
   - Stitch clips via `studio_kit/transition_engine.py` (`assemble_timeline_with_transitions` `0 ms` drift) & `inframe_fx.py` (`snap_zoom_shake`, `comedic_freeze_bw`, `triggered_rage`, `handheld_drift`), keeping Veo 3.1 (`veo_bridge.py`) strictly as `<=1.0s` anchored Micro Frame-Filler.

### Phase 5: Post-Render Empirical Audit & Full-Res 1080p "5-Second Viewer Kill Test"
8. **Dual Objective + Human-Taste Verification Before Handoff:**
   - Run `acoustic_audit.py` (loudness, LRA, spectral balance, silence pockets), `audit_beat_grid_alignment`, `audit_sfx_diversity`, AND `craft_gate.audit_video_stillness` (`dead_static_pct <= 15%`, `near_static_pct <= 35%`).
   - Inspect BOTH overview contact sheets AND **at least 6 full-resolution `1920x1080` (or `1080x1920`) frames** via `read_file` at key moments (hook, transition midpoint, typography climax, comedic reaction, B-roll cut, outro). Apply the **5-Second Viewer Kill Test**: *"If I were a real viewer on YouTube/TikTok, would I close this in the first 5 seconds? Does ANY frame look like a Bootstrap web page, PPT slide, or disconnected stock photo?"* If yes, fix it BEFORE handoff.
   - Present transparent verified metrics, launch-ready `review_viewer.py` command, ready **Opsi 2** alternatives, and `checkpoint_manager.get_finalization_warning(...)` storage status.

---

## Mode B: Absorbing New Editing References & Insights (Continuous Growth)

Whenever the user brings new reference videos or editing tastes in any chat room:

1. **Scope & Clarify:** Confirm which craft dimension to deepen (pacing, transitions, color, sound, typography, B-roll, camera) and whether any rule should be strict vs. context-dependent.
2. **Download & Extract Evidence Locally:**
   - Save study assets under `references/<topic>_study/` using `bin/yt-dlp.exe`, `faster-whisper` (if captions missing), `librosa`/FFmpeg audio stats, and contact sheets (`full`, `dense`, `hook60`, `mid60`).
   - Visually inspect ALL generated contact sheets via `read_file` before writing conclusions. Never invent timestamps or mechanics.
3. **Integrate Into Existing `studio_kit/` (No Orphan Scripts):**
   - Add reusable motion math to `studio_kit/motion_primitives.js` (and sync across all 6 `studio_kit/motifs/*/motion_primitives.js`), camera/shader passes to `keyframe_rig.js`/`optical_stage.js`, overlays to `tactile_scene_kit.html`, routing to `context_router.py`, guards to `beat_sheet.py`/`safe_zones.py`/`acoustic_audit.py`, and audio assets to `sound_palette_index.json`.
4. **Prove Visually & Test:**
   - Render compact proof sheets and inspect them via `read_file`. Fix any visual flaw immediately.
   - Write a clean study guide under `references/<topic>_study/` (if Indonesian, pass `humanizer-indonesia/scripts/metrik.py --preset semiformal` 9/9 `LULUS` with zero em/en dashes).
   - Update [references/studio-catalog.md](./references/studio-catalog.md) and `DESIGN.md` / `video-design-tokens.json` (do NOT bloat `GEMINI.md` with verbose API lists).
   - Add automated regression tests in `tests/test_option_a_stack.py` and confirm `pytest` passes 100%.
