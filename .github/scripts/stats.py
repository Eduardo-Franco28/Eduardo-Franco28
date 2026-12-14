"""Gera os cards de atividade do GitHub (assets/stats-dark.svg e stats-light.svg).

Roda na GitHub Action todo dia. Sem dependencias: so a biblioteca padrao.
Uso local: GH_TOKEN=<token> GH_LOGIN=Eduardo-Franco28 python .github/scripts/stats.py
"""

import json
import os
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

LOGIN = os.environ.get("GH_LOGIN", "Eduardo-Franco28")
TOKEN = os.environ["GH_TOKEN"]
OUT = Path(__file__).resolve().parents[2] / "assets"

MONTHS = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]

THEMES = {
    "dark": {
        "bg": "#0D1117", "card": "#111A2E", "border": "#1E2B47", "text": "#F4F5F7",
        "muted": "#94A3B8", "accent": "#60A5FA", "bar": "#60A5FA", "bar_empty": "#1E2B47",
    },
    "light": {
        "bg": "#FFFFFF", "card": "#F6F8FB", "border": "#D8E0EC", "text": "#0F172A",
        "muted": "#475569", "accent": "#2563EB", "bar": "#3B82F6", "bar_empty": "#E2E8F0",
    },
}


def graphql(query, variables):
    body = json.dumps({"query": query, "variables": variables}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"bearer {TOKEN}", "User-Agent": "profile-stats"},
    )
    with urllib.request.urlopen(req) as res:
        data = json.load(res)
    if "errors" in data:
        raise SystemExit(data["errors"])
    return data["data"]


def collect():
    base = graphql(
        """query($login: String!) { user(login: $login) {
            contributionsCollection { contributionYears }
            pullRequests { totalCount }
            merged: pullRequests(states: MERGED) { totalCount }
            issues { totalCount }
            repositories(ownerAffiliations: OWNER, isFork: false) { totalCount }
        } }""",
        {"login": LOGIN},
    )["user"]

    commits = contributions = 0
    commits_year = {}
    days = []
    for year in base["contributionsCollection"]["contributionYears"]:
        start = datetime(year, 1, 1, tzinfo=timezone.utc)
        end = min(datetime(year, 12, 31, 23, 59, 59, tzinfo=timezone.utc), datetime.now(timezone.utc))
        c = graphql(
            """query($login: String!, $from: DateTime!, $to: DateTime!) { user(login: $login) {
                contributionsCollection(from: $from, to: $to) {
                    totalCommitContributions restrictedContributionsCount
                    contributionCalendar { totalContributions
                        weeks { contributionDays { date contributionCount } } }
                } } }""",
            {"login": LOGIN, "from": start.isoformat(), "to": end.isoformat()},
        )["user"]["contributionsCollection"]
        commits += c["totalCommitContributions"]
        commits_year[year] = c["totalCommitContributions"]
        contributions += c["contributionCalendar"]["totalContributions"]
        for week in c["contributionCalendar"]["weeks"]:
            for d in week["contributionDays"]:
                days.append((date.fromisoformat(d["date"]), d["contributionCount"]))

    days.sort()
    return {
        "contributions": contributions,
        "commits": commits,
        "prs": base["pullRequests"]["totalCount"],
        "merged": base["merged"]["totalCount"],
        "issues": base["issues"]["totalCount"],
        "repos": base["repositories"]["totalCount"],
        "commits_year": commits_year.get(date.today().year, 0),
        "days": days,
    }


def active_days(days):
    """Dias com pelo menos uma contribuicao nos ultimos 365 dias."""
    since = date.today() - timedelta(days=365)
    return sum(1 for d, count in days if d > since and count)


def monthly(days):
    today = date.today()
    keys = []
    y, m = today.year, today.month
    for _ in range(12):
        keys.append((y, m))
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    keys.reverse()
    totals = {k: 0 for k in keys}
    for d, count in days:
        if (d.year, d.month) in totals:
            totals[(d.year, d.month)] += count
    return [(MONTHS[m - 1], totals[(y, m)]) for y, m in keys]


def fmt(n):
    return f"{n:,}".replace(",", ".")


