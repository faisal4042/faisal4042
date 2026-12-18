"""Generate the hero banner and every content card from data/*.json.

Usage: python scripts/generate_assets.py
Each asset is written twice (dark and light) so the README can follow the
visitor's GitHub theme.
"""
from __future__ import annotations

from svgkit import (
    FULL, HALF, MONO, PAD, SANS, THIRD, clean, count_pill_rows, document, esc, frame, icon,
    icon_tile, load, mono, mono_w, pill, pill_rows, slug, text, wrap, write_pair,
)

BODY = 12.5   # body text size
LEAD = 18     # body line height
INNER = HALF - 2 * PAD


# ------------------------------------------------------------------ hero ----

def _phrase_timing(index: int, count: int) -> tuple[str, str]:
    """Opacity keyframes that show phrase `index` during its own slot of the loop."""
    slot = 1 / count
    start = index * slot
    points = [(0, 0), (start, 0), (start + 0.1 * slot, 1), (start + 0.9 * slot, 1), (start + slot, 0), (1, 0)]
    cleaned: list[tuple[float, int]] = []
    for time, value in points:
        time = round(min(max(time, 0), 1), 4)
        if cleaned and cleaned[-1][0] == time:
            cleaned[-1] = (time, value) if time == 0 else cleaned[-1]
            continue
        cleaned.append((time, value))
    return ";".join(str(v) for _, v in cleaned), ";".join(f"{k:g}" for k, _ in cleaned)


def _phrases(phrases: list[str], x: float, y: float, size: float, t: dict, centered: bool) -> str:
    out = []
    loop = round(len(phrases) * 3.6, 1)
    for i, phrase in enumerate(phrases):
        values, key_times = _phrase_timing(i, len(phrases))
        width = mono_w(phrase, size)
        group = (
            f'<g opacity="{1 if i == 0 else 0}">'
            f'<animate attributeName="opacity" values="{values}" keyTimes="{key_times}" dur="{loop}s" repeatCount="indefinite"/>'
        )
        if centered:
            group += mono(x, y, phrase, size, t["hero_line"], anchor="middle")
        else:
            group += mono(x, y, phrase, size, t["hero_line"])
            group += (
                f'<rect x="{round(x + width + 5, 1)}" y="{y - size + 2}" width="{round(size * 0.55, 1)}" height="{size + 1}" '
                f'fill="{t["a1"]}"><animate attributeName="opacity" values="1;1;0;0" keyTimes="0;0.5;0.5;1" '
                f'dur="1.1s" repeatCount="indefinite"/></rect>'
            )
        out.append(group + "</g>")
    return "".join(out)


def _headline(parts: list[str], t: dict) -> str:
    spans = [esc(parts[0])]
    for part in parts[1:]:
        spans.append(f'<tspan dx="10" fill="{t["a1"]}">|</tspan><tspan dx="10">{esc(part)}</tspan>')
    return "".join(spans)


