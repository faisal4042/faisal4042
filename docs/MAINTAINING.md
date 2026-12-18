# Maintaining this profile

The README and every image in it are generated. You change the profile by editing a
data file; the scripts and the workflow do the rest.

## How it fits together

| You edit | It controls |
| --- | --- |
| `data/profile.json` | Name, headline, rotating phrases, About Me, Currently Building, Technical Expertise, AI Research, statistics settings, Contact |
| `data/projects.json` | Featured Projects |
| `data/technologies.json` | Technology Stack |
| `data/certifications.json` | Professional Certifications |

| Script | What it does |
| --- | --- |
| `scripts/svgkit.py` | Shared colours, typography, icons and card parts. Change the look here, once. |
| `scripts/generate_assets.py` | Hero banner and content cards |
| `scripts/generate_certifications.py` | Certification cards |
| `scripts/generate_statistics.py` | Fetches statistics into `data/stats.json` and draws the statistics cards |
| `scripts/generate_ai_usage.py` | Reads Claude Code token usage from local logs into `data/claude_usage.json` and draws the usage cards |
| `scripts/update_readme.py` | Rebuilds `README.md` |
| `scripts/validate.py` | Checks files, paths and privacy before anything is committed |

Do not edit `README.md`, `assets/`, `data/stats.json` or `data/claude_usage.json` by hand: the next run overwrites them.

Every image exists twice (`-dark.svg` and `-light.svg`) and the README picks the one
that matches the visitor's GitHub theme. Cards are 410px wide, so two sit side by side
on a desktop and stack in one column on a phone.

## Run it locally

Python 3.10 or newer, no packages to install.

```bash
python scripts/generate_statistics.py --offline   # redraw from the cached statistics
python scripts/generate_assets.py
python scripts/generate_certifications.py
python scripts/update_readme.py
python scripts/validate.py
```

To refresh the numbers locally, drop `--offline` and provide a token in `GH_TOKEN`.

## The workflow

`.github/workflows/update-profile.yml` runs every day, on demand (Actions tab, "Run workflow"),
and whenever `data/` or `scripts/` change on `main`. It regenerates everything, validates the
result and commits only if something changed. The commit is made by `github-actions[bot]`,
so it does not count towards your own contribution graph.

It holds no permissions by default; the one job asks for `contents: write` to commit the result.

### Secret: `PROFILE_STATS_TOKEN` (optional)

The token GitHub gives the workflow can only see public data. To count private
repositories in the totals, add a personal access token as a repository secret:

1. GitHub, Settings, Developer settings, Personal access tokens, Fine-grained tokens, Generate new token.
2. Repository access: All repositories.
3. Repository permissions: **Contents: Read-only** and **Metadata: Read-only**. Nothing else.
4. Set an expiry date and copy the token.
5. In this repository: Settings, Secrets and variables, Actions, New repository secret, named `PROFILE_STATS_TOKEN`.

Providing this token is what authorises private data to be counted. Only aggregate
numbers are stored: totals, language sizes and daily contribution counts. Repository
names, descriptions and URLs are never requested, stored or drawn.

If the token is missing, expired or rejected, the run keeps the last valid
`data/stats.json`, prints a warning and still succeeds. Numbers are never estimated.
To switch to public-only statistics on purpose, delete `data/stats.json` (or run
`generate_statistics.py --reset`) and remove the secret.

The note under the statistics always says which of the two the numbers cover.

## Claude Code usage

The "Claude Code Usage" section is counted from the session logs Claude Code keeps on
the machine it runs on. GitHub Actions cannot see those logs, so the workflow only
redraws the cards from `data/claude_usage.json`. To refresh the numbers, run this on
that machine and push:

```bash
python scripts/generate_ai_usage.py
python scripts/update_readme.py
python scripts/validate.py
git add README.md assets data/claude_usage.json
git commit -m "Refresh Claude Code usage"
git push
```

Only per-day, per-model token and request counts are stored. Prompts, replies, file
names, project names and session ids are never written. Claude Code deletes old logs
after a while, so days already stored are kept and the totals keep growing from the
first recorded day. To remove the section, delete `data/claude_usage.json` and the
`claude-*` files in `assets/statistics/`.

## Add a certification

1. Optional: put the issuer's logo in `assets/certifications/logos/` (PNG, JPG, WebP or SVG, under 60 KB).
2. Add an entry to `certifications` in `data/certifications.json`:

```json
{
  "id": "short-unique-id",
  "publish": true,
  "name": "Exact official certification title",
  "issuer": "Issuing organization",
  "category": "Cybersecurity",
  "issue_date": "2026-05",
  "expiry_date": "",
  "credential_id": "",
  "show_credential_id": false,
  "verify_url": "",
  "verified": false,
  "logo": "assets/certifications/logos/issuer.png"
}
```

3. Commit and push. The card and the section appear on the next run.

Rules the generator enforces:

- A card is drawn only when `publish` is true and `name`, `issuer` and `issue_date` are filled in. Anything else stays out of the README, so a draft never shows as a placeholder.
- `category` must be one of the names in `categories`. Cards are grouped in that order and a category with no cards is not shown.
- The credential ID is shown only when `show_credential_id` is true.
- "Verified credential" appears, and the card links to `verify_url`, only when `verified` is true and `verify_url` is set. Use the issuer's own verification page.
- Leave `expiry_date` empty for a certification that does not expire.
- A long name may contain `\n` to choose where it breaks. Names use at most three lines.
- If `publish` is true but a required field is missing or a date is malformed, the card is skipped and the validation step fails, naming the field. Fix the entry or set `publish` to false.

Copy the title, issuer and dates from the certificate itself.

## Add or change a project

Edit `data/projects.json`. `publish: false` hides a project. Keep `source: "private"`
for private work: the card then says "Private source code" and never links anywhere.
A link is added only for `source: "public"` with a real `url`.

Before publishing a project, check that its name and description are ones you are
free to make public, and leave out client names, internal systems and figures.

## Other edits

- **Contact:** fill in `value` and `url` for LinkedIn, Email (`mailto:` link) or Portfolio in `data/profile.json`. Entries left empty are not shown.
- **Research:** each item has a `status`: `applied`, `ongoing` or `exploring`. A column with no items is not shown.
- **Statistics tiles:** reorder or remove keys in `statistics.tiles`. A tile whose value is 0 is hidden.
- **Languages:** add a name to `statistics.exclude_languages` to leave it out of the language charts.
- **Technology Stack:** list only what your projects really use.

## What the validation checks

- Every SVG is well-formed, has both theme variants, and contains no scripts or outside references.
- Every image path in the README exists; every link is `https` or `mailto`; every image has alt text.
- No empty sections and no placeholder text.
- No email addresses other than a published contact, no internal addresses, nothing that looks like a credential.
- With `PROFILE_STATS_TOKEN` present: no private repository name appears in any published file.

A failed check stops the workflow before the commit step, so a broken or leaking
profile is never published.
