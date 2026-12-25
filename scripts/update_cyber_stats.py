#!/usr/bin/env python3
"""
自动拉取 GitHub 实时数据并渲染赛博朋克 2077 动效统计卡片 assets/cyber-stats.svg。
零第三方依赖，仅使用 Python 标准库；在 GitHub Actions 中自动读取 GITHUB_TOKEN。
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import pathlib
import urllib.error
import urllib.request

USERNAME = os.environ.get("GITHUB_USERNAME", "A8-Zaurion")
OUTPUT_PATH = pathlib.Path(__file__).resolve().parent.parent / "assets" / "cyber-stats.svg"

LANG_COLORS = {
    "Python": "#00F0FF",
    "JavaScript": "#FCEE0A",
    "TypeScript": "#38BDF8",
    "HTML": "#FF006E",
    "CSS": "#B565FF",
    "PowerShell": "#00FF9F",
    "Shell": "#00FF9F",
    "Vue": "#42B883",
    "Go": "#00D4FF",
    "Rust": "#FF7B54",
    "Java": "#FF9E00",
    "C++": "#FF4D8D",
}

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
      totalCount
      nodes {
        stargazerCount
        forkCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name }
          }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      totalPullRequestContributions
      totalIssueContributions
    }
  }
}
"""


def fetch_github_stats(username: str, token: str) -> dict:
    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "A8-Zaurion-Cyber-Stats",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = json.loads(resp.read().decode("utf-8"))

    if "errors" in raw:
        raise RuntimeError(f"GitHub GraphQL error: {raw['errors']}")

    user = raw["data"]["user"]
    repos = user["repositories"]["nodes"]
    total_repos = user["repositories"]["totalCount"]
    total_stars = sum(r["stargazerCount"] for r in repos)
    total_forks = sum(r["forkCount"] for r in repos)
    contrib = user["contributionsCollection"]
    total_commits = contrib["totalCommitContributions"] + contrib["restrictedContributionsCount"]
    total_prs = contrib["totalPullRequestContributions"]
    followers = user["followers"]["totalCount"]

    lang_bytes: dict[str, int] = {}
    for repo in repos:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            lang_bytes[name] = lang_bytes.get(name, 0) + int(edge["size"])

    total_bytes = sum(lang_bytes.values()) or 1
    top_langs = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)[:5]
    languages = [
        {"name": name, "pct": round(size * 100.0 / total_bytes, 1)}
        for name, size in top_langs
    ]
    if not languages:
        languages = fallback_data()["languages"]

    return {
        "username": username,
        "repos": total_repos,
        "stars": total_stars,
        "commits": total_commits,
        "prs": total_prs,
        "forks": total_forks,
        "followers": followers,
        "languages": languages,
        "updated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d UTC"),
    }


def fallback_data() -> dict:
    """保留最近一次 Actions 同步的真实统计基线，待下次 Actions 运行自动刷新。"""
    return {
        "username": USERNAME,
        "repos": 21,
        "stars": 0,
        "commits": 141,
        "prs": 0,
        "forks": 0,
        "followers": 0,
        "languages": [
            {"name": "HTML", "pct": 78.7},
            {"name": "Python", "pct": 10.7},
            {"name": "JavaScript", "pct": 10.3},
            {"name": "CSS", "pct": 1.0},
            {"name": "TypeScript", "pct": 1.0},
        ],
        "updated_at": "2026-12-25 UTC",
    }


def compute_rank(stats: dict) -> str:
    score = stats["repos"] * 4 + stats["commits"] * 0.6 + stats["stars"] * 12 + stats["prs"] * 5
    if score >= 350:
        return "S+"
    if score >= 200:
        return "S"
    if score >= 110:
        return "A+"
    if score >= 60:
        return "A"
    return "B+"


