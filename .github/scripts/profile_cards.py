"""Generate Grafana-styled stats panel and clean repository cards for the profile README.

Runs in the "generate profile assets" workflow and writes SVGs into the output dir:
  stats.svg          - Grafana stat panel + top languages breakdown (1000x224)
  pin-<repo>.svg     - Clean Grafana/GitHub hybrid card per owned repo (500x142)

Usage: python profile_cards.py <out_dir>   (env: GH_USER, GITHUB_TOKEN optional)
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from xml.sax.saxutils import escape

USER = os.environ.get("GH_USER", "quanw12")
TOKEN = os.environ.get("GITHUB_TOKEN")

CANVAS = "#111217"
PANEL = "#181b1f"
BORDER = "#2c3235"
TEXT = "#e6edf3"
MUTED = "#8e8e9e"
BLUE = "#5794f2"
GREEN = "#73bf69"
ORANGE = "#ff9830"
YELLOW = "#fade2a"

SANS = "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', Ubuntu, Arial, sans-serif"
MONO = "'Fira Code', 'JetBrains Mono', Consolas, monospace"

LANG_COLORS = {
    "Python": "#5794f2",
    "TypeScript": "#3178c6",
    "JavaScript": "#fade2a",
    "SQL": "#ff9830",
    "TSQL": "#ff9830",
    "PLpgSQL": "#336790",
    "Jupyter Notebook": "#DA5B0B",
    "HTML": "#e0752d",
    "CSS": "#b877d9",
    "Shell": "#73bf69",
    "PowerShell": "#5794f2",
    "Dockerfile": "#384d54",
    "C++": "#f2495c",
    "C": "#8e8e9e",
    "C#": "#73bf69",
    "Go": "#00ADD8",
}
FALLBACK_COLORS = [BLUE, GREEN, ORANGE, YELLOW, "#b877d9", "#f2495c"]


def api(path: str):
    req = urllib.request.Request(f"https://api.github.com{path}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", f"{USER}-profile-cards")
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def lang_color(name: str, idx: int = 0) -> str:
    return LANG_COLORS.get(name, FALLBACK_COLORS[idx % len(FALLBACK_COLORS)])


def fmt(n: int) -> str:
    return f"{n / 1000:.1f}k" if n >= 1000 else str(n)


def fmt_bytes(n: int) -> str:
    if n >= 1_048_576:
        return f"{n / 1_048_576:.1f} MB"
    if n >= 1024:
        return f"{n / 1024:.0f} KB"
    return f"{n} B"


def wrap(text: str, width: int = 58, lines: int = 2) -> list[str]:
    words, out, cur = text.split(), [], ""
    for w in words:
        if cur and len(cur) + len(w) + 1 > width:
            out.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        out.append(cur)
    if len(out) > lines:
        out = out[:lines]
        out[-1] = out[-1][: width - 1].rstrip(" .,;:-") + "…"
    return out


def stats_svg(stats: list[tuple[str, str, str]], langs: list[tuple[str, int]]) -> str:
    sparks = [
        "M0,16 C14,15 24,11 38,9 C50,7 60,4 72,2",
        "M0,15 C16,14 28,12 42,8 C54,6 64,5 72,3",
        "M0,16 C18,15 30,10 44,9 C56,7 64,4 72,2",
        "M0,14 C16,14 30,11 46,8 C58,6 66,5 72,4",
    ]
    tiles = ""
    for i, (label, value, color) in enumerate(stats):
        cx = 32 + (i % 2) * 226
        cy = 62 + (i // 2) * 74
        tiles += f"""  <g class="fade" style="animation-delay:{0.1 * i:.2f}s">
    <rect x="{cx}" y="{cy}" width="212" height="64" rx="4" fill="{CANVAS}" stroke="#24292e"/>
    <text x="{cx + 14}" y="{cy + 20}" fill="{MUTED}" font-size="10.5" font-weight="600" letter-spacing="0.8">{escape(label.upper())}</text>
    <text x="{cx + 14}" y="{cy + 48}" fill="{color}" font-size="24" font-weight="700" font-family="{MONO}">{escape(value)}</text>
    <path transform="translate({cx + 126} {cy + 34})" d="{sparks[i % 4]}" fill="none" stroke="{color}" stroke-opacity="0.55" stroke-width="1.8" stroke-linecap="round"/>
  </g>
