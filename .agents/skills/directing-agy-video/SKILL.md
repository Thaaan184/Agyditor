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

For the full file index of `studio_kit/` modules, 6 starter Motifs, 5 `.cube` LUTs, 354+ indexed SFX assets (unified at `D:\Clip\Edit\Sound` + workspace packs), offline `gsap` (`3.15.1` + free plugins), curated GSAP/Emil motion skills, and v1-v6 study guides, read [references/studio-catalog.md](./references/studio-catalog.md).

## Anti-Conflict Skill Hierarchy (UI, Motion & Video)
- **Design & UI Extraction (`antislop` + `antislop-pixel` v4.0.1, global):** Use ONLY when reconstructing real app/SaaS UI from screenshots, screen recordings, or live URLs, or extracting `design.md` brand tokens before animation. Never run `antislop-ui` simultaneously as a competing art director over a locked client reference.
- **Deterministic Video Animation (`gsap-core`, `gsap-timeline`, `gsap-plugins`, `gsap-utils`, `gsap-performance` + local offline `gsap`):** Use inside HyperFrames & WeftCut Motifs via `gsap.timeline({ paused: true })` scrubbed purely by `tl.time(t)` (zero free-running timers), unlocking offline `SplitText`, `DrawSVGPlugin`, `MorphSVGPlugin`, `CustomEase`, `Flip`, and `MotionPathPlugin`.
- **Microinteraction & Timing Audit (`choreograph`, `animation-vocabulary`, `improve-animations`, `review-animations`):** Use to tighten multi-element entrance overlap, choose intentional easing/spring curves, and audit sluggish animations without overriding `DESIGN.md` visual identity.

---

## Mode A: End-to-End Video Production Runbook

Execute steps strictly in order. Do not skip directly to pixel rendering.

1. **Mandatory Creative Brief Q&A Gate (STOP & Align Before Editing):**
   - Before cutting footage, drafting a beat sheet, or rendering any new video, ALWAYS run a concise interactive Q&A (use `ask_question` or a crisp numbered checklist; skip any point the user already answered, and only bypass if the user explicitly says to skip/go straight ahead):
     1. **Who (Audience / Owner):** Who is this video for (personal channel, gaming community, brand/client, internal team) and what viewer expectation should it match?
     2. **What (Core Story / Goal):** What is the main arc, message, or payoff (comedic clip, clutch montage, explainer, cinematic essay, promo)?
     3. **Where (Platform & Aspect):** Where will it be posted (`universal_vertical` Shorts/TikTok/Reels, `yt_shorts`, `tiktok`, `ig_reels`, `youtube_16x9`, or dual aspect) so `safe_zones.py` locks the exact UI danger zones?
     4. **Style, Pacing & Audio Taste:** What editing style, reference creator/vibe, tempo (tight cut-and-play vs breathing cinema), and music/SFX source does the user want (specific song/link, native game audio, or CC0 instrumental)?
     5. **Motion & Rotoscope Intensity + B-Roll Plan:** Confirm which motion/roto level the user wants for this edit (`balanced_5_pattern` default, `hero_hook_only` 1x roto max, or `minimal_no_roto` clean type only) and whether B-roll inserts are needed (requiring Two-Column AV Spotting ACC).
     6. **Recurring Assets & Brand Elements:** Are there logos, watermarks, brand colors/fonts, recurring intro/outro stings, extra B-roll/HUD elements, or a preferred subtitle language (Indonesian, English, mixed)?
     7. **Deliverable & Destination:** Direct rendered MP4, editable WeftCut timeline, or both, plus target output folder/filename?
   - Wait for the user's answers before moving to Step 2.
