"""Generate bespoke Bento project cards, wide flagship banner, and live telemetry HUD.

Runs in the "generate profile assets" GitHub Action (daily + on push) and writes SVGs
to the output directory (published to the `output` branch):
  stats.svg                - Live GitHub Telemetry & Codebase Language Spectrum (1080x292)
  pin-<repo>.svg           - Glassmorphic Bento card per owned repo (530x192)
  pin-wide-<repo>.svg      - Full-width Flagship Bento card per owned repo (1080x172)

Usage: python profile_cards.py <out_dir>   (env: GH_USER, GITHUB_TOKEN optional)
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import urllib.request
from xml.sax.saxutils import escape

USER = os.environ.get("GH_USER", "quanw12")
TOKEN = os.environ.get("GITHUB_TOKEN")

SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, Roboto, Helvetica, Arial, sans-serif"
MONO = "'JetBrains Mono', 'Fira Code', 'Cascadia Code', Consolas, monospace"

LANG_COLORS = {
    "Python": "#38bdf8",
    "TypeScript": "#818cf8",
    "JavaScript": "#fbbf24",
    "TSQL": "#f472b6",
    "SQL": "#f472b6",
    "PLpgSQL": "#60a5fa",
    "C#": "#34d399",
    "C++": "#fb7185",
    "C": "#94a3b8",
    "HTML": "#fb923c",
    "CSS": "#c084fc",
    "Shell": "#4ade80",
    "PowerShell": "#67e8f9",
    "Dockerfile": "#22d3ee",
    "Jupyter Notebook": "#f59e0b",
}
FALLBACK_COLORS = ["#22d3ee", "#a855f7", "#34d399", "#fbbf24", "#fb7185", "#60a5fa"]

# Custom domain theming for key repositories
REPO_THEMES = {
    "olistdatalab": {
        "badge": "FLAGSHIP DATA PLATFORM",
        "accent": "#22d3ee",
        "accent2": "#0284c7",
        "pill_bg": "#083344",
        "pill_fg": "#67e8f9",
        "stages": ["CONTRACTS", "DUCKDB · PARQUET", "DBT STAR", "AIRFLOW · KAFKA"],
    },
    "agentsense": {
        "badge": "AI AGENT COCKPIT",
        "accent": "#a855f7",
        "accent2": "#6366f1",
        "pill_bg": "#2e1065",
        "pill_fg": "#e9d5ff",
        "stages": ["CLI AGENTS", "GIT WORKTREES", "MULTI-PANE", "MOBILE BRIDGE"],
    },
    "ember": {
        "badge": "LOCAL-FIRST FITNESS PWA",
        "accent": "#10b981",
        "accent2": "#059669",
        "pill_bg": "#064e3b",
        "pill_fg": "#a7f3d0",
        "stages": ["OFFLINE-FIRST", "GPS RUNNING", "WORKOUT LOG", "ZERO-ACCOUNT"],
    },
    "fitcv": {
        "badge": "AI HIRING & CV PLATFORM",
        "accent": "#f59e0b",
        "accent2": "#ea580c",
        "pill_bg": "#451a03",
        "pill_fg": "#fde68a",
        "stages": ["CV PARSING", "JD MATCHING", "AI EVIDENCE", "HR PIPELINE"],
    },
    "futoshiki": {
        "badge": "AI CONSTRAINT SOLVER",
        "accent": "#fb7185",
        "accent2": "#e11d48",
        "pill_bg": "#4c0519",
        "pill_fg": "#fecdd3",
        "stages": ["CSP ENGINE", "BACKTRACKING", "HEURISTICS", "VISUALIZER"],
    },
    "datastackpulse": {
        "badge": "OSS TELEMETRY PIPELINE",
        "accent": "#38bdf8",
        "accent2": "#0284c7",
        "pill_bg": "#0c4a6e",
        "pill_fg": "#bae6fd",
        "stages": ["GITHUB API", "MINIO RAW", "POSTGRES", "DBT SIGNALS"],
    },
}


def api(path: str):
    req = urllib.request.Request(f"https://api.github.com{path}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", f"{USER}-profile-generator")
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def lang_color(name: str, idx: int = 0) -> str:
    return LANG_COLORS.get(name, FALLBACK_COLORS[idx % len(FALLBACK_COLORS)])


def fmt_num(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}k"
    return str(n)


def fmt_bytes(n: int) -> str:
    if n >= 1_048_576:
        return f"{n / 1_048_576:.1f} MB"
    if n >= 1024:
        return f"{n / 1024:.0f} KB"
    return f"{n} B"


def wrap_lines(text: str, width: int = 58, max_lines: int = 2) -> list[str]:
    words = text.split()
    out: list[str] = []
    cur = ""
    for w in words:
        if cur and len(cur) + len(w) + 1 > width:
            out.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        out.append(cur)
    if len(out) > max_lines:
        out = out[:max_lines]
        out[-1] = out[-1][: max(1, width - 1)].rstrip(" .,;:-") + "…"
    return out


def theme_for(repo_name: str, idx: int = 0) -> dict:
    if repo_name in REPO_THEMES:
        return REPO_THEMES[repo_name]
    accent = FALLBACK_COLORS[idx % len(FALLBACK_COLORS)]
    return {
        "badge": "ENGINEERED SYSTEM",
        "accent": accent,
        "accent2": "#3b82f6",
        "pill_bg": "#0f172a",
        "pill_fg": "#cbd5e1",
        "stages": ["LOCAL-FIRST", "MODULAR", "TESTED", "PRODUCTION"],
    }


def render_topic_pills(topics: list[str], start_x: int, y: int, max_width: int) -> str:
    out = ""
    cx = start_x
    for t in topics[:4]:
        label = t.lower()[:18]
        pw = max(48, len(label) * 6.8 + 18)
        if cx + pw > start_x + max_width:
            break
        out += (
            f'  <rect x="{cx:.0f}" y="{y}" width="{pw:.0f}" height="20" rx="6" '
            f'fill="#0f172a" stroke="#1e293b" stroke-width="1"/>\n'
            f'  <text x="{cx + pw / 2:.0f}" y="{y + 13.5}" text-anchor="middle" '
            f'class="mono" fill="#94a3b8" font-size="10">#{escape(label)}</text>\n'
        )
        cx += pw + 7
    return out


def pin_svg(repo: dict, idx: int = 0) -> str:
    name = repo["name"]
    th = theme_for(name, idx)
    accent = th["accent"]
    desc = repo.get("description") or "Modular software system engineered by quanw12."
    lines = wrap_lines(desc, width=56, max_lines=2)
    desc_svg = "".join(
        f'  <text x="24" y="{86 + 20 * i}" class="sans" fill="#94a3b8" font-size="13">{escape(line)}</text>\n'
        for i, line in enumerate(lines)
    )

    topics = repo.get("topics") or []
    if not topics:
        topics = [s.lower().replace(" · ", "-") for s in th["stages"][:3]]
    pills_svg = render_topic_pills(topics, start_x=24, y=118, max_width=480)

    lang = repo.get("language") or "System"
    lcolor = lang_color(lang, idx)
    stars_num = repo.get("stargazers_count", 0)
    forks_num = repo.get("forks_count", 0)
    meta_mid = (
        f"★ {fmt_num(stars_num)}   ⑂ {fmt_num(forks_num)}"
        if (stars_num or forks_num)
        else "● PUBLIC · VERIFIED"
    )
    updated = (repo.get("pushed_at") or "")[:10]

    badge_text = th["badge"]
    badge_w = len(badge_text) * 6.8 + 22

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="530" height="188" viewBox="0 0 530 188" role="img" aria-label="{escape(name)} repository card">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#070c1a"/>
      <stop offset="100%" stop-color="#0b1326"/>
    </linearGradient>
    <radialGradient id="aura" cx="90%" cy="10%" r="65%">
      <stop offset="0%" stop-color="{accent}" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="#070c1a" stop-opacity="0"/>
    </radialGradient>
    <style>
      .sans {{ font-family: {SANS}; }}
      .mono {{ font-family: {MONO}; }}
    </style>
  </defs>

  <rect x="1" y="1" width="528" height="186" rx="16" fill="url(#bg)" stroke="#1e293b" stroke-width="1.3"/>
  <rect x="1" y="1" width="528" height="186" rx="16" fill="url(#aura)"/>
  <line x1="24" y1="1.5" x2="210" y2="1.5" stroke="{accent}" stroke-width="2.4"/>

  <!-- Header: Repo Name + Domain Badge -->
  <circle cx="30" cy="34" r="5" fill="{accent}"/>
  <text x="44" y="39" class="mono" fill="#f8fafc" font-size="16.5" font-weight="700">{escape(name)}</text>
  <text x="{48 + len(name) * 10.2:.0f}" y="39" class="mono" fill="{accent}" font-size="13">↗</text>

  <rect x="{506 - badge_w:.0f}" y="22" width="{badge_w:.0f}" height="22" rx="11" fill="{th['pill_bg']}" stroke="{accent}" stroke-opacity="0.45" stroke-width="1"/>
  <text x="{506 - badge_w / 2:.0f}" y="36.5" text-anchor="middle" class="mono" fill="{th['pill_fg']}" font-size="9.5" font-weight="700" letter-spacing="0.6">{escape(badge_text)}</text>

  <!-- Description -->
{desc_svg}
  <!-- Topic Pills -->
{pills_svg}
  <!-- Bottom Footer Divider & Meta -->
  <line x1="24" y1="150" x2="506" y2="150" stroke="#1e293b" stroke-width="1"/>
  <circle cx="30" cy="168" r="5" fill="{lcolor}"/>
  <text x="42" y="172" class="mono" fill="#cbd5e1" font-size="11.5" font-weight="600">{escape(lang)}</text>
  <text x="164" y="172" class="mono" fill="#94a3b8" font-size="11">{escape(meta_mid)}</text>
  <text x="506" y="172" text-anchor="end" class="mono" fill="#64748b" font-size="10.5">SYNCED {escape(updated)}</text>
</svg>
"""