def hero(profile: dict, t: dict) -> str:
    w, h = FULL, 280
    c = t["hero"]
    parts = [p.strip() for p in profile["headline"].split("|")]
    half = (len(parts) + 1) // 2
    phrases = profile["rotating_phrases"]
    cx, cy, r = 712, 140, 92

    defs = (
        f'<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{c[0]}"/>'
        f'<stop offset="0.55" stop-color="{c[1]}"/><stop offset="1" stop-color="{c[2]}"/></linearGradient>'
        f'<pattern id="grid" width="28" height="28" patternUnits="userSpaceOnUse"><path d="M28 0 H0 V28" fill="none" '
        f'stroke="{t["hero_grid"]}" stroke-opacity="{t["hero_grid_op"]}"/></pattern>'
        f'<radialGradient id="glow"><stop offset="0" stop-color="{t["a1"]}" stop-opacity="{t["hero_glow_op"]}"/>'
        f'<stop offset="1" stop-color="{t["a1"]}" stop-opacity="0"/></radialGradient>'
        f'<linearGradient id="sweep" gradientUnits="userSpaceOnUse" x1="{r}" y1="0" x2="{round(r * 0.6)}" y2="{-round(r * 0.6)}">'
        f'<stop offset="0" stop-color="{t["a1"]}" stop-opacity="0.34"/><stop offset="1" stop-color="{t["a1"]}" stop-opacity="0"/></linearGradient>'
        f'<clipPath id="clip"><rect width="{w}" height="{h}" rx="14"/></clipPath>'
        "<style>.m{display:none}@media (max-width:520px){.d{display:none}.m{display:inline}}</style>"
    )

    diag = round(r * 0.7071, 1)
    radar = (
        f'<g class="d" transform="translate({cx} {cy})">'
        + "".join(f'<circle r="{rr}" fill="none" stroke="{t["a1"]}" stroke-opacity="0.24"/>' for rr in (r, round(r * 0.66), round(r * 0.33)))
        + f'<path d="M{-r} 0 H{r} M0 {-r} V{r}" stroke="{t["a1"]}" stroke-opacity="0.14"/>'
        f'<g><path d="M0 0 L{r} 0 A{r} {r} 0 0 0 {diag} {-diag} Z" fill="url(#sweep)"/>'
        f'<line x1="0" y1="0" x2="{r}" y2="0" stroke="{t["a1"]}" stroke-opacity="0.75" stroke-width="1.5"/>'
        '<animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="9s" repeatCount="indefinite"/></g>'
        + "".join(
            f'<circle cx="{bx}" cy="{by}" r="3.5" fill="{t["a2"]}" opacity="0.25">'
            f'<animate attributeName="opacity" values="0.2;1;0.2" dur="3s" begin="{delay}s" repeatCount="indefinite"/></circle>'
            for bx, by, delay in ((38, -40, 0.3), (-52, -18, 1.2), (-22, 50, 2.0), (56, 34, 2.6))
        )
        + f'<circle r="4" fill="{t["a1"]}"/></g>'
    )

    desktop = (
        '<g class="d">'
        + text(50, 80, "HELLO, I'M", 12, t["accent_text"], 600, MONO, extra=' letter-spacing="3"')
        + text(46, 148, profile["name"], 76, t["hero_title"], 700, extra=' letter-spacing="-1"')
        + f'<text x="50" y="184" font-family="{SANS}" font-size="16" fill="{t["hero_sub"]}">{_headline(parts, t)}</text>'
        + '<rect x="50" y="202" width="56" height="3" rx="1.5" fill="url(#ag)"/>'
        + mono(50, 242, ">", 15, t["a1"], 700)
        + _phrases(phrases, 70, 242, 15, t, centered=False)
        + "</g>"
    )

    mid = w / 2
    mobile = (
        '<g class="m">'
        + text(mid, 112, profile["name"], 92, t["hero_title"], 700, anchor="middle", extra=' letter-spacing="-1"')
        + f'<text x="{mid}" y="160" text-anchor="middle" font-family="{SANS}" font-size="29" fill="{t["hero_sub"]}">{_headline(parts[:half], t)}</text>'
        + (f'<text x="{mid}" y="198" text-anchor="middle" font-family="{SANS}" font-size="29" fill="{t["hero_sub"]}">{_headline(parts[half:], t)}</text>' if parts[half:] else "")
        + _phrases(phrases, mid, 246, 23, t, centered=True)
        + "</g>"
    )

    body = (
        '<g clip-path="url(#clip)">'
        f'<rect width="{w}" height="{h}" fill="url(#bg)"/><rect width="{w}" height="{h}" fill="url(#grid)"/>'
        f'<circle cx="{cx}" cy="{cy}" r="250" fill="url(#glow)"><animate attributeName="cx" values="{cx - 50};{cx + 40};{cx - 50}" '
        'dur="18s" repeatCount="indefinite"/></circle>'
        f"{radar}{desktop}{mobile}</g>"
        f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="14" fill="none" stroke="{t["border"]}" stroke-opacity="{t["border_op"]}"/>'
    )
    label = f'{profile["name"]}. {profile["headline"]}. ' + ". ".join(phrases) + "."
    return document(w, h, label, body, t, defs)