def render_svg(stats: dict) -> str:
    rank = compute_rank(stats)
    updated = html.escape(str(stats["updated_at"]))
    username = html.escape(str(stats["username"]))

    lang_rows = []
    y_start = 74
    row_gap = 28
    bar_width = 278

    for idx, item in enumerate(stats["languages"][:5]):
        name = html.escape(item["name"])
        pct = max(1.0, min(100.0, float(item["pct"])))
        color = LANG_COLORS.get(item["name"], "#00F0FF")
        y = y_start + idx * row_gap
        fill_w = max(10, round(bar_width * pct / 100.0))
        sheen_w = min(42, max(8, fill_w))
        sheen_end = 646 + max(0, fill_w - sheen_w)
        dur = f"{2.1 + idx * 0.25:.2f}s"
        lang_rows.append(
            f"""
    <circle cx="536" cy="{y - 4}" r="4" fill="{color}">
      <animate attributeName="opacity" values="1;0.35;1" dur="{dur}" repeatCount="indefinite"/>
    </circle>
    <text x="548" y="{y}" class="mono" font-size="12" fill="#EDF2FF">{name}</text>
    <rect x="646" y="{y - 10}" width="{bar_width}" height="10" rx="2" fill="#131D36"/>
    <rect x="646" y="{y - 10}" width="{fill_w}" height="10" rx="2" fill="{color}"/>
    <rect x="646" y="{y - 10}" width="{sheen_w}" height="10" rx="2" fill="url(#stSheen)">
      <animate attributeName="x" values="646;{sheen_end}" dur="{dur}" repeatCount="indefinite"/>
    </rect>
    <text x="970" y="{y}" class="mono" font-size="11.5" fill="{color}" text-anchor="end">{pct:.1f}%</text>"""
        )

    lang_block = "".join(lang_rows)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="226" viewBox="0 0 1000 226" fill="none">
  <defs>
    <linearGradient id="stBg" x1="0" y1="0" x2="1000" y2="226" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#060916"/>
      <stop offset="100%" stop-color="#0D1429"/>
    </linearGradient>
    <linearGradient id="ringGrad" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#00F0FF"/>
      <stop offset="50%" stop-color="#FCEE0A"/>
      <stop offset="100%" stop-color="#FF006E"/>
    </linearGradient>
    <linearGradient id="leftRun" x1="0" y1="0" x2="500" y2="226" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#00F0FF"/>
      <stop offset="50%" stop-color="#FCEE0A"/>
      <stop offset="100%" stop-color="#00FF9F"/>
    </linearGradient>
    <linearGradient id="rightRun" x1="500" y1="0" x2="1000" y2="226" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#FF006E"/>
      <stop offset="50%" stop-color="#00F0FF"/>
      <stop offset="100%" stop-color="#FCEE0A"/>
    </linearGradient>
    <linearGradient id="stSheen" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="50%" stop-color="#FFFFFF" stop-opacity="0.7"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    <filter id="stGlow" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="2.4" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>
  <style>
    .mono {{ font-family: 'Cascadia Code', 'JetBrains Mono', 'Fira Code', Consolas, 'Courier New', monospace; }}
    .sans {{ font-family: 'Segoe UI', 'PingFang SC', 'Microsoft YaHei', system-ui, sans-serif; }}
    @keyframes stOrbitCW {{ from {{ stroke-dashoffset: 0; }} to {{ stroke-dashoffset: -1400; }} }}
    @keyframes stOrbitCCW {{ from {{ stroke-dashoffset: 0; }} to {{ stroke-dashoffset: 1400; }} }}
    @keyframes hudSpinCW {{ from {{ transform: rotate(0deg); }} to {{ transform: rotate(360deg); }} }}
    @keyframes hudSpinCCW {{ from {{ transform: rotate(360deg); }} to {{ transform: rotate(0deg); }} }}
    .run-l {{ stroke-dasharray: 180 520; animation: stOrbitCW 4.2s linear infinite; }}
    .run-r {{ stroke-dasharray: 180 520; animation: stOrbitCCW 4.5s linear infinite; }}
    .ring-cw {{ transform-origin: 0px 0px; animation: hudSpinCW 8s linear infinite; }}
    .ring-ccw {{ transform-origin: 0px 0px; animation: hudSpinCCW 5.5s linear infinite; }}
  </style>

  <!-- Left Panel: GitHub Telemetry -->
  <polygon points="18,6 486,6 496,16 496,206 480,220 8,220 8,16" fill="url(#stBg)" stroke="#1C2E52" stroke-width="1.3"/>
  <polygon class="run-l" points="18,6 486,6 496,16 496,206 480,220 8,220 8,16" stroke="url(#leftRun)" stroke-width="2.3" fill="none" filter="url(#stGlow)"/>
  <path d="M 8,36 L 8,16 L 18,6 L 68,6" stroke="#FCEE0A" stroke-width="2.6" fill="none"/>
  <text x="26" y="34" class="mono" font-size="13" font-weight="800" fill="#FCEE0A" letter-spacing="1.4">// GITHUB TELEMETRY · {username}</text>
  <line x1="24" y1="46" x2="476" y2="46" stroke="#1A2644" stroke-width="1"/>

  <!-- Metrics List -->
  <g class="mono" font-size="13">
    <text x="28" y="76" fill="#7D8CA3">PUBLIC REPOS</text>
    <text x="276" y="76" fill="#00F0FF" font-weight="800" text-anchor="end">{stats['repos']}</text>

    <text x="28" y="106" fill="#7D8CA3">ANNUAL COMMITS</text>
    <text x="276" y="106" fill="#FCEE0A" font-weight="800" text-anchor="end">{stats['commits']}</text>

    <text x="28" y="136" fill="#7D8CA3">TOTAL STARS</text>
    <text x="276" y="136" fill="#FF6EA8" font-weight="800" text-anchor="end">{stats['stars']}</text>

    <text x="28" y="166" fill="#7D8CA3">PULL REQUESTS</text>
    <text x="276" y="166" fill="#00FF9F" font-weight="800" text-anchor="end">{stats['prs']}</text>

    <text x="28" y="196" fill="#7D8CA3">FOLLOWERS / FORKS</text>
    <text x="276" y="196" fill="#EDF2FF" font-weight="700" text-anchor="end">{stats['followers']} / {stats['forks']}</text>
  </g>

  <!-- Animated Rotating Cyber Rank HUD Ring -->
  <g transform="translate(388, 129)">
    <circle cx="0" cy="0" r="56" stroke="#162340" stroke-width="8" fill="#060914"/>
    <circle class="ring-cw" cx="0" cy="0" r="56" stroke="url(#ringGrad)" stroke-width="5.5" stroke-dasharray="190 50 60 50" stroke-linecap="round" filter="url(#stGlow)"/>
    <circle class="ring-ccw" cx="0" cy="0" r="44" stroke="#00F0FF" stroke-opacity="0.65" stroke-width="1.4" stroke-dasharray="8 6"/>
    <text x="0" y="-12" class="mono" font-size="10" fill="#7D8CA3" text-anchor="middle" letter-spacing="1.4">CYBER RANK</text>
    <text x="0" y="20" class="mono" font-size="34" font-weight="900" fill="#FCEE0A" text-anchor="middle" filter="url(#stGlow)">
      {rank}
      <animate attributeName="opacity" values="1;0.7;1" dur="2.2s" repeatCount="indefinite"/>
    </text>
    <text x="0" y="34" class="mono" font-size="9" fill="#00FF9F" text-anchor="middle">LIVE SYNC</text>
  </g>

  <!-- Right Panel: Core Language Matrix -->
  <polygon points="520,6 984,6 992,14 992,206 978,220 510,220 510,16" fill="url(#stBg)" stroke="#2F1C44" stroke-width="1.3"/>
  <polygon class="run-r" points="520,6 984,6 992,14 992,206 978,220 510,220 510,16" stroke="url(#rightRun)" stroke-width="2.3" fill="none" filter="url(#stGlow)"/>
  <path d="M 510,36 L 510,16 L 520,6 L 570,6" stroke="#00F0FF" stroke-width="2.6" fill="none"/>
  <text x="530" y="34" class="mono" font-size="13" font-weight="800" fill="#00F0FF" letter-spacing="1.4">// CORE LANGUAGE MATRIX</text>
  <text x="970" y="34" class="mono" font-size="10" fill="#7D8CA3" text-anchor="end">{updated}</text>
  <line x1="528" y1="46" x2="972" y2="46" stroke="#1A2644" stroke-width="1"/>
{lang_block}
</svg>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Render Cyberpunk 2077 GitHub stats SVG.")
    parser.add_argument("--fallback", action="store_true", help="Use local baseline data without API calls.")
    args = parser.parse_args()

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if args.fallback or not token:
        stats = fallback_data()
    else:
        try:
            stats = fetch_github_stats(USERNAME, token)
        except (urllib.error.URLError, RuntimeError, KeyError) as exc:
            print(f"[warn] Falling back to baseline stats due to API issue: {exc}")
            stats = fallback_data()

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(render_svg(stats), encoding="utf-8")
    print(f"[ok] Rendered {OUTPUT_PATH} for {stats['username']}")


if __name__ == "__main__":
    main()
