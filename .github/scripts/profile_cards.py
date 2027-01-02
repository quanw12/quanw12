"""Generate instrument-grade stats panel (with SVG Donut chart) and Service Monitor repo cards.

Runs in the "generate profile assets" workflow and writes SVGs into the output dir:
  stats.svg          - 4 radial-ring stat tiles + multi-segment language Donut chart (1000x244)
  pin-<repo>.svg     - Service Monitor widget card per owned repo (500x156)

Usage: python profile_cards.py <out_dir>   (env: GH_USER, GITHUB_TOKEN optional)
"""
from __future__ import annotations

import json
import math
import os
import sys
import urllib.request
from xml.sax.saxutils import escape

USER = os.environ.get("GH_USER", "quanw12")
TOKEN = os.environ.get("GITHUB_TOKEN")

CHASSIS = "#0f1116"
PANEL = "#171a20"
HEADER = "#12151b"
BORDER = "#2a2f37"
TEXT = "#f0f3f6"
MUTED = "#8b949e"
BLUE = "#5794f2"
GREEN = "#73bf69"
ORANGE = "#ff9830"
YELLOW = "#fade2a"

SANS = "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', Ubuntu, Arial, sans-serif"
MONO = "'Fira Code', 'JetBrains Mono', Consolas, monospace"