def pin_wide_svg(repo: dict, idx: int = 0) -> str:
    name = repo["name"]
    th = theme_for(name, idx)
    accent = th["accent"]
    desc = repo.get("description") or "End-to-end flagship software architecture."
    lines = wrap_lines(desc, width=72, max_lines=2)
    desc_svg = "".join(
        f'  <text x="30" y="{84 + 21 * i}" class="sans" fill="#94a3b8" font-size="13.5">{escape(line)}</text>\n'
        for i, line in enumerate(lines)
    )

    topics = repo.get("topics") or []
    pills_svg = render_topic_pills(topics, start_x=30, y=126, max_width=580)

    lang = repo.get("language") or "Python"
    lcolor = lang_color(lang, idx)
    stars_num = repo.get("stargazers_count", 0)
    forks_num = repo.get("forks_count", 0)
    wide_meta = (
        f"★ {fmt_num(stars_num)}  ⑂ {fmt_num(forks_num)}"
        if (stars_num or forks_num)
        else "● OPEN-SOURCE"
    )

    # Right-side mini architecture pipeline boxes
    stages = th["stages"]
    stage_svg = ""
    for i, st in enumerate(stages):
        sy = 34 + i * 31
        stage_svg += (
            f'  <rect x="708" y="{sy}" width="340" height="24" rx="7" fill="#070d1c" stroke="#1e293b" stroke-width="1"/>\n'
            f'  <circle cx="724" cy="{sy + 12}" r="3.5" fill="{accent}"/>\n'
            f'  <text x="738" y="{sy + 16}" class="mono" fill="#cbd5e1" font-size="10.5" font-weight="600">STAGE 0{i + 1}</text>\n'
            f'  <text x="1034" y="{sy + 16}" text-anchor="end" class="mono" fill="{th["pill_fg"]}" font-size="10.5" font-weight="700">{escape(st)}</text>\n'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="172" viewBox="0 0 1080 172" role="img" aria-label="{escape(name)} flagship system banner">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#060b19"/>
      <stop offset="55%" stop-color="#0a1328"/>
      <stop offset="100%" stop-color="#070c1a"/>
    </linearGradient>
    <radialGradient id="glow" cx="75%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{accent}" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#060b19" stop-opacity="0"/>
    </radialGradient>
    <style>
      .sans {{ font-family: {SANS}; }}
      .mono {{ font-family: {MONO}; }}
    </style>
  </defs>

  <rect x="1" y="1" width="1078" height="170" rx="18" fill="url(#bg)" stroke="{accent}" stroke-opacity="0.45" stroke-width="1.4"/>
  <rect x="1" y="1" width="1078" height="170" rx="18" fill="url(#glow)"/>
  <line x1="32" y1="1.5" x2="340" y2="1.5" stroke="{accent}" stroke-width="2.8"/>

  <!-- Left Flagship Details -->
  <rect x="30" y="22" width="192" height="22" rx="11" fill="{th['pill_bg']}" stroke="{accent}" stroke-opacity="0.55" stroke-width="1"/>
  <text x="126" y="36.5" text-anchor="middle" class="mono" fill="{th['pill_fg']}" font-size="9.5" font-weight="700" letter-spacing="0.8">★ {escape(th['badge'])}</text>

  <text x="236" y="39" class="mono" fill="#f8fafc" font-size="19" font-weight="800">{escape(name)} <tspan fill="{accent}" font-size="14">↗</tspan></text>

  <circle cx="536" cy="34" r="5" fill="{lcolor}"/>
  <text x="548" y="38" class="mono" fill="#cbd5e1" font-size="11.5" font-weight="600">{escape(lang)}</text>
  <text x="598" y="38" class="mono" fill="#34d399" font-size="10.5">{escape(wide_meta)}</text>

{desc_svg}{pills_svg}
  <!-- Vertical Divider -->
  <line x1="680" y1="24" x2="680" y2="148" stroke="#1e293b" stroke-width="1" stroke-dasharray="4 4"/>

  <!-- Right 4-Stage Pipeline Stack -->
{stage_svg}</svg>
"""


def stats_svg(metrics: list[tuple[str, str, str, str]], langs: list[tuple[str, int]], total_bytes: int) -> str:
    today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d UTC")

    cards_svg = ""
    for i, (label, value, sub, color) in enumerate(metrics):
        cx = 28 + (i % 2) * 246
        cy = 64 + (i // 2) * 102
        cards_svg += f"""  <g>
    <rect x="{cx}" y="{cy}" width="232" height="90" rx="14" fill="#0b1326" stroke="#1e293b" stroke-width="1"/>
    <line x1="{cx + 16}" y1="{cy}" x2="{cx + 96}" y2="{cy}" stroke="{color}" stroke-width="2.2"/>
    <text x="{cx + 18}" y="{cy + 24}" class="mono" fill="#64748b" font-size="10" font-weight="700" letter-spacing="1">{escape(label)}</text>
    <text x="{cx + 18}" y="{cy + 56}" class="mono" fill="#f8fafc" font-size="26" font-weight="800">{escape(value)}</text>
    <text x="{cx + 18}" y="{cy + 76}" class="mono" fill="{color}" font-size="10.5">{escape(sub)}</text>
  </g>
"""

    grand = sum(size for _, size in langs) or 1
    bar_segments = ""
    legend_svg = ""
    bx = 556.0
    bar_w = 468.0
    for i, (name, size) in enumerate(langs):
        seg_w = max(4.0, bar_w * size / grand)
        if bx + seg_w > 556.0 + bar_w:
            seg_w = max(0.0, 556.0 + bar_w - bx)
        color = lang_color(name, i)
        bar_segments += f'      <rect x="{bx:.1f}" y="102" width="{seg_w:.1f}" height="16" fill="{color}"/>\n'
        bx += seg_w

        lx = 556 + (i % 2) * 238
        ly = 148 + (i // 2) * 36
        pct = 100.0 * size / grand
        mini_w = max(8.0, 200.0 * pct / 100.0)
        legend_svg += f"""  <g>
    <circle cx="{lx + 7}" cy="{ly - 4}" r="5" fill="{color}"/>
    <text x="{lx + 20}" y="{ly}" class="sans" fill="#e2e8f0" font-size="12.5" font-weight="600">{escape(name)}</text>
    <text x="{lx + 220}" y="{ly}" text-anchor="end" class="mono" fill="#94a3b8" font-size="11.5">{pct:.1f}%</text>
    <rect x="{lx + 20}" y="{ly + 7}" width="200" height="4" rx="2" fill="#1e293b"/>
    <rect x="{lx + 20}" y="{ly + 7}" width="{mini_w:.1f}" height="4" rx="2" fill="{color}"/>
  </g>
"""

    if not langs:
        legend_svg = '  <text x="556" y="160" class="mono" fill="#64748b" font-size="12">Indexing language telemetry…</text>\n'

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="284" viewBox="0 0 1080 284" role="img" aria-label="Live GitHub Telemetry and Language Spectrum">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#060a16"/>
      <stop offset="100%" stop-color="#091022"/>
    </linearGradient>
    <clipPath id="specClip">
      <rect x="556" y="102" width="0" height="16" rx="8">
        <animate attributeName="width" from="0" to="468" dur="1.2s" begin="0.15s" fill="freeze"/>
      </rect>
    </clipPath>
    <style>
      .sans {{ font-family: {SANS}; }}
      .mono {{ font-family: {MONO}; }}
      .pulse {{ animation: p 2.2s ease-in-out infinite; }}
      @keyframes p {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.35; }} }}
    </style>
  </defs>

  <rect x="1" y="1" width="1078" height="282" rx="20" fill="url(#bg)" stroke="#1e293b" stroke-width="1.3"/>

  <!-- Header -->
  <text x="32" y="34" class="mono" fill="#22d3ee" font-size="11.5" font-weight="700" letter-spacing="1.4">04 // LIVE GITHUB TELEMETRY</text>
  <text x="278" y="34" class="sans" fill="#64748b" font-size="12.5">— Computed directly via GitHub REST API (zero third-party widgets)</text>
  <circle cx="896" cy="30" r="4" fill="#10b981" class="pulse"/>
  <text x="1048" y="34" text-anchor="end" class="mono" fill="#94a3b8" font-size="10.5">SYNCED {escape(today)}</text>
  <line x1="28" y1="48" x2="1052" y2="48" stroke="#1e293b" stroke-width="1"/>

  <!-- Left 2x2 Metric Tiles -->
{cards_svg}
  <!-- Right Language Spectrum Panel -->
  <rect x="536" y="64" width="516" height="192" rx="14" fill="#0b1326" stroke="#1e293b" stroke-width="1"/>
  <line x1="554" y1="64" x2="700" y2="64" stroke="#38bdf8" stroke-width="2.2"/>
  <text x="556" y="88" class="mono" fill="#cbd5e1" font-size="11.5" font-weight="700" letter-spacing="0.8">CODEBASE LANGUAGE SPECTRUM</text>
  <text x="1024" y="88" text-anchor="end" class="mono" fill="#38bdf8" font-size="11">{escape(fmt_bytes(total_bytes))} INDEXED</text>

  <rect x="556" y="102" width="468" height="16" rx="8" fill="#1e293b"/>
  <g clip-path="url(#specClip)">
{bar_segments}  </g>
{legend_svg}</svg>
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
    top_langs = sorted(langs.items(), key=lambda kv: kv[1], reverse=True)[:6]
    total_stars = sum(r.get("stargazers_count", 0) for r in repos)

    fourth_tile = (
        ("COMMUNITY STARS", f"★ {fmt_num(total_stars)}", f"{fmt_num(user.get('followers', 0))} followers · UTC+7", "#fbbf24")
        if total_stars >= 5
        else ("POLYGLOT STACK", f"{len(langs)} Langs", "Python · TS · SQL · C# · C++", "#fbbf24")
    )
    metrics = [
        ("TOTAL COMMITS", fmt_num(commits), "verified git history", "#22d3ee"),
        ("PUBLIC SYSTEMS", fmt_num(user.get("public_repos", len(repos))), "flagship open-source repos", "#a855f7"),
        ("OPEN-SOURCE CODE", fmt_bytes(total_bytes), "indexed repository volume", "#10b981"),
        fourth_tile,
    ]

    with open(os.path.join(out, "stats.svg"), "w", encoding="utf-8") as fh:
        fh.write(stats_svg(metrics, top_langs, total_bytes))

    card_count = 0
    for idx, r in enumerate(repos):
        if r["name"] == USER:
            continue
        with open(os.path.join(out, f"pin-{r['name']}.svg"), "w", encoding="utf-8") as fh:
            fh.write(pin_svg(r, idx))
        with open(os.path.join(out, f"pin-wide-{r['name']}.svg"), "w", encoding="utf-8") as fh:
            fh.write(pin_wide_svg(r, idx))
        card_count += 1

    print(f"wrote stats.svg + {card_count} standard & wide Bento cards to {out}")


if __name__ == "__main__":
    main()
