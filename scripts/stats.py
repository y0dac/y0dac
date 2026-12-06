#!/usr/bin/env python3
"""Builds assets/stats-dark.svg and assets/stats-light.svg from the GitHub API.

Shows the last 12 months: contributions, commits, pull requests, active days,
longest streak and the contribution calendar. Needs the `gh` CLI (logged in
locally, or GH_TOKEN set in Actions). Runs daily from .github/workflows/stats.yml.
"""
import datetime, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from header import text_path, THEMES

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
USER = "y0dac"
W, H = 1280, 300
CELL, GAP = 11, 3
HX, HY = 476, 100                     # heatmap origin

QUERY = """query($login:String!){ user(login:$login){ contributionsCollection{
  totalCommitContributions totalPullRequestContributions restrictedContributionsCount
  contributionCalendar{ totalContributions weeks{ contributionDays{ contributionCount date weekday } } } } } }"""

def fetch():
    out = subprocess.check_output(["gh", "api", "graphql", "-f", f"query={QUERY}", "-f", f"login={USER}"])
    c = json.loads(out)["data"]["user"]["contributionsCollection"]
    weeks = [[(d["date"], d["weekday"], d["contributionCount"]) for d in w["contributionDays"]] for w in c["contributionCalendar"]["weeks"]]
    days = [d for w in weeks for d in w]
    best = cur = 0
    for _, _, n in days:
        cur = cur + 1 if n else 0; best = max(best, cur)
    return dict(total=c["contributionCalendar"]["totalContributions"], commits=c["totalCommitContributions"],
                prs=c["totalPullRequestContributions"], active=sum(1 for d in days if d[2]), streak=best, weeks=weeks)

def mono(s, x, y, size=12, track=2.0, w=500):
    return text_path(s, "JetBrainsMono.ttf", size, x, y, tracking=track, wght=w)

def build(S, theme):
    T = dict(THEMES[theme], line="#2C221B" if theme == "dark" else "#E8DCCE")
    acc = T["acc"]
    top = sorted(n for w in S["weeks"] for _, _, n in w if n)
    q = lambda p: top[min(len(top) - 1, int(len(top) * p))] if top else 1
    cuts = [q(.25), q(.5), q(.75)]                       # quartiles like GitHub's own calendar
    def level(n):
        if not n: return 0
        return 1 + sum(n > c for c in cuts)
    LV = {0: (T["line"], 1), 1: (acc, .3), 2: (acc, .5), 3: (acc, .75), 4: (acc, 1)}

    parts = []
    lab, _ = mono("LAST 12 MONTHS ON GITHUB", 56, 70, 13, 2.6)
    parts.append(f'<g fill="{T["muted"]}" class="up"><path d="{lab}"/></g>')
    stats = [(S["total"], "CONTRIBUTIONS"), (S["commits"], "COMMITS"), (S["prs"], "PULL REQUESTS"), (S["active"], "ACTIVE DAYS")]
    for i, (num, name) in enumerate(stats):
        x, y = 56 + (i % 2) * 196, 156 + (i // 2) * 96
        n, _ = text_path(str(num), "InstrumentSerif-Regular.ttf", 64, x - 3, y, tracking=-0.5)
        l, _ = mono(name, x, y + 26, 11.5, 1.8)
        parts.append(f'<g class="up" style="animation-delay:{.08 * i + .1:.2f}s"><path fill="{T["ink"]}" d="{n}"/><path fill="{T["muted"]}" d="{l}"/></g>')

    # calendar
    cells, months, last_m = [], [], None
    for wi, week in enumerate(S["weeks"]):
        x = HX + wi * (CELL + GAP)
        for date, wd, n in week:
            col, op = LV[level(n)]
            cells.append(f'<rect x="{x}" y="{HY + wd * (CELL + GAP)}" width="{CELL}" height="{CELL}" rx="2.5" fill="{col}" opacity="{op}" '
                         f'style="animation-delay:{.2 + wi * .012:.3f}s"/>')
        m = datetime.date.fromisoformat(week[0][0]).strftime("%b").upper()
        if m != last_m and wi < len(S["weeks"]) - 2:
            if last_m is not None: months.append(mono(m, x, HY - 14, 10.5, 1.2)[0])
            last_m = m
    mpaths = "".join('<path d="%s"/>' % p for p in months)
    parts.append(f'<g fill="{T["muted"]}" opacity=".85">{mpaths}</g>')
    parts.append(f'<g class="cells">{"".join(cells)}</g>')

    # footer: streak on the left, legend on the right
    fy = HY + 7 * (CELL + GAP) + 34
    st, _ = mono(f"LONGEST STREAK  {S['streak']} DAYS", HX, fy, 11.5, 1.8)
    parts.append(f'<g fill="{T["muted"]}" class="up" style="animation-delay:.5s"><path d="{st}"/></g>')
    gx = HX + 52 * (CELL + GAP) + CELL
    more, mx = mono("MORE", 0, 0, 10.5, 1.2)
    lw = mx + 8 + 5 * (CELL + 3)
    less, _ = mono("LESS", gx - lw - 46, fy, 10.5, 1.2)
    more, _ = mono("MORE", gx - mx, fy, 10.5, 1.2)
    sw = "".join(f'<rect x="{gx - mx - 8 - (5 - k) * (CELL + 3)}" y="{fy - 10}" width="{CELL}" height="{CELL}" rx="2.5" fill="{LV[k][0]}" opacity="{LV[k][1]}"/>' for k in range(5))
    parts.append(f'<g class="up" style="animation-delay:.5s"><g fill="{T["muted"]}"><path d="{less}"/><path d="{more}"/></g>{sw}</g>')

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="GitHub activity over the last 12 months: {S["total"]} contributions, {S["commits"]} commits, {S["prs"]} pull requests, {S["active"]} active days.">
<style>
  .up{{animation:up .9s cubic-bezier(.16,1,.3,1) backwards}}
  @keyframes up{{from{{opacity:0;transform:translateY(10px)}}}}
  .cells rect{{animation:pop .6s cubic-bezier(.16,1,.3,1) backwards}}
  @keyframes pop{{from{{opacity:0}}}}
  @media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>
<rect width="{W}" height="{H}" rx="18" fill="{T["bg"]}"/>
<line x1="{HX - 52}" y1="56" x2="{HX - 52}" y2="{H - 56}" stroke="{T["line"]}" stroke-width="1.5"/>
{"".join(parts)}
</svg>'''
    return re.sub(r"(\d+\.\d)\d+", r"\1", svg)

if __name__ == "__main__":
    S = fetch()
    for th in THEMES:
        p = os.path.join(ROOT, "assets", f"stats-{th}.svg")
        open(p, "w").write(build(S, th))
        print(p, os.path.getsize(p) // 1024, "KB", {k: v for k, v in S.items() if k != "weeks"})
