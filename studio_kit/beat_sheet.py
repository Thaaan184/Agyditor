"""Story-Causal & Zero-Waste Beat-Sheet Pre-Render Contract (v2).

Enforces narrative causality and antislop rules BEFORE any heavy render:
1. Concrete `visual_subject` per beat (bans generic dark-tech 3D blobs/neon grids without real subject).
2. Explicit one-line `narrative_purpose` and `broll_justification` for every cutaway/B-roll.
3. Spoken/on-screen copy checked against antislop-copywriting rules (zero em/en dashes or AI buzzwords).
4. Causal audio linking: every sound_cues item MUST specify `visual_cause` (exact on-screen action
   producing the sound) OR explicit `contrast_rule` (`silent_ab_proof`, `room_tone_bed`,
   `music_dip_transition`, `emotional_realism_contrast`).
5. Asymmetric shot pacing (shot CV >= 0.20 when >= 3 beats) & dynamic contrast pockets (>= 8s).
"""
from __future__ import annotations

import json
import pathlib
import re
from typing import Any

import numpy as np

VALID_PROFILES = {
    "mograph-pro",
    "gaming-montage",
    "gaming-comedic",
    "talking-head-reel",
    "promo-editorial",
    "cinematic-doc",
    "narrative-film",
    "cinematic-essay",
    "podcast-collage-short",
    "creator-editorial",
    "kinetic-reel-typography",
}

VALID_PALETTES = {
    "editorial-clean",
    "kinetic-street",
    "organic-cinema",
    "comedic-dry",
    "gaming-montage",
}

VALID_AUDIT_PROFILES = {
    "narrative_voice_film",
    "mograph_sfx",
    "cinematic_essay",
    "podcast_collage_short",
}

VALID_SHOT_TYPES = {
    "a_roll",
    "b_roll",
    "kinetic_card",
    "tactile_diagram",
    "ui_demo",
    "silence_contrast",
    "visual_proof",
    "collage_card",
    "letterbox_cinema",
    "match_cut_split",
    "freeze_roto",
    "clean_plate_grow",
    "narrative_cluster",
    "camera_2d_typo",
    "explainer_diagram",
    "chapter_slam",
}

VALID_PLATFORMS = {
    "universal_vertical",
    "yt_shorts",
    "tiktok",
    "ig_reels",
    "youtube_16x9",
    "valorant_16x9",
    "apex_16x9",
}

VALID_INFRAME_FX = {
    "snap_zoom_shake",
    "comedic_freeze_bw",
    "triggered_rage",
    "handheld_drift",
}

OPPOSING_MOTION_PAIRS = {
    ("pan_left", "pan_right"),
    ("pan_right", "pan_left"),
    ("push_in", "pull_out"),
    ("pull_out", "push_in"),
    ("tilt_up", "tilt_down"),
    ("tilt_down", "tilt_up"),
}

VALID_CONTRAST_RULES = {
    "silent_ab_proof",
    "room_tone_bed",
    "music_dip_transition",
    "emotional_realism_contrast",
}

VALID_MOTION_INTENSITY = {
    "balanced_5_pattern",
    "hero_hook_only",
    "minimal_no_roto",
}

VALID_PLACEMENT_PATTERNS = {
    "depth_sandwich",
    "negative_space_anchor",
    "face_clearing_split",
    "object_beat_callout",
    "breather_minimal",
}

VALID_NARRATIVE_SOURCES = {
    "video_context",
    "scene_geometry",
    "song_beat_sfx",
    "vocal_emphasis",
    "eye_trace_handoff",
}

BANNED_BUZZWORDS = (
    "revolutionary",
    "seamless",
    "cutting-edge",
    "next-level",
    "ai-powered",
    "game-changer",
    "game changer",
    "elevate",
    "unlock the power",
    "supercharge",
    "effortless",
    "in today's fast-paced",
    "let's dive in",
)

BANNED_ABSTRACT_SLOP = (
    "wireframe prism",
    "amber prism",
    "octahedron",
    "floating cube",
    "neon orb",
    "glowing sphere",
    "cyberpunk grid",
    "abstract polygon",
    "orbiting boxes",
    "floating slabs",
    "empty torus",
    "untextured boxes",
    "3d rectangles",
    "bootstrap card",
    "web card",
)

