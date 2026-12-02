"""Dual Audio Deduplication Utility (SHA-256 + Temporal Acoustic Fingerprint).

Prevents duplicate SFX from polluting D:\\Clip\\Edit\\Sound across ingested packs
even when re-encoded, renamed, or trimmed slightly differently, without falsely
colliding unrelated short speech/meme clips.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import shutil
import sys
from typing import Any

import librosa
import numpy as np

AUDIO_EXTS = {".wav", ".mp3", ".ogg", ".flac", ".m4a"}


def compute_sha256(path: str | pathlib.Path) -> str:
    """Compute hex SHA-256 digest of a file."""
    h = hashlib.sha256()
    with pathlib.Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_acoustic_fingerprint(
    path: str | pathlib.Path,
    *,
    sr: int = 16000,
    max_dur_s: float = 15.0,
    n_mfcc: int = 20,
    seq_bins: int = 16,
    env_bins: int = 64,
) -> dict[str, Any]:
    """Extract trimmed duration, summary MFCC stats, 16-bin temporal MFCC sequence, and 64-bin RMS envelope."""
    y, _ = librosa.load(str(path), sr=sr, mono=True, duration=max_dur_s)
    if len(y) < 32 or float(np.max(np.abs(y))) < 1e-6:
        return {
            "trimmed_dur_s": 0.0,
            "mfcc_vec": np.zeros(n_mfcc * 2, dtype=np.float32),
            "seq_vec": np.zeros(seq_bins * n_mfcc, dtype=np.float32),
            "env": np.zeros(env_bins, dtype=np.float32),
        }

    y_trim, _ = librosa.effects.trim(y, top_db=30)
    if len(y_trim) < 256:
        y_trim = y

    trimmed_dur = float(len(y_trim) / sr)

    n_fft = min(1024, max(256, len(y_trim)))
    hop = max(64, n_fft // 4)
    mfcc = librosa.feature.mfcc(y=y_trim, sr=sr, n_mfcc=n_mfcc, n_fft=n_fft, hop_length=hop)
    m_mean = np.mean(mfcc, axis=1)
    m_std = np.std(mfcc, axis=1)
    vec = np.concatenate([m_mean, m_std]).astype(np.float32)
    v_norm = float(np.linalg.norm(vec))
    if v_norm > 1e-9:
        vec /= v_norm

    # Time-ordered MFCC sequence binned into seq_bins segments (mean-centered per coef to fight EQ offsets)
    t_edges = np.linspace(0, mfcc.shape[1], seq_bins + 1, dtype=int)
    seq_mat = np.zeros((seq_bins, n_mfcc), dtype=np.float32)
    for k in range(seq_bins):
        a, b = int(t_edges[k]), int(t_edges[k + 1])
        if b <= a:
            a = min(mfcc.shape[1] - 1, a)
            b = a + 1
        seq_mat[k] = np.mean(mfcc[:, a:b], axis=1)
    seq_mat -= np.mean(seq_mat, axis=0, keepdims=True)
    seq_vec = seq_mat.reshape(-1)
    s_norm = float(np.linalg.norm(seq_vec))
    if s_norm > 1e-9:
        seq_vec /= s_norm

    # 64-bin L2-normalized RMS envelope of trimmed clip
    edges = np.linspace(0, len(y_trim), env_bins + 1, dtype=int)
    env = np.zeros(env_bins, dtype=np.float32)
    for k in range(env_bins):
        seg = y_trim[edges[k] : edges[k + 1]]
        if len(seg):
            env[k] = float(np.sqrt(np.mean(seg * seg)))
    e_norm = float(np.linalg.norm(env))
    if e_norm > 1e-9:
        env /= e_norm

    return {
        "trimmed_dur_s": round(trimmed_dur, 4),
        "mfcc_vec": vec,
        "seq_vec": seq_vec,
        "env": env,
    }


def _max_lag_corr(a: np.ndarray, b: np.ndarray, max_lag: int = 3) -> float:
    """Compute maximum normalized cross-correlation across small temporal bin shifts."""
    if len(a) == 0 or len(b) == 0:
        return 0.0
    na = float(np.linalg.norm(a))
    nb = float(np.linalg.norm(b))
    if na < 1e-9 or nb < 1e-9:
        return 0.0
    a_n = a / na
    b_n = b / nb
    best = float(np.dot(a_n, b_n))
    n = len(a_n)
    for lag in range(1, max_lag + 1):
        if lag < n:
            c1 = float(np.dot(a_n[lag:], b_n[: n - lag]))
            c2 = float(np.dot(a_n[: n - lag], b_n[lag:]))
            if c1 > best:
                best = c1
            if c2 > best:
                best = c2
    return best


def is_acoustic_duplicate(
    fp_a: dict[str, Any],
    fp_b: dict[str, Any],
    *,
    mfcc_thresh: float = 0.96,
    seq_thresh: float = 0.92,
    env_thresh: float = 0.90,
    dur_tol_ratio: float = 0.08,
    dur_tol_min_s: float = 0.10,
) -> tuple[bool, float]:
    """Return (is_dup, blended_similarity_score) requiring duration, temporal sequence, and envelope match."""
    dur_a = float(fp_a.get("trimmed_dur_s", 0.0))
    dur_b = float(fp_b.get("trimmed_dur_s", 0.0))
    if dur_a <= 0.0 or dur_b <= 0.0:
        return False, 0.0

    max_dur = max(dur_a, dur_b, 0.1)
    tol = max(dur_tol_min_s, dur_tol_ratio * max_dur)
    if abs(dur_a - dur_b) > tol:
        return False, 0.0

    va = np.asarray(fp_a["mfcc_vec"], dtype=np.float32)
    vb = np.asarray(fp_b["mfcc_vec"], dtype=np.float32)
    mfcc_sim = float(np.dot(va, vb))

    sa = np.asarray(fp_a.get("seq_vec", va), dtype=np.float32)
    sb = np.asarray(fp_b.get("seq_vec", vb), dtype=np.float32)
    seq_sim = float(np.dot(sa, sb)) if len(sa) == len(sb) else mfcc_sim

    ea = np.asarray(fp_a["env"], dtype=np.float32)
    eb = np.asarray(fp_b["env"], dtype=np.float32)
    env_sim = _max_lag_corr(ea, eb, max_lag=3)

    blended = round(0.5 * seq_sim + 0.3 * env_sim + 0.2 * mfcc_sim, 4)
    is_dup = bool(mfcc_sim >= mfcc_thresh and seq_sim >= seq_thresh and env_sim >= env_thresh)
    return is_dup, blended


def _kebab_filename(path: pathlib.Path) -> str:
    stem = re.sub(r"[^a-z0-9]+", "-", path.stem.lower()).strip("-") or "sfx"
    return f"{stem}{path.suffix.lower()}"


def dedup_staging_folder(
    staging_dir: str | pathlib.Path,
    library_root: str | pathlib.Path,
    dest_dir: str | pathlib.Path,
    *,
    report_path: str | pathlib.Path | None = None,
    mfcc_thresh: float = 0.96,
    seq_thresh: float = 0.92,
    env_thresh: float = 0.90,
    remove_staging_files: bool = True,
) -> dict[str, Any]:
    """Deduplicate staged audio against existing library_root and move unique files to dest_dir."""
    stg = pathlib.Path(staging_dir)
    lib = pathlib.Path(library_root)
    dst = pathlib.Path(dest_dir)
    dst.mkdir(parents=True, exist_ok=True)

    existing_hashes: dict[str, str] = {}
    existing_fps: list[tuple[str, dict[str, Any]]] = []

    if lib.exists():
        for p in sorted(lib.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in AUDIO_EXTS:
                continue
            try:
                rel_parts = p.relative_to(lib).parts
            except ValueError:
                rel_parts = p.parts
            if rel_parts and rel_parts[0].startswith("_"):
                continue
            try:
                h = compute_sha256(p)
                existing_hashes.setdefault(h, str(p))
                fp = compute_acoustic_fingerprint(p)
                if fp["trimmed_dur_s"] > 0.0:
                    existing_fps.append((str(p), fp))
            except Exception:
                continue

    kept: list[dict[str, Any]] = []
    skipped_exact: list[dict[str, Any]] = []
    skipped_acoustic: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []

    staged_files = sorted(
        p for p in stg.rglob("*") if p.is_file() and p.suffix.lower() in AUDIO_EXTS
    )
    for src in staged_files:
        try:
            h = compute_sha256(src)
        except Exception as exc:
            errors.append({"file": str(src), "error": str(exc)})
            continue

        if h in existing_hashes:
            skipped_exact.append({
                "staged_file": src.name,
                "matched_file": existing_hashes[h],
                "sha256": h,
            })
            if remove_staging_files:
                src.unlink(missing_ok=True)
            continue

        try:
            fp = compute_acoustic_fingerprint(src)
        except Exception as exc:
            errors.append({"file": str(src), "error": str(exc)})
            continue

        matched_ref: str | None = None
        best_sim = 0.0
        if fp["trimmed_dur_s"] > 0.0:
            for ref_path, ref_fp in existing_fps:
                dup, sim = is_acoustic_duplicate(
                    fp,
                    ref_fp,
                    mfcc_thresh=mfcc_thresh,
                    seq_thresh=seq_thresh,
                    env_thresh=env_thresh,
                )
                if dup and sim > best_sim:
                    best_sim = sim
                    matched_ref = ref_path

        if matched_ref is not None:
            skipped_acoustic.append({
                "staged_file": src.name,
                "matched_file": matched_ref,
                "similarity": best_sim,
                "trimmed_dur_s": fp["trimmed_dur_s"],
            })
            if remove_staging_files:
                src.unlink(missing_ok=True)
            continue

        clean_name = _kebab_filename(src)
        out_path = dst / clean_name
        if out_path.exists():
            out_path = dst / f"{out_path.stem}-{h[:6]}{out_path.suffix}"
        if remove_staging_files:
            shutil.move(str(src), str(out_path))
        else:
            shutil.copy2(str(src), str(out_path))

        existing_hashes[h] = str(out_path)
        if fp["trimmed_dur_s"] > 0.0:
            existing_fps.append((str(out_path), fp))
        kept.append({
            "staged_file": src.name,
            "dest_file": str(out_path),
            "trimmed_dur_s": fp["trimmed_dur_s"],
            "sha256": h,
        })

    report = {
        "staging_dir": str(stg),
        "library_root": str(lib),
        "dest_dir": str(dst),
        "total_staged": len(staged_files),
        "kept_count": len(kept),
        "skipped_exact_count": len(skipped_exact),
        "skipped_acoustic_count": len(skipped_acoustic),
        "error_count": len(errors),
        "kept": kept,
        "skipped_exact": skipped_exact,
        "skipped_acoustic": skipped_acoustic,
        "errors": errors,
    }
    if report_path is not None:
        rp = pathlib.Path(report_path)
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description="Dual SHA-256 + temporal acoustic deduplication for staged SFX packs.")
    ap.add_argument("--staging", required=True, help="Staging directory containing candidate audio files")
    ap.add_argument("--library", default=r"D:\Clip\Edit\Sound", help="Existing sound library root")
    ap.add_argument("--dest", required=True, help="Destination directory for unique kept audio files")
    ap.add_argument("--report", default=None, help="Optional output JSON report path")
    ap.add_argument("--mfcc-thresh", type=float, default=0.96)
    ap.add_argument("--seq-thresh", type=float, default=0.92)
    ap.add_argument("--env-thresh", type=float, default=0.90)
    ap.add_argument("--keep-staging", action="store_true", help="Copy instead of moving staged files")
    args = ap.parse_args()

    res = dedup_staging_folder(
        args.staging,
        args.library,
        args.dest,
        report_path=args.report,
        mfcc_thresh=args.mfcc_thresh,
        seq_thresh=args.seq_thresh,
        env_thresh=args.env_thresh,
        remove_staging_files=not args.keep_staging,
    )
    print(json.dumps({
        "total_staged": res["total_staged"],
        "kept_count": res["kept_count"],
        "skipped_exact_count": res["skipped_exact_count"],
        "skipped_acoustic_count": res["skipped_acoustic_count"],
        "error_count": res["error_count"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
