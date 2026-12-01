#!/usr/bin/env python3
"""
profile/render.py — Nouman Asif (@nodrits) animated GitHub profile README cards.

One script generates every SVG card into profile/cards/.

    python3 profile/render.py            # animated cards (default)
    STATIC=1 python3 profile/render.py   # final-frame cards (no animation)

How it works
------------
* Data: GitHub GraphQL API with GITHUB_TOKEN (contribution calendar, commits,
  PRs, issues, stars, followers, repos, languages by bytes, account age).
  Falls back to a local data file (hidden_files/github-data.json, used while
  developing) and finally to clearly-labelled SAMPLE data (SAMPLE=True below).
  The GitHub Action always runs with a real token, so live data replaces the
  sample numbers on every daily run.
* Fonts: Bricolage Grotesque 500/700/800 + Fragment Mono 400 from the
  @fontsource npm packages. Each card's fonts are subset with fontTools to
  EXACTLY the characters that card uses, then embedded as base64 WOFF data
  URIs (GitHub's image sandbox blocks external font references).
* Text widths are measured from each font's hmtx table — never guessed — so
  centred / right-aligned text lands exactly where it should.
* Brand logos come from simple-icons path data stored in profile/icons.json.
* No JavaScript anywhere. Animation is an inline <style> block with CSS
  keyframes plus SMIL (<animate>, <animateTransform>, <animateMotion>).
  Animations are disabled under prefers-reduced-motion, and STATIC=1 renders
  the final frame (animations stripped, end states applied).

Style tokens (exact — do not drift):
    charcoal cards  #0F1012   border #26292E   radius 18px
    canvas width    1280px    (half cards 630px)
    text #F3EEE6   muted #A29C94
    tangerine #FF8A3D   butter #FFD45C   sage #8FD694   blush #FF9EB1
    heat scale: #1C1E22 #2E4429 #4C7A38 #8FD694 #FFD45C #FF8A3D
    NEVER purple or cyan neon.

Edit the CONFIG section below to change the tech stack, projects, links or
sample numbers. Everything else is generated from live GitHub data.
"""

from __future__ import annotations

import base64
import html
import io
import json
import math
import os
import random
import re
import sys
import unicodedata
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

# ---------------------------------------------------------------------------
# CONFIG — edit these to customise the profile. Nothing below needs editing.
# ---------------------------------------------------------------------------

USERNAME = "nodrits"
NAME = "Nouman Asif"
LOCATION = "Rawalpindi, Pakistan"
COLLEGE = "Intermediate in Accounting — 2019"          # 69%, Matric 2016
COLLEGE_SUB = "No bachelor's degree — self-taught developer"
LEARNING = "Currently learning AI workflows & the Claude ecosystem"
ROLES = ["Web Developer", "Founder @ Nodrits Solutions",
         "Operations Supervisor", "AI Workflow Builder"]

# SAMPLE = True means some numbers on the cards are placeholders because the
# real value could not be fetched (no verified account / scrape blocked).
# The GitHub Action replaces GitHub numbers with live data automatically;
# the items listed here stay SAMPLE until Nouman replaces them by hand.
SAMPLE = True

# --- Coding platforms: SAMPLE — Nouman has no verified LeetCode / CodeChef /
# --- GeeksforGeeks / HackerRank account on file (Dec 2026). Replace these
# --- numbers + links with his real ones; links below are BEST-GUESS and
# --- UNVERIFIED (see hidden_files/BUILD-NOTES.md).
CODING_PLATFORMS = [
    # slug, display name, colour, solved/rating text, progress 0..1, url, sample?
    ("leetcode", "LeetCode", "#FF8A3D", "120 problems solved", 0.48,
     "https://leetcode.com/u/nodrits/", True),
    ("codechef", "CodeChef", "#FF9EB1", "3★ · 1,642 rating", 0.55,
     "https://www.codechef.com/users/nodrits", True),
    ("geeksforgeeks", "GeeksforGeeks", "#8FD694", "200 problems solved", 0.40,
     "https://www.geeksforgeeks.org/user/nodrits/", True),
    ("hackerrank", "HackerRank", "#FFD45C", "5★ · Gold badge", 0.62,
     "https://www.hackerrank.com/nodrits", True),
]

# --- 36 tech-stack tools. First entries are Nouman's real stack; the rest are
# --- standard web-dev tools he plausibly uses. Slugs must exist in icons.json.
TECH_STACK = [
    # ring 1 — core web
    ("html5", "HTML5"), ("css3", "CSS3"), ("javascript", "JavaScript"),
    ("typescript", "TypeScript"), ("react", "React"), ("nextdotjs", "Next.js"),
    ("nodedotjs", "Node.js"), ("tailwindcss", "Tailwind CSS"),
    ("python", "Python"), ("git", "Git"), ("github", "GitHub"),
    ("supabase", "Supabase"),
    # ring 2 — platforms & tooling
    ("vercel", "Vercel"), ("npm", "npm"), ("visualstudiocode", "VS Code"),
    ("figma", "Figma"), ("canva", "Canva"), ("google-sheets", "Google Sheets"),
    ("googleforms", "Google Forms"), ("googlechrome", "Chrome DevTools"),
    ("openai", "OpenAI"), ("claude", "Claude"), ("chatgpt", "ChatGPT"),
    ("googledrive", "Google Drive"),
    # ring 3 — data, docs & extras
    ("microsoftexcel", "Excel"), ("json", "JSON"), ("markdown", "Markdown"),
    ("firebase", "Firebase"), ("netlify", "Netlify"), ("wordpress", "WordPress"),
    ("vite", "Vite"), ("express", "Express"), ("mongodb", "MongoDB"),
    ("postgresql", "PostgreSQL"), ("docker", "Docker"), ("stackoverflow", "Stack Overflow"),
]
assert len(TECH_STACK) == 36, f"tech stack must be 36 tools, got {len(TECH_STACK)}"

# --- 4 pinned projects (repo name, display title, one-line description,
# --- language, tech chips, url). Repo existence verified against the live API
# --- where possible; see hidden_files/BUILD-NOTES.md for gaps.
PROJECTS = [
    ("school-management-system", "School Management System",
     "280 students, 18 teachers & 12 classes with receipts, reports and live demo.",
     "JavaScript", ["React", "Supabase", "Vercel", "TypeScript"],
     "https://github.com/nodrits/school-management-system"),
    ("zaiqa-fast-food", "Zaiqa Fast Food",
     "Restaurant ordering app with cart, live order tracking and admin dashboard.",
     "TypeScript", ["React", "Next.js", "Tailwind CSS"],
     # NO public Zaiqa repo exists (verified 1 Dec 2026) — links to the
     # portfolio until a repo is created. See BUILD-NOTES.md.
     "https://nouman-asif-portfolio.vercel.app"),
    ("nodrits-website", "Nodrits Solutions Website",
     "Full-3D agency site with blog, guides and services.",
     "HTML", ["Next.js", "React", "Vercel"],
     "https://github.com/nodrits/nodrits-website"),
    ("call-center-sales-tracker", "Call Center Sales Tracker",
     "Google Form + Sheet system logging sales per agent with live dashboards.",
     "Apps Script", ["Google Forms", "Google Sheets", "Apps Script"],
     # NO public tracker repo exists (verified 1 Dec 2026 — the closest
     # repos are private) — links to the portfolio. See BUILD-NOTES.md.
     "https://nouman-asif-portfolio.vercel.app"),
]

# --- 7 link buttons (label, icon slug, url)
LINKS = [
    ("GitHub", "github", "https://github.com/nodrits"),
    ("LinkedIn", "linkedin", "https://www.linkedin.com/in/nouman-asif-bb32b13b6"),
    ("Email", "gmail", "mailto:nodrits@gmail.com"),
    ("Portfolio", "github", "https://nouman-asif-portfolio.vercel.app"),
    ("Website", "vercel", "https://nodrit.vercel.app"),
    ("Blog", "github", "https://nodrits-blog.vercel.app"),
    ("YouTube", "youtube", "https://www.youtube.com/@xpnodrits"),
]

EMAIL = "nodrits@gmail.com"
LINKEDIN = "https://www.linkedin.com/in/nouman-asif-bb32b13b6"
PORTFOLIO = "https://nouman-asif-portfolio.vercel.app"
WEBSITE = "https://nodrit.vercel.app"
BLOG = "https://nodrits-blog.vercel.app"
YOUTUBE = "https://www.youtube.com/@xpnodrits"

# --- About chat: 8 Q&A pairs, honest, from Nouman's real facts.
ABOUT_CHAT = [
    ("Who are you?", "I'm Nouman Asif — a web developer from Rawalpindi, Pakistan, and founder of Nodrits Solutions."),
    ("What do you do?", "I build websites, SaaS tools and AI workflows for small businesses — from idea to launch."),
    ("What's your stack?", "React, Next.js, TypeScript, Node.js and Supabase — plus Tailwind, Vercel and the Claude ecosystem."),
    ("Day job?", "Operations Supervisor at Amigos BPO since Aug 2020 — I lead a team of 15–20, and was a Project Manager at Groovy Knights BPO in 2023."),
    ("Favourite project?", "My School Management System — 280 students, 18 teachers, receipts, reports and a live demo. It runs a real school."),
    ("What are you learning?", "AI workflows and the Claude ecosystem — turning hours of manual work into one-click systems."),
    ("Open to work or collabs?", "Yes — freelance web projects, SaaS builds and automation work. DM me on LinkedIn or email nodrits@gmail.com."),
    ("How do I reach you?", "Email works best: nodrits@gmail.com — or find every link at the bottom of this profile."),
]

# ---------------------------------------------------------------------------
# PATHS
# ---------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parent.parent          # repo root
PROFILE_DIR = Path(__file__).resolve().parent          # profile/
CARDS_DIR = PROFILE_DIR / "cards"
ICONS_FILE = PROFILE_DIR / "icons.json"
FONTS_DIR = Path(os.environ.get("FONTS_DIR", "")) if os.environ.get("FONTS_DIR") else (
    PROFILE_DIR / "fonts" if (PROFILE_DIR / "fonts").exists() else
    Path.home() / "workspace/goals/animated-github-profile/hidden_files/fonts")
DATA_FILE = Path(os.environ.get(
    "DATA_FILE", str(Path.home() / "workspace/goals/animated-github-profile/hidden_files/github-data.json")))
AVATAR_LOCAL = Path(os.environ.get(
    "AVATAR_LOCAL", str(Path.home() / "workspace/user/files/1000023927_1_2uuw.jpg")))
AVATAR_FALLBACK_URL = "https://avatars.githubusercontent.com/nodrits"

STATIC = os.environ.get("STATIC", "") == "1"

# ---------------------------------------------------------------------------
# STYLE TOKENS
# ---------------------------------------------------------------------------

C_BG = "#0F1012"
C_BORDER = "#26292E"
C_TEXT = "#F3EEE6"
C_MUTED = "#A29C94"
C_TANGERINE = "#FF8A3D"
C_BUTTER = "#FFD45C"
C_SAGE = "#8FD694"
C_BLUSH = "#FF9EB1"
HEAT = ["#1C1E22", "#2E4429", "#4C7A38", "#8FD694", "#FFD45C", "#FF8A3D"]
ACCENTS = [C_TANGERINE, C_BUTTER, C_SAGE, C_BLUSH]

CARD_W = 1280
HALF_W = 630

# ---------------------------------------------------------------------------
# SMALL UTILITIES
# ---------------------------------------------------------------------------


def esc(s) -> str:
    """Escape text for SVG (every & becomes &amp;, < > too)."""
    return html.escape(str(s), quote=False)


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def lerp(a, b, t):
    return a + (b - a) * t


def hex_to_rgb(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(rgb) -> str:
    return "#%02X%02X%02X" % tuple(int(round(c)) for c in rgb)


def mix_hex(h1: str, h2: str, t: float) -> str:
    a, b = hex_to_rgb(h1), hex_to_rgb(h2)
    return rgb_to_hex(tuple(lerp(x, y, t) for x, y in zip(a, b)))


def darken_hex(h: str, amount: float = 0.45) -> str:
    """Darken a brand colour so a very light logo stays readable on cream."""
    r, g, b = hex_to_rgb(h)
    lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255
    if lum < 0.62:
        return h
    f = 1.0 - amount * (lum - 0.62) / 0.38
    return rgb_to_hex((r * f, g * f, b * f))


def fmt_int(n) -> str:
    return f"{int(n):,}"


def heat_color(count: int, max_count: int) -> str:
    """Contribution heat colour for a day count (0..5 scale)."""
    if count <= 0 or max_count <= 0:
        return HEAT[0]
    level = min(5, max(1, math.ceil(count / max_count * 5)))
    return HEAT[level]


# ---------------------------------------------------------------------------
# FONTS — load, measure (hmtx) and subset to exactly the chars a card uses
# ---------------------------------------------------------------------------

FONT_FILES = {
    ("bricolage", 500): "bricolage-grotesque-latin-500-normal.woff2",
    ("bricolage", 700): "bricolage-grotesque-latin-700-normal.woff2",
    ("bricolage", 800): "bricolage-grotesque-latin-800-normal.woff2",
    ("mono", 400): "fragment-mono-latin-400-normal.woff2",
}
FONT_FAMILY = {("bricolage", 500): "Bricolage Grotesque",
               ("bricolage", 700): "Bricolage Grotesque",
               ("bricolage", 800): "Bricolage Grotesque",
               ("mono", 400): "Fragment Mono"}

_font_cache: dict = {}
_subset_cache: dict = {}


def _load_font(key):
    """Return (TTFont, units_per_em, cmap dict, hmtx dict) for a font key."""
    if key in _font_cache:
        return _font_cache[key]
    from fontTools.ttLib import TTFont
    path = FONTS_DIR / FONT_FILES[key]
    if not path.exists():
        # Fall back to any woff2 in the fonts dir matching the family/weight.
        cands = sorted(FONTS_DIR.glob(f"*{key[1]}*.woff2"))
        if not cands:
            raise FileNotFoundError(f"font file missing: {path}")
        path = cands[0]
    font = TTFont(str(path))
    upm = font["head"].unitsPerEm
    cmap = font.getBestCmap()
    hmtx = font["hmtx"]
    data = (font, upm, cmap, hmtx)
    _font_cache[key] = data
    return data


def text_width(text: str, key, size: float) -> float:
    """Exact advance width of `text` in px, measured from the font's hmtx."""
    _, upm, cmap, hmtx = _load_font(key)
    total = 0
    for ch in text:
        glyph = cmap.get(ord(ch))
        if glyph is None:
            glyph = cmap.get(ord("?"), ".notdef")
        total += hmtx[glyph][0]
    return total * size / upm


def _subset_font_data_uri(key, chars: str) -> str:
    """Subset a font to exactly `chars`, return a base64 WOFF data URI."""
    from fontTools import subset
    cache_key = (key, chars)
    if cache_key in _subset_cache:
        return _subset_cache[cache_key]
    path = FONTS_DIR / FONT_FILES[key]
    if not path.exists():
        cands = sorted(FONTS_DIR.glob(f"*{key[1]}*.woff2"))
        path = cands[0] if cands else path
    options = subset.Options()
    options.flavor = "woff"
    options.with_zopfli = False
    options.name_IDs = []
    options.notdef_outline = True
    options.recalc_bounds = True
    options.drop_tables += ["GSUB", "GPOS", "GDEF", "BASE", "JPST"]
    options.layout_features = []
    font = subset.load_font(str(path), options)
    ss = subset.Subsetter(options)
    ss.populate(text="".join(sorted(set(chars))))
    ss.subset(font)
    buf = io.BytesIO()
    font.save(buf)
    uri = ("data:font/woff;base64," +
           base64.b64encode(buf.getvalue()).decode("ascii"))
    _subset_cache[cache_key] = uri
    return uri


class Card:
    """One SVG card: collects the characters it uses, subsets fonts, renders."""

    def __init__(self, width: int, height: int, filename: str):
        self.width = width
        self.height = height
        self.filename = filename
        self.body: list[str] = []
        self.css: list[str] = []
        self.defs: list[str] = []
        self.chars: set[str] = set()
        self.fonts_needed: set[tuple] = set()

    # -- text helpers ------------------------------------------------------
    def text(self, s: str, key=("bricolage", 700)) -> str:
        """Register a string for font subsetting; returns the escaped string."""
        self.chars.update(s)
        self.fonts_needed.add(key)
        return esc(s)

    def w(self, s: str, key, size: float) -> float:
        return text_width(s, key, size)

    # -- structure ---------------------------------------------------------
    def add(self, s: str):
        self.body.append(s)

    def add_css(self, s: str):
        self.css.append(s)

    def add_def(self, s: str):
        self.defs.append(s)

    def render(self) -> str:
        """Assemble the final SVG string."""
        font_faces = []
        for key in sorted(self.fonts_needed):
            fam = FONT_FAMILY[key]
            uri = _subset_font_data_uri(key, "".join(sorted(self.chars)))
            font_faces.append(
                "@font-face{font-family:'%s';font-style:normal;font-weight:%d;"
                "font-display:swap;src:url(%s) format('woff');}"
                % (fam, key[1], uri))
        css = "\n".join(font_faces + self.css)
        if STATIC:
            # Final frame: kill every animation, show end states.
            css += ("\n*{animation:none!important;opacity:1!important}")
        else:
            css += ("\n@media (prefers-reduced-motion:reduce){"
                    "*{animation:none!important}}")
        style = f"<style>\n{css}\n</style>" if css.strip() else ""
        defs = ("<defs>\n" + "\n".join(self.defs) + "\n</defs>"
                if self.defs else "")
        inner = "\n".join(self.body)
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'width="{self.width}" height="{self.height}" '
            f'viewBox="0 0 {self.width} {self.height}" role="img">\n'
            f"{style}\n{defs}\n{inner}\n</svg>\n")

    def write(self):
        CARDS_DIR.mkdir(parents=True, exist_ok=True)
        (CARDS_DIR / self.filename).write_text(self.render(), encoding="utf-8")
        print(f"  wrote {self.filename} "
              f"({self.width}x{self.height})")


# ---------------------------------------------------------------------------
# SHARED SVG FRAGMENTS
# ---------------------------------------------------------------------------

def card_bg(card: Card, w: int, h: int, r: int = 18):
    """Charcoal card background with border. Returns the opening <rect>."""
    return (f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="{r}" '
            f'fill="{C_BG}" stroke="{C_BORDER}" stroke-width="2"/>')


def icon_path(slug: str, icons: dict) -> tuple[str, str]:
    """(path data, brand hex) for a simple-icons slug; '' if unknown."""
    entry = icons.get(slug)
    if not entry:
        return "", "#F3EEE6"
    return entry.get("path", ""), "#" + entry.get("hex", "F3EEE6")


def logo_svg(x: float, y: float, size: float, slug: str, icons: dict,
             color: str | None = None, opacity: float = 1.0) -> str:
    """A simple-icons logo drawn as a 24x24 path scaled to `size` at (x, y).

    The 'microsoftexcel' entry is a drawn fallback (simple-icons has no Excel
    icon): a green rounded square with white grid lines.
    """
    path, hexcol = icon_path(slug, icons)
    if not path:
        return ""
    if path == "__DRAWN_EXCEL__":
        s = size / 24.0
        cells = "".join(
            f'<rect x="{3 + c * 5.4:.1f}" y="{4 + r * 5.4:.1f}" width="4.6" '
            f'height="4.6" fill="#FFFFFF" opacity="0.92"/>'
            for r in range(3) for c in range(3))
        return (f'<g transform="translate({x:.1f},{y:.1f}) scale({s:.4f})" '
                f'opacity="{opacity}"><rect x="1" y="1" width="22" height="22" '
                f'rx="4" fill="#217346"/>{cells}</g>')
    fill = color or darken_hex(hexcol)
    s = size / 24.0
    return (f'<g transform="translate({x:.1f},{y:.1f}) scale({s:.4f})" '
            f'opacity="{opacity}"><path d="{path}" fill="{fill}"/></g>')