NON_FOOTAGE_SHOT_TYPES = {
    "kinetic_card",
    "tactile_diagram",
    "ui_demo",
    "explainer_diagram",
    "chapter_slam",
}

MAX_NON_FOOTAGE_RATIO_BY_PROFILE: dict[str, float] = {
    "gaming-montage": 0.15,
    "gaming-comedic": 0.18,
    "cinematic-essay": 0.15,
    "cinematic-doc": 0.22,
    "kinetic-reel-typography": 0.25,
    "podcast-collage-short": 0.45,
    "narrative-film": 0.32,
    "creator-editorial": 0.32,
    "talking-head-reel": 0.25,
    "promo-editorial": 0.45,
    "mograph-pro": 0.85,
}

VALID_TRANSITION_ENGINES = {
    "hard_cut",
    "slide_ramp",
    "occlusion_wipe",
    "cutout_slide",
    "popup_overshoot",
    "flash_cutout",
    "whip_blur",
    "angled_mask",
    "barrel_roll",
    "depth_sandwich",
    "luma_wipe",
    "veo_micro_filler",
    "dissolve",
}

META_JARGON_REGEXES: tuple[tuple[str, str], ...] = (
    ("python_script", r"\b[a-z0-9_]+\.py\b"),
    ("json_file", r"\b[a-z0-9_]+\.json\b"),
    ("template_placeholder", r"\{\{[^}]+\}\}"),
    ("debug_audio_tag", r"\b(?:SILENCE\s+POCKET|MEME\s+STING|LUFS|dBFS|LRA\s+\d|SAFE\s+ZONE\s+AUDIT)\b"),
    ("internal_engine_name", r"\b(?:SAM\s*2\.1|RVM\s+MobileNet|PYRLK|TAKES\s+DOM|VEO\s*3\.1|Three\.js|GSAP\s+DrawSVG|WeftCut\s+Motif)\b"),
)

FORBIDDEN_DASHES = ("\u2014", "\u2013")


def _check_meta_jargon(text: str, field_name: str, errors: list[str]) -> None:
    if not text:
        return
    for kind, pat in META_JARGON_REGEXES:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            errors.append(
                f"Anti-PPT meta-jargon gate failed in {field_name}: internal studio term '{m.group(0)}' ({kind}) leaked into viewer-facing copy. Show the craft visually instead, or set allow_technical_jargon=true for an explicit software tutorial."
            )


def _check_clean_copy(text: str, field_name: str, errors: list[str], warnings: list[str] | None = None) -> None:
    if not text:
        return
    for dash in FORBIDDEN_DASHES:
        if dash in text:
            errors.append(f"antislop R-02 violation in {field_name}: contains forbidden unicode dash ({repr(dash)})")
    lower = text.lower()
    for word in BANNED_BUZZWORDS:
        if re.search(rf"\b{re.escape(word)}\b", lower):
            errors.append(f"antislop R-16 violation in {field_name}: contains banned buzzword '{word}'")
    if warnings is not None:
        if re.search(r"\bnot just\b.{2,45}\bit'?s\b", lower) or re.search(r"\bbukan (hanya|sekadar)\b.{2,45}\bmelainkan\b", lower):
            warnings.append(f"antislop-copywriting warning in {field_name}: negative parallelism cliche detected.")


