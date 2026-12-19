"""
Generate self-hosted, dual-theme (dark/light) SVG assets for Himanshu Yadav's
GitHub profile README using live GitHub GraphQL and LeetCode GraphQL data.

Why self-hosted SVGs?
Third-party README stat widgets (Vercel/Heroku instances) frequently hit
HTTP 503 errors, rate limits, or Camo cache staleness. Generating pure native
SVG assets directly inside this repository via GitHub Actions guarantees 100%
uptime, cohesive visual design, dark/light theme support, and zero external
widget dependencies.

Only Python standard library modules are used so CI runs in ~2 seconds with
no pip install step.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import math
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
GITHUB_USERNAME = "1himanshu1804442"
LEETCODE_USERNAME = "hy180444"
DISPLAY_NAME = "Himanshu Yadav"
INSTITUTION_LABEL = "GCET Greater Noida"
LOCATION_LABEL = "India"

REPO_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = REPO_ROOT / "assets"
PROJECTS_DIR = ASSETS_DIR / "projects"
SNAPSHOT_PATH = REPO_ROOT / "data" / "stats_snapshot.json"

FONT_SANS = "'Segoe UI', -apple-system, BlinkMacSystemFont, 'Helvetica Neue', Arial, sans-serif"
FONT_MONO = "'Cascadia Code', 'JetBrains Mono', 'Fira Code', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

# Theme palettes: Obsidian Telemetry (dark) and Editorial Blueprint (light).
# Keeping both palettes in one map ensures every SVG shares identical tokens.
THEMES: dict[str, dict[str, Any]] = {
    "dark": {
        "bg": "#0B101B",
        "bg_alt": "#0F172A",
        "panel": "#111827",
        "panel_border": "#1E293B",
        "border": "#243045",
        "dot_grid": "#1E293B",
        "text": "#F1F5F9",
        "text_sub": "#94A3B8",
        "text_muted": "#64748B",
        "pill_bg": "#151F30",
        "pill_border": "#273549",
        "cyan": "#38BDF8",
        "indigo": "#818CF8",
        "emerald": "#34D399",
        "amber": "#FBBF24",
        "rose": "#FB7185",
        "teal": "#2DD4BF",
        "heat": ["#161D2C", "#0C3B54", "#026AA2", "#0EA5E9", "#34D399"],
        "spark_fill": "#38BDF8",
        "glow_opacity": "0.18",
        "badge_green_bg": "#062C23",
        "badge_green_border": "#10B981",
        "badge_cyan_bg": "#08263A",
        "badge_indigo_bg": "#1A1B3A",
        "badge_amber_bg": "#2B1F09",
        "badge_rose_bg": "#2F131D",
        "badge_teal_bg": "#072A28",
        "track": "#1E293B",
    },
    "light": {
        "bg": "#FFFFFF",
        "bg_alt": "#F8FAFC",
        "panel": "#F8FAFC",
        "panel_border": "#E2E8F0",
        "border": "#CBD5E1",
        "dot_grid": "#E2E8F0",
        "text": "#0F172A",
        "text_sub": "#475569",
        "text_muted": "#64748B",
        "pill_bg": "#F1F5F9",
        "pill_border": "#CBD5E1",
        "cyan": "#0284C7",
        "indigo": "#4F46E5",
        "emerald": "#059669",
        "amber": "#B45309",
        "rose": "#E11D48",
        "teal": "#0D9488",
        "heat": ["#EBEDF0", "#BAE6FD", "#38BDF8", "#0284C7", "#059669"],
        "spark_fill": "#0284C7",
        "glow_opacity": "0.10",
        "badge_green_bg": "#ECFDF5",
        "badge_green_border": "#059669",
        "badge_cyan_bg": "#E0F2FE",
        "badge_indigo_bg": "#EEF2FF",
        "badge_amber_bg": "#FFFBEB",
        "badge_rose_bg": "#FFF1F2",
        "badge_teal_bg": "#F0FDFA",
        "track": "#E2E8F0",
    },
}

# Language color overrides to stay readable in both dark and light mode.
LANG_COLORS: dict[str, str] = {
    "JavaScript": "#EAB308",
    "Java": "#F97316",
    "Python": "#3B82F6",
    "TypeScript": "#0284C7",
    "HTML": "#EF4444",
    "CSS": "#8B5CF6",
    "PowerShell": "#06B6D4",
    "Blade": "#FB7185",
    "PHP": "#6366F1",
    "Shell": "#10B981",
    "Dockerfile": "#0EA5E9",
}

# Curated showcase metadata for the 6 flagship engineering projects.
FLAGSHIP_PROJECTS: list[dict[str, Any]] = [
    {
        "slug": "prepintel",
        "title": "PrepIntel",
        "badge": "LIVE APP",
        "accent_key": "cyan",
        "badge_bg_key": "badge_green_bg",
        "badge_color_key": "emerald",
        "is_live": True,
        "summary": "Placement intelligence & adaptive interview prep platform",
        "highlight": "69 companies  ·  4-signal confidence score  ·  DAG pathing  ·  Elo calibration",
        "tags": ["Spring Boot 3", "React 18", "Neon PG", "Gemini 2.5"],
        "footer_left": "Vercel + Microsoft Azure",
        "url": "https://github.com/1himanshu1804442/prepintel",
        "icon": "target",
    },
    {
        "slug": "neurograph-asd",
        "title": "NeuroGraph-ASD",
        "badge": "RESEARCH · GNN",
        "accent_key": "indigo",
        "badge_bg_key": "badge_indigo_bg",
        "badge_color_key": "indigo",
        "is_live": False,
        "summary": "Explainable multimodal GNN & 3D connectomics for ASD screening",
        "highlight": "fMRI brain graphs  ·  WebGL 3D viewer  ·  Explainable biomarker attribution",
        "tags": ["PyTorch Geo", "Spring Boot 3", "React 18", "Three.js"],
        "footer_left": "PostgreSQL · Docker · XAI",
        "url": "https://github.com/1himanshu1804442/NeuroGraph-ASD",
        "icon": "graph",
    },
    {
        "slug": "bridgemind",
        "title": "BridgeMind",
        "badge": "AGENTS · MCP",
        "accent_key": "amber",
        "badge_bg_key": "badge_amber_bg",
        "badge_color_key": "amber",
        "is_live": False,
        "summary": "Autonomous development environment & multi-agent orchestrator",
        "highlight": "Swarm task DAG  ·  MCP 2.0 server  ·  Sandboxed tests  ·  Human-in-the-loop",
        "tags": ["Java 21", "React 19", "TypeScript", "Redis"],
        "footer_left": "PostgreSQL · Docker Sandbox",
        "url": "https://github.com/1himanshu1804442/BridgeMind",
        "icon": "swarm",
    },
    {
        "slug": "gitpulse",
        "title": "GitPulse",
        "badge": "DEVTOOLS · SSE",
        "accent_key": "emerald",
        "badge_bg_key": "badge_teal_bg",
        "badge_color_key": "teal",
        "is_live": False,
        "summary": "Real-time GitHub telemetry & CI/CD operations cockpit",
        "highlight": "Live SSE event stream  ·  PR cycle analytics  ·  Commit velocity tracking",
        "tags": ["Spring Boot 3", "React 18", "PostgreSQL", "SSE"],
        "footer_left": "Docker Compose · Tailwind",
        "url": "https://github.com/1himanshu1804442/GitPulse",
        "icon": "pulse",
    },
    {
        "slug": "asd-facial-cnn",
        "title": "ASD-Facial-CNN",
        "badge": "IEEE PAPER",
        "accent_key": "rose",
        "badge_bg_key": "badge_rose_bg",
        "badge_color_key": "rose",
        "is_live": False,
        "summary": "Modified-stem ResNet-50 + Spatial Bi-LSTM screening framework",
        "highlight": "88.0% sensitivity (+7.3% vs baseline)  ·  dHash audit  ·  6-model benchmark",
        "tags": ["PyTorch", "FastAPI", "Spring Boot 3", "React 18"],
        "footer_left": "Zenodo Benchmark · PDF Paper",
        "url": "https://github.com/1himanshu1804442/ASD-Facial-CNN",
        "icon": "vision",
    },
    {
        "slug": "civicconnect",
        "title": "CivicConnect",
        "badge": "AI · OPENCV",
        "accent_key": "teal",
        "badge_bg_key": "badge_cyan_bg",
        "badge_color_key": "cyan",
        "is_live": False,
        "summary": "AI civic grievance triage & SLA accountability platform",
        "highlight": "4-class defect vision  ·  Severity scoring  ·  Duplicate clustering  ·  Proof SLA",
        "tags": ["Spring Boot", "React", "Python", "OpenCV"],
        "footer_left": "Municipal Tech · Spatial Analytics",
        "url": "https://github.com/1himanshu1804442/CivicConnect",
        "icon": "shield",
    },
]

STACK_COLUMNS: list[dict[str, Any]] = [
    {
        "heading": "BACKEND & DATA",
        "accent_key": "cyan",
        "items": ["Java 17 / 21", "Spring Boot 3", "PostgreSQL", "Redis 7", "REST & SSE", "Docker"],
    },
    {
        "heading": "FRONTEND & 3D",
        "accent_key": "indigo",
        "items": ["React 18 / 19", "TypeScript", "JavaScript", "Vite", "Tailwind CSS", "Three.js"],
    },
    {
        "heading": "AI · ML · VISION",
        "accent_key": "emerald",
        "items": ["Python 3", "PyTorch", "PyTorch Geo", "OpenCV", "FastAPI", "Gemini API"],
    },
    {
        "heading": "CLOUD & FOUNDATIONS",
        "accent_key": "amber",
        "items": ["GitHub Actions", "Microsoft Azure", "Vercel", "Linux / Bash", "MCP 2.0", "DSA (Java)"],
    },
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def esc(value: Any) -> str:
    """Safely XML-escape dynamic text before placing it inside an SVG."""
    return html.escape(str(value), quote=True)


def http_post_json(url: str, payload: dict[str, Any], headers: dict[str, str], timeout: int = 20) -> dict[str, Any]:
    """Execute a JSON POST request using stdlib urllib with explicit timeouts."""
    body = json.dumps(payload).encode("utf-8")
    req_headers = {"Content-Type": "application/json", "User-Agent": "1himanshu1804442-profile-sync/1.0"}
    req_headers.update(headers)
    req = urllib.request.Request(url, data=body, headers=req_headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw)


def load_snapshot() -> dict[str, Any]:
    """Load the previously committed stats snapshot for resilient fallback."""
    if SNAPSHOT_PATH.exists():
        try:
            return json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
        except Exception as exc:
            print(f"[WARN] Could not parse existing snapshot {SNAPSHOT_PATH}: {exc}", file=sys.stderr)
    return {}


def compute_streaks(days: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute active days, longest streak, current streak, and peak day."""
    ordered = sorted(days, key=lambda d: d["date"])
    longest = 0
    current_run = 0
    best_start = ""
    best_end = ""
    run_start = ""
    active_days = 0
    peak_day = {"date": "", "contributionCount": 0}

    for day in ordered:
        count = int(day.get("contributionCount", 0))
        date_str = str(day.get("date", ""))
        if count > peak_day["contributionCount"]:
            peak_day = {"date": date_str, "contributionCount": count}
        if count > 0:
            active_days += 1
            if current_run == 0:
                run_start = date_str
            current_run += 1
            if current_run > longest:
                longest = current_run
                best_start = run_start
                best_end = date_str
        else:
            current_run = 0

    # Walk backwards from the most recent day; allow today=0 so an active
    # yesterday streak does not prematurely reset before the user commits today.
    current_streak = 0
    for idx in range(len(ordered) - 1, -1, -1):
        count = int(ordered[idx].get("contributionCount", 0))
        if count > 0:
            current_streak += 1
        elif idx == len(ordered) - 1:
            continue
        else:
            break

    return {
        "active_days": active_days,
        "total_days": len(ordered),
        "longest_streak": longest,
        "longest_start": best_start,
        "longest_end": best_end,
        "current_streak": current_streak,
        "peak_count": peak_day["contributionCount"],
        "peak_date": peak_day["date"],
    }


