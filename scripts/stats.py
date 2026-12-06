#!/usr/bin/env python3
"""Builds the GitHub stats graphics (dark only) from the GitHub API:

  assets/stats-card.svg    stars, commits, PRs, issues, repos contributed to
  assets/stats-langs.svg   top languages by commit (donut)
  assets/stats-streak.svg  total contributions, current streak, longest streak

Needs the `gh` CLI (logged in locally, or GH_TOKEN set in Actions).
Runs daily from .github/workflows/stats.yml.
"""
import datetime as dt, json, math, os, re, subprocess, sys
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from header import text_path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
USER = "y0dac"
T = dict(bg="#16110D", border="#2A2019", ink="#F3E9DC", muted="#9C8B7A", line="#3A2D24", acc="#E8833A")
SLICES = ["#E8833A", "#F3C08E", "#B5552A", "#8C7B6B", "#5A463A"]       # donut, warm ramp
GITHUB = "M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12"

# ---------------- data ----------------
def gql(query, **v):
    args = ["gh", "api", "graphql", "-f", f"query={query}"]
    for k, x in v.items(): args += ["-f", f"{k}={x}"]
    return json.loads(subprocess.check_output(args))["data"]["user"]

def fetch():
    u = gql("""query($l:String!){user(login:$l){createdAt pullRequests{totalCount} issues{totalCount}
      repositoriesContributedTo(first:1,contributionTypes:[COMMIT,ISSUE,PULL_REQUEST,REPOSITORY]){totalCount}
      repositories(ownerAffiliations:OWNER,isFork:false,first:100){nodes{stargazerCount}}}}""", l=USER)
    start = dt.datetime.fromisoformat(u["createdAt"].replace("Z", "+00:00"))
    now = dt.datetime.now(dt.timezone.utc)
    commits, total, langs, days = 0, 0, Counter(), {}
    y = start
    while y < now:                       # the API allows at most one year per query
        e = min(y + dt.timedelta(days=365), now)
        c = gql("""query($l:String!,$f:DateTime!,$t:DateTime!){user(login:$l){contributionsCollection(from:$f,to:$t){
            totalCommitContributions
            commitContributionsByRepository(maxRepositories:100){repository{primaryLanguage{name}} contributions{totalCount}}
            contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}""",
                l=USER, f=y.isoformat(), t=e.isoformat())["contributionsCollection"]
        commits += c["totalCommitContributions"]
        total += c["contributionCalendar"]["totalContributions"]
        for r in c["commitContributionsByRepository"]:
            lang = (r["repository"]["primaryLanguage"] or {}).get("name")
            if lang: langs[lang] += r["contributions"]["totalCount"]
        for w in c["contributionCalendar"]["weeks"]:
            for d in w["contributionDays"]: days[d["date"]] = d["contributionCount"]
        y = e
    dates = sorted(days)
    best, run, run_start, best_span = 0, 0, None, (None, None)
    for d in dates:
        if days[d]:
            run_start = d if run == 0 else run_start; run += 1
            if run > best: best, best_span = run, (run_start, d)
        else: run = 0
    # current streak: today may still be empty, so count from yesterday in that case
    i = len(dates) - 1
    if i >= 0 and not days[dates[i]]: i -= 1
    cur_end = dates[i] if i >= 0 else None
    cur = 0
    while i >= 0 and days[dates[i]]: cur += 1; i -= 1
    return dict(stars=sum(n["stargazerCount"] for n in u["repositories"]["nodes"]), commits=commits,
                prs=u["pullRequests"]["totalCount"], issues=u["issues"]["totalCount"],
                contributed=u["repositoriesContributedTo"]["totalCount"], total=total, since=start.date().isoformat(),
                langs=langs.most_common(5), cur=cur, cur_end=cur_end, cur_start=dates[i + 1] if cur else None,
                best=best, best_span=best_span)

# ---------------- drawing helpers ----------------
def txt(s, font, size, x, y, fill, track=0.0, wght=None, anchor="start"):
    if anchor != "start":
        _, w = text_path(s, font, size, 0, 0, tracking=track, wght=wght)
        x = x - (w if anchor == "end" else w / 2)
    d, _ = text_path(s, font, size, x, y, tracking=track, wght=wght)
    return f'<path fill="{fill}" d="{d}"/>'
def serif(s, size, x, y, fill=T["ink"], **k): return txt(s, "InstrumentSerif-Regular.ttf", size, x, y, fill, -0.4, **k)
def sans(s, size, x, y, fill=T["ink"], **k): return txt(s, "InterTight.ttf", size, x, y, fill, 0, 430, **k)
def big(s, x, y, fill=T["ink"]): return txt(s, "InterTight.ttf", 64, x, y, fill, -1.5, 560, anchor="middle")
def mono(s, size, x, y, fill=T["muted"], **k): return txt(s, "JetBrainsMono.ttf", size, x, y, fill, 1.6, 500, **k)

