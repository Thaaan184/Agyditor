"""Multi-Profile Brand Kit & Fail-Fast {{var}} Binding Engine (v9).

Loads brand profiles from `studio_kit/brands/<name>.json`, resolves nested
`{{variable}}` placeholders recursively with fail-fast error reporting on missing
keys, and computes platform-safe watermark coordinates verified against `safe_zones.py`.
"""
from __future__ import annotations

import argparse
import copy
import json
import pathlib
import re
from typing import Any

import safe_zones

ROOT = pathlib.Path(__file__).resolve().parent.parent
BRANDS_DIR = ROOT / "studio_kit" / "brands"
VAR_PATTERN = re.compile(r"\{\{\s*([a-zA-Z0-9_.-]+)\s*\}\}")

ASPECT_TO_RESOLUTION = {
    "16x9": (1920, 1080, "youtube_16x9"),
    "9x16": (1080, 1920, "universal_vertical"),
}


class UnresolvedBrandVariableError(ValueError):
    """Raised when one or more `{{variable}}` placeholders have no supplied value."""

    def __init__(self, missing_keys: list[str], locations: list[dict[str, str]]) -> None:
        self.missing_keys = sorted(set(missing_keys))
        self.locations = locations
        locs = ", ".join(f"{item['key']} @ {item['path']}" for item in locations[:8])
        super().__init__(f"Unresolved brand variable(s): {', '.join(self.missing_keys)} ({locs})")


def list_brand_kits(brands_dir: str | pathlib.Path | None = None) -> list[str]:
    """Return sorted brand profile stems available under `studio_kit/brands/`."""
    bdir = pathlib.Path(brands_dir) if brands_dir else BRANDS_DIR
    if not bdir.exists():
        return []
    return sorted(p.stem for p in bdir.glob("*.json") if p.is_file())


def load_brand_kit(name_or_path: str | pathlib.Path | None = None, *, brands_dir: str | pathlib.Path | None = None) -> dict[str, Any]:
    """Load a brand kit profile JSON by name (`default`) or explicit file path."""
    bdir = pathlib.Path(brands_dir) if brands_dir else BRANDS_DIR
    if name_or_path is None:
        target = bdir / "default.json"
    else:
        cand = pathlib.Path(name_or_path)
        if cand.exists() and cand.is_file():
            target = cand
        elif (bdir / f"{name_or_path}.json").exists():
            target = bdir / f"{name_or_path}.json"
        elif (ROOT / cand).exists() and (ROOT / cand).is_file():
            target = ROOT / cand
        else:
            raise FileNotFoundError(f"Brand kit '{name_or_path}' not found in {bdir} or as file path.")
    return json.loads(target.read_text(encoding="utf-8"))


def resolve_variables(
    data: Any,
    variables: dict[str, Any],
    *,
    strict: bool = True,
    _path: str = "$",
) -> Any:
    """Recursively substitute `{{key}}` tokens inside dicts, lists, and strings."""
    missing: list[dict[str, str]] = []

    def _walk(node: Any, cur_path: str) -> Any:
        if isinstance(node, str):
            def _repl(match: re.Match[str]) -> str:
                key = match.group(1)
                if key in variables and variables[key] is not None:
                    return str(variables[key])
                missing.append({"key": key, "path": cur_path})
                return match.group(0)

            return VAR_PATTERN.sub(_repl, node)
        if isinstance(node, list):
            return [_walk(v, f"{cur_path}[{idx}]") for idx, v in enumerate(node)]
        if isinstance(node, dict):
            return {k: _walk(v, f"{cur_path}.{k}") for k, v in node.items()}
        return node

    resolved = _walk(data, _path)
    if strict and missing:
        raise UnresolvedBrandVariableError([m["key"] for m in missing], missing)
    return resolved


def compute_safe_watermark_rect(
    platform_key: str,
    width: int,
    height: int,
    *,
    corner: str = "top_right",
    box_w_pct: float = 0.22,
    box_h_pct: float = 0.042,
    margin_pct: float = 0.012,
) -> dict[str, Any]:
    """Compute a normalized watermark rectangle strictly inside `safe_zones.PLATFORM_DANGER_ZONES`."""
    if platform_key not in safe_zones.PLATFORM_DANGER_ZONES:
        raise KeyError(f"Unknown platform '{platform_key}'. Available: {list(safe_zones.PLATFORM_DANGER_ZONES)}")
    if corner not in ("top_left", "top_right", "bottom_left", "bottom_right"):
        raise ValueError(f"Unsupported corner '{corner}'. Use top_left, top_right, bottom_left, or bottom_right.")

    safe_box = safe_zones.PLATFORM_DANGER_ZONES[platform_key]["safe_box"]
    s_left = float(safe_box["left"])
    s_right = float(safe_box["right"])
    s_top = float(safe_box["top"])
    s_bottom = float(safe_box["bottom"])

    max_w = max(0.05, s_right - s_left - 2.0 * margin_pct)
    max_h = max(0.02, s_bottom - s_top - 2.0 * margin_pct)
    w_frac = min(float(box_w_pct), max_w)
    h_frac = min(float(box_h_pct), max_h)

    if corner.endswith("left"):
        x_frac = s_left + margin_pct
    else:
        x_frac = s_right - margin_pct - w_frac

    if corner.startswith("top"):
        y_frac = s_top + margin_pct
    else:
        y_frac = s_bottom - margin_pct - h_frac

    rect_px = {
        "x": round(x_frac * width, 2),
        "y": round(y_frac * height, 2),
        "width": round(w_frac * width, 2),
        "height": round(h_frac * height, 2),
    }
    audit = safe_zones.check_rect_against_platform(rect_px, width, height, platform=platform_key)
    if not audit["safe"]:
        raise RuntimeError(f"Computed watermark rect collided with {platform_key}: {audit}")

    return {
        "left_pct": round(x_frac * 100.0, 3),
        "top_pct": round(y_frac * 100.0, 3),
        "width_pct": round(w_frac * 100.0, 3),
        "height_pct": round(h_frac * 100.0, 3),
        "rect_px": rect_px,
        "platform": platform_key,
        "corner": corner,
        "safe_ok": True,
    }


