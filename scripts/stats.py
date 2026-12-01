"""Generate neon stats cards (stats.svg, langs.svg) from the GitHub GraphQL API.

Run by .github/workflows/profile.yml with the built-in GITHUB_TOKEN.
Usage: python scripts/stats.py <username> <output_dir> [mock.json]
"""
import json
import os
import sys
import urllib.request
from collections import Counter
from html import escape

QUERY = """
query($login: String!) {
  user(login: $login) {
    name
    followers { totalCount }
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC, first: 100, isFork: false) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      contributionCalendar { totalContributions }
    }
  }
}
"""

CYAN, VIOLET, TEXT, MUTED, BG = "#00F0FF", "#B026FF", "#C9D1D9", "#6E7BA8", "#0D1117"
FONT = "'Courier New', Consolas, 'Liberation Mono', monospace"


def fetch(login):
    token = os.environ["GITHUB_TOKEN"]
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as r:
        payload = json.load(r)
    if "errors" in payload:
        raise SystemExit(payload["errors"])
    return payload["data"]["user"]


def frame(w, h, title, body):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="{FONT}">
  <defs>
    <linearGradient id="border" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="{CYAN}"/><stop offset="1" stop-color="{VIOLET}"/>
    </linearGradient>
    <filter id="glow"><feGaussianBlur stdDeviation="2" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
    <style>
      .fade {{ opacity: 0; animation: in .6s ease forwards; }}
      @keyframes in {{ to {{ opacity: 1; }} }}
      @keyframes grow {{ from {{ transform: scaleX(0); }} to {{ transform: scaleX(1); }} }}
    </style>
  </defs>
  <rect x="1" y="1" width="{w-2}" height="{h-2}" rx="12" fill="{BG}" stroke="url(#border)" stroke-width="1.5"/>
  <text x="24" y="38" font-size="16" font-weight="bold" fill="{CYAN}" filter="url(#glow)">{escape(title)}</text>
  <rect x="24" y="48" width="60" height="2" fill="{VIOLET}"/>
{body}
</svg>
"""


def stats_card(u):
    repos = u["repositories"]
    cc = u["contributionsCollection"]
    rows = [
        ("Contributions (1 an)", cc["contributionCalendar"]["totalContributions"]),
        ("Commits", cc["totalCommitContributions"]),
        ("Pull requests", cc["totalPullRequestContributions"]),
        ("Issues", cc["totalIssueContributions"]),
        ("Dépôts publics", repos["totalCount"]),
        ("Étoiles reçues", sum(n["stargazerCount"] for n in repos["nodes"])),
    ]
    body = []
    for i, (label, value) in enumerate(rows):
        y = 82 + i * 28
        body.append(
            f'  <g class="fade" style="animation-delay:{0.15 * i:.2f}s">'
            f'<text x="24" y="{y}" font-size="14" fill="{VIOLET}">▸</text>'
            f'<text x="44" y="{y}" font-size="14" fill="{TEXT}">{escape(label)}</text>'
            f'<text x="376" y="{y}" font-size="15" font-weight="bold" fill="{CYAN}" text-anchor="end">{value}</text></g>'
        )
    return frame(400, 82 + len(rows) * 28, "> git stats --live", "\n".join(body))


def langs_card(u, top=5):
    sizes, colors = Counter(), {}
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            sizes[e["node"]["name"]] += e["size"]
            colors[e["node"]["name"]] = e["node"]["color"] or CYAN
    total = sum(sizes.values()) or 1
    langs = sizes.most_common(top)
    body = []
    if not langs:
        body.append(f'  <text x="24" y="86" font-size="14" fill="{MUTED}">Aucun code public pour l\'instant.</text>')
    bar_x, bar_w = 24, 352
    for i, (name, size) in enumerate(langs):
        pct = 100 * size / total
        y = 80 + i * 30
        w = max(bar_w * pct / 100, 3)
        body.append(
            f'  <g class="fade" style="animation-delay:{0.15 * i:.2f}s">'
            f'<text x="24" y="{y}" font-size="13" fill="{TEXT}">{escape(name)}</text>'
            f'<text x="376" y="{y}" font-size="13" fill="{CYAN}" text-anchor="end">{pct:.1f}%</text>'
            f'<rect x="{bar_x}" y="{y + 6}" width="{bar_w}" height="6" rx="3" fill="#1B2030"/>'
            f'<rect x="{bar_x}" y="{y + 6}" width="{w:.1f}" height="6" rx="3" fill="{colors[name]}" '
            f'style="transform-origin:{bar_x}px 0;transform-box:view-box;animation:grow 1s ease {0.15 * i:.2f}s both"/></g>'
        )
    h = 80 + max(len(langs), 1) * 30 + 6
    return frame(400, max(h, 110), "> top_languages", "\n".join(body))


def main():
    login, out = sys.argv[1], sys.argv[2]
    user = json.load(open(sys.argv[3])) if len(sys.argv) > 3 else fetch(login)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "stats.svg"), "w", encoding="utf-8") as f:
        f.write(stats_card(user))
    with open(os.path.join(out, "langs.svg"), "w", encoding="utf-8") as f:
        f.write(langs_card(user))
    print("Cards written to", out)


if __name__ == "__main__":
    main()
