#!/usr/bin/env python3
"""Rebuilds the profile page from the control panel at the top of README.md.

Reads the [x] / [ ] switches, pulls live numbers from GitHub, draws the panels
into assets/dark and assets/light, and rewrites the part of README.md between
the PAGE markers. Standard library only.

Run locally:  GH_TOKEN=$(gh auth token -u Ankith-Codes) python3 scripts/build.py
In CI:        .github/workflows/profile.yml (every push to README.md, and daily)
"""

import json
import math
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from html import escape
from pathlib import Path

LOGIN = "Ankith-Codes"
ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
ICON_CACHE = ROOT / "scripts" / "icons.json"
GIF = "assets/hero.gif"

# ---------------------------------------------------------------- your words

HEADINGS = {  # section: (small label, title, line under it or "")
    "about me": ("WHO I AM", "About me", ""),
    "current focus": ("NOW", "Current focus", ""),
    "tech stack": ("TOOLKIT", "Tech stack", "Chosen for the problem, not the trend."),
    "activity": ("ACTIVITY", "Shipping ideas by night", "Contributions over the past year, refreshed daily."),
    "contact": ("CONTACT", "Let's build something", "Got an idea that needs an AI stack? Send me a message."),
}
ABOUT = [  # **bright** words stand out from the grey text
    "AI Stack Developer focused on engineering intelligent systems across **Agentic AI, multi-agent architectures, "
    "LLM-powered applications, and full-stack software**. I work across the AI application lifecycle—from orchestration, "
    "retrieval and model integration to backend services, infrastructure and deployment.",
    "My engineering approach combines **end-to-end delivery, architecture-led design, production-minded engineering, "
    "continuous experimentation, and problem-driven development**. I enjoy exploring emerging AI capabilities and "
    "translating them into reliable, maintainable software systems.",
]
FOCUS = [
    ("Agentic architectures", "Advanced multi-agent architectures, autonomous agent orchestration, MCP and A2A ecosystems."),
    ("LLM and knowledge systems", "Advanced RAG, local LLMs, multi-model routing, multimodal AI, and knowledge retrieval."),
    ("Production AI", "AI infrastructure and deployment, LLM evaluation and observability, guardrails, reliability, and model adaptation."),
    ("Research and experimentation", "Fine-tuning, LoRA / QLoRA, model optimisation, and emerging AI research."),
]
# -------------------------------------------------------------------- colors

THEMES = {
    "dark": {"text": "#F2F2F2", "muted": "#8F8F8F", "faint": "#6E6E6E", "top": "#050505", "bottom": "#000000",
             "border": "#1C1C1C", "chip": "#0A0A0A", "chip_border": "#242424", "tint": "#FFFFFF", "tint_opacity": 0.07,
             "accent": "#0A7CFF", "heat": ["#111111", "#0A2447", "#0A4288", "#0A5FC4", "#0A7CFF"]},
    "light": {"text": "#111111", "muted": "#6B6B6B", "faint": "#8A8A8A", "top": "#FFFFFF", "bottom": "#FAFAFA",
              "border": "#E4E4E7", "chip": "#FFFFFF", "chip_border": "#E4E4E7", "tint": "#000000", "tint_opacity": 0.05,
              "accent": "#0A6CFF", "heat": ["#EFEFF1", "#CBE1FF", "#86BBFF", "#0A7CFF", "#0A48B0"]},
}

# ------------------------------------------------------------- control panel


def read_panel(text):
    """{'SECTIONS': [('gif', True, None), ...], ...} from the first comment in the README."""
    match = re.search(r"<!--(.*?)-->", text, re.S)
    if not match or "CONTROL PANEL" not in match.group(1):
        sys.exit("README.md must start with the CONTROL PANEL comment")
    panel, group = {"INTRO": [], "LEFT CARD": []}, None
    for line in match.group(1).splitlines():
        line = line.strip()
        switch = re.match(r"\[\s*([xX]?)\s*\]\s*(.+)", line)
        if re.fullmatch(r"(SECTIONS|INTRO|LEFT CARD|STATS|CONTACT|STACK: .+)", line):
            group = line
            panel[group] = []
        elif group in ("INTRO", "LEFT CARD"):
            panel[group].append(line)
        elif switch and group:
            name, _, value = (part.strip() for part in switch.group(2).partition(" = "))
            panel[group].append((name, bool(switch.group(1)), value or None))
    missing = {"SECTIONS", "STATS", "CONTACT"} - panel.keys()
    if missing:
        sys.exit(f"control panel is missing: {', '.join(sorted(missing))}")
    return panel