def format_short_date(iso_date: str) -> str:
    """Turn '2026-06-15' into 'Jun 15' without platform-specific strftime flags."""
    if not iso_date:
        return ""
    try:
        parsed = dt.date.fromisoformat(iso_date)
        return f"{parsed.strftime('%b')} {parsed.day}"
    except ValueError:
        return iso_date


def fetch_github_stats(token: str) -> dict[str, Any] | None:
    """Fetch live contribution calendar, repo counts, and language bytes."""
    if not token:
        print("[WARN] No GitHub token available; skipping live GitHub fetch.", file=sys.stderr)
        return None

    query = """
    query($login: String!) {
      user(login: $login) {
        followers { totalCount }
        repositories(first: 100, privacy: PUBLIC, isFork: false) {
          totalCount
          nodes {
            languages(first: 10, orderBy: { field: SIZE, direction: DESC }) {
              edges {
                size
                node { name }
              }
            }
          }
        }
        contributionsCollection {
          totalCommitContributions
          totalPullRequestContributions
          totalIssueContributions
          totalRepositoryContributions
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                date
                contributionCount
              }
            }
          }
        }
      }
    }
    """
    try:
        data = http_post_json(
            "https://api.github.com/graphql",
            {"query": query, "variables": {"login": GITHUB_USERNAME}},
            {"Authorization": f"Bearer {token}"},
            timeout=20,
        )
        if "errors" in data or not data.get("data", {}).get("user"):
            print(f"[ERROR] GitHub GraphQL returned errors: {data.get('errors')}", file=sys.stderr)
            return None

        user = data["data"]["user"]
        contrib = user["contributionsCollection"]
        weeks = contrib["contributionCalendar"]["weeks"]
        flat_days = [d for w in weeks for d in w["contributionDays"]]
        streaks = compute_streaks(flat_days)

        # Aggregate byte counts across all non-fork public repositories.
        lang_bytes: dict[str, int] = {}
        for repo in user["repositories"]["nodes"]:
            for edge in repo["languages"]["edges"]:
                name = edge["node"]["name"]
                lang_bytes[name] = lang_bytes.get(name, 0) + int(edge["size"])

        total_bytes = sum(lang_bytes.values()) or 1
        top_langs = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)[:6]
        languages = [
            {"name": name, "bytes": size, "pct": round((size / total_bytes) * 100, 1)}
            for name, size in top_langs
        ]

        # Capture the last 52 complete/active weeks for compact heatmap & sparkline.
        trimmed_weeks = weeks[-53:]
        weekly_totals = [sum(int(d["contributionCount"]) for d in w["contributionDays"]) for w in trimmed_weeks]

        return {
            "total_contributions": int(contrib["contributionCalendar"]["totalContributions"]),
            "commits": int(contrib["totalCommitContributions"]),
            "prs": int(contrib["totalPullRequestContributions"]),
            "issues": int(contrib["totalIssueContributions"]),
            "public_repos": int(user["repositories"]["totalCount"]),
            "followers": int(user["followers"]["totalCount"]),
            "streaks": streaks,
            "languages": languages,
            "weeks": trimmed_weeks,
            "weekly_totals": weekly_totals,
        }
    except Exception as exc:
        print(f"[ERROR] Failed to fetch GitHub stats: {exc}", file=sys.stderr)
        return None