def render(stats, theme):
    t = THEMES[theme]
    active = active_days(stats["days"])
    months = monthly(stats["days"])
    updated = date.today().strftime("%d/%m/%Y")
    W, H = 800, 330

    tiles = [
        ("Contribuições", fmt(stats["contributions"]), "desde 2024"),
        ("Commits", fmt(stats["commits"]), f"{fmt(stats['commits_year'])} em {date.today().year}"),
        ("Pull requests", fmt(stats["prs"]), f"{fmt(stats['merged'])} com merge"),
        ("Dias ativos", fmt(active), "no último ano"),
    ]

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        f'role="img" aria-label="Atividade de {LOGIN} no GitHub">',
        "<style>",
        "text{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Inter,Helvetica,Arial,sans-serif}",
        ".mono{font-family:ui-monospace,SFMono-Regular,Consolas,'Liberation Mono',monospace}",
        "@keyframes up{from{transform:scaleY(0)}to{transform:scaleY(1)}}",
        "@keyframes fade{from{opacity:0}to{opacity:1}}",
        ".bar{transform-box:fill-box;transform-origin:bottom;animation:up .8s cubic-bezier(.22,1,.36,1) both}",
        ".tile{animation:fade .6s ease-out both}",
        "</style>",
        f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="14" fill="{t["card"]}" stroke="{t["border"]}"/>',
        f'<text x="28" y="40" class="mono" font-size="12" letter-spacing="2.4" fill="{t["accent"]}">ATIVIDADE NO GITHUB</text>',
        f'<text x="{W - 28}" y="40" class="mono" font-size="11" text-anchor="end" fill="{t["muted"]}">atualizado em {updated}</text>',
    ]

    tile_w, gap, x0, y0 = 176, 12, 28, 60
    for i, (label, value, note) in enumerate(tiles):
        x = x0 + i * (tile_w + gap)
        parts += [
            f'<g class="tile" style="animation-delay:{i * 0.08:.2f}s">',
            f'<rect x="{x}" y="{y0}" width="{tile_w}" height="92" rx="10" fill="{t["bg"]}" stroke="{t["border"]}"/>',
            f'<text x="{x + 16}" y="{y0 + 26}" font-size="12" fill="{t["muted"]}">{label}</text>',
            f'<text x="{x + 16}" y="{y0 + 58}" font-size="26" font-weight="700" fill="{t["text"]}">{value}</text>',
            f'<text x="{x + 16}" y="{y0 + 79}" font-size="11" fill="{t["accent"]}">{note}</text>',
            "</g>",
        ]

    # grafico: contribuicoes por mes, ultimos 12 meses
    cy, ch = 186, 96
    parts.append(
        f'<text x="28" y="{cy}" font-size="12" fill="{t["muted"]}">Contribuições por mês · últimos 12 meses</text>'
    )
    peak = max((v for _, v in months), default=0) or 1
    area_x, area_w = 28, W - 56
    slot = area_w / len(months)
    bar_w = slot * 0.56
    base_y = cy + 18 + ch
    for i, (label, value) in enumerate(months):
        bx = area_x + i * slot + (slot - bar_w) / 2
        h = max(4, value / peak * ch) if value else 4
        fill = t["bar"] if value else t["bar_empty"]
        parts += [
            f'<rect class="bar" style="animation-delay:{0.2 + i * 0.04:.2f}s" x="{bx:.1f}" y="{base_y - h:.1f}" '
            f'width="{bar_w:.1f}" height="{h:.1f}" rx="4" fill="{fill}"/>',
            f'<text x="{bx + bar_w / 2:.1f}" y="{base_y + 16}" font-size="11" text-anchor="middle" fill="{t["muted"]}">{label}</text>',
        ]
        if value:
            parts.append(
                f'<text x="{bx + bar_w / 2:.1f}" y="{base_y - h - 6:.1f}" font-size="10" text-anchor="middle" '
                f'fill="{t["text"]}">{value}</text>'
            )

    parts.append("</svg>")
    return "\n".join(parts)


def main():
    stats = collect()
    OUT.mkdir(parents=True, exist_ok=True)
    for theme in THEMES:
        (OUT / f"stats-{theme}.svg").write_text(render(stats, theme), encoding="utf-8")
    print({k: v for k, v in stats.items() if k != "days"})


if __name__ == "__main__":
    main()