def repair_arrows(text):
    """An arrow typed as --> or ---> inside the control panel would end its comment early and show it to visitors."""
    panel, end, rest = text.partition("\n-->\n")
    return re.sub(r"--+>", "->", panel) + end + rest


def read_card(lines):
    """[(kind, text), ...]: '# ' starts a heading, '- ' a point, anything else is text. A blank line ends a paragraph."""
    items, previous = [], ""
    for line in lines:
        if line.startswith("# "):
            items.append(("heading", line[2:].strip()))
        elif re.match(r"[-*•] ", line):
            items.append(("point", line[2:].strip()))
        elif line and previous and items[-1][0] != "heading":
            items[-1] = (items[-1][0], f"{items[-1][1]} {line}")
        elif line:
            items.append(("text", line))
        previous = line
    return items


def enabled(panel, group):
    return [(name, value) for name, on, value in panel[group] if on]


# --------------------------------------------------------------- GitHub data

QUERY = """query($login: String!, $prs: String!, $merged: String!, $issues: String!) {
  prs: search(query: $prs, type: ISSUE) { issueCount }
  merged: search(query: $merged, type: ISSUE) { issueCount }
  issues: search(query: $issues, type: ISSUE) { issueCount }
  user(login: $login) {
    followers { totalCount }
    repositoriesContributedTo(privacy: PUBLIC, contributionTypes: [COMMIT, ISSUE, PULL_REQUEST, REPOSITORY]) { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) { nodes { stargazerCount } }
    contributionsCollection {
      commitContributionsByRepository(maxRepositories: 100) { repository { isPrivate } contributions { totalCount } }
      pullRequestReviewContributionsByRepository(maxRepositories: 100) { repository { isPrivate } contributions { totalCount } }
      contributionCalendar { totalContributions weeks { contributionDays { contributionCount weekday } } }
    }
  }
}"""


def fetch(url, data=None, headers=None):
    request = urllib.request.Request(url, data=data, headers={"User-Agent": "profile-readme", **(headers or {})})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode()


def github_data():
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        sys.exit("set GITHUB_TOKEN or GH_TOKEN")
    author = f"author:{LOGIN} is:public"
    body = {"query": QUERY, "variables": {"login": LOGIN, "prs": f"{author} is:pr",
                                          "merged": f"{author} is:pr is:merged", "issues": f"{author} is:issue"}}
    payload = json.loads(fetch("https://api.github.com/graphql", json.dumps(body).encode(),
                               {"Authorization": f"bearer {token}"}))
    if "errors" in payload:
        sys.exit(f"GitHub returned errors: {payload['errors']}")
    return payload["data"]


def public_total(rows):
    return sum(row["contributions"]["totalCount"] for row in rows if not row["repository"]["isPrivate"])


def grade(commits, prs, issues, reviews, stars, followers):
    """The rank formula of github-readme-stats: (grade, share of the ring to fill)."""
    def fast(x):
        return 1 - 2 ** -x

    def slow(x):
        return x / (1 + x)

    score = (2 * fast(commits / 250) + 3 * fast(prs / 50) + fast(issues / 25) + fast(reviews / 2)
             + 4 * slow(stars / 50) + slow(followers / 10)) / 12
    percentile = 100 * (1 - score)
    for limit, name in ((1, "S"), (12.5, "A+"), (25, "A"), (37.5, "A-"), (50, "B+"), (62.5, "B"), (75, "B-"), (87.5, "C+")):
        if percentile <= limit:
            return name, score
    return "C", score


def numbers(data):
    user, year = data["user"], data["user"]["contributionsCollection"]
    commits = public_total(year["commitContributionsByRepository"])
    prs, issues = data["prs"]["issueCount"], data["issues"]["issueCount"]
    values = {
        "pull requests": (prs, "Pull requests", "all time"),
        "merged": (data["merged"]["issueCount"], "Merged", "all time"),
        "commits": (commits, "Commits", "past year"),
        "issues": (issues, "Issues", "all time"),
        "contributed to": (user["repositoriesContributedTo"]["totalCount"], "Contributed to", "past year"),
    }
    rank = grade(commits, prs, issues, public_total(year["pullRequestReviewContributionsByRepository"]),
                 sum(repo["stargazerCount"] for repo in user["repositories"]["nodes"]), user["followers"]["totalCount"])
    return values, rank, year["contributionCalendar"]