LANG_COLORS = {
    "Python": "#5794f2",
    "TypeScript": "#38bdf8",
    "JavaScript": "#fade2a",
    "SQL": "#ff9830",
    "TSQL": "#ff9830",
    "PLpgSQL": "#336790",
    "Jupyter Notebook": "#DA5B0B",
    "HTML": "#f0883e",
    "CSS": "#b877d9",
    "Shell": "#73bf69",
    "PowerShell": "#79c0ff",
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


def wrap(text: str, width: int = 57, lines: int = 2) -> list[str]:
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


def stats_svg(
    stats: list[tuple[str, str, str, float]],
    langs: list[tuple[str, int]],
    total_bytes: int,
) -> str:
    # 4 left tiles with mini radial ring indicators (r=16 -> circumference 100.53)
    ring_c = 2.0 * math.pi * 16.0
    tiles = ""
    for i, (label, value, color, fill_ratio) in enumerate(stats):
        cx = 32 + (i % 2) * 224
        cy = 62 + (i // 2) * 82
        dash = ring_c * max(0.15, min(0.95, fill_ratio))
        tiles += f"""  <g class="fade" style="animation-delay:{0.08 * i:.2f}s">
    <rect x="{cx}" y="{cy}" width="212" height="70" rx="6" fill="{CHASSIS}" stroke="#242932"/>
    <text x="{cx + 14}" y="{cy + 22}" fill="{MUTED}" font-size="10" font-weight="600" letter-spacing="0.9" class="mono">{escape(label.upper())}</text>
    <text x="{cx + 14}" y="{cy + 52}" fill="{TEXT}" font-size="23" font-weight="700" class="mono">{escape(value)}</text>
    <g transform="translate({cx + 180} {cy + 36}) rotate(-90)">
      <circle r="16" fill="none" stroke="#222730" stroke-width="4"/>
      <circle r="16" fill="none" stroke="{color}" stroke-width="4" stroke-linecap="round" stroke-dasharray="{dash:.1f} {ring_c:.1f}"/>
    </g>
    <circle cx="{cx + 180}" cy="{cy + 36}" r="3.5" fill="{color}"/>
  </g>
"""

    # Multi-segment Donut Chart around (598, 138), r = 52
    donut_r = 52.0
    donut_c = 2.0 * math.pi * donut_r
    grand = sum(b for _, b in langs) or 1
    arcs = ""
    legend = ""
    offset = 0.0

    for i, (name, size) in enumerate(langs):
        frac = size / grand
        seg = max(2.0, donut_c * frac - 3.0)
        color = lang_color(name, i)
        arcs += (
            f'    <circle r="{donut_r:.0f}" fill="none" stroke="{color}" stroke-width="14" '
            f'stroke-dasharray="{seg:.2f} {donut_c:.2f}" stroke-dashoffset="{-offset:.2f}"/>\n'
        )
        offset += donut_c * frac

        ly = 74 + i * 26
        pct = 100.0 * frac
        bar_fill = max(6.0, 92.0 * frac)
        legend += f"""  <g class="fade" style="animation-delay:{0.25 + 0.06 * i:.2f}s">
    <rect x="684" y="{ly - 9}" width="10" height="10" rx="2.5" fill="{color}"/>
    <text x="702" y="{ly}" fill="{TEXT}" font-size="12.5" font-weight="500">{escape(name)}</text>
    <rect x="806" y="{ly - 7}" width="92" height="5" rx="2.5" fill="#222730"/>
    <rect x="806" y="{ly - 7}" width="{bar_fill:.1f}" height="5" rx="2.5" fill="{color}"/>
    <text x="966" y="{ly}" text-anchor="end" fill="{MUTED}" font-size="11.5" class="mono">{pct:.1f}%</text>
  </g>
"""

    if not langs:
        legend = f'  <text x="684" y="138" fill="{MUTED}" font-size="13">No language data yet</text>\n'

    vol_str = fmt_bytes(total_bytes)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="244" viewBox="0 0 1000 244" role="img" aria-label="GitHub telemetry and language donut chart">
  <style>
    text {{ font-family: {SANS}; }}
    .mono {{ font-family: {MONO}; }}
    .fade {{ opacity: 0; animation: fade .5s ease-out forwards; }}
    @keyframes fade {{ to {{ opacity: 1; }} }}
  </style>

  <rect x="0.5" y="0.5" width="999" height="243" rx="14" fill="{CHASSIS}" stroke="#262b33"/>

  <!-- Left Panel: Radial Stat Tiles -->
  <rect x="16" y="14" width="472" height="216" rx="8" fill="{PANEL}" stroke="{BORDER}"/>
  <text x="32" y="37" fill="#d8d9da" font-size="12.5" font-weight="600">GitHub telemetry</text>
  <text x="472" y="37" text-anchor="end" fill="{GREEN}" font-size="10.5" class="mono">● live API</text>
  <line x1="16" y1="48" x2="488" y2="48" stroke="#232830"/>
{tiles}
  <!-- Right Panel: Donut Ring Chart + Breakdown -->
  <rect x="502" y="14" width="482" height="216" rx="8" fill="{PANEL}" stroke="{BORDER}"/>
  <text x="520" y="37" fill="#d8d9da" font-size="12.5" font-weight="600">Language distribution</text>
  <text x="966" y="37" text-anchor="end" fill="{MUTED}" font-size="10.5" class="mono">top {len(langs)} languages</text>
  <line x1="502" y1="48" x2="984" y2="48" stroke="#232830"/>

  <!-- Donut Ring -->
  <g transform="translate(596, 140) rotate(-90)">
    <circle r="{donut_r:.0f}" fill="none" stroke="#222730" stroke-width="14"/>
{arcs}  </g>
  <text x="596" y="138" text-anchor="middle" fill="{TEXT}" font-size="13.5" font-weight="700" class="mono">{escape(vol_str)}</text>
  <text x="596" y="153" text-anchor="middle" fill="{MUTED}" font-size="9.5" class="mono">INDEXED</text>

{legend}</svg>
"""


def pin_svg(repo: dict, idx: int = 0) -> str:
    name = repo["name"]
    desc = repo.get("description") or "Modular software system."
    lines = "".join(
        f'  <text x="22" y="{68 + 20 * i}" fill="#9ea7b3" font-size="13">{escape(line)}</text>\n'
        for i, line in enumerate(wrap(desc, width=57, lines=2))
    )

    lang = repo.get("language") or "System"
    accent = lang_color(lang, idx)

    pill_w = len(lang) * 7.2 + 24
    topics = (repo.get("topics") or [])[:3]
    pills, px = "", 22.0
    for t in topics:
        lbl = t.lower()[:18]
        pw = len(lbl) * 6.5 + 16
        if px + pw > 350:
            break
        pills += (
            f'  <rect x="{px:.0f}" y="118" width="{pw:.0f}" height="20" rx="4" fill="{CHASSIS}" stroke="#262c35"/>\n'
            f'  <text x="{px + pw / 2:.0f}" y="131.5" text-anchor="middle" fill="{MUTED}" font-size="10.5" class="mono">{escape(lbl)}</text>\n'
        )
        px += pw + 6

    waves = [
        "M0,12 L10,12 L15,5 L21,17 L27,3 L33,14 L39,10 L52,10",
        "M0,14 C10,14 16,5 26,8 C36,11 42,3 52,4",
        "M0,13 L12,9 L24,14 L36,4 L52,7",
        "M0,15 C14,12 22,4 34,7 C42,9 46,3 52,3",
    ]
    wave = waves[idx % len(waves)]

    stars = repo.get("stargazers_count", 0)
    updated = (repo.get("pushed_at") or "")[:7]
    status_lbl = f"★ {fmt(stars)}" if stars else updated

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="500" height="154" viewBox="0 0 500 154" role="img" aria-label="{escape(name)}">
  <style>
    text {{ font-family: {SANS}; }}
    .mono {{ font-family: {MONO}; }}
  </style>

  <!-- Card Frame & Service Top Bar -->
  <rect x="0.5" y="0.5" width="499" height="153" rx="10" fill="{PANEL}" stroke="{BORDER}"/>
  <path d="M 1,11 A 10,10 0 0,1 11,1 L 489,1 A 10,10 0 0,1 499,11 L 499,40 L 1,40 Z" fill="{HEADER}"/>
  <line x1="1" y1="40" x2="499" y2="40" stroke="#232830"/>

  <!-- Service LED + Name + Language Pill -->
  <circle cx="22" cy="21" r="4.5" fill="{accent}"/>
  <text x="35" y="25.5" fill="{TEXT}" font-size="15.5" font-weight="700" class="mono">{escape(name)}</text>
  <text x="{42 + len(name) * 9.6:.0f}" y="25" fill="{MUTED}" font-size="12.5" class="mono">↗</text>

  <rect x="{482 - pill_w:.0f}" y="10" width="{pill_w:.0f}" height="21" rx="10.5" fill="{PANEL}" stroke="#2c333e"/>
  <circle cx="{492 - pill_w:.0f}" cy="20.5" r="3.5" fill="{accent}"/>
  <text x="{488 - pill_w / 2 + 4:.0f}" y="24.5" text-anchor="middle" fill="#d8d9da" font-size="11" class="mono">{escape(lang)}</text>

  <!-- Description -->
{lines}
  <!-- Bottom Module Tags + Mini Telemetry Sparkline -->
  <line x1="22" y1="108" x2="478" y2="108" stroke="#222730"/>
{pills}  <path transform="translate(366 119)" d="{wave}" fill="none" stroke="{accent}" stroke-opacity="0.7" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
  <text x="478" y="132" text-anchor="end" fill="#6e7681" font-size="10.5" class="mono">{escape(status_lbl)}</text>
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
    pub_count = user.get("public_repos", len(repos))

    fourth = (
        ("Stars earned", fmt(total_stars), YELLOW, min(1.0, total_stars / 50.0))
        if total_stars >= 5
        else ("Languages", str(len(langs)), YELLOW, min(0.92, len(langs) / 14.0))
    )
    stats = [
        ("Total commits", fmt(commits), BLUE, min(0.92, commits / 1000.0)),
        ("Public repos", fmt(pub_count), GREEN, min(0.85, pub_count / 10.0)),
        ("Code volume", fmt_bytes(total_bytes), ORANGE, 0.82),
        fourth,
    ]

    with open(os.path.join(out, "stats.svg"), "w", encoding="utf-8") as f:
        f.write(stats_svg(stats, top, total_bytes))
    for idx, r in enumerate(repos):
        if r["name"] == USER:
            continue
        with open(os.path.join(out, f"pin-{r['name']}.svg"), "w", encoding="utf-8") as f:
            f.write(pin_svg(r, idx))
    print(f"wrote stats.svg and {len(repos)} service cards to {out}")


if __name__ == "__main__":
    main()
