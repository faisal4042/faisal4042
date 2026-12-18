"""Collect Claude Code token usage from local session logs and render the usage cards.

Usage:
    python scripts/generate_ai_usage.py            read local logs, update data/claude_usage.json, render
    python scripts/generate_ai_usage.py --offline  render from data/claude_usage.json only

Claude Code keeps session logs on the machine it runs on (~/.claude/projects, or
CLAUDE_CONFIG_DIR). They are not available to GitHub Actions, so the numbers change
only when this script runs on that machine; elsewhere it redraws from the stored file.

What is counted: the token usage the API reported for each request, summed per day and
per model. Requests are de-duplicated by message and request id. Nothing is estimated.

What is stored: per-day, per-model token and request counts. Nothing else is read into
the output: no prompts, replies, file names, project names or session ids.

Claude Code deletes old logs after a while, so stored days are kept and each day only
ever grows (the larger of the stored and the newly counted value wins).
"""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from svgkit import DATA, HALF, PAD, bar_right, bar_up, brand, clean, document, frame, mono, mono_w, text, write_pair

CACHE = DATA / "claude_usage.json"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
FIELDS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
BODY = 12.5


# --------------------------------------------------------------- collect ----

def logs_root() -> Path:
    base = os.environ.get("CLAUDE_CONFIG_DIR") or str(Path.home() / ".claude")
    return Path(base) / "projects"


def read_logs(root: Path) -> dict[str, dict[str, list[int]]]:
    """{day: {model: [input, output, cache write, cache read, requests]}} from the session logs."""
    requests: dict[tuple, tuple] = {}
    for path in root.rglob("*.jsonl"):
        try:
            handle = open(path, encoding="utf-8", errors="replace")
        except OSError:
            continue
        with handle:
            for line in handle:
                if '"usage"' not in line:
                    continue
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                message = entry.get("message") or {}
                usage = message.get("usage")
                model = str(message.get("model") or "")
                day = str(entry.get("timestamp") or "")[:10]
                if entry.get("type") != "assistant" or not usage or not model.startswith("claude") or len(day) != 10:
                    continue
                # A request is logged several times while it streams; the last entry has the final counts.
                requests[(message.get("id"), entry.get("requestId"))] = (
                    day, model, *[int(usage.get(field) or 0) for field in FIELDS])
    days: dict[str, dict[str, list[int]]] = {}
    for day, model, *counts in requests.values():
        row = days.setdefault(day, {}).setdefault(model, [0, 0, 0, 0, 0])
        for i, value in enumerate(counts):
            row[i] += value
        row[4] += 1
    return days


def read_cache() -> dict:
    try:
        cached = json.loads(CACHE.read_text(encoding="utf-8"))
        if isinstance(cached.get("days"), dict):
            return cached
    except (OSError, ValueError):
        pass
    return {"schema": 1, "days": {}}