# --------------------------------------------------------------------- icons

# Names whose Simple Icons slug is not just the name in lower case.
SLUGS = {"bash": "gnubash", "mcp": "modelcontextprotocol", "rxjs": "reactivex", "tailwind": "tailwindcss",
         "email": "gmail", "portfolio": "googlechrome", "website": "googlechrome", "c#": "csharp", "argo cd": "argo",
         "openai api": "openai", "openai codex": "openai", "anthropic api": "anthropic", "mistral api": "mistralai",
         "aws": "amazonwebservices", "azure": "microsoftazure", "vs code": "visualstudiocode", "pip": "pypi",
         "docker compose": "docker", "pgvector": "postgresql"}


def slug_for(name):
    key = name.lower()
    plain = key.replace("+", "plus").replace("#", "sharp").replace(".", "dot").replace("&", "and")
    return SLUGS.get(key) or re.sub(r"[^a-z0-9]", "", plain)


def load_icon(name, cache):
    """{"path", "color"}, or None when Simple Icons has no such logo. Finds are cached in icons.json.
    A logo with several colors is stored there by hand as {"view": [x, y, width, height], "paths": [[path, color], ...]},
    plus "defs" when a color is a gradient."""
    slug = slug_for(name)
    if slug not in cache:
        try:
            svg = fetch(f"https://cdn.simpleicons.org/{urllib.parse.quote(slug)}")
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
            print(f"no logo found for {name!r} (tried {slug!r}); it is shown without one")
            return None
        cache[slug] = {"path": re.search(r'<path d="([^"]+)"', svg).group(1),
                       "color": re.search(r'<svg fill="(#[0-9A-Fa-f]{6})"', svg).group(1)}
    return cache[slug]


def luminance(color):
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def draw_icon(icon, x, y, size, theme, background):
    """A logo in its brand color, or in the text color when the brand color would vanish on the background."""
    if "paths" in icon:
        left, top, w, h = icon["view"]
        scale = size / max(w, h)
        paths = "".join(f'<path d="{path}" fill="{color}"/>' for path, color in icon["paths"])
        return (f'<g transform="translate({x + (size - w * scale) / 2:.2f},{y + (size - h * scale) / 2:.2f}) '
                f'scale({scale:.4f}) translate({-left},{-top})">{icon.get("defs", "")}{paths}</g>')
    path, color = icon["path"], icon["color"]
    low, high = sorted((luminance(color), luminance(background)))
    if (high + 0.05) / (low + 0.05) < 1.9 and color.upper() != "#F7DF1E":
        color = "#111111" if luminance(background) > 0.5 else "#F2F2F2"
    return f'<g transform="translate({x:.1f},{y:.1f}) scale({size / 24:.4f})"><path d="{path}" fill="{color}"/></g>'


# ------------------------------------------------------------------- drawing

FONTS = json.loads((ROOT / "scripts" / "fonts" / "geist.json").read_text())
EMOJI = "'Segoe UI Emoji','Apple Color Emoji','Noto Color Emoji'"
FALLBACK = {"R": f"'Segoe UI',Helvetica,Arial,{EMOJI},sans-serif", "J": "Consolas,Menlo,monospace"}


def width(text, font, size, spacing=0.0):
    table = FONTS[font]["widths"]

    def share(char):
        if char in "\ufe0f\u200d":  # invisible parts of an emoji
            return 0
        return table.get(char, 1.3 if ord(char) >= 0x2190 else 0.62)

    return sum(share(char) * size + spacing for char in text)


def label(x, y, text, font, size, color, spacing=0.0, anchor="start"):
    return (f'<text x="{x:.1f}" y="{y:.1f}" class="{font}" font-size="{size}" fill="{color}" '
            f'letter-spacing="{spacing}" text-anchor="{anchor}">{escape(text)}</text>')


def svg(w, h, body, fonts):
    faces = "".join(f"@font-face{{font-family:'{f}';src:url(data:font/woff2;base64,{FONTS[f]['woff2']}) format('woff2')}}"
                    f".{f}{{font-family:'{f}',{FALLBACK.get(f, FALLBACK['R'])}}}" for f in fonts)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none">'
            f'<style>text{{text-rendering:geometricPrecision}}{faces}</style>{body}</svg>\n')


