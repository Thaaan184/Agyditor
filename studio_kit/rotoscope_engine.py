"""Local Commercial-Safe Video Rotoscoping & Matting Engine for GTX 1650 (4 GB VRAM).

Implements a zero-cloud, zero-credit 2-engine rotoscoping stack on Drive D:
1. RobustVideoMatting (RVM MobileNetV3, GPL-3.0, FP16 CUDA): ultra-fast (<1.5 GB VRAM)
   continuous alpha matting with 4-layer ConvGRU temporal stability for human subjects,
   preserving hair & motion blur without flicker.
2. SAM 2.1 Hiera Tiny (Apache-2.0, torch.float16 + CPU offload + 45-frame chunking):
   arbitrary-object video segmentation (<2 GB VRAM on GTX 1650 Turing) refined via
   pure OpenCV Guided Filter edge feathering so binary masks hug hair/edges cleanly.
3. Auto-dispatches GPU inference cleanly into tools/roto_venv/Scripts/python.exe when called
   from the workspace CPU Python environment, keeping C: clean via tools/roto_cache/.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import subprocess
import sys
import time
from typing import Any

import cv2
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
FFMPEG = str(ROOT / "bin" / "ffmpeg.exe")
FFPROBE = str(ROOT / "bin" / "ffprobe.exe")
ROTO_VENV_PY = ROOT / "tools" / "roto_venv" / "Scripts" / "python.exe"
ROTO_CACHE_DIR = ROOT / "tools" / "roto_cache"
RVM_REPO = "PeterL1n/RobustVideoMatting"
SAM2_MODEL_ID = "facebook/sam2.1-hiera-tiny"


def _d_env() -> dict[str, str]:
    env = os.environ.copy()
    for sub in ("pip", "torch", "hf", "tmp"):
        (ROTO_CACHE_DIR / sub).mkdir(parents=True, exist_ok=True)
    env["PIP_CACHE_DIR"] = str(ROTO_CACHE_DIR / "pip")
    env["TORCH_HOME"] = str(ROTO_CACHE_DIR / "torch")
    env["HF_HOME"] = str(ROTO_CACHE_DIR / "hf")
    env["TMP"] = str(ROTO_CACHE_DIR / "tmp")
    env["TEMP"] = str(ROTO_CACHE_DIR / "tmp")
    env["PYTHONUTF8"] = "1"
    return env


def route_rotoscope(
    subject_type: str = "human",
    *,
    multi_person: bool = False,
    hair_priority: bool = True,
    commercial: bool = True,
) -> dict[str, Any]:
    """Select the optimal commercial-safe local rotoscoping engine for GTX 1650 (4 GB VRAM)."""
    st = (subject_type or "human").strip().lower()
    if st in ("human", "person", "speaker", "talking_head", "portrait") and not multi_person:
        return {
            "subject_type": st,
            "engine": "rvm_mobilenetv3",
            "license": "GPL-3.0",
            "max_vram_gb": 1.5,
            "temporal_memory": "4-layer ConvGRU",
            "hair_matte": "continuous_alpha",
            "commercial_safe": True,
            "reason": "Single human subject runs fastest (<1.5 GB VRAM) with smooth hair alpha and zero temporal flicker.",
        }
    return {
        "subject_type": st,
        "engine": "sam2_1_hiera_tiny",
        "license": "Apache-2.0",
        "max_vram_gb": 2.0,
        "temporal_memory": "7-frame memory bank (45f CPU-offloaded chunks)",
        "edge_refinement": "guided_filter" if hair_priority else "feather",
        "commercial_safe": bool(commercial),
        "reason": "Promptable object/multi-person tracking in float16 + CPU offload + Guided Filter edge smoothing.",
    }


def refine_mask_guided(
    frame_bgr: np.ndarray,
    mask_u8: np.ndarray,
    *,
    radius: int = 6,
    eps: float = 1e-3,
    feather_px: float = 0.8,
) -> np.ndarray:
    """Apply fast OpenCV Guided Filter inside morphological edge band to turn hard masks into clean alpha mattes."""
    m = mask_u8
    if m.ndim == 3:
        m = m[:, :, 0]
    h, w = frame_bgr.shape[:2]
    if m.shape[:2] != (h, w):
        m = cv2.resize(m, (w, h), interpolation=cv2.INTER_LINEAR)

    # Grayscale normalized luminance guidance I in [0, 1] and mask signal p in [0, 1]
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    p = (m.astype(np.float32) / 255.0)
    k = max(3, int(radius) * 2 + 1)
    ksize = (k, k)

    mean_i = cv2.boxFilter(gray, cv2.CV_32F, ksize)
    mean_p = cv2.boxFilter(p, cv2.CV_32F, ksize)
    corr_ip = cv2.boxFilter(gray * p, cv2.CV_32F, ksize)
    corr_ii = cv2.boxFilter(gray * gray, cv2.CV_32F, ksize)

    cov_ip = corr_ip - mean_i * mean_p
    var_i = np.maximum(0.0, corr_ii - mean_i * mean_i)
    a = cov_ip / (var_i + float(eps))
    b = mean_p - a * mean_i

    mean_a = cv2.boxFilter(a, cv2.CV_32F, ksize)
    mean_b = cv2.boxFilter(b, cv2.CV_32F, ksize)
    q = np.clip(mean_a * gray + mean_b, 0.0, 1.0)

    # Keep interior solidly opaque (255) and far exterior solidly 0; apply Guided Filter along edge band
    band_k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    bin_mask = (m > 127).astype(np.uint8) * 255
    dil = cv2.dilate(bin_mask, band_k)
    ero = cv2.erode(bin_mask, band_k)
    in_band = (dil > 0) & (ero == 0)

    out = np.where(ero > 0, 1.0, 0.0).astype(np.float32)
    out[in_band] = q[in_band]
    if feather_px > 0.25:
        out = cv2.GaussianBlur(out, (0, 0), sigmaX=float(feather_px), sigmaY=float(feather_px))
    return np.clip(np.round(out * 255.0), 0, 255).astype(np.uint8)


def _probe_video(path: pathlib.Path) -> dict[str, Any]:
    res = subprocess.run(
        [
            FFPROBE,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,r_frame_rate,avg_frame_rate,nb_frames:format=duration",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    info = json.loads(res.stdout)
    st = (info.get("streams") or [{}])[0]
    rate_str = st.get("avg_frame_rate") or st.get("r_frame_rate") or "30/1"
    if "/" in rate_str:
        num, den = rate_str.split("/", 1)
        fps = float(num) / max(1.0, float(den))
    else:
        fps = float(rate_str)
    dur = float((info.get("format") or {}).get("duration") or 0.0)
    return {
        "width": int(st.get("width") or 1920),
        "height": int(st.get("height") or 1080),
        "fps": round(fps, 3),
        "duration_s": round(dur, 4),
    }


def make_click_grid_preview(
    video_path: str | pathlib.Path,
    out_jpg: str | pathlib.Path,
    *,
    frame_idx: int = 0,
    work_width: int = 960,
) -> dict[str, Any]:
    """Export frame_idx resized to work_width with labeled 80x60 coordinate grid for SAM 2.1 point picking."""
    src = pathlib.Path(video_path)
    out = pathlib.Path(out_jpg)
    out.parent.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(str(src))
    try:
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, int(frame_idx)))
        ok, im = cap.read()
        if not ok:
            raise RuntimeError(f"Could not read frame {frame_idx} from {src}")
    finally:
        cap.release()

    h0, w0 = im.shape[:2]
    ww = max(160, int(work_width))
    wh = max(90, int(round(h0 * ww / max(1, w0))))
    grid = cv2.resize(im, (ww, wh), interpolation=cv2.INTER_AREA)
    for x in range(0, ww, 80):
        cv2.line(grid, (x, 0), (x, wh), (0, 235, 255), 1)
        cv2.putText(grid, str(x), (x + 3, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 235, 255), 1, cv2.LINE_AA)
    for y in range(0, wh, 60):
        cv2.line(grid, (0, y), (ww, y), (0, 235, 255), 1)
        cv2.putText(grid, str(y), (3, max(12, y - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 235, 255), 1, cv2.LINE_AA)
    cv2.imwrite(str(out), grid, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
    return {"out_jpg": str(out.resolve()), "width": ww, "height": wh, "frame_idx": int(frame_idx)}


def _checker_composite_bgr(frame_bgr: np.ndarray, alpha_u8: np.ndarray) -> np.ndarray:
    h, w = frame_bgr.shape[:2]
    ys, xs = np.indices((h, w))
    sq = ((xs // 16) + (ys // 16)) % 2
    bg = np.where(sq[..., None] == 0, np.array([42, 46, 52], dtype=np.float32), np.array([72, 78, 86], dtype=np.float32))
    a = (alpha_u8.astype(np.float32) / 255.0)[..., None]
    comp = frame_bgr.astype(np.float32) * a + bg * (1.0 - a)
    return np.clip(comp, 0, 255).astype(np.uint8)


def _write_roto_qa_sheet(samples: list[tuple[str, np.ndarray, np.ndarray]], out_jpg: pathlib.Path) -> pathlib.Path:
    if not samples:
        raise ValueError("No QA samples to render")
    tw = 360
    sh, sw = samples[0][1].shape[:2]
    th = max(180, int(round(tw * sh / max(1, sw))))
    rows = []
    for label, bgr, alpha_u8 in samples:
        a3 = cv2.cvtColor(alpha_u8, cv2.COLOR_GRAY2BGR)
        comp = _checker_composite_bgr(bgr, alpha_u8)
        t_orig = cv2.resize(bgr, (tw, th), interpolation=cv2.INTER_AREA)
        t_alpha = cv2.resize(a3, (tw, th), interpolation=cv2.INTER_AREA)
        t_comp = cv2.resize(comp, (tw, th), interpolation=cv2.INTER_AREA)
        for tile, cap in ((t_orig, f"{label} Orig"), (t_alpha, f"{label} Alpha"), (t_comp, f"{label} Cutout")):
            cv2.rectangle(tile, (6, 6), (170, 30), (16, 16, 20), -1)
            cv2.putText(tile, cap, (12, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (245, 240, 232), 1, cv2.LINE_AA)
        gap = np.full((th, 8, 3), (24, 24, 27), dtype=np.uint8)
        rows.append(np.hstack([t_orig, gap, t_alpha, gap, t_comp]))
    vgap = np.full((8, rows[0].shape[1], 3), (24, 24, 27), dtype=np.uint8)
    stacked = rows[0]
    for r in rows[1:]:
        stacked = np.vstack([stacked, vgap, r])
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_jpg), stacked, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
    return out_jpg


class _VideoExportPipes:
    """Streams grayscale alpha matte MP4 and lossless RGBA alpha MOV via bin/ffmpeg.exe."""

    def __init__(self, out_dir: pathlib.Path, w: int, h: int, fps: float, *, export_matte_mp4: bool, export_alpha_mov: bool):
        self.matte_path = out_dir / "matte.mp4" if export_matte_mp4 else None
        self.alpha_mov_path = out_dir / "foreground_alpha.mov" if export_alpha_mov else None
        self.p_matte: subprocess.Popen[bytes] | None = None
        self.p_alpha: subprocess.Popen[bytes] | None = None

        if self.matte_path:
            self.p_matte = subprocess.Popen(
                [
                    FFMPEG, "-y", "-v", "error",
                    "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}", "-r", f"{fps}", "-i", "-",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p",
                    str(self.matte_path),
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
            )
        if self.alpha_mov_path:
            # PNG-in-MOV preserves exact 8-bit RGBA straight alpha reliably across WeftCut/DaVinci/Premiere/FFmpeg
            self.p_alpha = subprocess.Popen(
                [
                    FFMPEG, "-y", "-v", "error",
                    "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{w}x{h}", "-r", f"{fps}", "-i", "-",
                    "-c:v", "png", "-pix_fmt", "rgba",
                    str(self.alpha_mov_path),
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
            )

    def write(self, bgr: np.ndarray, alpha_u8: np.ndarray) -> None:
        if self.p_matte and self.p_matte.stdin:
            self.p_matte.stdin.write(alpha_u8.tobytes())
        if self.p_alpha and self.p_alpha.stdin:
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            rgba = np.dstack([rgb, alpha_u8])
            self.p_alpha.stdin.write(rgba.tobytes())

    def close(self) -> None:
        for name, proc in (("matte_mp4", self.p_matte), ("foreground_alpha_mov", self.p_alpha)):
            if proc is None:
                continue
            if proc.stdin:
                proc.stdin.close()
            err = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
            rc = proc.wait()
            if rc != 0:
                raise RuntimeError(f"FFmpeg {name} encode failed ({rc}): {err}")


def _cuda_ready_here() -> bool:
    try:
        import torch

        return bool(torch.cuda.is_available())
    except Exception:
        return False


def _dispatch_to_roto_venv(args_list: list[str]) -> dict[str, Any]:
    if not ROTO_VENV_PY.exists():
        raise RuntimeError(f"Missing CUDA venv at {ROTO_VENV_PY}. Setup tools/roto_venv first.")
    cmd = [str(ROTO_VENV_PY), str(pathlib.Path(__file__).resolve()), *args_list]
    res = subprocess.run(cmd, env=_d_env(), capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"roto_venv inference failed ({res.returncode}):\n{res.stderr}\n{res.stdout}")
    out_txt = res.stdout.strip()
    # Extract trailing JSON object cleanly in case hub prints progress lines
    idx = out_txt.rfind("{")
    if idx == -1:
        raise RuntimeError(f"Expected JSON output from roto_venv, got:\n{out_txt}")
    return json.loads(out_txt[idx:])


def run_rvm_matting(
    video_path: str | pathlib.Path,
    out_dir: str | pathlib.Path,
    *,
    start_s: float = 0.0,
    dur_s: float | None = None,
    downsample_ratio: float = 0.30,
    export_alpha_mov: bool = True,
    export_matte_mp4: bool = True,
    export_qa_sheet: bool = True,
) -> dict[str, Any]:
    """Run temporal human video matting with RVM MobileNetV3 in CUDA float16 (<1.5 GB VRAM)."""
    src = pathlib.Path(video_path).resolve()
    odir = pathlib.Path(out_dir).resolve()
    if not _cuda_ready_here() and ROTO_VENV_PY.exists() and pathlib.Path(sys.executable).resolve() != ROTO_VENV_PY.resolve():
        cli_args = [
            "rvm", str(src), str(odir),
            "--start-s", str(start_s),
            "--downsample", str(downsample_ratio),
        ]
        if dur_s is not None:
            cli_args.extend(["--dur-s", str(dur_s)])
        if not export_alpha_mov:
            cli_args.append("--no-alpha-mov")
        if not export_matte_mp4:
            cli_args.append("--no-matte-mp4")
        if not export_qa_sheet:
            cli_args.append("--no-qa-sheet")
        return _dispatch_to_roto_venv(cli_args)

    import torch

    env = _d_env()
    torch.hub.set_dir(env["TORCH_HOME"])
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    use_fp16 = device.type == "cuda"
    if device.type == "cuda":
        torch.cuda.reset_peak_memory_stats(device)

    model = torch.hub.load(RVM_REPO, "mobilenetv3", trust_repo=True)
    model = model.to(device=device, dtype=torch.float16 if use_fp16 else torch.float32).eval()

    meta = _probe_video(src)
    w, h, fps = int(meta["width"]), int(meta["height"]), float(meta["fps"] or 30.0)
    odir.mkdir(parents=True, exist_ok=True)
    pipes = _VideoExportPipes(odir, w, h, fps, export_matte_mp4=export_matte_mp4, export_alpha_mov=export_alpha_mov)

    cap = cv2.VideoCapture(str(src))
    start_f = max(0, int(round(float(start_s) * fps)))
    max_f = int(round(float(dur_s) * fps)) if dur_s is not None else None
    if start_f > 0:
        cap.set(cv2.CAP_PROP_POS_FRAMES, start_f)

    rec = [None] * 4
    ds = float(np.clip(downsample_ratio, 0.15, 0.55))
    samples_buf: list[tuple[int, np.ndarray, np.ndarray]] = []
    t0 = time.perf_counter()
    processed = 0

    try:
        with torch.inference_mode():
            while True:
                if max_f is not None and processed >= max_f:
                    break
                ok, bgr = cap.read()
                if not ok:
                    break
                rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                ten = torch.from_numpy(rgb).permute(2, 0, 1).unsqueeze(0).to(
                    device=device,
                    dtype=torch.float16 if use_fp16 else torch.float32,
                ) / 255.0
                _, pha, *rec = model(ten, *rec, downsample_ratio=ds)
                alpha_u8 = np.clip(np.round(pha[0, 0].float().cpu().numpy() * 255.0), 0, 255).astype(np.uint8)
                pipes.write(bgr, alpha_u8)
                samples_buf.append((start_f + processed, bgr, alpha_u8))
                if len(samples_buf) > 120:
                    # Keep evenly spaced checkpoints in RAM so long videos stay tiny
                    keep_idx = sorted({0, len(samples_buf) // 2, len(samples_buf) - 1})
                    samples_buf = [samples_buf[i] for i in keep_idx]
                processed += 1
    finally:
        cap.release()
        pipes.close()

    elapsed = max(1e-6, time.perf_counter() - t0)
    peak_vram_mib = round(torch.cuda.max_memory_allocated(device) / (1024 * 1024), 1) if device.type == "cuda" else 0.0

    qa_path = odir / "roto_qa_sheet.jpg"
    if export_qa_sheet and samples_buf:
        idxs = sorted({0, len(samples_buf) // 2, len(samples_buf) - 1})
        picks = [(f"F{samples_buf[i][0]}", samples_buf[i][1], samples_buf[i][2]) for i in idxs]
        _write_roto_qa_sheet(picks, qa_path)

    return {
        "engine": "rvm_mobilenetv3",
        "device": str(device),
        "dtype": "float16" if use_fp16 else "float32",
        "downsample_ratio": ds,
        "frames_processed": processed,
        "fps_measured": round(processed / elapsed, 2),
        "elapsed_s": round(elapsed, 2),
        "peak_vram_mib": peak_vram_mib,
        "matte_mp4": str(pipes.matte_path) if pipes.matte_path else None,
        "foreground_alpha_mov": str(pipes.alpha_mov_path) if pipes.alpha_mov_path else None,
        "qa_sheet": str(qa_path) if export_qa_sheet else None,
    }


def run_sam2_matting(
    video_path: str | pathlib.Path,
    out_dir: str | pathlib.Path,
    *,
    points: list[list[float]],
    labels: list[int],
    start_frame: int = 0,
    end_frame: int | None = None,
    chunk_size: int = 45,
    work_width: int = 960,
    apply_guided_refine: bool = True,
    export_alpha_mov: bool = True,
    export_matte_mp4: bool = True,
    export_qa_sheet: bool = True,
) -> dict[str, Any]:
    """Run SAM 2.1 Hiera Tiny video tracking in CUDA float16 + CPU offload + Guided Filter refinement."""
    src = pathlib.Path(video_path).resolve()
    odir = pathlib.Path(out_dir).resolve()
    if not _cuda_ready_here() and ROTO_VENV_PY.exists() and pathlib.Path(sys.executable).resolve() != ROTO_VENV_PY.resolve():
        cli_args = [
            "sam2", str(src), str(odir),
            "--points-json", json.dumps(points),
            "--labels-json", json.dumps(labels),
            "--start-frame", str(start_frame),
            "--chunk-size", str(chunk_size),
            "--work-width", str(work_width),
        ]
        if end_frame is not None:
            cli_args.extend(["--end-frame", str(end_frame)])
        if not apply_guided_refine:
            cli_args.append("--no-guided-refine")
        if not export_alpha_mov:
            cli_args.append("--no-alpha-mov")
        if not export_matte_mp4:
            cli_args.append("--no-matte-mp4")
        if not export_qa_sheet:
            cli_args.append("--no-qa-sheet")
        return _dispatch_to_roto_venv(cli_args)

    import torch
    from transformers import Sam2VideoModel, Sam2VideoProcessor

    env = _d_env()
    os.environ["HF_HOME"] = env["HF_HOME"]
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    # CRITICAL for GTX 1650 Turing (sm_75): MUST use float16, NEVER bfloat16
    infer_dtype = torch.float16 if device.type == "cuda" else torch.float32
    if device.type == "cuda":
        torch.cuda.reset_peak_memory_stats(device)

    model = Sam2VideoModel.from_pretrained(SAM2_MODEL_ID, torch_dtype=infer_dtype).to(device).eval()
    processor = Sam2VideoProcessor.from_pretrained(SAM2_MODEL_ID)

    meta = _probe_video(src)
    w0, h0, fps = int(meta["width"]), int(meta["height"]), float(meta["fps"] or 30.0)
    odir.mkdir(parents=True, exist_ok=True)
    pipes = _VideoExportPipes(odir, w0, h0, fps, export_matte_mp4=export_matte_mp4, export_alpha_mov=export_alpha_mov)

    cap = cv2.VideoCapture(str(src))
    total_src = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    sf = max(0, int(start_frame))
    ef = min(total_src - 1, int(end_frame)) if (end_frame is not None and total_src > 0) else (end_frame if end_frame is not None else max(0, total_src - 1))
    ww = max(256, int(work_width))
    wh = max(144, int(round(h0 * ww / max(1, w0))))

    t0 = time.perf_counter()
    processed = 0
    seed_mask: np.ndarray | None = None
    qa_picks: list[tuple[str, np.ndarray, np.ndarray]] = []
    ch = max(10, int(chunk_size))

    try:
        cur = sf
        while cur <= ef:
            chunk_end = min(ef, cur + ch - 1)
            cap.set(cv2.CAP_PROP_POS_FRAMES, cur)
            orig_bgrs: list[np.ndarray] = []
            rgb_works: list[np.ndarray] = []
            for _ in range(cur, chunk_end + 1):
                ok, bgr = cap.read()
                if not ok:
                    break
                orig_bgrs.append(bgr)
                rs = cv2.resize(bgr, (ww, wh), interpolation=cv2.INTER_AREA)
                rgb_works.append(cv2.cvtColor(rs, cv2.COLOR_BGR2RGB))
            if not orig_bgrs:
                break

            session = processor.init_video_session(
                video=rgb_works,
                inference_device=str(device),
                video_storage_device="cpu",
                inference_state_device="cpu",
                dtype=infer_dtype,
            )
            if seed_mask is None:
                processor.add_inputs_to_inference_session(
                    inference_session=session,
                    frame_idx=0,
                    obj_ids=1,
                    input_points=[[points]],
                    input_labels=[[labels]],
                )
            else:
                processor.add_inputs_to_inference_session(
                    inference_session=session,
                    frame_idx=0,
                    obj_ids=1,
                    input_masks=seed_mask.astype(np.uint8),
                )

            chunk_masks_work: dict[int, np.ndarray] = {}
            with torch.inference_mode():
                model(inference_session=session, frame_idx=0)
                for out_step in model.propagate_in_video_iterator(session, start_frame_idx=0):
                    post = processor.post_process_masks(
                        [out_step.pred_masks],
                        original_sizes=[[wh, ww]],
                        binarize=True,
                    )[0]
                    chunk_masks_work[int(out_step.frame_idx)] = post.squeeze().cpu().numpy().astype(bool)

            for local_i, bgr in enumerate(orig_bgrs):
                m_bool = chunk_masks_work.get(local_i)
                if m_bool is None:
                    raw_u8 = np.zeros((h0, w0), dtype=np.uint8)
                else:
                    up = cv2.resize(m_bool.astype(np.uint8) * 255, (w0, h0), interpolation=cv2.INTER_LINEAR)
                    raw_u8 = refine_mask_guided(bgr, up) if apply_guided_refine else up
                pipes.write(bgr, raw_u8)

                abs_idx = cur + local_i
                if abs_idx == sf or abs_idx == (sf + ef) // 2 or abs_idx == ef:
                    qa_picks.append((f"F{abs_idx}", bgr.copy(), raw_u8.copy()))
                processed += 1

            # Pass the final binary mask cleanly to next chunk and drop GPU chunk caches
            last_local = len(orig_bgrs) - 1
            seed_mask = chunk_masks_work.get(last_local)
            del session, orig_bgrs, rgb_works
            if device.type == "cuda":
                torch.cuda.empty_cache()

            cur = chunk_end + 1
    finally:
        cap.release()
        pipes.close()

    elapsed = max(1e-6, time.perf_counter() - t0)
    peak_vram_mib = round(torch.cuda.max_memory_allocated(device) / (1024 * 1024), 1) if device.type == "cuda" else 0.0

    qa_path = odir / "roto_qa_sheet.jpg"
    if export_qa_sheet and qa_picks:
        _write_roto_qa_sheet(qa_picks, qa_path)

    return {
        "engine": "sam2_1_hiera_tiny",
        "device": str(device),
        "dtype": str(infer_dtype).replace("torch.", ""),
        "guided_refine": bool(apply_guided_refine),
        "frames_processed": processed,
        "fps_measured": round(processed / elapsed, 2),
        "elapsed_s": round(elapsed, 2),
        "peak_vram_mib": peak_vram_mib,
        "matte_mp4": str(pipes.matte_path) if pipes.matte_path else None,
        "foreground_alpha_mov": str(pipes.alpha_mov_path) if pipes.alpha_mov_path else None,
        "qa_sheet": str(qa_path) if export_qa_sheet else None,
    }


def evaluate_matte_quality(
    alpha_frames: list[np.ndarray],
    *,
    text_bbox_norm: tuple[float, float, float, float] | None = None,
    ghost_thresh: float = 0.35,
    cramped_coverage_thresh: float = 0.65,
) -> dict[str, Any]:
    """Audit rotoscope matte cleanliness, negative-space balance, and text occlusion with Opsi 2 suggestions."""
    if not alpha_frames:
        raise ValueError("alpha_frames must contain at least one grayscale frame.")

    step = max(1, len(alpha_frames) // 12)
    sampled = [alpha_frames[i] for i in range(0, len(alpha_frames), step)][:12]
    norm_frames: list[np.ndarray] = []
    for fr in sampled:
        a = fr[:, :, 0] if fr.ndim == 3 else fr
        norm_frames.append(a.astype(np.uint8))

    semi_ratios: list[float] = []
    coverages: list[float] = []
    occlusions: list[float] = []

    for a in norm_frames:
        fg = a >= 25
        fg_count = int(np.sum(fg))
        semi = (a >= 25) & (a < 220)
        semi_count = int(np.sum(semi))
        semi_ratios.append(float(semi_count / fg_count) if fg_count > 0 else 0.0)
        coverages.append(float(np.mean(a >= 128)))

        if text_bbox_norm is not None:
            h, w = a.shape[:2]
            x0 = max(0, min(w - 1, int(round(float(text_bbox_norm[0]) * w))))
            y0 = max(0, min(h - 1, int(round(float(text_bbox_norm[1]) * h))))
            x1 = max(x0 + 1, min(w, int(round(float(text_bbox_norm[2]) * w))))
            y1 = max(y0 + 1, min(h, int(round(float(text_bbox_norm[3]) * h))))
            crop = a[y0:y1, x0:x1]
            occlusions.append(float(np.mean(crop >= 160)) if crop.size > 0 else 0.0)

    flicker_mads = [
        float(np.mean(np.abs(norm_frames[i].astype(np.float32) - norm_frames[i - 1].astype(np.float32))))
        for i in range(1, len(norm_frames))
    ]

    semi_transparent_ratio = round(float(np.mean(semi_ratios)), 3)
    coverage_ratio = round(float(np.mean(coverages)), 3)
    temporal_flicker_mad = round(float(np.mean(flicker_mads)) if flicker_mads else 0.0, 3)

    warning_codes: list[str] = []
    warnings: list[str] = []
    score = 100.0

    if coverage_ratio < 0.03:
        warning_codes.append("EMPTY_OR_MISSING_MATTE")
        warnings.append(
            f"Matte coverage is near empty ({coverage_ratio:.1%} < 3%); subject tracking failed or left the frame."
        )
        score -= 45.0
    elif coverage_ratio > cramped_coverage_thresh:
        warning_codes.append("CRAMPED_NEGATIVE_SPACE")
        warnings.append(
            f"Foreground subject covers {coverage_ratio:.1%} of frame (> {cramped_coverage_thresh:.0%}); behind-subject titles risk feeling cramped."
        )
        score -= 18.0

    if semi_transparent_ratio > ghost_thresh:
        warning_codes.append("GHOSTED_MATTE")
        warnings.append(
            f"High semi-transparent fringe/ghosting ({semi_transparent_ratio:.1%} > {ghost_thresh:.0%}); cutout edge looks translucent."
        )
        score -= 30.0

    if temporal_flicker_mad > 18.0:
        warning_codes.append("TEMPORAL_FLICKER")
        warnings.append(
            f"Mask temporal flicker detected (MAD={temporal_flicker_mad:.1f} > 18.0); re-run with SAM 2.1 or lower feather."
        )
        score -= 22.0

    text_occlusion_ratio: float | None = None
    occlusion_status = "NOT_CHECKED"
    if occlusions:
        text_occlusion_ratio = round(float(np.mean(occlusions)), 3)
        if text_occlusion_ratio <= 0.30:
            occlusion_status = "STYLISTIC_OK"
        elif text_occlusion_ratio <= 0.55:
            occlusion_status = "MODERATE_OCCLUSION_REVIEW"
            warning_codes.append("MODERATE_TEXT_OCCLUSION")
            warnings.append(
                f"Subject overlaps {text_occlusion_ratio:.1%} of the text box (30-55%); keep only if letters remain readable, or review Opsi 2 after render."
            )
            score -= 12.0
        else:
            occlusion_status = "HIGH_OCCLUSION_UNREADABLE"
            warning_codes.append("HIGH_TEXT_OCCLUSION")
            warnings.append(
                f"Subject overlaps {text_occlusion_ratio:.1%} of the text box (> 55%); title readability is compromised, recommend switching to Opsi 2."
            )
            score -= 28.0

    quality_score = max(0, min(100, int(round(score))))
    option_2_suggestions: list[dict[str, str]] = [
        {
            "pattern": "negative_space_anchor",
            "reason": "Move typography cleanly into uncluttered negative space (upper-left or shoulder pocket) with 0% limb occlusion.",
        },
        {
            "pattern": "face_clearing_split",
            "reason": "Split short words left/right around the face or product centerline instead of stacking wide display text behind torso.",
        },
        {
            "pattern": "foreground_subtle_scrim",
            "reason": "Place crisp foreground type over a subtle gradient scrim (`15-25%` dark/light falloff) without rotoscope edge artifacts.",
        },
        {
            "pattern": "object_beat_callout",
            "reason": "Replace forced behind-subject cutout with a concise object/SFX-motivated callout pinned beside the moving action.",
        },
    ]

    return {
        "quality_score": quality_score,
        "warning_codes": warning_codes,
        "warnings": warnings,
        "metrics": {
            "frames_sampled": len(norm_frames),
            "semi_transparent_ratio": semi_transparent_ratio,
            "coverage_ratio": coverage_ratio,
            "temporal_flicker_mad": temporal_flicker_mad,
            "text_occlusion_ratio": text_occlusion_ratio,
            "occlusion_status": occlusion_status,
        },
        "option_2_suggestions": option_2_suggestions,
        "post_work_summary": {
            "verdict": "CLEAN" if not warning_codes else "REVIEW_OR_OPTION_2",
            "details": warnings if warnings else ["Matte density, edge sharpness, and reading space passed cleanly."],
            "recommended_option_2": option_2_suggestions[0],
        },
    }


def audit_matte_video(
    matte_mp4: str | pathlib.Path,
    *,
    text_bbox_norm: tuple[float, float, float, float] | None = None,
    max_samples: int = 12,
) -> dict[str, Any]:
    """Read evenly spaced frames from matte.mp4 and run evaluate_matte_quality."""
    src = pathlib.Path(matte_mp4)
    if not src.exists():
        raise FileNotFoundError(f"Matte video not found: {src}")
    cap = cv2.VideoCapture(str(src))
    frames: list[np.ndarray] = []
    try:
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if total > 0:
            idxs = sorted({min(total - 1, int(round(i * (total - 1) / max(1, max_samples - 1)))) for i in range(min(total, max_samples))})
            for idx in idxs:
                cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
                ok, im = cap.read()
                if ok and im is not None:
                    frames.append(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY))
        else:
            while len(frames) < max_samples:
                ok, im = cap.read()
                if not ok or im is None:
                    break
                frames.append(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY))
    finally:
        cap.release()
    res = evaluate_matte_quality(frames, text_bbox_norm=text_bbox_norm)
    res["matte_mp4"] = str(src.resolve())
    return res


def _main() -> None:
    parser = argparse.ArgumentParser(description="AGY Local GPU Rotoscope Engine (RVM + SAM 2.1 Tiny)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_route = sub.add_parser("route")
    p_route.add_argument("--subject", default="human")
    p_route.add_argument("--multi-person", action="store_true")

    p_grid = sub.add_parser("grid")
    p_grid.add_argument("video")
    p_grid.add_argument("out_jpg")
    p_grid.add_argument("--frame-idx", type=int, default=0)
    p_grid.add_argument("--work-width", type=int, default=960)

    p_audit = sub.add_parser("audit", help="Audit matte.mp4 cleanliness, cramped framing, and optional text box occlusion")
    p_audit.add_argument("matte_mp4")
    p_audit.add_argument("--text-box", default=None, help="Normalized x0,y0,x1,y1 box e.g. 0.1,0.2,0.9,0.4")

    p_rvm = sub.add_parser("rvm")
    p_rvm.add_argument("video")
    p_rvm.add_argument("out_dir")
    p_rvm.add_argument("--start-s", type=float, default=0.0)
    p_rvm.add_argument("--dur-s", type=float, default=None)
    p_rvm.add_argument("--downsample", type=float, default=0.30)
    p_rvm.add_argument("--no-alpha-mov", action="store_true")
    p_rvm.add_argument("--no-matte-mp4", action="store_true")
    p_rvm.add_argument("--no-qa-sheet", action="store_true")

    p_sam = sub.add_parser("sam2")
    p_sam.add_argument("video")
    p_sam.add_argument("out_dir")
    p_sam.add_argument("--points-json", required=True)
    p_sam.add_argument("--labels-json", required=True)
    p_sam.add_argument("--start-frame", type=int, default=0)
    p_sam.add_argument("--end-frame", type=int, default=None)
    p_sam.add_argument("--chunk-size", type=int, default=45)
    p_sam.add_argument("--work-width", type=int, default=960)
    p_sam.add_argument("--no-guided-refine", action="store_true")
    p_sam.add_argument("--no-alpha-mov", action="store_true")
    p_sam.add_argument("--no-matte-mp4", action="store_true")
    p_sam.add_argument("--no-qa-sheet", action="store_true")

    args = parser.parse_args()
    if args.cmd == "route":
        res = route_rotoscope(args.subject, multi_person=args.multi_person)
    elif args.cmd == "grid":
        res = make_click_grid_preview(args.video, args.out_jpg, frame_idx=args.frame_idx, work_width=args.work_width)
    elif args.cmd == "audit":
        bbox = None
        if args.text_box:
            parts = [float(x.strip()) for x in args.text_box.split(",")]
            if len(parts) != 4:
                raise ValueError("--text-box must have 4 comma-separated floats: x0,y0,x1,y1")
            bbox = (parts[0], parts[1], parts[2], parts[3])
        res = audit_matte_video(args.matte_mp4, text_bbox_norm=bbox)
    elif args.cmd == "rvm":
        res = run_rvm_matting(
            args.video,
            args.out_dir,
            start_s=args.start_s,
            dur_s=args.dur_s,
            downsample_ratio=args.downsample,
            export_alpha_mov=not args.no_alpha_mov,
            export_matte_mp4=not args.no_matte_mp4,
            export_qa_sheet=not args.no_qa_sheet,
        )
    else:
        res = run_sam2_matting(
            args.video,
            args.out_dir,
            points=json.loads(args.points_json),
            labels=json.loads(args.labels_json),
            start_frame=args.start_frame,
            end_frame=args.end_frame,
            chunk_size=args.chunk_size,
            work_width=args.work_width,
            apply_guided_refine=not args.no_guided_refine,
            export_alpha_mov=not args.no_alpha_mov,
            export_matte_mp4=not args.no_matte_mp4,
            export_qa_sheet=not args.no_qa_sheet,
        )
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    _main()
