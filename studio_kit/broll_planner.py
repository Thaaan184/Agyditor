"""Structured B-Roll Spotting Plan, Anti-Overuse Gate & User Confirmation Pipeline (Studio v10).

Implements a pre-edit B-roll workflow inspired by StudioBinder AV Spotting,
Frame.io Insider visual storytelling discipline, and Walter Murch's Rule of Six:
1. Canonical 7 B-Roll categories with hold durations and editorial roles.
2. Strict sourcing hierarchy:
   user_raw_footage -> local_diagram_ui -> free_stock_fetcher -> veo_frame_filler_last_resort.
3. Anti-overuse auditing: genre ratio caps, >=1.5s hold (anti-strobe), consecutive B-roll
   streak checks (return to speaker anchor), type diversity, and Mute-Watch visual story arc.
4. Mandatory pre-edit confirmation gate (`requires_user_approval=True`) with ready per-slot
   `option_2_alternative` fallback before cutting or downloading assets.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
from typing import Any

STUDIO_DIR = pathlib.Path(__file__).resolve().parent
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

import beat_sheet  # noqa: E402

BROLL_TYPES: dict[str, dict[str, Any]] = {
    "establishing": {
        "role": "Orient viewer to place, workshop, or chapter shift.",
        "typical_hold_s": [2.0, 6.0],
    },
    "ambient_atmospheric": {
        "role": "Mood setter and rhythmic pacing breather between dense points.",
        "typical_hold_s": [2.0, 8.0],
    },
    "cutaway": {
        "role": "Related scene element adding context or compressing time without jump-cut band-aids.",
        "typical_hold_s": [1.5, 4.5],
    },
    "insert_macro": {
        "role": "Tight close-up of hands, tools, texture, or physical object proving a claim.",
        "typical_hold_s": [1.5, 4.0],
    },
    "process_action": {
        "role": "Step-by-step physical execution demonstrating narration in motion.",
        "typical_hold_s": [2.0, 6.0],
    },
    "reaction_breather": {
        "role": "Human reaction or listener moment grounding emotional beats.",
        "typical_hold_s": [1.5, 4.0],
    },
    "archival_graphic_match": {
        "role": "Evidence document, UI screen, tactile diagram, stock asset, or action-match bridge.",
        "typical_hold_s": [1.8, 5.0],
    },
}

SOURCE_PRIORITY_ORDER: list[str] = [
    "user_raw_footage",
    "local_diagram_ui",
    "free_stock_fetcher",
    "veo_frame_filler_last_resort",
]

VALID_AUDIO_BRIDGES = {"j_cut", "l_cut", "hard_beat", "room_tone_bed"}

GENRE_BROLL_RATIOS: dict[str, tuple[float, float]] = {
    "talking-head-reel": (0.20, 0.40),
    "creator-editorial": (0.30, 0.55),
    "narrative-film": (0.35, 0.65),
    "cinematic-doc": (0.45, 0.80),
    "cinematic-essay": (0.45, 0.80),
    "podcast-collage-short": (0.15, 0.35),
    "promo-editorial": (0.40, 0.75),
    "mograph-pro": (0.40, 0.75),
    "gaming-montage": (0.10, 0.40),
    "gaming-comedic": (0.10, 0.40),
    "kinetic-reel-typography": (0.20, 0.50),
}


def audit_broll_plan(plan: dict[str, Any]) -> dict[str, Any]:
    """Validate B-roll spotting rows, anti-overuse heuristics, and mandatory pre-edit confirmation gate."""
    errors: list[str] = []
    warnings: list[str] = []
    warning_codes: list[str] = []

    def _warn(code: str, msg: str) -> None:
        if code not in warning_codes:
            warning_codes.append(code)
        warnings.append(msg)

    title = str(plan.get("title", "")).strip()
    if not title:
        errors.append("Missing top-level 'title' in B-roll plan.")
    beat_sheet._check_clean_copy(title, "title", errors, warnings)

    profile = str(plan.get("profile", "creator-editorial")).strip()
    if profile not in GENRE_BROLL_RATIOS and profile not in beat_sheet.VALID_PROFILES:
        errors.append(f"Invalid profile '{profile}' in B-roll plan.")

    total_dur = float(plan.get("total_video_duration_s", 0.0) or 0.0)
    if total_dur <= 0.0:
        errors.append("'total_video_duration_s' must be > 0.")

    mute_arc = str(plan.get("mute_watch_story_arc", "")).strip()
    if len(mute_arc) < 12:
        _warn("MISSING_MUTE_WATCH_ARC", "Missing concise 'mute_watch_story_arc' proving the B-roll reads coherently with audio muted.")
    beat_sheet._check_clean_copy(mute_arc, "mute_watch_story_arc", errors, warnings)

    slots = plan.get("slots", [])
    if not isinstance(slots, list):
        errors.append("'slots' must be a list.")
        return {
            "ok": False,
            "ready_for_edit": False,
            "requires_user_confirmation": True,
            "errors": errors,
            "warnings": warnings,
            "warning_codes": warning_codes,
            "metrics": {},
        }

    ordered_slots = sorted(slots, key=lambda s: float(s.get("t_start", 0.0)))
    total_broll_s = 0.0
    static_photo_broll_s = 0.0
    used_types: set[str] = set()
    used_sources: set[str] = set()
    consecutive_streak = 0
    prev_end: float | None = None

    for idx, slot in enumerate(ordered_slots):
        sid = str(slot.get("id", f"slot_{idx + 1}"))
        t0 = float(slot.get("t_start", -1.0))
        t1 = float(slot.get("t_end", -1.0))
        if t0 < 0 or t1 <= t0:
            errors.append(f"Slot '{sid}' has invalid time range [{t0}, {t1}].")
            continue
        dur = t1 - t0
        total_broll_s += dur

        btype = str(slot.get("broll_type", "")).strip()
        if btype not in BROLL_TYPES:
            errors.append(f"Slot '{sid}' has invalid broll_type '{btype}'. Expected one of {sorted(BROLL_TYPES)}.")
        else:
            used_types.add(btype)

        bridge = str(slot.get("audio_bridge", "")).strip()
        if bridge not in VALID_AUDIO_BRIDGES:
            errors.append(f"Slot '{sid}' has invalid audio_bridge '{bridge}'. Expected one of {sorted(VALID_AUDIO_BRIDGES)}.")

        tier = str(slot.get("source_tier", "")).strip()
        if tier not in SOURCE_PRIORITY_ORDER:
            errors.append(f"Slot '{sid}' has invalid source_tier '{tier}'. Expected one of {SOURCE_PRIORITY_ORDER}.")
        else:
            used_sources.add(tier)
            if tier == "veo_frame_filler_last_resort" and len(str(slot.get("veo_anchor_note", "")).strip()) < 8:
                errors.append(
                    f"Slot '{sid}' uses 'veo_frame_filler_last_resort' without concrete 'veo_anchor_note' proving same-subject/space anchor."
                )
            if tier == "free_stock_fetcher":
                if btype == "reaction_breather" or bool(slot.get("is_meme_reaction", False)):
                    errors.append(
                        f"GENERIC_STOCK_AS_MEME on '{sid}': never fetch generic Openverse/Wikimedia stock portraits as comedic memes. Use user_raw_footage snap-zoom/freeze-frame or approved local alpha cutout."
                    )
                media_kind = str(slot.get("media_kind", "")).strip().lower()
                if media_kind == "static_photo":
                    static_photo_broll_s += dur
                    if dur > 4.0 and profile not in ("podcast-collage-short", "cinematic-doc"):
                        errors.append(
                            f"STATIC_PHOTO_BROLL_OVERUSE on '{sid}': static stock photo holds {dur:.1f}s (> 4.0s cap). Use real motion video clips or shorten to <=4s."
                        )
                match_link = str(slot.get("scene_match_link", "")).strip()
                if len(match_link) < 8:
                    _warn(
                        "MISSING_SCENE_MATCH_LINK",
                        f"Slot '{sid}' uses free_stock_fetcher without concrete 'scene_match_link' tying color/motion/subject to adjacent A-roll.",
                    )

        for field in ("a_roll_line", "visual_description"):
            beat_sheet._check_clean_copy(str(slot.get(field, "")), f"{sid}.{field}", errors, warnings)

        purpose = str(slot.get("narrative_purpose", "")).strip()
        if len(purpose) < 12:
            errors.append(f"Slot '{sid}' missing concrete 'narrative_purpose' (>= 12 chars).")
        beat_sheet._check_clean_copy(purpose, f"{sid}.narrative_purpose", errors, warnings)

        opt2 = str(slot.get("option_2_alternative", "")).strip()
        if not opt2:
            _warn("MISSING_OPTION_2", f"Slot '{sid}' should include 'option_2_alternative' for quick post-review fallback.")
        else:
            beat_sheet._check_clean_copy(opt2, f"{sid}.option_2_alternative", errors, warnings)

        if dur < 1.5 and not bool(slot.get("intentional_montage", False)):
            _warn(
                "STROBE_TOO_SHORT",
                f"Slot '{sid}' duration {dur:.2f}s < 1.50s (strobe risk); lengthen hold or mark intentional_montage.",
            )
        if dur > 8.0 and btype not in ("establishing", "ambient_atmospheric"):
            _warn(
                "OVERLONG_BROLL",
                f"Slot '{sid}' ({btype}) holds for {dur:.2f}s > 8.0s; trim or return to A-roll speaker anchor.",
            )

        if prev_end is not None and (t0 - prev_end) <= 0.35:
            consecutive_streak += 1
        else:
            consecutive_streak = 1
        prev_end = t1
        if consecutive_streak >= 4:
            _warn(
                "CONSECUTIVE_BROLL_OVERUSE",
                f"Consecutive B-roll streak ({consecutive_streak} slots through '{sid}'): return to A-roll anchor on an emotional beat.",
            )

    if len(ordered_slots) >= 4 and len(used_types) <= 1:
        _warn(
            "SINGLE_BROLL_TYPE_MONOTONY",
            f"All {len(ordered_slots)} B-roll slots share a single broll_type; mix 2-4 types (macro, process, reaction, atmospheric).",
        )

    broll_ratio = round(total_broll_s / max(1e-6, total_dur), 3)
    static_photo_ratio = round(static_photo_broll_s / max(1e-6, total_dur), 3)
    if static_photo_ratio > 0.10 and profile not in ("podcast-collage-short", "cinematic-doc"):
        errors.append(
            f"STATIC_PHOTO_BROLL_OVERUSE: static stock photos occupy {static_photo_ratio:.1%} (> 10% cap). Zero B-roll is better than padded Ken Burns JPEGs."
        )
    min_ratio, max_ratio = GENRE_BROLL_RATIOS.get(profile, (0.20, 0.60))
    no_ext_ok = bool(plan.get("no_external_stock_preferred", False)) or profile in ("gaming-montage", "gaming-comedic")
    if broll_ratio > max_ratio:
        _warn(
            "BROLL_RATIO_OVERUSE",
            f"B-roll ratio {broll_ratio:.1%} exceeds '{profile}' ceiling {max_ratio:.0%}; protect A-roll human anchor.",
        )
    elif len(ordered_slots) > 0 and broll_ratio < min_ratio and not no_ext_ok:
        _warn(
            "BROLL_RATIO_SPARSE",
            f"B-roll ratio {broll_ratio:.1%} is below '{profile}' floor {min_ratio:.0%}; only add B-roll if genuinely relevant (never pad with generic stock).",
        )

    gate = plan.get("approval_gate") or {}
    approved = bool(gate.get("approved_by_user", False))
    ready_for_edit = (len(errors) == 0) and approved

    return {
        "ok": len(errors) == 0,
        "ready_for_edit": ready_for_edit,
        "requires_user_confirmation": not approved,
        "errors": errors,
        "warnings": warnings,
        "warning_codes": warning_codes,
        "metrics": {
            "slot_count": len(ordered_slots),
            "total_broll_s": round(total_broll_s, 3),
            "total_video_duration_s": round(total_dur, 3),
            "broll_ratio": broll_ratio,
            "target_ratio_range": [min_ratio, max_ratio],
            "unique_broll_types": sorted(used_types),
            "source_tiers_used": sorted(used_sources),
        },
    }


def render_spotting_markdown(plan: dict[str, Any]) -> str:
    """Render a Two-Column AV Spotting Table + Anti-Overuse summary for user sign-off."""
    audit = audit_broll_plan(plan)
    metrics = audit["metrics"]
    gate = plan.get("approval_gate") or {}
    lines = [
        f"# Two-Column AV B-Roll Spotting Plan: {plan.get('title', 'Untitled')}",
        "",
        f"- **Profile:** `{plan.get('profile', 'creator-editorial')}` | **Target Ratio:** `{metrics.get('target_ratio_range', [0, 1])[0]:.0%}` to `{metrics.get('target_ratio_range', [0, 1])[1]:.0%}`",
        f"- **Planned B-Roll:** `{metrics.get('total_broll_s', 0)}s` / `{metrics.get('total_video_duration_s', 0)}s` (`{metrics.get('broll_ratio', 0):.1%}`)",
        f"- **Confirmation Status:** `{'APPROVED' if not audit['requires_user_confirmation'] else 'PENDING_USER_CONFIRMATION'}`",
        f"- **Mute-Watch Story Arc:** {plan.get('mute_watch_story_arc', '-')}",
        "",
        "## Priority Source Order",
        "1. `user_raw_footage` (local footage supplied by user)",
        "2. `local_diagram_ui` (cutting mat, UI demo, rotoscope/NLE proof)",
        "3. `free_stock_fetcher` (`studio_kit/stock_fetcher.py` attributed CC/free media)",
        "4. `veo_frame_filler_last_resort` (micro frame-filler only, requires physical anchor + Flow credit ACC)",
        "",
        "| ID | Time | Audio / A-Roll | B-Roll Type & Visual | Narrative Purpose & Bridge | Source Tier | Opsi 2 Alternative |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for idx, s in enumerate(plan.get("slots", []), 1):
        sid = s.get("id", f"slot_{idx}")
        t_span = f"{float(s.get('t_start', 0)):.2f}s to {float(s.get('t_end', 0)):.2f}s"
        aroll = str(s.get("a_roll_line", "")).replace("|", "/")
        vis = f"`{s.get('broll_type', '')}`: {str(s.get('visual_description', '')).replace('|', '/')}"
        purp = f"{str(s.get('narrative_purpose', '')).replace('|', '/')} (`{s.get('audio_bridge', '')}`)"
        tier = f"`{s.get('source_tier', '')}`"
        if s.get("active_choice") == "option_2":
            tier += " [ACTIVE: OPSI 2]"
        opt2 = str(s.get("option_2_alternative", "-")).replace("|", "/")
        lines.append(f"| {sid} | {t_span} | {aroll} | {vis} | {purp} | {tier} | {opt2} |")

    if audit["warnings"]:
        lines.extend(["", "## Anti-Overuse Soft Warnings"])
        for w in audit["warnings"]:
            lines.append(f"- {w}")

    if gate.get("reviewer_note"):
        lines.extend(["", f"**Reviewer Note:** {gate['reviewer_note']}"])

    return "\n".join(lines) + "\n"


def build_broll_spotting_plan(
    title: str,
    profile: str,
    total_video_duration_s: float,
    slots: list[dict[str, Any]],
    *,
    mute_watch_story_arc: str = "",
    out_dir: str | pathlib.Path | None = None,
) -> dict[str, Any]:
    """Assemble an approval-gated B-Roll Spotting Plan and optionally write JSON + Markdown artifacts."""
    enriched_slots: list[dict[str, Any]] = []
    for idx, slot in enumerate(slots):
        item = dict(slot)
        item.setdefault("id", f"slot_{idx + 1}")
        tier = str(item.get("source_tier", "user_raw_footage"))
        item["source_priority_rank"] = (
            SOURCE_PRIORITY_ORDER.index(tier) + 1 if tier in SOURCE_PRIORITY_ORDER else len(SOURCE_PRIORITY_ORDER) + 1
        )
        item.setdefault("active_choice", "primary")
        enriched_slots.append(item)

    plan: dict[str, Any] = {
        "title": title,
        "profile": profile,
        "total_video_duration_s": float(total_video_duration_s),
        "mute_watch_story_arc": mute_watch_story_arc,
        "source_priority_order": list(SOURCE_PRIORITY_ORDER),
        "slots": enriched_slots,
        "approval_gate": {
            "requires_user_approval": True,
            "approved_by_user": False,
            "approved_slots": [],
            "option_2_swapped_slots": [],
            "reviewer_note": "",
        },
    }
    audit = audit_broll_plan(plan)

    result: dict[str, Any] = {"plan": plan, "audit": audit}
    if out_dir is not None:
        odir = pathlib.Path(out_dir)
        odir.mkdir(parents=True, exist_ok=True)
        json_p = odir / "broll_spotting_plan.json"
        md_p = odir / "broll_spotting_plan.md"
        json_p.write_text(json.dumps(plan, indent=2), encoding="utf-8")
        md_p.write_text(render_spotting_markdown(plan), encoding="utf-8")
        result["plan_json_path"] = str(json_p.resolve())
        result["plan_md_path"] = str(md_p.resolve())
    return result


def approve_broll_plan(
    plan_path: str | pathlib.Path,
    *,
    approved_slots: list[str] | None = None,
    use_option_2_slots: list[str] | None = None,
    reviewer_note: str = "",
) -> dict[str, Any]:
    """Record explicit user ACC (and optional Opsi 2 swaps) on an existing B-roll spotting plan."""
    p = pathlib.Path(plan_path)
    plan = json.loads(p.read_text(encoding="utf-8"))
    swapped = set(use_option_2_slots or [])
    kept_ids: list[str] = []

    for slot in plan.get("slots", []):
        sid = str(slot.get("id", ""))
        if sid in swapped:
            slot["active_choice"] = "option_2"
            if slot.get("option_2_alternative"):
                slot["selected_visual"] = slot["option_2_alternative"]
        else:
            slot["active_choice"] = "primary"
            slot["selected_visual"] = slot.get("visual_description", "")
        if approved_slots is None or sid in approved_slots:
            kept_ids.append(sid)

    plan["approval_gate"] = {
        "requires_user_approval": True,
        "approved_by_user": True,
        "approved_slots": kept_ids,
        "option_2_swapped_slots": sorted(swapped),
        "reviewer_note": reviewer_note,
    }
    p.write_text(json.dumps(plan, indent=2), encoding="utf-8")
    md_p = p.with_name("broll_spotting_plan.md")
    md_p.write_text(render_spotting_markdown(plan), encoding="utf-8")

    audit = audit_broll_plan(plan)
    return {
        "plan_json_path": str(p.resolve()),
        "plan_md_path": str(md_p.resolve()),
        "plan": plan,
        "audit": audit,
    }


def _main() -> None:
    parser = argparse.ArgumentParser(description="AGY Studio B-Roll Spotting Plan & Anti-Overuse Gate")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_audit = sub.add_parser("audit", help="Audit a broll_spotting_plan.json file")
    p_audit.add_argument("plan_json")

    p_md = sub.add_parser("render-md", help="Render Two-Column AV Markdown table from JSON plan")
    p_md.add_argument("plan_json")
    p_md.add_argument("--out", default=None)

    p_app = sub.add_parser("approve", help="Approve a B-roll spotting plan with optional Opsi 2 slot swaps")
    p_app.add_argument("plan_json")
    p_app.add_argument("--use-option-2", default="", help="Comma-separated slot IDs to switch to Opsi 2")
    p_app.add_argument("--note", default="")

    args = parser.parse_args()
    if args.cmd == "audit":
        data = json.loads(pathlib.Path(args.plan_json).read_text(encoding="utf-8"))
        res = audit_broll_plan(data)
        print(json.dumps(res, indent=2))
        sys.exit(0 if res["ok"] else 1)
    elif args.cmd == "render-md":
        data = json.loads(pathlib.Path(args.plan_json).read_text(encoding="utf-8"))
        md = render_spotting_markdown(data)
        if args.out:
            pathlib.Path(args.out).write_text(md, encoding="utf-8")
        else:
            print(md)
    else:
        swaps = [s.strip() for s in args.use_option_2.split(",") if s.strip()]
        res = approve_broll_plan(args.plan_json, use_option_2_slots=swaps, reviewer_note=args.note)
        print(json.dumps(res["audit"], indent=2))


if __name__ == "__main__":
    _main()