def surface(x, y, w, h, radius, theme, key):
    """The panel background: a vertical fade, a soft light from the top left and a thin bright top edge."""
    tint, opacity = theme["tint"], theme["tint_opacity"]
    return (f'<defs><linearGradient id="f{key}" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{theme["top"]}"/>'
            f'<stop offset="1" stop-color="{theme["bottom"]}"/></linearGradient>'
            f'<radialGradient id="l{key}" cx="0.15" cy="0" r="0.8"><stop stop-color="{tint}" stop-opacity="{opacity * 0.85:.3f}"/>'
            f'<stop offset="1" stop-color="{tint}" stop-opacity="0"/></radialGradient></defs>'
            f'<rect x="{x + 0.5}" y="{y + 0.5}" width="{w - 1}" height="{h - 1}" rx="{radius}" fill="url(#f{key})" stroke="{theme["border"]}"/>'
            f'<rect x="{x + 0.5}" y="{y + 0.5}" width="{w - 1}" height="{h - 1}" rx="{radius}" fill="url(#l{key})"/>'
            f'<path d="M{x + radius} {y + 1.5}H{x + w - radius}" stroke="{tint}" stroke-opacity="{opacity}"/>')


def rich_text(x, y, text, size, leading, room, theme):
    """Wrapped grey text with **bright** parts. Returns the drawing and the y of the last line."""
    lines, line, used, space = [], [], 0.0, width(" ", "R", size)
    pieces = [(word, bright % 2 == 1) for bright, part in enumerate(text.split("**")) for word in re.findall(r"\s+|\S+", part)]
    words, word = [], []
    for piece, bright in pieces + [(" ", False)]:
        if piece.isspace():
            words += [word] if word else []
            word = []
        else:
            word.append((piece, bright))
    for word in words:
        w = sum(width(piece, "S" if bright else "R", size) for piece, bright in word)
        if line and used + space + w > room:
            lines.append(line)
            line, used = [], 0.0
        used += w + (space if line else 0)
        line.append(word)
    out = []
    for i, line in enumerate(lines + [line]):
        spans = "".join(f'<tspan class="{"S" if bright else "R"}" fill="{theme["text" if bright else "muted"]}">'
                        f'{" " if n and not k else ""}{escape(piece)}</tspan>'
                        for n, word in enumerate(line) for k, (piece, bright) in enumerate(word))
        out.append(f'<text x="{x}" y="{y + i * leading:.1f}" font-size="{size}" xml:space="preserve">{spans}</text>')
    return "".join(out), y + (len(out) - 1) * leading


# Every panel is drawn 1200 wide, and again 600 wide with larger text for phones.


def arrow_line(center, y, text, size, room, theme):
    """One centered line in which -> becomes a blue arrow. It shrinks until it fits, so it never wraps."""
    parts = [part.strip() for part in re.split(r"[-=]+>|→", text)]
    while True:
        arrow, gap = 1.9 * size, 0.6 * size
        total = sum(width(part, "R", size) for part in parts) + (len(parts) - 1) * (arrow + 2 * gap)
        if total <= room or size <= 10:
            break
        size -= 0.5
    if len(parts) == 1:
        return label(center, y, parts[0], "R", size, theme["muted"], 0, "middle")
    x, middle, tip, body = center - total / 2, y - 0.33 * size, 0.27 * size, []
    for i, part in enumerate(parts):
        if i:
            end = x + gap + arrow
            body.append(f'<path d="M{x + gap:.1f} {middle:.1f}H{end:.1f}m{-tip:.1f} {-tip:.1f}l{tip:.1f} {tip:.1f}l{-tip:.1f} {tip:.1f}" '
                        f'stroke="{theme["accent"]}" stroke-width="{size / 12:.1f}" stroke-linecap="round" stroke-linejoin="round"/>')
            x = end + gap
        w = width(part, "R", size)
        body.append(label(x + w / 2, y, part, "R", size, theme["muted"], 0, "middle"))
        x += w
    return "".join(body)


def intro(title, lines, theme, w):
    big, small, leading, room = (56, 23, 36, 1120) if w == 1200 else (44, 26, 40, 560)
    while width(title, "M", big, -0.035 * big) > room and big > 20:
        big -= 1
    body = label(w / 2, 76, title, "M", big, theme["text"], -0.035 * big, "middle")
    for i, line in enumerate(lines):
        body += arrow_line(w / 2, 130 + i * leading, line, small, room, theme)
    return svg(w, 130 + len(lines) * leading, body, "MR")


