#!/usr/bin/env python3
"""Builds the project cards (assets/cards/<slug>-<theme>.svg).

Every card is 640x360: category, name and stack on the left, and a small drawn
illustration in a panel on the right. Design and 3D cards use the warm accent,
biomedical cards a muted teal, so the two sections read as separate groups.
Text is outlined from the fonts like the header.
"""
import math, os, random, re, sys
from html import escape
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from header import text_path
from mesh import Camera, icosphere, frustum, static, animated, rot_z

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "cards")
W, H = 640, 360
PX0, PY0, PX1, PY1 = 312, 24, 616, 336          # illustration panel
PCX, PCY = (PX0 + PX1) / 2, (PY0 + PY1) / 2

BASE = {
    "dark": dict(bg="#16110D", border="#2A2019", panel="#100C09", ink="#F3E9DC", muted="#9C8B7A", line="#3A2D24", dim="#4A3B30"),
    "light": dict(bg="#FBF6F0", border="#E6D9CA", panel="#F2E9DE", ink="#1E1813", muted="#7D6C5C", line="#D9CAB8", dim="#CDBCA8"),
}
ACCENT = {
    ("warm", "dark"): dict(acc="#E8833A", ramp=[(0x45, 0x2B, 0x1E), (0x8A, 0x48, 0x24), (0xE8, 0x83, 0x3A), (0xFF, 0xD8, 0xAE)]),
    ("warm", "light"): dict(acc="#C8611E", ramp=[(0x5A, 0x33, 0x1E), (0xA3, 0x55, 0x28), (0xEB, 0x88, 0x3E), (0xFF, 0xE4, 0xC4)]),
    ("teal", "dark"): dict(acc="#4FB3A9", ramp=[(0x10, 0x2E, 0x2C), (0x1E, 0x66, 0x61), (0x4F, 0xB3, 0xA9), (0xD2, 0xF4, 0xEE)]),
    ("teal", "light"): dict(acc="#2A8A80", ramp=[(0x12, 0x3C, 0x39), (0x22, 0x74, 0x6C), (0x52, 0xB5, 0xAA), (0xDC, 0xF6, 0xF1)]),
}

def mono(s, x, y, size=11, track=1.8, w=480):
    return text_path(s, "JetBrainsMono.ttf", size, x, y, tracking=track, wght=w)[0]

