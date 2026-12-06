#!/usr/bin/env python3
"""Builds assets/header-dark.svg and assets/header-light.svg.

Clean, self-contained SVG: text is outlined from the real fonts (so it looks the
same for every viewer) and the gem is a true 3D icosahedron, flat shaded and
back-face culled, animated with SMIL. It spins about a vertex axis, so a 72 degree
turn lands on an identical pose and the loop is seamless.
"""
import math, os
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(ROOT, "fonts")

W, H = 1280, 340
CX, CY, R = 1012, 160, 104
SPIN = 1.25          # seconds per 72 degree step (6.25 s per full turn)
STEPS = 30
LIGHT = (-0.5, -0.78, 0.55)

THEMES = {
    "dark": dict(bg="#120E0B", ink="#F3E9DC", muted="#9C8B7A", acc="#E8833A",
                 glow="#E8833A", glowA=0.22, shadow="#000000", shadowA=0.55,
                 ramp=[(0x45, 0x2B, 0x1E), (0x8A, 0x48, 0x24), (0xE8, 0x83, 0x3A), (0xFF, 0xD8, 0xAE)],
                 edge="#FFE6CC", edgeA=0.18),
    "light": dict(bg="#F6EFE6", ink="#1E1813", muted="#7D6C5C", acc="#C8611E",
                  glow="#E8833A", glowA=0.16, shadow="#5A3A22", shadowA=0.28,
                  ramp=[(0x5A, 0x33, 0x1E), (0xA3, 0x55, 0x28), (0xEB, 0x88, 0x3E), (0xFF, 0xE4, 0xC4)],
                  edge="#FFF6EC", edgeA=0.35),
}

# ---------------- text to outlines ----------------
_fonts = {}
def font(name, wght=None):
    key = (name, wght)
    if key not in _fonts:
        f = TTFont(os.path.join(FONTS, name))
        if wght is not None and "fvar" in f:
            f = instantiateVariableFont(f, {"wght": wght})
        _fonts[key] = f
    return _fonts[key]

def text_path(s, fname, size, x, y, tracking=0.0, wght=None):
    f = font(fname, wght)
    gs = f.getGlyphSet(); cmap = f.getBestCmap(); upm = f["head"].unitsPerEm
    sc = size / upm; pen = SVGPathPen(gs); cx = x
    for ch in s:
        g = cmap.get(ord(ch))
        if g is None: cx += size * 0.3; continue
        tp = TransformPen(pen, (sc, 0, 0, -sc, cx, y))
        gs[g].draw(tp)
        cx += gs[g].width * sc + tracking
    return pen.getCommands(), cx

# ---------------- icosahedron ----------------
def norm(v):
    l = math.sqrt(sum(c * c for c in v)); return tuple(c / l for c in v)
def sub(a, b): return tuple(x - y for x, y in zip(a, b))
def dot(a, b): return sum(x * y for x, y in zip(a, b))
def cross(a, b): return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])

t_ = (1 + 5 ** 0.5) / 2
VS = [norm(v) for v in [(-1,t_,0),(1,t_,0),(-1,-t_,0),(1,-t_,0),(0,-1,t_),(0,1,t_),(0,-1,-t_),(0,1,-t_),(t_,0,-1),(t_,0,1),(-t_,0,-1),(-t_,0,1)]]
FS = [(0,11,5),(0,5,1),(0,1,7),(0,7,10),(0,10,11),(1,5,9),(5,11,4),(11,10,2),(10,7,6),(7,1,8),
      (3,9,4),(3,4,2),(3,2,6),(3,6,8),(3,8,9),(4,9,5),(2,4,11),(6,2,10),(8,6,7),(9,8,1)]
FS = [f if dot(cross(sub(VS[f[1]], VS[f[0]]), sub(VS[f[2]], VS[f[0]])), VS[f[0]]) > 0 else (f[0], f[2], f[1]) for f in FS]