def collect(argv: list[str]) -> dict:
    cached = read_cache()
    root = logs_root()
    if "--offline" in argv or not root.is_dir():
        return cached
    fresh = read_logs(root)
    if not fresh:
        return cached
    days = {day: {model: list(row) for model, row in models.items()} for day, models in cached["days"].items()}
    for day, models in fresh.items():
        for model, row in models.items():
            old = days.setdefault(day, {}).get(model, [0, 0, 0, 0, 0])
            days[day][model] = [max(a, b) for a, b in zip(old, row)]
    merged = {
        "schema": 1,
        "source": "Claude Code session logs on my workstation",
        "updated_at": cached.get("updated_at", ""),
        "days": {day: dict(sorted(days[day].items())) for day in sorted(days)},
    }
    if merged["days"] != cached["days"] or not merged["updated_at"]:
        merged["updated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        CACHE.write_text(json.dumps(merged, indent=1) + "\n", encoding="utf-8", newline="\n")
    return merged


# --------------------------------------------------------------- summary ----

def model_name(model_id: str) -> str:
    """claude-fable-5-2 -> Fable 5.2, claude-3-5-sonnet-20241022 -> Sonnet 3.5."""
    parts = [p for p in model_id.split("-")[1:] if not re.fullmatch(r"\d{8}", p)]
    words = [p for p in parts if not p.isdigit()]
    numbers = [p for p in parts if p.isdigit()]
    return " ".join([" ".join(w.capitalize() for w in words), ".".join(numbers)]).strip() or model_id


def summary(usage: dict) -> dict:
    days = usage["days"]
    per_model: dict[str, int] = {}
    per_day: dict[str, int] = {}
    totals = [0, 0, 0, 0, 0]
    for day, models in days.items():
        for model, row in models.items():
            tokens = sum(row[:4])
            per_model[model_name(model)] = per_model.get(model_name(model), 0) + tokens
            per_day[day] = per_day.get(day, 0) + tokens
            totals = [a + b for a, b in zip(totals, row)]
    return {
        "total": sum(totals[:4]), "output": totals[1], "requests": totals[4],
        "active_days": sum(1 for v in per_day.values() if v),
        "since": min(days) if days else "", "until": max(days) if days else "",
        "models": sorted(per_model.items(), key=lambda kv: -kv[1]), "per_day": per_day,
    }


def compact(value: int) -> str:
    for limit, suffix in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if value >= limit:
            scaled = value / limit
            shown = f"{scaled:.2f}" if scaled < 10 else f"{scaled:.1f}" if scaled < 100 else f"{scaled:.0f}"
            return shown.rstrip("0").rstrip(".") + suffix if "." in shown else shown + suffix
    return f"{value:,}"


def pretty_day(day: str, year: bool = False) -> str:
    parsed = date.fromisoformat(day)
    return f"{MONTHS[parsed.month - 1]} {parsed.day}" + (f", {parsed.year}" if year else "")


# ---------------------------------------------------------------- render ----

def tile(value: str, label: str, sub: str, t: dict) -> str:
    w, h = 160, 92
    body = frame(w, h, t) + brand("claude", w - 38, 20, 16)
    body += text(20, 46, value, 26, t["t1"], 700)
    body += text(20, 66, label, 11.5, t["t2"], 600)
    body += text(20, 80, sub, 9.5, t["t3"])
    return document(w, h, f"{label} ({sub}): {value}", body, t)


def models_card(info: dict, t: dict, height: int) -> str:
    w = HALF
    rows = info["models"][:6]
    x0, x1 = 128, w - PAD - 52
    top = rows[0][1] or 1
    body = frame(w, height, t) + brand("claude", PAD, 26, 18)
    body += text(PAD + 26, 40, "Tokens by model", 14.5, t["t1"], 600)
    body += text(PAD, 57, "All tokens processed, largest first", 11, t["t3"])
    for i, (name, tokens) in enumerate(rows):
        y = 90 + i * 26
        width = round((x1 - x0) * tokens / top, 1)
        body += text(PAD, y, name, BODY, t["t1"])
        body += bar_right(x0, y - 9, width, 10, t["bar"])
        body += mono(round(x0 + max(width, 2) + 8, 1), y, compact(tokens), 10.5, t["t2"])
    spoken = "Claude Code tokens by model: " + ", ".join(f"{n} {compact(v)}" for n, v in rows) + "."
    return document(w, height, spoken, body, t)


def nice_ceiling(value: int) -> int:
    step = 1
    while True:
        for factor in (2, 3, 4, 5, 10):
            if factor * step >= value:
                return factor * step
        step *= 10


def daily_card(info: dict, t: dict, height: int, span: int = 30) -> str:
    w = HALF
    last = date.fromisoformat(info["until"])
    days = [(last - timedelta(days=span - 1 - i)).isoformat() for i in range(span)]
    values = [info["per_day"].get(day, 0) for day in days]
    top = nice_ceiling(max(max(values), 2))
    peak = values.index(max(values))

    x0, x1, base = 62, w - PAD, height - 46
    plot_h = base - 86
    slot = (x1 - x0) / span
    body = frame(w, height, t) + brand("claude", PAD, 26, 18)
    body += text(PAD + 26, 40, "Daily token usage", 14.5, t["t1"], 600)
    body += text(PAD, 57, f"{pretty_day(days[0])} – {pretty_day(days[-1], year=True)}", 11, t["t3"])
    for tick in (0, top // 2, top):
        y = round(base - plot_h * tick / top, 1)
        label = compact(tick)
        body += f'<path d="M{x0} {y} H{x1}" stroke="{t["grid"]}"/>'
        body += mono(round(x0 - 8 - mono_w(label, 9), 1), y + 3, label, 9, t["t3"])
    bar_w = max(4, int(slot) - 4)
    for i, value in enumerate(values):
        cx = x0 + slot * (i + 0.5)
        bar_h = round(plot_h * value / top, 1)
        body += bar_up(round(cx - bar_w / 2, 1), base, bar_w, bar_h, t["bar"], r=min(3, bar_w / 2))
        if i == peak and value:
            label = compact(value)
            lx = min(max(cx - mono_w(label, 10) / 2, x0), x1 - mono_w(label, 10))
            body += mono(round(lx, 1), round(base - bar_h - 6, 1), label, 10, t["t1"], 600)
    for i, anchor in ((0, "start"), (span // 2, "middle"), (span - 1, "end")):
        cx = x0 if anchor == "start" else x1 if anchor == "end" else x0 + slot * (i + 0.5)
        body += text(round(cx, 1), base + 16, pretty_day(days[i]), 9.5, t["t3"], anchor=anchor)
    spoken = (f"Claude Code tokens per day from {pretty_day(days[0])} to {pretty_day(days[-1], year=True)}: "
              f"peak {compact(values[peak])} on {pretty_day(days[peak])}.")
    return document(w, height, spoken, body, t)


def render(usage: dict) -> None:
    clean("statistics", "claude-")
    info = summary(usage)
    if not info["total"]:
        print("ai usage: no data, section left out")
        return
    since = pretty_day(info["since"], year=True)
    tiles = (
        ("total", compact(info["total"]), "Total tokens", "cached context included"),
        ("output", compact(info["output"]), "Output tokens", "written by the model"),
        ("requests", f'{info["requests"]:,}', "Requests", f"since {since}"),
        ("days", str(info["active_days"]), "Active days", f"since {since}"),
    )
    for key, value, label, sub in tiles:
        write_pair(f"statistics/claude-tile-{key}", lambda t, v=value, a=label, b=sub: tile(v, a, b, t))
    height = max(90 + (min(len(info["models"]), 6) - 1) * 26 + 6 + PAD, 216)
    write_pair("statistics/claude-models", lambda t: models_card(info, t, height))
    write_pair("statistics/claude-daily", lambda t: daily_card(info, t, height))
    print(f'ai usage: {compact(info["total"])} tokens, {info["requests"]:,} requests, '
          f'{info["since"]} to {info["until"]}, {len(info["models"])} models')


def main() -> int:
    render(collect(sys.argv[1:]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