# ---------------- illustrations ----------------
def corridor(T):
    vx0, vy0, vx1, vy1 = PCX - 30, PCY - 44, PCX + 30, PCY + 30      # back wall
    lerp = lambda a, b, d: a + (b - a) * d
    def wall(side, d):          # (x, top, bottom) on the left/right wall at depth d
        x = lerp(PX0 if side < 0 else PX1, vx0 if side < 0 else vx1, d)
        return x, lerp(PY0, vy0, d), lerp(PY1, vy1, d)
    def door(side, d1, d2, h=0.66):
        a, b = wall(side, d1), wall(side, d2)
        ta = a[2] - (a[2] - a[1]) * h; tb = b[2] - (b[2] - b[1]) * h
        return [(a[0], a[2]), (a[0], ta), (b[0], tb), (b[0], b[2])]
    P = lambda pts: " ".join("%.1f,%.1f" % p for p in pts)
    g = [f'<g fill="none" stroke="{T["muted"]}" stroke-opacity=".55" stroke-width="1.2">']
    for cx, cy in ((PX0, PY0), (PX1, PY0), (PX0, PY1), (PX1, PY1)):
        tx = vx0 if cx == PX0 else vx1; ty = vy0 if cy == PY0 else vy1
        g.append(f'<line x1="{cx}" y1="{cy}" x2="{tx}" y2="{ty}"/>')
    g.append(f'<rect x="{vx0}" y="{vy0}" width="{vx1 - vx0}" height="{vy1 - vy0}"/>')
    for d in (0.35, 0.6, 0.78, 0.9):         # floor seams
        l, r = wall(-1, d), wall(1, d)
        g.append(f'<line x1="{l[0]:.1f}" y1="{l[2]:.1f}" x2="{r[0]:.1f}" y2="{r[2]:.1f}" stroke-opacity=".25"/>')
    for d1, d2 in ((0.12, 0.36), (0.55, 0.7)):
        g.append(f'<polygon points="{P(door(-1, d1, d2))}"/>')
    g.append(f'<polygon points="{P(door(1, 0.62, 0.74))}"/>')
    g.append(f'<polygon points="{P(door(1, 0.04, 0.2))}"/>')
    g.append("</g>")
    # the open door: light spilling onto the floor, flickering
    a, b = wall(1, 0.3), wall(1, 0.5)
    dr = door(1, 0.3, 0.5)
    spill = [(a[0], a[2]), (b[0], b[2]), (PCX - 30, PY1 - 30), (PCX + 40, PY1)]
    leaf = [dr[3], dr[2], (dr[2][0] - 30, dr[2][1] - 6), (dr[3][0] - 30, dr[3][1] + 16)]   # hinged on the far edge, swung into the corridor
    g.append(f'<g class="flicker"><polygon points="{P(dr)}" fill="{T["acc"]}" opacity=".85"/>'
             f'<polygon points="{P(spill)}" fill="{T["acc"]}" opacity=".16"/></g>')
    g.append(f'<polygon points="{P(leaf)}" fill="{T["panel"]}" stroke="{T["muted"]}" stroke-opacity=".7" stroke-width="1.2"/>')
    # a figure at the end of the corridor
    fx, fy = PCX - 6, vy1 - 2
    g.append(f'<g class="lurk" fill="{T["ink"]}" opacity=".8"><circle cx="{fx}" cy="{fy - 34}" r="5"/>'
             f'<path d="M{fx - 7} {fy} L{fx - 6} {fy - 26} Q{fx} {fy - 31} {fx + 6} {fy - 26} L{fx + 7} {fy} Z"/></g>')
    css = (".flicker{animation:fl 5s steps(1) infinite}"
           "@keyframes fl{0%,100%{opacity:1}62%{opacity:.35}64%{opacity:1}67%{opacity:.2}69%{opacity:1}}"
           ".lurk{animation:lk 5s ease-in-out infinite}@keyframes lk{0%,55%,100%{opacity:0}62%,75%{opacity:.8}}")
    return "".join(g), css

def portfolio(T):
    x0, y0, x1, y1 = PX0 + 24, PY0 + 34, PX1 - 24, PY1 - 34
    g = [f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" rx="10" fill="{T["bg"]}" stroke="{T["line"]}" stroke-width="1.2"/>',
         f'<line x1="{x0}" y1="{y0 + 24}" x2="{x1}" y2="{y0 + 24}" stroke="{T["line"]}" stroke-width="1.2"/>']
    g += [f'<circle cx="{x0 + 14 + i * 12}" cy="{y0 + 12}" r="3.5" fill="{T["line"]}"/>' for i in range(3)]
    g.append(f'<rect x="{x0 + 64}" y="{y0 + 7}" width="{x1 - x0 - 128}" height="10" rx="5" fill="{T["line"]}" opacity=".6"/>')
    # hero: two text lines and a low-poly gem (the site is Three.js)
    g.append(f'<g fill="{T["ink"]}" opacity=".85"><rect class="b b1" x="{x0 + 18}" y="{y0 + 48}" width="104" height="11" rx="5.5"/>'
             f'<rect class="b b2" x="{x0 + 18}" y="{y0 + 66}" width="76" height="11" rx="5.5"/></g>'
             f'<rect class="b b3" x="{x0 + 18}" y="{y0 + 90}" width="46" height="16" rx="8" fill="{T["acc"]}"/>')
    cam = Camera(x1 - 62, y0 + 78, 40, yaw=0.5, tilt=-0.35)
    g.append(f'<g class="gemspin" stroke-width=".6" stroke-linejoin="round">{static(cam, icosphere((0, 0, 0), 1, 0), T["ramp"])}</g>')
    cw = (x1 - x0 - 36 - 16) / 3
    for i in range(3):
        cx = x0 + 18 + i * (cw + 8)
        g.append(f'<g class="b b{4 + i}"><rect x="{cx:.1f}" y="{y0 + 128}" width="{cw:.1f}" height="70" rx="6" fill="{T["line"]}" opacity=".55"/>'
                 f'<rect x="{cx + 8:.1f}" y="{y0 + 206}" width="{cw * .7:.1f}" height="7" rx="3.5" fill="{T["line"]}"/></g>')
    css = "".join(f".b{i}{{animation:rise 6s cubic-bezier(.16,1,.3,1) {0.12 * i:.2f}s infinite}}" for i in range(1, 7))
    css += ("@keyframes rise{0%{opacity:0;transform:translateY(10px)}12%,88%{opacity:1;transform:none}100%{opacity:0}}"
            f".gemspin{{transform-origin:{x1 - 62}px {y0 + 78}px;animation:bob 3s ease-in-out infinite}}"
            "@keyframes bob{50%{transform:translateY(-5px)}}")
    return "".join(g), css

