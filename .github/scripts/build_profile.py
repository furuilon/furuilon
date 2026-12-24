"""Build a Linear / Vercel-inspired dual-theme SVG Bento profile for GitHub.

Generates:
  - assets/hero-{light,dark}.svg
  - assets/languages-{light,dark}.svg
  - assets/repo-{1..6}-{light,dark}.svg
  - assets/pr-{1..N}-{light,dark}.svg
  - README.md (clickable <picture> composition with no volatile timestamps)

Uses only the Python standard library. No third-party card services required.
"""

from __future__ import annotations

import html
import json
import os
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USER") or os.environ.get("GITHUB_REPOSITORY_OWNER") or "furuilon"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
ROOT = Path(os.environ.get("PROFILE_ROOT", ".")).resolve()
ASSETS_DIR = ROOT / "assets"
README_PATH = ROOT / "README.md"
CACHE_PATH = ASSETS_DIR / ".state.json"

MAX_REPOS = 6
MAX_PRS = 6
MAX_LANGS = 6

FONT_SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Inter', Helvetica, Arial, sans-serif"
FONT_MONO = "'SFMono-Regular', ui-monospace, 'Cascadia Mono', 'Segoe UI Mono', Consolas, monospace"

LANG_COLORS = {
    "Python": "#3572A5",
    "TypeScript": "#3178C6",
    "JavaScript": "#F1E05A",
    "C++": "#F34B7D",
    "C": "#555555",
    "C#": "#178600",
    "Go": "#00ADD8",
    "Rust": "#DEA584",
    "Java": "#B07219",
    "Kotlin": "#A97BFF",
    "Swift": "#F05138",
    "Solidity": "#AA6746",
    "TeX": "#3D6117",
    "HTML": "#E34C26",
    "CSS": "#663399",
    "Shell": "#89E051",
    "PowerShell": "#012456",
    "Dart": "#00B4AB",
    "Vue": "#41B883",
    "Jupyter Notebook": "#DA5B0B",
    "NSIS": "#3A5F9C",
    "SCSS": "#C6538C",
    "SQL": "#E38C00",
    "YAML": "#CB171E",
}

THEMES = {
    "light": {
        "bg": "#FFFFFF",
        "surface": "#FBFBFC",
        "surface_alt": "#F4F6FA",
        "border": "#E4E7EC",
        "border_strong": "#D0D5DD",
        "dot": "#D8DCE3",
        "text": "#09090B",
        "text_sec": "#52525B",
        "text_muted": "#71717A",
        "accent": "#2563EB",
        "accent_soft": "#4F46E5",
        "glow_a": "#DBEAFE",
        "glow_a_op": "0.55",
        "glow_b": "#E0E7FF",
        "glow_b_op": "0.50",
        "chip_bg": "#F4F4F5",
        "chip_border": "#E4E4E7",
        "bar_track": "#ECEEF2",
        "bar_gap": "#FFFFFF",
        "geo_stroke": "#CBD5E1",
        "geo_fill_a": "#EFF6FF",
        "geo_fill_b": "#EEF2FF",
        "star_bg": "#FEF9C3",
        "star_border": "#FDE047",
        "star_text": "#854D0E",
        "open_bg": "#ECFDF3",
        "open_border": "#ABEFC6",
        "open_text": "#067647",
        "merged_bg": "#F4F3FF",
        "merged_border": "#D9D6FE",
        "merged_text": "#5925DC",
        "live_dot": "#16A34A",
        "live_bg": "#F0FDF4",
        "live_border": "#BBF7D0",
        "live_text": "#15803D",
        "icon": "#667085",
        "arrow": "#98A2B3",
    },
    "dark": {
        "bg": "#0D1117",
        "surface": "#11151D",
        "surface_alt": "#161B26",
        "border": "#232936",
        "border_strong": "#303846",
        "dot": "#262D3B",
        "text": "#F4F4F5",
        "text_sec": "#A1A1AA",
        "text_muted": "#71717A",
        "accent": "#60A5FA",
        "accent_soft": "#818CF8",
        "glow_a": "#1D4ED8",
        "glow_a_op": "0.18",
        "glow_b": "#4F46E5",
        "glow_b_op": "0.16",
        "chip_bg": "#181C26",
        "chip_border": "#272D3A",
        "bar_track": "#1C212C",
        "bar_gap": "#11151D",
        "geo_stroke": "#2C3548",
        "geo_fill_a": "#131C2E",
        "geo_fill_b": "#181A33",
        "star_bg": "#2E2508",
        "star_border": "#6B530E",
        "star_text": "#FDE047",
        "open_bg": "#072818",
        "open_border": "#155737",
        "open_text": "#4ADE80",
        "merged_bg": "#1E1238",
        "merged_border": "#4C2889",
        "merged_text": "#C084FC",
        "live_dot": "#22C55E",
        "live_bg": "#072415",
        "live_border": "#14532D",
        "live_text": "#4ADE80",
        "icon": "#8B949E",
        "arrow": "#6E7681",
    },
}