def validate_beat_sheet(
    sheet: dict[str, Any],
    *,
    strict_cv: bool = True,
    require_silence_over_s: float = 8.0,
    validate_paths: bool = False,
) -> dict[str, Any]:
    """Validate story causality, visual subject concreteness, and SFX motivation."""
    errors: list[str] = []
    warnings: list[str] = []

    title = str(sheet.get("title", "")).strip()
    if not title:
        errors.append("Missing top-level 'title'.")
    _check_clean_copy(title, "title", errors)

    profile = sheet.get("profile")
    if profile not in VALID_PROFILES:
        errors.append(f"Invalid 'profile' ({profile}); expected one of {sorted(VALID_PROFILES)}.")

    palette = sheet.get("sound_palette")
    if palette not in VALID_PALETTES:
        errors.append(f"Invalid 'sound_palette' ({palette}); expected one of {sorted(VALID_PALETTES)}.")

    audit_profile = sheet.get("audio_audit_profile", "narrative_voice_film")
    if audit_profile not in VALID_AUDIT_PROFILES:
        errors.append(f"Invalid 'audio_audit_profile' ({audit_profile}); expected {sorted(VALID_AUDIT_PROFILES)}.")

    beats = sheet.get("beats", [])
    if not isinstance(beats, list) or not beats:
        errors.append("'beats' must be a non-empty list.")
        return {"ok": False, "errors": errors, "warnings": warnings, "metrics": {}}

    durations: list[float] = []
    prev_end = -1.0
    for idx, beat in enumerate(beats):
        bid = str(beat.get("id", f"beat_{idx}"))
        t0 = float(beat.get("t_start", -1))
        t1 = float(beat.get("t_end", -1))
        if t0 < 0 or t1 <= t0:
            errors.append(f"Beat '{bid}' has invalid time span [{t0}, {t1}].")
        if idx > 0 and t0 < prev_end - 0.05:
            warnings.append(f"Beat '{bid}' overlaps prior beat end by {prev_end - t0:.2f}s.")
        prev_end = max(prev_end, t1)
        durations.append(max(0.0, t1 - t0))

        stype = beat.get("shot_type")
        if stype not in VALID_SHOT_TYPES:
            errors.append(f"Beat '{bid}' invalid shot_type '{stype}'.")

        visual_subj = str(beat.get("visual_subject", "")).strip()
        if len(visual_subj) < 8:
            errors.append(
                f"Story causality gate failed on '{bid}': missing concrete 'visual_subject' (footage clip, UI screen, or physical object)."
            )
        else:
            low_sub = visual_subj.lower()
            for slop_term in BANNED_ABSTRACT_SLOP:
                if slop_term in low_sub:
                    errors.append(
                        f"antislop R-22 violation on '{bid}': abstract placeholder visual '{slop_term}' without concrete story subject."
                    )

        purpose = str(beat.get("narrative_purpose", "")).strip()
        if len(purpose) < 12:
            errors.append(f"Zero-waste gate failed on '{bid}': 'narrative_purpose' too vague or missing.")
        _check_clean_copy(purpose, f"{bid}.narrative_purpose", errors)

        if stype == "b_roll":
            just = str(beat.get("broll_justification", "")).strip()
            if len(just) < 12:
                errors.append(
                    f"Zero-waste B-roll gate failed on '{bid}': b_roll requires 'broll_justification' proving why it isn't filler."
                )
            _check_clean_copy(just, f"{bid}.broll_justification", errors)

        on_screen = beat.get("on_screen_copy", "")
        allow_jargon = bool(sheet.get("allow_technical_jargon", False))
        if isinstance(on_screen, list):
            for ci, line in enumerate(on_screen):
                _check_clean_copy(str(line), f"{bid}.on_screen_copy[{ci}]", errors, warnings)
                if not allow_jargon:
                    _check_meta_jargon(str(line), f"{bid}.on_screen_copy[{ci}]", errors)
        else:
            _check_clean_copy(str(on_screen), f"{bid}.on_screen_copy", errors, warnings)
            if not allow_jargon:
                _check_meta_jargon(str(on_screen), f"{bid}.on_screen_copy", errors)

        tr_engine = str(beat.get("transition_engine", "")).strip().lower()
        if tr_engine and tr_engine not in VALID_TRANSITION_ENGINES:
            errors.append(f"Beat '{bid}' has unknown transition_engine '{tr_engine}'; expected one of {sorted(VALID_TRANSITION_ENGINES)}.")
        tr_in_val = str(beat.get("transition_in", "")).strip().lower()
        if tr_in_val not in ("", "hard", "cut", "none") and tr_engine == "hard_cut":
            errors.append(
                f"Transition parity failure on '{bid}': transition_in='{tr_in_val}' cannot declare transition_engine='hard_cut' (implement via studio_kit/transition_engine.py or slide_ramp_engine.py)."
            )

        fx_cfg = beat.get("inframe_fx")
        if fx_cfg:
            fx_kind = str(fx_cfg.get("kind", "") if isinstance(fx_cfg, dict) else fx_cfg).strip().lower()
            if fx_kind not in VALID_INFRAME_FX:
                errors.append(
                    f"Beat '{bid}' has invalid inframe_fx kind '{fx_kind}'; expected one of {sorted(VALID_INFRAME_FX)}."
                )

        audio_intent = beat.get("audio_intent", {})
        if not isinstance(audio_intent, dict) or not str(audio_intent.get("strategy", "")).strip():
            errors.append(f"Beat '{bid}' missing explicit audio_intent.strategy.")

    # Monotony anti-slop guard: reject 4+ consecutive identical shot_type + near-identical duration
    if len(beats) >= 4:
        streak = 1
        for idx in range(1, len(beats)):
            same_type = beats[idx].get("shot_type") == beats[idx - 1].get("shot_type")
            same_dur = abs(durations[idx] - durations[idx - 1]) < 0.08
            streak = streak + 1 if (same_type and same_dur) else 1
            if streak >= 4:
                errors.append(
                    f"Rhythm monotony failure at '{beats[idx].get('id')}': 4+ consecutive identical shot_type & duration beats."
                )
                break

    # Gaku Lange Flow-of-Motion check: warn when opposing motion vectors collide without static_reset palate cleanser
    for idx in range(1, len(beats)):
        mv_prev = str(beats[idx - 1].get("motion_vector", "")).strip()
        mv_curr = str(beats[idx].get("motion_vector", "")).strip()
        if mv_prev and mv_curr and (mv_prev, mv_curr) in OPPOSING_MOTION_PAIRS:
            warnings.append(
                f"Flow-of-Motion clash between '{beats[idx - 1].get('id')}' ({mv_prev}) and '{beats[idx].get('id')}' ({mv_curr}): insert a 'static_reset' palate cleanser or match direction."
            )

    # Herman Huang Transition Restraint check: warn when >55% of beats use flashy non-hard transitions
    if len(beats) >= 5:
        flashy = sum(1 for b in beats if str(b.get("transition_in", "")).strip().lower() not in ("", "hard", "cut", "none"))
        if flashy / len(beats) > 0.55:
            warnings.append(
                f"Transition restraint warning: {flashy}/{len(beats)} beats use stylized transitions (>55%); reserve transitions for earned chapter shifts."
            )

    # Platform target check
    target_plat = sheet.get("target_platform")
    if target_plat and target_plat not in VALID_PLATFORMS:
        errors.append(f"Invalid target_platform '{target_plat}'. Must be one of {sorted(VALID_PLATFORMS)}.")

    # Motion creativity, rotoscope restraint & B-roll discipline (Studio v10)
    motion_intensity = sheet.get("motion_intensity")
    if motion_intensity is not None and motion_intensity not in VALID_MOTION_INTENSITY:
        errors.append(f"Invalid motion_intensity '{motion_intensity}'. Must be one of {sorted(VALID_MOTION_INTENSITY)}.")

    depth_sandwich_count = 0
    unmotivated_roto_count = 0
    placement_used: list[str] = []
    placement_streak = 0
    prev_placement = ""
    broll_beat_count = 0
    broll_streak = 0

    for idx, beat in enumerate(beats):
        bid = str(beat.get("id", f"beat_{idx}"))
        stype = beat.get("shot_type")
        dur = durations[idx]
        pattern = str(beat.get("placement_pattern", "")).strip()
        nsrc = str(beat.get("narrative_source", "")).strip()

        if pattern:
            if pattern not in VALID_PLACEMENT_PATTERNS:
                warnings.append(f"Unknown placement_pattern '{pattern}' on '{bid}'; use one of {sorted(VALID_PLACEMENT_PATTERNS)}.")
            else:
                placement_used.append(pattern)
                placement_streak = placement_streak + 1 if pattern == prev_placement else 1
                prev_placement = pattern
                if placement_streak == 3:
                    warnings.append(
                        f"Placement monotony around '{bid}': 3+ consecutive beats repeat '{pattern}'; rotate patterns or use Opsi 2."
                    )
        else:
            placement_streak = 0
            prev_placement = ""

        if nsrc and nsrc not in VALID_NARRATIVE_SOURCES:
            warnings.append(f"Unknown narrative_source '{nsrc}' on '{bid}'; expected one of {sorted(VALID_NARRATIVE_SOURCES)}.")

        uses_roto = (pattern == "depth_sandwich") or bool(beat.get("uses_rotoscope")) or (stype == "freeze_roto")
        if pattern == "depth_sandwich":
            depth_sandwich_count += 1
        if uses_roto:
            if nsrc not in VALID_NARRATIVE_SOURCES:
                unmotivated_roto_count += 1
                warnings.append(
                    f"Unmotivated rotoscope/cutout on '{bid}': declare narrative_source (video_context, scene_geometry, or song_beat_sfx) or switch to Opsi 2 clean negative-space text."
                )
            if motion_intensity == "minimal_no_roto":
                warnings.append(
                    f"Motion intensity conflict on '{bid}': brief selected minimal_no_roto; remove rotoscope or switch to Opsi 2."
                )

        if stype == "b_roll":
            broll_beat_count += 1
            broll_streak += 1
            if dur < 1.5 and not bool(beat.get("intentional_montage")):
                warnings.append(f"B-roll hold <1.5s on '{bid}' ({dur:.2f}s): risk of visual strobe.")
            if broll_streak == 4:
                warnings.append(
                    f"B-roll streak warning around '{bid}': 4+ consecutive b_roll beats without returning to A-roll anchor."
                )
        else:
            broll_streak = 0

    if sheet.get("broll_confirmation_required") and broll_beat_count > 0 and not sheet.get("broll_plan_approved"):
        errors.append("B-roll confirmation gate: broll_plan_approved must be true before rendering B-roll.")

    # Context-aware Narrative Typography Balance check (RhVB8WPLJAI / BWRdNeNkph4):
    # - Never forces hype highlights on quiet cinematic-essay beats.
    # - Warns if 3+ consecutive text-heavy beats in explanatory/short profiles have zero emphasis/visual mode.
    # - Warns against highlight OVERUSE (>60% of words highlighted in a beat ruins hierarchy!).
    plain_text_streak = 0
    for beat in beats:
        bid = str(beat.get("id", "beat"))
        raw_copy = beat.get("on_screen_copy", "")
        copy_str = " ".join(str(x) for x in raw_copy) if isinstance(raw_copy, list) else str(raw_copy or "")
        words = [w for w in re.split(r"\s+", re.sub(r"<[^>]+>", "", copy_str).strip()) if w]
        emph = beat.get("emphasis_words") or []
        if isinstance(emph, str):
            emph = [emph]
        has_visual_typo = bool(
            emph
            or beat.get("typography_mode")
            or beat.get("shot_type") in ("narrative_cluster", "camera_2d_typo", "explainer_diagram", "chapter_slam", "tactile_diagram", "collage_card")
            or ("<em>" in copy_str or "<span" in copy_str)
        )
        if len(words) >= 5 and len(emph) / len(words) > 0.60:
            warnings.append(
                f"Typography highlight overuse on '{bid}': {len(emph)}/{len(words)} words highlighted (>60%); highlight only 1-2 key anchor words."
            )
        if profile in ("creator-editorial", "podcast-collage-short", "kinetic-reel-typography") and len(words) >= 6 and not has_visual_typo:
            plain_text_streak += 1
            if plain_text_streak == 3:
                warnings.append(
                    f"Flat text warning around '{bid}': 3+ consecutive text-heavy beats lack emphasis_words or visual typography_mode."
                )
        else:
            plain_text_streak = 0

    total_dur = max((float(b.get("t_end", 0)) for b in beats), default=0.0)
    non_footage_dur = sum(
        durations[i] for i, b in enumerate(beats) if str(b.get("shot_type", "")) in NON_FOOTAGE_SHOT_TYPES
    )
    non_footage_ratio = round(non_footage_dur / max(total_dur, 1e-6), 3)
    if not bool(sheet.get("is_explainer_deck", False)) and len(beats) >= 4:
        max_nf = MAX_NON_FOOTAGE_RATIO_BY_PROFILE.get(str(profile), 0.32)
        if non_footage_ratio > max_nf:
            errors.append(
                f"Anti-PPT slide ratio violation: non-footage card/diagram beats occupy {non_footage_ratio:.1%} ({non_footage_dur:.1f}s/{total_dur:.1f}s) > cap {max_nf:.0%} for profile '{profile}'. Replace static HTML slides with real footage + depth-sandwich/mask transitions."
            )

    max_depth_allowed = 1 if motion_intensity == "hero_hook_only" else max(2, int(round(2.0 * max(total_dur, 1.0) / 30.0)))
    if depth_sandwich_count > max_depth_allowed:
        warnings.append(
            f"Depth-sandwich overuse: {depth_sandwich_count} beats exceed limit {max_depth_allowed}; rotate to negative_space_anchor, face_clearing_split, or breather_minimal (Opsi 2)."
        )
    shot_cv = float(np.std(durations) / max(np.mean(durations), 1e-6)) if len(durations) >= 3 else 0.0
    if len(durations) >= 3 and shot_cv < 0.20:
        msg = f"Rhythm check failed: shot length CV is {shot_cv:.2f} (< 0.20 implies uniform PPT cadence)."
        if strict_cv:
            errors.append(msg)
        else:
            warnings.append(msg)

    pockets = sheet.get("silence_pockets", [])
    has_silence_beat = any(b.get("shot_type") == "silence_contrast" for b in beats)
    valid_pockets = [p for p in pockets if float(p.get("t1", 0)) - float(p.get("t0", 0)) >= 0.22]
    if total_dur >= require_silence_over_s and not (valid_pockets or has_silence_beat):
        errors.append(
            f"Dynamic contrast gate failed: timeline is {total_dur:.1f}s (>= {require_silence_over_s}s) without any silence_pockets (>= 0.22s) or silence_contrast beat."
        )

    cues = sheet.get("sound_cues", [])
    non_amb_assets: list[str] = []
    hero_sig_streak = 0
    prev_hero_sig: tuple[str, ...] | None = None
    for ci, cue in enumerate(cues):
        cid = str(cue.get("id", f"cue_{ci}"))
        if cue.get("raw_sine") or cue.get("tone_hz"):
            errors.append(f"Sound anti-slop failure on '{cid}': raw sine wave beeps are forbidden.")

        vis_cause = str(cue.get("visual_cause", "")).strip()
        contrast_rule = cue.get("contrast_rule")
        if not vis_cause and contrast_rule not in VALID_CONTRAST_RULES:
            errors.append(
                f"Audio causality failure on '{cid}': SFX requires concrete 'visual_cause' naming what moves/acts on screen, or valid 'contrast_rule'."
            )

        layers = cue.get("layers", [])
        intensity = cue.get("intensity", "normal")
        if intensity == "hero" and len(layers) < 2:
            errors.append(
                f"Spectrum layering gate failed on hero cue '{cid}': dramatic hits/whooshes require >= 2 frequency layers."
            )
        cue_profile = cue.get("palette")
        if cue_profile and cue_profile != palette and cue_profile != "universal-room":
            if not cue.get("emotional_realism_note"):
                errors.append(
                    f"Sound coherence gate failed on '{cid}': palette '{cue_profile}' clashes with '{palette}' without an 'emotional_realism_note'."
                )
        cue_asset_sig: list[str] = []
        for li, lay in enumerate(layers):
            role = lay.get("spectrum_role")
            if role and role not in ("sub_low", "mid_body", "high_air", "full_spectrum", "room_bed"):
                errors.append(f"Invalid spectrum_role '{role}' in '{cid}.layers[{li}]'.")
            if lay.get("asset") and contrast_rule != "room_tone_bed" and cue.get("bus") != "ambience":
                aid = str(lay["asset"])
                non_amb_assets.append(aid)
                cue_asset_sig.append(aid)

        if intensity == "hero" and cue_asset_sig:
            sig_t = tuple(sorted(cue_asset_sig))
            if sig_t == prev_hero_sig and sig_t != ("auto",):
                hero_sig_streak += 1
            else:
                hero_sig_streak = 1
                prev_hero_sig = sig_t
            if hero_sig_streak >= 3:
                errors.append(
                    f"SFX repetition slop around '{cid}': identical hero transition SFX stack {list(sig_t)} repeated {hero_sig_streak}x consecutively. Rotate assets across D:\\Clip\\Edit\\Sound or pass 'auto'."
                )

    unique_sfx_ratio = round(len(set(non_amb_assets)) / max(1, len(non_amb_assets)), 3) if non_amb_assets else 1.0
    if len(non_amb_assets) >= 6 and unique_sfx_ratio < 0.45:
        errors.append(
            f"SFX diversity failure: only {len(set(non_amb_assets))}/{len(non_amb_assets)} unique SFX assets ({unique_sfx_ratio:.0%} < 45%). Utilize the 339 local SFX in D:\\Clip\\Edit\\Sound\\03..07."
        )

    # Music plan segment overlap check (prevents accidental double-BGM mud)
    mp = sheet.get("music_plan") or {}
    mp_segs = mp.get("segments") or []
    if isinstance(mp_segs, list) and len(mp_segs) >= 2:
        sorted_ms = sorted(mp_segs, key=lambda s: float(s.get("start_s", 0.0)))
        for mi in range(len(sorted_ms)):
            for mj in range(mi + 1, len(sorted_ms)):
                sa, sb = sorted_ms[mi], sorted_ms[mj]
                ov_0 = max(float(sa.get("start_s", 0.0)), float(sb.get("start_s", 0.0)))
                ov_1 = min(float(sa.get("end_s", 0.0)), float(sb.get("end_s", 0.0)))
                if ov_1 - ov_0 > 0.25:
                    has_pocket = any(
                        float(pk.get("t0", 0.0)) <= ov_0 + 0.08 and float(pk.get("t1", 0.0)) >= ov_1 - 0.08
                        for pk in valid_pockets
                    )
                    ta = str(sa.get("track_path") or mp.get("track_path") or "default")
                    tb = str(sb.get("track_path") or mp.get("track_path") or "default")
                    if ta != tb and not has_pocket:
                        errors.append(
                            f"Music plan overlap conflict [{ov_0:.2f}s..{ov_1:.2f}s]: competing tracks '{ta}' and '{tb}' overlap without silence pocket."
                        )
                    else:
                        warnings.append(
                            f"Music plan segment overlap warning [{ov_0:.2f}s..{ov_1:.2f}s] between segments {mi} and {mj}."
                        )

    # Optional filesystem validation for audio_clips & clip sources before heavy render
    if validate_paths:
        repo_root = pathlib.Path(__file__).resolve().parent.parent
        for ai, ac in enumerate(sheet.get("audio_clips", [])):
            raw_src = str(ac.get("src", "")).strip()
            if not raw_src:
                errors.append(f"audio_clips[{ai}] is missing 'src'.")
                continue
            cand = pathlib.Path(raw_src)
            if not cand.is_absolute():
                cand = repo_root / cand
            if not cand.exists():
                errors.append(f"audio_clips[{ai}] missing source file: {raw_src}")

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "metrics": {
            "total_duration_s": round(total_dur, 3),
            "beat_count": len(beats),
            "shot_cv": round(shot_cv, 3),
            "non_footage_ratio": non_footage_ratio,
            "unique_sfx_ratio": unique_sfx_ratio,
            "silence_pockets_count": len(valid_pockets),
            "hero_cues_count": sum(1 for c in cues if c.get("intensity") == "hero"),
            "causal_sfx_count": sum(1 for c in cues if str(c.get("visual_cause", "")).strip()),
            "depth_sandwich_count": depth_sandwich_count,
            "placement_variety": len(set(placement_used)),
            "unmotivated_roto_count": unmotivated_roto_count,
            "broll_beat_count": broll_beat_count,
        },
    }


def validate_beat_sheet_file(path: str | pathlib.Path) -> dict[str, Any]:
    data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    return validate_beat_sheet(data)


if __name__ == "__main__":
    import argparse
    import sys

    ap = argparse.ArgumentParser(description="Validate an AGY studio beat_sheet JSON file.")
    ap.add_argument("beat_sheet")
    args = ap.parse_args()
    res = validate_beat_sheet_file(args.beat_sheet)
    print(json.dumps(res, indent=2))
    sys.exit(0 if res["ok"] else 1)