def joint(T):
    cam = Camera(PCX - 6, PCY - 18, 58, yaw=-0.5, tilt=-0.25)
    st = T["ramp"]
    upper = frustum(-2.3, 0.2, -0.55, 0.26, sides=7)
    upper = [tuple(rot_z(p, 0.5) for p in f) for f in upper]
    ball = icosphere((0, 0, 0), 0.46, 1)
    lower = frustum(0.42, 0.24, 2.3, 0.18, sides=7)
    swing = math.radians(38)
    ts = [i / 30 for i in range(31)]
    move = lambda p, t: rot_z(p, swing * math.sin(2 * math.pi * t))
    # range of motion arc behind the bone
    r = 150; a0, a1 = math.pi / 2 - swing, math.pi / 2 + swing
    ox, oy = PCX - 6, PCY - 18
    arc = (f'<path d="M{ox + r * math.cos(a0):.1f} {oy + r * math.sin(a0):.1f} A{r} {r} 0 0 1 {ox + r * math.cos(a1):.1f} {oy + r * math.sin(a1):.1f}" '
           f'fill="none" stroke="{T["acc"]}" stroke-width="1.4" stroke-dasharray="3 6" opacity=".8"/>')
    ticks = "".join(f'<circle cx="{ox + r * math.cos(a):.1f}" cy="{oy + r * math.sin(a):.1f}" r="3.5" fill="{T["acc"]}"/>' for a in (a0, a1))
    body = (arc + ticks + f'<g stroke-width=".6" stroke-linejoin="round">{static(cam, upper, st)}'
            f'{animated(cam, lower, move, ts, st, 4)}{static(cam, ball, st)}</g>')
    return body, ""

def rehub(T):
    w, h = 132, 248; x, y = PCX - w / 2, PCY - h / 2
    ring_r = 34; circ = 2 * math.pi * ring_r; cx, cy = PCX, y + 78
    g = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="22" fill="{T["bg"]}" stroke="{T["line"]}" stroke-width="1.5"/>',
         f'<rect x="{PCX - 16}" y="{y + 10}" width="32" height="6" rx="3" fill="{T["line"]}"/>',
         f'<circle cx="{cx}" cy="{cy}" r="{ring_r}" fill="none" stroke="{T["line"]}" stroke-width="9"/>',
         f'<circle class="ring" cx="{cx}" cy="{cy}" r="{ring_r}" fill="none" stroke="{T["acc"]}" stroke-width="9" stroke-linecap="round" '
         f'stroke-dasharray="{circ:.1f}" stroke-dashoffset="{circ:.1f}" transform="rotate(-90 {cx} {cy})"/>']
    for i in range(3):
        ry = y + 138 + i * 30
        g.append(f'<circle cx="{x + 22}" cy="{ry}" r="7" fill="none" stroke="{T["line"]}" stroke-width="1.5"/>'
                 f'<circle class="chk c{i}" cx="{x + 22}" cy="{ry}" r="7" fill="{T["acc"]}"/>'
                 f'<rect x="{x + 38}" y="{ry - 4}" width="{70 - i * 12}" height="8" rx="4" fill="{T["line"]}"/>')
    css = (f".ring{{animation:fill 6s cubic-bezier(.45,0,.2,1) infinite}}"
           f"@keyframes fill{{0%{{stroke-dashoffset:{circ:.1f}}}60%,90%{{stroke-dashoffset:{circ * .22:.1f}}}100%{{stroke-dashoffset:{circ:.1f}}}}}"
           + "".join(f".c{i}{{animation:chk 6s infinite;animation-delay:{0.6 + i * 0.9}s}}" for i in range(3))
           + ".chk{opacity:0}@keyframes chk{0%{opacity:0}6%,50%{opacity:1}60%,100%{opacity:0}}")
    return "".join(g), css