"""

    total = sum(b for _, b in langs) or 1
    bar, legend, bx = "", "", 528.0
    bar_w = 438.0
    for i, (name, size) in enumerate(langs):
        w = max(3.0, bar_w * size / total)
        if bx + w > 528.0 + bar_w:
            w = max(0.0, 528.0 + bar_w - bx)
        color = lang_color(name, i)
        bar += f'      <rect x="{bx:.1f}" y="68" width="{w:.1f}" height="12" fill="{color}"/>\n'
        bx += w

        lx = 528 + (i % 2) * 222
        ly = 116 + (i // 2) * 32
        pct = 100 * size / total
        legend += f"""  <g class="fade" style="animation-delay:{0.35 + 0.07 * i:.2f}s">
    <rect x="{lx}" y="{ly - 9}" width="10" height="10" rx="2" fill="{color}"/>
    <text x="{lx + 18}" y="{ly}" fill="{TEXT}" font-size="13" font-weight="500">{escape(name)}</text>
    <text x="{lx + 196}" y="{ly}" text-anchor="end" fill="{MUTED}" font-size="12" font-family="{MONO}">{pct:.1f}%</text>
  </g>
"""
    if not langs:
        legend = f'  <text x="528" y="120" fill="{MUTED}" font-size="13">No language data yet</text>\n'

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="224" viewBox="0 0 1000 224" role="img" aria-label="GitHub stats and top languages">
  <defs>
    <clipPath id="barClip">
      <rect x="528" y="68" width="0" height="12" rx="4">
        <animate attributeName="width" from="0" to="438" dur="1.1s" begin="0.15s" fill="freeze"/>
      </rect>
    </clipPath>
    <style>
      text {{ font-family: {SANS}; }}
      .fade {{ opacity: 0; animation: fade .5s ease-out forwards; }}
      @keyframes fade {{ to {{ opacity: 1; }} }}
    </style>
  </defs>

  <rect x="0.5" y="0.5" width="999" height="223" rx="12" fill="{CANVAS}" stroke="#262b31"/>

  <!-- Left Panel: Stats -->
  <rect x="16" y="14" width="474" height="196" rx="4" fill="{PANEL}" stroke="{BORDER}"/>
  <text x="32" y="38" fill="#d8d9da" font-size="13.5" font-weight="600">GitHub telemetry</text>
  <line x1="16" y1="48" x2="490" y2="48" stroke="#24292e"/>
{tiles}
  <!-- Right Panel: Top Languages -->
  <rect x="504" y="14" width="480" height="196" rx="4" fill="{PANEL}" stroke="{BORDER}"/>
  <text x="528" y="38" fill="#d8d9da" font-size="13.5" font-weight="600">Top languages</text>
  <line x1="504" y1="48" x2="984" y2="48" stroke="#24292e"/>
  <rect x="528" y="68" width="438" height="12" rx="4" fill="#22262c"/>
  <g clip-path="url(#barClip)">
{bar}  </g>
{legend}</svg>
"""


