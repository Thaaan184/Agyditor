# Plan 003: Real Footage Transition Engine & Continuous 60fps Audio Motion (`v12` Applied)

- **Commit:** `c0ed82a`
- **Severity:** HIGH (Missed Opportunity & Motion Fidelity)
- **Target Files:** `studio_kit/transition_engine.py`, `studio_kit/craft_gate.py`

## Changes Applied in Studio v12
1. Built `studio_kit/transition_engine.py` with 6 real OpenCV/FFmpeg footage-to-footage transitions directly implementing References 1-4, 15-18, and 45:
   - `render_occlusion_wipe` (`XLMHpphSxJQ`)
   - `render_cutout_slide_in` (`wkbAl3Y2DnM` & `AkvzW2O0UeA` `0.12 -> 1.06 -> 1.00` bottom-anchored `aeWhipOut`)
   - `render_flash_cutout_strobe` (`dHAx3HSVDLA`)
   - `render_directional_whip_blur` (`uSFLQ5bfKps` mirror-tile + directional velocity blur)
   - `render_angled_mask_wipe` (`rK6t1utoWrc` & `ruwVARuOkqA` feathered diagonal mask + counter-zoom)
   - `render_depth_text_sandwich` (`ZcmcHeWWAuI` / `tP8QuxWBliA` 3-layer SAM 2.1 / RVM text behind subject)
2. Enforced `normalize_stream_parity` (`yuv420p`, `bt709` TV range, `timescale 15360`) across all transition clips.
3. Added `audit_video_stillness` in `studio_kit/craft_gate.py` rejecting PPT-style renders exceeding `15%` dead-static frames (which immediately catches the failed showcase's `30.4%` frozen pixel rate).

## Rule for Future Audio-Reactive Visuals
- Never quantize audio visualizers at `1fps` (`Math.floor(lt)`). Sample RMS envelopes at `<= 0.05s` hop (`20-60 Hz`) and smoothly interpolate bar heights per frame with exponential decay.

## Verification
- Run `pytest -q tests/test_option_a_stack.py` exercising every transition renderer in `transition_engine.py` and confirming `yuv420p` stream parity + non-zero motion energy.