def fetch_leetcode_stats() -> dict[str, Any] | None:
    """Fetch live LeetCode solved counts, contest ranking, peak rating, and top badge."""
    query = """
    query profile($username: String!) {
      matchedUser(username: $username) {
        submitStatsGlobal {
          acSubmissionNum { difficulty count }
        }
        badges { displayName }
      }
      userContestRanking(username: $username) {
        attendedContestsCount
        rating
        globalRanking
        topPercentage
      }
      userContestRankingHistory(username: $username) {
        attended
        rating
        ranking
      }
    }
    """
    try:
        data = http_post_json(
            "https://leetcode.com/graphql",
            {"query": query, "variables": {"username": LEETCODE_USERNAME}},
            {"Referer": f"https://leetcode.com/u/{LEETCODE_USERNAME}/"},
            timeout=15,
        )
        root = data.get("data") or {}
        matched = root.get("matchedUser")
        if not matched:
            print(f"[WARN] LeetCode GraphQL returned no user payload: {data.get('errors')}", file=sys.stderr)
            return None

        counts = {item["difficulty"]: int(item["count"]) for item in matched["submitStatsGlobal"]["acSubmissionNum"]}
        ranking = root.get("userContestRanking") or {}
        history = [h for h in (root.get("userContestRankingHistory") or []) if h.get("attended")]

        peak_rating = 0.0
        best_rank = 0
        for entry in history:
            r = float(entry.get("rating") or 0)
            if r > peak_rating:
                peak_rating = r
            rk = int(entry.get("ranking") or 0)
            if rk > 0 and (best_rank == 0 or rk < best_rank):
                best_rank = rk

        # Surface the highest-milestone submission badge if available.
        badge_names = [b.get("displayName", "") for b in (matched.get("badges") or [])]
        highlight_badge = "LeetCode Knight Peak"
        for candidate in ["365 Days Badge", "500 Days Badge", "200 Days Badge 2026", "100 Days Badge 2026"]:
            if candidate in badge_names:
                highlight_badge = candidate
                break

        return {
            "solved_total": counts.get("All", 0),
            "easy": counts.get("Easy", 0),
            "medium": counts.get("Medium", 0),
            "hard": counts.get("Hard", 0),
            "contests": int(ranking.get("attendedContestsCount") or 0),
            "current_rating": round(float(ranking.get("rating") or 0)),
            "top_pct": round(float(ranking.get("topPercentage") or 0), 2),
            "peak_rating": round(peak_rating) if peak_rating else round(float(ranking.get("rating") or 0)),
            "best_rank": best_rank,
            "highlight_badge": highlight_badge,
        }
    except urllib.error.HTTPError as exc:
        print(f"[WARN] LeetCode HTTP {exc.code} (likely edge protection on CI runner); keeping snapshot.", file=sys.stderr)
        return None
    except Exception as exc:
        print(f"[WARN] LeetCode fetch failed ({exc}); keeping snapshot.", file=sys.stderr)
        return None