def ecg(T):
    # a few beats of a stylized ECG, P-QRS-T
    base, x0, x1 = PY0 + 112, PX0 + 18, PX1 - 18
    beat = [(0, 0), (10, 0), (16, -8), (22, 0), (30, 0), (33, 6), (37, -56), (41, 16), (45, 0), (60, 0), (70, -14), (80, 0), (92, 0)]
    pts, x = [], x0
    while x + 92 <= x1:
        pts += [(x + bx, base + by) for bx, by in beat]; x += 92
    pts.append((x1, base))
    d = "M" + " L".join("%.1f %.1f" % p for p in pts)
    length = sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
    hb = x0 + 92 + 24          # highlight the second QRS
    g = [f'<g stroke="{T["line"]}" stroke-width="1" opacity=".6">'
         + "".join(f'<line x1="{x0}" y1="{base - 60 + i * 30}" x2="{x1}" y2="{base - 60 + i * 30}"/>' for i in range(4)) + "</g>",
         f'<path class="trace" d="{d}" fill="none" stroke="{T["acc"]}" stroke-width="2" stroke-linejoin="round" '
         f'stroke-dasharray="{length:.0f}" stroke-dashoffset="{length:.0f}"/>',
         f'<rect class="hit" x="{hb - 4}" y="{base - 70}" width="36" height="96" rx="6" fill="none" stroke="{T["ink"]}" stroke-width="1.2" stroke-dasharray="4 4"/>',
         f'<g fill="{T["muted"]}"><path d="{mono("ECG", x0, PY0 + 30, 9, 1.6)}"/><path d="{mono("FFT", x0, PY0 + 196, 9, 1.6)}"/></g>']
    # spectrum bars
    rnd = random.Random(4); n = 22; bw = (x1 - x0) / n
    for i in range(n):
        hgt = 10 + 70 * math.exp(-((i - 4) / 3.2) ** 2) + 26 * math.exp(-((i - 12) / 2.5) ** 2) + rnd.random() * 8
        g.append(f'<rect class="bar" style="animation-delay:{i * 0.04:.2f}s" x="{x0 + i * bw + 2:.1f}" y="{PY1 - 22 - hgt:.1f}" '
                 f'width="{bw - 4:.1f}" height="{hgt:.1f}" rx="2" fill="{T["acc"]}" opacity=".55"/>')
    css = (f".trace{{animation:draw 5s linear infinite}}@keyframes draw{{0%{{stroke-dashoffset:{length:.0f}}}70%,100%{{stroke-dashoffset:0}}}}"
           ".hit{animation:hit 5s infinite}@keyframes hit{0%,30%{opacity:0}36%,92%{opacity:1}100%{opacity:0}}"
           f".bar{{transform-origin:0 {PY1 - 22}px;transform-box:view-box;animation:grow 5s cubic-bezier(.16,1,.3,1) infinite}}"
           "@keyframes grow{0%{transform:scaleY(.2)}20%,90%{transform:none}100%{transform:scaleY(.2)}}")
    return "".join(g), css

