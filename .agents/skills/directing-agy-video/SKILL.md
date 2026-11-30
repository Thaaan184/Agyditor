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
     5. **Recurring Assets & Brand Elements:** Are there logos, watermarks, brand colors/fonts, recurring intro/outro stings, extra B-roll/HUD elements, or a preferred subtitle language (Indonesian, English, mixed)?
     6. **Deliverable & Destination:** Direct rendered MP4, editable WeftCut timeline, or both, plus target output folder/filename?
   - Wait for the user's answers before moving to Step 2.
2. **Route Editorial Context (`studio_kit/context_router.py`) & Optional UI Extraction (`antislop-pixel`):**
   - Match the brief to one primary profile (`cinematic-essay`, `podcast-collage-short`, `creator-editorial`, `kinetic-reel-typography`, `narrative-film`, `mograph-pro`, `gaming-montage`, `gaming-comedic`, `talking-head-reel`).
   - Load `.agents/skills/managing-video-brand/SKILL.md` and `DESIGN.md` to lock `ENERGY / RHYTHM / MOTION` dials and font/palette tokens. If a brand kit (`studio_kit/brands/<name>.json`) or `{{variable}}` placeholders exist, resolve them strictly via `studio_kit/brand_vars.py` BEFORE validating `beat_sheet.py` (fail fast if any `{{var}}` is missing; keep any enabled watermark inside `safe_zones.py`).
   - If genuine B-roll stock is needed during planning, search and cache attributed media on `D:` via `studio_kit/stock_fetcher.py` (Wikimedia/Openverse zero-key, plus Pexels/Pixabay when keys exist in `.env`).
   - If the video recreates a real app/website UI from screenshots, screen recordings, or a live URL (SaaS demo / OneTake / HyperFrames explainer), run global `antislop-pixel` (`v4.0.1`) first to extract accurate `design.md` tokens or UI markup before animating.
3. **Author & Validate Beat Sheet (`studio_kit/beat_sheet.py`):**
   - Draft declarative `beat_sheet.json` with concrete `visual_subject`, `narrative_purpose`, `broll_justification`, `motion_vector`, `transition_in`, `target_platform`, `emphasis_words`/`typography_mode`, `silence_pockets`, and `sound_cues` with explicit `visual_cause` or `contrast_rule`.
   - Validate via `validate_beat_sheet(...)`. Resolve all hard errors and inspect context warnings (Flow-of-Motion clash, Transition Restraint `>55%`, flat text streak on explanatory profiles, or `>60%` highlight overuse).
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
   - Prefer `$0` local separation FIRST via `studio_kit/rotoscope_engine.py` (commercial-safe GPU stack in `tools/roto_venv`: `RVM MobileNetV3` FP16 for single humans `<150 MiB VRAM` and `SAM 2.1 Hiera Tiny` `float16` + CPU offload + Guided Filter for arbitrary objects/products `<800 MiB VRAM`) so Depth Sandwich typography, occlusion wipes, and standard `the_set` background swaps spend **0 Google Flow credits**.
   - Reserve `studio_kit/veo_bridge.py prepare` + Chrome `--autoConnect` Google Flow Veo 3.1 strictly for transitions that require unseen 3D camera paths or dramatic relighting (`the_arc`, `the_seamless`, `the_set` with `relighting_required=True`), always pausing for explicit user Flow-credit approval before Generate and welding via `veo_bridge.py stitch`.
7. **Dual Verification & Finalization Storage Warning Before Handoff:**
   - Run `studio_kit/acoustic_audit.py` under the matching loudness/spectral profile.
   - Generate contact sheet + `audio_arc` and visually inspect EVERY proof sheet via `read_file` to catch contrast issues, framing crops, or motion glitches before replying.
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
