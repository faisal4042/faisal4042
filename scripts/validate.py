"""Check the generated profile before it is committed.

Usage: python scripts/validate.py

Fails (exit code 1) on: malformed SVG or JSON, missing files, broken README paths,
placeholder text, and anything that looks like leaked private information.
With a token that can read private repositories, it also confirms that no private
repository name appears anywhere in the published files (names are compared in
memory and never written or printed).
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET

from generate_certifications import problems
from svgkit import ASSETS, DATA, ROOT, THEMES, load

MAX_SVG_BYTES = 120_000
PLACEHOLDERS = re.compile(r"lorem ipsum|\btodo\b|\btbd\b|pending information|example\.com|your[-_ ]name|xxxx", re.I)
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}")
INTERNAL = re.compile(r"localhost|127\.0\.0\.1|\b10\.\d+\.\d+\.\d+|\b192\.168\.\d+\.\d+|\b172\.(1[6-9]|2\d|3[01])\.\d+\.\d+|\.internal\b|\.local\b|\.corp\b", re.I)
SECRET = re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY", re.I)

errors: list[str] = []
warnings: list[str] = []


def fail(message: str) -> None:
    errors.append(message)


def rel(path) -> str:
    return path.relative_to(ROOT).as_posix()


def check_svgs() -> int:
    files = sorted(ASSETS.rglob("*.svg"))
    for path in files:
        name = rel(path)
        try:
            root = ET.parse(path).getroot()
        except ET.ParseError as error:
            fail(f"{name}: not well-formed XML ({error})")
            continue
        if not root.tag.endswith("svg"):
            fail(f"{name}: root element is not <svg>")
        for attribute in ("viewBox", "width", "height"):
            if not root.get(attribute):
                fail(f"{name}: missing {attribute}")
        if not root.get("aria-label"):
            fail(f"{name}: missing aria-label")
        for element in root.iter():
            tag = element.tag.split("}")[-1]
            if tag in ("script", "foreignObject", "iframe"):
                fail(f"{name}: <{tag}> is not allowed")
            for key, value in element.attrib.items():
                if key.split("}")[-1] == "href" and not value.startswith(("#", "data:")):
                    fail(f"{name}: external reference {value[:40]} will not load on GitHub")
                if key.lower().startswith("on"):
                    fail(f"{name}: event handler attribute {key}")
        if path.stat().st_size > MAX_SVG_BYTES:
            fail(f"{name}: {path.stat().st_size // 1024} KB is over the {MAX_SVG_BYTES // 1000} KB budget")
        if name.endswith("-dark.svg") and not path.with_name(path.name.replace("-dark.svg", "-light.svg")).exists():
            fail(f"{name}: no light variant")
        if name.endswith("-light.svg") and not path.with_name(path.name.replace("-light.svg", "-dark.svg")).exists():
            fail(f"{name}: no dark variant")
    return len(files)


def check_data() -> None:
    for name in ("profile", "projects", "technologies", "certifications"):
        try:
            load(name)
        except (OSError, ValueError) as error:
            fail(f"data/{name}.json: {error}")
            return
    profile = load("profile")
    for item in profile["contact"]:
        if bool(item.get("url")) != bool(item.get("value")):
            fail(f'contact "{item.get("label")}": url and value must both be set or both be empty')
        if item.get("url") and not item["url"].startswith(("https://", "mailto:")):
            fail(f'contact "{item.get("label")}": url must start with https:// or mailto:')
    allowed = set(profile["research"]["columns"])
    for item in profile["research"]["items"]:
        if item["status"] not in allowed:
            fail(f'research "{item["title"]}": unknown status {item["status"]}')
    for project in load("projects")["projects"]:
        if project.get("publish") and project.get("url") and project.get("source") != "public":
            fail(f'project "{project["id"]}": a private project must not have a repository url')
    for cert in load("certifications")["certifications"]:
        if cert.get("publish"):
            for issue in problems(cert):
                fail(f'certification "{cert.get("id")}": {issue}')
            if cert.get("verified") and not cert.get("verify_url"):
                fail(f'certification "{cert.get("id")}": verified needs a verify_url')
    stats_file = DATA / "stats.json"
    if stats_file.exists():
        try:
            stats = json.loads(stats_file.read_text(encoding="utf-8"))
            if set(stats) - {"schema", "updated_at", "scope", "totals", "active_repository_days", "languages", "calendar"}:
                fail("data/stats.json: unexpected fields (only aggregate numbers may be stored)")
        except ValueError as error:
            fail(f"data/stats.json: {error}")
    usage_file = DATA / "claude_usage.json"
    if usage_file.exists():
        try:
            usage = json.loads(usage_file.read_text(encoding="utf-8"))
            if set(usage) - {"schema", "source", "updated_at", "days"}:
                fail("data/claude_usage.json: unexpected fields (only aggregate counts may be stored)")
            for day, models in usage.get("days", {}).items():
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
                    fail(f"data/claude_usage.json: unexpected key {day[:20]}")
                for model, row in models.items():
                    if not re.fullmatch(r"claude-[a-z0-9-]+", model) or len(row) != 5 or not all(isinstance(v, int) and v >= 0 for v in row):
                        fail(f"data/claude_usage.json: unexpected entry on {day}")
        except ValueError as error:
            fail(f"data/claude_usage.json: {error}")


def check_readme() -> int:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    paths = re.findall(r'(?:src|srcset)="([^"]+)"', readme)
    for path in paths:
        if path.startswith(("http://", "https://")):
            fail(f"README: remote image {path[:60]} (all images should be local)")
        elif not (ROOT / path).is_file():
            fail(f"README: missing file {path}")
    links = re.findall(r'href="([^"]*)"', readme)
    for link in links:
        if not link.startswith(("https://", "mailto:", "#")):
            fail(f"README: link {link[:60] or '(empty)'} is not https")
    if re.search(r"<img(?![^>]*\balt=\"[^\"]+\")[^>]*>", readme):
        fail("README: image without alt text")
    used = {p for p in paths}
    for path in ASSETS.rglob("*.svg"):
        if rel(path) not in used:
            warnings.append(f"{rel(path)}: generated but not used in the README")
    for heading in re.findall(r"^## (.+)$", readme, re.M):
        body = readme.split(f"## {heading}", 1)[1].split("\n## ", 1)[0].strip()
        if not body:
            fail(f'README: section "{heading}" is empty')
    if re.search(r"[؀-ۿ]", readme):
        fail("README: contains non-English (Arabic) text")
    return len(paths)


def published_files():
    yield ROOT / "README.md"
    yield from sorted(ASSETS.rglob("*.svg"))
    yield from sorted(DATA.glob("*.json"))
    yield from sorted((ROOT / "docs").glob("*.md"))


def check_privacy() -> None:
    for path in published_files():
        content = path.read_text(encoding="utf-8")
        content = re.sub(r"data:[a-z/+.-]+;base64,[A-Za-z0-9+/=]+", "", content)
        name = rel(path)
        found = PLACEHOLDERS.search(content)
        if found and (path.suffix != ".md" or path.name == "README.md"):
            fail(f"{name}: placeholder text ({found.group(0)})")
        for email in EMAIL.findall(content):
            listed = any(c.get("url") == f"mailto:{email}" for c in load("profile")["contact"])
            if not listed:
                fail(f"{name}: contains an email address that is not a published contact")
        if INTERNAL.search(content):
            fail(f"{name}: looks like an internal address ({INTERNAL.search(content).group(0)})")
        if SECRET.search(content):
            fail(f"{name}: looks like a credential")


def private_repository_names() -> list[str] | None:
    """Private repository names, held in memory only. None when no suitable token is available."""
    token = next((os.environ[k] for k in ("PROFILE_STATS_TOKEN", "GH_TOKEN") if os.environ.get(k)), "")
    if not token:
        return None
    query = ('query($login:String!,$cursor:String){user(login:$login){repositories(first:100,after:$cursor,'
             'ownerAffiliations:OWNER,privacy:PRIVATE){pageInfo{hasNextPage endCursor} nodes{name}}}}')
    names, cursor = [], None
    try:
        while True:
            request = urllib.request.Request(
                "https://api.github.com/graphql",
                data=json.dumps({"query": query, "variables": {"login": load("profile")["github_login"], "cursor": cursor}}).encode(),
                headers={"Authorization": f"Bearer {token}", "User-Agent": "profile-readme-validate"},
            )
            with urllib.request.urlopen(request, timeout=30) as response:
                page = json.load(response)["data"]["user"]["repositories"]
            names += [node["name"] for node in page["nodes"]]
            if not page["pageInfo"]["hasNextPage"]:
                return names
            cursor = page["pageInfo"]["endCursor"]
    except Exception:  # noqa: BLE001 - the check is skipped, never fatal
        return None


def check_private_names() -> str:
    names = private_repository_names()
    if names is None:
        return "skipped (no token that can list private repositories)"
    patterns = [re.compile(r"(?<![a-z0-9])" + re.escape(n.lower()) + r"(?![a-z0-9])") for n in names if len(n) >= 4]
    hits = 0
    for path in published_files():
        content = path.read_text(encoding="utf-8").lower()
        if any(p.search(content) for p in patterns):
            hits += 1
            fail(f"{rel(path)}: contains the name of a private repository")
    return f"{len(patterns)} private names checked, {hits} files affected"


def main() -> int:
    svg_count = check_svgs()
    check_data()
    path_count = check_readme()
    check_privacy()
    private = check_private_names()

    total = sum(p.stat().st_size for p in ASSETS.rglob("*.svg"))
    print(f"validate: {svg_count} SVG files ({total // 1024} KB), {len(THEMES)} themes, {path_count} README image paths")
    print(f"validate: private repository names: {private}")
    for message in warnings:
        print(f"::warning::{message}")
    for message in errors:
        print(f"::error::{message}")
    print("validate: FAILED" if errors else "validate: OK")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