def schedule(T):
    cols, rows = 5, 6
    x0, y0 = PX0 + 22, PY0 + 50; cw, rh = (PX1 - PX0 - 44) / cols, (PY1 - PY0 - 72) / rows
    days = "SMTWT"
    g = [f'<g fill="{T["muted"]}">' + "".join(f'<path d="{mono(days[i], x0 + i * cw + cw / 2 - 3, PY0 + 34, 10, 0)}"/>' for i in range(cols)) + "</g>"]
    g.append(f'<g fill="none" stroke="{T["line"]}" stroke-width="1">'
             + "".join(f'<rect x="{x0 + c * cw + 3:.1f}" y="{y0 + r * rh + 3:.1f}" width="{cw - 6:.1f}" height="{rh - 6:.1f}" rx="5"/>'
                       for c in range(cols) for r in range(rows)) + "</g>")
    slots = [(0, 1, 2), (1, 0, 1), (1, 3, 2), (2, 2, 1), (3, 0, 3), (4, 1, 1), (4, 4, 2), (2, 4, 1), (0, 4, 1)]
    for i, (c, r, span) in enumerate(slots):
        op = ".9" if i % 3 == 0 else ".5"
        g.append(f'<rect class="slot" style="animation-delay:{i * 0.35:.2f}s" x="{x0 + c * cw + 3:.1f}" y="{y0 + r * rh + 3:.1f}" '
                 f'width="{cw - 6:.1f}" height="{span * rh - 6:.1f}" rx="5" fill="{T["acc"]}" opacity="{op}"/>')
    css = (".slot{animation:slot 7s cubic-bezier(.16,1,.3,1) infinite backwards}"
           "@keyframes slot{0%{transform:scaleY(0)}8%,88%{transform:none}96%,100%{transform:scaleY(0)}}"
           ".slot{transform-box:fill-box;transform-origin:top}")
    return "".join(g), css

def network(T):
    rnd = random.Random(11)
    nodes = []
    while len(nodes) < 24:
        p = (rnd.uniform(PX0 + 26, PX1 - 26), rnd.uniform(PY0 + 26, PY1 - 56))
        if all(math.dist(p, q) > 40 for q in nodes): nodes.append(p)
    edges = set()
    for i, p in enumerate(nodes):
        for j in sorted(range(len(nodes)), key=lambda j: math.dist(p, nodes[j]))[1:3]:
            edges.add(tuple(sorted((i, j))))
    # BFS from the node nearest the panel centre
    seed = min(range(len(nodes)), key=lambda i: math.dist(nodes[i], (PCX, PCY - 20)))
    dist = {seed: 0}; q = [seed]
    while q:
        a = q.pop(0)
        for e in edges:
            if a in e:
                b = e[1] if e[0] == a else e[0]
                if b not in dist: dist[b] = dist[a] + 1; q.append(b)
    LOOP = 8.0; step = 0.55
    g = [f'<g stroke="{T["line"]}" stroke-width="1.2">' + "".join(
        f'<line x1="{nodes[a][0]:.1f}" y1="{nodes[a][1]:.1f}" x2="{nodes[b][0]:.1f}" y2="{nodes[b][1]:.1f}"/>' for a, b in edges) + "</g>"]
    for i, (x, y) in enumerate(nodes):
        d = dist.get(i, 6)
        on = min(d * step, 4.0) / LOOP; off = min(on + 2.6 / LOOP, 0.9)
        kt = f"0;{on:.3f};{on + 0.02:.3f};{off:.3f};{off + 0.04:.3f};0.96;1"
        vals = f'{T["dim"]};{T["dim"]};{T["acc"]};{T["acc"]};{T["muted"]};{T["muted"]};{T["dim"]}'
        g.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{7 if i == seed else 5.5}" fill="{T["dim"]}" stroke="{T["panel"]}" stroke-width="2">'
                 f'<animate attributeName="fill" dur="{LOOP}s" repeatCount="indefinite" keyTimes="{kt}" values="{vals}"/></circle>')
    ly = PY1 - 22; lx = PX0 + 22
    for k, (lab, col) in enumerate((("POTENTIAL", T["dim"]), ("BOYCOTTING", T["acc"]), ("LAPSED", T["muted"]))):
        g.append(f'<circle cx="{lx + 5}" cy="{ly - 3.5}" r="4.5" fill="{col}"/><g fill="{T["muted"]}"><path d="{mono(lab, lx + 15, ly, 8.5, 1.2)}"/></g>')
        lx += 15 + len(lab) * 6.3 + 20
    return "".join(g), ""