# ----------------------------------------------------------------- cards ----

def building_card(item: dict, t: dict) -> str:
    w, h = HALF, 104
    lines = wrap(item["description"], w - 86 - PAD, BODY)[:2]
    shift = 8 if len(lines) == 1 else 0
    body = frame(w, h, t) + icon_tile(item["icon"], PAD, 28, 48, t)
    body += text(86, 43 + shift, item["title"], 15, t["t1"], 600)
    for i, line in enumerate(lines):
        body += text(86, 63 + shift + i * 17, line, BODY, t["t2"])
    return document(w, h, f'{item["title"]}. {item["description"]}', body, t)


def expertise_card(item: dict, t: dict, desc_rows: int, tech_rows: int) -> str:
    w = HALF
    pills_y = 86 + desc_rows * LEAD - 4
    h = pills_y + tech_rows * 26 - 6 + PAD
    body = frame(w, h, t) + icon_tile(item["icon"], PAD, PAD, 40, t)
    body += text(76, 49, item["title"], 15, t["t1"], 600)
    for i, line in enumerate(wrap(item["description"], INNER, BODY)):
        body += text(PAD, 86 + i * LEAD, line, BODY, t["t2"])
    body += pill_rows(item["tech"], PAD, pills_y, INNER, t)[0]
    label = f'{item["title"]}. {item["description"]} Technologies: {", ".join(item["tech"])}.'
    return document(w, h, label, body, t)


def project_card(item: dict, t: dict, desc_rows: int, tech_rows: int) -> str:
    w = HALF
    pills_y = 100 + desc_rows * LEAD - 4
    h = pills_y + tech_rows * 26 - 6 + PAD
    private = item.get("source", "private") != "public"
    source = "Private source code" if private else "Open source"

    body = frame(w, h, t) + icon_tile(item["icon"], PAD, PAD, 44, t)
    body += text(80, 42, item["title"], 16, t["t1"], 600)
    status, status_w = pill(80, 50, item["status"], t, accent=True)
    sx = round(80 + status_w + 10, 1)
    body += status + icon("lock" if private else "globe", sx, 54, 12, t["t3"], 2)
    body += text(sx + 16, 64, source, 11.5, t["t3"])
    for i, line in enumerate(wrap(item["description"], INNER, BODY)):
        body += text(PAD, 100 + i * LEAD, line, BODY, t["t2"])
    body += pill_rows(item["tech"], PAD, pills_y, INNER, t)[0]
    label = f'{item["title"]} ({item["status"]}, {source.lower()}). {item["description"]} Stack: {", ".join(item["tech"])}.'
    return document(w, h, label, body, t)


def stack_card(item: dict, t: dict, rows: int) -> str:
    w = HALF
    h = 76 + rows * 26 - 6 + PAD
    body = frame(w, h, t) + icon_tile(item["icon"], PAD, PAD, 36, t)
    body += text(72, 47, item["title"], 15, t["t1"], 600)
    body += pill_rows(item["items"], PAD, 76, INNER, t)[0]
    return document(w, h, f'{item["title"]}: {", ".join(item["items"])}.', body, t)


def _status_mark(status: str, x: float, y: float, size: float, t: dict) -> str:
    """Status is carried by shape as well as colour: check, half disc, hollow ring."""
    r = size / 2
    cx, cy = x + r, y + r
    if status == "applied":
        s = size / 24
        return (
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{t["a1"]}"/>'
            f'<path d="M{x + 7 * s} {y + 12.5 * s} L{x + 10.6 * s} {y + 16 * s} L{x + 17 * s} {y + 8.5 * s}" fill="none" '
            f'stroke="{t["card"]}" stroke-width="{round(2.6 * s, 2)}" stroke-linecap="round" stroke-linejoin="round"/>'
        )
    ring = f'<circle cx="{cx}" cy="{cy}" r="{r - 0.75}" fill="none" stroke="{t["a1"]}" stroke-width="1.5"'
    if status == "ongoing":
        return ring + f'/><path d="M{cx} {y + 3} A{r - 3} {r - 3} 0 0 1 {cx} {y + size - 3} Z" fill="{t["a1"]}"/>'
    return ring + ' stroke-dasharray="2.5 2.5"/>'