def heading(section, theme, w):
    pill, title, line = HEADINGS[section]
    pw = width(pill, "J", 11.5, 1.2) + 30
    body = (f'<rect x="{(w - pw) / 2:.1f}" y="14" width="{pw:.1f}" height="26" rx="13" fill="{theme["bottom"]}" stroke="{theme["border"]}"/>'
            + label(w / 2 + 0.6, 31, pill, "J", 11.5, theme["muted"], 1.2, "middle")
            + label(w / 2, 98, title, "M", 46, theme["text"], -1.6, "middle"))
    if line:
        body += label(w / 2, 136, line, "R", 17 if w == 1200 else 20, theme["muted"], 0, "middle")
    return svg(w, 170 if line else 136, body, "JMR")


def about(theme, w):
    size, leading, pad = (18, 30, 36) if w == 1200 else (22, 34, 32)
    body, y = [], pad + size
    for paragraph in ABOUT:
        drawing, y = rich_text(pad, y, paragraph, size, leading, w - 2 * pad, theme)
        body.append(drawing)
        y += leading + 16
    h = round(y - leading - 16 + pad)
    return svg(w, h, surface(0, 0, w, h, 22, theme, "a") + "".join(body), "RS")


def focus(theme, w):
    columns, card = (2, 590) if w == 1200 else (1, 600)
    head, size, leading = (19, 15, 24) if w == 1200 else (25, 21, 31)
    texts = [rich_text(28, 54 + leading + 10, line, size, leading, card - 56, theme) for _, line in FOCUS]
    h = round(max(last for _, last in texts) + 34)
    body = []
    for i, ((title, _), (drawing, _)) in enumerate(zip(FOCUS, texts)):
        body.append(f'<g transform="translate({i % columns * 610},{i // columns * (h + 20)})">{surface(0, 0, card, h, 18, theme, i)}'
                    f'{label(28, 54, title, "S", head, theme["text"], -0.4)}{drawing}</g>')
    return svg(w, math.ceil(len(FOCUS) / columns) * (h + 20) - 20, "".join(body), "RS")


def card_body(items, size, room, theme):
    """The card's text at one font size. Returns the drawing and the y of the last line."""
    x, y, previous, body = 28, 28 - 0.45 * size, None, []
    step = {("heading", None): 1.8, ("text", None): 1.6, ("point", None): 1.6, ("text", "heading"): 2, ("point", "heading"): 2.1,
            ("point", "point"): 1.85}
    for kind, text in items:
        y += step.get((kind, previous), 2.8 if kind == "heading" else 2) * size
        if kind == "heading":
            drawing, y = label(x, y, text, "S", round(size * 1.2, 1), theme["text"], -0.5), y
        elif kind == "point":
            body.append(f'<circle cx="{x + 4}" cy="{y - size * 0.34:.1f}" r="3" fill="{theme["accent"]}"/>')
            drawing, y = rich_text(x + 20, y, text, size, 1.4 * size, room - 20, theme)
        else:
            drawing, y = rich_text(x, y, text, size, 1.53 * size, room, theme)
        body.append(drawing)
        previous = kind
    return "".join(body), y


def short(items, theme, gap):
    """The left 40% of the side by side layout: exactly as tall as the 16:9 GIF next to it, with the gap built in.
    The text takes the largest size that fits."""
    h, card = 406, 480 - gap
    for half_points in range(42, 25, -1):
        body, last = card_body(items, half_points / 2, card - 56, theme)
        if last <= h - 28:
            return svg(480, h, surface(0, 0, card, h, 18, theme, "s") + body, "RS")
    sys.exit("LEFT CARD has too much text to fit next to the GIF. Shorten it a little")


def tech_stack(groups, icons, theme, w):
    phone = w == 600
    size, tall, pad = (19, 46, 24) if phone else (14, 36, 32)
    left = pad if phone else max(190, 32 + max(width(group, "J", 12, 1.2) for group, _ in groups) + 24)
    body, y = [], 28
    for i, (group, names) in enumerate(groups):
        if i:
            body.append(f'<rect x="{pad}" y="{y - 14}" width="{w - 2 * pad}" height="1" fill="{theme["border"]}"/>')
        body.append(label(pad, y + (16 if phone else 23), group, "J", 16 if phone else 12, theme["muted"], 1.2))
        y += 34 if phone else 0
        x = left
        for name in names:
            icon = icons.get(name)
            chip = width(name, "M", size) + 28 + (size + 10 if icon else 0)
            if x > left and x + chip > w - pad:
                x, y = left, y + tall + 10
            body.append(f'<rect x="{x + 0.5:.1f}" y="{y + 0.5}" width="{chip:.1f}" height="{tall}" rx="10" '
                        f'fill="{theme["chip"]}" stroke="{theme["chip_border"]}"/>')
            if icon:
                body.append(draw_icon(icon, x + 14, y + (tall - size - 2) / 2 + 0.5, size + 2, theme, theme["chip"]))
            body.append(label(x + 14 + (size + 10 if icon else 0), y + tall / 2 + size * 0.36 + 0.5, name, "M", size, theme["text"]))
            x += chip + 10
        y += tall + 26
    h = y + 3
    return svg(w, h, surface(0, 0, w, h, 22, theme, "t") + "".join(body), "JM")