def apply_brand_kit_to_sheet(
    sheet: dict[str, Any],
    brand_kit: dict[str, Any] | None = None,
    *,
    overrides: dict[str, Any] | None = None,
    strict: bool = True,
    aspect: str = "16x9",
) -> dict[str, Any]:
    """Merge Brand Kit + sheet variables + overrides, resolve `{{var}}` strictly, and attach safe watermark."""
    kit = copy.deepcopy(brand_kit or load_brand_kit("default"))
    merged_vars: dict[str, Any] = {}
    merged_vars.update(kit.get("vars") or {})
    merged_vars.update(sheet.get("brand_vars") or {})
    merged_vars.update(overrides or {})

    # Resolve variables inside kit strings first (e.g., watermark.text = "{{brand}}")
    resolved_kit = resolve_variables(kit, merged_vars, strict=strict, _path="$brand_kit")
    resolved_sheet = resolve_variables(copy.deepcopy(sheet), merged_vars, strict=strict, _path="$beat_sheet")

    overlays = resolved_sheet.setdefault("overlays", {})
    overlays["brand_theme"] = {
        "name": resolved_kit.get("name", "default"),
        "palette": resolved_kit.get("palette") or {},
        "fonts": resolved_kit.get("fonts") or {},
    }

    wm = copy.deepcopy(resolved_kit.get("watermark") or {})
    sheet_wm = resolved_sheet.get("watermark")
    if isinstance(sheet_wm, dict):
        wm.update(sheet_wm)
    if wm.get("enabled"):
        default_w, default_h, default_plat = ASPECT_TO_RESOLUTION.get(aspect, (1920, 1080, "youtube_16x9"))
        target_plat = str(resolved_sheet.get("target_platform") or default_plat)
        if aspect == "9x16" and target_plat == "youtube_16x9":
            target_plat = "universal_vertical"
        rect = compute_safe_watermark_rect(
            target_plat,
            default_w,
            default_h,
            corner=str(wm.get("corner", "top_right")),
        )
        overlays["watermark"] = {
            "enabled": True,
            "text": str(wm.get("text", "")),
            "corner": rect["corner"],
            "opacity": float(wm.get("opacity", 0.72)),
            "font_size_px": int(wm.get("font_size_px", 22)),
            "left_pct": rect["left_pct"],
            "top_pct": rect["top_pct"],
            "width_pct": rect["width_pct"],
            "height_pct": rect["height_pct"],
            "platform": rect["platform"],
        }
    return resolved_sheet


def main() -> int:
    ap = argparse.ArgumentParser(description="Multi-profile Brand Kit & fail-fast {{var}} resolver.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="List available brand kits under studio_kit/brands/")

    p_res = sub.add_parser("resolve", help="Resolve a beat sheet against a brand kit")
    p_res.add_argument("--beat-sheet", required=True)
    p_res.add_argument("--brand", default="default")
    p_res.add_argument("--var", action="append", default=[], help="Override variable key=value")
    p_res.add_argument("--aspect", choices=("16x9", "9x16"), default="16x9")

    p_wm = sub.add_parser("watermark-check", help="Check safe-zone geometry for a watermark corner")
    p_wm.add_argument("--platform", default="universal_vertical")
    p_wm.add_argument("--corner", default="top_right")
    p_wm.add_argument("--aspect", choices=("16x9", "9x16"), default="9x16")

    args = ap.parse_args()
    if args.cmd == "list":
        print(json.dumps({"brands": list_brand_kits()}, indent=2))
        return 0
    if args.cmd == "watermark-check":
        w, h, _ = ASPECT_TO_RESOLUTION[args.aspect]
        print(json.dumps(compute_safe_watermark_rect(args.platform, w, h, corner=args.corner), indent=2))
        return 0

    ov_vars: dict[str, str] = {}
    for item in args.var:
        if "=" in item:
            k, v = item.split("=", 1)
            ov_vars[k.strip()] = v.strip()
    bk = load_brand_kit(args.brand)
    raw = json.loads(pathlib.Path(args.beat_sheet).read_text(encoding="utf-8"))
    resolved = apply_brand_kit_to_sheet(raw, bk, overrides=ov_vars, strict=True, aspect=args.aspect)
    print(json.dumps(resolved, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