2. **Route Editorial Context (`studio_kit/context_router.py`), B-Roll Spotting Gate (`broll_planner.py`), & Optional UI Extraction (`antislop-pixel`):**
   - Match the brief to one primary profile (`cinematic-essay`, `podcast-collage-short`, `creator-editorial`, `kinetic-reel-typography`, `narrative-film`, `mograph-pro`, `gaming-montage`, `gaming-comedic`, `talking-head-reel`).
   - Load `.agents/skills/managing-video-brand/SKILL.md` and `DESIGN.md` to lock `ENERGY / RHYTHM / MOTION` dials and font/palette tokens. If a brand kit (`studio_kit/brands/<name>.json`) or `{{variable}}` placeholders exist, resolve them strictly via `studio_kit/brand_vars.py` BEFORE validating `beat_sheet.py` (fail fast if any `{{var}}` is missing; keep any enabled watermark inside `safe_zones.py`).
   - **Mandatory Pre-Edit B-Roll Confirmation Gate:** Whenever B-roll is planned, generate a Two-Column AV Spotting Plan via `studio_kit/broll_planner.py` (`build_broll_spotting_plan` + `render_spotting_markdown`), enforcing source priority `user_raw_footage` -> `local_diagram_ui` -> `free_stock_fetcher` (`stock_fetcher.py`) -> `veo_frame_filler_last_resort`, genre ratio bounds, `>=1.5s` hold, J/L-cut bridges, and ready `option_2_alternative` per slot. STOP and obtain explicit user ACC (`approve_broll_plan`) before slicing or downloading B-roll assets.
   - **Zero-Bloat Rough-Cut & DOM-for-Video (`studio_kit/takes_dom.py`):** For multi-take talking heads or dialogue-heavy footage, run `takes_dom.py` first (`analyze_take` -> `build_takes_packed_md` -> on-demand `render_timeline_view` -> `render_rough_cut` with `30ms` audio micro-fades) using local `faster-whisper` (`int8`) + `librosa` before designing overlays.
   - If the video recreates a real app/website UI from screenshots, screen recordings, or a live URL (SaaS demo / OneTake / HyperFrames explainer), run global `antislop-pixel` (`v4.0.1`) first to extract accurate `design.md` tokens or UI markup before animating.
3. **Author & Validate Beat Sheet (`studio_kit/beat_sheet.py`):**
   - Draft declarative `beat_sheet.json` with `motion_intensity`, rotating `placement_pattern` (`depth_sandwich` capped at 2x per 30s default, `negative_space_anchor`, `face_clearing_split`, `object_beat_callout`, `breather_minimal`), explicit `narrative_source` (`video_context`, `scene_geometry`, `song_beat_sfx`, `vocal_emphasis`, `eye_trace_handoff`) for every rotoscope/cutout beat, plus `visual_subject`, `narrative_purpose`, `broll_justification`, `motion_vector`, `transition_in`, `target_platform`, `emphasis_words`/`typography_mode`, `silence_pockets`, and `sound_cues` with explicit `visual_cause` or `contrast_rule`.
   - Validate via `validate_beat_sheet(...)`. Resolve all hard errors (including `broll_confirmation_required`) and inspect context warnings (Depth-Sandwich overuse, placement monotony, unmotivated roto, B-roll streak/strobe, Flow-of-Motion clash, Transition Restraint `>55%`, flat text streak, or `>60%` highlight overuse).
   - Before major edits or renders, capture a recoverable full-media checkpoint via `studio_kit/checkpoint_manager.py` under `projects/<name>/checkpoints/`.
4. **Audio-First 5-Stem Mix (`studio_kit/sound_engine.py`):**
   - Select real BGM matching context/request (or let clean native game/dialogue audio breathe); NEVER synthesize fake BGM from raw `np.sin` or white-noise loops.
   - Auto-detect musical key (`detect_musical_key`) before placing tonal hits (`add_tonal_sfx`), and strictly avoid tonal/drone overuse that causes buzzing ear fatigue (limit tonal accents to 1-2 brief climax beats). For comedic gaming beats, pick restrained, context-matched accents from `studio_kit/sfx/meme_pack/` (`meme/*`) and `add_filter_sweep` (LPF muffle) instead of clichéd spam.
   - Anchor scenes with filtered `ambience` room-tone bedrock, layer transitions across Sub/Mid/Air (`50-240 ms` pre-lap), carve speech frequencies under voice, use `Great Hall` reverb tails (`T60 = 2.6s`) instead of abrupt music chops, and honor `silence_pockets`.
