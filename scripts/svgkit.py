"""Shared building blocks for the profile's SVG assets.

Every generator imports from here so that colours, typography, spacing and card
geometry stay identical across the whole profile. Standard library only.
"""
from __future__ import annotations

import json
import re
import textwrap
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ASSETS = ROOT / "assets"

SANS = "'Segoe UI', system-ui, -apple-system, 'Helvetica Neue', Arial, sans-serif"
MONO = "Consolas, 'Cascadia Mono', SFMono-Regular, Menlo, 'Courier New', monospace"

# Display widths in CSS pixels. GitHub renders a profile README about 846px wide,
# so two HALF cards or three THIRD cards share a row and wrap to one column on a phone.
FULL = 846
HALF = 410
THIRD = 270
PAD = 24  # distance from the image edge to card content

THEMES = {
    "dark": {
        "card": "#0d1626", "border": "#ffffff", "border_op": "0.10",
        "t1": "#f1f5f9", "t2": "#94a3b8", "t3": "#64748b",
        "a1": "#22d3ee", "a2": "#34d399", "accent_text": "#5eead4",
        "tile_op": "0.10", "tile_border_op": "0.35",
        "pill_bg": "#132036", "pill_border": "#223452", "pill_text": "#cbd5e1",
        "bar": "#0ea5c4", "bar_other": "#3b4a61", "grid": "#223046",
        "heat_empty": "#16233a", "heat": ["#0e4a5c", "#0f7289", "#0ea5c4", "#67d8ee"],
        "hero": ["#0b1220", "#0d2233", "#0a3a3d"], "hero_grid": "#ffffff", "hero_grid_op": "0.05",
        "hero_title": "#f8fafc", "hero_sub": "#cbd5e1", "hero_line": "#a5b4c7", "hero_glow_op": "0.20",
    },
    "light": {
        "card": "#ffffff", "border": "#d0d7de", "border_op": "1",
        "t1": "#0f172a", "t2": "#475569", "t3": "#64748b",
        "a1": "#0891b2", "a2": "#0d9488", "accent_text": "#0e7490",
        "tile_op": "0.08", "tile_border_op": "0.30",
        "pill_bg": "#f1f5f9", "pill_border": "#dbe3ec", "pill_text": "#334155",
        "bar": "#0891b2", "bar_other": "#b6c2cf", "grid": "#e2e8f0",
        "heat_empty": "#ebedf0", "heat": ["#b9e6f0", "#5cc5db", "#0891b2", "#0b5368"],
        "hero": ["#f8fafc", "#ecfeff", "#ccfbf1"], "hero_grid": "#0f172a", "hero_grid_op": "0.05",
        "hero_title": "#0f172a", "hero_sub": "#334155", "hero_line": "#475569", "hero_glow_op": "0.22",
    },
}