def research_card(status: str, title: str, items: list[str], t: dict, w: int, height: int) -> str:
    body = frame(w, height, t) + _status_mark(status, PAD, 26, 18, t)
    body += text(52, 40, title, 14.5, t["t1"], 600)
    count = str(len(items))
    body += mono(w - PAD - mono_w(count, 11), 39, count, 11, t["t3"])
    body += f'<path d="M{PAD} 58 H{w - PAD}" stroke="{t["grid"]}"/>'
    y = 84
    for item in items:
        lines = wrap(item, w - 46 - PAD, BODY)
        body += _status_mark(status, PAD + 2, y - 11, 13, t)
        for i, line in enumerate(lines):
            body += text(46, y + i * 16, line, BODY, t["t2"])
        y += 26 + (len(lines) - 1) * 16
    return document(w, height, f'{title}: {", ".join(items)}.', body, t)


def research_height(items: list[str], w: int) -> int:
    rows = sum(26 + (len(wrap(item, w - 46 - PAD, BODY)) - 1) * 16 for item in items)
    return 84 + rows - 26 + PAD - 2


def contact_card(item: dict, t: dict) -> str:
    w, h = 200, 64
    body = frame(w, h, t) + icon_tile(item["icon"], 18, 16, 32, t)
    body += text(62, 28, item["label"].upper(), 9.5, t["t3"], 600, MONO, extra=' letter-spacing="1.2"')
    body += text(62, 45, item["value"], 13.5, t["t1"], 600)
    body += icon("arrow", w - 36, 24, 14, t["t3"], 2)
    return document(w, h, f'{item["label"]}: {item["value"]}', body, t)


# ------------------------------------------------------------------ main ----

def main() -> None:
    profile = load("profile")
    projects = [p for p in load("projects")["projects"] if p.get("publish")]
    categories = [c for c in load("technologies")["categories"] if c.get("items")]

    clean("banners", "hero")
    write_pair("banners/hero", lambda t: hero(profile, t))

    clean("cards", "")
    for i, item in enumerate(profile["currently_building"], 1):
        write_pair(f"cards/building-{i:02d}", lambda t, item=item: building_card(item, t))

    expertise = profile["expertise"]
    if expertise:
        desc = max(len(wrap(e["description"], INNER, BODY)) for e in expertise)
        tech = max(count_pill_rows(e["tech"], INNER) for e in expertise)
        for i, item in enumerate(expertise, 1):
            write_pair(f"cards/expertise-{i:02d}", lambda t, item=item: expertise_card(item, t, desc, tech))

    if projects:
        desc = max(len(wrap(p["description"], INNER, BODY)) for p in projects)
        tech = max(count_pill_rows(p["tech"], INNER) for p in projects)
        for item in projects:
            write_pair(f'cards/project-{slug(item["id"])}', lambda t, item=item: project_card(item, t, desc, tech))

    if categories:
        rows = max(count_pill_rows(c["items"], INNER) for c in categories)
        for i, item in enumerate(categories, 1):
            write_pair(f"cards/stack-{i:02d}", lambda t, item=item: stack_card(item, t, rows))

    research = profile["research"]
    columns = [
        (status, title, [i["title"] for i in research["items"] if i["status"] == status])
        for status, title in research["columns"].items()
    ]
    columns = [c for c in columns if c[2]]
    if columns:
        w = THIRD if len(columns) >= 3 else HALF
        height = max(research_height(items, w) for _, _, items in columns)
        for status, title, items in columns:
            write_pair(f"cards/research-{slug(status)}",
                       lambda t, a=status, b=title, c=items: research_card(a, b, c, t, w, height))

    for item in profile["contact"]:
        if item.get("url") and item.get("value"):
            write_pair(f'cards/contact-{slug(item["label"])}', lambda t, item=item: contact_card(item, t))

    print("assets: hero and cards generated")


if __name__ == "__main__":
    main()