5. **Clean-Plate Color Grade & Spatial Narrative Typography (`color_grade.py`, `tactile_scene_kit.html`, `safe_zones.py`):**
   - Grade raw footage FIRST via `color_grade.py` (`HSV Ch-2 Density` `.cube` LUT + planar `gbrp` halation when fitting) BEFORE compositing crisp text/UI overlays.
   - Apply **Spatial Typography Topology** rather than parking every line at one static bottom Y coordinate: vary anchors across upper-left (`@wirilett`), directional spatial shifts (`camera_2d_canvas` `-83ms` pre-beat lead), chest-safe `narrative_cluster`, `explainer_visual_diagram`, or raw cropped HUD callouts to mirror emotional pacing.
   - Run live Playwright `safe_zones.audit_html_safe_zones(...)` (`0` collisions required).
6. **Assemble & Render:**
   - Render via `studio_kit/narrative_composer.py`, `WeftCut MCP` (`driving-weftcut`), `OneTake`, or `HyperFrames` using Windows Chrome GPU flags (`--use-gl=angle --use-angle=d3d11 --enable-webgl --ignore-gpu-blocklist`) on drive `D:`.
   - Prefer `$0` local separation FIRST via `studio_kit/rotoscope_engine.py` (commercial-safe GPU stack in `tools/roto_venv`: `RVM MobileNetV3` FP16 for single humans `<150 MiB VRAM` and `SAM 2.1 Hiera Tiny` `float16` + CPU offload + Guided Filter for arbitrary objects/products `<800 MiB VRAM`) so Depth Sandwich typography, occlusion wipes, and standard `the_set` background swaps spend **0 Google Flow credits**. Run `rotoscope_engine.audit_matte_video(...)` to inspect `GHOSTED_MATTE`, `CRAMPED_NEGATIVE_SPACE`, `TEMPORAL_FLICKER`, and optional text box occlusion (keeping stylistic `<=30%` overlap readable). For pinned callouts on moving props without heavy matting, run `studio_kit/motion_tracker.py` (`track_point_or_bbox` -> `keyframe_rig.js`).
   - Reserve `studio_kit/veo_bridge.py` + Chrome `--autoConnect` Google Flow Veo 3.1 strictly as a **Micro Frame-Filler** (`extend_handle` `0.5-1.5s` First-Frame continuation, or anchored `inbetween_filler` / `motion_vector_bridge` `0.35-1.0s` slice) rather than full cross-world transition generation. ALWAYS run `check_filler_eligibility` and `validate_filler_prompt` before requesting Flow credit approval; if cross-world mismatch occurs, switch to **Opsi 2** local `slide_ramp_engine.py` `$0`. When stitching downloaded Veo MP4s, inspect `detect_internal_hard_cuts` and `seam_audit_sheet.jpg`.
7. **Dual Verification, Detail Report (+ Opsi 2), Frame Review & Storage Warning Before Handoff:**
   - Run `studio_kit/acoustic_audit.py` under the matching loudness/spectral profile, plus `rotoscope_engine.audit_matte_video` when mattes were used.
   - Generate contact sheet + `audio_arc` and visually inspect EVERY proof sheet via `read_file` to catch contrast issues, framing crops, or motion glitches before replying. When iterative visual revisions are needed, launch `studio_kit/review_viewer.py` (`selection.json`) so the user can box/pin exact frames and feed `motion_tracker.py` or `rotoscope_engine.py sam2`.
   - Report transparent post-work details in your handoff (exact rotoscope/occlusion metrics, B-roll ratio/slots, any soft warnings triggered) AND proactively present ready **Opsi 2** alternatives if the user wants to adjust any risky placement or occlusion.
   - Check `checkpoint_manager.get_finalization_warning(project_dir)`: if heavy full-media checkpoints (`media_store/`) exist on drive `D:`, explicitly notify the user in the final handoff and ask whether editorial is locked enough to run `checkpoint_manager.py compact` (switching to lightweight JSON-only Option 1).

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