# 24x24 line icons, drawn with a round stroke.
ICONS = {
    "code": "M8 7 L3 12 L8 17 M16 7 L21 12 L16 17 M13.5 5 L10.5 19",
    "sparkle": "M10 3 L12 9 L18 11 L12 13 L10 19 L8 13 L2 11 L8 9 Z M18 15 L19 18 L22 19 L19 20 L18 23 L17 20 L14 19 L17 18 Z",
    "bolt": "M13 2 L4 14 H11 L10 22 L20 9 H13 Z",
    "chart": "M3 21 H21 M7 17 V11 M12 17 V6 M17 17 V13",
    "plug": "M9 2 V7 M15 2 V7 M6 7 H18 V11 A6 6 0 0 1 6 11 Z M12 17 V22",
    "database": "M4 6 A8 3 0 0 0 20 6 A8 3 0 0 0 4 6 Z M4 6 V18 A8 3 0 0 0 20 18 V6 M4 12 A8 3 0 0 0 20 12",
    "server": "M3 4 H21 V10 H3 Z M3 14 H21 V20 H3 Z M7 7 H7.01 M7 17 H7.01",
    "shield": "M12 2 L20 5 V11 C20 16.5 16.5 20 12 22 C7.5 20 4 16.5 4 11 V5 Z M9 11.5 L11.2 13.8 L15.2 9.6",
    "bot": "M5 8 H19 A2 2 0 0 1 21 10 V17 A2 2 0 0 1 19 19 H5 A2 2 0 0 1 3 17 V10 A2 2 0 0 1 5 8 Z M12 8 V4 M12 4 H12.01 M8.5 13 H8.51 M15.5 13 H15.51 M9 16 H15",
    "radar": "M12 12 L18.5 5.5 M12 3 A9 9 0 1 0 21 12 M12 7 A5 5 0 1 0 17 12 M12 12 H12.01",
    "layers": "M12 3 L21 8 L12 13 L3 8 Z M3 12.5 L12 17.5 L21 12.5 M3 17 L12 22 L21 17",
    "search": "M11 4 A7 7 0 1 0 11 18 A7 7 0 1 0 11 4 Z M16 16 L21 21",
    "flask": "M9 3 H15 M10 3 V9 L4.5 19 A1.5 1.5 0 0 0 6 21 H18 A1.5 1.5 0 0 0 19.5 19 L14 9 V3 M7.5 15 H16.5",
    "award": "M12 3 A6 6 0 1 0 12 15 A6 6 0 1 0 12 3 Z M8.5 14 L7 22 L12 19 L17 22 L15.5 14",
    "tag": "M3 12 V4 H11 L21 14 L14 21 Z M7.5 8 H7.51",
    "cpu": "M7 7 H17 V17 H7 Z M10 10 H14 V14 H10 Z M9 3 V7 M15 3 V7 M9 17 V21 M15 17 V21 M3 9 H7 M3 15 H7 M17 9 H21 M17 15 H21",
    "report": "M6 3 H14 L19 8 V21 H6 Z M14 3 V8 H19 M9 13 H15 M9 17 H15",
    "activity": "M3 12 H7 L10 5 L14 19 L17 12 H21",
    "check": "M5 12.5 L10 17.5 L19 7",
    "lock": "M6 11 H18 V21 H6 Z M8.5 11 V7.5 A3.5 3.5 0 0 1 15.5 7.5 V11",
    "arrow": "M7 17 L17 7 M9 7 H17 V15",
    "star": "M12 3 L14.8 8.9 L21 9.7 L16.4 14 L17.6 20.3 L12 17.2 L6.4 20.3 L7.6 14 L3 9.7 L9.2 8.9 Z",
    "issue": "M12 3 A9 9 0 1 0 12 21 A9 9 0 1 0 12 3 Z M12 8 V13 M12 16.5 H12.01",
    "github": "M6 3 V15 M6 15 A3 3 0 1 0 6 21 A3 3 0 1 0 6 15 Z M18 3 A3 3 0 1 0 18 9 A3 3 0 1 0 18 3 Z M18 9 C18 14 6 11 6 15",
    "x": "M5 4 L19 20 M19 4 L5 20",
    "linkedin": "M5 9 V20 M5 5 H5.01 M10 20 V9 M10 13 C10 8 19 8 19 13 V20",
    "mail": "M3 6 H21 V18 H3 Z M3 7 L12 13 L21 7",
    "globe": "M12 3 A9 9 0 1 0 12 21 A9 9 0 1 0 12 3 Z M3 12 H21 M12 3 C8 7 8 17 12 21 C16 17 16 7 12 3",
}

# Filled 24x24 brand marks (paths from the Simple Icons collection). Colours are the brands' own.
BRANDS = {
    "claude": ("#D97757", "m4.7144 15.9555 4.7174-2.6471.079-.2307-.079-.1275h-.2307l-.7893-.0486-2.6956-.0729-2.3375-.0971-2.2646-.1214-.5707-.1215-.5343-.7042.0546-.3522.4797-.3218.686.0608 1.5179.1032 2.2767.1578 1.6514.0972 2.4468.255h.3886l.0546-.1579-.1336-.0971-.1032-.0972L6.973 9.8356l-2.55-1.6879-1.3356-.9714-.7225-.4918-.3643-.4614-.1578-1.0078.6557-.7225.8803.0607.2246.0607.8925.686 1.9064 1.4754 2.4893 1.8336.3643.3035.1457-.1032.0182-.0728-.164-.2733-1.3539-2.4467-1.445-2.4893-.6435-1.032-.17-.6194c-.0607-.255-.1032-.4674-.1032-.7285L6.287.1335 6.6997 0l.9957.1336.419.3642.6192 1.4147 1.0018 2.2282 1.5543 3.0296.4553.8985.2429.8318.091.255h.1579v-.1457l.1275-1.706.2368-2.0947.2307-2.6957.0789-.7589.3764-.9107.7468-.4918.5828.2793.4797.686-.0668.4433-.2853 1.8517-.5586 2.9021-.3643 1.9429h.2125l.2429-.2429.9835-1.3053 1.6514-2.0643.7286-.8196.85-.9046.5464-.4311h1.0321l.759 1.1293-.34 1.1657-1.0625 1.3478-.8804 1.1414-1.2628 1.7-.7893 1.36.0729.1093.1882-.0183 2.8535-.607 1.5421-.2794 1.8396-.3157.8318.3886.091.3946-.3278.8075-1.967.4857-2.3072.4614-3.4364.8136-.0425.0304.0486.0607 1.5482.1457.6618.0364h1.621l3.0175.2247.7892.522.4736.6376-.079.4857-1.2142.6193-1.6393-.3886-3.825-.9107-1.3113-.3279h-.1822v.1093l1.0929 1.0686 2.0035 1.8092 2.5075 2.3314.1275.5768-.3218.4554-.34-.0486-2.2039-1.6575-.85-.7468-1.9246-1.621h-.1275v.17l.4432.6496 2.3436 3.5214.1214 1.0807-.17.3521-.6071.2125-.6679-.1214-1.3721-1.9246L14.38 17.959l-1.1414-1.9428-.1397.079-.674 7.2552-.3156.3703-.7286.2793-.6071-.4614-.3218-.7468.3218-1.4753.3886-1.9246.3157-1.53.2853-1.9004.17-.6314-.0121-.0425-.1397.0182-1.4328 1.9672-2.1796 2.9446-1.7243 1.8456-.4128.164-.7164-.3704.0667-.6618.4008-.5889 2.386-3.0357 1.4389-1.882.929-1.0868-.0062-.1579h-.0546l-6.3385 4.1164-1.1293.1457-.4857-.4554.0608-.7467.2307-.2429 1.9064-1.3114Z"),
}


