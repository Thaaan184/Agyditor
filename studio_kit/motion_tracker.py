"""Local 2D Point & Planar Object Tracker + selection.json Bridge (Studio v11).

Uses OpenCV PyrLK optical flow + RANSAC similarity transform estimation to track
moving subjects/products and export normalized tracks directly compatible with
`studio_kit/keyframe_rig.js` (`object_beat_callout` overlays). Also bridges
`selection.json` annotations from `review_viewer.py` into both `motion_tracker.py`
and `rotoscope_engine.py sam2`.
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
from typing import Any

import cv2
import numpy as np


def _seed_features(
    gray: np.ndarray,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
) -> np.ndarray:
    h, w = gray.shape[:2]
    ix0 = max(0, min(w - 2, int(round(x0))))
    iy0 = max(0, min(h - 2, int(round(y0))))
    ix1 = max(ix0 + 2, min(w, int(round(x1))))
    iy1 = max(iy0 + 2, min(h, int(round(y1))))

    mask = np.zeros((h, w), dtype=np.uint8)
    mask[iy0:iy1, ix0:ix1] = 255
    pts = cv2.goodFeaturesToTrack(gray, maxCorners=60, qualityLevel=0.01, minDistance=4, mask=mask)
    if pts is not None and len(pts) >= 6:
        return pts.reshape(-1, 1, 2).astype(np.float32)

    xs = np.linspace(ix0 + max(1.0, (ix1 - ix0) * 0.15), ix1 - max(1.0, (ix1 - ix0) * 0.15), 5)
    ys = np.linspace(iy0 + max(1.0, (iy1 - iy0) * 0.15), iy1 - max(1.0, (iy1 - iy0) * 0.15), 5)
    grid = np.array([[[float(x), float(y)]] for y in ys for x in xs], dtype=np.float32)
    return grid


def _write_track_qa_sheet(
    samples: list[tuple[int, float, np.ndarray, list[float]]],
    out_jpg: pathlib.Path,
) -> pathlib.Path:
    if not samples:
        raise ValueError("No tracked frames available for QA sheet.")
    tw = 320
    sh, sw = samples[0][2].shape[:2]
    th = max(180, int(round(tw * sh / max(1, sw))))
    tiles: list[np.ndarray] = []
    for fidx, conf, bgr, bbox_px in samples[:6]:
        vis = bgr.copy()
        bx0, by0, bx1, by1 = [int(round(v)) for v in bbox_px]
        cx = int(round((bx0 + bx1) * 0.5))
        cy = int(round((by0 + by1) * 0.5))
        cv2.rectangle(vis, (bx0, by0), (bx1, by1), (6, 119, 217), 3)
        cv2.drawMarker(vis, (cx, cy), (6, 119, 217), cv2.MARKER_CROSS, 18, 2)
        tile = cv2.resize(vis, (tw, th), interpolation=cv2.INTER_AREA)
        cv2.rectangle(tile, (6, 6), (195, 32), (18, 18, 22), -1)
        cv2.putText(
            tile,
            f"F{fidx} conf={conf:.2f}",
            (12, 24),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (245, 240, 232),
            1,
            cv2.LINE_AA,
        )
        tiles.append(tile)

    while len(tiles) < 6:
        tiles.append(np.full((th, tw, 3), (24, 24, 27), dtype=np.uint8))

    gap_h = np.full((th, 8, 3), (24, 24, 27), dtype=np.uint8)
    row1 = np.hstack([tiles[0], gap_h, tiles[1], gap_h, tiles[2]])
    row2 = np.hstack([tiles[3], gap_h, tiles[4], gap_h, tiles[5]])
    vgap = np.full((8, row1.shape[1], 3), (24, 24, 27), dtype=np.uint8)
    sheet = np.vstack([row1, vgap, row2])
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_jpg), sheet, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
    return out_jpg


def track_point_or_bbox(
    video_path: str | pathlib.Path,
    *,
    init_bbox_norm: tuple[float, float, float, float] | list[float] | None = None,
    init_point_norm: tuple[float, float] | list[float] | None = None,
    start_frame: int = 0,
    end_frame: int | None = None,
    box_size_norm: float = 0.14,
    smooth_alpha: float = 0.35,
    out_dir: str | pathlib.Path | None = None,
    track_id: str = "track_01",
) -> dict[str, Any]:
    """Track an object point or planar bounding box across video frames using PyrLK + RANSAC affine estimation."""
    if init_bbox_norm is None and init_point_norm is None:
        raise ValueError("Provide either init_bbox_norm or init_point_norm.")

    src = pathlib.Path(video_path)
    if not src.exists():
        raise FileNotFoundError(f"Video not found: {src}")

    cap = cv2.VideoCapture(str(src))
    frames_bgr: list[np.ndarray] = []
    fps = 30.0
    total_frames = 0
    try:
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
        if fps <= 1.0:
            fps = 30.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        sf = max(0, int(start_frame))
        ef = (total_frames - 1) if (end_frame is None and total_frames > 0) else end_frame
        cap.set(cv2.CAP_PROP_POS_FRAMES, sf)
        idx = sf
        while True:
            if ef is not None and idx > int(ef):
                break
            ok, bgr = cap.read()
            if not ok or bgr is None:
                break
            frames_bgr.append(bgr)
            idx += 1
    finally:
        cap.release()

    if not frames_bgr:
        raise RuntimeError(f"Could not read frames starting at {start_frame} from {src}")

    h, w = frames_bgr[0].shape[:2]
    if init_bbox_norm is not None:
        bx0 = max(0.0, min(1.0, float(init_bbox_norm[0]))) * w
        by0 = max(0.0, min(1.0, float(init_bbox_norm[1]))) * h
        bx1 = max(bx0 + 4.0, min(float(w), float(init_bbox_norm[2]) * w))
        by1 = max(by0 + 4.0, min(float(h), float(init_bbox_norm[3]) * h))
    else:
        assert init_point_norm is not None
        px = max(0.0, min(1.0, float(init_point_norm[0]))) * w
        py = max(0.0, min(1.0, float(init_point_norm[1]))) * h
        half_w = max(12.0, float(box_size_norm) * w * 0.5)
        half_h = max(12.0, float(box_size_norm) * h * 0.5)
        bx0 = max(0.0, px - half_w)
        by0 = max(0.0, py - half_h)
        bx1 = min(float(w), px + half_w)
        by1 = min(float(h), py + half_h)

    cx = (bx0 + bx1) * 0.5
    cy = (by0 + by1) * 0.5
    box_w0 = max(8.0, bx1 - bx0)
    box_h0 = max(8.0, by1 - by0)
    scale = 1.0
    rot_deg = 0.0

    sm_cx, sm_cy, sm_scale, sm_rot = cx, cy, scale, rot_deg
    alpha = max(0.05, min(1.0, float(smooth_alpha)))

    prev_gray = cv2.cvtColor(frames_bgr[0], cv2.COLOR_BGR2GRAY)
    p0 = _seed_features(prev_gray, bx0, by0, bx1, by1)

    tracked_frames: list[dict[str, Any]] = []
    warnings: list[str] = []
    low_conf_count = 0

    for local_i, bgr in enumerate(frames_bgr):
        f_global = int(start_frame) + local_i
        t_s = round(local_i / fps, 4)
        conf = 1.0

        if local_i > 0:
            curr_gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
            if p0 is None or len(p0) < 4:
                half_w = box_w0 * scale * 0.5
                half_h = box_h0 * scale * 0.5
                p0 = _seed_features(prev_gray, cx - half_w, cy - half_h, cx + half_w, cy + half_h)

            p1, st1, _ = cv2.calcOpticalFlowPyrLK(
                prev_gray,
                curr_gray,
                p0,
                None,
                winSize=(21, 21),
                maxLevel=3,
                criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01),
            )
            if p1 is not None and st1 is not None:
                p0_back, st2, _ = cv2.calcOpticalFlowPyrLK(
                    curr_gray,
                    prev_gray,
                    p1,
                    None,
                    winSize=(21, 21),
                    maxLevel=3,
                    criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 20, 0.03),
                )
                fb_err = np.linalg.norm(p0.reshape(-1, 2) - p0_back.reshape(-1, 2), axis=1)
                good = (st1.reshape(-1) == 1) & (st2.reshape(-1) == 1) & (fb_err <= 2.5)
                good_old = p0.reshape(-1, 2)[good]
                good_new = p1.reshape(-1, 2)[good]
                conf = float(len(good_new) / max(1, len(p0)))

                if len(good_new) >= 4:
                    M, inliers = cv2.estimateAffinePartial2D(good_old, good_new, method=cv2.RANSAC, ransacReprojThreshold=2.5)
                    if M is not None:
                        step_scale = math.hypot(float(M[0, 0]), float(M[1, 0]))
                        step_rot = math.degrees(math.atan2(float(M[1, 0]), float(M[0, 0])))
                        new_cx = float(M[0, 0] * cx + M[0, 1] * cy + M[0, 2])
                        new_cy = float(M[1, 0] * cx + M[1, 1] * cy + M[1, 2])
                        if 0.85 <= step_scale <= 1.15 and abs(step_rot) <= 20.0:
                            cx, cy = new_cx, new_cy
                            scale = max(0.35, min(3.0, scale * step_scale))
                            rot_deg += step_rot
                        else:
                            delta = np.median(good_new - good_old, axis=0)
                            cx += float(delta[0])
                            cy += float(delta[1])
                        if inliers is not None and len(inliers) > 0:
                            conf = float(np.sum(inliers) / max(1, len(p0)))
                    else:
                        delta = np.median(good_new - good_old, axis=0)
                        cx += float(delta[0])
                        cy += float(delta[1])
                    p0 = good_new.reshape(-1, 1, 2).astype(np.float32)
                elif len(good_new) >= 1:
                    delta = np.median(good_new - good_old, axis=0)
                    cx += float(delta[0])
                    cy += float(delta[1])
                    p0 = good_new.reshape(-1, 1, 2).astype(np.float32)
                else:
                    conf = 0.0
                    p0 = None
            else:
                conf = 0.0
                p0 = None

            cx = max(0.0, min(float(w), cx))
            cy = max(0.0, min(float(h), cy))
            if (local_i % 8 == 0) or (p0 is None) or (len(p0) < 8):
                hw = box_w0 * scale * 0.5
                hh = box_h0 * scale * 0.5
                p0 = _seed_features(curr_gray, cx - hw, cy - hh, cx + hw, cy + hh)
            prev_gray = curr_gray

        sm_cx = (1.0 - alpha) * sm_cx + alpha * cx if local_i > 0 else cx
        sm_cy = (1.0 - alpha) * sm_cy + alpha * cy if local_i > 0 else cy
        sm_scale = (1.0 - alpha) * sm_scale + alpha * scale if local_i > 0 else scale
        sm_rot = (1.0 - alpha) * sm_rot + alpha * rot_deg if local_i > 0 else rot_deg

        hw_out = box_w0 * sm_scale * 0.5
        hh_out = box_h0 * sm_scale * 0.5
        obx0 = max(0.0, sm_cx - hw_out)
        oby0 = max(0.0, sm_cy - hh_out)
        obx1 = min(float(w), sm_cx + hw_out)
        oby1 = min(float(h), sm_cy + hh_out)

        if conf < 0.30:
            low_conf_count += 1

        tracked_frames.append(
            {
                "frame": f_global,
                "t_s": t_s,
                "cx_px": round(sm_cx, 2),
                "cy_px": round(sm_cy, 2),
                "cx_norm": round(sm_cx / max(1, w), 4),
                "cy_norm": round(sm_cy / max(1, h), 4),
                "scale": round(sm_scale, 4),
                "rotation_deg": round(sm_rot, 3),
                "bbox_px": [round(obx0, 1), round(oby0, 1), round(obx1, 1), round(oby1, 1)],
                "bbox_norm": [
                    round(obx0 / max(1, w), 4),
                    round(oby0 / max(1, h), 4),
                    round(obx1 / max(1, w), 4),
                    round(oby1 / max(1, h), 4),
                ],
                "confidence": round(conf, 3),
            }
        )

    mean_conf = round(float(np.mean([f["confidence"] for f in tracked_frames])), 3)
    if low_conf_count > max(2, int(len(tracked_frames) * 0.25)):
        warnings.append(
            f"Low tracking confidence (<0.30) on {low_conf_count}/{len(tracked_frames)} frames; re-seed a clearer corner or switch to keyframed anchor (Opsi 2)."
        )

    keyframe_rig_tracks = {
        "x": [{"t": f["t_s"], "v": f["cx_norm"], "ease": "linear"} for f in tracked_frames],
        "y": [{"t": f["t_s"], "v": f["cy_norm"], "ease": "linear"} for f in tracked_frames],
        "scale": [{"t": f["t_s"], "v": f["scale"], "ease": "linear"} for f in tracked_frames],
        "rotationDeg": [{"t": f["t_s"], "v": f["rotation_deg"], "ease": "linear"} for f in tracked_frames],
    }

    result: dict[str, Any] = {
        "track_id": track_id,
        "video_path": str(src.resolve()),
        "width": w,
        "height": h,
        "fps": round(fps, 3),
        "start_frame": int(start_frame),
        "frame_count": len(tracked_frames),
        "mean_confidence": mean_conf,
        "warnings": warnings,
        "keyframe_rig_tracks": keyframe_rig_tracks,
        "frames": tracked_frames,
    }

    if out_dir is not None:
        odir = pathlib.Path(out_dir)
        odir.mkdir(parents=True, exist_ok=True)
        json_p = odir / f"{track_id}_data.json"
        json_p.write_text(json.dumps(result, indent=2), encoding="utf-8")
        result["track_json_path"] = str(json_p.resolve())

        sample_idxs = sorted(
            {min(len(frames_bgr) - 1, int(round(i * (len(frames_bgr) - 1) / max(1, 5)))) for i in range(min(6, len(frames_bgr)))}
        )
        qa_samples = [
            (
                tracked_frames[si]["frame"],
                tracked_frames[si]["confidence"],
                frames_bgr[si],
                tracked_frames[si]["bbox_px"],
            )
            for si in sample_idxs
        ]
        qa_p = _write_track_qa_sheet(qa_samples, odir / f"{track_id}_qa_sheet.jpg")
        result["qa_sheet_path"] = str(qa_p.resolve())

    return result


def load_selection_targets(
    selection_json_path: str | pathlib.Path,
    *,
    sam2_work_width: int = 960,
) -> dict[str, Any]:
    """Parse selection.json from review_viewer.py into tracker, SAM 2.1, and revision queues."""
    p = pathlib.Path(selection_json_path)
    data = json.loads(p.read_text(encoding="utf-8"))
    meta = data.get("video_meta") or {}
    w = int(meta.get("width") or 1920)
    h = int(meta.get("height") or 1080)
    scale_to_sam = float(sam2_work_width) / max(1, w)

    tracker_targets: list[dict[str, Any]] = []
    sam2_points_native: list[list[int]] = []
    sam2_points_work: list[list[int]] = []
    sam2_labels: list[int] = []
    sam2_frames: list[int] = []
    revision_notes: list[dict[str, Any]] = []

    for idx, ann in enumerate(data.get("annotations") or []):
        tag = str(ann.get("tag", "revise_layout")).strip()
        frame = int(ann.get("frame", 0))
        time_s = round(float(ann.get("time_s", 0.0)), 3)
        bbox = ann.get("bbox_norm")
        pt = ann.get("point_norm")
        if pt is None and bbox and len(bbox) == 4:
            pt = [(float(bbox[0]) + float(bbox[2])) * 0.5, (float(bbox[1]) + float(bbox[3])) * 0.5]

        entry = {
            "id": ann.get("id", f"ann_{idx + 1}"),
            "frame": frame,
            "time_s": time_s,
            "tag": tag,
            "note": str(ann.get("note", "")).strip(),
            "bbox_norm": bbox,
            "point_norm": pt,
        }

        if tag == "track_object":
            tracker_targets.append(entry)
        elif tag in ("sam2_include", "sam2_exclude"):
            if pt is not None and len(pt) == 2:
                px = int(round(float(pt[0]) * w))
                py = int(round(float(pt[1]) * h))
                wx = int(round(px * scale_to_sam))
                wy = int(round(py * scale_to_sam))
                sam2_points_native.append([px, py])
                sam2_points_work.append([wx, wy])
                sam2_labels.append(1 if tag == "sam2_include" else 0)
                sam2_frames.append(frame)
        else:
            revision_notes.append(entry)

    start_frame_sam2 = min(sam2_frames) if sam2_frames else 0
    return {
        "selection_path": str(p.resolve()),
        "video_path": data.get("video_path"),
        "tracker_targets": tracker_targets,
        "sam2_export": {
            "start_frame": start_frame_sam2,
            "work_width": int(sam2_work_width),
            "points_native_px": sam2_points_native,
            "points_work_px": sam2_points_work,
            "labels": sam2_labels,
            "cli_flags": (
                f"--start-frame {start_frame_sam2} --points-json '{json.dumps(sam2_points_work)}' --labels-json '{json.dumps(sam2_labels)}'"
                if sam2_points_work
                else ""
            ),
        },
        "revision_notes": revision_notes,
    }


def _main() -> None:
    parser = argparse.ArgumentParser(description="AGY Local 2D Object Tracker & selection.json Bridge")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_tr = sub.add_parser("track", help="Track a normalized bbox or point across frames")
    p_tr.add_argument("video")
    p_tr.add_argument("out_dir")
    p_tr.add_argument("--bbox", default=None, help="x0,y0,x1,y1 normalized in [0, 1]")
    p_tr.add_argument("--point", default=None, help="x,y normalized in [0, 1]")
    p_tr.add_argument("--start-frame", type=int, default=0)
    p_tr.add_argument("--end-frame", type=int, default=None)
    p_tr.add_argument("--track-id", default="track_01")

    p_sel = sub.add_parser("from-selection", help="Run tracks and export SAM 2.1 / revision queues from selection.json")
    p_sel.add_argument("selection_json")
    p_sel.add_argument("out_dir")
    p_sel.add_argument("--video", default=None)

    args = parser.parse_args()
    if args.cmd == "track":
        bbox = [float(x) for x in args.bbox.split(",")] if args.bbox else None
        pt = [float(x) for x in args.point.split(",")] if args.point else None
        res = track_point_or_bbox(
            args.video,
            init_bbox_norm=bbox,
            init_point_norm=pt,
            start_frame=args.start_frame,
            end_frame=args.end_frame,
            out_dir=args.out_dir,
            track_id=args.track_id,
        )
        summary = {k: v for k, v in res.items() if k not in ("frames", "keyframe_rig_tracks")}
        print(json.dumps(summary, indent=2))
    else:
        parsed = load_selection_targets(args.selection_json)
        vpath = args.video or parsed.get("video_path")
        track_runs = []
        if vpath and pathlib.Path(vpath).exists():
            for idx, tgt in enumerate(parsed["tracker_targets"], 1):
                tr = track_point_or_bbox(
                    vpath,
                    init_bbox_norm=tgt.get("bbox_norm"),
                    init_point_norm=tgt.get("point_norm"),
                    start_frame=tgt["frame"],
                    out_dir=args.out_dir,
                    track_id=f"sel_track_{idx:02d}",
                )
                track_runs.append(
                    {
                        "track_id": tr["track_id"],
                        "mean_confidence": tr["mean_confidence"],
                        "track_json_path": tr.get("track_json_path"),
                        "qa_sheet_path": tr.get("qa_sheet_path"),
                    }
                )
        parsed["track_runs"] = track_runs
        print(json.dumps(parsed, indent=2))


if __name__ == "__main__":
    _main()
