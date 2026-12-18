"""Generate one card per published certification from data/certifications.json.

Usage:
    python scripts/generate_certifications.py
    python scripts/generate_certifications.py --data sample.json --out some/folder   (preview only)

A certification is rendered only when `publish` is true and its name, issuer and
issue date are filled in. Nothing is invented: missing optional fields are left out,
and the Verified mark needs both `verified: true` and a `verify_url`.
"""
from __future__ import annotations

import argparse
import base64
import json
import sys
from datetime import date
from pathlib import Path

import svgkit
from svgkit import HALF, MONO, PAD, ROOT, document, frame, icon, icon_tile, slug, text, wrap

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".svg": "image/svg+xml", ".webp": "image/webp"}
REQUIRED = ("name", "issuer", "issue_date")
MAX_LOGO_BYTES = 60_000
LOGO = 64       # logo tile size
TEXT_X = 102    # where the text column starts


def parse_date(value: str) -> date | None:
    parts = str(value or "").split("-")
    try:
        if len(parts) == 2:
            return date(int(parts[0]), int(parts[1]), 1)
        if len(parts) == 3:
            return date(int(parts[0]), int(parts[1]), int(parts[2]))
    except ValueError:
        return None
    return None


def pretty(value: str) -> str:
    parsed = parse_date(value)
    return f"{MONTHS[parsed.month - 1]} {parsed.year}" if parsed else ""


def problems(cert: dict) -> list[str]:
    """Reasons a certification cannot be published."""
    found = [f"missing {field}" for field in REQUIRED if not str(cert.get(field, "")).strip()]
    if cert.get("issue_date") and not parse_date(cert["issue_date"]):
        found.append("issue_date must be YYYY-MM or YYYY-MM-DD")
    if cert.get("expiry_date") and not parse_date(cert["expiry_date"]):
        found.append("expiry_date must be YYYY-MM or YYYY-MM-DD")
    if cert.get("verify_url") and not str(cert["verify_url"]).startswith("https://"):
        found.append("verify_url must start with https://")
    return found


def published(data: dict) -> list[dict]:
    """Publishable certifications, grouped in the order of `categories`."""
    order = {name: i for i, name in enumerate(data.get("categories", []))}
    ready = []
    for cert in data.get("certifications", []):
        if not cert.get("publish"):
            continue
        issues = problems(cert)
        if issues:
            print(f'::warning::certification "{cert.get("id", "?")}" skipped: {"; ".join(issues)}')
            continue
        ready.append(cert)
    return sorted(ready, key=lambda c: order.get(c.get("category", ""), len(order)))


def is_verified(cert: dict) -> bool:
    return bool(cert.get("verified")) and bool(cert.get("verify_url"))


def logo_markup(cert: dict, x: float, y: float, size: float, t: dict) -> str:
    """Embed the logo as a data URI (linked images do not load inside README SVGs)."""
    rel = str(cert.get("logo") or "")
    path = (ROOT / rel) if rel else None
    if path and path.is_file() and path.suffix.lower() in MIME and path.stat().st_size <= MAX_LOGO_BYTES:
        data = base64.b64encode(path.read_bytes()).decode("ascii")
        return (
            f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="{round(size * 0.24, 1)}" fill="#ffffff" '
            f'stroke="{t["border"]}" stroke-opacity="{t["border_op"]}"/>'
            f'<image x="{x + 5}" y="{y + 5}" width="{size - 10}" height="{size - 10}" preserveAspectRatio="xMidYMid meet" '
            f'href="data:{MIME[path.suffix.lower()]};base64,{data}"/>'
        )
    if rel:
        print(f'::warning::certification "{cert.get("id", "?")}": logo "{rel}" not usable (missing, unsupported or over 60 KB)')
    return icon_tile("award", x, y, size, t)


def detail_lines(cert: dict) -> list[str]:
    lines = [f'Issued {pretty(cert["issue_date"])}']
    if cert.get("expiry_date"):
        lines[0] += f' · Expires {pretty(cert["expiry_date"])}'
    if cert.get("show_credential_id") and cert.get("credential_id"):
        lines.append(f'Credential ID {cert["credential_id"]}')
    return lines


def plain_name(cert: dict) -> str:
    return " ".join(str(cert["name"]).split())


def name_lines(cert: dict) -> list[str]:
    """Up to three lines. A "\\n" in the name forces a line break at that point."""
    lines: list[str] = []
    for part in str(cert["name"]).split("\n"):
        lines += wrap(part.strip(), HALF - TEXT_X - PAD, 15, 0.56)
    return lines[:3]


def card_height(cert: dict) -> int:
    rows = len(detail_lines(cert)) + (1 if is_verified(cert) else 0)
    return 58 + (len(name_lines(cert)) - 1) * 19 + 20 + 8 + rows * 17 + PAD - 4


def card(cert: dict, t: dict, height: int) -> str:
    w = HALF
    body = frame(w, height, t) + logo_markup(cert, PAD, PAD + 4, LOGO, t)
    category = str(cert.get("category", "")).upper()
    if category:
        body += text(TEXT_X, 36, category[:44], 9, t["t3"], 600, MONO, extra=' letter-spacing="1"')
    y = 58
    for i, line in enumerate(name_lines(cert)):
        body += text(TEXT_X, y + i * 19, line, 15, t["t1"], 600)
    y += (len(name_lines(cert)) - 1) * 19 + 20
    body += text(TEXT_X, y, cert["issuer"], 12.5, t["accent_text"], 600)
    y += 8
    for line in detail_lines(cert):
        y += 17
        body += text(TEXT_X, y, line, 11.5, t["t2"])
    if is_verified(cert):
        y += 17
        body += icon("check", TEXT_X, y - 10, 12, t["a2"], 2.8) + text(TEXT_X + 17, y, "Verified credential", 11.5, t["accent_text"], 600)
    spoken = f'{plain_name(cert)}, issued by {cert["issuer"].rstrip(".")}. ' + ". ".join(detail_lines(cert)) + "."
    if is_verified(cert):
        spoken += " Verified credential."
    return document(w, height, spoken, body, t)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", help="alternative certifications JSON (for previews)")
    parser.add_argument("--out", help="alternative output folder (for previews)")
    args = parser.parse_args()

    if args.data:
        data = json.loads(Path(args.data).read_text(encoding="utf-8"))
    else:
        data = svgkit.load("certifications")
    if args.out:
        svgkit.ASSETS = Path(args.out).resolve()

    svgkit.clean("certifications", "")
    certs = published(data)
    height = max((card_height(c) for c in certs), default=0)
    for cert in certs:
        svgkit.write_pair(f'certifications/{slug(cert["id"])}', lambda t, cert=cert: card(cert, t, height))

    drafts = len(data.get("certifications", [])) - len(certs)
    print(f"certifications: {len(certs)} published, {drafts} held back")
    return 0


if __name__ == "__main__":
    sys.exit(main())
