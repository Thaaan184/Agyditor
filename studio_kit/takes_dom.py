"""Zero-Bloat Local DOM-for-Video, Silence/Filler Detection & Micro-Fade Rough-Cut (Studio v11).

Brings the token-efficient `takes_packed.md` + `timeline_view.png` + `30ms` cut micro-fade
pattern 100% offline to Drive D: using already-installed faster-whisper (int8), librosa,
matplotlib, OpenCV, and bin/ffmpeg.exe with zero cloud API costs.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import re
import shutil
import subprocess
import tempfile
from typing import Any

import cv2
import librosa
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
FFMPEG = str(ROOT / "bin" / "ffmpeg.exe")
FFPROBE = str(ROOT / "bin" / "ffprobe.exe")

DEFAULT_FILLER_WORDS = {
    "um",
    "umm",
    "uh",
    "uhh",
    "erm",
    "hmm",
    "eh",
    "ehh",
    "ee",
    "eee",
    "anu",
    "em",
    "emm",
}


def detect_optional_accelerators() -> dict[str, Any]:
    """Inspect which optional or core local speech/cut accelerators are available."""
    return {
        "faster_whisper": importlib.util.find_spec("faster_whisper") is not None,
        "librosa": importlib.util.find_spec("librosa") is not None,
        "whisperx": importlib.util.find_spec("whisperx") is not None,
        "auto_editor": shutil.which("auto-editor") is not None,
        "ffmpeg": pathlib.Path(FFMPEG).exists() or (shutil.which("ffmpeg") is not None),
    }


def probe_media(path: str | pathlib.Path) -> dict[str, Any]:
    """Probe resolution, fps, duration, and audio presence via ffprobe."""
    p = pathlib.Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Media file not found: {p}")
    res = subprocess.run(
        [
            FFPROBE,
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,width,height,r_frame_rate,avg_frame_rate:format=duration",
            "-of",
            "json",
            str(p),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    info = json.loads(res.stdout)
    streams = info.get("streams") or []
    vstream = next((s for s in streams if s.get("codec_type") == "video"), {})
    astream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    rate_str = vstream.get("avg_frame_rate") or vstream.get("r_frame_rate") or "30/1"
    if "/" in rate_str:
        num, den = rate_str.split("/", 1)
        fps = float(num) / max(1.0, float(den))
    else:
        fps = float(rate_str)
    dur = float((info.get("format") or {}).get("duration") or 0.0)
    return {
        "path": str(p.resolve()),
        "width": int(vstream.get("width") or 1920),
        "height": int(vstream.get("height") or 1080),
        "fps": round(fps, 3),
        "duration_s": round(dur, 4),
        "has_audio": astream is not None,
    }


def extract_mono_wav(
    video_path: str | pathlib.Path,
    out_wav: str | pathlib.Path,
    *,
    sr: int = 16000,
) -> pathlib.Path:
    """Extract 16kHz mono PCM WAV from video or audio file using bin/ffmpeg.exe."""
    src = pathlib.Path(video_path)
    out = pathlib.Path(out_wav)
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            FFMPEG,
            "-y",
            "-v",
            "error",
            "-i",
            str(src),
            "-vn",
            "-ac",
            "1",
            "-ar",
            str(int(sr)),
            "-c:a",
            "pcm_s16le",
            str(out),
        ],
        check=True,
    )
    return out


def detect_speech_and_silence(
    wav_path: str | pathlib.Path,
    *,
    top_db: float = 28.0,
    min_silence_s: float = 0.45,
    pad_s: float = 0.08,
) -> dict[str, Any]:
    """Detect active speech keep_segments and removable silence_gaps using librosa."""
    y, sr = librosa.load(str(wav_path), sr=16000, mono=True)
    duration_s = float(len(y) / max(1, sr))
    if duration_s <= 0.0:
        return {
            "duration_s": 0.0,
            "keep_segments": [],
            "silence_gaps": [],
            "total_keep_s": 0.0,
            "total_silence_s": 0.0,
        }

    raw_intervals = librosa.effects.split(y, top_db=float(top_db), frame_length=1024, hop_length=256)
    active_sec = [[float(s) / sr, float(e) / sr] for s, e in raw_intervals if e > s]
    if not active_sec:
        return {
            "duration_s": round(duration_s, 3),
            "keep_segments": [],
            "silence_gaps": [{"t0": 0.0, "t1": round(duration_s, 3), "dur_s": round(duration_s, 3)}],
            "total_keep_s": 0.0,
            "total_silence_s": round(duration_s, 3),
        }

    merged: list[list[float]] = [active_sec[0]]
    for s, e in active_sec[1:]:
        if (s - merged[-1][1]) < float(min_silence_s):
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])

    padded: list[list[float]] = []
    for s, e in merged:
        ps = max(0.0, s - float(pad_s))
        pe = min(duration_s, e + float(pad_s))
        if padded and ps <= padded[-1][1] + 0.04:
            padded[-1][1] = max(padded[-1][1], pe)
        else:
            padded.append([ps, pe])

    keep_segments = [
        {"t0": round(s, 3), "t1": round(e, 3), "dur_s": round(e - s, 3)}
        for s, e in padded
        if (e - s) >= 0.08
    ]

    silence_gaps: list[dict[str, float]] = []
    cursor = 0.0
    for seg in keep_segments:
        if seg["t0"] - cursor >= float(min_silence_s) * 0.5:
            silence_gaps.append(
                {"t0": round(cursor, 3), "t1": round(seg["t0"], 3), "dur_s": round(seg["t0"] - cursor, 3)}
            )
        cursor = max(cursor, seg["t1"])
    if duration_s - cursor >= float(min_silence_s) * 0.5:
        silence_gaps.append(
            {"t0": round(cursor, 3), "t1": round(duration_s, 3), "dur_s": round(duration_s - cursor, 3)}
        )

    total_keep_s = round(sum(s["dur_s"] for s in keep_segments), 3)
    total_silence_s = round(max(0.0, duration_s - total_keep_s), 3)
    return {
        "duration_s": round(duration_s, 3),
        "keep_segments": keep_segments,
        "silence_gaps": silence_gaps,
        "total_keep_s": total_keep_s,
        "total_silence_s": total_silence_s,
    }


def transcribe_words_local(
    wav_path: str | pathlib.Path,
    *,
    model_size: str = "base",
    language: str | None = None,
    device: str = "auto",
    compute_type: str = "int8",
) -> list[dict[str, Any]]:
    """Run local faster-whisper with int8 quantization and word-level timestamps."""
    from faster_whisper import WhisperModel  # type: ignore

    model = WhisperModel(model_size, device=device, compute_type=compute_type)
    segments, _ = model.transcribe(str(wav_path), language=language, word_timestamps=True)
    out: list[dict[str, Any]] = []
    for seg in segments:
        for w in (getattr(seg, "words", None) or []):
            token = (w.word or "").strip()
            if token:
                out.append(
                    {
                        "word": token,
                        "start": round(float(w.start), 3),
                        "end": round(float(w.end), 3),
                        "prob": round(float(getattr(w, "probability", 1.0)), 3),
                    }
                )
    return out


def _norm_token(word: str) -> str:
    return re.sub(r"^[^a-zA-Z0-9]+|[^a-zA-Z0-9]+$", "", word or "").lower()


def analyze_take(
    video_path: str | pathlib.Path,
    *,
    words: list[dict[str, Any]] | None = None,
    work_dir: str | pathlib.Path | None = None,
    filler_words: set[str] | None = None,
    top_db: float = 28.0,
    min_silence_s: float = 0.45,
    pad_s: float = 0.08,
    transcribe_if_missing: bool = True,
    model_size: str = "base",
    language: str | None = None,
) -> dict[str, Any]:
    """Analyze a raw take into silence gaps, keep segments, and filler-tagged word DOM."""
    src = pathlib.Path(video_path)
    meta = probe_media(src)
    wdir = pathlib.Path(work_dir) if work_dir else pathlib.Path(tempfile.mkdtemp(prefix="agy_dom_"))
    wdir.mkdir(parents=True, exist_ok=True)
    wav_path = wdir / f"{src.stem}_16k.wav"

    if meta["has_audio"]:
        extract_mono_wav(src, wav_path, sr=16000)
        vad = detect_speech_and_silence(wav_path, top_db=top_db, min_silence_s=min_silence_s, pad_s=pad_s)
    else:
        wav_path = None
        vad = {
            "duration_s": meta["duration_s"],
            "keep_segments": [{"t0": 0.0, "t1": meta["duration_s"], "dur_s": meta["duration_s"]}],
            "silence_gaps": [],
            "total_keep_s": meta["duration_s"],
            "total_silence_s": 0.0,
        }

    raw_words = words
    if raw_words is None and transcribe_if_missing and wav_path is not None:
        raw_words = transcribe_words_local(wav_path, model_size=model_size, language=language)
    raw_words = raw_words or []

    fill_set = {w.lower() for w in (filler_words or DEFAULT_FILLER_WORDS)}
    tagged_words: list[dict[str, Any]] = []
    filler_hits: list[dict[str, Any]] = []
    for item in raw_words:
        wtxt = str(item.get("word", "")).strip()
        ws = round(float(item.get("start", 0.0)), 3)
        we = round(float(item.get("end", ws)), 3)
        is_filler = _norm_token(wtxt) in fill_set
        entry = {
            "word": wtxt,
            "start": ws,
            "end": we,
            "prob": round(float(item.get("prob", 1.0)), 3),
            "is_filler": is_filler,
        }
        tagged_words.append(entry)
        if is_filler:
            filler_hits.append(entry)

    return {
        "take_id": src.stem,
        "media": meta,
        "wav_path": str(wav_path.resolve()) if wav_path else None,
        "words": tagged_words,
        "filler_hits": filler_hits,
        "silence_gaps": vad["silence_gaps"],
        "keep_segments": vad["keep_segments"],
        "total_keep_s": vad["total_keep_s"],
        "total_silence_s": vad["total_silence_s"],
    }


def build_takes_packed_md(
    takes: list[dict[str, Any]],
    out_md: str | pathlib.Path | None = None,
) -> str:
    """Build compact token-efficient takes_packed.md DOM interleaving words, gaps, and fillers."""
    lines = [
        "# Takes Packed DOM (Local Speech + Silence Map)",
        "",
        "Generated 100% locally via faster-whisper + librosa. Inspect `[GAP ...]` and `[FILLER ...]` markers before running `render_rough_cut`.",
        "",
    ]
    for idx, take in enumerate(takes, 1):
        tid = take.get("take_id", f"take_{idx}")
        meta = take.get("media") or {}
        gaps = sorted(take.get("silence_gaps") or [], key=lambda g: float(g["t0"]))
        words = sorted(take.get("words") or [], key=lambda w: float(w["start"]))
        keeps = take.get("keep_segments") or []

        lines.extend(
            [
                f"## Take {idx}: `{tid}` ({meta.get('width', 0)}x{meta.get('height', 0)} @ {meta.get('fps', 30)}fps, {meta.get('duration_s', 0)}s)",
                f"- **Keep vs Silence:** `{take.get('total_keep_s', 0)}s` active / `{take.get('total_silence_s', 0)}s` silence (`{len(gaps)}` gaps, `{len(take.get('filler_hits') or [])}` filler hits)",
                "",
                "### Annotated Word & Gap Stream",
                "",
            ]
        )

        stream_parts: list[str] = []
        gap_idx = 0
        for w in words:
            ws = float(w["start"])
            while gap_idx < len(gaps) and float(gaps[gap_idx]["t1"]) <= ws + 0.05:
                g = gaps[gap_idx]
                stream_parts.append(f"[GAP {g['dur_s']:.2f}s @ {g['t0']:.2f}-{g['t1']:.2f}s]")
                gap_idx += 1
            if w.get("is_filler"):
                stream_parts.append(f"[FILLER: \"{w['word']}\" @ {ws:.2f}s]")
            else:
                stream_parts.append(f"{w['word']}({ws:.2f})")
        while gap_idx < len(gaps):
            g = gaps[gap_idx]
            stream_parts.append(f"[GAP {g['dur_s']:.2f}s @ {g['t0']:.2f}-{g['t1']:.2f}s]")
            gap_idx += 1

        lines.append(" ".join(stream_parts) if stream_parts else "(no words detected; inspect silence_gaps below)")
        lines.extend(
            [
                "",
                "### Candidate Keep Segments",
                "",
                "| Seg | Start | End | Duration |",
                "| :--- | :--- | :--- | :--- |",
            ]
        )
        for s_idx, seg in enumerate(keeps, 1):
            lines.append(f"| keep_{s_idx:02d} | {seg['t0']:.2f}s | {seg['t1']:.2f}s | {seg['dur_s']:.2f}s |")
        lines.append("")

    content = "\n".join(lines).rstrip() + "\n"
    if out_md is not None:
        out_p = pathlib.Path(out_md)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(content, encoding="utf-8")
    return content


def render_timeline_view(
    video_path: str | pathlib.Path,
    out_png: str | pathlib.Path,
    *,
    t_start: float = 0.0,
    t_end: float | None = None,
    words: list[dict[str, Any]] | None = None,
    silence_gaps: list[dict[str, Any]] | None = None,
    filler_hits: list[dict[str, Any]] | None = None,
    num_thumbs: int = 8,
    wav_path: str | pathlib.Path | None = None,
) -> dict[str, Any]:
    """Render an on-demand composite PNG showing filmstrip thumbnails, waveform, silence gaps, and word markers."""
    src = pathlib.Path(video_path)
    meta = probe_media(src)
    dur = float(meta["duration_s"])
    s0 = max(0.0, float(t_start))
    s1 = min(dur, float(t_end)) if t_end is not None else dur
    if s1 <= s0:
        s1 = max(s0 + 0.1, dur)

    temp_wav: pathlib.Path | None = None
    if wav_path is None and meta["has_audio"]:
        tmp_dir = pathlib.Path(tempfile.mkdtemp(prefix="agy_tlv_"))
        temp_wav = tmp_dir / "audio.wav"
        extract_mono_wav(src, temp_wav, sr=8000)
        wav_src = temp_wav
    else:
        wav_src = pathlib.Path(wav_path) if wav_path else None

    thumbs: list[tuple[float, np.ndarray]] = []
    n_t = max(2, int(num_thumbs))
    cap = cv2.VideoCapture(str(src))
    try:
        for i in range(n_t):
            t_pick = s0 + (s1 - s0) * (i + 0.5) / n_t
            cap.set(cv2.CAP_PROP_POS_MSEC, t_pick * 1000.0)
            ok, frame = cap.read()
            if ok and frame is not None:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                th = 110
                tw = max(62, int(round(th * rgb.shape[1] / max(1, rgb.shape[0]))))
                thumbs.append((t_pick, cv2.resize(rgb, (tw, th), interpolation=cv2.INTER_AREA)))
    finally:
        cap.release()

    y_wave = np.zeros(200, dtype=np.float32)
    t_wave = np.linspace(s0, s1, 200)
    if wav_src and wav_src.exists():
        y, sr = librosa.load(str(wav_src), sr=8000, mono=True)
        i0 = max(0, min(len(y) - 1, int(round(s0 * sr))))
        i1 = max(i0 + 1, min(len(y), int(round(s1 * sr))))
        seg_y = y[i0:i1]
        if len(seg_y) > 0:
            bins = 400
            chunks = np.array_split(seg_y, min(bins, len(seg_y)))
            y_wave = np.array([float(np.max(np.abs(c))) if len(c) else 0.0 for c in chunks], dtype=np.float32)
            t_wave = np.linspace(s0, s1, len(y_wave))

    if temp_wav and temp_wav.exists():
        shutil.rmtree(temp_wav.parent, ignore_errors=True)

    fig = plt.figure(figsize=(14, 5.2), dpi=130, facecolor="#18181B")
    gs = fig.add_gridspec(2, 1, height_ratios=[1.1, 1.4], hspace=0.22)

    ax_top = fig.add_subplot(gs[0])
    ax_top.set_facecolor("#18181B")
    ax_top.set_xlim(s0, s1)
    ax_top.set_ylim(0, 1)
    ax_top.set_yticks([])
    ax_top.set_xticks([])
    ax_top.set_title(
        f"Timeline View: {src.name} [{s0:.2f}s to {s1:.2f}s]",
        color="#F8FAFC",
        fontsize=11,
        fontweight="bold",
        loc="left",
    )
    span_w = (s1 - s0) / max(1, len(thumbs))
    for i, (t_pick, rgb) in enumerate(thumbs):
        x_a = s0 + i * span_w
        x_b = x_a + span_w
        ax_top.imshow(rgb, extent=[x_a, x_b, 0.05, 0.92], aspect="auto")
        ax_top.text(
            x_a + span_w * 0.05,
            0.09,
            f"{t_pick:.2f}s",
            color="#F8FAFC",
            fontsize=7.5,
            bbox={"facecolor": "#18181B", "alpha": 0.78, "edgecolor": "none", "pad": 1.5},
        )

    ax_bot = fig.add_subplot(gs[1])
    ax_bot.set_facecolor("#F4EFE6")
    ax_bot.fill_between(t_wave, -y_wave, y_wave, color="#1B3B2B", alpha=0.85, label="Audio Envelope")

    for gap in (silence_gaps or []):
        g0 = max(s0, float(gap.get("t0", 0.0)))
        g1 = min(s1, float(gap.get("t1", 0.0)))
        if g1 > g0:
            ax_bot.axvspan(g0, g1, color="#DC2626", alpha=0.22)
            ax_bot.text((g0 + g1) * 0.5, 0.78, "GAP", color="#991B1B", fontsize=7.5, ha="center", fontweight="bold")

    for fil in (filler_hits or []):
        f0 = float(fil.get("start", 0.0))
        f1 = max(f0 + 0.08, float(fil.get("end", f0 + 0.08)))
        if s0 <= f0 <= s1:
            ax_bot.axvspan(f0, f1, color="#D97706", alpha=0.35)
            ax_bot.text(f0, -0.82, str(fil.get("word", "")), color="#92400E", fontsize=7.5, ha="center", fontweight="bold")

    visible_words = [w for w in (words or []) if s0 <= float(w.get("start", 0.0)) <= s1]
    stride = max(1, len(visible_words) // 18)
    for idx, w in enumerate(visible_words[::stride]):
        wt = float(w["start"])
        y_pos = 0.52 if (idx % 2 == 0) else -0.52
        ax_bot.text(wt, y_pos, str(w.get("word", "")), color="#18181B", fontsize=7.2, ha="center", va="center")

    ax_bot.set_xlim(s0, s1)
    ax_bot.set_ylim(-1.05, 1.05)
    ax_bot.set_xlabel("Time (s)", color="#F8FAFC", fontsize=9)
    ax_bot.tick_params(colors="#F8FAFC", labelsize=8)

    out_p = pathlib.Path(out_png)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(str(out_p), bbox_inches="tight", facecolor="#18181B")
    plt.close(fig)

    return {
        "out_png": str(out_p.resolve()),
        "t_start": round(s0, 3),
        "t_end": round(s1, 3),
        "thumbs": len(thumbs),
    }


def render_rough_cut(
    video_path: str | pathlib.Path,
    keep_segments: list[Any],
    out_mp4: str | pathlib.Path,
    *,
    audio_fade_s: float = 0.03,
) -> dict[str, Any]:
    """Trim and concatenate kept intervals with clean 30ms audio micro-fades at cut seams."""
    src = pathlib.Path(video_path)
    meta = probe_media(src)
    segs: list[tuple[float, float]] = []
    for item in keep_segments:
        if isinstance(item, dict):
            t0, t1 = float(item["t0"]), float(item["t1"])
        else:
            t0, t1 = float(item[0]), float(item[1])
        if t1 > t0 + 0.02:
            segs.append((round(t0, 4), round(t1, 4)))
    if not segs:
        raise ValueError("keep_segments must contain at least one valid [t0, t1] segment.")

    fade = max(0.0, float(audio_fade_s))
    filter_parts: list[str] = []
    concat_inputs: list[str] = []

    for i, (t0, t1) in enumerate(segs):
        dur = t1 - t0
        filter_parts.append(f"[0:v]trim=start={t0}:end={t1},setpts=PTS-STARTPTS[v{i}]")
        concat_inputs.append(f"[v{i}]")
        if meta["has_audio"]:
            achain = f"[0:a]atrim=start={t0}:end={t1},asetpts=PTS-STARTPTS"
            if fade > 0.002 and dur > (2.2 * fade):
                fade_out_st = max(fade, dur - fade)
                achain += f",afade=t=in:st=0:d={fade:.4f},afade=t=out:st={fade_out_st:.4f}:d={fade:.4f}"
            achain += f"[a{i}]"
            filter_parts.append(achain)
            concat_inputs.append(f"[a{i}]")

    if meta["has_audio"]:
        filter_parts.append(f"{''.join(concat_inputs)}concat=n={len(segs)}:v=1:a=1[vout][aout]")
    else:
        filter_parts.append(f"{''.join(concat_inputs)}concat=n={len(segs)}:v=1:a=0[vout]")

    out_p = pathlib.Path(out_mp4)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        FFMPEG,
        "-y",
        "-v",
        "error",
        "-i",
        str(src),
        "-filter_complex",
        ";".join(filter_parts),
        "-map",
        "[vout]",
    ]
    if meta["has_audio"]:
        cmd.extend(["-map", "[aout]", "-c:a", "aac", "-b:a", "192k"])
    cmd.extend(["-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p", str(out_p)])
    subprocess.run(cmd, check=True)

    out_meta = probe_media(out_p)
    return {
        "out_mp4": str(out_p.resolve()),
        "input_duration_s": meta["duration_s"],
        "output_duration_s": out_meta["duration_s"],
        "removed_s": round(max(0.0, float(meta["duration_s"]) - float(out_meta["duration_s"])), 3),
        "segment_count": len(segs),
        "audio_fade_s": fade,
    }


def _main() -> None:
    parser = argparse.ArgumentParser(description="AGY Local Rough-Cut & DOM-for-Video (takes_dom.py)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("accelerators", help="Report available speech and rough-cut accelerators")

    p_pack = sub.add_parser("pack", help="Analyze video take(s) and write takes_packed.md")
    p_pack.add_argument("videos", nargs="+")
    p_pack.add_argument("--out-md", default="takes_packed.md")
    p_pack.add_argument("--out-json", default=None)
    p_pack.add_argument("--model", default="base")
    p_pack.add_argument("--language", default=None)
    p_pack.add_argument("--no-transcribe", action="store_true")

    p_tlv = sub.add_parser("timeline-view", help="Render timeline_view.png with filmstrip and waveform")
    p_tlv.add_argument("video")
    p_tlv.add_argument("out_png")
    p_tlv.add_argument("--t-start", type=float, default=0.0)
    p_tlv.add_argument("--t-end", type=float, default=None)
    p_tlv.add_argument("--thumbs", type=int, default=8)

    p_cut = sub.add_parser("rough-cut", help="Render rough-cut MP4 from take_analysis JSON or keep_segments JSON")
    p_cut.add_argument("video")
    p_cut.add_argument("segments_json")
    p_cut.add_argument("out_mp4")
    p_cut.add_argument("--fade-s", type=float, default=0.03)

    args = parser.parse_args()
    if args.cmd == "accelerators":
        print(json.dumps(detect_optional_accelerators(), indent=2))
    elif args.cmd == "pack":
        analyzed = [
            analyze_take(v, model_size=args.model, language=args.language, transcribe_if_missing=not args.no_transcribe)
            for v in args.videos
        ]
        build_takes_packed_md(analyzed, args.out_md)
        if args.out_json:
            pathlib.Path(args.out_json).write_text(json.dumps(analyzed, indent=2), encoding="utf-8")
        print(json.dumps({"out_md": str(pathlib.Path(args.out_md).resolve()), "takes": len(analyzed)}, indent=2))
    elif args.cmd == "timeline-view":
        res = render_timeline_view(args.video, args.out_png, t_start=args.t_start, t_end=args.t_end, num_thumbs=args.thumbs)
        print(json.dumps(res, indent=2))
    else:
        payload = json.loads(pathlib.Path(args.segments_json).read_text(encoding="utf-8"))
        segs = payload["keep_segments"] if isinstance(payload, dict) and "keep_segments" in payload else payload
        res = render_rough_cut(args.video, segs, args.out_mp4, audio_fade_s=args.fade_s)
        print(json.dumps(res, indent=2))


if __name__ == "__main__":
    _main()