# ---------------- cards ----------------
CARDS = [
    # slug, accent, category, name lines, stack, illustration
    ("haunted-dorms", "warm", "GAME", ["Haunted", "Dorms"], "UNITY · BLENDER", corridor,
     ["A horror adventure set in the", "dorms of Assiut STEM school."]),
    ("portfolio", "warm", "WEBSITE", ["Portfolio"], "NEXT.JS · THREE.JS · GSAP", portfolio,
     ["My portfolio site, with", "real-time 3D and motion."]),
    ("joints-simulator", "teal", "SIMULATOR", ["Joints", "Simulator"], "GODOT · BLENDER", joint,
     ["An educational app that", "shows how human joints move."]),
    ("rehub", "teal", "MOBILE APP", ["ReHub"], "FLUTTER", rehub,
     ["A rehabilitation app."]),
    ("medical-sp-ml", "teal", "RESEARCH", ["Medical", "SP & ML"], "PYTHON", ecg,
     ["Signal processing and machine", "learning on medical data."]),
    ("hospital-management", "teal", "WEB APP", ["Hospital", "Management"], "PYTHON · SQL", schedule,
     ["Patient records and", "scheduling for a hospital."]),
    ("boycott-spread-model", "teal", "SIMULATION", ["Boycott", "Spread Model"], "PYTHON · SD + ABM", network,
     ["How news, social pressure and", "fatigue drive a boycott."]),
]

def card(slug, accent, cat, name, stack, draw, desc, theme):
    T = dict(BASE[theme], **ACCENT[(accent, theme)])
    art, css = draw(T)
    lab = mono(cat, 36, 60, 13, 2.2, 500)
    names, ny = [], 294 - 44 * (len(name) - 1)
    for i, line in enumerate(name):
        p, end = text_path(line, "InstrumentSerif-Regular.ttf", 46, 33, ny + i * 44, tracking=-0.3)
        assert end < PX0 - 8, (slug, line, end)
        names.append(p)
    desc_p = []
    for i, line in enumerate(desc):
        p, end = text_path(line, "InterTight.ttf", 17.5, 36, 98 + i * 24, wght=420)
        assert end < PX0 - 8, (slug, line, end)
        desc_p.append(p)
    stk = mono(stack, 36, 330, 13, 1.4, 500)
    return re.sub(r"(\d+\.\d)\d+", r"\1", f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{escape(" ".join(name))}">
<defs><clipPath id="panel"><rect x="{PX0}" y="{PY0}" width="{PX1 - PX0}" height="{PY1 - PY0}" rx="12"/></clipPath></defs>
<style>{css}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>
<rect x=".75" y=".75" width="{W - 1.5}" height="{H - 1.5}" rx="16" fill="{T["bg"]}" stroke="{T["border"]}" stroke-width="1.5"/>
<rect x="36" y="40" width="22" height="3" rx="1.5" fill="{T["acc"]}" transform="translate(0 -20)"/>
<g fill="{T["muted"]}"><path d="{lab}"/></g>
<g fill="{T["ink"]}" opacity=".72">{"".join(f'<path d="{p}"/>' for p in desc_p)}</g>
<g fill="{T["ink"]}">{"".join(f'<path d="{p}"/>' for p in names)}</g>
<g fill="{T["acc"]}"><path d="{stk}"/></g>
<rect x="{PX0}" y="{PY0}" width="{PX1 - PX0}" height="{PY1 - PY0}" rx="12" fill="{T["panel"]}"/>
<g clip-path="url(#panel)">{art}</g>
</svg>''')

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    only = sys.argv[1:]
    for c in CARDS:
        if only and c[0] not in only: continue
        for th in ("dark",):
            p = os.path.join(OUT, f"{c[0]}-{th}.svg")
            open(p, "w").write(card(*c, th))
            print(f"{c[0]}-{th}.svg", os.path.getsize(p) // 1024, "KB")
