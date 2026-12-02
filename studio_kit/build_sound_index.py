"""Scan all local bundled CC0/Pixabay audio libraries on drive D:, measure
objective spectral and loudness features per asset, tag each with acoustic
spectrum roles and coherent style palettes, and write studio_kit/sound_palette_index.json.
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
from typing import Any

import librosa
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT_INDEX = ROOT / "studio_kit" / "sound_palette_index.json"
SOUND_LIB = pathlib.Path(os.environ.get("AGY_SOUND_LIBRARY_DIR", r"D:\Clip\Edit\Sound"))
AUDIO_EXTS = {".wav", ".mp3", ".ogg", ".flac", ".m4a"}

_PITCH_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
_KS_MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
_KS_MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])


def _file_identity(path: pathlib.Path) -> tuple[tuple[int, int] | None, str]:
    try:
        st = path.stat()
        inode = (int(st.st_dev), int(st.st_ino))
    except OSError:
        inode = None
    h = hashlib.sha256(path.read_bytes()).hexdigest()
    return inode, h


def _detect_key_and_bpm(audio_path: pathlib.Path) -> dict[str, Any]:
    y, sr = librosa.load(str(audio_path), sr=22050, mono=True, duration=45.0)
    if len(y) < sr // 2 or float(np.max(np.abs(y))) < 1e-5:
        return {}
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
    vec = np.mean(chroma, axis=1)
    vec = (vec - np.mean(vec)) / (np.std(vec) + 1e-9)
    best_score, best_key, best_mode = -9.0, "C", "major"
    for shift in range(12):
        for mode_name, prof in (("major", _KS_MAJOR), ("minor", _KS_MINOR)):
            rot = np.roll(prof, shift)
            rot = (rot - np.mean(rot)) / (np.std(rot) + 1e-9)
            corr = float(np.dot(vec, rot) / 12.0)
            if corr > best_score:
                best_score, best_key, best_mode = corr, _PITCH_NAMES[shift], mode_name
    out: dict[str, Any] = {"musical_key": best_key, "musical_mode": best_mode}
    if len(y) >= int(sr * 2.5):
        tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
        bpm_val = float(np.asarray(tempo).reshape(-1)[0]) if np.size(tempo) else 0.0
        if 40.0 <= bpm_val <= 220.0:
            out["bpm"] = round(bpm_val, 1)
    return out


def _infer_indo_meme_tags(stem: str, sub_dir: str = "") -> list[str]:
    """Infer semantic Indonesian and gaming-comedy tags from filename keywords."""
    low = f"{sub_dir} {stem}".lower()
    tags: list[str] = []
    if "indo_meme" in low or "indo-meme" in low or "indo" in low:
        tags.extend(["indo-meme", "viral-indo"])
    kw_map = (
        ("komeng", ("komeng", "indo-meme", "reaction", "tired")),
        ("capek", ("komeng", "indo-meme", "tired", "roast")),
        ("cihuy", ("cihuy", "indo-meme", "hype", "celebrate")),
        ("prikitiw", ("prikitiw", "indo-meme", "roast", "tease")),
        ("yntkts", ("yntkts", "indo-meme", "confused", "reaction")),
        ("ndak-tahu", ("yntkts", "indo-meme", "confused")),
        ("nyocot", ("nyocot", "indo-meme", "roast", "banter")),
        ("takot", ("takot", "indo-meme", "scared", "tease")),
        ("ngakak", ("ngakak", "ketawa", "indo-meme", "laughter")),
        ("laugh", ("ketawa", "laughter", "funny")),
        ("cat-laugh", ("cat-laugh", "ketawa", "laughter")),
        ("kobo", ("kobo", "vtuber", "indo-meme")),
        ("zeta", ("zeta", "vtuber", "indo-meme")),
        ("vestia", ("zeta", "vtuber", "indo-meme")),
        ("ff", ("ff", "free-fire", "indo-meme", "gaming")),
        ("ini-saatnya", ("ff", "indo-meme", "hype")),
        ("jokowi", ("jokowi", "indo-meme", "reaction")),
        ("lawan", ("indo-meme", "hype", "defiant")),
        ("akansayalawan", ("indo-meme", "hype", "defiant")),
        ("prabowo", ("prabowo", "indo-meme", "reaction")),
        ("antek", ("prabowo", "indo-meme", "roast")),
        ("respect", ("respect", "indo-meme", "roast", "reaction")),
        ("aduh-gantengnya", ("indo-meme", "reaction", "viral-indo")),
        ("ayo-pukul", ("indo-meme", "banter", "gaming")),
        ("dari-mana-duit", ("indo-meme", "confused", "roast")),
        ("ireng", ("indo-meme", "roast")),
        ("iwak", ("indo-meme", "viral-indo")),
        ("babi", ("indo-meme", "roast", "banter")),
        ("blonde", ("indo-meme", "viral-indo")),
        ("chuaks", ("chuaks", "indo-meme", "roast")),
        ("acumalaka", ("acumalaka", "indo-meme", "ketawa")),
        ("warkop", ("warkop", "indo-meme")),
        ("kerja-bagus", ("kerja-bagus", "indo-meme", "hype")),
        ("low-honor", ("low-honor", "rdr2", "gagal", "fail")),
        ("metal-gear", ("metal-gear", "kaget", "shocked", "alert")),
        ("alert", ("kaget", "shocked", "alert")),
        ("shocked", ("kaget", "shocked", "reaction")),
        ("kaget", ("kaget", "shocked")),
        ("tuco", ("tuco", "roast", "get-out")),
        ("chicken", ("chicken", "scream", "kaget")),
        ("fart", ("fail", "gagal", "comedy")),
        ("error", ("error", "gagal", "glitch")),
        ("faaah", ("fail", "gagal", "reaction")),
        ("gah-dayum", ("shocked", "kaget", "reaction")),
        ("enrique", ("meme", "music", "stinger")),
    )
    for kw, mapped in kw_map:
        if kw in low:
            for tg in mapped:
                if tg not in tags:
                    tags.append(tg)
    deduped: list[str] = []
    for tg in tags:
        if tg not in deduped:
            deduped.append(tg)
    return deduped


def _build_library_lookup() -> tuple[dict[tuple[int, int], pathlib.Path], dict[str, pathlib.Path]]:
    """Map inode and SHA-256 of organized files in SOUND_LIB for dedup & library_path tagging."""
    by_inode: dict[tuple[int, int], pathlib.Path] = {}
    by_hash: dict[str, pathlib.Path] = {}
    if not SOUND_LIB.exists():
        return by_inode, by_hash
    for p in sorted(SOUND_LIB.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in AUDIO_EXTS:
            continue
        rel_parts = p.relative_to(SOUND_LIB).parts
        if rel_parts and rel_parts[0].startswith("_"):
            continue
        inode, h = _file_identity(p)
        if inode is not None:
            by_inode[inode] = p
        by_hash.setdefault(h, p)
    return by_inode, by_hash


def _measure_audio_features(audio_path: pathlib.Path) -> dict[str, Any]:
    y, sr = librosa.load(str(audio_path), sr=48000, mono=True)
    dur = float(len(y) / sr)
    peak = float(np.max(np.abs(y))) if len(y) else 0.0
    rms = float(np.sqrt(np.mean(y ** 2))) if len(y) else 0.0
    peak_db = round(20.0 * np.log10(max(peak, 1e-7)), 2)
    rms_db = round(20.0 * np.log10(max(rms, 1e-7)), 2)

    if len(y) < 32 or peak < 1e-6:
        bands = {"sub_20_90": 0.0, "mud_100_350": 0.0, "voice_350_2500": 0.0, "detail_2500_8000": 0.0, "air_8000_18000": 0.0}
        centroid = 0.0
    else:
        freqs = np.fft.rfftfreq(len(y), 1.0 / sr)
        mag2 = np.abs(np.fft.rfft(y)) ** 2
        total = float(mag2.sum()) + 1e-12
        bands = {
            k: round(100.0 * float(mag2[(freqs >= lo) & (freqs < hi)].sum()) / total, 2)
            for k, (lo, hi) in (
                ("sub_20_90", (20, 90)),
                ("mud_100_350", (100, 350)),
                ("voice_350_2500", (350, 2500)),
                ("detail_2500_8000", (2500, 8000)),
                ("air_8000_18000", (8000, 18000)),
            )
        }
        centroid = round(float(np.sum(freqs * mag2) / total), 1)

    low_share = bands["sub_20_90"] + bands["mud_100_350"]
    high_share = bands["detail_2500_8000"] + bands["air_8000_18000"]
    mid_share = bands["voice_350_2500"]

    if low_share >= 60.0 and high_share < 12.0:
        spectrum_role = "sub_low"
    elif high_share >= 35.0 and low_share < 30.0:
        spectrum_role = "high_air"
    elif mid_share >= 40.0 and low_share < 50.0:
        spectrum_role = "mid_body"
    else:
        spectrum_role = "full_spectrum"

    return {
        "duration_s": round(dur, 3),
        "peak_dbfs": peak_db,
        "rms_dbfs": rms_db,
        "spectral_centroid_hz": centroid,
        "band_pct": bands,
        "spectrum_role": spectrum_role,
    }


def _infer_profiles(category: str, name: str, spectrum_role: str) -> list[str]:
    low_name = f"{category} {name}".lower()
    if category == "ambience" or "room" in low_name or "cricket" in low_name:
        return ["universal-room", "organic-cinema", "editorial-clean"]
    if any(w in low_name for w in ("glitch", "phaser", "powerup", "cyberpunk", "digital", "error", "sci")):
        return ["kinetic-street", "gaming-montage"]
    if any(w in low_name for w in ("paper", "wood", "glass", "metal", "boom", "swell", "violin", "gong", "vinyl", "whip", "reverse", "soft_impact", "cinematic-impact")):
        return ["organic-cinema", "editorial-clean", "kinetic-street"]
    if any(w in low_name for w in ("honk", "horn", "zip", "tada", "ooh", "huh", "oof", "wow", "oh-no", "bubble")):
        return ["comedic-dry"]
    if category in ("click", "tick", "typing", "ui-blip", "pop"):
        if spectrum_role == "high_air" or "soft" in low_name or "key" in low_name or "click" in low_name:
            return ["editorial-clean", "talking-head-reel", "comedic-dry"]
        return ["editorial-clean", "kinetic-street"]
    if category in ("whoosh", "transition", "riser", "impact"):
        return ["editorial-clean", "kinetic-street", "organic-cinema"]
    return ["editorial-clean"]


def build_index() -> dict[str, Any]:
    assets: list[dict[str, Any]] = []

    # 1. .agents/skills/sound-effects/sfx (103 CC0 .ogg)
    se_dir = ROOT / ".agents" / "skills" / "sound-effects" / "sfx"
    se_man = json.loads((se_dir / "manifest.json").read_text(encoding="utf-8"))
    for entry in se_man.get("bundled", []):
        rel_file = entry.get("file")
        if not rel_file:
            continue
        p = se_dir / rel_file
        if not p.exists():
            continue
        feats = _measure_audio_features(p)
        cat = entry.get("category", "misc")
        if cat == "ambience":
            feats["spectrum_role"] = "room_bed"
        asset_id = f"se/{rel_file.replace('/', '__').rsplit('.', 1)[0]}"
        assets.append({
            "id": asset_id,
            "pack": "sound-effects-cc0",
            "rel_path": str(p.relative_to(ROOT)).replace("\\", "/"),
            "category": cat,
            "length_tag": entry.get("length", "short" if feats["duration_s"] < 1.0 else "long"),
            "license": entry.get("license", "CC0 1.0"),
            "attribution": entry.get("attribution", "Freesound CC0"),
            "source_url": entry.get("source_url", ""),
            "profiles": _infer_profiles(cat, rel_file, feats["spectrum_role"]),
            **feats,
        })

    # 2. .agents/skills/media-use/audio/assets/sfx (Pixabay commercial-free .mp3)
    mu_dir = ROOT / ".agents" / "skills" / "media-use" / "audio" / "assets" / "sfx"
    mu_man = json.loads((mu_dir / "manifest.json").read_text(encoding="utf-8"))
    for key, entry in mu_man.items():
        fname = entry.get("file")
        if not fname:
            continue
        p = mu_dir / fname
        if not p.exists():
            continue
        feats = _measure_audio_features(p)
        cat = key.split("-")[0]
        if cat in ("whoosh", "riser", "glitch", "click", "pop", "typing", "chime", "error", "ping", "sparkle", "notification"):
            norm_cat = "transition" if cat == "chime" else ("impact" if key.startswith("impact") else cat)
        else:
            norm_cat = "ui-blip"
        assets.append({
            "id": f"mu/{key}",
            "pack": "media-use-pixabay",
            "rel_path": str(p.relative_to(ROOT)).replace("\\", "/"),
            "category": norm_cat,
            "length_tag": "short" if feats["duration_s"] < 1.0 else "long",
            "license": "Pixabay Content License (Commercial OK, no attribution required)",
            "attribution": "Pixabay via media-use bundle",
            "description": entry.get("description", ""),
            "profiles": _infer_profiles(norm_cat, key, feats["spectrum_role"]),
            **feats,
        })

    # 3. .agents/skills/ghost-editor/library/sfx (CC0 WAV foley & accents)
    ge_dir = ROOT / ".agents" / "skills" / "ghost-editor" / "library" / "sfx"
    ge_man = json.loads((ge_dir / "manifest.json").read_text(encoding="utf-8"))
    for key, entry in ge_man.items():
        fname = entry.get("file")
        if not fname:
            continue
        p = ge_dir / fname
        if not p.exists():
            continue
        feats = _measure_audio_features(p)
        role = entry.get("role", "sfx")
        tags = " ".join(entry.get("tags", []))
        cat = "ambience" if "cricket" in key else (role if role in ("riser", "whoosh", "impact", "glitch") else "foley")
        if cat == "ambience":
            feats["spectrum_role"] = "room_bed"
        assets.append({
            "id": f"ge/{key}",
            "pack": "ghost-editor-cc0",
            "rel_path": str(p.relative_to(ROOT)).replace("\\", "/"),
            "category": cat,
            "length_tag": "short" if feats["duration_s"] < 1.0 else "long",
            "license": entry.get("licence", "CC0 1.0"),
            "attribution": entry.get("source", "CC0 Local Foley"),
            "tags": entry.get("tags", []),
            "profiles": _infer_profiles(cat, f"{key} {tags}", feats["spectrum_role"]),
            **feats,
        })

    # 4. studio_kit/sfx/tonal_pack (24 copyright-free Multiply Sound key-matched tonal WAVs)
    tonal_dir = ROOT / "studio_kit" / "sfx" / "tonal_pack"
    if tonal_dir.exists():
        import re as _re

        for p in sorted(tonal_dir.rglob("*.wav")):
            feats = _measure_audio_features(p)
            rel_str = str(p.relative_to(tonal_dir)).replace("\\", "/")
            stem = p.stem
            is_drone = ("atlantic" in rel_str.lower() or "drone" in rel_str.lower()) and "ping" not in rel_str.lower()
            tonal_type = "tonal_drone" if is_drone else "tonal_hit"
            # Extract canonical root note from filename e.g. "... C#_Db.wav" -> "C#" or "... C.wav" -> "C"
            km = _re.search(r"\b([A-G]#?)(?:_[A-G]b)?\s*$", stem)
            mkey = km.group(1) if km else "C"
            slug = _re.sub(r"[^a-z0-9]+", "-", stem.lower()).strip("-")
            assets.append({
                "id": f"tonal/{slug}",
                "pack": "multiply-sound-tonal",
                "rel_path": str(p.relative_to(ROOT)).replace("\\", "/"),
                "category": "tonal_drone" if is_drone else "tonal_impact",
                "tonal_type": tonal_type,
                "musical_key": mkey,
                "length_tag": "long" if is_drone else "medium",
                "license": "Copyright-Free (Multiply Sound / CHPTRS Free Pack)",
                "attribution": "Multiply Sound (c01Oqf69CC4)",
                "tags": ["tonal", tonal_type, f"key:{mkey}", "cinematic", "musical"],
                "profiles": ["organic-cinema", "editorial-clean", "kinetic-street", "cinematic-essay"],
                **feats,
            })

    # 5. studio_kit/sfx/meme_pack (Creator gaming & comedic meme SFX from R2v8AcMg7j8 / XFEjqrIwgIg)
    meme_dir = ROOT / "studio_kit" / "sfx" / "meme_pack"
    if meme_dir.exists():
        import re as _re

        audio_exts = {".mp3", ".wav", ".ogg", ".m4a", ".flac"}
        seen_ids: set[str] = set()
        for p in sorted(meme_dir.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in audio_exts:
                continue
            try:
                feats = _measure_audio_features(p)
            except Exception:
                continue
            stem = p.stem
            clean_stem = _re.sub(r"\s*\(\d+\)\s*$", "", stem)
            clean_stem = _re.sub(r"^y2mate\.com\s*-\s*", "", clean_stem, flags=_re.I)
            clean_stem = _re.sub(r"\s*[-_]?\s*sound\s*effect.*$", "", clean_stem, flags=_re.I)
            slug = _re.sub(r"[^a-z0-9]+", "-", clean_stem.lower()).strip("-") or _re.sub(r"[^a-z0-9]+", "-", stem.lower()).strip("-")
            if slug in seen_ids:
                slug = f"{slug}-{len(seen_ids)}"
            seen_ids.add(slug)

            low = stem.lower()
            tags = ["meme", "gaming-comedic"]
            for kw, tg in (
                ("awkward", "awkward"), ("bonk", "bonk"), ("bruh", "bruh"), ("bo-womp", "fail"),
                ("spongebob", "fail"), ("sad", "sad"), ("naruto", "sad"), ("disappointed", "fail"),
                ("hitmarker", "hit"), ("punch", "impact"), ("nuke", "impact"), ("boom", "impact"),
                ("discord", "discord"), ("iphone", "notification"), ("samsung", "notification"),
                ("minecraft", "minecraft"), ("valorant", "valorant"), ("one-piece", "anime"),
                ("one_piece", "anime"), ("anime", "anime"), ("sukuna", "anime"), ("dragon_ball", "anime"),
                ("whoosh", "transition"), ("whip", "transition"), ("shutter", "transition"), ("tele", "transition"),
                ("huh", "reaction"), ("what", "reaction"), ("wtf", "reaction"), ("nope", "reaction"),
                ("emotional", "roast"), ("laugh", "laughter"), ("rizz", "rizz"), ("taco", "stinger"),
                ("warkop", "indo-meme"), ("acumalaka", "indo-meme"), ("chuaks", "indo-meme"),
                ("kerja-bagus", "indo-meme"), ("kobo", "indo-meme"), ("upin", "indo-meme"),
            ):
                if kw in low and tg not in tags:
                    tags.append(tg)

            if any(k in low for k in ("whoosh", "whip", "shutter", "tele", "flashback")):
                cat = "transition"
            elif any(k in low for k in ("hitmarker", "punch", "bonk", "nuke", "don-onepiece", "taco", "crack")):
                cat = "impact"
            elif any(k in low for k in ("sad-song", "sad-music", "theme", "ost", "song", "remix", "abertura")):
                cat = "meme_music"
            else:
                cat = "meme_stinger"

            profs = ["comedic-dry", "gaming-comedic"]
            if cat in ("transition", "impact") or "valorant" in low or "hitmarker" in low:
                profs.append("gaming-montage")

            extra_meme: dict[str, Any] = {}
            if cat == "meme_music":
                extra_meme.update(_detect_key_and_bpm(p))

            assets.append({
                "id": f"meme/{slug}",
                "pack": "creator-meme-pack",
                "rel_path": str(p.relative_to(ROOT)).replace("\\", "/"),
                "category": cat,
                "length_tag": "short" if feats["duration_s"] < 1.5 else ("medium" if feats["duration_s"] < 5.0 else "long"),
                "license": "Creator Meme Pack (YouTube Fair-Use / Free Download)",
                "attribution": "Reregy (R2v8AcMg7j8) / SUFIS (XFEjqrIwgIg)",
                "tags": tags,
                "profiles": profs,
                **extra_meme,
                **feats,
            })

    # 6. Annotate packs 1-5 with organized library_path in SOUND_LIB + track indexed identities
    lib_by_inode, lib_by_hash = _build_library_lookup()
    indexed_inodes: set[tuple[int, int]] = set()
    indexed_hashes: set[str] = set()
    for a in assets:
        p = ROOT / a["rel_path"]
        if not p.exists():
            continue
        inode, h = _file_identity(p)
        if inode is not None:
            indexed_inodes.add(inode)
        indexed_hashes.add(h)
        lib_match = (lib_by_inode.get(inode) if inode is not None else None) or lib_by_hash.get(h)
        if lib_match is not None:
            a["library_path"] = str(lib_match).replace("\\", "/")

    # 7. Index Anime VoiceFan Pack (Rie Kugimiya 48kHz PCM WAVs in SOUND_LIB/07_Anime_Voice_SFX)
    vf_dir = SOUND_LIB / "07_Anime_Voice_SFX" / "Rie_Kugimiya_VoiceFan"
    vf_man_path = vf_dir / "manifest.json"
    if vf_man_path.exists():
        vf_man = json.loads(vf_man_path.read_text(encoding="utf-8"))
        sub_cat_map = {
            "01_sfx_chimes_alerts": "anime_sfx",
            "02_reactions_short_cute": "anime_reaction",
            "03_pc_system_voice": "anime_system_voice",
            "04_anime_dialogue_lines": "anime_dialogue",
        }
        for clip in vf_man.get("clips", []):
            rel_in_pack = clip.get("rel_in_pack", "")
            p = vf_dir / rel_in_pack
            if not p.exists():
                continue
            try:
                feats = _measure_audio_features(p)
            except Exception:
                continue
            inode, h = _file_identity(p)
            if inode is not None:
                indexed_inodes.add(inode)
            indexed_hashes.add(h)
            sub_dir = rel_in_pack.split("/")[0] if "/" in rel_in_pack else ""
            cat = sub_cat_map.get(sub_dir, "anime_voice")
            slug = clip.get("slug", p.stem)
            tags = ["anime", "voicefan", "kugimiya-rie", *clip.get("tags", [])]
            profs = ["comedic-dry", "gaming-comedic", "anime-edit"]
            if cat == "anime_sfx":
                profs.append("gaming-montage")
            abs_str = str(p).replace("\\", "/")
            assets.append({
                "id": f"anime/{slug}",
                "pack": "anime-voicefan-kugimiya",
                "rel_path": abs_str,
                "abs_path": abs_str,
                "library_path": abs_str,
                "category": cat,
                "length_tag": "short" if feats["duration_s"] < 1.8 else ("medium" if feats["duration_s"] < 5.0 else "long"),
                "license": "Local User Pack (Personal / Fair-Use Anime Edit)",
                "attribution": "VoiceFan - Rie Kugimiya",
                "jp_text": clip.get("jp_text", ""),
                "en_meaning": clip.get("en_meaning", ""),
                "tags": tags,
                "profiles": profs,
                **feats,
            })

    # 8. Auto-scan any NEW drop-in audio files placed in SOUND_LIB (01_Music_BGM .. 07_Anime_Voice_SFX)
    if SOUND_LIB.exists():
        seen_local_ids: set[str] = {a["id"] for a in assets}
        folder_defaults = {
            "01_Music_BGM": ("music_bed", "local-music-bgm", "music", ["organic-cinema", "editorial-clean", "gaming-montage", "comedic-dry"]),
            "02_Ambience_RoomTone": ("ambience", "local-custom-sound", "local", ["universal-room", "organic-cinema", "editorial-clean"]),
            "03_Transitions_Whoosh_Riser": ("transition", "local-custom-sound", "local", ["editorial-clean", "kinetic-street", "gaming-montage"]),
            "04_Impacts_Hits_Sub": ("impact", "local-custom-sound", "local", ["organic-cinema", "kinetic-street", "gaming-montage"]),
            "05_UI_Foley_Tactile": ("foley", "local-custom-sound", "local", ["editorial-clean", "talking-head-reel"]),
            "06_Memes_Comedy_Gaming": ("meme_stinger", "local-custom-sound", "local", ["comedic-dry", "gaming-comedic"]),
            "07_Anime_Voice_SFX": ("anime_sfx", "local-custom-sound", "anime", ["comedic-dry", "gaming-comedic", "anime-edit"]),
        }
        for p in sorted(SOUND_LIB.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in AUDIO_EXTS:
                continue
            rel_parts = p.relative_to(SOUND_LIB).parts
            if not rel_parts or rel_parts[0].startswith("_"):
                continue
            inode, h = _file_identity(p)
            if (inode is not None and inode in indexed_inodes) or h in indexed_hashes:
                continue
            try:
                feats = _measure_audio_features(p)
            except Exception:
                continue
            if inode is not None:
                indexed_inodes.add(inode)
            indexed_hashes.add(h)

            top_dir = rel_parts[0]
            sub_dir = rel_parts[1] if len(rel_parts) > 2 else ""
            cat, pack_name, prefix, profs = folder_defaults.get(
                top_dir, ("sfx", "local-custom-sound", "local", ["editorial-clean"])
            )
            if top_dir == "02_Ambience_RoomTone":
                feats["spectrum_role"] = "room_bed"
            elif top_dir == "03_Transitions_Whoosh_Riser":
                if "riser" in sub_dir.lower():
                    cat = "riser"
                elif "glitch" in sub_dir.lower():
                    cat = "glitch"
                else:
                    cat = "whoosh"
            elif top_dir == "01_Music_BGM":
                if "cinematic" in sub_dir.lower():
                    profs = ["organic-cinema", "cinematic-essay", "editorial-clean"]
                elif "gaming" in sub_dir.lower():
                    profs = ["gaming-montage", "kinetic-street"]
                elif "comedic" in sub_dir.lower():
                    profs = ["comedic-dry", "talking-head-reel", "gaming-comedic"]
                elif "meme" in sub_dir.lower():
                    cat = "meme_music"
                    profs = ["comedic-dry", "gaming-comedic"]
            elif top_dir == "06_Memes_Comedy_Gaming":
                if "indo_meme" in sub_dir.lower():
                    profs = ["comedic-dry", "gaming-comedic", "indo-gaming"]

            slug = re.sub(r"[^a-z0-9]+", "-", p.stem.lower()).strip("-") or "audio"
            sub_slug = re.sub(r"[^a-z0-9]+", "-", sub_dir.lower()).strip("-")
            cand_id = f"{prefix}/{sub_slug}__{slug}" if sub_slug else f"{prefix}/{slug}"
            if cand_id in seen_local_ids:
                cand_id = f"{cand_id}-{h[:5]}"
            seen_local_ids.add(cand_id)

            extra: dict[str, Any] = {}
            if top_dir == "01_Music_BGM" or cat in ("music_bed", "meme_music"):
                extra.update(_detect_key_and_bpm(p))

            tags = [t for t in (top_dir.lower(), sub_dir.lower(), cat) if t]
            if top_dir == "06_Memes_Comedy_Gaming":
                for itg in _infer_indo_meme_tags(p.stem, sub_dir):
                    if itg not in tags:
                        tags.append(itg)

            abs_str = str(p).replace("\\", "/")
            assets.append({
                "id": cand_id,
                "pack": pack_name,
                "rel_path": abs_str,
                "abs_path": abs_str,
                "library_path": abs_str,
                "category": cat,
                "length_tag": "short" if feats["duration_s"] < 1.5 else ("medium" if feats["duration_s"] < 8.0 else "long"),
                "license": "Local User Sound Library",
                "attribution": f"Local Drop-In ({top_dir})",
                "tags": tags,
                "profiles": profs,
                **extra,
                **feats,
            })

    by_role: dict[str, int] = {}
    by_pack: dict[str, int] = {}
    for a in assets:
        by_role[a["spectrum_role"]] = by_role.get(a["spectrum_role"], 0) + 1
        by_pack[a["pack"]] = by_pack.get(a["pack"], 0) + 1

    payload = {
        "version": 2,
        "sound_library_dir": str(SOUND_LIB).replace("\\", "/"),
        "total_assets": len(assets),
        "by_pack": by_pack,
        "by_spectrum_role": by_role,
        "palette_rules": {
            "editorial-clean": "Tight transients, crisp air >3kHz, low-mud controlled whooshes, room-tone beds.",
            "kinetic-street": "Glitch textures, punchy low-mid impacts paired with high mechanical whips.",
            "organic-cinema": "Foley materials (paper, wood, glass, metal, deep boom) & Emotional Realism contrast.",
            "comedic-dry": "Dry un-reverbed stingers & rapid silence drop-outs before punchlines.",
            "gaming-montage": "Sharp transient cutters lock-synced to beat onsets & swept pre-drops.",
            "anime-edit": "Expressive anime vocal cues, comedic alerts, and sharp impact/whoosh accents.",
        },
        "assets": assets,
    }
    OUT_INDEX.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


if __name__ == "__main__":
    data = build_index()
    print(json.dumps({
        "out": str(OUT_INDEX),
        "total_assets": data["total_assets"],
        "by_pack": data["by_pack"],
        "by_spectrum_role": data["by_spectrum_role"],
    }, indent=2))