def heatmap(calendar, theme):
    weeks = calendar["weeks"][-53:]
    step = 1136 / len(weeks)
    cell = step - 4

    def level(count):
        return sum(count >= limit for limit in (1, 3, 6, 10))

    body = [surface(0, 0, 1200, 250, 22, theme, "h")]
    for column, week in enumerate(weeks):
        for day in week["contributionDays"]:
            body.append(f'<rect x="{32 + column * step:.1f}" y="{32 + day["weekday"] * step:.1f}" width="{cell:.1f}" '
                        f'height="{cell:.1f}" rx="3.5" fill="{theme["heat"][level(day["contributionCount"])]}"/>')
    y = 32 + 7 * step + 30
    body.append(label(32, y, f'{calendar["totalContributions"]:,} contributions in the past year', "J", 13, theme["muted"]))
    body.append(label(1168, y, "More", "J", 13, theme["faint"], 0, "end"))
    for i, color in enumerate(theme["heat"]):
        body.append(f'<rect x="{1040 + i * 17}" y="{y - 10:.1f}" width="11" height="11" rx="3" fill="{color}"/>')
    body.append(label(1030, y, "Less", "J", 13, theme["faint"], 0, "end"))
    return svg(1200, 250, "".join(body), "J")


# Lucide icons (ISC license), on a 24 by 24 grid.
STAT_ICONS = {
    "pull requests": '<circle cx="18" cy="18" r="3"/><circle cx="6" cy="6" r="3"/><path d="M13 6h3a2 2 0 0 1 2 2v7"/><path d="M6 9v12"/>',
    "merged": '<circle cx="18" cy="18" r="3"/><circle cx="6" cy="6" r="3"/><path d="M6 21V9a9 9 0 0 0 9 9"/>',
    "commits": '<circle cx="12" cy="12" r="3"/><path d="M3 12h6"/><path d="M15 12h6"/>',
    "issues": '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="1"/>',
    "contributed to": '<path d="M10 2v8l3-3 3 3V2"/><path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H19a1 1 0 0 1 1 1v18a1 1 0 0 1-1 1H6.5a1 1 0 0 1 0-5H20"/>',
}


def stat_icon(name, x, y, size, theme):
    return (f'<g transform="translate({x:.1f},{y:.1f}) scale({size / 24:.3f})" stroke="{theme["accent"]}" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round">{STAT_ICONS[name]}</g>')


def ring(cx, cy, r, rank, theme, w, h):
    name, share = rank
    around = 2 * math.pi * r
    halos = "".join(f'<circle cx="{cx}" cy="{cy}" r="{r + gap}" stroke="{theme["tint"]}" stroke-opacity="{theme["tint_opacity"]}"/>'
                    for gap in (26, 52, 78))
    return (f'<clipPath id="edge"><rect width="{w}" height="{h}" rx="22"/></clipPath><g clip-path="url(#edge)">{halos}</g>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" stroke="{theme["border"]}" stroke-width="8"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" stroke="{theme["accent"]}" stroke-width="8" stroke-linecap="round" '
            f'stroke-dasharray="{share * around:.1f} {around:.1f}" transform="rotate(-90 {cx} {cy})"/>'
            + label(cx, cy + 8, name, "S", round(r * 0.62), theme["text"], -1, "middle")
            + label(cx, cy + 30, "RANK", "J", 11.5, theme["muted"], 1.2, "middle"))