def collect_stats() -> tuple[dict[str, Any], bool]:
    """Merge live fetches with the cached snapshot. Returns (stats, changed)."""
    existing = load_snapshot()
    token = os.environ.get("PROFILE_GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
    skip_network = os.environ.get("PROFILE_SKIP_NETWORK") == "1"

    new_stats: dict[str, Any] = {
        "github": existing.get("github"),
        "leetcode": existing.get("leetcode"),
    }

    if not skip_network:
        gh = fetch_github_stats(token)
        if gh:
            new_stats["github"] = gh
            print(f"[INFO] Fetched live GitHub stats: {gh['total_contributions']} contribs, {gh['public_repos']} repos.")
        lc = fetch_leetcode_stats()
        if lc:
            new_stats["leetcode"] = lc
            print(f"[INFO] Fetched live LeetCode stats: {lc['solved_total']} solved, peak {lc['peak_rating']}.")

    if not new_stats.get("github") or not new_stats.get("leetcode"):
        raise RuntimeError(
            "Missing GitHub or LeetCode stats and no valid fallback snapshot exists at "
            f"{SNAPSHOT_PATH}. Provide GITHUB_TOKEN or seed stats_snapshot.json first."
        )

    changed = json.dumps(new_stats, sort_keys=True) != json.dumps(
        {"github": existing.get("github"), "leetcode": existing.get("leetcode")},
        sort_keys=True,
    )
    return new_stats, changed


# ---------------------------------------------------------------------------
# SVG Icon Primitives (pure vectors so rendering is identical on every OS)
# ---------------------------------------------------------------------------
def project_icon_svg(icon_name: str, color: str) -> str:
    """Return a crisp 22x22 stroke vector icon centered inside a 40x40 badge box."""
    if icon_name == "target":
        return (
            f'<circle cx="20" cy="20" r="10" fill="none" stroke="{color}" stroke-width="2"/>'
            f'<circle cx="20" cy="20" r="5" fill="none" stroke="{color}" stroke-width="2"/>'
            f'<circle cx="20" cy="20" r="1.8" fill="{color}"/>'
        )
    if icon_name == "graph":
        return (
            f'<line x1="12" y1="24" x2="20" y2="12" stroke="{color}" stroke-width="1.8" stroke-linecap="round"/>'
            f'<line x1="20" y1="12" x2="28" y2="20" stroke="{color}" stroke-width="1.8" stroke-linecap="round"/>'
            f'<line x1="12" y1="24" x2="25" y2="28" stroke="{color}" stroke-width="1.8" stroke-linecap="round"/>'
            f'<line x1="28" y1="20" x2="25" y2="28" stroke="{color}" stroke-width="1.8" stroke-linecap="round"/>'
            f'<circle cx="12" cy="24" r="3" fill="{color}"/>'
            f'<circle cx="20" cy="12" r="3" fill="{color}"/>'
            f'<circle cx="28" cy="20" r="2.8" fill="{color}"/>'
            f'<circle cx="25" cy="28" r="2.6" fill="{color}"/>'
        )
    if icon_name == "swarm":
        return (
            f'<rect x="10" y="10" width="8" height="8" rx="2" fill="none" stroke="{color}" stroke-width="1.9"/>'
            f'<rect x="22" y="10" width="8" height="8" rx="2" fill="none" stroke="{color}" stroke-width="1.9"/>'
            f'<rect x="16" y="22" width="8" height="8" rx="2" fill="none" stroke="{color}" stroke-width="1.9"/>'
            f'<path d="M18 14 H22 M14 18 V26 H16 M26 18 V26 H24" fill="none" stroke="{color}" stroke-width="1.6"/>'
        )
    if icon_name == "pulse":
        return (
            f'<path d="M8 21 H13 L16 12 L21 28 L24 18 L26 21 H32" fill="none" stroke="{color}" '
            f'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'
        )
    if icon_name == "vision":
        return (
            f'<path d="M9 20 C12.5 13.5 27.5 13.5 31 20 C27.5 26.5 12.5 26.5 9 20 Z" fill="none" stroke="{color}" stroke-width="1.9"/>'
            f'<circle cx="20" cy="20" r="3.6" fill="{color}"/>'
        )
    # shield (CivicConnect)
    return (
        f'<path d="M20 9 L30 13.2 V19.5 C30 25.4 25.6 29.8 20 31.5 C14.4 29.8 10 25.4 10 19.5 V13.2 Z" '
        f'fill="none" stroke="{color}" stroke-width="1.9" stroke-linejoin="round"/>'
        f'<path d="M15.8 20.2 L18.8 23.2 L24.6 17" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
    )


def approx_pill_width(label: str, char_px: float = 6.9, pad_px: float = 22.0) -> int:
    """Estimate pill width conservatively so text never clips across OS fonts."""
    return int(round(len(label) * char_px + pad_px))


# ---------------------------------------------------------------------------
# SVG Builders
# ---------------------------------------------------------------------------
def build_hero_svg(stats: dict[str, Any], theme_name: str) -> str:
    """Build the animated hero banner with neural-connectome geometry."""
    t = THEMES[theme_name]
    gh = stats["github"]
    lc = stats["leetcode"]

    # Right-side neural connectome / DAG node positions inside the 1200x320 canvas.
    nodes = [
        (825, 86, 6, t["cyan"]),
        (910, 56, 4.5, t["indigo"]),
        (975, 118, 8, t["emerald"]),
        (1068, 74, 5.5, t["cyan"]),
        (1124, 152, 6, t["indigo"]),
        (1042, 198, 7.5, t["cyan"]),
        (932, 184, 5.5, t["amber"]),
        (850, 210, 4.5, t["indigo"]),
        (990, 258, 6, t["emerald"]),
        (1108, 252, 4.5, t["rose"]),
        (882, 134, 4, t["cyan"]),
    ]
    edges = [
        (0, 1), (0, 10), (1, 2), (2, 3), (2, 4), (2, 5), (2, 6),
        (3, 4), (4, 5), (5, 8), (5, 9), (6, 7), (6, 8), (6, 10),
        (7, 8), (8, 9), (10, 2), (0, 7), (1, 3),
    ]

    edge_lines = []
    for idx, (a, b) in enumerate(edges):
        x1, y1, _, _ = nodes[a]
        x2, y2, _, _ = nodes[b]
        edge_lines.append(
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{t["cyan"]}" '
            f'stroke-opacity="0.22" stroke-width="1.3"/>'
        )
        # Animated data packets travelling along selected edges for subtle life.
        if idx % 3 == 0:
            dur = 3.2 + (idx % 4) * 0.9
            delay = -(idx * 0.7)
            edge_lines.append(
                f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{t["cyan"]}" '
                f'stroke-width="1.8" stroke-linecap="round" stroke-dasharray="14 140" opacity="0.85">'
                f'<animate attributeName="stroke-dashoffset" from="154" to="0" dur="{dur:.1f}s" '
                f'begin="{delay:.1f}s" repeatCount="indefinite"/></line>'
            )

    node_circles = []
    for idx, (cx, cy, r, col) in enumerate(nodes):
        node_circles.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r * 2.1:.1f}" fill="{col}" opacity="0.13"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{t["bg"]}" stroke="{col}" stroke-width="2"/>'
        )
        if idx in (2, 5, 8):
            node_circles.append(
                f'<circle cx="{cx}" cy="{cy}" r="{r * 0.45:.1f}" fill="{col}">'
                f'<animate attributeName="opacity" values="0.45;1;0.45" dur="{2.4 + idx * 0.2:.1f}s" repeatCount="indefinite"/>'
                f'</circle>'
            )

    # Bottom metadata chips showing verified real metrics.
    chips = [
        f"{INSTITUTION_LABEL}",
        LOCATION_LABEL,
        f"{gh['total_contributions']:,} contribs / yr",
        f"{lc['solved_total']} LC solved",
        f"Peak {lc['peak_rating']:,}",
    ]
    chip_svg = []
    chip_x = 56
    for label in chips:
        w = approx_pill_width(label, char_px=6.8, pad_px=24)
        chip_svg.append(
            f'<rect x="{chip_x}" y="254" width="{w}" height="28" rx="14" '
            f'fill="{t["pill_bg"]}" stroke="{t["pill_border"]}" stroke-width="1"/>'
            f'<text x="{chip_x + w / 2:.1f}" y="272.5" text-anchor="middle" '
            f'font-family="{FONT_MONO}" font-size="11.5" font-weight="500" fill="{t["text_sub"]}">{esc(label)}</text>'
        )
        chip_x += w + 10

    status_text = "OPEN TO SDE & AI/ML ROLES  ·  B.TECH CSE (AI & ML)"
    status_w = 376

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="320" viewBox="0 0 1200 320" role="img" aria-label="{esc(DISPLAY_NAME)} — Full-Stack Systems Engineer and AI/ML Researcher">
  <defs>
    <pattern id="hero-dots-{theme_name}" width="26" height="26" patternUnits="userSpaceOnUse">
      <circle cx="2" cy="2" r="1" fill="{t["dot_grid"]}" opacity="0.65"/>
    </pattern>
    <radialGradient id="aurora-a-{theme_name}" cx="82%" cy="30%" r="48%">
      <stop offset="0%" stop-color="{t["cyan"]}" stop-opacity="{t["glow_opacity"]}"/>
      <stop offset="100%" stop-color="{t["bg"]}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="aurora-b-{theme_name}" cx="95%" cy="85%" r="44%">
      <stop offset="0%" stop-color="{t["indigo"]}" stop-opacity="{t["glow_opacity"]}"/>
      <stop offset="100%" stop-color="{t["bg"]}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="accent-line-{theme_name}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["cyan"]}"/>
      <stop offset="45%" stop-color="{t["indigo"]}"/>
      <stop offset="100%" stop-color="{t["emerald"]}" stop-opacity="0.25"/>
    </linearGradient>
    <clipPath id="hero-clip-{theme_name}">
      <rect x="0.5" y="0.5" width="1199" height="319" rx="20"/>
    </clipPath>
    <style>
      .blink {{ animation: blink 1.15s step-end infinite; }}
      @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
    </style>
  </defs>

  <g clip-path="url(#hero-clip-{theme_name})">
    <rect x="0" y="0" width="1200" height="320" fill="{t["bg"]}"/>
    <rect x="0" y="0" width="1200" height="320" fill="url(#hero-dots-{theme_name})"/>
    <rect x="0" y="0" width="1200" height="320" fill="url(#aurora-a-{theme_name})"/>
    <rect x="0" y="0" width="1200" height="320" fill="url(#aurora-b-{theme_name})"/>

    <!-- Top signature gradient hairline -->
    <rect x="0" y="0" width="1200" height="3" fill="url(#accent-line-{theme_name})"/>

    <!-- Right-side connectome / DAG motif -->
    <g aria-hidden="true">
      {''.join(edge_lines)}
      {''.join(node_circles)}
    </g>

    <!-- Status eyebrow pill -->
    <rect x="56" y="42" width="{status_w}" height="28" rx="14" fill="{t["badge_green_bg"]}" stroke="{t["badge_green_border"]}" stroke-opacity="0.55" stroke-width="1"/>
    <circle cx="74" cy="56" r="4" fill="{t["emerald"]}">
      <animate attributeName="opacity" values="1;0.35;1" dur="2.1s" repeatCount="indefinite"/>
    </circle>
    <text x="86" y="60.5" font-family="{FONT_MONO}" font-size="11" font-weight="600" letter-spacing="0.6" fill="{t["emerald"]}">{esc(status_text)}</text>

    <!-- Display name & concise positioning -->
    <text x="56" y="138" font-family="{FONT_SANS}" font-size="56" font-weight="800" letter-spacing="-1.6" fill="{t["text"]}">{esc(DISPLAY_NAME)}</text>
    <text x="56" y="176" font-family="{FONT_SANS}" font-size="19" font-weight="500" fill="{t["text_sub"]}">Full-Stack Systems Engineer  <tspan fill="{t["cyan"]}">·</tspan>  AI &amp; ML Researcher  <tspan fill="{t["indigo"]}">·</tspan>  Competitive Programmer</text>

    <!-- Subtle terminal command line strip -->
    <rect x="56" y="202" width="664" height="36" rx="10" fill="{t["panel"]}" stroke="{t["panel_border"]}" stroke-width="1"/>
    <text x="72" y="225" font-family="{FONT_MONO}" font-size="12.5" fill="{t["text_muted"]}"><tspan fill="{t["cyan"]}">$</tspan> core-stack <tspan fill="{t["text"]}">Java 21 · Spring Boot 3 · React · PostgreSQL · PyTorch Geo</tspan></text>
    <rect x="614" y="212" width="7" height="16" rx="1.5" fill="{t["cyan"]}" class="blink"/>

    <!-- Fact chips -->
    {''.join(chip_svg)}
  </g>

  <rect x="0.5" y="0.5" width="1199" height="319" rx="20" fill="none" stroke="{t["border"]}" stroke-width="1"/>
