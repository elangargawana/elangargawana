#!/usr/bin/env python3
"""Generate a Kafka-themed Most Used Languages SVG card from the GitHub API."""

from __future__ import annotations

import html
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME") or os.environ.get("GITHUB_REPOSITORY_OWNER") or "elangargawana"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUTPUT_PATH = Path(os.environ.get("OUTPUT_PATH", "assets/top-langs-kafka.svg"))
MAX_LANGS = 6

# Standard GitHub language colors blended smoothly with the dark Kafka plum card
LANG_COLORS = {
    "JavaScript": "#F1E05A",
    "TypeScript": "#3B82F6",
    "CSS": "#A855F7",
    "SCSS": "#E879F9",
    "HTML": "#FB7185",
    "Vue": "#41B883",
    "PHP": "#818CF8",
    "Dart": "#22D3EE",
    "Python": "#60A5FA",
    "Blade": "#F43F5E",
    "Java": "#F59E0B",
    "Kotlin": "#C084FC",
    "Go": "#38BDF8",
    "Rust": "#FB923C",
    "C": "#94A3B8",
    "C++": "#F472B6",
    "C#": "#34D399",
    "Shell": "#4ADE80",
    "Ruby": "#FB7185",
    "Swift": "#F97316",
}
FALLBACK_COLORS = ["#E879F9", "#A855F7", "#FB7185", "#C084FC", "#F472B6", "#38BDF8"]


def github_get(url: str) -> object:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "kafka-top-langs-generator",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_language_totals(username: str) -> dict[str, int]:
    totals: dict[str, int] = {}
    page = 1
    while True:
        url = f"https://api.github.com/users/{username}/repos?per_page=100&type=owner&page={page}"
        repos = github_get(url)
        if not isinstance(repos, list) or not repos:
            break
        for repo in repos:
            if repo.get("fork"):
                continue
            langs_url = repo.get("languages_url")
            if not langs_url:
                continue
            try:
                repo_langs = github_get(langs_url)
            except urllib.error.HTTPError as exc:
                print(f"Warning: skipping {repo.get('name')} ({exc.code})", file=sys.stderr)
                continue
            if isinstance(repo_langs, dict):
                for lang, size in repo_langs.items():
                    if isinstance(size, (int, float)) and size > 0:
                        totals[lang] = totals.get(lang, 0) + int(size)
        if len(repos) < 100:
            break
        page += 1
    return totals


def color_for(lang: str, idx: int) -> str:
    return LANG_COLORS.get(lang, FALLBACK_COLORS[idx % len(FALLBACK_COLORS)])


def render_svg(items: list[tuple[str, float]]) -> str:
    width = 300
    height = 165
    bar_x = 25
    bar_y = 54
    bar_w = 250
    bar_h = 8

    # Stacked progress bar segments
    segments = []
    cursor_x = float(bar_x)
    for i, (lang, pct) in enumerate(items):
        seg_w = (pct / 100.0) * bar_w
        if i == len(items) - 1:
            seg_w = max(0.0, (bar_x + bar_w) - cursor_x)
        color = color_for(lang, i)
        segments.append(
            f'    <rect x="{cursor_x:.2f}" y="{bar_y}" width="{seg_w:.2f}" height="{bar_h}" fill="{color}" />'
        )
        cursor_x += seg_w

    # Two-column legend (3 rows x 2 cols)
    legend = []
    for i, (lang, pct) in enumerate(items):
        col = i // 3
        row = i % 3
        lx = 25 + col * 130
        ly = 88 + row * 24
        color = color_for(lang, i)
        label = html.escape(f"{lang} {pct:.2f}%")
        legend.append(
            f'  <g transform="translate({lx}, {ly})">\n'
            f'    <circle cx="5" cy="-4" r="4.5" fill="{color}" />\n'
            f'    <text x="15" y="0" font-size="11" font-weight="500" fill="#F3E8FF">{label}</text>\n'
            f'  </g>'
        )

    segments_str = "\n".join(segments)
    legend_str = "\n".join(legend)

    return f"""<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Most Used Languages">
  <defs>
    <linearGradient id="accentGrad" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#A855F7" />
      <stop offset="50%" stop-color="#FB7185" />
      <stop offset="100%" stop-color="#E879F9" />
    </linearGradient>
    <clipPath id="cardClip">
      <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="6" />
    </clipPath>
    <clipPath id="barClip">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4" />
    </clipPath>
    <style>
      text {{ font-family: 'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif; }}
    </style>
  </defs>

  <g clip-path="url(#cardClip)">
    <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" fill="#140822" />
    <rect x="0.5" y="0.5" width="{width - 1}" height="2.5" fill="url(#accentGrad)" opacity="0.85" />
  </g>
  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="6" fill="none" stroke="#4C1D95" stroke-opacity="0.7" />

  <text x="25" y="34" font-size="16" font-weight="700" fill="#E879F9">Most Used Languages</text>

  <g clip-path="url(#barClip)">
    <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" fill="#2E1065" />
{segments_str}
  </g>

{legend_str}
</svg>
"""


def main() -> int:
    if "--seed" in sys.argv:
        # Initial snapshot so README renders immediately before first workflow run
        items = [
            ("JavaScript", 71.62),
            ("CSS", 10.49),
            ("Vue", 6.87),
            ("PHP", 5.05),
            ("Dart", 3.50),
            ("TypeScript", 2.47),
        ]
    else:
        totals = fetch_language_totals(USERNAME)
        if not totals:
            print("Error: no language data retrieved from GitHub API.", file=sys.stderr)
            return 1
        top = sorted(totals.items(), key=lambda kv: kv[1], reverse=True)[:MAX_LANGS]
        total_bytes = sum(v for _, v in top)
        items = [(lang, (count / total_bytes) * 100.0) for lang, count in top]

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(render_svg(items), encoding="utf-8")
    print(f"Generated {OUTPUT_PATH} ({len(items)} languages)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