# rotate so vertex 0 points straight up (screen -y)
AX = VS[0]
def align(v):
    # Rodrigues: rotate AX onto (0,-1,0)
    target = (0, -1, 0)
    k = cross(AX, target); s = math.sqrt(dot(k, k)); c = dot(AX, target)
    if s < 1e-9: return v
    k = tuple(x / s for x in k); ang = math.atan2(s, c)
    kv = cross(k, v); kd = dot(k, v)
    return tuple(v[i] * math.cos(ang) + kv[i] * math.sin(ang) + k[i] * kd * (1 - math.cos(ang)) for i in range(3))
BASE = [align(v) for v in VS]

TILT, ROLL, PERSP = -0.38, 0.16, 6.0
def pose(v, a):
    x, y, z = v
    x, z = x * math.cos(a) + z * math.sin(a), -x * math.sin(a) + z * math.cos(a)        # spin about vertical
    y, z = y * math.cos(TILT) - z * math.sin(TILT), y * math.sin(TILT) + z * math.cos(TILT)
    x, y = x * math.cos(ROLL) - y * math.sin(ROLL), x * math.sin(ROLL) + y * math.cos(ROLL)
    return (x, y, z)
def proj(v):
    s = PERSP / (PERSP - v[2]); return (CX + v[0] * R * s, CY + v[1] * R * s)

def ramp(stops, k):
    k = max(0.0, min(1.0, k)) * (len(stops) - 1)
    i = min(int(k), len(stops) - 2); f = k - i
    return "#%02X%02X%02X" % tuple(round(stops[i][j] + (stops[i + 1][j] - stops[i][j]) * f) for j in range(3))

def gem(T):
    L = norm(LIGHT); hv = norm((L[0], L[1], L[2] + 1)); cam = (0, 0, PERSP)
    out = []
    for fc in FS:
        pts, cols, ops = [], [], []
        for i in range(STEPS + 1):
            a = (2 * math.pi / 5) * i / STEPS
            p = [pose(BASE[j], a) for j in fc]
            n = norm(cross(sub(p[1], p[0]), sub(p[2], p[0])))
            cen = tuple(sum(q[k] for q in p) / 3 for k in range(3))
            front = dot(n, sub(cam, cen)) > 0
            lam = max(0.0, dot(n, L)); spec = max(0.0, dot(n, hv)) ** 14; rim = (1 - max(0.0, n[2])) ** 3
            cols.append(ramp(T["ramp"], 0.16 + 0.62 * lam + 0.32 * spec + 0.16 * rim))
            ops.append("1" if front else "0")
            pts.append(" ".join("%.1f,%.1f" % proj(q) for q in p))
        dur = f"{SPIN}s"
        out.append(
            f'<polygon points="{pts[0]}" fill="{cols[0]}" stroke="{cols[0]}" opacity="{ops[0]}">'
            f'<animate attributeName="points" dur="{dur}" repeatCount="indefinite" values="{";".join(pts)}"/>'
            f'<animate attributeName="fill" dur="{dur}" repeatCount="indefinite" values="{";".join(cols)}"/>'
            f'<animate attributeName="stroke" dur="{dur}" repeatCount="indefinite" values="{";".join(cols)}"/>'
            f'<animate attributeName="opacity" dur="{dur}" repeatCount="indefinite" calcMode="discrete" values="{";".join(ops)}"/>'
            f'</polygon>')
    # facet edges on top, one path per face so they cull with it
    edges = []
    for fc in FS:
        ds, ops = [], []
        for i in range(STEPS + 1):
            a = (2 * math.pi / 5) * i / STEPS
            p = [pose(BASE[j], a) for j in fc]
            n = norm(cross(sub(p[1], p[0]), sub(p[2], p[0])))
            cen = tuple(sum(q[k] for q in p) / 3 for k in range(3))
            ops.append("1" if dot(n, sub(cam, cen)) > 0 else "0")
            ds.append(" ".join("%.1f,%.1f" % proj(q) for q in p))
        edges.append(
            f'<polygon points="{ds[0]}" opacity="{ops[0]}">'
            f'<animate attributeName="points" dur="{SPIN}s" repeatCount="indefinite" values="{";".join(ds)}"/>'
            f'<animate attributeName="opacity" dur="{SPIN}s" repeatCount="indefinite" calcMode="discrete" values="{";".join(ops)}"/>'
            f'</polygon>')
    return "".join(out), "".join(edges)