</svg>
'''


def build_donut_arcs(easy: int, medium: int, hard: int, colors: tuple[str, str, str], cx: float, cy: float, radius: float) -> str:
    """Draw segmented SVG donut arcs for Easy, Medium, and Hard LeetCode counts."""
    total = max(easy + medium + hard, 1)
    circumference = 2 * math.pi * radius
    gap = 4.5
    segments = [
        (easy, colors[0]),
        (medium, colors[1]),
        (hard, colors[2]),
    ]
    arcs = []
    offset = 0.0
    for count, col in segments:
        if count <= 0:
            continue
        seg_len = (count / total) * circumference
        draw_len = max(seg_len - gap, 2.0)
        arcs.append(
            f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="none" stroke="{col}" '
            f'stroke-width="12" stroke-linecap="round" '
            f'stroke-dasharray="{draw_len:.2f} {circumference:.2f}" '
            f'stroke-dashoffset="{-offset:.2f}" '
            f'transform="rotate(-90 {cx} {cy})"/>'
        )
        offset += seg_len
    return "\n    ".join(arcs)


def build_telemetry_svg(stats: dict[str, Any], theme_name: str) -> str:
    """Build the dual-panel live telemetry dashboard + real codebase language DNA bar."""
    t = THEMES[theme_name]
    gh = stats["github"]
    lc = stats["leetcode"]
    streaks = gh["streaks"]

    # Right panel donut chart.
    donut = build_donut_arcs(
        lc["easy"],
        lc["medium"],
        lc["hard"],
        (t["emerald"], t["amber"], t["rose"]),
        cx=708,
        cy=140,
        radius=52,
    )

    # Stacked progress bars for Easy/Medium/Hard inside LeetCode panel.
    lc_total = max(lc["solved_total"], 1)
    lc_rows = [
        ("Easy", lc["easy"], t["emerald"], 108),
        ("Medium", lc["medium"], t["amber"], 136),
        ("Hard", lc["hard"], t["rose"], 164),
    ]
    lc_bars_svg = []
    for label, count, color, y in lc_rows:
        bar_w = max(8, int(round((count / lc_total) * 140)))
        lc_bars_svg.append(
            f'<circle cx="804" cy="{y - 4}" r="4" fill="{color}"/>'
            f'<text x="816" y="{y}" font-family="{FONT_SANS}" font-size="12.5" font-weight="600" fill="{t["text_sub"]}">{esc(label)}</text>'
            f'<rect x="878" y="{y - 8}" width="140" height="7" rx="3.5" fill="{t["track"]}"/>'
            f'<rect x="878" y="{y - 8}" width="{bar_w}" height="7" rx="3.5" fill="{color}"/>'
            f'<text x="1032" y="{y}" font-family="{FONT_MONO}" font-size="12.5" font-weight="700" fill="{t["text"]}">{count}</text>'
        )

    # Codebase Language DNA stacked proportional bar.
    langs = gh["languages"]
    bar_x = 56
    total_bar_w = 1088
    lang_segs = []
    lang_legend = []
    legend_x = 56
    shown_sum = sum(float(l["pct"]) for l in langs) or 100.0

    for idx, lang in enumerate(langs):
        name = lang["name"]
        pct = float(lang["pct"])
        col = LANG_COLORS.get(name, t["cyan"])
        seg_w = (pct / shown_sum) * total_bar_w
        if idx == len(langs) - 1:
            seg_w = (56 + total_bar_w) - bar_x
        lang_segs.append(
            f'<rect x="{bar_x:.1f}" y="294" width="{max(seg_w, 2):.1f}" height="12" fill="{col}"/>'
        )
        bar_x += seg_w

        legend_label = f"{name}  {pct:.1f}%"
        lang_legend.append(
            f'<circle cx="{legend_x + 4}" cy="328" r="4.5" fill="{col}"/>'
            f'<text x="{legend_x + 15}" y="332" font-family="{FONT_MONO}" font-size="11.5" fill="{t["text_sub"]}">{esc(legend_label)}</text>'
        )
        legend_x += int(len(legend_label) * 7.1 + 42)

    # Compute total analyzed code size across the top displayed languages.
    total_lang_mb = sum(int(l["bytes"]) for l in langs) / (1024 * 1024)
    lang_summary_right = f"{total_lang_mb:.1f} MB analyzed  ·  auto-synced"

    # Left Panel: GitHub Engineering Pulse
    gh_tiles = [
        ("COMMITS", f"{gh['commits']:,}", "last 365 days", 48, 128),
        ("PUBLIC REPOS", f"{gh['public_repos']}", "original repos", 315, 128),
        ("LONGEST STREAK", f"{streaks['longest_streak']}d", f"{format_short_date(streaks['longest_start'])} – {format_short_date(streaks['longest_end'])}", 48, 184),
        ("PEAK DAY", f"{streaks['peak_count']}", f"contribs · {format_short_date(streaks['peak_date'])}", 315, 184),
    ]
    tiles_svg = []
    for title, value, sub, tx, ty in gh_tiles:
        tiles_svg.append(
            f'<rect x="{tx}" y="{ty}" width="255" height="48" rx="10" fill="{t["bg"]}" stroke="{t["panel_border"]}" stroke-width="1"/>'
            f'<text x="{tx + 14}" y="{ty + 18}" font-family="{FONT_MONO}" font-size="10" font-weight="600" letter-spacing="0.8" fill="{t["text_muted"]}">{esc(title)}</text>'
            f'<text x="{tx + 14}" y="{ty + 38}" font-family="{FONT_SANS}" font-size="17" font-weight="700" fill="{t["text"]}">{esc(value)}</text>'
            f'<text x="{tx + 241}" y="{ty + 36}" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" fill="{t["text_muted"]}">{esc(sub)}</text>'
        )

    best_rank_text = f"Best #{lc['best_rank']:,}" if lc.get("best_rank") else f"{lc['contests']} contests"
    badge_pill_text = str(lc.get("highlight_badge") or "Knight Peak").upper()
    badge_w = approx_pill_width(badge_pill_text, char_px=6.5, pad_px=24)

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="370" viewBox="0 0 1200 370" role="img" aria-label="Live GitHub and LeetCode Engineering Telemetry">
  <defs>
    <clipPath id="lang-bar-clip-{theme_name}">
      <rect x="56" y="294" width="1088" height="12" rx="6"/>
    </clipPath>
  </defs>

  <!-- Outer frame -->
  <rect x="0.5" y="0.5" width="1199" height="369" rx="20" fill="{t["bg"]}" stroke="{t["border"]}" stroke-width="1"/>

  <!-- Left Panel: GitHub Engineering Pulse -->
  <rect x="28" y="24" width="562" height="226" rx="14" fill="{t["panel"]}" stroke="{t["panel_border"]}" stroke-width="1"/>
  <text x="48" y="54" font-family="{FONT_MONO}" font-size="11" font-weight="700" letter-spacing="1.2" fill="{t["cyan"]}">GITHUB ENGINEERING PULSE</text>
  <rect x="412" y="38" width="158" height="22" rx="11" fill="{t["badge_cyan_bg"]}" stroke="{t["cyan"]}" stroke-opacity="0.35" stroke-width="1"/>
  <circle cx="427" cy="49" r="3" fill="{t["cyan"]}"/>
  <text x="438" y="53" font-family="{FONT_MONO}" font-size="10.5" font-weight="600" fill="{t["cyan"]}">{esc(GITHUB_USERNAME)}</text>

  <text x="48" y="102" font-family="{FONT_SANS}" font-size="40" font-weight="800" letter-spacing="-1" fill="{t["text"]}">{gh['total_contributions']:,}</text>
  <text x="178" y="96" font-family="{FONT_SANS}" font-size="13.5" fill="{t["text_sub"]}">contributions in the last 12 months</text>
  <text x="178" y="112" font-family="{FONT_MONO}" font-size="11" fill="{t["text_muted"]}">{gh['prs']} PRs  ·  {streaks['active_days']} active days</text>

  {''.join(tiles_svg)}

  <!-- Right Panel: LeetCode Arena -->
  <rect x="610" y="24" width="562" height="226" rx="14" fill="{t["panel"]}" stroke="{t["panel_border"]}" stroke-width="1"/>
  <text x="630" y="54" font-family="{FONT_MONO}" font-size="11" font-weight="700" letter-spacing="1.2" fill="{t["amber"]}">LEETCODE ARENA</text>
  <rect x="{1152 - badge_w}" y="38" width="{badge_w}" height="22" rx="11" fill="{t["badge_amber_bg"]}" stroke="{t["amber"]}" stroke-opacity="0.35" stroke-width="1"/>
  <text x="{1152 - badge_w / 2:.1f}" y="53" text-anchor="middle" font-family="{FONT_MONO}" font-size="10" font-weight="700" fill="{t["amber"]}">{esc(badge_pill_text)}</text>

  <!-- Segmented Donut Ring -->
  <circle cx="708" cy="140" r="52" fill="none" stroke="{t["track"]}" stroke-width="12"/>
  {donut}
  <text x="708" y="140" text-anchor="middle" font-family="{FONT_SANS}" font-size="28" font-weight="800" fill="{t["text"]}">{lc['solved_total']}</text>
  <text x="708" y="159" text-anchor="middle" font-family="{FONT_MONO}" font-size="10" font-weight="600" letter-spacing="1.1" fill="{t["text_muted"]}">SOLVED</text>

  <!-- Difficulty progress bars -->
  {''.join(lc_bars_svg)}

  <!-- Contest summary strip inside LeetCode panel -->
  <rect x="794" y="186" width="358" height="44" rx="10" fill="{t["bg"]}" stroke="{t["panel_border"]}" stroke-width="1"/>
  <text x="812" y="203" font-family="{FONT_MONO}" font-size="9.5" font-weight="600" letter-spacing="0.8" fill="{t["text_muted"]}">PEAK RATING</text>
  <text x="812" y="221" font-family="{FONT_SANS}" font-size="15.5" font-weight="700" fill="{t["amber"]}">{lc['peak_rating']:,}</text>

  <line x1="922" y1="196" x2="922" y2="220" stroke="{t["panel_border"]}" stroke-width="1"/>
  <text x="938" y="203" font-family="{FONT_MONO}" font-size="9.5" font-weight="600" letter-spacing="0.8" fill="{t["text_muted"]}">CONTESTS</text>
  <text x="938" y="221" font-family="{FONT_SANS}" font-size="15.5" font-weight="700" fill="{t["text"]}">{lc['contests']}</text>

  <line x1="1028" y1="196" x2="1028" y2="220" stroke="{t["panel_border"]}" stroke-width="1"/>
  <text x="1044" y="203" font-family="{FONT_MONO}" font-size="9.5" font-weight="600" letter-spacing="0.8" fill="{t["text_muted"]}">CURRENT</text>
  <text x="1044" y="221" font-family="{FONT_SANS}" font-size="13.5" font-weight="700" fill="{t["emerald"]}">Top {lc['top_pct']}%</text>

  <text x="708" y="220" text-anchor="middle" font-family="{FONT_MONO}" font-size="10.5" fill="{t["text_muted"]}">{esc(best_rank_text)}</text>

  <!-- Bottom Full-Width Language DNA Bar -->
  <rect x="28" y="266" width="1144" height="80" rx="14" fill="{t["panel"]}" stroke="{t["panel_border"]}" stroke-width="1"/>
  <text x="56" y="285" font-family="{FONT_MONO}" font-size="10.5" font-weight="700" letter-spacing="1.1" fill="{t["text_muted"]}">LANGUAGE DNA  ·  ORIGINAL PUBLIC REPOSITORIES</text>
  <text x="1144" y="285" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" fill="{t["text_muted"]}">{esc(lang_summary_right)}</text>
  <g clip-path="url(#lang-bar-clip-{theme_name})">
    {''.join(lang_segs)}
  </g>
  {''.join(lang_legend)}
</svg>
'''


