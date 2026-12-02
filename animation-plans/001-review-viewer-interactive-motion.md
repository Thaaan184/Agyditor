# Plan 001: Interactive Motion Feedback & Accessibility in `review_viewer.html`

- **Commit:** `c0ed82a`
- **Severity:** HIGH (Physicality & Accessibility)
- **Target File:** `studio_kit/review_viewer.html` (`lines 166-184`, `256-268`)

## Problem
`.btn-dark` and `.btn-mat` have instant flat color flips with zero press feedback, ungated `:hover` rules, and no `@media (prefers-reduced-motion: reduce)` rule.

## Exact Target Values (from `AUDIT.md`)
- Shared CSS tokens on `:root`:
  ```css
  --ease-out: cubic-bezier(0.23, 1, 0.32, 1);
  --ease-in-out: cubic-bezier(0.77, 0, 0.175, 1);
  --dur-press: 160ms;
  ```
- Button press feedback (never `transition: all`):
  ```css
  .btn-dark,
  .btn-mat {
    transition: transform 160ms var(--ease-out), background-color 140ms ease;
  }
  .btn-dark:active,
  .btn-mat:active {
    transform: scale(0.97);
  }
  @media (hover: hover) and (pointer: fine) {
    .btn-dark:hover { background: #3F3F46; }
    .btn-mat:hover { background: var(--cutting-mat-hover); }
  }
  @media (prefers-reduced-motion: reduce) {
    .btn-dark,
    .btn-mat { transition: background-color 120ms ease; }
    .btn-dark:active,
    .btn-mat:active { transform: none; }
  }
  ```

## Scope Boundary
- Do NOT animate keyboard frame-step shortcuts (`ArrowLeft`/`ArrowRight`/`Space` must remain zero-delay instant per `AUDIT.md` Section 1).
- Do NOT touch canvas drawing coordinates or `selection.json` export schema.

## Verification & Feel-Check
1. Launch `python studio_kit/review_viewer.py --video <any_mp4>`.
2. Click transport/save buttons at normal speed and confirm crisp `160ms` `scale(0.97)` press response with zero layout shift.
3. Emulate `prefers-reduced-motion: reduce` in DevTools and confirm press transform drops while hover/focus feedback remains clear.
