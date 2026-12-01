"""Local Frame-Annotation Review Viewer Server & selection.json Exporter (Studio v11).

Launches a lightweight HTTP server on 127.0.0.1 with Range video streaming so editors
can step frame-by-frame, draw boxes/pins, attach notes, persist `selection.json`,
and export exact coordinates into `motion_tracker.py` and `rotoscope_engine.py sam2`.
"""
from __future__ import annotations

import argparse
import functools
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import pathlib
import re
import sys
from typing import Any
import webbrowser

STUDIO_DIR = pathlib.Path(__file__).resolve().parent
if str(STUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(STUDIO_DIR))

import motion_tracker  # noqa: E402
import takes_dom  # noqa: E402

VIEWER_HTML = STUDIO_DIR / "review_viewer.html"
FONTS_DIR = STUDIO_DIR / "fonts"


def save_selection(
    project_dir: str | pathlib.Path,
    payload: dict[str, Any],
    *,
    video_meta: dict[str, Any] | None = None,
) -> pathlib.Path:
    """Validate, enrich with SAM 2.1 / tracker exports, and write <project_dir>/selection.json atomically."""
    pdir = pathlib.Path(project_dir)
    pdir.mkdir(parents=True, exist_ok=True)
    out_p = pdir / "selection.json"

    meta = video_meta or payload.get("video_meta") or {"width": 1920, "height": 1080, "fps": 30.0, "duration_s": 0.0}
    annotations = payload.get("annotations") or []
    clean_anns: list[dict[str, Any]] = []
    for idx, item in enumerate(annotations):
        clean_anns.append(
            {
                "id": str(item.get("id") or f"ann_{idx + 1}"),
                "frame": int(item.get("frame", 0)),
                "time_s": round(float(item.get("time_s", 0.0)), 3),
                "tag": str(item.get("tag", "revise_layout")),
                "note": str(item.get("note", "")).strip(),
                "bbox_norm": item.get("bbox_norm"),
                "point_norm": item.get("point_norm"),
            }
        )

    doc: dict[str, Any] = {
        "video_path": payload.get("video_path") or meta.get("path"),
        "video_meta": {
            "width": int(meta.get("width") or 1920),
            "height": int(meta.get("height") or 1080),
            "fps": float(meta.get("fps") or 30.0),
            "duration_s": float(meta.get("duration_s") or 0.0),
        },
        "annotations": clean_anns,
    }
    tmp_p = out_p.with_name(f".{out_p.name}.tmp")
    tmp_p.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    tmp_p.replace(out_p)

    # Refresh enriched SAM 2.1 & tracker exports directly inside selection.json
    bridge = motion_tracker.load_selection_targets(out_p)
    doc["sam2_export"] = bridge["sam2_export"]
    doc["tracker_targets"] = bridge["tracker_targets"]
    doc["revision_notes"] = bridge["revision_notes"]
    tmp_p.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    tmp_p.replace(out_p)
    return out_p


def load_selection(project_dir: str | pathlib.Path) -> dict[str, Any]:
    """Read <project_dir>/selection.json or return an empty schema if absent."""
    p = pathlib.Path(project_dir) / "selection.json"
    if not p.exists():
        return {"annotations": [], "sam2_export": {}, "tracker_targets": [], "revision_notes": []}
    return json.loads(p.read_text(encoding="utf-8"))