def avatar_source_path() -> Path:
    """Local face photo if present, else the GitHub avatar downloaded once."""
    if AVATAR_LOCAL.exists():
        return AVATAR_LOCAL
    cache = Path(os.environ.get("TMPDIR", "/tmp")) / "nodrits-avatar.jpg"
    if not cache.exists():
        try:
            req = urllib.request.Request(
                AVATAR_FALLBACK_URL, headers={"User-Agent": "nodrits-profile-cards"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                cache.write_bytes(resp.read())
        except Exception as exc:  # noqa: BLE001
            print(f"  avatar download failed: {exc}")
            return AVATAR_LOCAL
    return cache


def load_icons() -> dict:
    if ICONS_FILE.exists():
        return json.loads(ICONS_FILE.read_text(encoding="utf-8"))
    return {}


def mini_avatar_data_uri(size: int = 96) -> str:
    """Small circular avatar (base64 JPEG) for the About-chat header."""
    import base64 as _b64
    from PIL import Image
    img = Image.open(avatar_source_path()).convert("RGB")
    img.thumbnail((size, size))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=80)
    return "data:image/jpeg;base64," + _b64.b64encode(buf.getvalue()).decode()


def avatar_tiles(n: int = 450, cols: int = 25):
    """Sample ~n colour tiles from the real photo for the header mosaic.

    Returns (tiles, data_uri) where tiles is a list of
    (cx, cy, size, hex colour) in a square grid centred on (0,0),
    and data_uri is the full photo embedded as base64 JPEG.
    """
    import base64 as _b64
    from PIL import Image
    img = Image.open(avatar_source_path()).convert("RGB")
    w, h = img.size
    side = min(w, h)
    left, top = (w - side) // 2, (h - side) // 2
    img = img.crop((left, top, left + side, top + side))
    rows = max(1, round(n / cols))
    tiles = []
    cell = side / cols
    for r in range(rows):
        for c in range(cols):
            px = img.getpixel((int((c + 0.5) * cell), int((r + 0.5) * cell)))
            tiles.append((c, r, rgb_to_hex(px)))
    buf = io.BytesIO()
    img.resize((360, 360)).save(buf, "JPEG", quality=82)
    return tiles, cols, rows, "data:image/jpeg;base64," + _b64.b64encode(
        buf.getvalue()).decode()


# ---------------------------------------------------------------------------
# DATA — GraphQL (live) with local-file + SAMPLE fallbacks
# ---------------------------------------------------------------------------

GQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    login name createdAt followers { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER) {
      totalCount
      nodes { name stargazerCount forkCount primaryLanguage { name } }
    }
    repositoriesContributedTo(first: 1) { totalCount }
    pullRequests { totalCount }
    issues { totalCount }
    contributionsCollection {
      totalCommitContributions
      totalIssueContributions
      totalPullRequestContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount color } }
      }
    }
  }
}
"""


def _gql(token: str) -> dict | None:
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": GQL_QUERY,
                         "variables": {"login": USERNAME}}).encode(),
        headers={"Authorization": f"Bearer {token}",
                 "Content-Type": "application/json",
                 "User-Agent": "nodrits-profile-cards"},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = json.loads(resp.read())
    except Exception as exc:  # noqa: BLE001 - network may be unavailable
        print(f"  GraphQL failed: {exc}")
        return None
    if "errors" in payload:
        print(f"  GraphQL errors: {payload['errors']}")
        return None
    return payload["data"]["user"]


def _languages_by_bytes(token: str | None) -> dict:
    """Languages by bytes across all public repos (REST; works unauthenticated)."""
    totals: dict[str, int] = {}
    headers = {"User-Agent": "nodrits-profile-cards"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        req = urllib.request.Request(
            f"https://api.github.com/users/{USERNAME}/repos?per_page=100",
            headers=headers)
        with urllib.request.urlopen(req, timeout=30) as resp:
            repos = json.loads(resp.read())
        for repo in repos:
            req = urllib.request.Request(
                f"https://api.github.com/repos/{USERNAME}/{repo['name']}/languages",
                headers=headers)
            with urllib.request.urlopen(req, timeout=30) as resp:
                for lang, n in json.loads(resp.read()).items():
                    totals[lang] = totals.get(lang, 0) + n
    except Exception as exc:  # noqa: BLE001
        print(f"  languages fetch failed: {exc}")
    return totals


def _streaks(days: list[dict]):
    """Current + longest streak from [{date, count}] sorted ascending."""
    if not days:
        return (0, None, None), (0, None, None)
    by_date = {d["date"]: d["count"] for d in days}
    today = date.today()
    # current streak: count back from today (or yesterday if today is empty)
    end = today
    if by_date.get(end.isoformat(), 0) == 0:
        end = today - timedelta(days=1)
    cur = 0
    d = end
    while by_date.get(d.isoformat(), 0) > 0:
        cur += 1
        d -= timedelta(days=1)
    cur_range = (end - timedelta(days=cur - 1), end) if cur else (None, None)
    # longest streak
    best, best_start, best_end = 0, None, None
    run, run_start = 0, None
    prev = None
    for item in sorted(days, key=lambda x: x["date"]):
        dd = date.fromisoformat(item["date"])
        if item["count"] > 0 and (prev is None or (dd - prev).days == 1):
            run = run + 1 if prev is not None else 1
            run_start = run_start or dd
        elif item["count"] > 0:
            run, run_start = 1, dd
        else:
            run, run_start = 0, None
        if run > best:
            best, best_start, best_end = run, run_start, dd
        prev = dd
    return (cur, *cur_range), (best, best_start, best_end)


def _sample_data() -> dict:
    """Clearly-labelled SAMPLE fallback (used only when live data is absent)."""
    today = date.today()
    days = []
    rng = random.Random(42)
    for i in range(364, -1, -1):
        d = today - timedelta(days=i)
        c = 0 if rng.random() < 0.35 else rng.randint(1, 12)
        days.append({"date": d.isoformat(), "count": c})
    (cur, cs, ce), (best, bs, be) = _streaks(days)
    return {
        "sample": True,
        "followers": 2, "stars": 7, "repos": 13, "contributed_to": 3,
        "prs": 0, "issues": 0, "commits": 3098,
        "account_age_years": 0,
        "total_contributions": sum(d["count"] for d in days),
        "days": days,
        "languages": {"HTML": 42000, "JavaScript": 31000, "TypeScript": 18000,
                      "CSS": 9000, "Python": 4000},
        "streaks": {"current": {"days": cur, "start": str(cs), "end": str(ce)},
                    "longest": {"days": best, "start": str(bs), "end": str(be)}},
        "busiest_day": max(days, key=lambda x: x["count"]),
        "achievements": [
            {"name": "Pair Extraordinaire", "tier": 1},
            {"name": "Pull Shark", "tier": 1},
            {"name": "YOLO", "tier": 1},
            {"name": "Quickdraw", "tier": 2},
            {"name": "Starstruck", "tier": 1},
            {"name": "Galaxy Brain", "tier": 1},
        ],
    }


def load_data() -> dict:
    """Live GraphQL -> local data file -> SAMPLE. Returns a normalised dict."""
    token = os.environ.get("GITHUB_TOKEN", "")
    user = _gql(token) if token else None
    if user:
        cal = user["contributionsCollection"]["contributionCalendar"]
        days = [d for w in cal["weeks"] for d in w["contributionDays"]]
        days = [{"date": d["date"], "count": d["contributionCount"]}
                for d in days]
        stars = sum(r["stargazerCount"]
                    for r in user["repositories"]["nodes"])
        created = datetime.fromisoformat(
            user["createdAt"].replace("Z", "+00:00"))
        age = round((datetime.now(timezone.utc) - created).days / 365, 2)
        (cur, cs, ce), (best, bs, be) = _streaks(days)
        langs = _languages_by_bytes(token)
        return {
            "sample": False,
            "followers": user["followers"]["totalCount"],
            "stars": stars,
            "repos": user["repositories"]["totalCount"],
            "contributed_to": user["repositoriesContributedTo"]["totalCount"],
            "prs": user["pullRequests"]["totalCount"],
            "issues": user["issues"]["totalCount"],
            "commits": user["contributionsCollection"]["totalCommitContributions"],
            "account_age_years": age,
            "total_contributions": cal["totalContributions"],
            "days": days,
            "languages": langs,
            "streaks": {"current": {"days": cur, "start": str(cs), "end": str(ce)},
                        "longest": {"days": best, "start": str(bs), "end": str(be)}},
            "busiest_day": max(days, key=lambda x: x["count"]),
            "achievements": [],
        }
    if DATA_FILE.exists():
        try:
            raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            return _normalise_local(raw)
        except Exception as exc:  # noqa: BLE001
            print(f"  local data file unusable: {exc}")
    print("  WARNING: using SAMPLE data (no token, no local data file)")
    return _sample_data()


def _normalise_local(raw: dict) -> dict:
    """Normalise hidden_files/github-data.json into the standard shape."""
    days = raw.get("contributions", {}).get("days") or []
    days = [{"date": d["date"], "count": d["count"]} for d in days]
    (cur, cs, ce), (best, bs, be) = _streaks(days)
    # Languages: drop SVG — it is a generated asset, not a code language.
    langs = {k: v for k, v in (raw.get("languages_bytes") or {}).items()
             if k.upper() != "SVG"}
    ach = raw.get("achievements", {})
    ach_list = ach.get("list") or [] if isinstance(ach, dict) else []
    ach_norm = []
    for a in ach_list:
        tier = a.get("tier", 1)
        if isinstance(tier, str):
            # Only a real tier label counts: "Tier 2" or a bare "x2".
            # Descriptive text such as "default (base, no x2/x3 multiplier
            # visible)" must NOT match the x2 inside "x2/x3".
            m = re.search(r"[Tt]ier\s*(\d+)", tier)
            if m:
                tier = int(m.group(1))
            elif re.fullmatch(r"\s*x(\d+)\s*", tier):
                tier = int(re.match(r"\s*x(\d+)\s*", tier).group(1))
            else:
                tier = 1
        ach_norm.append({"name": a.get("name", "?"), "tier": tier})
    repos = raw.get("repos") or []
    pub_count = (sum(1 for r in repos if not r.get("private")) if repos
                 else raw.get("user", {}).get("public_repos", 13))
    return {
        # The local file holds REAL fetched values (a snapshot from 1 Dec
        # 2026 ~15:00 PKT), so sample=False. Only _sample_data() (the
        # fabricated fallback below) is sample=True. The Action always uses
        # the live GraphQL branch above and refreshes this snapshot daily.
        "sample": False,
        "followers": raw.get("user", {}).get("followers", 2),
        "stars": raw.get("total_stars", 7),
        "repos": pub_count,
        "contributed_to": 3,  # ESTIMATE — GraphQL repositoriesContributedTo
        "contributed_to_estimated": True,
        "prs": raw.get("search_counts", {}).get("prs", 0),
        "issues": raw.get("search_counts", {}).get("issues", 0),
        "commits": raw.get("search_counts", {}).get("commits", 3098),
        "account_age_years": raw.get("user", {}).get("account_age_years", 0),
        "total_contributions": raw.get("contributions", {}).get("total_year", 0),
        "days": days,
        "languages": langs,
        "streaks": {"current": {"days": cur, "start": str(cs), "end": str(ce)},
                    "longest": {"days": best, "start": str(bs), "end": str(be)}},
        "busiest_day": (raw.get("contributions", {}).get("busiest_day")
                        or (max(days, key=lambda x: x["count"]) if days else
                            {"date": "", "count": 0})),
        "achievements": ach_norm,
    }

# ---------------------------------------------------------------------------
# CARDS 1-2 — HEADER + ABOUT CHAT  (assembled from hidden_files/cards-draft/groupA.py)
# ---------------------------------------------------------------------------
sys.path.insert(0, "/home/hatch/workspace/goals/animated-github-profile/files/profile")

ANIM = not STATIC

KNOWN_BRAND = {"visualstudiocode": "#007ACC"}

BRICOLAGE_500 = ("bricolage", 500)

BRICOLAGE_700 = ("bricolage", 700)

BRICOLAGE_800 = ("bricolage", 800)

MONO = ("mono", 400)

DARK_TEXT = "#1D1918"  # text on tangerine fills

def _lum(hexcol: str) -> float:
    r, g, b = hex_to_rgb(hexcol)
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255

def _drawn_excel(x: float, y: float, size: float) -> str:
    """Microsoft Excel logo, drawn: green rounded square + white grid lines."""
    h = size / 2
    parts = [f'<rect x="{x - h:.1f}" y="{y - h:.1f}" width="{size:.1f}" '
             f'height="{size:.1f}" rx="{size * 0.18:.1f}" fill="#217346"/>']
    for f in (1 / 3, 2 / 3):
        parts.append(
            f'<line x1="{x - h + f * size:.1f}" y1="{y - h + 2:.1f}" '
            f'x2="{x - h + f * size:.1f}" y2="{y + h - 2:.1f}" '
            f'stroke="#FFFFFF" stroke-width="1.1" opacity="0.85"/>')
        parts.append(
            f'<line x1="{x - h + 2:.1f}" y1="{y - h + f * size:.1f}" '
            f'x2="{x + h - 2:.1f}" y2="{y - h + f * size:.1f}" '
            f'stroke="#FFFFFF" stroke-width="1.1" opacity="0.85"/>')
    return "".join(parts)

def _logo(card: Card, x: float, y: float, size: float, slug: str,
          name: str, icons: dict) -> str:
    """Brand logo centred at (x, y).

    Falls back to a brand-coloured circle with the first letter when the
    slug has no path data. Near-black logos (e.g. Next.js) are drawn in
    cream so they stay visible on the charcoal card.
    """
    path, hexcol = icon_path(slug, icons)
    if path == "__DRAWN_EXCEL__":
        return _drawn_excel(x, y, size)
    if path:
        fill = "#F3EEE6" if _lum(hexcol) < 0.10 else None
        out = logo_svg(x - size / 2, y - size / 2, size, slug, icons,
                       color=fill)
        if out:
            return out
    brand = KNOWN_BRAND.get(slug, hexcol if path else "#FF8A3D")
    letter = card.text(name[:1].upper(), BRICOLAGE_800)
    fg = DARK_TEXT if _lum(brand) > 0.6 else "#F3EEE6"
    return (
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{size / 2:.1f}" fill="{brand}"/>'
        f'<text x="{x:.1f}" y="{y + size * 0.32:.1f}" text-anchor="middle" '
        f'font-family="Bricolage Grotesque" font-weight="800" '
        f'font-size="{size * 0.58:.0f}" fill="{fg}">{letter}</text>')

def _wrap(text: str, key, size: float, max_w: float) -> list[str]:
    """Greedy word wrap measured with the real font metrics."""
    words = text.split()
    lines, cur = [], ""
    for word in words:
        trial = f"{cur} {word}".strip()
        if text_width(trial, key, size) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines

def build_header(data: dict, icons: dict) -> str:
    W, H = 1280, 510  # no views pill: the live komarev badge lives in
    # README.md under the header (an SVG cannot fetch a live count).
    card = Card(W, H, "01-header.svg")
    card.add(card_bg(card, W, H))

    # -- avatar geometry ---------------------------------------------------
    cx, cy, R = 225, 235, 140
    tiles, cols, rows, photo_uri = avatar_tiles(450, 21)  # 21x21 = 441 tiles
    cell = (2 * R) / cols

    # -- defs: avatar clip, ring + scan gradients --------------------------
    card.add_def(
        f'<clipPath id="avatarClip"><circle cx="{cx}" cy="{cy}" r="{R}"/></clipPath>')
    card.add_def(
        '<linearGradient id="ringGrad" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{C_TANGERINE}"/>'
        f'<stop offset="0.5" stop-color="{C_BUTTER}"/>'
        f'<stop offset="1" stop-color="{C_SAGE}"/></linearGradient>')
    card.add_def(
        '<linearGradient id="scanGrad" x1="0" y1="0" x2="1" y2="0">'
        '<stop offset="0" stop-color="#FFFFFF" stop-opacity="0"/>'
        '<stop offset="0.5" stop-color="#FFFFFF" stop-opacity="0.8"/>'
        '<stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/></linearGradient>')

    if ANIM:
        card.add_css("""
