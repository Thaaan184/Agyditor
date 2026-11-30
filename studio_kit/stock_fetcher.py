"""Hybrid Local-Cached Stock B-Roll & Photo Fetcher (v9).

Supports zero-key public APIs out of the box (Wikimedia Commons, Openverse)
plus optional Pexels & Pixabay when `PEXELS_API_KEY` / `PIXABAY_API_KEY` are
present in environment variables or local `.env`. Searches and downloaded files
are cached on drive D: under `tools/stock_cache/` with `attribution_log.json`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_CACHE_DIR = ROOT / "tools" / "stock_cache"
DEFAULT_TTL_S = 24 * 3600
USER_AGENT = "AGYLocalVideoStudio/9.0 (local-first stock fetcher; mailto:studio@local.invalid)"


def load_local_env(env_path: pathlib.Path | None = None) -> dict[str, str]:
    """Read KEY=VALUE pairs from a local `.env` file without mutating system env."""
    target = env_path or (ROOT / ".env")
    out: dict[str, str] = {}
    if not target.exists() or not target.is_file():
        return out
    for raw_line in target.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k:
            out[k] = v
    return out


def _get_env_value(key: str, env_path: pathlib.Path | None = None) -> str:
    val = os.environ.get(key, "").strip()
    if val:
        return val
    return load_local_env(env_path).get(key, "").strip()


def get_available_providers(env_path: pathlib.Path | None = None) -> dict[str, dict[str, Any]]:
    """Return provider status map indicating zero-key vs keyed availability."""
    pexels_key = _get_env_value("PEXELS_API_KEY", env_path)
    pixabay_key = _get_env_value("PIXABAY_API_KEY", env_path)
    return {
        "wikimedia": {
            "enabled": True,
            "requires_key": False,
            "supports": ["image", "video"],
            "reason": "zero-key public API ready",
        },
        "openverse": {
            "enabled": True,
            "requires_key": False,
            "supports": ["image"],
            "reason": "zero-key public API ready",
        },
        "pexels": {
            "enabled": bool(pexels_key),
            "requires_key": True,
            "supports": ["image", "video"],
            "reason": "PEXELS_API_KEY configured" if pexels_key else "PEXELS_API_KEY not set in .env or env",
        },
        "pixabay": {
            "enabled": bool(pixabay_key),
            "requires_key": True,
            "supports": ["image", "video"],
            "reason": "PIXABAY_API_KEY configured" if pixabay_key else "PIXABAY_API_KEY not set in .env or env",
        },
    }


def _default_http_get(url: str, headers: dict[str, str] | None = None, timeout_s: float = 15.0) -> bytes:
    hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs, method="GET")
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        return resp.read()


def _http_get_json(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout_s: float = 15.0,
    fetcher: Callable[[str, dict[str, str] | None, float], bytes] | None = None,
) -> dict[str, Any]:
    fn = fetcher or _default_http_get
    raw = fn(url, headers, timeout_s)
    return json.loads(raw.decode("utf-8"))


def _strip_html(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text or "").strip()


def _search_wikimedia(
    query: str,
    *,
    media_type: str,
    limit: int,
    timeout_s: float,
    fetcher: Callable[[str, dict[str, str] | None, float], bytes] | None,
) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode({
        "action": "query",
        "generator": "search",
        "gsrsearch": query,
        "gsrnamespace": "6",
        "gsrlimit": str(max(1, min(limit * 2, 30))),
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
        "format": "json",
    })
    url = f"https://commons.wikimedia.org/w/api.php?{params}"
    data = _http_get_json(url, timeout_s=timeout_s, fetcher=fetcher)
    pages = (data.get("query") or {}).get("pages") or {}
    items: list[dict[str, Any]] = []
    for page_id, page in pages.items():
        infos = page.get("imageinfo") or []
        if not infos:
            continue
        info = infos[0]
        mime = str(info.get("mime", ""))
        is_video = mime.startswith("video/")
        is_image = mime.startswith("image/")
        if not (is_video or is_image):
            continue
        mtype = "video" if is_video else "image"
        if media_type != "all" and media_type != mtype:
            continue
        meta = info.get("extmetadata") or {}
        lic = _strip_html((meta.get("LicenseShortName") or {}).get("value", "Wikimedia Commons"))
        author = _strip_html((meta.get("Artist") or {}).get("value", "Wikimedia Contributor"))
        title = str(page.get("title", "")).replace("File:", "")
        items.append({
            "id": str(page.get("pageid", page_id)),
            "provider": "wikimedia",
            "media_type": mtype,
            "title": title or f"wikimedia_{page_id}",
            "url": str(info.get("url", "")),
            "preview_url": str(info.get("thumburl") or info.get("url") or ""),
            "width": int(info.get("width") or 0),
            "height": int(info.get("height") or 0),
            "duration_s": float(info.get("duration") or 0.0),
            "license": lic or "CC / Public Domain",
            "author": author or "Wikimedia",
            "source_page": str(info.get("descriptionurl") or f"https://commons.wikimedia.org/?curid={page_id}"),
        })
        if len(items) >= limit:
            break
    return items


def _search_openverse(
    query: str,
    *,
    media_type: str,
    limit: int,
    timeout_s: float,
    fetcher: Callable[[str, dict[str, str] | None, float], bytes] | None,
) -> list[dict[str, Any]]:
    if media_type == "video":
        return []
    params = urllib.parse.urlencode({
        "q": query,
        "page_size": str(max(1, min(limit, 20))),
    })
    url = f"https://api.openverse.org/v1/images/?{params}"
    data = _http_get_json(url, timeout_s=timeout_s, fetcher=fetcher)
    items: list[dict[str, Any]] = []
    for row in data.get("results") or []:
        if not row.get("url"):
            continue
        items.append({
            "id": str(row.get("id", "")),
            "provider": "openverse",
            "media_type": "image",
            "title": str(row.get("title") or query),
            "url": str(row.get("url", "")),
            "preview_url": str(row.get("thumbnail") or row.get("url") or ""),
            "width": int(row.get("width") or 0),
            "height": int(row.get("height") or 0),
            "duration_s": 0.0,
            "license": f"{row.get('license', 'cc')} {row.get('license_version', '')}".strip().upper(),
            "author": str(row.get("creator") or "Openverse Contributor"),
            "source_page": str(row.get("foreign_landing_url") or row.get("url")),
        })
        if len(items) >= limit:
            break
    return items


def _search_pexels(
    query: str,
    *,
    api_key: str,
    media_type: str,
    limit: int,
    orientation: str | None,
    timeout_s: float,
    fetcher: Callable[[str, dict[str, str] | None, float], bytes] | None,
) -> list[dict[str, Any]]:
    hdrs = {"Authorization": api_key}
    items: list[dict[str, Any]] = []
    if media_type in ("all", "video"):
        q_params: dict[str, str] = {"query": query, "per_page": str(max(1, min(limit, 15)))}
        if orientation:
            q_params["orientation"] = orientation
        url = f"https://api.pexels.com/videos/search?{urllib.parse.urlencode(q_params)}"
        data = _http_get_json(url, headers=hdrs, timeout_s=timeout_s, fetcher=fetcher)
        for vid in data.get("videos") or []:
            files = sorted(
                vid.get("video_files") or [],
                key=lambda x: abs(int(x.get("width") or 0) - 1920),
            )
            if not files:
                continue
            best = files[0]
            items.append({
                "id": str(vid.get("id", "")),
                "provider": "pexels",
                "media_type": "video",
                "title": f"pexels_video_{vid.get('id')}",
                "url": str(best.get("link", "")),
                "preview_url": str(vid.get("image") or ""),
                "width": int(best.get("width") or vid.get("width") or 0),
                "height": int(best.get("height") or vid.get("height") or 0),
                "duration_s": float(vid.get("duration") or 0.0),
                "license": "Pexels License",
                "author": str((vid.get("user") or {}).get("name") or "Pexels"),
                "source_page": str(vid.get("url") or ""),
            })
            if len(items) >= limit:
                return items

    if media_type in ("all", "image") and len(items) < limit:
        q_params = {"query": query, "per_page": str(max(1, min(limit - len(items), 15)))}
        if orientation:
            q_params["orientation"] = orientation
        url = f"https://api.pexels.com/v1/search?{urllib.parse.urlencode(q_params)}"
        data = _http_get_json(url, headers=hdrs, timeout_s=timeout_s, fetcher=fetcher)
        for ph in data.get("photos") or []:
            src = ph.get("src") or {}
            items.append({
                "id": str(ph.get("id", "")),
                "provider": "pexels",
                "media_type": "image",
                "title": str(ph.get("alt") or f"pexels_photo_{ph.get('id')}"),
                "url": str(src.get("large2x") or src.get("original") or ""),
                "preview_url": str(src.get("medium") or src.get("small") or ""),
                "width": int(ph.get("width") or 0),
                "height": int(ph.get("height") or 0),
                "duration_s": 0.0,
                "license": "Pexels License",
                "author": str(ph.get("photographer") or "Pexels"),
                "source_page": str(ph.get("url") or ""),
            })
            if len(items) >= limit:
                break
    return items


def _search_pixabay(
    query: str,
    *,
    api_key: str,
    media_type: str,
    limit: int,
    timeout_s: float,
    fetcher: Callable[[str, dict[str, str] | None, float], bytes] | None,
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    if media_type in ("all", "video"):
        params = urllib.parse.urlencode({"key": api_key, "q": query, "per_page": str(max(3, min(limit, 20)))})
        url = f"https://pixabay.com/api/videos/?{params}"
        data = _http_get_json(url, timeout_s=timeout_s, fetcher=fetcher)
        for hit in data.get("hits") or []:
            vids = hit.get("videos") or {}
            chosen = vids.get("large") or vids.get("medium") or vids.get("small") or {}
            if not chosen.get("url"):
                continue
            items.append({
                "id": str(hit.get("id", "")),
                "provider": "pixabay",
                "media_type": "video",
                "title": str(hit.get("tags") or f"pixabay_video_{hit.get('id')}"),
                "url": str(chosen.get("url", "")),
                "preview_url": str(chosen.get("thumbnail") or ""),
                "width": int(chosen.get("width") or 0),
                "height": int(chosen.get("height") or 0),
                "duration_s": float(hit.get("duration") or 0.0),
                "license": "Pixabay License",
                "author": str(hit.get("user") or "Pixabay"),
                "source_page": str(hit.get("pageURL") or ""),
            })
            if len(items) >= limit:
                return items

    if media_type in ("all", "image") and len(items) < limit:
        params = urllib.parse.urlencode({"key": api_key, "q": query, "per_page": str(max(3, min(limit, 20)))})
        url = f"https://pixabay.com/api/?{params}"
        data = _http_get_json(url, timeout_s=timeout_s, fetcher=fetcher)
        for hit in data.get("hits") or []:
            dl_url = str(hit.get("largeImageURL") or hit.get("webformatURL") or "")
            if not dl_url:
                continue
            items.append({
                "id": str(hit.get("id", "")),
                "provider": "pixabay",
                "media_type": "image",
                "title": str(hit.get("tags") or f"pixabay_image_{hit.get('id')}"),
                "url": dl_url,
                "preview_url": str(hit.get("previewURL") or dl_url),
                "width": int(hit.get("imageWidth") or 0),
                "height": int(hit.get("imageHeight") or 0),
                "duration_s": 0.0,
                "license": "Pixabay License",
                "author": str(hit.get("user") or "Pixabay"),
                "source_page": str(hit.get("pageURL") or ""),
            })
            if len(items) >= limit:
                break
    return items


def search_stock(
    query: str,
    *,
    media_type: str = "all",
    providers: list[str] | None = None,
    limit: int = 8,
    orientation: str | None = None,
    use_cache: bool = True,
    cache_dir: str | pathlib.Path | None = None,
    ttl_s: int = DEFAULT_TTL_S,
    timeout_s: float = 15.0,
    env_path: pathlib.Path | None = None,
    http_fetcher: Callable[[str, dict[str, str] | None, float], bytes] | None = None,
) -> dict[str, Any]:
    """Search free stock media across enabled providers with disk caching on drive D:."""
    cdir = pathlib.Path(cache_dir) if cache_dir else DEFAULT_CACHE_DIR
    avail = get_available_providers(env_path)
    requested = providers or list(avail.keys())
    active_providers = [p for p in requested if p in avail and avail[p]["enabled"]]
    skipped = {p: avail[p]["reason"] for p in requested if p in avail and not avail[p]["enabled"]}

    cache_key_payload = json.dumps({
        "q": query.strip().lower(),
        "media_type": media_type,
        "providers": sorted(active_providers),
        "limit": int(limit),
        "orientation": orientation,
    }, sort_keys=True)
    cache_digest = hashlib.sha256(cache_key_payload.encode("utf-8")).hexdigest()[:24]
    sc_dir = cdir / "search_cache"
    sc_file = sc_dir / f"{cache_digest}.json"

    if use_cache and sc_file.exists():
        cached = json.loads(sc_file.read_text(encoding="utf-8"))
        if (time.time() - float(cached.get("cached_at", 0))) <= ttl_s:
            cached["cache_hit"] = True
            cached["skipped_providers"] = skipped
            return cached

    results: list[dict[str, Any]] = []
    errors: dict[str, str] = {}
    for prov in active_providers:
        try:
            if prov == "wikimedia":
                results.extend(_search_wikimedia(query, media_type=media_type, limit=limit, timeout_s=timeout_s, fetcher=http_fetcher))
            elif prov == "openverse":
                results.extend(_search_openverse(query, media_type=media_type, limit=limit, timeout_s=timeout_s, fetcher=http_fetcher))
            elif prov == "pexels":
                key = _get_env_value("PEXELS_API_KEY", env_path)
                results.extend(_search_pexels(query, api_key=key, media_type=media_type, limit=limit, orientation=orientation, timeout_s=timeout_s, fetcher=http_fetcher))
            elif prov == "pixabay":
                key = _get_env_value("PIXABAY_API_KEY", env_path)
                results.extend(_search_pixabay(query, api_key=key, media_type=media_type, limit=limit, timeout_s=timeout_s, fetcher=http_fetcher))
        except Exception as exc:
            errors[prov] = str(exc)

    payload: dict[str, Any] = {
        "query": query,
        "media_type": media_type,
        "providers_queried": active_providers,
        "skipped_providers": skipped,
        "errors": errors,
        "cache_hit": False,
        "cached_at": time.time(),
        "count": len(results),
        "items": results,
    }
    if use_cache and not errors and results:
        sc_dir.mkdir(parents=True, exist_ok=True)
        sc_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def _infer_extension(url: str, media_type: str) -> str:
    path = urllib.parse.urlparse(url).path
    ext = pathlib.Path(path).suffix.lower()
    if ext in (".mp4", ".webm", ".mov", ".jpg", ".jpeg", ".png", ".webp", ".gif"):
        return ext
    return ".mp4" if media_type == "video" else ".jpg"


def download_stock_asset(
    item: dict[str, Any],
    *,
    cache_dir: str | pathlib.Path | None = None,
    timeout_s: float = 30.0,
    http_fetcher: Callable[[str, dict[str, str] | None, float], bytes] | None = None,
) -> dict[str, Any]:
    """Download a stock search item into `tools/stock_cache/media/` and log license attribution."""
    url = str(item.get("url") or "").strip()
    if not url:
        raise ValueError("Stock item has no downloadable 'url'.")

    cdir = pathlib.Path(cache_dir) if cache_dir else DEFAULT_CACHE_DIR
    media_dir = cdir / "media"
    media_dir.mkdir(parents=True, exist_ok=True)

    prov = re.sub(r"[^a-z0-9_-]", "_", str(item.get("provider", "stock")).lower())
    raw_id = str(item.get("id") or hashlib.sha1(url.encode("utf-8")).hexdigest()[:12])
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "_", raw_id)[:40]
    ext = _infer_extension(url, str(item.get("media_type", "image")))
    out_file = media_dir / f"{prov}_{safe_id}{ext}"

    cache_hit = out_file.exists() and out_file.stat().st_size > 0
    if not cache_hit:
        fn = http_fetcher or _default_http_get
        blob = fn(url, {"User-Agent": USER_AGENT}, timeout_s)
        out_file.write_bytes(blob)

    attr_path = cdir / "attribution_log.json"
    if attr_path.exists():
        attr_log = json.loads(attr_path.read_text(encoding="utf-8"))
    else:
        attr_log = {"version": 1, "assets": {}}

    record = {
        "provider": item.get("provider"),
        "id": item.get("id"),
        "media_type": item.get("media_type"),
        "title": item.get("title"),
        "author": item.get("author"),
        "license": item.get("license"),
        "source_page": item.get("source_page"),
        "url": url,
        "cached_path": str(out_file.resolve()),
        "logged_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    attr_log["assets"][str(out_file.name)] = record
    attr_path.write_text(json.dumps(attr_log, indent=2), encoding="utf-8")

    return {
        "ok": True,
        "cached_path": str(out_file.resolve()),
        "cache_hit": cache_hit,
        "size_bytes": out_file.stat().st_size,
        "attribution": record,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Hybrid local-cached stock media fetcher (zero-key Wikimedia/Openverse + optional Pexels/Pixabay).")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("providers", help="Show provider status and API key readiness")

    p_search = sub.add_parser("search", help="Search free stock media")
    p_search.add_argument("query", help="Search keywords")
    p_search.add_argument("--type", choices=("all", "image", "video"), default="all")
    p_search.add_argument("--providers", default=None, help="Comma-separated providers (wikimedia,openverse,pexels,pixabay)")
    p_search.add_argument("--limit", type=int, default=6)
    p_search.add_argument("--orientation", default=None, help="landscape, portrait, square")
    p_search.add_argument("--no-cache", action="store_true")

    p_dl = sub.add_parser("download", help="Search and cache top matching asset to drive D:")
    p_dl.add_argument("query")
    p_dl.add_argument("--type", choices=("all", "image", "video"), default="image")
    p_dl.add_argument("--providers", default="wikimedia,openverse")
    p_dl.add_argument("--index", type=int, default=0)

    args = ap.parse_args()
    if args.cmd == "providers":
        print(json.dumps(get_available_providers(), indent=2))
        return 0
    if args.cmd == "search":
        provs = [x.strip() for x in args.providers.split(",") if x.strip()] if args.providers else None
        out = search_stock(
            args.query,
            media_type=args.type,
            providers=provs,
            limit=args.limit,
            orientation=args.orientation,
            use_cache=not args.no_cache,
        )
        print(json.dumps(out, indent=2))
        return 0

    provs = [x.strip() for x in args.providers.split(",") if x.strip()] if args.providers else None
    found = search_stock(args.query, media_type=args.type, providers=provs, limit=max(args.index + 1, 3))
    items = found.get("items") or []
    if not items or args.index >= len(items):
        print(json.dumps({"ok": False, "error": "No matching stock asset found", "details": found}, indent=2))
        return 1
    res = download_stock_asset(items[args.index])
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