def load(name: str):
    """Read data/<name>.json."""
    with open(DATA / f"{name}.json", encoding="utf-8") as fh:
        return json.load(fh)


def slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(value).lower()).strip("-") or "item"


def esc(value) -> str:
    return escape(str(value), {'"': "&quot;"})


def wrap(value: str, width_px: float, font_px: float, factor: float = 0.5) -> list[str]:
    """Wrap sans-serif text to a pixel width, using a conservative average glyph width."""
    chars = max(8, int(width_px / (font_px * factor)))
    return textwrap.wrap(str(value), chars) or [""]


def mono_w(value: str, size: float) -> float:
    return round(len(str(value)) * size * 0.6, 1)


def text(x, y, value, size, fill, weight=None, family=SANS, anchor=None, extra="") -> str:
    attrs = f'x="{x}" y="{y}" font-family="{family}" font-size="{size}" fill="{fill}"'
    if weight:
        attrs += f' font-weight="{weight}"'
    if anchor:
        attrs += f' text-anchor="{anchor}"'
    return f"<text {attrs}{extra}>{esc(value)}</text>"


def mono(x, y, value, size, fill, weight=None, anchor=None) -> str:
    """Monospace text pinned to a known width, so layout does not depend on the viewer's fonts."""
    extra = f' textLength="{mono_w(value, size)}" lengthAdjust="spacingAndGlyphs"'
    return text(x, y, value, size, fill, weight, MONO, anchor, extra)


def icon(name: str, x: float, y: float, size: float, stroke: str = "url(#ig)", width: float = 1.8) -> str:
    path = ICONS.get(name, ICONS["code"])
    scale = round(size / 24, 4)
    return (
        f'<g transform="translate({x} {y}) scale({scale})" fill="none" stroke="{stroke}" '
        f'stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"><path d="{path}"/></g>'
    )


def brand(name: str, x: float, y: float, size: float) -> str:
    colour, path = BRANDS[name]
    return f'<g transform="translate({x} {y}) scale({round(size / 24, 4)})" fill="{colour}"><path d="{path}"/></g>'

def icon_tile(name: str, x: float, y: float, size: float, t: dict) -> str:
    inset = round(size * 0.25, 1)
    return (
        f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="{round(size * 0.26, 1)}" fill="{t["a1"]}" '
        f'fill-opacity="{t["tile_op"]}" stroke="{t["a1"]}" stroke-opacity="{t["tile_border_op"]}"/>'
        + icon(name, x + inset, y + inset, size - 2 * inset)
    )


def frame(w: float, h: float, t: dict, radius: float = 12) -> str:
    """The card surface. A 4px transparent margin keeps neighbouring cards apart."""
    return (
        f'<rect x="4.5" y="4.5" width="{w - 9}" height="{h - 9}" rx="{radius}" fill="{t["card"]}" '
        f'stroke="{t["border"]}" stroke-opacity="{t["border_op"]}"/>'
    )