def heat_level(count: int) -> int:
    """Map daily contribution count to a 5-step color ramp."""
    if count <= 0:
        return 0
    if count <= 3:
        return 1
    if count <= 8:
        return 2
    if count <= 18:
        return 3
    return 4


def build_activity_svg(stats: dict[str, Any], theme_name: str) -> str:
    """Build a custom 52-week contribution heatmap + weekly velocity sparkline."""
    t = THEMES[theme_name]
    gh = stats["github"]
    streaks = gh["streaks"]
    weeks = gh["weeks"]
    weekly_totals = gh["weekly_totals"]

    cell = 16
    gap = 4
    step = cell + gap
    grid_x = 76
    grid_y = 74

    cells_svg = []
    month_labels_svg = []
    last_month = ""

    for w_idx, week in enumerate(weeks):
        wx = grid_x + w_idx * step
        days = week.get("contributionDays", [])
        if days:
            first_date = days[0].get("date", "")
            try:
                month_name = dt.date.fromisoformat(first_date).strftime("%b")
            except ValueError:
                month_name = ""
            if month_name and month_name != last_month and w_idx < len(weeks) - 1:
                month_labels_svg.append(
                    f'<text x="{wx}" y="{grid_y - 10}" font-family="{FONT_MONO}" font-size="10.5" fill="{t["text_muted"]}">{esc(month_name)}</text>'
                )
                last_month = month_name

        for d_idx, day in enumerate(days):
            cnt = int(day.get("contributionCount", 0))
            lvl = heat_level(cnt)
            cy = grid_y + d_idx * step
            cells_svg.append(
                f'<rect x="{wx}" y="{cy}" width="{cell}" height="{cell}" rx="3.5" fill="{t["heat"][lvl]}">'
                f'<title>{esc(day.get("date", ""))}: {cnt} contributions</title></rect>'
            )

    # Day labels on left axis.
    day_labels = [
        ("Mon", grid_y + 1 * step + 11),
        ("Wed", grid_y + 3 * step + 11),
        ("Fri", grid_y + 5 * step + 11),
    ]
    day_svg = [
        f'<text x="64" y="{y}" text-anchor="end" font-family="{FONT_MONO}" font-size="10" fill="{t["text_muted"]}">{lbl}</text>'
        for lbl, y in day_labels
    ]

    # Color scale legend at top right, flush with the right edge of the heatmap.
    legend_svg = [f'<text x="996" y="42" font-family="{FONT_MONO}" font-size="10" fill="{t["text_muted"]}">Less</text>']
    for i, col in enumerate(t["heat"]):
        legend_svg.append(f'<rect x="{1030 + i * 17}" y="32" width="12" height="12" rx="3" fill="{col}"/>')
    legend_svg.append(f'<text x="1120" y="42" font-family="{FONT_MONO}" font-size="10" fill="{t["text_muted"]}">More</text>')

    # Smooth weekly velocity sparkline along the bottom of the card.
    spark_x = grid_x
    spark_y = 226
    spark_w = (len(weeks) - 1) * step + cell
    spark_h = 46
    max_wk = max(weekly_totals) if weekly_totals else 1
    max_wk = max(max_wk, 1)

    pts = []
    for idx, val in enumerate(weekly_totals):
        px = spark_x + (idx / max(len(weekly_totals) - 1, 1)) * spark_w
        py = spark_y + spark_h - (val / max_wk) * spark_h
        pts.append((px, py))

    line_d = " ".join(f"{'M' if i == 0 else 'L'} {px:.1f} {py:.1f}" for i, (px, py) in enumerate(pts))
    area_d = f"{line_d} L {pts[-1][0]:.1f} {spark_y + spark_h:.1f} L {pts[0][0]:.1f} {spark_y + spark_h:.1f} Z" if pts else ""

    summary_text = (
        f"Active {streaks['active_days']}/{streaks['total_days']} days  ·  "
        f"Longest streak {streaks['longest_streak']}d ({format_short_date(streaks['longest_start'])} – {format_short_date(streaks['longest_end'])})  ·  "
        f"Peak week {max(weekly_totals) if weekly_totals else 0} contribs"
    )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="316" viewBox="0 0 1200 316" role="img" aria-label="52-week GitHub contribution heatmap and weekly shipping velocity">
  <defs>
    <linearGradient id="spark-grad-{theme_name}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{t["spark_fill"]}" stop-opacity="0.34"/>
      <stop offset="100%" stop-color="{t["spark_fill"]}" stop-opacity="0.02"/>
    </linearGradient>
  </defs>

  <rect x="0.5" y="0.5" width="1199" height="315" rx="20" fill="{t["bg"]}" stroke="{t["border"]}" stroke-width="1"/>
  <text x="48" y="42" font-family="{FONT_MONO}" font-size="11" font-weight="700" letter-spacing="1.2" fill="{t["emerald"]}">52-WEEK CONTRIBUTION CADENCE &amp; VELOCITY</text>
  {''.join(legend_svg)}

  <!-- Heatmap grid -->
  {''.join(month_labels_svg)}
  {''.join(day_svg)}
  {''.join(cells_svg)}

  <!-- Divider before velocity sparkline -->
  <line x1="48" y1="214" x2="1152" y2="214" stroke="{t["panel_border"]}" stroke-width="1"/>
  <text x="64" y="253" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" fill="{t["text_muted"]}">WK</text>
  <text x="64" y="266" text-anchor="end" font-family="{FONT_MONO}" font-size="9.5" fill="{t["text_muted"]}">FLOW</text>
  <path d="{area_d}" fill="url(#spark-grad-{theme_name})"/>
  <path d="{line_d}" fill="none" stroke="{t["cyan"]}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>

  <!-- Bottom summary line -->
  <text x="76" y="295" font-family="{FONT_MONO}" font-size="11" fill="{t["text_sub"]}">{esc(summary_text)}</text>