def build(theme):
    T = THEMES[theme]
    label, _ = text_path("Y0DAC  ·  GIZA, EGYPT", "JetBrainsMono.ttf", 13, 72, 84, tracking=2.6, wght=450)
    name, _ = text_path("Eyad Elhusainy", "InstrumentSerif-Regular.ttf", 86, 66, 172, tracking=-0.6)
    role, _ = text_path("UI/UX designer and 3D artist", "InterTight.ttf", 23, 72, 216, tracking=0, wght=420)
    work, _ = text_path("DESIGNER AT MAGICAL GAP", "JetBrainsMono.ttf", 13, 72, 270, tracking=2.6, wght=500)
    faces, edges = gem(T)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Eyad Elhusainy, UI/UX designer and 3D artist">
<defs>
  <radialGradient id="glow" cx="{CX}" cy="{CY + 6}" r="300" gradientUnits="userSpaceOnUse">
    <stop offset="0" stop-color="{T["glow"]}" stop-opacity="{T["glowA"]}"/><stop offset="1" stop-color="{T["glow"]}" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="shadow" cx="0.5" cy="0.5" r="0.5">
    <stop offset="0" stop-color="{T["shadow"]}" stop-opacity="{T["shadowA"]}"/><stop offset="1" stop-color="{T["shadow"]}" stop-opacity="0"/>
  </radialGradient>
</defs>
<style>
  .up{{animation:up .9s cubic-bezier(.16,1,.3,1) backwards}}
  @keyframes up{{from{{opacity:0;transform:translateY(14px)}}}}
  .gem{{transform-origin:{CX}px {CY}px;animation:gem 1.1s cubic-bezier(.16,1,.3,1) .15s backwards}}
  @keyframes gem{{from{{opacity:0;transform:scale(.82) rotate(-8deg)}}}}
  .float{{animation:float 4s ease-in-out 1.2s infinite}}
  @keyframes float{{50%{{transform:translateY(-6px)}}}}
  .shadow{{transform-origin:{CX}px 300px;animation:shadow 4s ease-in-out 1.2s infinite}}
  @keyframes shadow{{50%{{transform:scale(.9);opacity:.75}}}}
  @media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>
<rect width="{W}" height="{H}" rx="18" fill="{T["bg"]}"/>
<rect width="{W}" height="{H}" rx="18" fill="url(#glow)"/>
<g fill="{T["muted"]}" class="up" style="animation-delay:.05s"><path d="{label}"/></g>
<g fill="{T["ink"]}" class="up" style="animation-delay:.15s"><path d="{name}"/></g>
<g fill="{T["ink"]}" opacity=".86" class="up" style="animation-delay:.28s"><path d="{role}"/></g>
<g fill="{T["acc"]}" class="up" style="animation-delay:.4s"><path d="{work}"/></g>
<ellipse class="shadow" cx="{CX}" cy="300" rx="118" ry="13" fill="url(#shadow)"/>
<g class="gem"><g class="float">
  <g stroke-width="0.6" stroke-linejoin="round">{faces}</g>
  <g fill="none" stroke="{T["edge"]}" stroke-opacity="{T["edgeA"]}" stroke-width="1" stroke-linejoin="round">{edges}</g>
</g></g>
</svg>'''

if __name__ == "__main__":
    for th in THEMES:
        p = os.path.join(ROOT, "assets", f"header-{th}.svg")
        open(p, "w").write(build(th))
        print(p, os.path.getsize(p) // 1024, "KB")