def pill(x: float, y: float, label: str, t: dict, size: float = 10.5, accent: bool = False) -> tuple[str, float]:
    w = mono_w(label, size) + 18
    if accent:
        box = (
            f'<rect x="{x}" y="{y}" width="{w}" height="20" rx="10" fill="{t["a1"]}" fill-opacity="{t["tile_op"]}" '
            f'stroke="{t["a1"]}" stroke-opacity="{t["tile_border_op"]}"/>'
        )
        fill = t["accent_text"]
    else:
        box = f'<rect x="{x}" y="{y}" width="{w}" height="20" rx="10" fill="{t["pill_bg"]}" stroke="{t["pill_border"]}"/>'
        fill = t["pill_text"]
    return box + mono(round(x + 9, 1), y + 14, label, size, fill), w


def pill_rows(labels: list[str], x: float, y: float, max_w: float, t: dict, size: float = 10.5,
              gap: float = 6, row_h: float = 26) -> tuple[str, int]:
    """Flow pills left to right, wrapping at max_w. Returns the markup and the row count."""
    out, cx, cy, rows = [], x, y, 1
    for label in labels:
        w = mono_w(label, size) + 18
        if cx > x and cx + w > x + max_w:
            cx, cy, rows = x, cy + row_h, rows + 1
        markup, w = pill(round(cx, 1), cy, label, t, size)
        out.append(markup)
        cx += w + gap
    return "".join(out), (rows if labels else 0)


def count_pill_rows(labels: list[str], max_w: float, size: float = 10.5) -> int:
    return pill_rows(labels, 0, 0, max_w, THEMES["dark"], size)[1]


def bar_right(x: float, y: float, w: float, h: float, fill: str, r: float = 4) -> str:
    """Horizontal bar: square at the baseline (left), rounded at the data end (right)."""
    if w <= r:
        return f'<rect x="{x}" y="{y}" width="{max(w, 2)}" height="{h}" fill="{fill}"/>'
    x1 = round(x + w, 1)
    return (
        f'<path d="M{x} {y} H{round(x1 - r, 1)} Q{x1} {y} {x1} {y + r} V{y + h - r} '
        f'Q{x1} {y + h} {round(x1 - r, 1)} {y + h} H{x} Z" fill="{fill}"/>'
    )


def bar_up(x: float, base: float, w: float, h: float, fill: str, r: float = 4) -> str:
    """Column: square at the baseline, rounded at the top."""
    if h <= 0:
        return ""
    if h <= r:
        return f'<rect x="{x}" y="{round(base - max(h, 2), 1)}" width="{w}" height="{max(round(h, 1), 2)}" fill="{fill}"/>'
    top = round(base - h, 1)
    return (
        f'<path d="M{x} {base} V{top + r} Q{x} {top} {x + r} {top} H{x + w - r} '
        f'Q{x + w} {top} {x + w} {top + r} V{base} Z" fill="{fill}"/>'
    )


def document(w: float, h: float, label: str, body: str, t: dict, defs: str = "") -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
        f'role="img" aria-label="{esc(label)}">'
        "<defs>"
        f'<linearGradient id="ig" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="24" y2="24">'
        f'<stop offset="0" stop-color="{t["a1"]}"/><stop offset="1" stop-color="{t["a2"]}"/></linearGradient>'
        f'<linearGradient id="ag" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0" stop-color="{t["a1"]}"/><stop offset="1" stop-color="{t["a2"]}"/></linearGradient>'
        f"{defs}</defs>{body}</svg>\n"
    )


def write_pair(rel_base: str, build) -> None:
    """Render one asset in both themes. `build(theme)` returns the SVG markup."""
    for name, theme in THEMES.items():
        path = ASSETS / f"{rel_base}-{name}.svg"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(build(theme), encoding="utf-8", newline="\n")


def clean(folder: str, prefix: str) -> None:
    """Delete previously generated files so that removed entries do not leave stale assets."""
    target = ASSETS / folder
    if target.is_dir():
        for path in target.glob(f"{prefix}*.svg"):
            path.unlink()


def has_pair(rel_base: str) -> bool:
    return all((ASSETS / f"{rel_base}-{name}.svg").is_file() for name in THEMES)


def svg_size(rel_base: str) -> tuple[int, int]:
    head = (ASSETS / f"{rel_base}-dark.svg").read_text(encoding="utf-8")[:400]
    match = re.search(r'width="([\d.]+)" height="([\d.]+)"', head)
    return int(float(match.group(1))), int(float(match.group(2)))