</svg>
'''


def build_project_card_svg(project: dict[str, Any], theme_name: str) -> str:
    """Build a single 580x220 clickable showcase card for a flagship repository."""
    t = THEMES[theme_name]
    accent = t[project["accent_key"]]
    badge_bg = t[project["badge_bg_key"]]
    badge_color = t[project["badge_color_key"]]
    badge_label = project["badge"]
    badge_w = approx_pill_width(badge_label, char_px=6.5, pad_px=26) + (8 if project["is_live"] else 0)
    badge_x = 552 - badge_w

    live_dot = ""
    text_offset = 0
    if project["is_live"]:
        live_dot = (
            f'<circle cx="{badge_x + 13}" cy="40" r="3.5" fill="{badge_color}">'
            f'<animate attributeName="opacity" values="1;0.35;1" dur="2s" repeatCount="indefinite"/></circle>'
        )
        text_offset = 6

    tags_svg = []
    tx = 28
    for tag in project["tags"]:
        tw = approx_pill_width(tag, char_px=6.6, pad_px=20)
        tags_svg.append(
            f'<rect x="{tx}" y="136" width="{tw}" height="24" rx="12" '
            f'fill="{t["pill_bg"]}" stroke="{t["pill_border"]}" stroke-width="1"/>'
            f'<text x="{tx + tw / 2:.1f}" y="152" text-anchor="middle" '
            f'font-family="{FONT_MONO}" font-size="10.8" font-weight="500" fill="{t["text_sub"]}">{esc(tag)}</text>'
        )
        tx += tw + 8

    slug = project["slug"]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="580" height="220" viewBox="0 0 580 220" role="img" aria-label="{esc(project['title'])}: {esc(project['summary'])}">
  <defs>
    <radialGradient id="card-glow-{slug}-{theme_name}" cx="95%" cy="0%" r="55%">
      <stop offset="0%" stop-color="{accent}" stop-opacity="{t["glow_opacity"]}"/>
      <stop offset="100%" stop-color="{t["bg"]}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="top-bar-{slug}-{theme_name}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{accent}"/>
      <stop offset="65%" stop-color="{accent}" stop-opacity="0.18"/>
      <stop offset="100%" stop-color="{accent}" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="card-clip-{slug}-{theme_name}">
      <rect x="0.5" y="0.5" width="579" height="219" rx="16"/>
    </clipPath>
  </defs>

  <g clip-path="url(#card-clip-{slug}-{theme_name})">
    <rect x="0" y="0" width="580" height="220" fill="{t["bg"]}"/>
    <rect x="0" y="0" width="580" height="220" fill="url(#card-glow-{slug}-{theme_name})"/>
    <rect x="0" y="0" width="580" height="3" fill="url(#top-bar-{slug}-{theme_name})"/>

    <!-- Icon box -->
    <g transform="translate(28, 22)">
      <rect x="0" y="0" width="40" height="40" rx="10" fill="{t["panel"]}" stroke="{t["panel_border"]}" stroke-width="1"/>
      {project_icon_svg(project["icon"], accent)}
    </g>

    <!-- Title -->
    <text x="82" y="48" font-family="{FONT_SANS}" font-size="22" font-weight="750" letter-spacing="-0.4" fill="{t["text"]}">{esc(project["title"])}</text>

    <!-- Status badge -->
    <rect x="{badge_x}" y="28" width="{badge_w}" height="24" rx="12" fill="{badge_bg}" stroke="{badge_color}" stroke-opacity="0.45" stroke-width="1"/>
    {live_dot}
    <text x="{badge_x + badge_w / 2 + text_offset:.1f}" y="44" text-anchor="middle" font-family="{FONT_MONO}" font-size="10" font-weight="700" letter-spacing="0.6" fill="{badge_color}">{esc(badge_label)}</text>

    <!-- Description & proof line -->
    <text x="28" y="92" font-family="{FONT_SANS}" font-size="14" font-weight="500" fill="{t["text"]}">{esc(project["summary"])}</text>
    <text x="28" y="116" font-family="{FONT_MONO}" font-size="11" fill="{t["text_muted"]}">{esc(project["highlight"])}</text>

    <!-- Tech pills -->
    {''.join(tags_svg)}

    <!-- Footer separator & CTA -->
    <line x1="28" y1="176" x2="552" y2="176" stroke="{t["panel_border"]}" stroke-width="1"/>
    <text x="28" y="199" font-family="{FONT_MONO}" font-size="11" fill="{t["text_muted"]}">{esc(project["footer_left"])}</text>
    <text x="552" y="199" text-anchor="end" font-family="{FONT_SANS}" font-size="12.5" font-weight="700" fill="{accent}">View Repository →</text>
  </g>

  <rect x="0.5" y="0.5" width="579" height="219" rx="16" fill="none" stroke="{t["border"]}" stroke-width="1"/>
</svg>
'''