# Authentic Octicon 16px vector paths
ICON_REPO = (
    "M2 2.5A2.5 2.5 0 0 1 4.5 0h8.75a.75.75 0 0 1 .75.75v12.5a.75.75 0 0 1-.75.75h-2.5"
    "a.75.75 0 0 1 0-1.5h1.75v-2h-8a1 1 0 0 0-.714 1.7.75.75 0 1 1-1.072 1.05A2.495 2.495 "
    "0 0 1 2 11.5Zm10.5-1h-8a1 1 0 0 0-1 1v6.708A2.486 2.486 0 0 1 4.5 9h8ZM5 12.25a.25.25 "
    "0 0 1 .25-.25h3.5a.25.25 0 0 1 .25.25v3.25a.25.25 0 0 1-.4.2l-1.45-1.087a.249.249 0 "
    "0 0-.3 0L5.4 15.7a.25.25 0 0 1-.4-.2Z"
)
ICON_PR_OPEN = (
    "M1.5 3.25a2.25 2.25 0 1 1 3 2.122v5.256a2.251 2.251 0 1 1-1.5 0V5.372A2.25 2.25 0 0 1 "
    "1.5 3.25Zm5.677-.177L9.573.677A.25.25 0 0 1 10 .854V2.5h1A2.5 2.5 0 0 1 13.5 5v5.628"
    "a2.251 2.251 0 1 1-1.5 0V5a1 1 0 0 0-1-1h-1v1.646a.25.25 0 0 1-.427.177L7.177 3.427"
    "a.25.25 0 0 1 0-.354ZM3.75 2.5a.75.75 0 1 0 0 1.5.75.75 0 0 0 0-1.5Zm0 9.5a.75.75 0 "
    "1 0 0 1.5.75.75 0 0 0 0-1.5Zm8.25.75a.75.75 0 1 0 1.5 0 .75.75 0 0 0-1.5 0Z"
)
ICON_PR_MERGED = (
    "M5.45 5.154A4.25 4.25 0 0 0 9.25 7.5h1.378a2.251 2.251 0 1 1 0 1.5H9.25A5.734 5.734 "
    "0 0 1 5 7.123v3.505a2.25 2.25 0 1 1-1.5 0V5.372a2.25 2.25 0 1 1 1.95-.218ZM4.25 13.5"
    "a.75.75 0 1 0 0-1.5.75.75 0 0 0 0 1.5Zm8.5-4.5a.75.75 0 1 0 0-1.5.75.75 0 0 0 0 1.5Z"
    "M5 3.25a.75.75 0 1 0 0 .005V3.25Z"
)
ICON_STAR = (
    "M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279l-3.046 "
    "2.97.719 4.192a.751.751 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79"
    "l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25Z"
)


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def fetch_json(url: str) -> object:
    headers = {
        "User-Agent": "furuilon-profile-svg-builder",
        "Accept": "application/vnd.github+json",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def char_width(ch: str, font_size: float) -> float:
    eaw = unicodedata.east_asian_width(ch)
    if eaw in ("W", "F"):
        return font_size * 0.98
    if ch in "ilIjtf.,:;'!|()[] ":
        return font_size * 0.30
    if ch in "mwMW@%&":
        return font_size * 0.80
    if ch.isupper():
        return font_size * 0.64
    if ch.isdigit():
        return font_size * 0.56
    return font_size * 0.52


def text_width(text: str, font_size: float) -> float:
    return sum(char_width(ch, font_size) for ch in text)


def truncate_px(text: str, max_px: float, font_size: float) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    if text_width(text, font_size) <= max_px:
        return text
    ellipsis_w = text_width("…", font_size)
    out: list[str] = []
    cur = 0.0
    for ch in text:
        w = char_width(ch, font_size)
        if cur + w + ellipsis_w > max_px:
            break
        out.append(ch)
        cur += w
    return "".join(out).rstrip(" ,.;:-/(") + "…"


def wrap_two_lines(text: str, max_px: float, font_size: float) -> list[str]:
    clean = re.sub(r"\s+", " ", text or "").strip()
    if not clean:
        return []
    if text_width(clean, font_size) <= max_px:
        return [clean]

    words = clean.split(" ")
    if len(words) == 1:
        # CJK or single unbroken string
        first_chars: list[str] = []
        w = 0.0
        idx = 0
        for i, ch in enumerate(clean):
            cw = char_width(ch, font_size)
            if w + cw > max_px and i > 0:
                idx = i
                break
            first_chars.append(ch)
            w += cw
        else:
            return [clean]
        return ["".join(first_chars).rstrip(), truncate_px(clean[idx:], max_px, font_size)]

    line1_words: list[str] = []
    i = 0
    while i < len(words):
        cand = " ".join(line1_words + [words[i]])
        if line1_words and text_width(cand, font_size) > max_px:
            break
        line1_words.append(words[i])
        i += 1
    line1 = " ".join(line1_words)
    rest = " ".join(words[i:])
    if not rest:
        return [truncate_px(line1, max_px, font_size)]
    return [line1, truncate_px(rest, max_px, font_size)]


def lang_color(lang: str) -> str:
    return LANG_COLORS.get(lang, "#64748B")


def load_data() -> dict:
    fallback = {}
    if CACHE_PATH.exists():
        try:
            fallback = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except ValueError:
            fallback = {}

    data = {
        "username": USERNAME,
        "public_repos_count": fallback.get("public_repos_count", 0),
        "languages": fallback.get("languages", []),
        "repos": fallback.get("repos", []),
        "prs": fallback.get("prs", []),
    }

    try:
        raw_repos = fetch_json(
            f"https://api.github.com/users/{USERNAME}/repos?type=owner&sort=pushed&per_page=100"
        )
        if isinstance(raw_repos, list):
            own_code_repos: list[dict] = []
            lang_totals: dict[str, int] = {}

            for r in raw_repos:
                if r.get("fork") or r.get("archived") or r.get("private"):
                    continue
                if r.get("name", "").lower() == USERNAME.lower():
                    continue
                langs_map: dict[str, int] = {}
                try:
                    fetched_langs = fetch_json(r["languages_url"])
                    if isinstance(fetched_langs, dict):
                        langs_map = {k: int(v) for k, v in fetched_langs.items() if int(v) > 0}
                except (urllib.error.URLError, TimeoutError, ValueError, KeyError):
                    if r.get("language"):
                        langs_map = {r["language"]: 1}

                for k, v in langs_map.items():
                    lang_totals[k] = lang_totals.get(k, 0) + v

                if not langs_map and not r.get("description"):
                    continue

                top_langs = sorted(langs_map.items(), key=lambda kv: kv[1], reverse=True)
                primary = r.get("language") or (top_langs[0][0] if top_langs else "Code")
                secondary = next((k for k, _ in top_langs if k != primary), None)
                desc = (r.get("description") or "").strip()
                if not desc:
                    combo = f"{primary} · {secondary}" if secondary else primary
                    desc = f"Active {combo} project."

                own_code_repos.append(
                    {
                        "name": r["name"],
                        "url": r["html_url"],
                        "description": desc,
                        "language": primary,
                        "stars": int(r.get("stargazers_count") or 0),
                        "pushed": (r.get("pushed_at") or "")[:10],
                    }
                )

            own_code_repos.sort(key=lambda x: x["pushed"], reverse=True)
            data["public_repos_count"] = len(own_code_repos)
            data["repos"] = own_code_repos[:MAX_REPOS]

            total_bytes = sum(lang_totals.values())
            if total_bytes > 0:
                ranked = sorted(lang_totals.items(), key=lambda kv: kv[1], reverse=True)
                data["languages"] = [
                    {
                        "name": name,
                        "bytes": b,
                        "pct": round(b * 100.0 / total_bytes, 1),
                    }
                    for name, b in ranked[:MAX_LANGS]
                ]
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        print(f"WARN: repos fetch failed, keeping cached data ({exc})")

    try:
        query = urllib.parse.quote(f"is:pr author:{USERNAME} -user:{USERNAME} -is:draft")
        raw_prs = fetch_json(
            f"https://api.github.com/search/issues?q={query}&sort=updated&order=desc&per_page=20"
        )
        items = raw_prs.get("items") if isinstance(raw_prs, dict) else None
        if isinstance(items, list):
            parsed_prs: list[dict] = []
            for item in items:
                pr_info = item.get("pull_request") or {}
                is_merged = pr_info.get("merged_at") is not None
                state = item.get("state", "open")
                if not is_merged and state != "open":
                    continue
                repo_url = item.get("repository_url") or ""
                repo_slug = "/".join(repo_url.rstrip("/").split("/")[-2:]) or "external/repo"
                status = "merged" if is_merged else "open"
                date_src = pr_info.get("merged_at") or item.get("created_at") or ""
                parsed_prs.append(
                    {
                        "repo": repo_slug,
                        "number": int(item.get("number") or 0),
                        "title": (item.get("title") or "").strip(),
                        "url": item.get("html_url") or f"https://github.com/{repo_slug}",
                        "status": status,
                        "date": date_src[:10],
                    }
                )
            parsed_prs.sort(key=lambda p: (0 if p["status"] == "merged" else 1, p["date"]), reverse=False)
            # Within same status, newest date first
            parsed_prs.sort(
                key=lambda p: (
                    0 if p["status"] == "merged" else 1,
                    -int((p["date"] or "0000-00-00").replace("-", "")),
                    -p["number"],
                )
            )
            data["prs"] = parsed_prs[:MAX_PRS]
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        print(f"WARN: PR search failed, keeping cached data ({exc})")

    return data


def render_hero(data: dict, theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 880, 184
    repos_n = data["public_repos_count"]
    prs_n = len(data["prs"])
    langs_n = len(data["languages"])

    # Right-side KPI cards (only positive, credible signals — no Rank C / 0 stars!)
    kpis = [
        (str(repos_n), "PROJECTS"),
        (str(prs_n), "UPSTREAM PRS"),
        (str(langs_n), "LANGUAGES"),
    ]
    kpi_svg = []
    kpi_w, kpi_h, kpi_gap = 104, 62, 10
    start_x = w - 34 - (kpi_w * len(kpis) + kpi_gap * (len(kpis) - 1))
    kpi_y = 92
    for idx, (val, label) in enumerate(kpis):
        kx = start_x + idx * (kpi_w + kpi_gap)
        kpi_svg.append(
            f'<rect x="{kx}" y="{kpi_y}" width="{kpi_w}" height="{kpi_h}" rx="10" '
            f'fill="{t["bg"]}" fill-opacity="0.72" stroke="{t["border"]}" stroke-width="1"/>'
            f'<text x="{kx + 14}" y="{kpi_y + 29}" font-family="{FONT_SANS}" font-size="22" '
            f'font-weight="700" letter-spacing="-0.5" fill="{t["text"]}">{esc(val)}</text>'
            f'<text x="{kx + 14}" y="{kpi_y + 47}" font-family="{FONT_MONO}" font-size="9.5" '
            f'font-weight="500" letter-spacing="0.6" fill="{t["text_muted"]}">{esc(label)}</text>'
        )

    # Subtle geometric isometric accent in upper-right corner
    geo = (
        f'<g transform="translate(706, 20)" fill="none" stroke-linecap="round" stroke-linejoin="round">'
        f'<polygon points="70,2 126,22 70,42 14,22" fill="{t["geo_fill_a"]}" stroke="{t["geo_stroke"]}" stroke-width="1"/>'
        f'<polygon points="14,22 70,42 70,62 14,42" fill="{t["geo_fill_b"]}" fill-opacity="0.65" stroke="{t["geo_stroke"]}" stroke-width="1"/>'
        f'<polygon points="126,22 70,42 70,62 126,42" fill="{t["bg"]}" fill-opacity="0.45" stroke="{t["geo_stroke"]}" stroke-width="1"/>'
        f'<polygon points="70,2 98,12 70,22 42,12" stroke="{t["accent"]}" stroke-opacity="0.45" stroke-width="1"/>'
        f'<circle cx="70" cy="12" r="2.2" fill="{t["accent"]}" opacity="0.85"/>'
        f'<circle cx="14" cy="22" r="1.8" fill="{t["accent_soft"]}" opacity="0.65"/>'
        f'<circle cx="126" cy="22" r="1.8" fill="{t["accent"]}" opacity="0.65"/>'
        f'</g>'
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(data['username'])}">
  <defs>
    <clipPath id="hero-clip-{theme_name}">
      <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="14"/>
    </clipPath>
    <pattern id="dot-grid-{theme_name}" width="20" height="20" patternUnits="userSpaceOnUse">
      <circle cx="1.5" cy="1.5" r="1" fill="{t['dot']}"/>
    </pattern>
    <radialGradient id="glow-a-{theme_name}" cx="86%" cy="18%" r="46%">
      <stop offset="0%" stop-color="{t['glow_a']}" stop-opacity="{t['glow_a_op']}"/>
      <stop offset="100%" stop-color="{t['glow_a']}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="glow-b-{theme_name}" cx="12%" cy="95%" r="40%">
      <stop offset="0%" stop-color="{t['glow_b']}" stop-opacity="{t['glow_b_op']}"/>
      <stop offset="100%" stop-color="{t['glow_b']}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="dot-fade-{theme_name}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#fff" stop-opacity="0.18"/>
      <stop offset="55%" stop-color="#fff" stop-opacity="0.72"/>
      <stop offset="100%" stop-color="#fff" stop-opacity="1"/>
    </linearGradient>
    <mask id="dot-mask-{theme_name}">
      <rect width="{w}" height="{h}" fill="url(#dot-fade-{theme_name})"/>
    </mask>
    <style>
      @keyframes livePulse {{
        0%, 100% {{ opacity: 1; transform: scale(1); }}
        50% {{ opacity: 0.42; transform: scale(0.86); }}
      }}
      .live-dot {{
        transform-box: fill-box;
        transform-origin: center;
        animation: livePulse 2.4s ease-in-out infinite;
      }}
    </style>
  </defs>

  <g clip-path="url(#hero-clip-{theme_name})">
    <rect width="{w}" height="{h}" fill="{t['surface']}"/>
    <rect width="{w}" height="{h}" fill="url(#dot-grid-{theme_name})" mask="url(#dot-mask-{theme_name})"/>
    <rect width="{w}" height="{h}" fill="url(#glow-a-{theme_name})"/>
    <rect width="{w}" height="{h}" fill="url(#glow-b-{theme_name})"/>
    {geo}
    <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="14" fill="none" stroke="{t['border']}" stroke-width="1"/>
  </g>

    <!-- Status pill -->
  <rect x="34" y="28" width="128" height="24" rx="12" fill="{t['live_bg']}" stroke="{t['live_border']}" stroke-width="1"/>
  <circle class="live-dot" cx="48" cy="40" r="3.6" fill="{t['live_dot']}"/>
  <text x="58" y="43.5" font-family="{FONT_MONO}" font-size="10" font-weight="600" letter-spacing="0.6" fill="{t['live_text']}">ACTIVE IN 2026</text>

  <!-- Name & concise positioning -->
  <text x="34" y="106" font-family="{FONT_SANS}" font-size="44" font-weight="700" letter-spacing="-1.3" fill="{t['text']}">{esc(data['username'])}</text>
  <text x="35" y="138" font-family="{FONT_SANS}" font-size="14.5" font-weight="450" fill="{t['text_sec']}">Building systems, ML research implementations, and developer tooling.</text>
  <text x="35" y="160" font-family="{FONT_MONO}" font-size="11" fill="{t['text_muted']}">auto-synced profile  ·  github.com/{esc(data['username'])}</text>

  {"".join(kpi_svg)}
</svg>
"""


def render_languages(data: dict, theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 880, 114
    langs = data["languages"]
    pad = 24
    bar_w = w - pad * 2
    bar_x = pad
    bar_y = 48
    bar_h = 10

    total_pct = sum(item["pct"] for item in langs) or 100.0
    segments: list[str] = []
    cur_x = float(bar_x)
    for i, item in enumerate(langs):
        seg_w = (item["pct"] / total_pct) * bar_w
        if i == len(langs) - 1:
            seg_w = (bar_x + bar_w) - cur_x
        if seg_w <= 0:
            continue
        color = lang_color(item["name"])
        gap = 2.5 if i < len(langs) - 1 and seg_w > 6 else 0.0
        segments.append(
            f'<rect x="{cur_x:.2f}" y="{bar_y}" width="{max(seg_w - gap, 1.0):.2f}" '
            f'height="{bar_h}" fill="{color}"/>'
        )
        cur_x += seg_w

    # Single-line evenly flowing legend using <tspan> for exact kerning
    legend_items: list[str] = []
    lx = float(pad)
    ly = 84
    for item in langs:
        name = item["name"]
        pct_str = f"{item['pct']:.1f}%"
        color = lang_color(name)
        item_w = 14 + text_width(name, 12.5) + 8 + text_width(pct_str, 12.2) + 28
        if lx + item_w > w - pad + 24:
            break
        legend_items.append(
            f'<circle cx="{lx + 4:.1f}" cy="{ly - 4}" r="4.2" fill="{color}"/>'
            f'<text x="{lx + 14:.1f}" y="{ly}" font-family="{FONT_SANS}" font-size="12.5" '
            f'font-weight="600" fill="{t["text"]}">{esc(name)}'
            f'<tspan dx="6" font-family="{FONT_MONO}" font-size="11.5" font-weight="400" '
            f'fill="{t["text_muted"]}">{esc(pct_str)}</tspan></text>'
        )
        lx += item_w

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Language distribution">
  <defs>
    <clipPath id="bar-clip-{theme_name}">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5"/>
    </clipPath>
  </defs>
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="12" fill="{t['surface']}" stroke="{t['border']}" stroke-width="1"/>
  <text x="{pad}" y="30" font-family="{FONT_MONO}" font-size="10.5" font-weight="600" letter-spacing="0.8" fill="{t['text_muted']}">01  /  STACK DISTRIBUTION</text>
  <text x="{w - pad}" y="30" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" fill="{t['text_muted']}">BY CODE VOLUME</text>
  <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5" fill="{t['bar_track']}"/>
  <g clip-path="url(#bar-clip-{theme_name})">
    {"".join(segments)}
  </g>
  {"".join(legend_items)}
</svg>
"""


def render_repo_card(repo: dict, theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 430, 134
    pad = 20

    name = truncate_px(repo["name"], 260, 15.5)
    stars = int(repo.get("stars") or 0)
    lang = repo.get("language") or "Code"
    pushed = repo.get("pushed") or ""

    # Star badge ONLY rendered when stars > 0 (never exposes "★ 0")
    star_svg = ""
    if stars > 0:
        star_label = str(stars)
        sw = round(34 + text_width(star_label, 11.5))
        sx = w - pad - 22 - sw
        star_svg = (
            f'<rect x="{sx}" y="19" width="{sw}" height="22" rx="11" '
            f'fill="{t["star_bg"]}" stroke="{t["star_border"]}" stroke-width="1"/>'
            f'<g transform="translate({sx + 9}, 24) scale(0.75)" fill="{t["star_text"]}">'
            f'<path d="{ICON_STAR}"/></g>'
            f'<text x="{sx + 24}" y="33.5" font-family="{FONT_MONO}" font-size="11" '
            f'font-weight="600" fill="{t["star_text"]}">{esc(star_label)}</text>'
        )

    lines = wrap_two_lines(repo.get("description", ""), w - pad * 2, 12.0)
    desc_svg = []
    for idx, line in enumerate(lines[:2]):
        desc_svg.append(
            f'<text x="{pad}" y="{63 + idx * 18}" font-family="{FONT_SANS}" font-size="12" '
            f'fill="{t["text_sec"]}">{esc(line)}</text>'
        )

    dot_color = lang_color(lang)
    meta_y = h - 20

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(repo['name'])}">
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="12" fill="{t['surface']}" stroke="{t['border']}" stroke-width="1"/>
  <!-- Repo icon + name -->
  <g transform="translate({pad}, 22) scale(0.95)" fill="{t['icon']}">
    <path d="{ICON_REPO}"/>
  </g>
  <text x="{pad + 22}" y="35" font-family="{FONT_SANS}" font-size="15.5" font-weight="650" letter-spacing="-0.25" fill="{t['text']}">{esc(name)}</text>
  {star_svg}
  <!-- External link affordance -->
  <text x="{w - pad}" y="34" text-anchor="end" font-family="{FONT_SANS}" font-size="14" fill="{t['arrow']}">↗</text>

  <!-- Wrapped 2-line description -->
  {"".join(desc_svg)}

  <!-- Subtle bottom divider -->
  <line x1="{pad}" y1="{h - 40}" x2="{w - pad}" y2="{h - 40}" stroke="{t['border']}" stroke-opacity="0.7" stroke-width="1"/>

  <!-- Footer metadata -->
  <circle cx="{pad + 4.5}" cy="{meta_y - 4}" r="4.2" fill="{dot_color}"/>
  <text x="{pad + 14}" y="{meta_y}" font-family="{FONT_SANS}" font-size="11.5" font-weight="550" fill="{t['text_sec']}">{esc(lang)}</text>
  <text x="{w - pad}" y="{meta_y}" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" fill="{t['text_muted']}">Updated {esc(pushed)}</text>
</svg>
"""


def render_pr_row(pr: dict, theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 880, 68
    pad = 22
    is_merged = pr["status"] == "merged"

    badge_text = "Merged" if is_merged else "Open"
    badge_bg = t["merged_bg"] if is_merged else t["open_bg"]
    badge_border = t["merged_border"] if is_merged else t["open_border"]
    badge_fg = t["merged_text"] if is_merged else t["open_text"]
    icon_path = ICON_PR_MERGED if is_merged else ICON_PR_OPEN

    badge_w = 68 if is_merged else 56
    badge_x = w - pad - 18 - badge_w
    repo_label = pr["repo"]
    num_label = f"#{pr['number']}"
    title_max_w = badge_x - (pad + 30) - 24
    title = truncate_px(pr["title"], title_max_w, 13.5)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(repo_label)} {esc(num_label)}">
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="12" fill="{t['surface']}" stroke="{t['border']}" stroke-width="1"/>
  <!-- Status accent rail -->
  <rect x="0.5" y="14" width="3" height="{h - 28}" rx="1.5" fill="{badge_fg}" opacity="0.85"/>
  <!-- PR Icon -->
  <g transform="translate({pad}, 25) scale(1.05)" fill="{badge_fg}">
    <path d="{icon_path}"/>
  </g>
  <!-- Title -->
  <text x="{pad + 28}" y="30" font-family="{FONT_SANS}" font-size="13.5" font-weight="600" letter-spacing="-0.1" fill="{t['text']}">{esc(title)}</text>
  <!-- Repo + PR # + Date (single <text> with <tspan> so spacing never overlaps) -->
  <text x="{pad + 28}" y="50" font-family="{FONT_MONO}" font-size="11.2" fill="{t['text_sec']}">{esc(repo_label)}<tspan dx="6" font-weight="600" fill="{t['text_muted']}">{esc(num_label)}</tspan><tspan dx="10" font-size="10.8" fill="{t['text_muted']}">·  {esc(pr['date'])}</tspan></text>

  <!-- Right status pill + arrow -->
  <rect x="{badge_x}" y="22" width="{badge_w}" height="24" rx="12" fill="{badge_bg}" stroke="{badge_border}" stroke-width="1"/>
  <text x="{badge_x + badge_w / 2:.1f}" y="37.5" text-anchor="middle" font-family="{FONT_SANS}" font-size="11.5" font-weight="600" fill="{badge_fg}">{esc(badge_text)}</text>
  <text x="{w - pad}" y="39" text-anchor="end" font-family="{FONT_SANS}" font-size="14" fill="{t['arrow']}">↗</text>
</svg>
"""


def write_svg(filename: str, svg: str) -> None:
    path = ASSETS_DIR / filename
    path.write_text(svg.strip() + "\n", encoding="utf-8")


def picture_tag(base_name: str, alt: str, attr: str) -> str:
    return (
        f'<picture>'
        f'<source media="(prefers-color-scheme: dark)" srcset="./assets/{base_name}-dark.svg" />'
        f'<source media="(prefers-color-scheme: light)" srcset="./assets/{base_name}-light.svg" />'
        f'<img src="./assets/{base_name}-light.svg" {attr} alt="{esc(alt)}" />'
        f'</picture>'
    )


def build_readme(data: dict) -> str:
    sections: list[str] = []

    # Hero
    sections.append(
        '<div align="center">\n'
        + f'  <a href="https://github.com/{USERNAME}">'
        + picture_tag("hero", f"{USERNAME} profile", 'width="100%"')
        + '</a>\n</div>'
    )

    # 01 Stack Distribution
    if data["languages"]:
        sections.append(
            '<div align="center">\n'
            + '  ' + picture_tag("languages", "Stack distribution", 'width="100%"')
            + '\n</div>'
        )

    # 02 Active Projects (2-column clickable Bento grid)
    if data["repos"]:
        sections.append(
            '<sub><strong>02 &nbsp;/&nbsp; ACTIVE PROJECTS</strong> &nbsp;·&nbsp; '
            'auto-ordered by recent commits</sub>'
        )
        rows: list[str] = []
        repos = data["repos"]
        for i in range(0, len(repos), 2):
            pair = repos[i : i + 2]
            cells = []
            for j, repo in enumerate(pair):
                slot = f"repo-{i + j + 1}"
                cells.append(
                    f'<a href="{esc(repo["url"])}">'
                    + picture_tag(slot, repo["name"], 'width="48.8%"')
                    + '</a>'
                )
            rows.append('<p align="center">\n  ' + '\n  &nbsp;\n  '.join(cells) + '\n</p>')
        sections.append("\n\n".join(rows))

    # 03 Open Source Contributions (Linear-style clickable PR rows)
    if data["prs"]:
        sections.append(
            '<sub><strong>03 &nbsp;/&nbsp; OPEN SOURCE CONTRIBUTIONS</strong> &nbsp;·&nbsp; '
            'upstream pull requests</sub>'
        )
        pr_blocks = []
        for idx, pr in enumerate(data["prs"], start=1):
            slot = f"pr-{idx}"
            pr_blocks.append(
                f'<a href="{esc(pr["url"])}">'
                + picture_tag(slot, f"{pr['repo']} #{pr['number']}", 'width="100%"')
                + '</a>'
            )
        sections.append('<div align="center">\n  ' + '\n  <br />\n  '.join(pr_blocks) + '\n</div>')

    # Clean restrained footer (no volatile timestamp so Actions won't spam empty commits)
    sections.append(
        '<p align="center">\n'
        f'  <sub>Updated automatically when repositories or pull requests change &nbsp;·&nbsp; '
        f'<a href="https://github.com/{USERNAME}?tab=repositories">All repositories ↗</a></sub>\n'
        '</p>'
    )

    return "\n\n".join(sections) + "\n"


def cleanup_stale_slots(prefix: str, active_count: int) -> None:
    pattern = re.compile(rf"^{re.escape(prefix)}-(\d+)-(light|dark)\.svg$")
    for path in ASSETS_DIR.iterdir():
        m = pattern.match(path.name)
        if m and int(m.group(1)) > active_count:
            path.unlink(missing_ok=True)


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    data = load_data()

    for theme_name in ("light", "dark"):
        write_svg(f"hero-{theme_name}.svg", render_hero(data, theme_name))
        if data["languages"]:
            write_svg(f"languages-{theme_name}.svg", render_languages(data, theme_name))
        for idx, repo in enumerate(data["repos"], start=1):
            write_svg(f"repo-{idx}-{theme_name}.svg", render_repo_card(repo, theme_name))
        for idx, pr in enumerate(data["prs"], start=1):
            write_svg(f"pr-{idx}-{theme_name}.svg", render_pr_row(pr, theme_name))

    cleanup_stale_slots("repo", len(data["repos"]))
    cleanup_stale_slots("pr", len(data["prs"]))

    README_PATH.write_text(build_readme(data), encoding="utf-8")
    CACHE_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"Built profile SVGs: {len(data['repos'])} repos, "
        f"{len(data['languages'])} languages, {len(data['prs'])} upstream PRs."
    )


if __name__ == "__main__":
    main()