class _ReviewHandler(BaseHTTPRequestHandler):
    def __init__(self, *args: Any, ctx: dict[str, Any], **kwargs: Any) -> None:
        self.ctx = ctx
        super().__init__(*args, **kwargs)

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send_json(self, obj: Any, status: int = HTTPStatus.OK) -> None:
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _serve_video(self) -> None:
        vpath: pathlib.Path = self.ctx["video_path"]
        total = vpath.stat().st_size
        rng_hdr = self.headers.get("Range")
        ctype, _ = mimetypes.guess_type(str(vpath))
        ctype = ctype or "video/mp4"

        if rng_hdr:
            m = re.match(r"bytes=(\d+)-(\d*)", rng_hdr.strip())
            if not m:
                self.send_error(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                return
            start = int(m.group(1))
            end = int(m.group(2)) if m.group(2) else min(total - 1, start + 1024 * 1024 - 1)
            end = min(total - 1, max(start, end))
            if start >= total:
                self.send_error(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                return
            length = end - start + 1
            self.send_response(HTTPStatus.PARTIAL_CONTENT)
            self.send_header("Content-Type", ctype)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Range", f"bytes {start}-{end}/{total}")
            self.send_header("Content-Length", str(length))
            self.end_headers()
            with vpath.open("rb") as fh:
                fh.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = fh.read(min(65536, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
            return

        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(total))
        self.end_headers()
        with vpath.open("rb") as fh:
            while True:
                chunk = fh.read(65536)
                if not chunk:
                    break
                self.wfile.write(chunk)

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            raw = VIEWER_HTML.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return

        if path.startswith("/fonts/"):
            rel = path[len("/fonts/") :]
            if "/" in rel or "\\" in rel or ".." in rel or not rel:
                self.send_error(HTTPStatus.FORBIDDEN)
                return
            fpath = (FONTS_DIR / rel).resolve()
            if not fpath.is_file() or fpath.parent != FONTS_DIR.resolve():
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            raw = fpath.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "font/woff2" if fpath.suffix == ".woff2" else "font/ttf")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return

        if path == "/video":
            self._serve_video()
            return

        if path == "/api/meta":
            self._send_json(self.ctx["meta"])
            return

        if path == "/api/selection":
            self._send_json(load_selection(self.ctx["project_dir"]))
            return

        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        if path != "/api/selection":
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        try:
            length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            self.send_error(HTTPStatus.BAD_REQUEST)
            return
        raw = self.rfile.read(length)
        payload = json.loads(raw.decode("utf-8"))
        if "video_path" not in payload:
            payload["video_path"] = str(self.ctx["video_path"].resolve())
        sel_p = save_selection(self.ctx["project_dir"], payload, video_meta=self.ctx["meta"])
        saved = json.loads(sel_p.read_text(encoding="utf-8"))
        saved["selection_path"] = str(sel_p.resolve())
        self._send_json(saved, status=HTTPStatus.OK)


def create_review_server(
    video_path: str | pathlib.Path,
    *,
    project_dir: str | pathlib.Path | None = None,
    host: str = "127.0.0.1",
    port: int = 4175,
) -> tuple[ThreadingHTTPServer, dict[str, Any]]:
    """Create a local review HTTP server on 127.0.0.1 supporting Range streaming and selection.json persistence."""
    vpath = pathlib.Path(video_path).resolve()
    if not vpath.exists():
        raise FileNotFoundError(f"Video not found: {vpath}")
    pdir = pathlib.Path(project_dir).resolve() if project_dir else vpath.parent
    probe = takes_dom.probe_media(vpath)
    meta = {
        "video_name": vpath.name,
        "path": str(vpath),
        "width": probe["width"],
        "height": probe["height"],
        "fps": probe["fps"],
        "duration_s": probe["duration_s"],
        "selection_path": str((pdir / "selection.json").resolve()),
    }
    ctx = {"video_path": vpath, "project_dir": pdir, "meta": meta}
    handler_cls = functools.partial(_ReviewHandler, ctx=ctx)
    server = ThreadingHTTPServer((host, int(port)), handler_cls)
    actual_port = int(server.server_address[1])
    info = {
        "url": f"http://{host}:{actual_port}/",
        "host": host,
        "port": actual_port,
        "meta": meta,
    }
    return server, info


def _main() -> None:
    parser = argparse.ArgumentParser(description="AGY Studio Local Frame-Annotation Review Viewer")
    parser.add_argument("video", help="Path to rendered or raw MP4 video")
    parser.add_argument("--project-dir", default=None, help="Directory where selection.json will be stored")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=4175)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    server, info = create_review_server(
        args.video,
        project_dir=args.project_dir,
        host=args.host,
        port=args.port,
    )
    print(json.dumps(info, indent=2), flush=True)
    if not args.no_browser:
        webbrowser.open(info["url"])
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    _main()