def totals_wide(stats, rank, theme):
    body = [surface(0, 0, 1200, 236, 22, theme, "o")]
    column = (860 if rank else 1104) / max(len(stats), 1)
    for i, (name, (value, title, period)) in enumerate(stats):
        x = 48 + i * column
        if i:
            body.append(f'<rect x="{x - 24:.1f}" y="48" width="1" height="140" fill="{theme["border"]}"/>')
        body += [stat_icon(name, x, 46, 24, theme),
                 label(x - 2, 130, f"{value:,}", "S", 48 if value < 10000 else 38, theme["text"], -1.6),
                 label(x, 161, title, "R", 17, theme["muted"]),
                 label(x, 184, period, "J", 12.5, theme["faint"])]
    if rank:
        body.append(ring(1052 if stats else 600, 118, 62, rank, theme, 1200, 236))
    return svg(1200, 236, "".join(body), "JRS")


def totals_narrow(stats, rank, theme):
    """The same totals as a list, for phones."""
    h = max(76 + 44 * len(stats), 220 if rank else 0)
    body = [surface(0, 0, 600, h, 22, theme, "o")]
    top = (h - 44 * len(stats)) / 2
    for i, (name, (value, title, period)) in enumerate(stats):
        y = top + 28 + i * 44
        body += [stat_icon(name, 36, y - 16, 21, theme), label(72, y, title, "R", 19, theme["muted"]),
                 label(352 if rank else 564, y, f"{value:,}", "S", 20, theme["text"], 0, "end")]
        if period != "all time":
            body.append(label(72 + width(title, "R", 19) + 8, y, period, "J", 13, theme["faint"]))
    if rank:
        body.append(ring(486 if stats else 300, h / 2, 58, rank, theme, 600, h))
    return svg(600, h, "".join(body), "JRS")


def button(name, icon, theme, primary):
    """A contact pill. The first one is inverted so it stands out."""
    fill, ink = (theme["text"], theme["bottom"]) if primary else (theme["bottom"], theme["text"])
    w = round(width(name, "M", 15) + (68 if icon else 44))
    body = f'<rect x="0.5" y="0.5" width="{w - 1}" height="45" rx="22.5" fill="{fill}" stroke="{fill if primary else theme["border"]}"/>'
    if icon:
        body += draw_icon(icon, 22, 15, 16, theme, fill)
    return svg(w, 46, body + label(46 if icon else 22, 28, name, "M", 15, ink), "M")


# ---------------------------------------------------------------------- page


def picture(file, alt, size='width="100%"', phone=None, phone_size=""):
    small = ""
    if phone:
        small = (f'<source media="(prefers-color-scheme: dark) and (max-width: 700px)" {phone_size}srcset="./assets/dark/{phone}">'
                 f'<source media="(max-width: 700px)" {phone_size}srcset="./assets/light/{phone}">')
    return (f'<picture>{small}<source media="(prefers-color-scheme: dark)" srcset="./assets/dark/{file}">'
            f'<img src="./assets/light/{file}" {size} alt="{escape(alt)}"></picture>')