def build_stack_svg(theme_name: str) -> str:
    """Build a crisp 4-column categorized engineering stack matrix."""
    t = THEMES[theme_name]
    col_w = 274
    col_gap = 16
    start_x = 28
    cols_svg = []

    for c_idx, col in enumerate(STACK_COLUMNS):
        cx = start_x + c_idx * (col_w + col_gap)
        accent = t[col["accent_key"]]
        cols_svg.append(
            f'<rect x="{cx}" y="22" width="{col_w}" height="176" rx="14" fill="{t["panel"]}" stroke="{t["panel_border"]}" stroke-width="1"/>'
            f'<circle cx="{cx + 22}" cy="46" r="4" fill="{accent}"/>'
            f'<text x="{cx + 34}" y="50" font-family="{FONT_MONO}" font-size="10.5" font-weight="700" letter-spacing="1" fill="{accent}">{esc(col["heading"])}</text>'
        )

        # Render 2-column grid of compact pills inside each category card.
        for i_idx, item in enumerate(col["items"]):
            row = i_idx // 2
            sub_col = i_idx % 2
            px = cx + 16 + sub_col * 124
            py = 68 + row * 40
            cols_svg.append(
                f'<rect x="{px}" y="{py}" width="118" height="30" rx="8" fill="{t["bg"]}" stroke="{t["pill_border"]}" stroke-width="1"/>'
                f'<text x="{px + 59}" y="{py + 19}" text-anchor="middle" font-family="{FONT_SANS}" font-size="11.8" font-weight="600" fill="{t["text"]}">{esc(item)}</text>'
            )

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="220" viewBox="0 0 1200 220" role="img" aria-label="Core Engineering Stack and Capabilities Matrix">
  <rect x="0.5" y="0.5" width="1199" height="219" rx="20" fill="{t["bg"]}" stroke="{t["border"]}" stroke-width="1"/>
  {''.join(cols_svg)}
</svg>
'''


def build_footer_svg(theme_name: str) -> str:
    """Build a minimal architectural footer banner with subtle node accents."""
    t = THEMES[theme_name]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="86" viewBox="0 0 1200 86" role="img" aria-label="Profile footer">
  <defs>
    <linearGradient id="foot-line-{theme_name}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{t["cyan"]}" stop-opacity="0"/>
      <stop offset="50%" stop-color="{t["cyan"]}" stop-opacity="0.7"/>
      <stop offset="100%" stop-color="{t["indigo"]}" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <rect x="0.5" y="0.5" width="1199" height="85" rx="16" fill="{t["bg"]}" stroke="{t["border"]}" stroke-width="1"/>
  <line x1="80" y1="24" x2="1120" y2="24" stroke="url(#foot-line-{theme_name})" stroke-width="1.5"/>
  <circle cx="600" cy="24" r="4" fill="{t["cyan"]}"/>
  <circle cx="584" cy="24" r="2.2" fill="{t["indigo"]}"/>
  <circle cx="616" cy="24" r="2.2" fill="{t["emerald"]}"/>
  <text x="600" y="54" text-anchor="middle" font-family="{FONT_MONO}" font-size="11.5" fill="{t["text_sub"]}">Built for clarity, reliability, and impact  ·  Self-hosted SVGs auto-synced via GitHub Actions</text>
</svg>
'''


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
def write_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def main() -> int:
    stats, changed = collect_stats()

    # Always write snapshot if missing or if live data actually changed.
    if changed or not SNAPSHOT_PATH.exists():
        write_file(SNAPSHOT_PATH, json.dumps(stats, indent=2, sort_keys=True) + "\n")
        print(f"[INFO] Updated snapshot at {SNAPSHOT_PATH}")
    else:
        print("[INFO] Stats match snapshot; regenerating deterministic SVGs.")

    for theme_name in ("dark", "light"):
        write_file(ASSETS_DIR / f"hero-{theme_name}.svg", build_hero_svg(stats, theme_name))
        write_file(ASSETS_DIR / f"telemetry-{theme_name}.svg", build_telemetry_svg(stats, theme_name))
        write_file(ASSETS_DIR / f"activity-{theme_name}.svg", build_activity_svg(stats, theme_name))
        write_file(ASSETS_DIR / f"stack-{theme_name}.svg", build_stack_svg(theme_name))
        write_file(ASSETS_DIR / f"footer-{theme_name}.svg", build_footer_svg(theme_name))
        for project in FLAGSHIP_PROJECTS:
            out_path = PROJECTS_DIR / f"{project['slug']}-{theme_name}.svg"
            write_file(out_path, build_project_card_svg(project, theme_name))

    total_files = (5 + len(FLAGSHIP_PROJECTS)) * 2
    print(f"[INFO] Successfully generated {total_files} SVG assets under {ASSETS_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
