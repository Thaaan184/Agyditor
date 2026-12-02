# Studio Animation Audit & Improvement Plans (`improve-animations`)

Stamped commit: `c0ed82a`

Audited against Emil Kowalski's animation playbook (`.agents/skills/improve-animations/AUDIT.md`) and our 45 studied YouTube video editing references.

## Prioritized Vetted Findings

| # | Severity | Category | Location | Finding | Plan | Status |
|---|---|---|---|---|---|---|
| 1 | HIGH | Physicality & Accessibility | `studio_kit/review_viewer.html:166-184, 256-260` | Pressable transport/action buttons (`.btn-dark`, `.btn-mat`) lack `:active` scale press feedback (`scale(0.97)` 160ms `cubic-bezier(0.23, 1, 0.32, 1)`), use ungated `:hover`, and omit `@media (prefers-reduced-motion: reduce)`. | [001-review-viewer-interactive-motion.md](./001-review-viewer-interactive-motion.md) | DONE (v13) |
| 2 | HIGH | Cohesion & Craft Floor | `studio_kit/tactile_scene_kit.html:202-269` | `.speaker-pill` defaulted to an opaque web-pill box over video footage and `.paper-frame` carried a `7px` left border stripe; box-less speaker-coded gaming/cinema typography (MILYHYA / Luda / Editor Keling) was missing from the shared kit. | [002-boxless-stage-and-curves.md](./002-boxless-stage-and-curves.md) | DONE (v12) |
| 3 | MEDIUM | Cohesion & Tokens | `studio_kit/motion_primitives.js:87-103` | Shared primitives lacked explicit `emilOut` (`[0.23, 1, 0.32, 1]`), `emilInOut` (`[0.77, 0, 0.175, 1]`), `drawerIos` (`[0.32, 0.72, 0, 1]`) curves and a 5-10 frame gaming pop-in (`milyhyaPopScale`, never `scale(0)`). | [002-boxless-stage-and-curves.md](./002-boxless-stage-and-curves.md) | DONE (v12) |
| 4 | HIGH | Missed Opportunity / Motion Fidelity | `studio_kit/narrative_composer.py:311-395` & `render_acts.py` | Footage-to-footage cuts lacked a unified Python masking/occlusion/whip/cutout transition compositor, causing renders to fall back to dead `-c copy` hard cuts and 1fps quantized waveform bars (`Math.floor(lt)`). | [003-footage-transitions-and-60fps-waveforms.md](./003-footage-transitions-and-60fps-waveforms.md) | DONE (v12) |

## Recommended Execution Order
1. `002` + `003` (video output craft & real footage transitions, completed in Studio v12).
2. `001` (`review_viewer.html` interactive polish, ready for isolated follow-up execution).