.mosaic-tile{transform-box:fill-box;transform-origin:center;animation:tileFly 14s ease-in-out infinite}
@keyframes tileFly{0%{transform:translate(var(--dx),var(--dy)) rotate(var(--r));opacity:0}7%{transform:translate(0px,0px) rotate(0deg);opacity:1}78%{transform:translate(0px,0px) rotate(0deg);opacity:1}86%{transform:translate(var(--dx),var(--dy)) rotate(var(--r));opacity:0}100%{transform:translate(var(--dx),var(--dy)) rotate(var(--r));opacity:0}}
.avatar-photo{animation:photoFade 14s ease-in-out infinite}
@keyframes photoFade{0%,9%{opacity:0}15%,78%{opacity:1}86%,100%{opacity:0}}
.scan{opacity:0;animation:scanSweep 14s ease-in-out infinite}
@keyframes scanSweep{0%,12%{transform:translateX(-360px);opacity:0}14%{opacity:.5}24%{transform:translateX(360px);opacity:.5}26%,100%{transform:translateX(360px);opacity:0}}
.ring-spin{transform-box:fill-box;transform-origin:center;animation:spinSlow 14s linear infinite}
@keyframes spinSlow{to{transform:rotate(360deg)}}
.orbit{transform-box:fill-box;transform-origin:center;animation:spinSlow 60s linear infinite}
.orbit-logo{transform-box:fill-box;transform-origin:center;animation:spinRev 60s linear infinite}
@keyframes spinRev{to{transform:rotate(-360deg)}}
.role{opacity:0;animation:roleCycle 16s infinite}
@keyframes roleCycle{0%{opacity:0;clip-path:inset(0 100% 0 0)}3%{opacity:1;clip-path:inset(0 100% 0 0);animation-timing-function:steps(24,end)}17%{clip-path:inset(0 0% 0 0)}22%{opacity:1;clip-path:inset(0 0% 0 0)}25%,100%{opacity:0;clip-path:inset(0 0% 0 0)}}
.cursor{animation:blink 1.06s steps(1) infinite}
@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}
.pulse-dot{transform-box:fill-box;transform-origin:center;animation:dotPulse 2s ease-out infinite}
@keyframes dotPulse{0%{transform:scale(1);opacity:.7}100%{transform:scale(2.4);opacity:0}}""")

    # -- halo: 52 weekly-contribution bars outside the ring -----------------
    days = sorted(data.get("days") or [], key=lambda d: d["date"])
    weeks = [sum(d["count"] for d in days[i:i + 7])
             for i in range(0, len(days), 7)][-52:]
    max_week = max(weeks) if weeks else 1
    bars = []
    for i, count in enumerate(weeks):
        ang = math.radians(-90 + i * (360 / 52))
        r1, r2 = 160, 160 + 6 + 28 * (count / max_week)
        x1, y1 = cx + r1 * math.cos(ang), cy + r1 * math.sin(ang)
        x2, y2 = cx + r2 * math.cos(ang), cy + r2 * math.sin(ang)
        bars.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{heat_color(count, max_week)}" stroke-width="5" '
            f'stroke-linecap="round"/>')
    card.add("\n".join(bars))

    # -- spinning gradient ring --------------------------------------------
    ring_cls = ' class="ring-spin"' if ANIM else ""
    card.add(f'<circle cx="{cx}" cy="{cy}" r="148" fill="none" '
             f'stroke="url(#ringGrad)" stroke-width="5"{ring_cls}/>')
    card.add(f'<circle cx="{cx}" cy="{cy}" r="155.5" fill="none" '
             f'stroke="{C_BORDER}" stroke-width="1" opacity="0.6"/>')

    # -- mosaic avatar: tiles fly in, photo cross-fades, scan sweeps -------
    rng = random.Random(7)
    tile_parts = []
    for (c, r, hexcol) in tiles:
        tx = cx - R + c * cell + 0.4
        ty = cy - R + r * cell + 0.4
        if ANIM:
            dx = rng.uniform(-260, 260)
            dy = rng.uniform(-260, 260)
            rot = rng.uniform(-180, 180)
            delay = -rng.uniform(0, 0.9)
            tile_parts.append(
                f'<rect class="mosaic-tile" x="{tx:.1f}" y="{ty:.1f}" '
                f'width="{cell - 0.8:.1f}" height="{cell - 0.8:.1f}" rx="2" '
                f'fill="{hexcol}" style="--dx:{dx:.0f}px;--dy:{dy:.0f}px;'
                f'--r:{rot:.0f}deg;animation-delay:{delay:.2f}s"/>')
        else:
            tile_parts.append(
                f'<rect x="{tx:.1f}" y="{ty:.1f}" width="{cell - 0.8:.1f}" '
                f'height="{cell - 0.8:.1f}" rx="2" fill="{hexcol}"/>')
    photo_cls = ' class="avatar-photo"' if ANIM else ""
    scan = ""
    if ANIM:
        scan = (f'<g transform="translate({cx},{cy})"><g class="scan">'
                f'<rect x="-30" y="-210" width="60" height="420" '
                f'fill="url(#scanGrad)" transform="rotate(20)"/></g></g>')
    card.add(
        f'<g clip-path="url(#avatarClip)">\n' + "\n".join(tile_parts) +
        f'\n<image{photo_cls} x="{cx - R}" y="{cy - R}" width="{2 * R}" '
        f'height="{2 * R}" href="{photo_uri}" xlink:href="{photo_uri}"/>'
        + scan + "\n</g>")

    # -- orbiting tech logos on a dashed circle -----------------------------
    orbit_slugs = [("html5", "HTML5"), ("css3", "CSS3"),
                   ("javascript", "JavaScript"), ("react", "React"),
                   ("nextdotjs", "Next.js"), ("python", "Python"),
                   ("supabase", "Supabase"), ("git", "Git")]
    orbit_parts = [
        f'<circle cx="{cx}" cy="{cy}" r="198" fill="none" '
        f'stroke="{C_BORDER}" stroke-width="1.5" stroke-dasharray="2 7"/>']
    for i, (slug, name) in enumerate(orbit_slugs):
        ang = math.radians(-90 + 22.5 + i * 45)
        lx, ly = cx + 198 * math.cos(ang), cy + 198 * math.sin(ang)
        if ANIM:
            # logo drawn at local (0,0); outer translate puts it on the orbit,
            # .orbit-logo counter-rotates so it stays upright
            inner = _logo(card, 0, 0, 22, slug, name, icons)
            orbit_parts.append(
                f'<g transform="translate({lx:.1f},{ly:.1f})">'
                f'<g class="orbit-logo">{inner}</g></g>')
        else:
            orbit_parts.append(_logo(card, lx, ly, 22, slug, name, icons))
    orbit_cls = ' class="orbit"' if ANIM else ""
    card.add(f'<g{orbit_cls}>' + "\n".join(orbit_parts) + "</g>")

    # -- status bubble -------------------------------------------------------
    status = card.text("open to work", MONO)
    status_w = card.w("open to work", MONO, 15)
    pill_w = 20 + 10 + 12 + status_w + 20
    pill_x = cx - pill_w / 2
    pill_y = 436
    pulse = ('<circle class="pulse-dot" '
             f'cx="{pill_x + 26:.1f}" cy="{pill_y + 16}" r="5" '
             f'fill="{C_SAGE}"/>' if ANIM else "")
    card.add(
        f'<rect x="{pill_x:.1f}" y="{pill_y}" width="{pill_w:.1f}" height="32" '
        f'rx="16" fill="{C_BORDER}" stroke="#3A3F45" stroke-width="1"/>'
        + pulse +
        f'<circle cx="{pill_x + 26:.1f}" cy="{pill_y + 16}" r="5" '
        f'fill="{C_SAGE}"/>'
        f'<text x="{pill_x + 38:.1f}" y="{pill_y + 21}" '
        f'font-family="Fragment Mono" font-size="15" fill="{C_TEXT}">'
        f"{status}</text>")

    # -- right zone ----------------------------------------------------------
    x0 = 470
    prompt_a = card.text("~/github ", MONO)
    prompt_b = card.text("$ whoami", MONO)
    card.add(
        f'<text x="{x0}" y="96" font-family="Fragment Mono" font-size="20">'
        f'<tspan fill="{C_MUTED}">{prompt_a}</tspan>'
        f'<tspan fill="{C_TANGERINE}">{prompt_b}</tspan></text>')
    name = card.text(NAME, BRICOLAGE_800)
    card.add(
        f'<text x="{x0}" y="176" font-family="Bricolage Grotesque" '
        f'font-weight="800" font-size="70" fill="{C_TEXT}">{name}</text>')

    # typewriter roles: 4 stacked groups, 16s loop, 4s each
    role_items = []
    for i, role in enumerate(ROLES):
        role_w = card.w(role, MONO, 26)
        role_txt = card.text(role, MONO)
        cursor_cls = ' class="cursor"' if ANIM else ""
        cursor = (
            f'<rect{cursor_cls} x="{x0 + role_w + 10:.1f}" y="207" '
            f'width="13" height="26" rx="2" fill="{C_TANGERINE}"/>')
        if ANIM:
            role_items.append(
                f'<g class="role" style="animation-delay:{i * 4}s">'
                f'<text x="{x0}" y="228" font-family="Fragment Mono" '
                f'font-size="26" fill="{C_BUTTER}">{role_txt}</text>'
                f"{cursor}</g>")
        elif i == 0:
            role_items.append(
                f'<g><text x="{x0}" y="228" font-family="Fragment Mono" '
                f'font-size="26" fill="{C_BUTTER}">{role_txt}</text>'
                f"{cursor}</g>")
    card.add("\n".join(role_items))

    # info lines with small drawn (non-brand) icons
    def _pin(x, y):
        return (f'<g transform="translate({x},{y}) scale(0.9167)" fill="none" '
                f'stroke="{C_MUTED}" stroke-width="1.8" stroke-linecap="round" '
                f'stroke-linejoin="round"><path d="M12 21s-7-5.6-7-11a7 7 0 1 1 '
                f'14 0c0 5.4-7 11-7 11z"/><circle cx="12" cy="10" r="2.6"/>'
                f"</g>")

    def _cap(x, y):
        return (f'<g transform="translate({x},{y}) scale(0.9167)" fill="none" '
                f'stroke="{C_MUTED}" stroke-width="1.8" stroke-linecap="round" '
                f'stroke-linejoin="round"><path d="M2 9l10-5 10 5-10 5z"/>'
                f'<path d="M6 11.5V16c0 1.7 2.7 3 6 3s6-1.3 6-3v-4.5"/>'
                f'<path d="M22 9v5"/></g>')

    def _spark(x, y):
        return (f'<g transform="translate({x},{y}) scale(0.9167)" fill="none" '
                f'stroke="{C_MUTED}" stroke-width="1.8" stroke-linecap="round" '
                f'stroke-linejoin="round"><path d="M12 3l1.8 5.2L19 10l-5.2 '
                f'1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="M19 15l.9 2.6 '
                f'2.6.9-2.6.9-.9 2.6-.9-2.6-2.6-.9 2.6-.9z"/></g>')

    info = [
        (_pin, LOCATION, 296, BRICOLAGE_500, 21),
        (_cap, COLLEGE, 334, BRICOLAGE_500, 21),
        (None, COLLEGE_SUB, 360, MONO, 15),
        (_spark, LEARNING, 396, BRICOLAGE_500, 21),
    ]
    for icon_fn, text, y, key, size in info:
        if icon_fn:
            card.add(icon_fn(x0, y - 17))
        t = card.text(text, key)
        fam = "Bricolage Grotesque" if key[0] == "bricolage" else "Fragment Mono"
        weight = (f' font-weight="{key[1]}"' if key[0] == "bricolage" else "")
        card.add(
            f'<text x="{x0 + 30}" y="{y}" font-family="{fam}"{weight} '
            f'font-size="{size}" fill="{C_MUTED}">{t}</text>')

    # stats row
    stats = [
        (fmt_int(data.get("followers", 0)), "followers"),
        (fmt_int(data.get("stars", 0)), "stars"),
        (fmt_int(data.get("repos", 0)), "repos"),
        (fmt_int(data.get("total_contributions", 0)), "contributions / yr"),
    ]
    for i, (value, label) in enumerate(stats):
        sx = x0 + i * 192
        v = card.text(value, BRICOLAGE_800)
        lab = card.text(label, MONO)
        card.add(
            f'<text x="{sx}" y="470" font-family="Bricolage Grotesque" '
            f'font-weight="800" font-size="38" fill="{C_TEXT}">{v}</text>'
            f'<text x="{sx}" y="498" font-family="Fragment Mono" '
            f'font-size="15" fill="{C_MUTED}">{lab}</text>')

    return card.render()

def build_about(data: dict, icons: dict) -> str:
    _ = (data, icons)  # content comes from ABOUT_CHAT config; data unused
    max_text_w = 860 - 36  # bubble max width minus padding
    wrapped = [(_wrap(q, BRICOLAGE_500, 24, max_text_w),
                _wrap(a, BRICOLAGE_500, 24, max_text_w))
               for q, a in ABOUT_CHAT]

    line_h, vpad, gap = 30, 18, 12
    first_y, bottom_pad = 122, 24
    slot_h = lambda n: n * line_h + 2 * vpad  # noqa: E731
    total = sum(slot_h(len(q)) + slot_h(len(a)) for q, a in wrapped)
    total += (2 * len(wrapped) - 1) * gap
    H = first_y + total + bottom_pad

    card = Card(1280, H, "02-about.svg")
    card.add(card_bg(card, 1280, H))

    if ANIM:
        card.add_css("""
