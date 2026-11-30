"""Auto-Checkpoint, Byte-Exact Rollback & Post-Project Compact Manager (v9).

Stores project timeline snapshots (beat_sheet.json, brand_kit.json, and extra JSON states)
with optional SHA-256 content-addressed media deduplication (`mode="full"`) under drive D:,
so editors can safely rewind any revision and later compact finished projects into
lightweight JSON-only checkpoints (`mode="json_only"`).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import shutil
import sys
import time
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_PROJECTS_DIR = ROOT / "projects"


def _utc_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _resolve_path(raw: str | pathlib.Path, base_dir: pathlib.Path | None = None) -> pathlib.Path:
    p = pathlib.Path(raw)
    if p.is_absolute():
        return p
    if base_dir is not None:
        cand = base_dir / p
        if cand.exists():
            return cand
    return ROOT / p


def _checkpoints_dir(project_dir: str | pathlib.Path) -> pathlib.Path:
    p = pathlib.Path(project_dir)
    if not p.is_absolute():
        p = ROOT / p
    if p.name == "checkpoints":
        return p
    return p / "checkpoints"


def _load_index(cp_dir: pathlib.Path) -> dict[str, Any]:
    idx_path = cp_dir / "index.json"
    if idx_path.exists():
        return json.loads(idx_path.read_text(encoding="utf-8"))
    return {"version": 1, "next_seq": 1, "revisions": []}


def _save_index(cp_dir: pathlib.Path, idx: dict[str, Any]) -> None:
    cp_dir.mkdir(parents=True, exist_ok=True)
    (cp_dir / "index.json").write_text(json.dumps(idx, indent=2), encoding="utf-8")


def _extract_media_paths(sheet: dict[str, Any], sheet_dir: pathlib.Path) -> list[pathlib.Path]:
    raw_sources: list[str] = []
    for beat in sheet.get("beats", []):
        if isinstance(beat, dict) and beat.get("source"):
            raw_sources.append(str(beat["source"]))
    for clip in sheet.get("audio_clips", []):
        if isinstance(clip, dict) and clip.get("source"):
            raw_sources.append(str(clip["source"]))
    music = sheet.get("music_plan") or {}
    if isinstance(music, dict) and music.get("source"):
        raw_sources.append(str(music["source"]))

    seen: set[str] = set()
    resolved: list[pathlib.Path] = []
    for src in raw_sources:
        p = _resolve_path(src, base_dir=sheet_dir)
        key = str(p.resolve()) if p.exists() else str(p)
        if key not in seen and p.exists() and p.is_file():
            seen.add(key)
            resolved.append(p)
    return resolved


def _gc_unreferenced_media(cp_dir: pathlib.Path, idx: dict[str, Any]) -> int:
    media_store = cp_dir / "media_store"
    if not media_store.exists():
        return 0
    referenced: set[str] = set()
    for rev in idx.get("revisions", []):
        for ref in (rev.get("media_refs") or {}).values():
            if isinstance(ref, dict) and ref.get("store_rel"):
                referenced.add(str(ref["store_rel"]))
    removed = 0
    for blob in media_store.iterdir():
        if blob.is_file():
            rel = f"media_store/{blob.name}"
            if rel not in referenced:
                blob.unlink(missing_ok=True)
                removed += 1
    if not referenced and media_store.exists() and not any(media_store.iterdir()):
        media_store.rmdir()
    return removed


def create_checkpoint(
    beat_sheet_path: str | pathlib.Path,
    *,
    label: str = "auto",
    project_dir: str | pathlib.Path | None = None,
    mode: str = "full",
    brand_kit_path: str | pathlib.Path | None = None,
    extra_files: list[str | pathlib.Path] | None = None,
    pin: bool = False,
    max_revisions: int = 30,
) -> dict[str, Any]:
    """Create a numbered checkpoint revision (`r001`, `r002`, ...) in `project_dir/checkpoints/`."""
    if mode not in ("full", "json_only"):
        raise ValueError(f"Unsupported checkpoint mode '{mode}'. Use 'full' or 'json_only'.")

    bs_path = _resolve_path(beat_sheet_path)
    if not bs_path.exists():
        raise FileNotFoundError(f"Beat sheet not found: {bs_path}")

    proj_dir = pathlib.Path(project_dir) if project_dir is not None else bs_path.parent
    cp_dir = _checkpoints_dir(proj_dir)
    rev_root = cp_dir / "revisions"
    rev_root.mkdir(parents=True, exist_ok=True)

    idx = _load_index(cp_dir)
    seq = int(idx.get("next_seq", 1))
    rev_id = f"r{seq:03d}"
    idx["next_seq"] = seq + 1

    rev_dir = rev_root / rev_id
    rev_dir.mkdir(parents=True, exist_ok=True)

    bs_copy = rev_dir / "beat_sheet.json"
    bs_text = bs_path.read_text(encoding="utf-8")
    bs_copy.write_text(bs_text, encoding="utf-8")
    sheet = json.loads(bs_text)

    bk_meta: dict[str, Any] | None = None
    if brand_kit_path is not None:
        bk_src = _resolve_path(brand_kit_path)
        if bk_src.exists() and bk_src.is_file():
            bk_dst = rev_dir / "brand_kit.json"
            shutil.copy2(bk_src, bk_dst)
            bk_meta = {"original_path": str(bk_src.resolve()), "file": f"revisions/{rev_id}/brand_kit.json"}

    extra_meta: list[dict[str, Any]] = []
    for extra in (extra_files or []):
        ex_src = _resolve_path(extra, base_dir=bs_path.parent)
        if ex_src.exists() and ex_src.is_file():
            ex_dir = rev_dir / "extra"
            ex_dir.mkdir(parents=True, exist_ok=True)
            ex_dst = ex_dir / ex_src.name
            shutil.copy2(ex_src, ex_dst)
            extra_meta.append({
                "name": ex_src.name,
                "original_path": str(ex_src.resolve()),
                "file": f"revisions/{rev_id}/extra/{ex_src.name}",
            })

    media_refs: dict[str, dict[str, Any]] = {}
    if mode == "full":
        media_store = cp_dir / "media_store"
        media_store.mkdir(parents=True, exist_ok=True)
        for media_file in _extract_media_paths(sheet, bs_path.parent):
            digest = _sha256_file(media_file)
            blob_name = f"{digest}{media_file.suffix.lower()}"
            blob_path = media_store / blob_name
            if not blob_path.exists():
                shutil.copy2(media_file, blob_path)
            media_refs[str(media_file.resolve())] = {
                "sha256": digest,
                "store_rel": f"media_store/{blob_name}",
                "size_bytes": media_file.stat().st_size,
            }

    entry: dict[str, Any] = {
        "rev_id": rev_id,
        "created_at": _utc_iso(),
        "label": label,
        "mode": mode,
        "pinned": bool(pin),
        "beat_sheet_original": str(bs_path.resolve()),
        "beat_sheet_file": f"revisions/{rev_id}/beat_sheet.json",
        "brand_kit": bk_meta,
        "extra_files": extra_meta,
        "media_refs": media_refs,
    }
    idx["revisions"].append(entry)

    # Prune oldest unpinned revisions if over cap
    if max_revisions > 0 and len(idx["revisions"]) > max_revisions:
        kept: list[dict[str, Any]] = []
        to_drop = len(idx["revisions"]) - max_revisions
        for item in idx["revisions"]:
            if to_drop > 0 and not item.get("pinned"):
                shutil.rmtree(rev_root / item["rev_id"], ignore_errors=True)
                to_drop -= 1
            else:
                kept.append(item)
        idx["revisions"] = kept

    _gc_unreferenced_media(cp_dir, idx)
    _save_index(cp_dir, idx)

    return {
        "ok": True,
        "rev_id": rev_id,
        "mode": mode,
        "label": label,
        "checkpoint_dir": str(cp_dir),
        "media_count": len(media_refs),
        "revision_dir": str(rev_dir),
    }


def list_checkpoints(project_dir: str | pathlib.Path) -> list[dict[str, Any]]:
    """List saved checkpoint revisions for a project directory."""
    cp_dir = _checkpoints_dir(project_dir)
    idx = _load_index(cp_dir)
    return list(idx.get("revisions", []))


def restore_checkpoint(
    project_dir: str | pathlib.Path,
    rev_id: str,
    *,
    restore_media: bool = True,
    target_beat_sheet: str | pathlib.Path | None = None,
) -> dict[str, Any]:
    """Restore a saved revision safely, auto-saving a pre_restore checkpoint first."""
    cp_dir = _checkpoints_dir(project_dir)
    idx = _load_index(cp_dir)
    target_entry = next((r for r in idx.get("revisions", []) if r.get("rev_id") == rev_id), None)
    if target_entry is None:
        raise KeyError(f"Revision '{rev_id}' not found in {cp_dir}")

    bs_target = (
        _resolve_path(target_beat_sheet)
        if target_beat_sheet is not None
        else pathlib.Path(target_entry["beat_sheet_original"])
    )

    safety_cp: dict[str, Any] | None = None
    if bs_target.exists():
        safety_cp = create_checkpoint(
            bs_target,
            label=f"pre_restore_{rev_id}",
            project_dir=project_dir,
            mode=target_entry.get("mode", "json_only"),
            brand_kit_path=(target_entry.get("brand_kit") or {}).get("original_path"),
        )

    src_bs = cp_dir / target_entry["beat_sheet_file"]
    bs_target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src_bs, bs_target)

    restored_brand_kit: str | None = None
    bk = target_entry.get("brand_kit")
    if isinstance(bk, dict) and bk.get("file") and bk.get("original_path"):
        src_bk = cp_dir / bk["file"]
        dst_bk = pathlib.Path(bk["original_path"])
        if src_bk.exists():
            dst_bk.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_bk, dst_bk)
            restored_brand_kit = str(dst_bk)

    restored_media: list[str] = []
    if restore_media:
        for orig_str, ref in (target_entry.get("media_refs") or {}).items():
            blob = cp_dir / ref["store_rel"]
            if blob.exists():
                dst = pathlib.Path(orig_str)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(blob, dst)
                restored_media.append(str(dst))

    restored_extras: list[str] = []
    for ex in (target_entry.get("extra_files") or []):
        src_ex = cp_dir / ex["file"]
        dst_ex = pathlib.Path(ex["original_path"])
        if src_ex.exists():
            dst_ex.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_ex, dst_ex)
            restored_extras.append(str(dst_ex))

    return {
        "ok": True,
        "restored_rev_id": rev_id,
        "beat_sheet_path": str(bs_target),
        "brand_kit_path": restored_brand_kit,
        "restored_media_count": len(restored_media),
        "restored_extra_count": len(restored_extras),
        "safety_checkpoint": safety_cp,
    }


def compact_checkpoints(
    project_dir: str | pathlib.Path,
    *,
    drop_media_store: bool = True,
) -> dict[str, Any]:
    """Downgrade full media checkpoints into lightweight JSON-only snapshots to reclaim disk space."""
    cp_dir = _checkpoints_dir(project_dir)
    idx = _load_index(cp_dir)
    media_store = cp_dir / "media_store"

    bytes_freed = 0
    files_removed = 0
    if drop_media_store and media_store.exists():
        for blob in media_store.iterdir():
            if blob.is_file():
                bytes_freed += blob.stat().st_size
                files_removed += 1
        shutil.rmtree(media_store, ignore_errors=True)

    revisions_compacted = 0
    for rev in idx.get("revisions", []):
        if rev.get("mode") == "full" or rev.get("media_refs"):
            rev["mode"] = "json_only"
            rev["media_refs"] = {}
            revisions_compacted += 1

    _save_index(cp_dir, idx)
    return {
        "ok": True,
        "revisions_compacted": revisions_compacted,
        "files_removed": files_removed,
        "bytes_freed": bytes_freed,
        "mb_freed": round(bytes_freed / (1024 * 1024), 2),
        "checkpoint_dir": str(cp_dir),
    }


def get_finalization_warning(project_dir: str | pathlib.Path) -> dict[str, Any]:
    """Check whether heavy full-media checkpoint backups exist and prompt user to compact if done."""
    cp_dir = _checkpoints_dir(project_dir)
    idx = _load_index(cp_dir)
    revs = idx.get("revisions", [])
    full_revs = sum(1 for r in revs if r.get("mode") == "full" and r.get("media_refs"))

    media_store = cp_dir / "media_store"
    store_bytes = 0
    if media_store.exists():
        for blob in media_store.iterdir():
            if blob.is_file():
                store_bytes += blob.stat().st_size

    store_mb = round(store_bytes / (1024 * 1024), 2)
    has_heavy = store_bytes > 0 or full_revs > 0
    msg = (
        f"Project checkpoint saat ini menyimpan {full_revs} revisi full-media ({store_mb} MB di drive D:). "
        "Kalau editorial dirasa sudah final, jalankan `compact` untuk mengubah ke JSON-only (hemat storage)."
        if has_heavy
        else "Checkpoint sudah ringkas dalam mode JSON-only (tanpa backup media berat)."
    )
    return {
        "has_heavy_media_backups": has_heavy,
        "media_store_bytes": store_bytes,
        "media_store_mb": store_mb,
        "revision_count": len(revs),
        "full_revisions": full_revs,
        "warning_message": msg,
        "compact_command": f'python studio_kit/checkpoint_manager.py compact --project "{pathlib.Path(project_dir)}"',
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Project auto-checkpoint, rollback & compact storage manager.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_save = sub.add_parser("save", help="Save a checkpoint revision")
    p_save.add_argument("--beat-sheet", required=True)
    p_save.add_argument("--project", default=None)
    p_save.add_argument("--label", default="manual")
    p_save.add_argument("--mode", choices=("full", "json_only"), default="full")
    p_save.add_argument("--brand-kit", default=None)
    p_save.add_argument("--pin", action="store_true")

    p_list = sub.add_parser("list", help="List revisions for a project")
    p_list.add_argument("--project", required=True)

    p_res = sub.add_parser("restore", help="Restore a checkpoint revision")
    p_res.add_argument("--project", required=True)
    p_res.add_argument("--rev", required=True)
    p_res.add_argument("--no-media", action="store_true")

    p_cmp = sub.add_parser("compact", help="Compact full-media checkpoints to JSON-only")
    p_cmp.add_argument("--project", required=True)

    p_st = sub.add_parser("status", help="Inspect finalization warning & checkpoint footprint")
    p_st.add_argument("--project", required=True)

    args = ap.parse_args()
    if args.cmd == "save":
        out = create_checkpoint(
            args.beat_sheet,
            label=args.label,
            project_dir=args.project,
            mode=args.mode,
            brand_kit_path=args.brand_kit,
            pin=args.pin,
        )
    elif args.cmd == "list":
        out = list_checkpoints(args.project)
    elif args.cmd == "restore":
        out = restore_checkpoint(args.project, args.rev, restore_media=not args.no_media)
    elif args.cmd == "compact":
        out = compact_checkpoints(args.project)
    else:
        out = get_finalization_warning(args.project)

    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