def build():
    text = repair_arrows(README.read_text())
    start, end = "<!-- PAGE:START -->", "<!-- PAGE:END -->"
    if text.count(start) != 1 or text.count(end) != 1:
        sys.exit("README.md must keep one PAGE:START and one PAGE:END marker")
    panel = read_panel(text)
    sections = {name.lower() for name, _ in enabled(panel, "SECTIONS")}
    unknown = {name.lower() for name, _, _ in panel["SECTIONS"]} - {"intro", "gif", "side by side", *HEADINGS}
    unknown |= {name.lower() for name, _, _ in panel["STATS"]} - {"heatmap", "rank", *STAT_ICONS}
    if unknown:
        sys.exit(f"unknown switch in SECTIONS or STATS: {', '.join(sorted(unknown))}")

    cache = json.loads(ICON_CACHE.read_text()) if ICON_CACHE.exists() else {}
    files, blocks = {}, []

    def panel_image(name, alt, draw, phone=None, **options):
        """Draws one image per theme, plus a phone version when given one, and returns its HTML."""
        for theme_name, theme in THEMES.items():
            files[f"{theme_name}/{name}.svg"] = draw(theme)
            if phone:
                files[f"{theme_name}/{name}-phone.svg"] = phone(theme)
        return picture(f"{name}.svg", alt, phone=f"{name}-phone.svg" if phone else None, **options)

    def both(name, alt, draw):
        return panel_image(name, alt, lambda theme: draw(theme, 1200), lambda theme: draw(theme, 600))

    def add(section, *images):
        title = both(f"title-{section.replace(' ', '-')}", HEADINGS[section][1], lambda theme, w: heading(section, theme, w))
        blocks.append("\n\n".join([title, *images]))

    if "intro" in sections:
        title = next((line[2:].strip() for line in panel["INTRO"] if line.startswith("# ")), "")
        lines = [line for line in panel["INTRO"] if line and not line.startswith("# ")]
        if not title:
            sys.exit("INTRO needs a line that starts with '# ', such as: # Hey, I'm Ankith")
        blocks.append(both("intro", ". ".join([title, *lines]).replace("->", "→"), lambda theme, w: intro(title, lines, theme, w)))

    gif_alt = "Pixel art of a developer coding at night above a city"
    has_gif = (ROOT / GIF).exists()
    if not has_gif and sections & {"gif", "side by side"}:
        print(f"{GIF} does not exist, so the GIF is left out")
    if "side by side" in sections and has_gif:
        items = read_card(panel["LEFT CARD"])
        if not items:
            sys.exit("LEFT CARD is empty. Write some text under it, or switch side by side off")
        card = panel_image("short", " ".join(f"{text}:" if kind == "heading" else f"{text}." if kind == "point" else text
                                             for kind, text in items).replace("**", ""),
                           lambda theme: short(items, theme, 14), lambda theme: short(items, theme, 0),
                           size='width="39.9%"', phone_size='width="100%" ')
        blocks.append(f'{card}<picture><source media="(max-width: 700px)" width="100%" srcset="./{GIF}">'
                      f'<img src="./{GIF}" width="60%" alt="{gif_alt}"></picture>')
    else:
        if "gif" in sections and has_gif:
            blocks.append(f'<img src="./{GIF}" width="100%" alt="{gif_alt}">')
        if "about me" in sections:
            add("about me", both("about", " ".join(ABOUT).replace("**", ""), about))
        if "current focus" in sections:
            add("current focus", both("focus", " ".join(f"{title}: {line}" for title, line in FOCUS), focus))

    groups = [(group.split(": ", 1)[1], [name for name, _ in enabled(panel, group)])
              for group in panel if group.startswith("STACK: ")]
    groups = [(group, names) for group, names in groups if names]
    if "tech stack" in sections and groups:
        icons = {name: load_icon(name, cache) for _, names in groups for name in names}
        add("tech stack", both("stack", ", ".join(icons), lambda theme, w: tech_stack(groups, icons, theme, w)))

    switches = [name.lower() for name, _ in enabled(panel, "STATS")]
    if "activity" in sections and switches:
        values, rank, calendar = numbers(github_data())
        rank = rank if "rank" in switches else None
        stats = [(name, values[name]) for name in switches if name in values]
        images = []
        if "heatmap" in switches:
            images.append(panel_image("heatmap", f'{calendar["totalContributions"]:,} contributions in the past year',
                                      lambda theme: heatmap(calendar, theme)))
        if stats or rank:
            alt = ", ".join([f"{title}: {value:,}" for _, (value, title, _) in stats] + ([f"rank {rank[0]}"] if rank else []))
            images.append(panel_image("totals", alt, lambda theme: totals_wide(stats, rank, theme),
                                      lambda theme: totals_narrow(stats, rank, theme)))
        add("activity", *images)

    links = enabled(panel, "CONTACT")
    if "contact" in sections and links:
        buttons = []
        for i, (name, url) in enumerate(links):
            if not url or not re.match(r"(https://|mailto:)", url):
                sys.exit(f"CONTACT: {name} needs ' = https://...' or ' = mailto:...' after its name")
            icon = load_icon(name, cache)
            image = panel_image(f"link-{slug_for(name)}", name,
                                lambda theme: button(name, icon, theme, i == 0), size='height="46"')
            buttons.append(f'<a href="{escape(url)}">{image}</a>')
        add("contact", "&nbsp;".join(buttons))

    # Everything above succeeded, so only now touch the disk.
    for theme_name in THEMES:
        folder = ROOT / "assets" / theme_name
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("*.svg"):
            if f"{theme_name}/{old.name}" not in files:
                old.unlink()
    for file, content in files.items():
        (ROOT / "assets" / file).write_text(content)
    ICON_CACHE.write_text(json.dumps(cache, indent=1, sort_keys=True) + "\n")
    lead = blocks.pop(0) + "\n\n" if "intro" in sections else ""  # the intro sits close to what follows it
    page = lead + "\n\n<br><br>\n\n".join(blocks)
    head, tail = text.split(start)[0], text.split(end)[1]
    README.write_text(f'{head}{start}\n<div align="center">\n\n{page}\n\n</div>\n{end}{tail}')
    print(f"built {len(files)} images")


if __name__ == "__main__":
    build()
