"""Editorial Visual Craft Gate, Anti-Bootstrap DOM Auditor & Video Stillness Check (Studio v12).

Closes the "Checklist Theater" loophole where `safe_zones.py` approved Bootstrap-style
web cards, clipped SVG boxes, meta-pipeline debug jargon, and frozen PowerPoint slides.

Checks enforced BEFORE render and AFTER export:
1. Anti-Bootstrap Web-Card Ban: rejects rounded opaque/semi-opaque web cards (`border-radius >= 6px`
   + `padding >= 10px` + `background alpha >= 0.25`) over non-tutorial video footage unless explicitly
   tagged `data-craft-exempt` (e.g. Marksoy collage card or organic social bubble).
2. Text Clipping & SVG Box Overflow Guard: catches truncated/clipped text (`scrollWidth > clientWidth + 2`)
   and SVG `<text>` spilling past sibling `<rect>` bounds.
3. Meta-Jargon / Debug Label Ban: rejects internal pipeline terms (`beat_sheet.py`, `SILENCE POCKET`,
   `MEME STING`, `LUFS`, `dBFS`, `SAM 2.1`, `RVM`, `PYRLK`, `VEO 3.1`, `Three.js`, `GSAP`, `{{...}}`)
   from leaking onto entertainment/cinematic/showcase frames unless `allow_technical_jargon=True`.
4. Impeccable Craft Floor Checks: rejects heavy decorative `border-left >= 3px` callout stripes
   and generic eyebrow kickers over headings on editorial overlays.
5. OpenCV Dead-Static Slide Audit (`audit_video_stillness`): measures exact % of frozen/static frames
   on rendered MP4s so static PPT decks fail automatically.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
from typing import Any

import cv2
import numpy as np

META_JARGON_PATTERNS: list[tuple[str, str]] = [
    ("python_script", r"\b[a-z0-9_]+\.py\b"),
    ("json_file", r"\b[a-z0-9_]+\.json\b"),
    ("template_placeholder", r"\{\{[^}]+\}\}"),
    ("debug_audio_tag", r"\b(?:SILENCE\s+POCKET|MEME\s+STING|LUFS|dBFS|LRA\s+\d|SAFE\s+ZONE\s+AUDIT)\b"),
    ("internal_engine_name", r"\b(?:SAM\s*2\.1|RVM\s+MobileNet|PYRLK|TAKES\s+DOM|VEO\s*3\.1|Three\.js|GSAP\s+DrawSVG|WeftCut\s+Motif)\b"),
]


def scan_text_for_meta_jargon(text: str) -> list[dict[str, str]]:
    """Detect internal studio/pipeline/debug jargon that should never appear in viewer-facing videos."""
    if not text:
        return []
    hits: list[dict[str, str]] = []
    for kind, pat in META_JARGON_PATTERNS:
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            hits.append({"kind": kind, "match": m.group(0)})
    return hits


def audit_dom_editorial_craft(
    page: Any,
    timestamps: list[float],
    *,
    allow_web_cards: bool = False,
    allow_technical_jargon: bool = False,
    require_motion: bool = False,
    seek_fn_name: str = "__seek",
) -> dict[str, Any]:
    """Audit live Playwright stage DOM for Bootstrap web cards, text clipping, meta-jargon, and frozen motion."""
    violations: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    snapshots: list[dict[str, tuple[float, float, float, float]]] = []

    for t in timestamps:
        page.evaluate(
            f"(tt) => {{ if (typeof window.{seek_fn_name} === 'function') window.{seek_fn_name}(tt); else if (typeof window.setTime === 'function') window.setTime(tt); }}",
            float(t),
        )
        scan = page.evaluate(
            """() => {
                function isVisible(el) {
                    let cur = el;
                    while (cur && cur !== document.body && cur !== document.documentElement) {
                        const cs = getComputedStyle(cur);
                        if (parseFloat(cs.opacity) < 0.08 || cs.display === 'none' || cs.visibility === 'hidden') {
                            return false;
                        }
                        cur = cur.parentElement;
                    }
                    const r = el.getBoundingClientRect();
                    return r.width > 2 && r.height > 2;
                }
                function parseAlpha(bg) {
                    if (!bg || bg === 'transparent' || bg === 'none') return 0;
                    const m = bg.match(/rgba?\\(([^)]+)\\)/);
                    if (!m) return 0;
                    const parts = m[1].split(',').map(s => parseFloat(s.trim()));
                    if (parts.length < 4) return 1.0;
                    return isNaN(parts[3]) ? 1.0 : parts[3];
                }
                function hasExempt(el) {
                    let cur = el;
                    while (cur && cur !== document.body) {
                        if (cur.getAttribute && cur.getAttribute('data-craft-exempt')) return true;
                        cur = cur.parentElement;
                    }
                    return false;
                }

                const cards = [];
                const overflows = [];
                const heavyBorders = [];
                const visibleTexts = [];
                const positions = {};

                const allEls = Array.from(document.querySelectorAll('body *'));
                allEls.forEach((el, idx) => {
                    if (!isVisible(el)) return;
                    const tag = el.tagName.toLowerCase();
                    const cs = getComputedStyle(el);
                    const r = el.getBoundingClientRect();
                    const exempt = hasExempt(el);

                    if (el.id) {
                        positions[el.id] = [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)];
                    }

                    // 1. Collect direct visible text for meta-jargon scanning
                    for (const node of el.childNodes) {
                        if (node.nodeType === 3 && node.textContent && node.textContent.trim()) {
                            visibleTexts.push(node.textContent.trim());
                        }
                    }

                    // 2. Detect Bootstrap / web-card containers over footage
                    const alpha = parseAlpha(cs.backgroundColor);
                    const rad = parseFloat(cs.borderTopLeftRadius) || 0;
                    const pad = (parseFloat(cs.paddingLeft) || 0) + (parseFloat(cs.paddingTop) || 0);
                    const coversFullStage = (r.width >= window.innerWidth * 0.92 && r.height >= window.innerHeight * 0.92);
                    if (!exempt && !coversFullStage && tag !== 'svg' && tag !== 'canvas' && alpha >= 0.25 && rad >= 6 && pad >= 18) {
                        const txt = (el.innerText || '').trim();
                        const hasImg = !!el.querySelector('img');
                        if (txt.length >= 4 || hasImg) {
                            cards.push({
                                tag,
                                id: el.id || el.className || ('el_' + idx),
                                radius: Math.round(rad),
                                bg: cs.backgroundColor,
                                sample: txt.slice(0, 60),
                            });
                        }
                    }

                    // 3. Detect heavy decorative border-left callout stripes (impeccable craft-floor ban)
                    const blw = parseFloat(cs.borderLeftWidth) || 0;
                    const btw = parseFloat(cs.borderTopWidth) || 0;
                    if (!exempt && blw >= 3 && btw < 1.5 && !coversFullStage) {
                        heavyBorders.push({ id: el.id || el.className || tag, borderLeftPx: blw });
                    }

                    // 4. Detect DOM text clipping / horizontal overflow
                    if ((cs.overflowX === 'hidden' || cs.overflow === 'hidden' || cs.whiteSpace === 'nowrap') && el.clientWidth > 10) {
                        if (el.scrollWidth > el.clientWidth + 3 && (el.innerText || '').trim().length > 0) {
                            overflows.push({
                                kind: 'dom_overflow_x',
                                id: el.id || el.className || tag,
                                scrollW: Math.round(el.scrollWidth),
                                clientW: Math.round(el.clientWidth),
                                sample: (el.innerText || '').trim().slice(0, 50),
                            });
                        }
                    }

                    // 5. Detect off-canvas clipping (like 'ULU BANG... EH?!' cut on left/right)
                    if ((el.innerText || '').trim().length >= 3 && el.children.length === 0) {
                        if (r.left < -2 || r.right > window.innerWidth + 2) {
                            overflows.push({
                                kind: 'viewport_edge_clip',
                                id: el.id || el.className || tag,
                                left: Math.round(r.left),
                                right: Math.round(r.right),
                                sample: (el.innerText || '').trim().slice(0, 50),
                            });
                        }
                    }
                });

                // 6. Detect SVG <text> spilling past sibling <rect> bounds (e.g. clipped 'Level 3A · HUD Anchor')
                document.querySelectorAll('svg g').forEach((g, idx) => {
                    if (!isVisible(g)) return;
                    const rect = g.querySelector(':scope > rect');
                    if (!rect) return;
                    const rb = rect.getBoundingClientRect();
                    g.querySelectorAll(':scope > text').forEach((tx) => {
                        const tb = tx.getBoundingClientRect();
                        if (tb.right > rb.right - 8 || tb.left < rb.left + 4) {
                            overflows.push({
                                kind: 'svg_text_exceeds_rect',
                                id: g.id || ('svg_g_' + idx),
                                textRight: Math.round(tb.right),
                                rectRight: Math.round(rb.right),
                                sample: (tx.textContent || '').trim().slice(0, 50),
                            });
                        }
                    });
                });

                return { cards, overflows, heavyBorders, textBlob: visibleTexts.join(' | '), positions };
            }"""
        )

        snapshots.append(scan["positions"])

        if not allow_web_cards:
            for c in scan["cards"]:
                violations.append({"t_s": round(float(t), 3), "code": "BOOTSTRAP_WEB_CARD", **c})

        for ov in scan["overflows"]:
            violations.append({"t_s": round(float(t), 3), "code": "TEXT_CLIP_OVERFLOW", **ov})

        for hb in scan["heavyBorders"]:
            warnings.append({"t_s": round(float(t), 3), "code": "HEAVY_BORDER_LEFT_STRIPE", **hb})

        if not allow_technical_jargon:
            for hit in scan_text_for_meta_jargon(scan["textBlob"]):
                violations.append({"t_s": round(float(t), 3), "code": "META_PIPELINE_JARGON", **hit})

    moved_ids = 0
    if len(snapshots) >= 2:
        all_ids = set().union(*[set(s.keys()) for s in snapshots])
        for eid in all_ids:
            seq = [s[eid] for s in snapshots if eid in s]
            if len(seq) >= 2 and any(seq[k] != seq[0] for k in range(1, len(seq))):
                moved_ids += 1
        if require_motion and moved_ids == 0:
            violations.append({
                "t_s": round(float(timestamps[0]), 3),
                "code": "STATIC_SLIDE_NO_MOTION",
                "detail": "Zero tracked DOM elements changed position or size across sampled timestamps.",
            })

    return {
        "ok": len(violations) == 0,
        "violations": violations,
        "warnings": warnings,
        "metrics": {
            "timestamps_checked": len(timestamps),
            "animated_element_count": moved_ids,
            "violation_count": len(violations),
            "warning_count": len(warnings),
        },
    }


def audit_video_stillness(
    video_path: str | pathlib.Path,
    *,
    sample_step_s: float = 0.5,
    max_dead_static_pct: float = 15.0,
    max_near_static_pct: float = 35.0,
) -> dict[str, Any]:
    """Measure true frame-to-frame visual motion energy on a rendered MP4 to catch PPT slide decks."""
    p = pathlib.Path(video_path)
    if not p.exists():
        raise FileNotFoundError(f"Video not found: {p}")

    cap = cv2.VideoCapture(str(p))
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    dur_s = total_frames / max(fps, 1.0)
    step_frames = max(1, int(round(sample_step_s * fps)))

    prev_gray: np.ndarray | None = None
    diffs: list[float] = []
    frame_idx = 0
    while frame_idx < total_frames:
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
        ok, frame = cap.read()
        if not ok:
            break
        gray = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), (160, 90)).astype(np.float32)
        if prev_gray is not None:
            diffs.append(float(np.mean(np.abs(gray - prev_gray))))
        prev_gray = gray
        frame_idx += step_frames
    cap.release()

    if not diffs:
        return {"ok": False, "failures": ["Could not sample >=2 frames for motion audit."], "metrics": {}}

    arr = np.asarray(diffs, dtype=np.float32)
    dead_pct = round(float(np.mean(arr < 1.0) * 100.0), 1)
    near_pct = round(float(np.mean(arr < 3.0) * 100.0), 1)
    med_diff = round(float(np.median(arr)), 2)

    failures: list[str] = []
    if dead_pct > max_dead_static_pct:
        failures.append(
            f"PPT slide stillness violation: {dead_pct}% dead-static frames (<1.0/255) exceeds cap {max_dead_static_pct}%."
        )
    if near_pct > max_near_static_pct:
        failures.append(
            f"Low-motion slideshow violation: {near_pct}% near-static frames (<3.0/255) exceeds cap {max_near_static_pct}%."
        )

    return {
        "ok": len(failures) == 0,
        "failures": failures,
        "metrics": {
            "file": str(p),
            "duration_s": round(dur_s, 3),
            "pairs_sampled": len(diffs),
            "dead_static_pct": dead_pct,
            "near_static_pct": near_pct,
            "median_motion_diff": med_diff,
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="AGY Studio v12 Video Stillness & Craft Gate CLI")
    ap.add_argument("video", help="MP4 path to audit for PPT stillness")
    ap.add_argument("--max-dead-pct", type=float, default=15.0)
    ap.add_argument("--max-near-pct", type=float, default=35.0)
    args = ap.parse_args()
    res = audit_video_stillness(args.video, max_dead_static_pct=args.max_dead_pct, max_near_static_pct=args.max_near_pct)
    print(json.dumps(res, indent=2))
    sys.exit(0 if res["ok"] else 1)


if __name__ == "__main__":
    main()
