"""Collect real GitHub statistics and render the statistics cards.

Usage:
    python scripts/generate_statistics.py            fetch, cache in data/stats.json, render
    python scripts/generate_statistics.py --offline  render from the cached data only
    python scripts/generate_statistics.py --reset    accept a public-only result over a cached private one

Token (first one found): PROFILE_STATS_TOKEN, GH_TOKEN, GITHUB_TOKEN.
  - The default GitHub Actions token can only see public data, so the numbers are public-only.
  - A personal token that can read your private repositories adds them to the totals.
    That token is the authorisation: without it, nothing private is counted.

Privacy: only aggregate numbers are stored (totals, language sizes, daily counts).
Repository names, descriptions and URLs are never requested or written anywhere.

Failure handling: if the API cannot be reached, returns something implausible, or would
silently drop from private+public to public-only, the last valid data/stats.json is kept
and the cards are rendered from it. Numbers are never estimated or made up.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone

from svgkit import (
    DATA, HALF, PAD, bar_right, bar_up, clean, document, frame, icon, load, mono, mono_w, text, write_pair,
)

API = "https://api.github.com/graphql"
CACHE = DATA / "stats.json"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

Q_USER = """
query($login: String!) {
  user(login: $login) {
    id
    pullRequests { totalCount }
    issues { totalCount }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}"""

# No repository names, descriptions or URLs are requested.
Q_REPOS = """
query($login: String!, $id: ID!, $cursor: String) {
  user(login: $login) {
    repositories(first: 50, after: $cursor, ownerAffiliations: OWNER, isFork: false) {
      pageInfo { hasNextPage endCursor }
      nodes {
        isPrivate isEmpty stargazerCount pushedAt
        primaryLanguage { name }
        languages(first: 25, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } }
        defaultBranchRef { target { ... on Commit { history(author: {id: $id}) { totalCount } } } }
      }
    }
  }
}"""

TILES = {
    "contributions_year": ("Contributions", "last 12 months", "activity"),
    "commits_total": ("Commits", "default branches, all time", "code"),
    "pull_requests": ("Pull requests", "all time", "github"),
    "repositories": ("Repositories", "owned, forks excluded", "layers"),
    "active_repositories": ("Active repositories", "pushed in last {days} days", "bolt"),
    "issues": ("Issues", "all time", "issue"),
    "stars": ("Stars", "received", "star"),
}


def warn(message: str) -> None:
    print(f"::warning::{message}")


# ----------------------------------------------------------------- fetch ----

def gql(query: str, variables: dict, token: str) -> dict:
    request = urllib.request.Request(
        API,
        data=json.dumps({"query": query, "variables": variables}).encode("utf-8"),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "profile-readme-statistics"},
    )
    last: Exception | None = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = json.load(response)
            if payload.get("errors"):
                # Error text is not echoed: it could quote data from the account.
                kinds = sorted({str(e.get("type", "error")) for e in payload["errors"]})
                raise RuntimeError(f"GitHub API returned errors ({', '.join(kinds)})")
            return payload["data"]
        except urllib.error.HTTPError as error:
            last = RuntimeError(f"GitHub API responded with HTTP {error.code}")
            if error.code in (401, 403, 404):
                break
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
            last = RuntimeError(f"GitHub API not reachable ({type(error).__name__})")
        time.sleep(2 * (attempt + 1))
    raise last or RuntimeError("GitHub API request failed")


def fetch(login: str, token: str, cfg: dict) -> dict:
    user = gql(Q_USER, {"login": login}, token).get("user")
    if not user:
        raise RuntimeError("user not found")

    repos, cursor = [], None
    while True:
        page = gql(Q_REPOS, {"login": login, "id": user["id"], "cursor": cursor}, token)["user"]["repositories"]
        repos += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]

    repos = [r for r in repos if r and not r["isEmpty"]]
    now = datetime.now(timezone.utc)
    window = timedelta(days=int(cfg.get("active_repository_days", 90)))
    excluded = {name.lower() for name in cfg.get("exclude_languages", [])}

    sizes: dict[str, int] = {}
    primary: dict[str, int] = {}
    commits = active = stars = 0
    for repo in repos:
        stars += repo["stargazerCount"]
        target = (repo.get("defaultBranchRef") or {}).get("target") or {}
        commits += (target.get("history") or {}).get("totalCount", 0)
        if repo.get("pushedAt") and now - datetime.fromisoformat(repo["pushedAt"].replace("Z", "+00:00")) <= window:
            active += 1
        for edge in (repo.get("languages") or {}).get("edges") or []:
            name = edge["node"]["name"]
            if name.lower() not in excluded:
                sizes[name] = sizes.get(name, 0) + edge["size"]
        main = (repo.get("primaryLanguage") or {}).get("name")
        if main and main.lower() not in excluded:
            primary[main] = primary.get(main, 0) + 1

    calendar = user["contributionsCollection"]["contributionCalendar"]
    days = [{"date": d["date"], "count": d["contributionCount"]} for w in calendar["weeks"] for d in w["contributionDays"]]

    return {
        "schema": 1,
        "updated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "scope": "public_and_private" if any(r["isPrivate"] for r in repos) else "public",
        "totals": {
            "contributions_year": calendar["totalContributions"],
            "commits_total": commits,
            "pull_requests": user["pullRequests"]["totalCount"],
            "issues": user["issues"]["totalCount"],
            "stars": stars,
            "repositories": len(repos),
            "active_repositories": active,
        },
        "active_repository_days": window.days,
        "languages": {
            "bytes": sorted(({"name": k, "bytes": v} for k, v in sizes.items()), key=lambda i: -i["bytes"]),
            "repositories": sorted(({"name": k, "count": v} for k, v in primary.items()), key=lambda i: (-i["count"], i["name"])),
        },
        "calendar": days,
    }


def check(stats: dict) -> None:
    """Reject anything that does not look like a complete, sane result."""
    totals = stats["totals"]
    for key in TILES:
        if not isinstance(totals.get(key), int) or totals[key] < 0:
            raise RuntimeError(f"implausible value for {key}")
    if len(stats["calendar"]) < 300:
        raise RuntimeError("contribution calendar is incomplete")
    if sum(d["count"] for d in stats["calendar"]) != totals["contributions_year"]:
        raise RuntimeError("contribution calendar does not add up to its total")
    if totals["active_repositories"] > totals["repositories"]:
        raise RuntimeError("more active repositories than repositories")


def read_cache() -> dict | None:
    try:
        cached = json.loads(CACHE.read_text(encoding="utf-8"))
        check(cached)
        return cached
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        return None


def collect(argv: list[str]) -> dict | None:
    profile = load("profile")
    cfg = profile.get("statistics", {})
    cached = read_cache()
    token = next((os.environ[k] for k in ("PROFILE_STATS_TOKEN", "GH_TOKEN", "GITHUB_TOKEN") if os.environ.get(k)), "")

    if "--offline" in argv:
        return cached
    if not token:
        warn("no GitHub token available: keeping the cached statistics")
        return cached

    try:
        fresh = fetch(profile["github_login"], token, cfg)
        check(fresh)
    except Exception as error:  # noqa: BLE001 - any failure falls back to the cache
        warn(f"statistics not refreshed ({error}): keeping the last valid data")
        return cached

    if cached and cached["scope"] == "public_and_private" and fresh["scope"] == "public" and "--reset" not in argv:
        warn("the token can no longer read private repositories (PROFILE_STATS_TOKEN missing or expired): "
             "keeping the last valid data. Run with --reset to switch to public-only statistics.")
        return cached

    CACHE.write_text(json.dumps(fresh, indent=1) + "\n", encoding="utf-8", newline="\n")
    return fresh


# ---------------------------------------------------------------- render ----

def tile(key: str, value: int, days: int, t: dict) -> str:
    w, h = 160, 92
    label, sub, icon_name = TILES[key]
    sub = sub.format(days=days)
    body = frame(w, h, t) + icon(icon_name, w - 38, 20, 16, "url(#ig)", 2)
    body += text(20, 46, f"{value:,}", 26, t["t1"], 700)
    body += text(20, 66, label, 11.5, t["t2"], 600)
    body += text(20, 80, sub, 9.5, t["t3"])
    return document(w, h, f"{label} ({sub}): {value:,}", body, t)


def short(name: str, limit: int = 14) -> str:
    return name if len(name) <= limit else name[: limit - 1] + "…"


def bars_card(title: str, subtitle: str, rows: list[tuple[str, float, str, bool]], height: int, t: dict) -> str:
    """Ranked horizontal bars. rows: (label, value, value label, is_other)."""
    w = HALF
    x0, x1 = 128, w - PAD - 46
    top = max(value for _, value, _, _ in rows) or 1
    body = frame(w, height, t) + text(PAD, 40, title, 14.5, t["t1"], 600) + text(PAD, 57, subtitle, 11, t["t3"])
    for i, (label, value, shown, other) in enumerate(rows):
        y = 90 + i * 26
        width = round((x1 - x0) * value / top, 1)
        body += text(PAD, y, short(label), BODY, t["t1"])
        body += bar_right(x0, y - 9, width, 10, t["bar_other"] if other else t["bar"])
        body += mono(round(x0 + max(width, 2) + 8, 1), y, shown, 10.5, t["t2"])
    spoken = f"{title} ({subtitle}): " + ", ".join(f"{label} {shown}" for label, _, shown, _ in rows) + "."
    return document(w, height, spoken, body, t)


BODY = 12.5


def bars_height(count: int) -> int:
    return 90 + (count - 1) * 26 + 6 + PAD


def language_rows(stats: dict, limit: int) -> tuple[list, list]:
    sizes = stats["languages"]["bytes"]
    total = sum(i["bytes"] for i in sizes)
    by_size = []
    if total:
        for item in sizes[:limit]:
            share = 100 * item["bytes"] / total
            by_size.append((item["name"], share, f"{share:.1f}%", False))
        rest = 100 * sum(i["bytes"] for i in sizes[limit:]) / total
        if rest >= 0.05:
            by_size.append(("Other", rest, f"{rest:.1f}%", True))
    counts = stats["languages"]["repositories"]
    by_repo = [(i["name"], i["count"], str(i["count"]), False) for i in counts[:limit]]
    rest = sum(i["count"] for i in counts[limit:])
    if rest:
        by_repo.append(("Other", rest, str(rest), True))
    return by_size, by_repo


def weeks_of(days: list[dict]) -> list[list[tuple[date, int] | None]]:
    """Group days into Sunday-first columns."""
    columns: list[list] = []
    for entry in days:
        day = date.fromisoformat(entry["date"])
        row = (day.weekday() + 1) % 7
        if row == 0 or not columns:
            columns.append([None] * 7)
        columns[-1][row] = (day, entry["count"])
    return columns


def heatmap(stats: dict, t: dict, height: int, weeks: int = 26) -> str:
    w = HALF
    columns = weeks_of(stats["calendar"])[-weeks:]
    cells = [c for col in columns for c in col if c]
    total = sum(count for _, count in cells)
    active = sorted(count for _, count in cells if count)
    cuts = [active[int(len(active) * q)] for q in (0.25, 0.5, 0.75)] if active else []

    x0, y0, pitch = 50, 86, 13
    body = frame(w, height, t) + text(PAD, 40, "Daily activity", 14.5, t["t1"], 600)
    body += text(PAD, 57, f"Last {len(columns)} weeks · {total:,} contributions", 11, t["t3"])
    for row, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        body += text(PAD, y0 + row * pitch + 8.5, name, 9, t["t3"])

    last_month, last_label = None, -9
    for col, column in enumerate(columns):
        first = next(c for c in column if c)[0]
        if first.month != last_month:
            if last_month is not None or col == 0:
                nxt = next((i for i in range(col + 1, len(columns))
                            if next(c for c in columns[i] if c)[0].month != first.month), len(columns))
                if col - last_label >= 3 and (nxt - col >= 3 or (nxt == len(columns) and nxt - col >= 2)):
                    body += text(x0 + col * pitch, 78, MONTHS[first.month - 1], 9.5, t["t3"])
                    last_label = col
            last_month = first.month
        for row, cell in enumerate(column):
            if not cell:
                continue
            level = sum(1 for cut in cuts if cell[1] > cut) + 1 if cell[1] else 0
            fill = t["heat"][min(level, 4) - 1] if level else t["heat_empty"]
            body += f'<rect x="{x0 + col * pitch}" y="{y0 + row * pitch}" width="10" height="10" rx="2" fill="{fill}"/>'

    ly = y0 + 7 * pitch + 7
    more_x = w - PAD - mono_w("More", 9)
    squares_x = more_x - 6 - (5 * pitch - 3)
    body += mono(round(squares_x - 6 - mono_w("Less", 9), 1), ly + 8.5, "Less", 9, t["t3"])
    for i, fill in enumerate([t["heat_empty"], *t["heat"]]):
        body += f'<rect x="{round(squares_x + i * pitch, 1)}" y="{ly}" width="10" height="10" rx="2" fill="{fill}"/>'
    body += mono(round(more_x, 1), ly + 8.5, "More", 9, t["t3"])
    return document(w, height, f"Daily contribution heatmap: {total:,} contributions in the last {len(columns)} weeks.", body, t)


def nice_ceiling(value: int) -> int:
    step = 1
    while True:
        for factor in (2, 4, 5, 10):
            if factor * step >= value:
                return factor * step
        step *= 10


def monthly(stats: dict, t: dict, height: int, months: int = 12) -> str:
    w = HALF
    sums: dict[str, int] = {}
    for entry in stats["calendar"]:
        sums[entry["date"][:7]] = sums.get(entry["date"][:7], 0) + entry["count"]
    keys = sorted(sums)[-months:]
    values = [sums[k] for k in keys]
    top = nice_ceiling(max(max(values), 2))
    peak = values.index(max(values))

    def label(key: str) -> str:
        return f"{MONTHS[int(key[5:]) - 1]} {key[:4]}"

    x0, x1, base, plot_h = 54, w - PAD, 170, 78
    slot = (x1 - x0) / len(keys)
    body = frame(w, height, t) + text(PAD, 40, "Monthly contributions", 14.5, t["t1"], 600)
    body += text(PAD, 57, f"{label(keys[0])} – {label(keys[-1])}", 11, t["t3"])
    for tick in (0, top // 2, top):
        y = round(base - plot_h * tick / top, 1)
        body += f'<path d="M{x0} {y} H{x1}" stroke="{t["grid"]}"/>'
        body += mono(round(x0 - 8 - mono_w(str(tick), 9), 1), y + 3, str(tick), 9, t["t3"])
    for i, (key, value) in enumerate(zip(keys, values)):
        cx = x0 + slot * (i + 0.5)
        bar_h = round(plot_h * value / top, 1)
        body += bar_up(round(cx - 7, 1), base, 14, bar_h, t["bar"])
        body += text(round(cx, 1), base + 16, MONTHS[int(key[5:]) - 1], 9.5, t["t3"], anchor="middle")
        if i == peak and value:
            body += mono(round(cx - mono_w(str(value), 10) / 2, 1), round(base - bar_h - 6, 1), str(value), 10, t["t1"], 600)
    spoken = "Contributions per month: " + ", ".join(f"{label(k)} {v}" for k, v in zip(keys, values)) + "."
    return document(w, height, spoken, body, t)


def render(stats: dict) -> None:
    cfg = load("profile").get("statistics", {})
    days = int(stats.get("active_repository_days", cfg.get("active_repository_days", 90)))
    clean("statistics", "")

    shown = 0
    for key in cfg.get("tiles", list(TILES)):
        value = stats["totals"].get(key, 0)
        if key in TILES and value > 0:
            write_pair(f"statistics/tile-{key.replace('_', '-')}", lambda t, k=key, v=value: tile(k, v, days, t))
            shown += 1

    by_size, by_repo = language_rows(stats, int(cfg.get("max_languages", 6)))
    height = bars_height(max(len(by_size), len(by_repo), 1))
    if by_size:
        write_pair("statistics/languages-code",
                   lambda t: bars_card("Code distribution", "Share of code by size, per GitHub Linguist", by_size, height, t))
    if by_repo:
        write_pair("statistics/languages-repositories",
                   lambda t: bars_card("Primary language", "Number of repositories per main language", by_repo, height, t))

    if stats["totals"]["contributions_year"] > 0:
        write_pair("statistics/heatmap", lambda t: heatmap(stats, t, 216))
        write_pair("statistics/monthly", lambda t: monthly(stats, t, 216))

    print(f'statistics: {shown} tiles, scope {stats["scope"]}, data from {stats["updated_at"]}')


def main() -> int:
    stats = collect(sys.argv[1:])
    if not stats:
        clean("statistics", "")
        warn("no statistics available yet: the statistics sections are left out of the README")
        return 0
    render(stats)
    return 0


if __name__ == "__main__":
    sys.exit(main())