def pin_svg(repo: dict) -> str:
    name = repo["name"]
    desc = repo.get("description") or "No description yet."
    lines = "".join(
        f'  <text x="26" y="{65 + 19 * i}" fill="{MUTED}" font-size="13">{escape(line)}</text>\n'
        for i, line in enumerate(wrap(desc, width=57, lines=2))
    )

    lang = repo.get("language") or ""
    accent = lang_color(lang) if lang else BLUE

    lang_badge = ""
    if lang:
        lang_badge = (
            f'  <circle cx="{476 - len(lang) * 7.2:.0f}" cy="31" r="4.5" fill="{accent}"/>\n'
            f'  <text x="480" y="35" text-anchor="end" fill="#ccccdc" font-size="12" font-family="{MONO}">{escape(lang)}</text>\n'
        )

    topics = (repo.get("topics") or [])[:3]
    pills, px = "", 26.0
    for t in topics:
        lbl = t.lower()[:18]
        pw = len(lbl) * 6.6 + 16
        if px + pw > 370:
            break
        pills += (
            f'  <rect x="{px:.0f}" y="106" width="{pw:.0f}" height="19" rx="3" fill="{CANVAS}" stroke="#262b31"/>\n'
            f'  <text x="{px + pw / 2:.0f}" y="119" text-anchor="middle" fill="{MUTED}" font-size="10.5" font-family="{MONO}">{escape(lbl)}</text>\n'
        )
        px += pw + 6

    stars = repo.get("stargazers_count", 0)
    forks = repo.get("forks_count", 0)
    updated = (repo.get("pushed_at") or "")[:7]
    right_meta = f"★ {fmt(stars)}" + (f"  ⑂ {fmt(forks)}" if forks else "") if stars else f"updated {updated}"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="500" height="140" viewBox="0 0 500 140" role="img" aria-label="{escape(name)}">
  <style>
    text {{ font-family: {SANS}; }}
    .fade {{ opacity: 0; animation: fade .5s ease-out forwards; }}
    @keyframes fade {{ to {{ opacity: 1; }} }}
  </style>
  <rect x="0.5" y="0.5" width="499" height="139" rx="8" fill="{PANEL}" stroke="{BORDER}"/>
  <rect x="0.5" y="16" width="3" height="108" rx="1.5" fill="{accent}"/>
  <g class="fade">
    <path transform="translate(26 22)" fill="{MUTED}" d="M2 2.5A2.5 2.5 0 0 1 4.5 0h8.75a.75.75 0 0 1 .75.75v12.5a.75.75 0 0 1-.75.75h-2.5a.75.75 0 0 1 0-1.5h1.75v-2h-8a1 1 0 0 0-.714 1.7.75.75 0 1 1-1.072 1.05A2.495 2.495 0 0 1 2 11.5Zm10.5-1h-8a1 1 0 0 0-1 1v6.708A2.486 2.486 0 0 1 4.5 9h8ZM5 12.25a.25.25 0 0 1 .25-.25h3.5a.25.25 0 0 1 .25.25v3.25a.25.25 0 0 1-.4.2l-1.45-1.087a.249.249 0 0 0-.3 0L5.4 15.7a.25.25 0 0 1-.4-.2Z"/>
    <text x="50" y="35" fill="{BLUE}" font-size="16.5" font-weight="700">{escape(name)}</text>
{lang_badge}{lines}{pills}    <text x="480" y="120" text-anchor="end" fill="#6e7681" font-size="11" font-family="{MONO}">{escape(right_meta)}</text>
  </g>
</svg>
"""


def main() -> None:
    out = sys.argv[1] if len(sys.argv) > 1 else "dist"
    os.makedirs(out, exist_ok=True)

    user = api(f"/users/{USER}")
    repos = [r for r in api(f"/users/{USER}/repos?per_page=100&type=owner") if not r.get("fork")]
    try:
        commits = api(f"/search/commits?q=author:{USER}&per_page=1").get("total_count", 0)
    except Exception:
        commits = 0

    langs: dict[str, int] = {}
    for r in repos:
        if r["name"] == USER:
            continue
        for name, size in api(f"/repos/{USER}/{r['name']}/languages").items():
            langs[name] = langs.get(name, 0) + size

    total_bytes = sum(langs.values())
    top = sorted(langs.items(), key=lambda kv: kv[1], reverse=True)[:6]
    total_stars = sum(r.get("stargazers_count", 0) for r in repos)

    fourth = (
        ("Stars earned", fmt(total_stars), YELLOW)
        if total_stars >= 5
        else ("Languages", str(len(langs)), YELLOW)
    )
    stats = [
        ("Total commits", fmt(commits), BLUE),
        ("Public repos", fmt(user.get("public_repos", len(repos))), GREEN),
        ("Open-source code", fmt_bytes(total_bytes), ORANGE),
        fourth,
    ]

    with open(os.path.join(out, "stats.svg"), "w", encoding="utf-8") as f:
        f.write(stats_svg(stats, top))
    for r in repos:
        if r["name"] == USER:
            continue
        with open(os.path.join(out, f"pin-{r['name']}.svg"), "w", encoding="utf-8") as f:
            f.write(pin_svg(r))
    print(f"wrote stats.svg and {len(repos)} pin cards to {out}")


if __name__ == "__main__":
    main()
