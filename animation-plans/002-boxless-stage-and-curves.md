# Plan 002: Box-Less Editorial Typography & Shared Motion Curves (`v12` Applied)

- **Commit:** `c0ed82a`
- **Severity:** HIGH (Craft Floor & Token Cohesion)
- **Target Files:** `studio_kit/motion_primitives.js`, `studio_kit/motifs/*/motion_primitives.js`, `studio_kit/tactile_scene_kit.html`

## Changes Applied in Studio v12
1. Added exact `AUDIT.md` curves to `CURVE_TUPLES` & `CURVES` in `studio_kit/motion_primitives.js`:
   - `emilOut: [0.23, 1.0, 0.32, 1.0]`
   - `emilInOut: [0.77, 0.0, 0.175, 1.0]`
   - `drawerIos: [0.32, 0.72, 0.0, 1.0]`
2. Added `milyhyaPopScale(t, t0, opts)` (`startScale: 0.86`, `peakScale: 1.07`, `durationS: 0.15`, optional `shakePx` micro-shake peak) avoiding `scale(0)` physicality violations.
3. Added `.speaker-pill.is-boxless` in `studio_kit/tactile_scene_kit.html` (white fill + dark `paint-order: stroke fill` + speaker-coded `--speaker-glow` shadow, zero Bootstrap card wrapper) and removed the `border-left: 7px` stripe from `.paper-frame`.
4. Marked legitimate tutorial/collage/social motifs with `data-craft-exempt` so `studio_kit/craft_gate.py` strictly blocks ad-hoc Bootstrap web cards over footage.

## Verification
- Run `pytest -q tests/test_option_a_stack.py` to verify all curve tokens, `milyhyaPopScale`, and `craft_gate.py` DOM checks pass.
- Feel-check at `0.5x` playback speed: confirm captions pop smoothly from `0.86 -> 1.07 -> 1.00` without starting from `scale(0)` or clipping viewport edges.