def fmt_date(iso, year=True):
    d = dt.date.fromisoformat(iso); s = f"{d.strftime('%b')} {d.day}"
    return f"{s}, {d.year}" if year else s

def frame(w, h, body, label, css=""):
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{label}">
<style>.up{{animation:up .9s cubic-bezier(.16,1,.3,1) backwards}}@keyframes up{{from{{opacity:0;transform:translateY(10px)}}}}{css}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>
<rect x=".75" y=".75" width="{w - 1.5}" height="{h - 1.5}" rx="16" fill="{T["bg"]}" stroke="{T["border"]}" stroke-width="1.5"/>
{body}
</svg>'''
    return re.sub(r"(\d+\.\d)\d+", r"\1", svg)

def icon(kind, x, y):
    """20px line icons, (x, y) = top-left"""
    g = f'<g transform="translate({x} {y})" fill="none" stroke="{T["acc"]}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
    if kind == "star":
        pts = " ".join("%.1f,%.1f" % (10 + (9.5 if i % 2 == 0 else 4) * math.sin(i * math.pi / 5),
                                      10.8 - (9.5 if i % 2 == 0 else 4) * math.cos(i * math.pi / 5)) for i in range(10))
        g += f'<polygon points="{pts}"/>'
    elif kind == "commit":
        g += '<circle cx="10" cy="10" r="4"/><path d="M0 10h6M14 10h6"/>'
    elif kind == "pr":
        g += ('<circle cx="4.5" cy="4" r="2.5"/><circle cx="4.5" cy="16" r="2.5"/><circle cx="15.5" cy="16" r="2.5"/>'
              '<path d="M4.5 6.5v7M15.5 13.5V7a3 3 0 0 0-3-3H9M11 1.5 8.5 4 11 6.5"/>')
    elif kind == "issue":
        g += f'<circle cx="10" cy="10" r="8.5"/><circle cx="10" cy="10" r="1.6" fill="{T["acc"]}" stroke="none"/>'
    elif kind == "repo":
        g += '<path d="M3.5 16.5V3a1.5 1.5 0 0 1 1.5-1.5h11.5v13H5a1.5 1.5 0 0 0 0 3h2M16.5 14.5v3.5h-4M9 16.5v3l1.5-1 1.5 1v-3"/>'
    return g + "</g>"

# ---------------- graphics ----------------
def stats_card(S):
    W, H = 640, 300
    rows = [("star", "Total stars", S["stars"]), ("commit", "Total commits", S["commits"]), ("pr", "Total PRs", S["prs"]),
            ("issue", "Total issues", S["issues"]), ("repo", "Contributed to", S["contributed"])]
    b = [f'<g class="up">{serif("Stats", 42, 48, 76)}</g>']
    for i, (k, lab, val) in enumerate(rows):
        y = 120 + i * 36
        b.append(f'<g class="up" style="animation-delay:{.08 + i * .06:.2f}s">{icon(k, 50, y - 16)}'
                 f'{sans(lab, 19, 84, y, T["muted"])}{sans(str(val), 19, 260, y)}</g>')
    cx, cy, r = 492, 160, 84
    b.append(f'<g class="up" style="animation-delay:.2s"><circle cx="{cx}" cy="{cy}" r="{r + 16}" fill="{T["acc"]}" opacity=".07"/>'
             f'<path transform="translate({cx - r} {cy - r}) scale({2 * r / 24})" fill="{T["acc"]}" d="{GITHUB}"/></g>')
    return frame(W, H, "\n".join(b), f'GitHub stats: {S["stars"]} stars, {S["commits"]} commits, {S["prs"]} pull requests, '
                                      f'{S["issues"]} issues, contributed to {S["contributed"]} repositories.')

def langs_card(S):
    W, H = 640, 300
    L = S["langs"]; tot = sum(n for _, n in L) or 1
    b = [f'<g class="up">{serif("Top languages by commit", 42, 48, 76)}</g>']
    for i, (name, n) in enumerate(L):
        y = 128 + i * 36
        b.append(f'<g class="up" style="animation-delay:{.08 + i * .06:.2f}s"><rect x="50" y="{y - 15}" width="18" height="18" rx="4" fill="{SLICES[i]}"/>'
                 f'{sans(name, 19, 82, y)}{mono(f"{n / tot * 100:.0f}%", 13, 312, y - 1, anchor="end")}</g>')
    cx, cy, r, sw = 482, 182, 70, 28
    circ = 2 * math.pi * r; acc = 0; arcs = []
    for i, (_, n) in enumerate(L):
        frac = n / tot
        seg = max(frac * circ - (3 if len(L) > 1 else 0), 0.8)
        arcs.append(f'<circle class="seg" style="animation-delay:{.15 + i * .1:.2f}s" cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{SLICES[i]}" '
                    f'stroke-width="{sw}" stroke-dasharray="{seg:.1f} {circ:.1f}" stroke-dashoffset="{-acc:.1f}" transform="rotate(-90 {cx} {cy})"/>')
        acc += frac * circ
    b.append("".join(arcs))
    css = ".seg{animation:seg 1s cubic-bezier(.16,1,.3,1) backwards}@keyframes seg{from{opacity:0}}"
    return frame(W, H, "\n".join(b), "Top languages by commit: " + ", ".join(f"{n} {c / tot * 100:.0f}%" for n, c in L), css)

def streak_card(S):
    W, H = 1000, 300
    c1, c2, c3 = 170, 500, 830
    b = []
    b.append(f'<g class="up">{big(str(S["total"]), c1, 150)}'
             f'{sans("Total contributions", 20, c1, 200, anchor="middle")}'
             f'{mono((fmt_date(S["since"]) + " - present").upper(), 12, c1, 234, anchor="middle")}</g>')
    r, cy = 68, 136
    gap = 50
    b.append(f'<circle cx="{c2}" cy="{cy}" r="{r}" fill="none" stroke="{T["line"]}" stroke-width="6" '
             f'stroke-dasharray="{2 * math.pi * r - gap:.1f} 999" stroke-dashoffset="{-gap / 2:.1f}" transform="rotate(-90 {c2} {cy})"/>'
             f'<circle class="ring" cx="{c2}" cy="{cy}" r="{r}" fill="none" stroke="{T["acc"]}" stroke-width="6" stroke-linecap="round" '
             f'stroke-dasharray="{2 * math.pi * r - gap:.1f} 999" stroke-dashoffset="{-gap / 2:.1f}" transform="rotate(-90 {c2} {cy})"/>')
    fy = cy - r
    flame = (f'M{c2} {fy - 20} C{c2 + 4} {fy - 12} {c2 + 12} {fy - 8} {c2 + 12} {fy + 2} C{c2 + 12} {fy + 10} {c2 + 7} {fy + 15} {c2} {fy + 15} '
             f'C{c2 - 7} {fy + 15} {c2 - 12} {fy + 10} {c2 - 12} {fy + 2} C{c2 - 12} {fy - 4} {c2 - 7} {fy - 7} {c2 - 4} {fy - 13} '
             f'C{c2 - 3} {fy - 7} {c2 - 1} {fy - 5} {c2} {fy - 20}Z')
    inner = (f'M{c2} {fy - 2} C{c2 + 3} {fy + 2} {c2 + 6} {fy + 5} {c2 + 6} {fy + 8} C{c2 + 6} {fy + 11} {c2 + 3} {fy + 12} {c2} {fy + 12} '
             f'C{c2 - 3} {fy + 12} {c2 - 6} {fy + 11} {c2 - 6} {fy + 8} C{c2 - 6} {fy + 5} {c2 - 2} {fy + 3} {c2} {fy - 2}Z')
    b.append(f'<g class="flame"><path fill="{T["acc"]}" d="{flame}"/><path fill="{T["bg"]}" d="{inner}"/></g>')
    if S["cur"] > 1: cur_dates = f'{fmt_date(S["cur_start"], False)} - {fmt_date(S["cur_end"], False)}'
    else: cur_dates = fmt_date(S["cur_end"], False) if S["cur_end"] else ""
    b.append(f'<g class="up" style="animation-delay:.1s">{big(str(S["cur"]), c2, cy + 23)}'
             f'{sans("Current streak", 20, c2, 246, T["acc"], anchor="middle")}{mono(cur_dates.upper(), 12, c2, 276, anchor="middle")}</g>')
    a, z = S["best_span"]
    span = f"{fmt_date(a, False)} - {fmt_date(z, False)}".upper() if a else ""
    b.append(f'<g class="up" style="animation-delay:.2s">{big(str(S["best"]), c3, 150)}'
             f'{sans("Longest streak", 20, c3, 200, anchor="middle")}{mono(span, 12, c3, 234, anchor="middle")}</g>')
    b.append(f'<g stroke="{T["line"]}" stroke-width="1.5"><line x1="335" y1="56" x2="335" y2="244"/><line x1="665" y1="56" x2="665" y2="244"/></g>')
    css = (".ring{animation:ring 1.4s cubic-bezier(.16,1,.3,1) .2s backwards}@keyframes ring{from{stroke-dasharray:0 999}}"
           f".flame{{transform-origin:{c2}px {fy + 15}px;animation:flick 2.4s ease-in-out infinite}}@keyframes flick{{50%{{transform:scale(.92,1.07)}}}}")
    return frame(W, H, "\n".join(b), f'{S["total"]} total contributions since {fmt_date(S["since"])}. '
                                      f'Current streak {S["cur"]} days, longest streak {S["best"]} days.', css)

if __name__ == "__main__":
    S = fetch()
    for name, fn in (("card", stats_card), ("langs", langs_card), ("streak", streak_card)):
        p = os.path.join(ROOT, "assets", f"stats-{name}.svg")
        open(p, "w").write(fn(S))
        print(os.path.basename(p), os.path.getsize(p) // 1024, "KB")
    print(S)