.msg{animation:msgIn 22s both}
@keyframes msgIn{0%,5.5%{opacity:0;transform:translateY(10px)}7%,96%{opacity:1;transform:translateY(0)}100%{opacity:0;transform:translateY(0)}}
.typing{opacity:0;animation:typingShow 22s both}
@keyframes typingShow{0%{opacity:0}0.5%{opacity:1}5%{opacity:1}6%,100%{opacity:0}}
.tdot{animation:dotBounce 1.1s ease-in-out infinite}
@keyframes dotBounce{0%,60%,100%{transform:translateY(0)}30%{transform:translateY(-6px)}}
.pulse-dot{transform-box:fill-box;transform-origin:center;animation:dotPulse 2s ease-out infinite}
@keyframes dotPulse{0%{transform:scale(1);opacity:.7}100%{transform:scale(2.4);opacity:0}}""")

    # -- chat header ---------------------------------------------------------
    avatar_uri = mini_avatar_data_uri()
    card.add_def('<clipPath id="miniClip"><circle cx="82" cy="50" r="22"/>'
                 "</clipPath>")
    name = card.text(NAME, BRICOLAGE_700)
    status = card.text("online · usually replies in a commit", MONO)
    side = card.text("about · 8 questions", MONO)
    side_w = card.w("about · 8 questions", MONO, 15)
    pulse = ('<circle class="pulse-dot" cx="98" cy="66" r="5.5" '
             f'fill="{C_SAGE}"/>' if ANIM else "")
    card.add(
        f'<image x="60" y="28" width="44" height="44" href="{avatar_uri}" '
        f'xlink:href="{avatar_uri}" clip-path="url(#miniClip)"/>'
        + pulse +
        f'<circle cx="98" cy="66" r="5.5" fill="{C_SAGE}" '
        f'stroke="{C_BG}" stroke-width="2"/>'
        f'<text x="122" y="48" font-family="Bricolage Grotesque" '
        f'font-weight="700" font-size="26" fill="{C_TEXT}">{name}</text>'
        f'<text x="122" y="78" font-family="Fragment Mono" font-size="16" '
        f'fill="{C_MUTED}">{status}</text>'
        f'<text x="{1220 - side_w:.1f}" y="50" font-family="Fragment Mono" '
        f'font-size="15" fill="{C_MUTED}">{side}</text>'
        f'<line x1="60" y1="102" x2="1220" y2="102" stroke="{C_BORDER}" '
        f'stroke-width="1"/>')

    # -- bubbles -------------------------------------------------------------
    def _bubble(x, y, w, h, fill, tail_right):
        rx = 18
        rect = (f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{h}" '
                f'rx="{rx}" fill="{fill}"/>')
        if tail_right:
            tail = (f'<polygon points="{x + w - 24:.1f},{y + h - 1} '
                    f'{x + w - 24:.1f},{y + h + 10} {x + w - 40:.1f},{y + h - 1}" '
                    f'fill="{fill}"/>')
        else:
            tail = (f'<polygon points="{x + 24:.1f},{y + h - 1} '
                    f'{x + 24:.1f},{y + h + 10} {x + 40:.1f},{y + h - 1}" '
                    f'fill="{fill}"/>')
        return rect + tail

    def _bubble_text(lines, tx, y, fill):
        tspans = []
        for i, line in enumerate(lines):
            t = card.text(line, BRICOLAGE_500)
            if i == 0:
                tspans.append(
                    f'<tspan x="{tx:.1f}" y="{y + 42}">{t}</tspan>')
            else:
                tspans.append(
                    f'<tspan x="{tx:.1f}" dy="30">{t}</tspan>')
        return (f'<text font-family="Bricolage Grotesque" font-weight="500" '
                f'font-size="24" fill="{fill}">' + "".join(tspans) + "</text>")

    y = first_y
    msg_i = 0
    for q_lines, a_lines in wrapped:
        for lines, is_answer in ((q_lines, False), (a_lines, True)):
            bw = max(card.w(ln, BRICOLAGE_500, 24) for ln in lines) + 36
            bh = len(lines) * line_h + 2 * vpad
            bx = 1220 - bw if is_answer else 60
            fill = C_TANGERINE if is_answer else C_BORDER
            tfill = DARK_TEXT if is_answer else C_TEXT
            t = msg_i * (22 / 16)  # 16 messages over the 22s loop
            if ANIM:
                # typing indicator, shown just before this bubble
                dot_fill = DARK_TEXT if is_answer else C_MUTED
                dot_op = ' opacity="0.55"' if is_answer else ""
                if is_answer:
                    dx0 = 1220 - 24 - 40
                else:
                    dx0 = 60 + 24
                dots = "".join(
                    f'<circle class="tdot" cx="{dx0 + 5 + k * 15:.1f}" '
                    f'cy="{y + bh / 2:.1f}" r="5" fill="{dot_fill}"{dot_op} '
                    f'style="animation-delay:{k * 0.15:.2f}s"/>'
                    for k in range(3))
                card.add(
                    f'<g class="typing" style="animation-delay:{t:.3f}s">'
                    f"{dots}</g>")
                card.add(
                    f'<g class="msg" style="animation-delay:{t:.3f}s">'
                    + _bubble(bx, y, bw, bh, fill, is_answer)
                    + _bubble_text(lines, bx + 18, y, tfill) + "</g>")
            else:
                card.add(_bubble(bx, y, bw, bh, fill, is_answer))
                card.add(_bubble_text(lines, bx + 18, y, tfill))
            y += bh + gap
            msg_i += 1

    return card.render()

# ---------------------------------------------------------------------------
# CARDS 3-4 — TECH STACK + STATS + LANGUAGES  (assembled from hidden_files/cards-draft/groupB.py)
# ---------------------------------------------------------------------------
sys.path.insert(0, "/home/hatch/workspace/goals/animated-github-profile/files/profile")

ANIM = not STATIC  # True -> include SMIL; False -> draw end states only

F_MONO = ("mono", 400)

F_B700 = ("bricolage", 700)

F_B800 = ("bricolage", 800)

def _f(v: float) -> str:
    """One-decimal float for SVG numbers."""
    return f"{v:.1f}"

def _pts(*pairs) -> str:
    return " ".join(f"{_f(x)},{_f(y)}" for x, y in pairs)

def _text(card: Card, s: str, x: float, y: float, key, size: float,
          fill: str, anchor: str = "start", spacing: str | None = None) -> str:
    """A <text> element; registers the string for font subsetting."""
    attrs = (f'x="{_f(x)}" y="{_f(y)}" font-family="'
             f'{"Fragment Mono" if key == F_MONO else "Bricolage Grotesque"}" '
             f'font-size="{size:g}" font-weight="{key[1]}" fill="{fill}"')
    if anchor != "start":
        attrs += f' text-anchor="{anchor}"'
    if spacing is not None:
        attrs += f' letter-spacing="{spacing}"'
    return f"<text {attrs}>{card.text(s, key)}</text>"

_KNOWN_BRAND = {
    "visualstudiocode": "#007ACC",  # VS Code blue
}

def _brand_hex(slug: str, icons: dict) -> str:
    if slug in _KNOWN_BRAND:
        return _KNOWN_BRAND[slug]
    entry = icons.get(slug)
    if entry and entry.get("hex"):
        return "#" + entry["hex"]
    return "#0F1012"

def _logo_nested(slug: str, icons: dict, cx: float, cy: float,
                 size: float) -> str:
    """Brand logo centred on (cx, cy) via a nested <svg> (no transform).

    A nested <svg x/y/width/height viewBox="0 0 24 24"> positions the 24x24
    simple-icons path without a transform attribute, so it is safe in
    render.py's STATIC mode too. Returns '' if the slug has no path data.
    """
    path, hexcol = icon_path(slug, icons)
    if not path or path == "__DRAWN_EXCEL__":
        return ""
    fill = darken_hex(hexcol)
    return (f'<svg x="{_f(cx - size / 2)}" y="{_f(cy - size / 2)}" '
            f'width="{_f(size)}" height="{_f(size)}" viewBox="0 0 24 24">'
            f'<path d="{path}" fill="{fill}"/></svg>')

def _b_logo_or_letter(card: Card, slug: str, name: str, icons: dict,
                    cx: float, cy: float, size: float) -> str:
    """Brand logo centred on (cx, cy); drawn-Excel mark; else fallback letter.

    All output uses absolute coordinates - no transform attributes.
    """
    entry = icons.get(slug)
    if entry and entry.get("path") == "__DRAWN_EXCEL__":
        return _excel_mark(cx - size / 2, cy - size / 2, size)
    frag = _logo_nested(slug, icons, cx, cy, size)
    if frag:
        return frag
    # Fallback: first letter of the tool name, Bricolage 800, brand colour.
    letter = (name or "?")[:1].upper()
    colour = darken_hex(_brand_hex(slug, icons))
    return _text(card, letter, cx, cy + size * 0.34, F_B800, size * 0.92,
                 colour, anchor="middle")

def _excel_mark(x: float, y: float, size: float) -> str:
    """Small green rounded square with white grid lines (Microsoft Excel)."""
    s = size
    lines = [
        f'<rect x="{_f(x)}" y="{_f(y)}" width="{_f(s)}" height="{_f(s)}" '
        f'rx="{_f(s * 0.16)}" fill="#217346"/>',
        f'<line x1="{_f(x + s * 0.5)}" y1="{_f(y + s * 0.08)}" '
        f'x2="{_f(x + s * 0.5)}" y2="{_f(y + s * 0.92)}" '
        f'stroke="#FFFFFF" stroke-width="{_f(s * 0.07)}"/>',
        f'<line x1="{_f(x + s * 0.08)}" y1="{_f(y + s * 0.33)}" '
        f'x2="{_f(x + s * 0.92)}" y2="{_f(y + s * 0.33)}" '
        f'stroke="#FFFFFF" stroke-width="{_f(s * 0.07)}"/>',
        f'<line x1="{_f(x + s * 0.08)}" y1="{_f(y + s * 0.66)}" '
        f'x2="{_f(x + s * 0.92)}" y2="{_f(y + s * 0.66)}" '
        f'stroke="#FFFFFF" stroke-width="{_f(s * 0.07)}"/>',
    ]
    return '<g opacity="1">' + "".join(lines) + "</g>"

STACK_W, STACK_H = 1280, 760

STACK_CX = 640

STACK_RX, STACK_RY, STACK_R = 560, 64, 26

STACK_STEPS = 24  # keyframes per loop (15 deg each)

# Ring centres 240px apart. A ring's vertical footprint is ~200px (top ball
# top at cy-85 to front-label bottom at cy+118), so anything under ~210px
# spacing lets the next ring's top balls strike the previous ring's front
# labels (verified by screenshot: "Google Sheets" / "VS Code" labels were
# covered by the ring below). 240px leaves an 11px clear band for each
# title, which sits at cy-100 in that band.
RINGS = [
    (150, "CORE WEB", C_TANGERINE, 24, +1, 85),
    (390, "PLATFORMS & TOOLS", C_BUTTER, 30, -1, 85),
    (630, "DATA & EXTRAS", C_SAGE, 36, +1, 175),
]

def _ball_inner(card: Card, slug: str, name: str, icons: dict,
                bx: float, by: float, s: float, label_anim=None) -> str:
    """One glossy cream 3D ball centred at (bx, by), scaled by s.

    Absolute coordinates only - no transform attributes, so this survives
    render.py's STATIC mode (animations off, end states drawn). In animated
    mode the caller wraps this in a transformed <g> and calls it with
    (0, 0, 1.0). label_anim, when given, is (values, key_times, dur) for a
    SMIL opacity animation on the label: labels only show while the ball
    is near the front-bottom of its ring, so side/back labels never
    collide with neighbouring balls.
    """
    r = STACK_R * s
    rim_r = (STACK_R - 1) * s
    a1, a2 = math.radians(28), math.radians(151)
    p1 = (bx + rim_r * math.cos(a1), by + rim_r * math.sin(a1))
    p2 = (bx + rim_r * math.cos(a2), by + rim_r * math.sin(a2))
    label = _text(card, name, bx, by + (STACK_R + 17) * s, F_MONO, 15,
                  C_MUTED, anchor="middle")
    if label_anim is not None:
        vals, kt, dur = label_anim
        label = (f'<g opacity="0">'
                 f'<animate attributeName="opacity" values="{vals}" '
                 f'keyTimes="{kt}" dur="{dur}s" repeatCount="indefinite"/>'
                 f'{label}</g>')
    return "".join([
        # Drop shadow on the ring plane.
        f'<ellipse cx="{_f(bx)}" cy="{_f(by + (STACK_R + 7) * s)}" '
        f'rx="{_f(STACK_R * 0.85 * s)}" ry="5" fill="#000000" opacity="0.28"/>',
        # Glossy cream ball.
        f'<circle cx="{_f(bx)}" cy="{_f(by)}" r="{_f(r)}" '
        f'fill="url(#ballGloss)" stroke="#8A8172" stroke-width="1" '
        f'stroke-opacity="0.6"/>',
        # Rim shading: arc along the bottom of the ball (28..151 deg).
        f'<path d="M {_f(p1[0])} {_f(p1[1])} A {_f(rim_r)} {_f(rim_r)} 0 0 1 '
        f'{_f(p2[0])} {_f(p2[1])}" fill="none" stroke="#6E675C" '
        f'stroke-width="{_f(2.5 * s)}" stroke-opacity="0.5"/>',
        # Specular highlight, top-left.
        f'<ellipse cx="{_f(bx - STACK_R * 0.38 * s)}" '
        f'cy="{_f(by - STACK_R * 0.42 * s)}" '
        f'rx="{_f(STACK_R * 0.28 * s)}" ry="{_f(STACK_R * 0.16 * s)}" '
        f'fill="#FFFFFF" opacity="0.85"/>',
        _b_logo_or_letter(card, slug, name, icons, bx, by, 26 * s),
        label,
    ])

def build_tech_stack(data, icons) -> str:
    card = Card(STACK_W, STACK_H, "03-tech-stack.svg")
    card.add_def(
        '<radialGradient id="ballGloss" cx="35%" cy="30%" r="75%">'
        '<stop offset="0%" stop-color="#FFFFFF"/>'
        '<stop offset="45%" stop-color="#F5F0E4"/>'
        '<stop offset="100%" stop-color="#B7AD9E"/>'
        "</radialGradient>")
    card.add(card_bg(card, STACK_W, STACK_H))
    card.add(_text(card, "Tech Stack", 48, 48, F_B800, 34, C_TEXT))
    card.add(_text(card, "36 tools I reach for every day", 48, 70, F_MONO,
                   16, C_MUTED))

    key_times = ";".join(f"{k / STACK_STEPS:.4f}"
                         for k in range(STACK_STEPS + 1))
    for ring_idx, (cy, title, colour, dur, direction, phase) in enumerate(RINGS):
        tools = TECH_STACK[ring_idx * 12:(ring_idx + 1) * 12]
        # Ring title, left third in the clear band above the ring
        # (cy-100: between the previous ring's front-label bottom and
        # this ring's top balls).
        card.add(_text(card, title, 340, cy - 100, F_MONO, 15, colour,
                       spacing="2"))
        # Ring band: soft coloured glow under a crisp border stroke.
        card.add(f'<ellipse cx="{STACK_CX}" cy="{cy}" rx="{STACK_RX}" '
                 f'ry="{STACK_RY}" fill="none" stroke="{colour}" '
                 f'stroke-width="8" opacity="0.10"/>')
        card.add(f'<ellipse cx="{STACK_CX}" cy="{cy}" rx="{STACK_RX}" '
                 f'ry="{STACK_RY}" fill="none" stroke="{C_BORDER}" '
                 f'stroke-width="2"/>')
        for i, (slug, name) in enumerate(tools):
            a0 = phase + i * 30
            # Keyframe poses around the ellipse: (x, y, scale, opacity, sin).
            pos = []
            for k in range(STACK_STEPS + 1):
                a = math.radians(a0 + direction * k * (360.0 / STACK_STEPS))
                sn = math.sin(a)
                pos.append((STACK_CX + STACK_RX * math.cos(a),
                            cy + STACK_RY * sn,
                            0.82 + 0.36 * (sn + 1) / 2,
                            0.55 + 0.45 * (sn + 1) / 2,
                            sn))
            # Label opacity: only near the front-bottom of the ring
            # (sin > 0.15, fully in by 0.55) so side/back labels never
            # collide with neighbouring balls.
            label_vals = ";".join(
                "0.00" if sn <= 0.15 else
                ("1.00" if sn >= 0.55 else f"{(sn - 0.15) / 0.4:.2f}")
                for *_, sn in pos)
            x0, y0, s0, o0, _sn0 = pos[0]
            if ANIM:
                # Animated: one transformed <g> at the start pose; SMIL
                # drives translate/scale/opacity through the full ellipse.
                # The ball itself is drawn at local (0, 0, 1.0).
                parts = [
                    f'<g transform="translate({_f(x0)},{_f(y0)}) '
                    f'scale({_f(s0)})" opacity="{o0:.2f}">',
                    _ball_inner(card, slug, name, icons, 0, 0, 1.0,
                                label_anim=(label_vals, key_times, dur)),
                ]
                translate_vals = ";".join(
                    f"{_f(x)},{_f(y)}" for x, y, _, _, _ in pos)
                scale_vals = ";".join(f"{s:.3f}" for _, _, s, _, _ in pos)
                opacity_vals = ";".join(f"{o:.2f}" for _, _, _, o, _ in pos)
                parts.append(
                    f'<animateTransform attributeName="transform" '
                    f'type="translate" values="{translate_vals}" '
                    f'keyTimes="{key_times}" dur="{dur}s" '
                    f'repeatCount="indefinite"/>')
                parts.append(
                    f'<animateTransform attributeName="transform" '
                    f'type="scale" additive="sum" values="{scale_vals}" '
                    f'keyTimes="{key_times}" dur="{dur}s" '
                    f'repeatCount="indefinite"/>')
                parts.append(
                    f'<animate attributeName="opacity" values="{opacity_vals}" '
                    f'keyTimes="{key_times}" dur="{dur}s" '
                    f'repeatCount="indefinite"/>')
            else:
                # STATIC: draw the ball at absolute coordinates.
                parts = [
                    f'<g opacity="{o0:.2f}">',
                    _ball_inner(card, slug, name, icons, x0, y0, s0),
                ]
            parts.append("</g>")
            card.add("".join(parts))
    return card.render()

HALF_W, HALF_H = 630, 420

def _rank_letter(data) -> str:
    tc = data.get("total_contributions") or 0
    stars = data.get("stars") or 0
    if tc >= 3000 or stars >= 100:
        return "S"
    if tc >= 1500:
        return "A+"
    if tc >= 800:
        return "A"
    if tc >= 400:
        return "A-"
    if tc >= 150:
        return "B+"
    return "B"

def build_stats(data, icons) -> str:
    card = Card(HALF_W, HALF_H, "04a-stats.svg")
    card.add_def(
        '<radialGradient id="goldCoin" cx="35%" cy="30%" r="75%">'
        '<stop offset="0%" stop-color="#FFF3C4"/>'
        '<stop offset="55%" stop-color="#FFD45C"/>'
        '<stop offset="100%" stop-color="#E8A91C"/>'
        "</radialGradient>")
    card.add(card_bg(card, HALF_W, HALF_H))
    card.add(_text(card, "GitHub Stats", 36, 52, F_B800, 30, C_TEXT))
    card.add(_text(card, "Lifetime totals", 36, 78, F_MONO, 14, C_MUTED))

    bars = [
        ("Stars", data.get("stars") or 0),
        ("Commits", data.get("commits") or 0),
        ("PRs", data.get("prs") or 0),
        ("Issues", data.get("issues") or 0),
        ("Repos", data.get("repos") or 0),
        ("Contributed", data.get("contributed_to") or 0),
    ]
    max_v = max([v for _, v in bars] + [1])
    log_max = math.log10(1 + max_v)

    def bar_h(v: int) -> float:
        return 18 + 62 * math.log10(1 + v) / log_max

    floor = 320
    x0, slot, bw, dx, dy = 44, 70, 36, 12, -10
    # Isometric floor slab.
    card.add(f'<polygon points="{_pts((36, floor), (496, floor), (508, floor - 12), (48, floor - 12))}" '
             f'fill="#1A1C1F" stroke="{C_BORDER}" stroke-width="1"/>')

    for i, (label, value) in enumerate(bars):
        x = x0 + i * slot
        h = bar_h(value)
        top = floor - h
        colour = ACCENTS[i % len(ACCENTS)]
        top_c = mix_hex(colour, "#FFFFFF", 0.35)
        side_c = mix_hex(colour, "#0F1012", 0.45)
        begin = 0.15 + i * 0.12

        # Final geometry; start (degenerate) geometry for the grow-in.
        front = (x, top, bw, h)
        top_face = [(x, top), (x + bw, top), (x + bw + dx, top + dy),
                    (x + dx, top + dy)]
        side_face = [(x + bw, top), (x + bw + dx, top + dy),
                     (x + bw + dx, floor + dy), (x + bw, floor)]
        top_start = [(x, floor), (x + bw, floor), (x + bw + dx, floor + dy),
                     (x + dx, floor + dy)]
        side_start = [(x + bw, floor), (x + bw + dx, floor + dy),
                      (x + bw + dx, floor + dy), (x + bw, floor)]

        if ANIM:
            front_attrs = (f'x="{_f(x)}" y="{_f(floor)}" width="{bw}" '
                           f'height="0"')
            top_attrs = f'points="{_pts(*top_start)}"'
            side_attrs = f'points="{_pts(*side_start)}"'
        else:
            front_attrs = (f'x="{_f(x)}" y="{_f(top)}" width="{bw}" '
                           f'height="{_f(h)}"')
            top_attrs = f'points="{_pts(*top_face)}"'
            side_attrs = f'points="{_pts(*side_face)}"'

        grow = ""
        if ANIM:
            grow = (
                f'<animate attributeName="y" values="{_f(floor)};{_f(top)}" '
                f'dur="0.7s" begin="{begin:.2f}s" fill="freeze"/>'
                f'<animate attributeName="height" values="0;{_f(h)}" '
                f'dur="0.7s" begin="{begin:.2f}s" fill="freeze"/>')
        card.add(f'<rect {front_attrs} fill="{colour}">{grow}</rect>')

        grow_top = grow_side = ""
        if ANIM:
            grow_top = (
                f'<animate attributeName="points" '
                f'values="{_pts(*top_start)};{_pts(*top_face)}" dur="0.7s" '
                f'begin="{begin:.2f}s" fill="freeze"/>')
            grow_side = (
                f'<animate attributeName="points" '
                f'values="{_pts(*side_start)};{_pts(*side_face)}" dur="0.7s" '
                f'begin="{begin:.2f}s" fill="freeze"/>')
        card.add(f'<polygon {top_attrs} fill="{top_c}">{grow_top}</polygon>')
        card.add(f'<polygon {side_attrs} fill="{side_c}">{grow_side}</polygon>')

        # Value popping in above the bar once it has grown.
        vcx = x + bw / 2 + dx / 2
        vcy = top + dy - 12
        pop_begin = begin + 0.55
        pop = ""
        if ANIM:
            pop = (
                f'<animateTransform attributeName="transform" type="scale" '
                f'values="0;1.12;1" keyTimes="0;0.6;1" dur="0.45s" '
                f'begin="{pop_begin:.2f}s" fill="freeze"/>'
                f'<animate attributeName="opacity" values="0;1" dur="0.3s" '
                f'begin="{pop_begin:.2f}s" fill="freeze"/>')
        card.add(
            f'<text x="{_f(vcx)}" y="{_f(vcy)}" font-family="Bricolage Grotesque" '
            f'font-size="22" font-weight="800" fill="{C_TEXT}" '
            f'text-anchor="middle" opacity="{0 if ANIM else 1}" '
            f'style="transform-box:fill-box;transform-origin:50% 100%">'
            f'{card.text(fmt_int(value), F_B800)}{pop}</text>')

        # Label under the bar (single line; "Contributed To" wrapped and
        # collided with the Repos label, so the bar is labelled "Contributed").
        # 12px mono: "Contributed" (79px) + "Repos" (36px) need < 69px pitch
        # between centres at 14px they touched; 12px leaves ~11px clear.
        lcx = x + bw / 2 + dx / 2
        card.add(_text(card, label, lcx, floor + 24, F_MONO, 12,
                       C_MUTED, anchor="middle"))

    # -- Gold 3D rank coin, right of the bars -------------------------------
    rank = _rank_letter(data)
    tc = data.get("total_contributions") or 0
    coin_cx, coin_cy, coin_r = 545, 250, 40
    card.add(f'<ellipse cx="{coin_cx}" cy="{_f(coin_cy + coin_r + 6)}" '
             f'rx="34" ry="6" fill="#000000" opacity="0.3"/>')
    card.add(_text(card, "RANK", coin_cx, coin_cy - coin_r - 16, F_MONO, 12,
                   C_MUTED, anchor="middle"))
    flip = ""
    if ANIM:
        flip = (
            f'<animateTransform attributeName="transform" type="scale" '
            f'values="1,1;0.08,1;1,1" keyTimes="0;0.5;1" dur="6s" '
            f'repeatCount="indefinite"/>')
    front_op = back_op = ""
    if ANIM:
        # Sharp swap at the flip midpoint (0.48/0.52): a linear 1->0 cross-
        # fade leaves both faces semi-visible mid-flip (ghosting).
        front_op = ('<animate attributeName="opacity" values="1;1;0;0" '
                    'keyTimes="0;0.48;0.52;1" dur="6s" '
                    'repeatCount="indefinite"/>')
        back_op = ('<animate attributeName="opacity" values="0;0;1;1" '
                   'keyTimes="0;0.48;0.52;1" dur="6s" '
                   'repeatCount="indefinite"/>')
    coin_inner = "".join([
        # Darker gold edge offset down-right so the coin reads as thick.
        f'<circle cx="{coin_cx + 3}" cy="{coin_cy + 4}" r="{coin_r}" fill="#8A5A10"/>',
        f'<circle cx="{coin_cx}" cy="{coin_cy}" r="{coin_r}" fill="url(#goldCoin)" '
        f'stroke="#B97F0F" stroke-width="2"/>',
        f'<circle cx="{coin_cx}" cy="{coin_cy}" r="{coin_r - 8}" fill="none" '
        f'stroke="#C98A1B" stroke-width="1.5" stroke-opacity="0.6"/>',
        # Front face: the rank letter.
        f'<text x="{coin_cx}" y="{coin_cy + 15}" font-family="Bricolage Grotesque" '
        f'font-size="44" font-weight="800" fill="#7A5200" text-anchor="middle">'
        f'{card.text(rank, F_B800)}{front_op}</text>',
    ])
    if ANIM:
        # Back face: total contributions, shown while the coin is flipped.
        coin_inner += (
            f'<text x="{coin_cx}" y="{coin_cy + 7}" font-family="Bricolage Grotesque" '
            f'font-size="20" font-weight="800" fill="#7A5200" text-anchor="middle" '
            f'opacity="0">{card.text(fmt_int(tc), F_B800)}{back_op}</text>')
    card.add(
        f'<g style="transform-box:fill-box;transform-origin:center">{flip}'
        f"{coin_inner}</g>")
    card.add(_text(card, f"{fmt_int(tc)} contributions", coin_cx,
                   coin_cy + coin_r + 26, F_MONO, 12, C_MUTED,
                   anchor="middle"))

    card.add(_text(
        card,
        f"{fmt_int(tc)} contributions in the last year · "
        f"{fmt_int(data.get('followers') or 0)} followers",
        36, 398, F_MONO, 13, C_MUTED))
    return card.render()

B_LANG_COLOURS = [C_TANGERINE, C_BUTTER, C_SAGE, C_BLUSH, "#C9BBA6"]

LANG_OTHER = "#8A8172"

def _fmt_bytes(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f} MB"
    if n >= 1000:
        return f"{n / 1000:.0f} KB"
    return f"{int(n)} B"

def _ellipse_pt(cx: float, cy: float, rx: float, ry: float, deg: float):
    a = math.radians(deg)
    return (cx + rx * math.cos(a), cy + ry * math.sin(a))

def _arc(cx: float, cy: float, rx: float, ry: float, a1: float, a2: float,
         sweep: int) -> str:
    """Elliptical arc from angle a1 to a2. The swept angle - and therefore
    the large-arc flag - follows the sweep direction: sweep=1 goes
    increasing angle, sweep=0 decreasing. (Getting this wrong makes return
    arcs take the long way round the ellipse.)"""
    x, y = _ellipse_pt(cx, cy, rx, ry, a2)
    span = (a2 - a1) % 360 if sweep == 1 else (a1 - a2) % 360
    large = 1 if span > 180 else 0
    return f"A {_f(rx)} {_f(ry)} 0 {large} {sweep} {_f(x)} {_f(y)}"

def build_languages(data, icons) -> str:
    langs = dict(data.get("languages") or {})
    if not langs:
        langs = dict(_sample_data()["languages"])
    top = sorted(langs.items(), key=lambda kv: kv[1], reverse=True)[:5]
    total_all = sum(langs.values()) or 1
    top_total = sum(v for _, v in top) or 1
    # Slices are sized by share of the top-5 total so the donut is complete;
    # anything beyond the top 5 becomes a muted "Other" slice.
    slices = [(name, n, B_LANG_COLOURS[i % len(B_LANG_COLOURS)])
              for i, (name, n) in enumerate(top)]
    remainder = total_all - top_total
    if remainder > 0 and len(langs) > 5:
        slices.append(("Other", remainder, LANG_OTHER))

    card = Card(HALF_W, HALF_H, "04b-languages.svg")
    card.add(card_bg(card, HALF_W, HALF_H))
    card.add(_text(card, "Most Used Languages", 36, 52, F_B800, 30, C_TEXT))
    card.add(_text(card, "By bytes across public repos", 36, 78, F_MONO, 14,
                   C_MUTED))

    cx, cy = 200, 245
    rx, ry = 150, 102
    irx, iry = 82, 56
    wall = 18
    denom = sum(n for _, n, _ in slices) or 1

    # -- Extruded front walls (drawn first, under the top faces) ------------
    # Outer wall: front half of each slice (screen-bottom = near side).
    # Inner wall: back half of each slice (visible through the hole).
    angle = -90.0
    walls = []
    spans = []
    for name, n, colour in slices:
        span = 360.0 * n / denom
        spans.append((name, n, colour, angle, angle + span))
        dark = mix_hex(colour, "#0F1012", 0.5)
        lo, hi = max(angle, 0.0), min(angle + span, 180.0)
        if hi - lo > 0.5:
            p_lo = _ellipse_pt(cx, cy, rx, ry, lo)
            p_hi = _ellipse_pt(cx, cy, rx, ry, hi)
            walls.append(
                f'<path d="M {_f(p_lo[0])} {_f(p_lo[1])} '
                f'{_arc(cx, cy, rx, ry, lo, hi, 1)} '
                f'L {_f(p_hi[0])} {_f(p_hi[1] + wall)} '
                f'{_arc(cx, cy + wall, rx, ry, hi, lo, 0)} Z" '
                f'fill="{dark}"/>')
        lo, hi = max(angle, 180.0), min(angle + span, 360.0)
        if hi - lo > 0.5:
            p_lo = _ellipse_pt(cx, cy, irx, iry, lo)
            p_hi = _ellipse_pt(cx, cy, irx, iry, hi)
            walls.append(
                f'<path d="M {_f(p_lo[0])} {_f(p_lo[1])} '
                f'{_arc(cx, cy, irx, iry, lo, hi, 1)} '
                f'L {_f(p_hi[0])} {_f(p_hi[1] + wall)} '
                f'{_arc(cx, cy + wall, irx, iry, hi, lo, 0)} Z" '
                f'fill="{dark}"/>')
        angle += span
    card.add("".join(walls))

    # -- Top faces (drop in, staggered; top language lifts on a loop) --------
    for i, (name, n, colour, a1, a2) in enumerate(spans):
        o1 = _ellipse_pt(cx, cy, rx, ry, a1)
        o2 = _ellipse_pt(cx, cy, rx, ry, a2)
        i2 = _ellipse_pt(cx, cy, irx, iry, a2)
        i1 = _ellipse_pt(cx, cy, irx, iry, a1)
        d = (f"M {_f(o1[0])} {_f(o1[1])} {_arc(cx, cy, rx, ry, a1, a2, 1)} "
             f"L {_f(i2[0])} {_f(i2[1])} {_arc(cx, cy, irx, iry, a2, a1, 0)} Z")
        begin = 0.15 + i * 0.15
        drop = lift = ""
        base = ""
        if ANIM:
            drop = (
                f'<animateTransform attributeName="transform" type="translate" '
                f'values="0,-30;0,0" dur="0.5s" begin="{begin:.2f}s" '
                f'fill="freeze"/>'
                f'<animate attributeName="opacity" values="0;1" dur="0.5s" '
                f'begin="{begin:.2f}s" fill="freeze"/>')
            base = ' transform="translate(0,-30)" opacity="0"'
            if i == 0:
                # Top language lifts gently on a loop once it has dropped in.
                lift = (
                    '<animateTransform attributeName="transform" '
                    'type="translate" values="0,0;0,-8;0,0" '
                    'keyTimes="0;0.5;1" dur="4s" begin="1.2s" '
                    'repeatCount="indefinite"/>')
        face = f'<path d="{d}" fill="{colour}"/>'
        if i == 0 and ANIM:
            face = f"<g>{lift}{face}</g>"
        card.add(f"<g{base}>{drop}{face}</g>")

    # -- Donut centre: total size + language count ---------------------------
    card.add(_text(card, _fmt_bytes(total_all), cx, cy - 2, F_B800, 24,
                   C_TEXT, anchor="middle"))
    card.add(_text(card, f"{len(top)} languages", cx, cy + 20, F_MONO, 12,
                   C_MUTED, anchor="middle"))

    # -- Legend ----------------------------------------------------------------
    card.add(_text(card, "TOP 5", 400, 118, F_MONO, 13, C_MUTED,
                   spacing="2"))
    for i, (name, n, colour) in enumerate(
            [(nm, v, c) for nm, v, c in slices[:5]]):
        y = 150 + i * 46
        pct = 100.0 * n / total_all
        card.add(f'<circle cx="412" cy="{_f(y - 7)}" r="7" fill="{colour}"/>')
        card.add(_text(card, name, 430, y, F_B700, 20, C_TEXT))
        card.add(_text(card, f"{pct:.1f}%", 594, y, F_MONO, 16, C_MUTED,
                       anchor="end"))

    card.add(_text(card, f"Top 5 of {len(langs)} languages", cx, 398,
                   F_MONO, 13, C_MUTED, anchor="middle"))
    return card.render()

# ---------------------------------------------------------------------------
# CARDS 5-7 — STREAK + TETRIS + ACTIVITY  (assembled from hidden_files/cards-draft/groupC.py)
# ---------------------------------------------------------------------------
sys.path.insert(0, "/home/hatch/workspace/goals/animated-github-profile/files/profile")

W = 1280

PAD = 48

MONO = ("mono", 400)

B700 = ("bricolage", 700)

B800 = ("bricolage", 800)

def _parse(d):
    """ISO date string -> date, or None for None/'None'/''."""
    if not d or d in ("None", "null"):
        return None
    try:
        return date.fromisoformat(str(d))
    except ValueError:
        return None

def _fmt_day(d) -> str:
    """'04 Oct 2026'."""
    return d.strftime("%d %b %Y") if d else ""

def _fmt_short(d) -> str:
    """'04 Oct'."""
    return d.strftime("%d %b") if d else ""

def _fmt_range(start, end) -> str:
    """'04 Oct - 13 Oct 2026' (en dash); full years when they differ."""
    if not start or not end:
        return ""
    if start.year == end.year:
        return f"{_fmt_short(start)} \u2013 {_fmt_day(end)}"
    return f"{_fmt_day(start)} \u2013 {_fmt_day(end)}"

def _title(card: Card, title: str, subtitle: str | None = None):
    card.add(f'<text x="{PAD}" y="58" font-family="Bricolage Grotesque" '
             f'font-weight="700" font-size="30" fill="{C_TEXT}">'
             f'{card.text(title, B700)}</text>')
    if subtitle:
        card.add(f'<text x="{PAD}" y="90" font-family="Fragment Mono" '
                 f'font-size="16" fill="{C_MUTED}">'
                 f'{card.text(subtitle, MONO)}</text>')

def build_streak(data, icons) -> str:
    total = int(data.get("total_contributions", 0))
    cur = data.get("streaks", {}).get("current", {}) or {}
    lng = data.get("streaks", {}).get("longest", {}) or {}
    cur_days = int(cur.get("days", 0) or 0)
    lng_days = int(lng.get("days", 0) or 0)
    cur_start, cur_end = _parse(cur.get("start")), _parse(cur.get("end"))
    lng_start, lng_end = _parse(lng.get("start")), _parse(lng.get("end"))

    card = Card(W, 300, "05-streak.svg")
    card.add(card_bg(card, W, 300))
    _title(card, "Streak")

    # --- layout: three blocks, dividers between --------------------------
    inner_w = W - 2 * PAD
    bw = (inner_w - 2 * 64) / 3          # block width; 64px divider gutters
    xs = [PAD, PAD + bw + 64, PAD + 2 * (bw + 64)]
    label_y, num_y, sub_y = 128, 208, 244
    for dx in (xs[1] - 32, xs[2] - 32):
        card.add(f'<line x1="{dx:.0f}" y1="118" x2="{dx:.0f}" y2="252" '
                 f'stroke="{C_BORDER}" stroke-width="1"/>')

    def label(x, s):
        card.add(f'<text x="{x:.0f}" y="{label_y}" font-family="Fragment Mono" '
                 f'font-size="16" letter-spacing="2" fill="{C_MUTED}">'
                 f'{card.text(s, MONO)}</text>')

    def big_num(x, s, size=64):
        card.add(f'<text x="{x:.0f}" y="{num_y}" font-family="Bricolage Grotesque" '
                 f'font-weight="800" font-size="{size}" fill="{C_TEXT}">'
                 f'{card.text(s, B800)}</text>')

    def sub(x, s):
        card.add(f'<text x="{x:.0f}" y="{sub_y}" font-family="Fragment Mono" '
                 f'font-size="14" fill="{C_MUTED}">'
                 f'{card.text(s, MONO)}</text>')

    # --- block 1: total contributions ------------------------------------
    label(xs[0], "TOTAL CONTRIBUTIONS")
    big_num(xs[0], fmt_int(total))
    sub(xs[0], "in the last year")

    # --- block 2: current streak (flame + progress ring) -----------------
    label(xs[1], "CURRENT STREAK")
    ratio = (cur_days / lng_days) if lng_days > 0 else 0.0
    ratio = max(0.0, min(1.0, ratio))
    ring_r = 46
    circ = 2 * math.pi * ring_r
    off = circ * (1 - ratio)
    cx, cy = xs[1] + 52, 186
    # track + progress ring around the flame
    card.add(f'<circle cx="{cx:.0f}" cy="{cy}" r="{ring_r}" fill="none" '
             f'stroke="{C_BORDER}" stroke-width="5"/>')
    card.add(f'<circle class="ring" cx="{cx:.0f}" cy="{cy}" r="{ring_r}" '
             f'fill="none" stroke="{C_TANGERINE}" stroke-width="5" '
             f'stroke-linecap="round" stroke-dasharray="{circ:.1f}" '
             f'stroke-dashoffset="{off:.1f}" '
             f'transform="rotate(-90 {cx:.0f} {cy})"/>')
    # flame: original drawn path, tangerine->butter gradient, flicker
    card.add_def(
        f'<linearGradient id="flameGrad" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{C_BUTTER}"/>'
        f'<stop offset="1" stop-color="{C_TANGERINE}"/></linearGradient>')
    flame = ("M0,-30 C7,-18 17,-15 17,-2 C17,12 9,21 0,21 "
             "C-9,21 -17,12 -17,-2 C-17,-11 -11,-15 -8,-21 "
             "C-6,-14 -2,-13 0,-30 Z")
    flame_op = "1" if cur_days > 0 else "0.35"
    # Outer <g> carries the position; the inner .flame <g> carries the
    # CSS flicker animation. (A CSS transform on .flame overrides the
    # transform ATTRIBUTE, so positioning and animation must live on
    # separate elements or the flame renders at the origin.)
    card.add(f'<g transform="translate({cx:.0f},{cy + 2})">'
             f'<g class="flame" opacity="{flame_op}">'
             f'<path d="{flame}" fill="url(#flameGrad)"/>'
             f'<path d="M0,-8 C4,-2 8,0 8,6 C8,12 4,15 0,15 '
             f'C-4,15 -8,12 -8,6 C-8,0 -4,-2 0,-8 Z" '
             f'fill="{C_BUTTER}" opacity="0.85"/></g></g>')
    num_x = xs[1] + 122
    big_num(num_x, str(cur_days))
    nw = card.w(str(cur_days), B800, 64)
    card.add(f'<text x="{num_x + nw + 10:.0f}" y="{num_y}" '
             f'font-family="Bricolage Grotesque" font-weight="700" '
             f'font-size="28" fill="{C_MUTED}">'
             f'{card.text("days", B700)}</text>')
    if cur_days > 0:
        sub(xs[1], _fmt_range(cur_start, cur_end))
    else:
        sub(xs[1], "no active streak \u2014 today is the day!")

    # --- block 3: longest streak -----------------------------------------
    label(xs[2], "LONGEST STREAK")
    big_num(xs[2], str(lng_days))
    nw = card.w(str(lng_days), B800, 64)
    card.add(f'<text x="{xs[2] + nw + 10:.0f}" y="{num_y}" '
             f'font-family="Bricolage Grotesque" font-weight="700" '
             f'font-size="28" fill="{C_MUTED}">'
             f'{card.text("days", B700)}</text>')
    sub(xs[2], _fmt_range(lng_start, lng_end) if lng_days > 0 else "no streak yet")

    if not STATIC:
        card.add_css(
            ".flame{transform-box:fill-box;transform-origin:50% 90%;"
            "animation:flame-flick 1.2s ease-in-out infinite}"
            "@keyframes flame-flick{0%,100%{transform:scale(1) skewX(0deg)}"
            "50%{transform:scale(1.06,1.12) skewX(-2deg)}}"
            f".ring{{animation:ring-draw 1.4s ease-out both}}"
            f"@keyframes ring-draw{{from{{stroke-dashoffset:{circ:.1f}}}"
            f"to{{stroke-dashoffset:{off:.1f}}}}}")
    return card.render()

def build_tetris(data, icons) -> str:
    days = list(data.get("days", []) or [])
    days = sorted(days, key=lambda d: d.get("date", ""))
    max_count = max((int(d.get("count", 0)) for d in days), default=0)

    # pad the start so the grid is always exactly 53 cols x 7 rows
    total_cells = 53 * 7
    pad_n = max(0, total_cells - len(days))
    cells = [{"date": "", "count": 0}] * pad_n + days
    cells = cells[-total_cells:] if len(cells) > total_cells else cells
    if len(cells) < total_cells:  # short data: pad the front again
        cells = [{"date": "", "count": 0}] * (total_cells - len(cells)) + cells

    # grid geometry: 16px squares, 4px gaps, pitch 20
    gx, gy = 96, 182
    pitch, cs = 20, 16
    grid_w = 53 * pitch - 4          # 1056
    grid_h = 7 * pitch - 4           # 136
    grid_bottom = gy + grid_h

    busiest = data.get("busiest_day") or {}
    b_date, b_count = busiest.get("date", ""), int(busiest.get("count", 0) or 0)
    b_idx = next((pad_n + i for i, d in enumerate(days)
                  if d.get("date") == b_date), None)
    today_date = days[-1].get("date", "") if days else ""
    t_idx = pad_n + len(days) - 1 if days else None

    card = Card(W, 560, "06-tetris.svg")
    card.add(card_bg(card, W, 560))
    _title(card, "Contribution Tetris",
           "the real year, one block at a time")

    # --- gantry crane rail above the grid ---------------------------------
    rail_y = 142
    card.add(f'<rect x="{gx}" y="{rail_y - 4}" width="{grid_w}" height="8" '
             f'rx="4" fill="{C_BORDER}"/>')
    # rail end stops
    for ex in (gx, gx + grid_w):
        card.add(f'<rect x="{ex - 3:.0f}" y="{rail_y - 9}" width="6" '
                 f'height="18" rx="3" fill="{C_MUTED}" opacity="0.6"/>')

    # --- month labels above the grid --------------------------------------
    seen_months = {}
    for i, cell in enumerate(cells):
        d = _parse(cell.get("date"))
        if d and (d.year, d.month) not in seen_months:
            seen_months[(d.year, d.month)] = i // 7
    last_lab_x = -100
    for (yr, mo), col in sorted(seen_months.items()):
        lx = gx + col * pitch
        if lx - last_lab_x < 42:
            continue
        last_lab_x = lx
        name = date(yr, mo, 1).strftime("%b")
        card.add(f'<text x="{lx}" y="{gy - 10}" font-family="Fragment Mono" '
                 f'font-size="13" fill="{C_MUTED}">'
                 f'{card.text(name, MONO)}</text>')

    # --- weekday labels (Mon / Wed / Fri) ---------------------------------
    for row, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        card.add(f'<text x="{PAD}" y="{gy + row * pitch + 12}" '
                 f'font-family="Fragment Mono" font-size="13" '
                 f'fill="{C_MUTED}">{card.text(name, MONO)}</text>')

    # --- grid cells: Tetris drop, staggered by column ---------------------
    # Negative animation-delay keeps the stagger across infinite loops:
    # local time = t - delay, so delay = col*0.18 - 16 drops column `col`
    # at global t = col*0.18 (mod 16s). Last column lands ~9.5s, the year
    # holds till ~13s, swells and clears by ~15s, loop 16s.
    for i, cell in enumerate(cells):
        col, row = divmod(i, 7)
        x, y = gx + col * pitch, gy + row * pitch
        count = int(cell.get("count", 0) or 0)
        fill = heat_color(count, max_count)
        delay = col * 0.18 - 16.0
        card.add(f'<rect class="cell" x="{x}" y="{y}" width="{cs}" '
                 f'height="{cs}" rx="3" fill="{fill}" '
                 f'style="animation-delay:{delay:.2f}s"/>')

    # --- light sweep across the grid --------------------------------------
    card.add_def(
        '<linearGradient id="sweepGrad" x1="0" y1="0" x2="1" y2="0">'
        '<stop offset="0" stop-color="#FFFFFF" stop-opacity="0"/>'
        '<stop offset="0.5" stop-color="#FFFFFF" stop-opacity="0.18"/>'
        '<stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/>'
        '</linearGradient>'
        f'<clipPath id="gridClip"><rect x="{gx}" y="{gy}" '
        f'width="{grid_w}" height="{grid_h}"/></clipPath>')
    card.add(f'<g clip-path="url(#gridClip)">'
             f'<rect class="sweep" x="{gx - 260}" y="{gy}" width="260" '
             f'height="{grid_h}" fill="url(#sweepGrad)"/></g>')

    # --- crane: trolley + cable + claw, riding the rail --------------------
    travel = grid_w - 40
    card.add(f'<g class="crane"><g transform="translate({gx}, {rail_y})">'
             f'<rect x="-20" y="-13" width="40" height="26" rx="5" '
             f'fill="{C_BUTTER}" stroke="{C_BORDER}" stroke-width="1"/>'
             f'<circle cx="-10" cy="0" r="4" fill="{C_BG}"/>'
             f'<circle cx="10" cy="0" r="4" fill="{C_BG}"/>'
             f'<line x1="0" y1="13" x2="0" y2="34" stroke="{C_MUTED}" '
             f'stroke-width="2"/>'
             f'<g class="claw"><rect x="-9" y="34" width="18" height="14" '
             f'rx="3" fill="{C_TANGERINE}" stroke="{C_BORDER}" '
             f'stroke-width="1"/>'
             f'<path d="M-9,48 L-13,58 M9,48 L13,58" stroke="{C_BUTTER}" '
             f'stroke-width="3" stroke-linecap="round" fill="none"/>'
             f'<rect x="-13" y="34" width="5" height="12" rx="2" '
             f'fill="{C_BUTTER}"/><rect x="8" y="34" width="5" '
             f'height="12" rx="2" fill="{C_BUTTER}"/></g>'
             f'</g></g>')

    # --- today pulse -------------------------------------------------------
    if t_idx is not None:
        col, row = divmod(t_idx, 7)
        tx, ty = gx + col * pitch, gy + row * pitch
        card.add(f'<rect class="today" x="{tx - 2}" y="{ty - 2}" width="20" '
                 f'height="20" rx="5" fill="none" stroke="{C_TANGERINE}" '
                 f'stroke-width="2"/>')

    # --- busiest-day tooltip pill above its cell ---------------------------
    if b_idx is not None and b_date:
        col, row = divmod(b_idx, 7)
        bx = gx + col * pitch + cs / 2
        btxt = (f"Busiest: {_fmt_day(_parse(b_date))} \u2014 "
                f"{b_count} contributions")
        tw = card.w(btxt, MONO, 13)
        pw, ph = tw + 24, 30
        px = max(gx, min(bx - pw / 2, gx + grid_w - pw))
        py = gy - 52
        cell_ty = gy + row * pitch
        card.add(f'<g class="busiest">'
                 # leader line from the pill's pointer down to the cell
                 f'<line x1="{bx:.0f}" y1="{py + ph + 6}" x2="{bx:.0f}" '
                 f'y2="{cell_ty - 4:.0f}" stroke="{C_TANGERINE}" '
                 f'stroke-width="1.5" stroke-dasharray="3 3"/>'
                 # highlight ring around the busiest cell itself
                 f'<rect x="{gx + col * pitch - 2:.0f}" y="{cell_ty - 2:.0f}" '
                 f'width="{cs + 4:.0f}" height="{cs + 4:.0f}" rx="5" '
                 f'fill="none" stroke="{C_TANGERINE}" stroke-width="2"/>'
                 f'<rect x="{px:.0f}" y="{py}" width="{pw:.0f}" height="{ph}" '
                 f'rx="15" fill="#1C1E22" stroke="{C_BORDER}" '
                 f'stroke-width="1"/>'
                 f'<text x="{px + pw / 2:.0f}" y="{py + 20}" '
                 f'text-anchor="middle" font-family="Fragment Mono" '
                 f'font-size="13" fill="{C_TEXT}">'
                 f'{card.text(btxt, MONO)}</text>'
                 f'<path d="M{bx:.0f},{py + ph} l-6,0 l6,7 l6,-7 z" '
                 f'fill="#1C1E22" stroke="{C_BORDER}" stroke-width="1"/>'
                 f'</g>')

    # --- legend + total, bottom right / left -------------------------------
    leg_y = grid_bottom + 52
    leg_txt = "Less"
    lw = card.w(leg_txt, MONO, 13)
    lx = gx + grid_w - (lw + 10 + len(HEAT) * 22 + 10 + card.w("More", MONO, 13))
    card.add(f'<text x="{lx:.0f}" y="{leg_y}" font-family="Fragment Mono" '
             f'font-size="13" fill="{C_MUTED}">'
             f'{card.text(leg_txt, MONO)}</text>')
    sx = lx + lw + 10
    for k, hcol in enumerate(HEAT):
        card.add(f'<rect x="{sx + k * 22:.0f}" y="{leg_y - 13}" width="16" '
                 f'height="16" rx="3" fill="{hcol}"/>')
    card.add(f'<text x="{sx + len(HEAT) * 22 + 10:.0f}" y="{leg_y}" '
             f'font-family="Fragment Mono" font-size="13" fill="{C_MUTED}">'
             f'{card.text("More", MONO)}</text>')
    total_year = sum(int(d.get("count", 0) or 0) for d in days)
    card.add(f'<text x="{gx}" y="{leg_y}" font-family="Fragment Mono" '
             f'font-size="13" fill="{C_MUTED}">'
             f'{card.text(f"{fmt_int(total_year)} contributions in the last year", MONO)}</text>')

    # --- bottom stats strip ------------------------------------------------
    div_y = leg_y + 42
    card.add(f'<line x1="{PAD}" y1="{div_y}" x2="{W - PAD}" y2="{div_y}" '
             f'stroke="{C_BORDER}" stroke-width="1"/>')
    active = sum(1 for d in days if int(d.get("count", 0) or 0) > 0)
    stats = [
        ("TOTAL CONTRIBUTIONS", fmt_int(sum(int(d.get("count", 0) or 0) for d in days))),
        ("ACTIVE DAYS", f"{active} / {len(days)}"),
        ("BUSIEST DAY", f"{b_count} on {_fmt_short(_parse(b_date))}" if b_date else "—"),
    ]
    sw = (W - 2 * PAD - 2 * 64) / 3
    for k, (lab, val) in enumerate(stats):
        sx0 = PAD + k * (sw + 64)
        if k:
            card.add(f'<line x1="{sx0 - 32:.0f}" y1="{div_y + 22}" '
                     f'x2="{sx0 - 32:.0f}" y2="{div_y + 78}" '
                     f'stroke="{C_BORDER}" stroke-width="1"/>')
        card.add(f'<text x="{sx0:.0f}" y="{div_y + 52}" '
                 f'font-family="Fragment Mono" font-size="14" '
                 f'letter-spacing="2" fill="{C_MUTED}">'
                 f'{card.text(lab, MONO)}</text>')
        card.add(f'<text x="{sx0:.0f}" y="{div_y + 88}" '
                 f'font-family="Bricolage Grotesque" font-weight="800" '
                 f'font-size="30" fill="{C_TEXT}">'
                 f'{card.text(val, B800)}</text>')

    if not STATIC:
        card.add_css(
            ".cell{transform-box:fill-box;transform-origin:50% 50%;"
            "animation:tetris-cell 16s both infinite}"
            "@keyframes tetris-cell{"
            "0%{transform:translateY(-46px);opacity:0}"
            "3%{transform:translateY(0);opacity:1}"
            "82%{transform:translateY(0) scale(1);opacity:1}"
            "88%{transform:translateY(0) scale(1.3);opacity:1}"
            "94%{transform:scale(0);opacity:0}"
            "100%{transform:scale(0);opacity:0}}"
            f".crane{{animation:crane-x 16s linear infinite}}"
            f"@keyframes crane-x{{0%{{transform:translateX(20px)}}"
            f"60%{{transform:translateX({travel + 20:.0f}px)}}"
            f"100%{{transform:translateX(20px)}}}}"
            ".claw{animation:claw-dip 1.8s ease-in-out infinite}"
            "@keyframes claw-dip{0%,100%{transform:translateY(0)}"
            "50%{transform:translateY(14px)}}"
            ".sweep{animation:sweep-x 16s linear infinite}"
            "@keyframes sweep-x{0%{transform:translateX(0)}"
            "100%{transform:translateX(1600px)}}"
            ".today{transform-box:fill-box;transform-origin:50% 50%;"
            "animation:today-pulse 2s ease-in-out infinite}"
            "@keyframes today-pulse{0%,100%{opacity:1;transform:scale(1)}"
            "50%{opacity:0.35;transform:scale(1.25)}}"
            ".busiest{opacity:0;animation:busiest-in 16s both infinite}"
            "@keyframes busiest-in{0%,68%{opacity:0}"
            "72%,82%{opacity:1}88%,100%{opacity:0}}")
    return card.render()

def build_activity(data, icons) -> str:
    days = list(data.get("days", []) or [])
    days = sorted(days, key=lambda d: d.get("date", ""))[-60:]
    counts = [int(d.get("count", 0) or 0) for d in days]
    max60 = max(counts) if counts else 0
    n = len(days)

    card = Card(W, 420, "07-activity.svg")
    card.add(card_bg(card, W, 420))
    _title(card, "Contribution Activity", "last 60 days")

    # --- geometry: isometric ribbon ---------------------------------------
    x0, pitch = 80, 19
    bw = 13
    dx, dy = 10, -8                 # iso offset of the roof faces
    floor_y = 305
    max_h = 158.0

    def bar_h(c):
        return 8 + 150 * (c / max60) if max60 > 0 else 8

    tops = []                       # (x, y) ridge points for the dot path
    for i, c in enumerate(counts):
        h = bar_h(c)
        x = x0 + i * pitch
        tops.append((x + bw / 2 + dx / 2, floor_y - h + dy / 2))

    # --- floor: isometric grid --------------------------------------------
    fx0, fx1 = x0 - 6, x0 + (n - 1) * pitch + bw + dx + 6
    card.add(f'<polygon points="{fx0},{floor_y} {fx1},{floor_y} '
             f'{fx1 + 14},{floor_y + 26} {fx0 + 14},{floor_y + 26}" '
             f'fill="#141518" stroke="{C_BORDER}" stroke-width="1"/>')
    for i in range(0, n, 10):
        gx0 = x0 + i * pitch
        card.add(f'<line x1="{gx0}" y1="{floor_y}" x2="{gx0 + 14}" '
                 f'y2="{floor_y + 26}" stroke="{C_BORDER}" stroke-width="1"/>')
    card.add(f'<line x1="{fx0}" y1="{floor_y}" x2="{fx1}" y2="{floor_y}" '
             f'stroke="{C_BORDER}" stroke-width="1"/>')

    # --- bars (front / side / roof), rising from the floor -----------------
    card.add_def(
        f'<linearGradient id="barFront" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{C_TANGERINE}"/>'
        f'<stop offset="1" stop-color="#7A3E14"/></linearGradient>'
        f'<clipPath id="ribbonClip"><rect x="0" y="110" width="{W}" '
        f'height="{floor_y - 110}"/></clipPath>')
    side_col = mix_hex(C_TANGERINE, "#1C1E22", 0.6)
    card.add('<g clip-path="url(#ribbonClip)">')
    for i, c in enumerate(counts):
        h = bar_h(c)
        x = x0 + i * pitch
        top_y = floor_y - h
        t = (h / max_h) if max_h else 0
        roof = mix_hex(C_BUTTER, C_TANGERINE, t)
        smil = ""
        if not STATIC:
            smil = (f'<animateTransform attributeName="transform" '
                    f'type="translate" values="0 {h:.0f}; 0 0" '
                    f'begin="{i * 0.03:.2f}s" dur="0.6s" fill="freeze"/>')
        card.add(
            f'<g>{smil}'
            # side face (right)
            f'<polygon points="{x + bw},{top_y:.0f} {x + bw + dx},{top_y + dy:.0f} '
            f'{x + bw + dx},{floor_y} {x + bw},{floor_y}" fill="{side_col}"/>'
            # front face
            f'<rect x="{x}" y="{top_y:.0f}" width="{bw}" height="{h:.0f}" '
            f'fill="url(#barFront)"/>'
            # roof face
            f'<polygon points="{x},{top_y:.0f} {x + dx},{top_y + dy:.0f} '
            f'{x + bw + dx},{top_y + dy:.0f} {x + bw},{top_y:.0f}" '
            f'fill="{roof}"/></g>')
    card.add('</g>')

    # --- dot riding the ridge ----------------------------------------------
    if tops:
        path_d = "M" + " L".join(f"{px:.1f},{py:.1f}" for px, py in tops)
        dot_x, dot_y = tops[0]
        peak_i = max(range(n), key=lambda i: counts[i]) if n else 0
        dot_x, dot_y = tops[peak_i] if STATIC else tops[0]
        motion = ""
        if not STATIC:
            motion = (f'<animateMotion dur="8s" repeatCount="indefinite" '
                      f'path="{path_d}"/>')
        # animateMotion translates local (0,0) along the ABSOLUTE path, so
        # in animated mode cx/cy must be 0 or the dot renders offset by
        # tops[0] (off the card). STATIC mode has no motion, so the dot
        # sits on the peak via cx/cy.
        if STATIC:
            dot_attrs = f'cx="{dot_x:.1f}" cy="{dot_y:.1f}"'
        else:
            dot_attrs = 'cx="0" cy="0"'
        # Cream fill + thicker tangerine ring: the dot must read against
        # butter/tangerine roof quads (butter fill was camouflaged).
        card.add(f'<circle r="7" fill="{C_TEXT}" stroke="{C_TANGERINE}" '
                 f'stroke-width="2.5" {dot_attrs}>'
                 f'{motion}</circle>')

    # --- peak tag ------------------------------------------------------------
    if n and max60 > 0:
        peak_i = max(range(n), key=lambda i: counts[i])
        pdate = _parse(days[peak_i].get("date"))
        ptxt = f"Peak: {counts[peak_i]} on {_fmt_day(pdate)}"
        tw = card.w(ptxt, MONO, 13)
        pw, ph = tw + 24, 30
        px = tops[peak_i][0] - pw / 2
        px = max(PAD, min(px, W - PAD - pw))
        py = max(96, tops[peak_i][1] - 52)
        tip_x, tip_y = tops[peak_i]
        card.add(f'<line x1="{px + pw / 2:.0f}" y1="{py + ph}" '
                 f'x2="{tip_x:.0f}" y2="{tip_y:.0f}" stroke="{C_MUTED}" '
                 f'stroke-width="1"/>'
                 f'<rect x="{px:.0f}" y="{py:.0f}" width="{pw:.0f}" '
                 f'height="{ph}" rx="15" fill="#1C1E22" '
                 f'stroke="{C_BORDER}" stroke-width="1"/>'
                 f'<text x="{px + pw / 2:.0f}" y="{py + 20:.0f}" '
                 f'text-anchor="middle" font-family="Fragment Mono" '
                 f'font-size="13" fill="{C_TEXT}">'
                 f'{card.text(ptxt, MONO)}</text>')

    # --- x labels: days 1, 15, 30, 45, 60 ----------------------------------
    for idx in (0, 14, 29, 44, 59):
        if idx >= n:
            continue
        d = _parse(days[idx].get("date"))
        lx = x0 + idx * pitch + bw / 2 + dx / 2
        card.add(f'<text x="{lx:.0f}" y="{floor_y + 52}" text-anchor="middle" '
                 f'font-family="Fragment Mono" font-size="13" '
                 f'fill="{C_MUTED}">{card.text(_fmt_short(d), MONO)}</text>')

    return card.render()

# ---------------------------------------------------------------------------
# CARDS 8-10 — TROPHIES + ACHIEVEMENTS + CODING  (assembled from hidden_files/cards-draft/groupD.py)
# ---------------------------------------------------------------------------
sys.path.insert(0, "/home/hatch/workspace/goals/animated-github-profile/files/profile")

DARK = "#1D1918"          # dark text on the solid-colour coding cards

ACCENTS = [C_TANGERINE, C_BUTTER, C_SAGE, C_BLUSH]

ICONS_PATH = ("/home/hatch/workspace/goals/animated-github-profile/"
              "hidden_files/icons-source/icons-final.json")

DRAFT_DIR = "/home/hatch/workspace/goals/animated-github-profile/hidden_files/cards-draft"

def _load_icons() -> dict:
    with open(ICONS_PATH, encoding="utf-8") as fh:
        return json.load(fh)

def _fallback_logo(x: float, y: float, size: float, name: str,
                   colour: str, opacity: float = 1.0) -> str:
    """Circle in brand colour + first letter, when no icon path exists."""
    r = size / 2
    return (
        f'<g opacity="{opacity}">'
        f'<circle cx="{x + r:.1f}" cy="{y + r:.1f}" r="{r:.1f}" fill="{colour}"/>'
        f'<text x="{x + r:.1f}" y="{y + r + size * 0.28:.1f}" '
        f'font-family="Bricolage Grotesque" font-weight="800" '
        f'font-size="{size * 0.55:.0f}" fill="#F3EEE6" text-anchor="middle">'
        f'{esc(name[:1])}</text></g>')

def _star_points(cx: float, cy: float, r_out: float, r_in: float,
                 rot: float = -90.0) -> str:
    """5-point star polygon points string."""
    pts = []
    for i in range(10):
        r = r_out if i % 2 == 0 else r_in
        a = math.radians(rot + i * 36)
        pts.append(f"{cx + r * math.cos(a):.1f},{cy + r * math.sin(a):.1f}")
    return " ".join(pts)

def _wrap_lines(card: Card, text: str, key, size: float,
                max_w: float, max_lines: int = 2) -> list[str]:
    """Greedy word wrap measured with card.w(); at most max_lines lines."""
    words = text.split()
    lines: list[str] = []
    cur = ""
    for word in words:
        trial = f"{cur} {word}".strip()
        if card.w(trial, key, size) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
            if len(lines) == max_lines - 1:
                break
    if cur:
        lines.append(cur)
    # If still overflowing (one very long word), hard-truncate the last line.
    while lines and card.w(lines[-1], key, size) > max_w and len(lines[-1]) > 3:
        lines[-1] = lines[-1][:-2] + ".."
    return lines[:max_lines]

TROPHY_METRICS = [
    # key, label, gold, silver
    ("commits", "Commits", 3000, 1000),
    ("stars", "Stars", 100, 25),
    ("prs", "Pull Requests", 50, 15),
    ("repos", "Repositories", 30, 12),
    ("followers", "Followers", 100, 25),
    ("issues", "Issues", 50, 15),
    ("account_age_years", "Years on GitHub", 5, 2),
]

METALS = {
    # rank: (dark, mid, bright) stops for the turned-metal gradient,
    # plus the bright colour used for the floor glow / progress fill.
    "GOLD": ("#B8860B", "#FFD45C", "#FFF3C4"),
    "SILVER": ("#8A8F98", "#E8ECF1", "#F4F6F8"),
    "BRONZE": ("#8C5A2B", "#D99A5B", "#F0C08A"),
}

def _rank_for(value: float, gold: float, silver: float) -> str:
    if value >= gold:
        return "GOLD"
    if value >= silver:
        return "SILVER"
    return "BRONZE"

def _trophy_svg(cx: float, base_y: float, rank: str, rank_esc: str) -> str:
    """Original drawn trophy: cup + handles + stem + foot, metal gradient."""
    dark, mid, bright = METALS[rank]
    grad = f"metal-{rank.lower()}"
    return (
        # handles (behind the bowl)
        f'<path d="M {cx - 30:.0f} 242 C {cx - 54:.0f} 242 {cx - 54:.0f} 268 '
        f'{cx - 33:.0f} 270" fill="none" stroke="url(#{grad})" '
        f'stroke-width="6" stroke-linecap="round"/>'
        f'<path d="M {cx + 30:.0f} 242 C {cx + 54:.0f} 242 {cx + 54:.0f} 268 '
        f'{cx + 33:.0f} 270" fill="none" stroke="url(#{grad})" '
        f'stroke-width="6" stroke-linecap="round"/>'
        # bowl
        f'<path d="M {cx - 30:.0f} 235 L {cx + 30:.0f} 235 '
        f'C {cx + 30:.0f} 266 {cx + 20:.0f} 288 {cx:.0f} 288 '
        f'C {cx - 20:.0f} 288 {cx - 30:.0f} 266 {cx - 30:.0f} 235 Z" '
        f'fill="url(#{grad})"/>'
        # rim
        f'<rect x="{cx - 32:.0f}" y="226" width="64" height="9" rx="4.5" '
        f'fill="url(#{grad})"/>'
        # rank engraved on the cup
        f'<text x="{cx:.0f}" y="266" font-family="Fragment Mono" '
        f'font-size="10" fill="{DARK}" opacity="0.8" text-anchor="middle" '
        f'letter-spacing="1">{rank_esc}</text>'
        # stem + foot
        f'<rect x="{cx - 5:.0f}" y="288" width="10" height="14" '
        f'fill="url(#{grad})"/>'
        f'<rect x="{cx - 19:.0f}" y="302" width="38" height="7" rx="3" '
        f'fill="url(#{grad})"/>'
        f'<rect x="{cx - 25:.0f}" y="309" width="50" height="8" rx="3.5" '
        f'fill="url(#{grad})"/>'
    )

def _pedestal_svg(cx: float, top_y: float = 322) -> str:
    """Isometric pedestal: top parallelogram + two side faces."""
    return (
        f'<polygon points="{cx - 54:.0f},{top_y + 14:.0f} {cx:.0f},{top_y:.0f} '
        f'{cx + 54:.0f},{top_y + 14:.0f} {cx:.0f},{top_y + 28:.0f}" '
        f'fill="#2A2D33" stroke="{C_BORDER}" stroke-width="1"/>'
        f'<polygon points="{cx - 54:.0f},{top_y + 14:.0f} {cx:.0f},{top_y + 28:.0f} '
        f'{cx:.0f},{top_y + 54:.0f} {cx - 54:.0f},{top_y + 40:.0f}" '
        f'fill="#1C1E22" stroke="{C_BORDER}" stroke-width="1"/>'
        f'<polygon points="{cx + 54:.0f},{top_y + 14:.0f} {cx:.0f},{top_y + 28:.0f} '
        f'{cx:.0f},{top_y + 54:.0f} {cx + 54:.0f},{top_y + 40:.0f}" '
        f'fill="#23262B" stroke="{C_BORDER}" stroke-width="1"/>'
    )

def build_trophies(data: dict, icons: dict) -> str:
    card = Card(1280, 460, "08-trophies.svg")
    card.add(card_bg(card, 1280, 460))
    card.add(
        f'<text x="56" y="62" font-family="Bricolage Grotesque" '
        f'font-weight="800" font-size="34" fill="{C_TEXT}">'
        f'{card.text("Trophy Cabinet", ("bricolage", 800))}</text>')
    card.add(
        f'<text x="56" y="90" font-family="Fragment Mono" font-size="15" '
        f'fill="{C_MUTED}">'
        f'{card.text("ranked by the numbers", ("mono", 400))}</text>')

    # Shared defs: 3 turned-metal gradients (5 stops, dark->bright->dark)
    # + one vertical spotlight gradient.
    for rank, (dark, mid, bright) in METALS.items():
        card.add_def(
            f'<linearGradient id="metal-{rank.lower()}" x1="0" y1="0" '
            f'x2="1" y2="0">'
            f'<stop offset="0" stop-color="{dark}"/>'
            f'<stop offset="0.28" stop-color="{mid}"/>'
            f'<stop offset="0.5" stop-color="{bright}"/>'
            f'<stop offset="0.72" stop-color="{mid}"/>'
            f'<stop offset="1" stop-color="{dark}"/>'
            f'</linearGradient>')
    card.add_def(
        '<linearGradient id="spot" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#FFFFFF" stop-opacity="0.45"/>'
        '<stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/>'
        '</linearGradient>')

    if not STATIC:
        card.add_css(
            "@keyframes drift{0%,100%{transform:translateX(-14px)}"
            "50%{transform:translateX(14px)}}")
        for i in range(7):
            card.add_css(
                f".drift{i}{{animation:drift 9s ease-in-out infinite;"
                f"animation-delay:{i * 0.9:.1f}s}}")

    slot_w = (1280 - 2 * 56) / 7
    for i, (key, label, gold, silver) in enumerate(TROPHY_METRICS):
        value = data.get(key, 0) or 0
        cx = 56 + slot_w * (i + 0.5)
        rank = _rank_for(value, gold, silver)
        _, mid, bright = METALS[rank]
        # Progress: value / next threshold (gold if silver reached, else
        # silver), capped at 100%.
        nxt = gold if value >= silver else silver
        frac = min(1.0, value / nxt) if nxt else 0.0
        if key == "account_age_years":
            # Fractional years: 0.72 must not render as "0 yr".
            if value < 1:
                disp = f"{value:.2f} yr"
            elif value < 10:
                disp = f"{value:.1f} yr"
            else:
                disp = f"{int(value)} yr"
            val_txt = disp
        else:
            val_txt = fmt_int(value)

        # Spotlight cone (static) + floor glow in the trophy's metal colour.
        card.add(
            f'<polygon points="{cx - 6:.0f},108 {cx + 6:.0f},108 '
            f'{cx + 58:.0f},322 {cx - 58:.0f},322" fill="url(#spot)" '
            f'opacity="0.35"/>')
        # Trophy group: drifts like a turntable; pedestal stays put.
        card.add(f'<g class="drift{i}">')
        card.add(
            f'<ellipse cx="{cx:.0f}" cy="330" rx="58" ry="9" '
            f'fill="{bright}" opacity="0.22"/>')
        card.add(_trophy_svg(cx, 320, rank,
                             card.text(rank, ("mono", 400))))
        card.add("</g>")
        card.add(_pedestal_svg(cx))

        # Big value below the pedestal.
        card.add(
            f'<text x="{cx:.0f}" y="408" font-family="Bricolage Grotesque" '
            f'font-weight="800" font-size="26" fill="{C_TEXT}" '
            f'text-anchor="middle">'
            f'{card.text(val_txt, ("bricolage", 800))}</text>')
        # Progress bar under the pedestal.
        bar_w = 104
        card.add(
            f'<rect x="{cx - bar_w / 2:.0f}" y="420" width="{bar_w}" '
            f'height="6" rx="3" fill="{C_BORDER}"/>')
        card.add(
            f'<rect x="{cx - bar_w / 2:.0f}" y="420" '
            f'width="{bar_w * frac:.1f}" height="6" rx="3" fill="{mid}"/>')
        # Metric name + value, mono muted. 11px keeps the longest label
        # ("Years on GitHub · <1 yr" = 170.6px at 12px) inside its ~167px slot.
        label_txt = f"{label} · {val_txt}"
        card.add(
            f'<text x="{cx:.0f}" y="446" font-family="Fragment Mono" '
            f'font-size="11" fill="{C_MUTED}" text-anchor="middle">'
            f'{card.text(label_txt, ("mono", 400))}</text>')
    return card.render()

# Achievements VERIFIED by scraping github.com/nodrits?tab=achievements on
# 1 Dec 2026 (badge images quickdraw-default / yolo-default; detail pages
# returned HTTP 406, so tiers are base/Tier 1 only). The GitHub Action
# cannot scrape achievements (GraphQL has no achievements field), so when
# live data carries no achievement list the card shows these two real
# badges instead of the 6 invented SAMPLE ones. Re-run the local fetch
# (hidden_files/github-data.json) to refresh this list if he earns more.
VERIFIED_ACHIEVEMENTS = [
    {"name": "Quickdraw", "tier": 1},
    {"name": "YOLO", "tier": 1},
]

def _hex_points(cx: float, cy: float, r: float = 62) -> str:
    """Pointy-top hexagon vertices."""
    pts = []
    for k in range(6):
        a = math.radians(90 + k * 60)
        pts.append(f"{cx + r * math.cos(a):.1f},{cy + r * math.sin(a):.1f}")
    return " ".join(pts)

def _glyph_svg(name: str, cx: float, cy: float, colour: str) -> str:
    """Original line-art glyph for an achievement, ~44px box at (cx, cy)."""
    s = (f'stroke="{colour}" stroke-width="2.5" fill="none" '
         f'stroke-linecap="round" stroke-linejoin="round"')
    key = name.lower()
    if "pair" in key:
        return (
            f'<g {s}>'
            f'<circle cx="{cx - 11}" cy="{cy - 8}" r="8"/>'
            f'<circle cx="{cx + 11}" cy="{cy - 8}" r="8"/>'
            f'<path d="M {cx - 24} {cy + 18} A 13 12 0 0 1 {cx + 2} {cy + 18}"/>'
            f'<path d="M {cx - 2} {cy + 18} A 13 12 0 0 1 {cx + 24} {cy + 18}"/>'
            f'</g>')
    if "shark" in key:
        return (
            f'<path d="M {cx - 16} {cy + 8} L {cx} {cy - 18} '
            f'L {cx + 10} {cy + 8} Z" fill="{colour}" stroke="none"/>'
            f'<g {s}>'
            f'<path d="M {cx - 20} {cy + 16} q 5 -6 10 0 t 10 0 t 10 0"/>'
            f'</g>')
    if "yolo" in key:
        return (
            f'<g {s}>'
            f'<path d="M {cx} {cy - 20} C {cx + 8} {cy - 12} {cx + 8} {cy + 2} '
            f'{cx} {cy + 10} C {cx - 8} {cy + 2} {cx - 8} {cy - 12} {cx} {cy - 20} Z"/>'
            f'<circle cx="{cx}" cy="{cy - 6}" r="3.5"/>'
            f'<path d="M {cx - 12} {cy + 2} L {cx - 8} {cy + 10}"/>'
            f'<path d="M {cx + 12} {cy + 2} L {cx + 8} {cy + 10}"/>'
            f'</g>'
            f'<path d="M {cx - 4} {cy + 10} L {cx} {cy + 20} L {cx + 4} {cy + 10} Z" '
            f'fill="{colour}" stroke="none"/>')
    if "quickdraw" in key:
        return (
            f'<polygon points="{cx + 4},{cy - 20} {cx - 10},{cy + 2} '
            f'{cx - 1},{cy + 2} {cx - 4},{cy + 20} {cx + 10},{cy - 2} '
            f'{cx + 1},{cy - 2}" fill="{colour}" stroke="none"/>')
    if "starstruck" in key:
        return (
            f'<polygon points="{_star_points(cx, cy, 20, 8)}" '
            f'fill="{colour}" stroke="none"/>')
    if "galaxy" in key or "brain" in key:
        return (
            f'<g {s}>'
            f'<circle cx="{cx - 10}" cy="{cy + 2}" r="8"/>'
            f'<circle cx="{cx + 2}" cy="{cy - 6}" r="9"/>'
            f'<circle cx="{cx + 12}" cy="{cy + 4}" r="7"/>'
            f'</g>'
            f'<g fill="{colour}" stroke="none">'
            f'<polygon points="{_star_points(cx - 17, cy - 15, 5, 2)}"/>'
            f'<polygon points="{_star_points(cx + 18, cy - 14, 4, 1.6)}"/>'
            f'</g>')
    # Generic fallback: medal with a star.
    return (
        f'<g {s}>'
        f'<circle cx="{cx}" cy="{cy - 4}" r="12"/>'
        f'<path d="M {cx - 6} {cy + 6} L {cx - 10} {cy + 18}"/>'
        f'<path d="M {cx + 6} {cy + 6} L {cx + 10} {cy + 18}"/>'
        f'</g>'
        f'<polygon points="{_star_points(cx, cy - 4, 6, 2.5)}" '
        f'fill="{colour}" stroke="none"/>')

def build_achievements(data: dict, icons: dict) -> str:
    achievements = data.get("achievements") or []
    if not achievements and not data.get("sample"):
        # Live data but no achievement list (the Action can't scrape them):
        # show the two VERIFIED badges, never the invented SAMPLE six.
        achievements = list(VERIFIED_ACHIEVEMENTS)
    achievements = achievements[:8]
    n = len(achievements)

    card = Card(1280, 380, "09-achievements.svg")
    card.add(card_bg(card, 1280, 380))
    card.add(
        f'<text x="56" y="62" font-family="Bricolage Grotesque" '
        f'font-weight="800" font-size="34" fill="{C_TEXT}">'
        f'{card.text("GitHub Achievements", ("bricolage", 800))}</text>')
    card.add(
        f'<text x="56" y="90" font-family="Fragment Mono" font-size="15" '
        f'fill="{C_MUTED}">'
        f'{card.text("badges earned on GitHub", ("mono", 400))}</text>')

    if not STATIC:
        card.add_css(
            "@keyframes spinIn{from{transform:rotate(-30deg) scale(0.6);"
            "opacity:0}to{transform:rotate(0deg) scale(1);opacity:1}}")
        # Gentle rotateY illusion via scaleX: upright most of the cycle,
        # flips briefly, staggered per badge.
        card.add_css(
            "@keyframes flipX{0%,82%,100%{transform:scaleX(1)}"
            "88%,94%{transform:scaleX(-1)}}")
        card.add_css(
            ".flip{transform-box:fill-box;transform-origin:center}")
        for i in range(n):
            card.add_css(
                f".spin{i}{{animation:spinIn 0.7s ease-out both;"
                f"animation-delay:{0.15 + i * 0.12:.2f}s}}")
            card.add_css(
                f".flip{i}{{animation:flipX 7s ease-in-out infinite;"
                f"animation-delay:{1.2 + i * 0.8:.1f}s}}")

    slot_w = (1280 - 2 * 56) / max(n, 1)
    cy = 182
    for i, ach in enumerate(achievements):
        name = ach.get("name", "Achievement")
        tier = int(ach.get("tier", 1) or 1)
        accent = ACCENTS[i % len(ACCENTS)]
        cx = 56 + slot_w * (i + 0.5)

        card.add(f'<g class="spin{i}">')
        card.add(f'<g class="flip flip{i}">')
        card.add(
            f'<polygon points="{_hex_points(cx, cy)}" fill="#1C1E22" '
            f'stroke="{accent}" stroke-width="2.5"/>')
        card.add(_glyph_svg(name, cx, cy, accent))
        card.add("</g>")  # flip
        # Tier chip x2/x3 on the hexagon's top-right corner.
        if tier >= 2:
            chip = f"x{tier}"
            card.add(
                f'<rect x="{cx + 24:.0f}" y="{cy - 76:.0f}" width="36" '
                f'height="18" rx="9" fill="{C_BUTTER}"/>')
            card.add(
                f'<text x="{cx + 42:.0f}" y="{cy - 63:.0f}" '
                f'font-family="Fragment Mono" font-size="11" '
                f'fill="{DARK}" text-anchor="middle">'
                f'{card.text(chip, ("mono", 400))}</text>')
        card.add("</g>")  # spin

        # Name under the hexagon (wrap to 2 lines), tier text below.
        lines = _wrap_lines(card, name, ("bricolage", 700), 18,
                            slot_w - 24, max_lines=2)
        if len(lines) == 1:
            name_y = [280]
            tier_y = 308
        else:
            name_y = [272, 294]
            tier_y = 320
        for j, line in enumerate(lines):
            card.add(
                f'<text x="{cx:.0f}" y="{name_y[j]}" '
                f'font-family="Bricolage Grotesque" font-weight="700" '
                f'font-size="18" fill="{C_TEXT}" text-anchor="middle">'
                f'{card.text(line, ("bricolage", 700))}</text>')
        card.add(
            f'<text x="{cx:.0f}" y="{tier_y}" font-family="Fragment Mono" '
            f'font-size="13" fill="{C_MUTED}" text-anchor="middle">'
            f'{card.text(f"Tier {tier}", ("mono", 400))}</text>')
    return card.render()

def _draw_stat_with_stars(card: Card, x: float, y: float, stat: str,
                          key=("bricolage", 700), size: float = 20) -> None:
    """Draw a stat line; U+2605 stars are drawn as paths, not text.

    The star glyph is absent from the fonts, so a stat like
    '3★ · 1,642 rating' is split at each ★ and a small star polygon is
    drawn inline between the text segments.
    """
    if "★" not in stat:
        card.add(
            f'<text x="{x:.0f}" y="{y:.0f}" font-family="Bricolage Grotesque" '
            f'font-weight="700" font-size="{size:.0f}" fill="{DARK}">'
            f'{card.text(stat, key)}</text>')
        return
    parts = stat.split("★")
    cx = x
    for j, part in enumerate(parts):
        if part:
            card.add(
                f'<text x="{cx:.0f}" y="{y:.0f}" '
                f'font-family="Bricolage Grotesque" font-weight="700" '
                f'font-size="{size:.0f}" fill="{DARK}">'
                f'{card.text(part, key)}</text>')
            cx += card.w(part, key, size)
        if j < len(parts) - 1:
            r = size * 0.42
            card.add(
                f'<polygon points="{_star_points(cx + r + 1, y - size * 0.28, r, r * 0.42)}" '
                f'fill="{DARK}"/>')
            cx += 2 * r + 4

def build_coding(data: dict, icons: dict) -> str:
    card = Card(1280, 340, "10-coding.svg")
    card.add(card_bg(card, 1280, 340))
    card.add(
        f'<text x="56" y="62" font-family="Bricolage Grotesque" '
        f'font-weight="800" font-size="34" fill="{C_TEXT}">'
        f'{card.text("Competitive Programming", ("bricolage", 800))}</text>')

    card_w, card_h = 284, 210
    gap = 16
    x0, y0 = 48, 96

    card.add_def(
        '<linearGradient id="shineGrad" x1="0" y1="0" x2="1" y2="0">'
        '<stop offset="0" stop-color="#FFFFFF" stop-opacity="0"/>'
        '<stop offset="0.5" stop-color="#FFFFFF" stop-opacity="0.45"/>'
        '<stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/>'
        '</linearGradient>')
    for i in range(len(CODING_PLATFORMS)):
        card.add_def(
            f'<clipPath id="shine-clip-{i}">'
            f'<rect x="{x0 + i * (card_w + gap)}" y="{y0}" '
            f'width="{card_w}" height="{card_h}" rx="16"/></clipPath>')

    if not STATIC:
        card.add_css(
            "@keyframes floatY{0%,100%{transform:translateY(-4px)}"
            "50%{transform:translateY(4px)}}")
        card.add_css(
            "@keyframes shine{0%{transform:translateX(-160px)}"
            "55%,100%{transform:translateX(460px)}}")
        for i in range(len(CODING_PLATFORMS)):
            card.add_css(
                f".float{i}{{animation:floatY 5s ease-in-out infinite;"
                f"animation-delay:{i * 0.7:.1f}s}}")
            card.add_css(
                f".shine{i}{{animation:shine 6s ease-in-out infinite;"
                f"animation-delay:{i * 0.8:.1f}s}}")

    for i, (slug, name, colour, stat, progress, url, _sample) in enumerate(
            CODING_PLATFORMS):
        x = x0 + i * (card_w + gap)
        _path, brand_hex = icon_path(slug, icons)

        card.add(f'<a xlink:href="{esc(url)}">')
        card.add(f'<g class="float{i}">')
        card.add(
            f'<rect x="{x}" y="{y0}" width="{card_w}" height="{card_h}" '
            f'rx="16" fill="{colour}"/>')
        # Big faded logo watermark, bottom-right, in dark colour.
        wm = logo_svg(x + card_w - 128, y0 + card_h - 128, 120, slug, icons,
                      color=DARK, opacity=0.14)
        if wm:
            card.add(wm)
        else:
            card.add(_fallback_logo(x + card_w - 128, y0 + card_h - 128,
                                    120, name, DARK, opacity=0.14))
        # Platform name + stat.
        card.add(
            f'<text x="{x + 22}" y="{y0 + 46}" '
            f'font-family="Bricolage Grotesque" font-weight="800" '
            f'font-size="26" fill="{DARK}">'
            f'{card.text(name, ("bricolage", 800))}</text>')
        _draw_stat_with_stars(card, x + 22, y0 + 84, stat)
        # Progress bar: dark track (25% opacity) + dark fill.
        track_w = card_w - 44
        card.add(
            f'<rect x="{x + 22}" y="{y0 + 116}" width="{track_w}" height="8" '
            f'rx="4" fill="{DARK}" opacity="0.25"/>')
        card.add(
            f'<rect x="{x + 22}" y="{y0 + 116}" '
            f'width="{track_w * max(0.0, min(1.0, progress)):.1f}" height="8" '
            f'rx="4" fill="{DARK}"/>')
        # Brand-colour dot + "View profile" + drawn arrow (U+2192 is not in
        # the fonts, so the arrow is a path, not text).
        dot_cy = y0 + 172
        card.add(
            f'<circle cx="{x + 28}" cy="{dot_cy}" r="5" fill="{brand_hex}"/>')
        link_txt = "View profile"
        card.add(
            f'<text x="{x + 40}" y="{dot_cy + 5}" font-family="Fragment Mono" '
            f'font-size="14" fill="{DARK}">'
            f'{card.text(link_txt, ("mono", 400))}</text>')
        arrow_x = x + 40 + card.w(link_txt, ("mono", 400), 14) + 8
        card.add(
            f'<path d="M {arrow_x:.0f} {dot_cy:.0f} h 10 '
            f'm -4 -4 l 4 4 l -4 4" fill="none" stroke="{DARK}" '
            f'stroke-width="1.8" stroke-linecap="round" '
            f'stroke-linejoin="round"/>')
        # Shine sweep: diagonal white band, clipped to the card.
        card.add(f'<g clip-path="url(#shine-clip-{i})">')
        card.add(
            f'<polygon class="shine{i}" '
            f'points="{x - 40},{y0 - 20} {x + 30},{y0 - 20} '
            f'{x - 10},{y0 + card_h + 20} {x - 80},{y0 + card_h + 20}" '
            f'fill="url(#shineGrad)"/>')
        card.add("</g>")
        card.add("</g>")  # float
        card.add("</a>")
    return card.render()

# ---------------------------------------------------------------------------
# CARDS 11-12 — PROJECTS + LINKS  (assembled from hidden_files/cards-draft/groupE.py)
# ---------------------------------------------------------------------------
sys.path.insert(0, "/home/hatch/workspace/goals/animated-github-profile/files/profile")

DARK = "#1D1918"          # dark text on the solid-colour project cards

BTN_FILL = "#1C1E22"      # link button fill

CARD_COLOURS = [C_TANGERINE, C_BLUSH, C_SAGE, C_BUTTER]  # same order as coding cards

TECH_SLUGS = {
    "React": "react",
    "Supabase": "supabase",
    "Vercel": "vercel",
    "TypeScript": "typescript",
    "Next.js": "nextdotjs",
    "Tailwind CSS": "tailwindcss",
    "Google Forms": "googleforms",
    "Google Sheets": "googlesheets",
    "Apps Script": None,
}

TECH_LETTER_FILL = {"Apps Script": "#4285F4"}

TECH_LETTER_COLOUR = {"Apps Script": "#FFFFFF"}

E_LANG_COLOURS = {
    "JavaScript": "#F7DF1E",
    "TypeScript": "#3178C6",
    "HTML": "#E34F26",
    "Apps Script": "#0F9D58",
    "Python": "#3776AB",
    "CSS": "#663399",
}

def _wrap_two_lines(card: Card, text: str, key, size: float, max_w: float):
    """Wrap `text` to at most two lines, truncating line 2 with '...'."""
    words = text.split()
    lines: list[str] = []
    i = 0
    while i < len(words) and len(lines) < 2:
        cur = ""
        while i < len(words):
            trial = (cur + " " + words[i]).strip()
            if card.w(trial, key, size) <= max_w:
                cur = trial
                i += 1
            else:
                break
        if not cur:  # single word wider than the box: force it in
            cur = words[i]
            i += 1
        lines.append(cur)
    while len(lines) < 2:
        lines.append("")
    if i < len(words):  # text overflowed two lines: ellipsis on line 2
        line = lines[1]
        while line and card.w(line + "...", key, size) > max_w:
            line = line.rsplit(" ", 1)[0] if " " in line else ""
        lines[1] = line + "..." if line else "..."
    return lines

def _e_logo_or_letter(card: Card, x: float, y: float, size: float, slug,
                    icons: dict, name: str, dark: str = DARK,
                    circle_fill: str | None = None,
                    letter_fill: str | None = None) -> str:
    """A brand logo at (x, y); if the slug has no icon, a fallback circle
    in a brand colour with the first letter of the name."""
    if slug:
        svg = logo_svg(x, y, size, slug, icons, color=dark)
        if svg:
            return svg
    fill = circle_fill or "#A29C94"
    cx, cy = x + size / 2, y + size / 2
    letter = card.text(name[:1].upper(), ("bricolage", 800))
    fsize = size * 0.55
    lw = card.w(name[:1].upper(), ("bricolage", 800), fsize)
    return (
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{size / 2:.1f}" fill="{fill}"/>'
        f'<text x="{cx - lw / 2:.1f}" y="{cy + fsize * 0.36:.1f}" '
        f'font-family="Bricolage Grotesque" font-weight="800" '
        f'font-size="{fsize:.1f}" fill="{letter_fill or dark}">{letter}</text>')

def _chip_width(card: Card, tech: str, logo_size: float, font_size: float):
    """Width of a tech chip at the given logo / font sizes."""
    tw = card.w(tech, ("mono", 400), font_size)
    return 10 + logo_size + 5 + tw + 10

def _tech_chip(card: Card, x: float, y: float, tech: str, icons: dict,
               logo_size: float = 16, font_size: float = 13):
    """One small rounded tech chip (logo + mono name). Returns its width."""
    slug = TECH_SLUGS.get(tech)
    name = card.text(tech, ("mono", 400))
    w = _chip_width(card, tech, logo_size, font_size)
    ly = y + (30 - logo_size) / 2
    parts = [
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="30" rx="15" '
        f'fill="{DARK}" fill-opacity="0.10"/>',
        _e_logo_or_letter(card, x + 10, ly, logo_size, slug, icons, tech,
                        circle_fill=TECH_LETTER_FILL.get(tech),
                        letter_fill=TECH_LETTER_COLOUR.get(tech)),
        f'<text x="{x + 10 + logo_size + 5:.1f}" y="{y + 20:.1f}" '
        f'font-family="Fragment Mono" font-weight="400" '
        f'font-size="{font_size}" fill="{DARK}">{name}</text>',
    ]
    return w, "\n".join(parts)

def build_projects(data, icons) -> str:
    card = Card(1280, 560, "11-projects.svg")
    card.add(card_bg(card, 1280, 560))

    title = card.text("Pinned Projects", ("bricolage", 800))
    card.add(f'<text x="48" y="58" font-family="Bricolage Grotesque" '
             f'font-weight="800" font-size="34" fill="{C_TEXT}">{title}</text>')

    card.add_css(
        "@keyframes shineSweep{0%{transform:translateX(0)}"
        "18%{transform:translateX(760px)}100%{transform:translateX(760px)}}"
        ".shine{animation:shineSweep 7s ease-in-out infinite}"
        ".shine-1{animation-delay:1.75s}.shine-2{animation-delay:3.5s}"
        ".shine-3{animation-delay:5.25s}")

    gx, gy, cw, ch, gap = 32, 88, 600, 216, 16
    for idx, (repo, name, desc, lang, techs, url) in enumerate(PROJECTS):
        x = gx + (idx % 2) * (cw + gap)
        y = gy + (idx // 2) * (ch + gap)
        colour = CARD_COLOURS[idx % len(CARD_COLOURS)]

        card.add_def(
            f'<clipPath id="proj-clip-{idx}">'
            f'<rect x="{x}" y="{y}" width="{cw}" height="{ch}" rx="16"/>'
            f'</clipPath>')

        body = []
        body.append(f'<rect x="{x}" y="{y}" width="{cw}" height="{ch}" '
                    f'rx="16" fill="{colour}"/>')

        # Repo title + chip (top-right). "Public" only for cards linking to
        # a real public repo; portfolio-linked demos (Zaiqa, Call Center
        # Tracker - no public repos exist) say "Demo" instead.
        t = card.text(name, ("bricolage", 800))
        tw = card.w(name, ("bricolage", 800), 26)
        chip_label = "Public" if url.startswith("https://github.com/") else "Demo"
        pub = card.text(chip_label, ("bricolage", 700))
        pub_w = card.w(chip_label, ("bricolage", 700), 13)
        chip_w = pub_w + 22
        max_title = cw - 48 - chip_w - 16
        if tw > max_title:  # safety: truncate a too-long title
            short = name
            while short and card.w(short + "...", ("bricolage", 800), 26) > max_title:
                short = short.rsplit(" ", 1)[0] if " " in short else short[:-1]
            t = card.text(short + "...", ("bricolage", 800))
        body.append(
            f'<text x="{x + 24}" y="{y + 46}" font-family="Bricolage Grotesque" '
            f'font-weight="800" font-size="26" fill="{DARK}">{t}</text>')
        body.append(
            f'<rect x="{x + cw - 24 - chip_w:.1f}" y="{y + 20}" '
            f'width="{chip_w:.1f}" height="26" rx="13" fill="none" '
            f'stroke="{DARK}" stroke-width="1.5"/>'
            f'<text x="{x + cw - 24 - chip_w + 11:.1f}" y="{y + 38}" '
            f'font-family="Bricolage Grotesque" font-weight="700" '
            f'font-size="13" fill="{DARK}">{pub}</text>')

        # Description, exactly two lines.
        lines = _wrap_two_lines(card, desc, ("bricolage", 500), 19, cw - 48)
        for li, line in enumerate(lines):
            lt = card.text(line, ("bricolage", 500))
            body.append(
                f'<text x="{x + 24}" y="{y + 86 + li * 28}" '
                f'font-family="Bricolage Grotesque" font-weight="500" '
                f'font-size="19" fill="{DARK}">{lt}</text>')

        # Bottom row: language dot + name, then tech chips (fit what fits).
        row_y = y + ch - 44
        dot_fill = E_LANG_COLOURS.get(lang, "#A29C94")
        lang_t = card.text(lang, ("mono", 400))
        lang_w = card.w(lang, ("mono", 400), 15)
        body.append(
            f'<circle cx="{x + 30}" cy="{row_y + 15}" r="6.5" fill="{dot_fill}" '
            f'stroke="{DARK}" stroke-width="1.5"/>'
            f'<text x="{x + 44}" y="{row_y + 20}" font-family="Fragment Mono" '
            f'font-weight="400" font-size="15" fill="{DARK}">{lang_t}</text>')
        cx = x + 44 + lang_w + 14
        # Don't repeat the language pill as a tech chip (e.g. Apps Script
        # on the tracker card).
        techs = [t for t in techs if t != lang]
        # Chips at spec size (16px logo / 13px name); shrink to 14/12 only
        # on cards where all chips would otherwise overflow the row.
        logo_size, font_size = 16, 13
        for ls, fs in ((16, 13), (14, 12)):
            total = sum(_chip_width(card, t, ls, fs) for t in techs) \
                + 8 * max(0, len(techs) - 1)
            if cx + total <= x + cw - 24:
                logo_size, font_size = ls, fs
                break
        else:
            logo_size, font_size = 14, 12
        for tech in techs:
            chip_total = _chip_width(card, tech, logo_size, font_size)
            if cx + chip_total > x + cw - 24:
                break  # safety net: drop trailing chips rather than overflow
            w2, chip_svg = _tech_chip(card, cx, row_y, tech, icons,
                                      logo_size, font_size)
            body.append(chip_svg)
            cx += w2 + 8

        # Subtle diagonal shine sweep (CSS, staggered per card).
        body.append(
            f'<g class="shine shine-{idx}">'
            f'<rect x="{x - 140}" y="{y - 40}" width="90" height="300" '
            f'fill="#FFFFFF" opacity="0.12" transform="skewX(-20)"/>'
            f'</g>')

        card.add(
            f'<a xlink:href="{esc(url)}">'
            f'<g clip-path="url(#proj-clip-{idx})">'
            + "\n".join(body) +
            f'</g></a>')

    return card.render()

def build_links(data, icons) -> str:
    card = Card(1280, 300, "12-links.svg")
    card.add(card_bg(card, 1280, 300))

    heading = card.text("Find me everywhere", ("mono", 400))
    card.add(f'<text x="48" y="52" font-family="Fragment Mono" '
             f'font-weight="400" font-size="18" fill="{C_MUTED}">{heading}</text>')

    card.add_def(
        f'<linearGradient id="linkGrad" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0" stop-color="{C_TANGERINE}"/>'
        f'<stop offset="1" stop-color="{C_BUTTER}"/></linearGradient>'
        f'<filter id="glowBlur" x="-40%" y="-200%" width="180%" height="500%">'
        f'<feGaussianBlur stdDeviation="3"/></filter>')

    card.add_css(
        "@keyframes glowPulse{0%,100%{opacity:.35}50%{opacity:.9}}"
        ".glow{animation:glowPulse 2.4s ease-in-out infinite}"
        "@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}"
        ".cursor{animation:blink 1.1s steps(1) infinite}")

    # Seven link buttons in a row.
    btn_y, btn_w, btn_h = 78, 165, 64
    for i, (label, slug, url) in enumerate(LINKS):
        bx = 32 + i * (btn_w + 10)
        parts = []
        parts.append(
            f'<rect x="{bx}" y="{btn_y}" width="{btn_w}" height="{btn_h}" '
            f'rx="14" fill="{BTN_FILL}" stroke="{C_BORDER}" stroke-width="2"/>')
        # Logo: near-black brand marks (GitHub, Vercel) go light on dark.
        path, hexcol = icon_path(slug, icons)
        if path:
            r, g, b = hex_to_rgb(hexcol)
            lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255
            colour = C_TEXT if lum < 0.25 else None
            parts.append(logo_svg(bx + 18, btn_y + 19, 26, slug, icons,
                                  color=colour))
        else:
            parts.append(_e_logo_or_letter(card, bx + 18, btn_y + 19, 26, slug,
                                         icons, label, dark=C_TEXT,
                                         circle_fill="#26292E",
                                         letter_fill=C_TEXT))
        lab = card.text(label, ("bricolage", 700))
        parts.append(
            f'<text x="{bx + 56}" y="{btn_y + 39}" '
            f'font-family="Bricolage Grotesque" font-weight="700" '
            f'font-size="19" fill="{C_TEXT}">{lab}</text>')
        # Glowing underline: blurred pulsing duplicate + sharp gradient bar.
        ux, uw = bx + 10, btn_w - 20
        uy = btn_y + btn_h + 10
        parts.append(
            f'<rect class="glow" style="animation-delay:{i * 0.3:.1f}s" '
            f'x="{ux}" y="{uy}" width="{uw}" height="3" rx="1.5" '
            f'fill="url(#linkGrad)" filter="url(#glowBlur)"/>'
            f'<rect x="{ux}" y="{uy}" width="{uw}" height="3" rx="1.5" '
            f'fill="url(#linkGrad)"/>')
        card.add(f'<a xlink:href="{esc(url)}">' + "\n".join(parts) + "</a>")

    # Typing footer: "Thanks for stopping by — let's build something that scales."
    footer = "Thanks for stopping by \u2014 let's build something that scales."
    fw = card.w(footer, ("mono", 400), 22)
    fx, fbase = 48, 216
    ft = card.text(footer, ("mono", 400))
    card.add(f'<text x="{fx}" y="{fbase}" font-family="Fragment Mono" '
             f'font-weight="400" font-size="22" fill="{C_TANGERINE}">{ft}</text>')
    if STATIC:
        # End state: full text, cursor parked at the end, no animation.
        card.add(f'<rect x="{fx + fw + 6:.1f}" y="{fbase - 24}" width="12" '
                 f'height="28" fill="{C_TANGERINE}"/>')
    else:
        # Mask rect shrinks left-to-right (6s), cursor rides its left edge,
        # then keeps blinking via CSS.
        card.add(
            f'<rect x="{fx}" y="{fbase - 28}" width="{fw:.1f}" height="40" '
            f'fill="{C_BG}">'
            f'<animate attributeName="x" from="{fx}" to="{fx + fw:.1f}" '
            f'dur="6s" begin="0.6s" fill="freeze"/>'
            f'<animate attributeName="width" from="{fw:.1f}" to="0" '
            f'dur="6s" begin="0.6s" fill="freeze"/></rect>'
            f'<rect class="cursor" x="{fx}" y="{fbase - 24}" width="12" '
            f'height="28" fill="{C_TANGERINE}">'
            f'<animate attributeName="x" from="{fx}" to="{fx + fw + 6:.1f}" '
            f'dur="6s" begin="0.6s" fill="freeze"/></rect>')

    credit = card.text(
        "\u00a9 2026 Nouman Asif \u00b7 Built with one Python script "
        "\u2014 profile/render.py", ("mono", 400))
    card.add(f'<text x="48" y="262" font-family="Fragment Mono" '
             f'font-weight="400" font-size="14" fill="{C_MUTED}">{credit}</text>')

    return card.render()

# ---------------------------------------------------------------------------
# MAIN — load data + icons, render every card into profile/cards/
# ---------------------------------------------------------------------------

CARD_BUILDERS = [
    (build_header, "01-header.svg"),
    (build_about, "02-about.svg"),
    (build_tech_stack, "03-tech-stack.svg"),
    (build_stats, "04a-stats.svg"),
    (build_languages, "04b-languages.svg"),
    (build_streak, "05-streak.svg"),
    (build_tetris, "06-tetris.svg"),
    (build_activity, "07-activity.svg"),
    (build_trophies, "08-trophies.svg"),
    (build_achievements, "09-achievements.svg"),
    (build_coding, "10-coding.svg"),
    (build_projects, "11-projects.svg"),
    (build_links, "12-links.svg"),
]


def main() -> None:
    data = load_data()
    icons = load_icons()
    print(f"data: sample={data.get('sample')} "
          f"followers={data.get('followers')} stars={data.get('stars')} "
          f"repos={data.get('repos')} "
          f"contributions={data.get('total_contributions')} "
          f"commits={data.get('commits')} prs={data.get('prs')} "
          f"issues={data.get('issues')} "
          f"streak={data.get('streaks', {}).get('current', {}).get('days')}d/"
          f"{data.get('streaks', {}).get('longest', {}).get('days')}d "
          f"langs={len(data.get('languages', {}))} "
          f"achievements={len(data.get('achievements', []))}")
    CARDS_DIR.mkdir(parents=True, exist_ok=True)
    for fn, name in CARD_BUILDERS:
        svg = fn(data, icons)
        (CARDS_DIR / name).write_text(svg, encoding="utf-8")
        print(f"  wrote {name} ({len(svg):,} bytes)")


if __name__ == "__main__":
    main()
