#!/usr/bin/env python3
"""Builds assets/header-dark.svg and assets/header-light.svg.

Right side: a phone running a rehab screen and a low-poly knee joint in front of
it. The knee bends and straightens and the range gauge on the phone follows it.

Text is outlined from the real fonts so it looks the same for every viewer.
The knee is real 3D geometry, flat shaded and back-face culled, animated with
SMIL so it plays inside GitHub's <img> sandbox.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mesh import Camera, icosphere, frustum, static, animated, rot_x
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(ROOT, "fonts")

W, H = 1280, 340
LOOP = 6.0           # seconds per flex cycle (bend and straighten)
KEYS = 30            # keyframes per cycle
FLEX = math.radians(70)
GAUGE_MAX = math.radians(120)   # full gauge = 120 degrees of flexion

THEMES = {
    "dark": dict(bg="#120E0B", ink="#F3E9DC", muted="#9C8B7A", acc="#E8833A",
                 glow="#E8833A", glowA=0.22, shadow="#000000", shadowA=0.55,
                 ramp=[(0x45, 0x2B, 0x1E), (0x8A, 0x48, 0x24), (0xE8, 0x83, 0x3A), (0xFF, 0xD8, 0xAE)],
                 edge="#FFE6CC", edgeA=0.18,
                 phone="#231A14", rim="#3A2C22", screen="#18120E", track="#33271F"),
    "light": dict(bg="#F6EFE6", ink="#1E1813", muted="#7D6C5C", acc="#C8611E",
                  glow="#E8833A", glowA=0.16, shadow="#5A3A22", shadowA=0.28,
                  ramp=[(0x5A, 0x33, 0x1E), (0xA3, 0x55, 0x28), (0xEB, 0x88, 0x3E), (0xFF, 0xE4, 0xC4)],
                  edge="#FFF6EC", edgeA=0.35,
                  phone="#E7DACB", rim="#D3C2AF", screen="#FBF6F0", track="#E9DED1"),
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

# ---------------- scene ----------------
KX, KY, KS = 1112, 158, 60          # knee pivot on screen, px per model unit
PIVOT = (0.0, -0.06, 0.0)           # tibia hinges here (between the condyles)

def flex_at(t):                      # t in [0,1] -> bend angle, eased both ways
    return FLEX * (1 - math.cos(2 * math.pi * t)) / 2

def knee(T):
    cam = Camera(KX, KY, KS, yaw=math.radians(-62), tilt=math.radians(-8), roll=math.radians(3))
    st = T["ramp"]
    femur = frustum(-1.75, 0.22, -0.6, 0.24, sides=7) + frustum(-0.6, 0.24, -0.2, 0.38, sides=7)
    condyles = icosphere((-0.19, -0.1, -0.02), 0.29, 1) + icosphere((0.2, -0.1, -0.02), 0.27, 1)
    patella = icosphere((0.0, -0.3, 0.3), 0.15, 1, squash=(1, 1.25, 0.6))
    tibia = (frustum(0.98, 0.19, 1.85, 0.17, sides=7) + frustum(0.58, 0.23, 0.98, 0.19, sides=7)
             + frustum(0.16, 0.4, 0.58, 0.23, sides=7))
    ts = [i / KEYS for i in range(KEYS + 1)]
    def bend(p, t):
        q = (p[0] - PIVOT[0], p[1] - PIVOT[1], p[2] - PIVOT[2])
        q = rot_x(q, -flex_at(t))    # foot swings back (away from the viewer)
        return (q[0] + PIVOT[0], q[1] + PIVOT[1], q[2] + PIVOT[2])
    moving = animated(cam, tibia, bend, ts, st, LOOP)
    still = static(cam, femur, st) + static(cam, condyles, st) + static(cam, patella, st)
    return moving + still

# phone
PX, PY, PW, PH = 880, 36, 156, 272
GX, GY, GR = PX + PW / 2, PY + 136, 46      # gauge centre/radius

def phone(T):
    acc, ink, mut = T["acc"], T["ink"], T["muted"]
    arc = math.pi * GR                       # half circle length
    offs = ";".join("%.1f" % (arc * (1 - flex_at(i / KEYS) / GAUGE_MAX)) for i in range(KEYS + 1))
    label, _ = text_path("KNEE FLEXION", "JetBrainsMono.ttf", 9, PX + 22, PY + 54, tracking=1.6, wght=500)
    t0, _ = text_path("0", "JetBrainsMono.ttf", 9, GX - GR - 3, GY + 20, wght=450)
    t1, _ = text_path("120", "JetBrainsMono.ttf", 9, GX + GR - 9, GY + 20, wght=450)
    rows = "".join(f'<rect x="{PX + 22}" y="{PY + 196 + i * 18}" width="{w}" height="6" rx="3"/>' for i, w in enumerate((96, 70, 84)))
    return f'''
<g class="up" style="animation-delay:.2s">
  <rect x="{PX}" y="{PY}" width="{PW}" height="{PH}" rx="26" fill="{T["phone"]}" stroke="{T["rim"]}" stroke-width="1.5"/>
  <rect x="{PX + 8}" y="{PY + 8}" width="{PW - 16}" height="{PH - 16}" rx="19" fill="{T["screen"]}"/>
  <rect x="{PX + PW / 2 - 20}" y="{PY + 16}" width="40" height="7" rx="3.5" fill="{T["phone"]}"/>
  <g fill="{mut}"><path d="{label}"/></g>
  <path d="M{GX - GR} {GY} A{GR} {GR} 0 0 1 {GX + GR} {GY}" fill="none" stroke="{T["track"]}" stroke-width="9" stroke-linecap="round"/>
  <path d="M{GX - GR} {GY} A{GR} {GR} 0 0 1 {GX + GR} {GY}" fill="none" stroke="{acc}" stroke-width="9" stroke-linecap="round"
        stroke-dasharray="{arc:.1f} {arc:.1f}" stroke-dashoffset="{arc:.1f}">
    <animate attributeName="stroke-dashoffset" dur="{LOOP}s" repeatCount="indefinite" values="{offs}"/>
  </path>
  <g fill="{mut}" opacity=".8"><path d="{t0}"/><path d="{t1}"/></g>
  <g fill="{T["track"]}">{rows}</g>
  <rect x="{PX + 22}" y="{PY + PH - 46}" width="{PW - 44}" height="24" rx="12" fill="{acc}" opacity=".9"/>
</g>'''

def build(theme):
    T = THEMES[theme]
    label, _ = text_path("Y0DAC  ·  GIZA, EGYPT", "JetBrainsMono.ttf", 13, 72, 84, tracking=2.6, wght=450)
    name, _ = text_path("Eyad Elhusainy", "InstrumentSerif-Regular.ttf", 86, 66, 172, tracking=-0.6)
    role, _ = text_path("UI/UX designer and 3D artist", "InterTight.ttf", 23, 72, 216, tracking=0, wght=420)
    work, _ = text_path("DESIGNER AT MAGICAL GAP", "JetBrainsMono.ttf", 13, 72, 270, tracking=2.6, wght=500)
    body = knee(T)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Eyad Elhusainy, UI/UX designer and 3D artist">
<defs>
  <radialGradient id="glow" cx="1060" cy="170" r="320" gradientUnits="userSpaceOnUse">
    <stop offset="0" stop-color="{T["glow"]}" stop-opacity="{T["glowA"]}"/><stop offset="1" stop-color="{T["glow"]}" stop-opacity="0"/>
  </radialGradient>
  <radialGradient id="shadow" cx="0.5" cy="0.5" r="0.5">
    <stop offset="0" stop-color="{T["shadow"]}" stop-opacity="{T["shadowA"]}"/><stop offset="1" stop-color="{T["shadow"]}" stop-opacity="0"/>
  </radialGradient>
</defs>
<style>
  .up{{animation:up .9s cubic-bezier(.16,1,.3,1) backwards}}
  @keyframes up{{from{{opacity:0;transform:translateY(14px)}}}}
  .gem{{transform-origin:{KX}px {KY}px;animation:gem 1.1s cubic-bezier(.16,1,.3,1) .3s backwards}}
  @keyframes gem{{from{{opacity:0;transform:scale(.9) translateY(10px)}}}}
  .float{{animation:float 4s ease-in-out 1.2s infinite}}
  @keyframes float{{50%{{transform:translateY(-6px)}}}}
  .shadow{{transform-origin:{KX}px 312px;animation:shadow 4s ease-in-out 1.2s infinite}}
  @keyframes shadow{{50%{{transform:scale(.9);opacity:.75}}}}
  @media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>
<rect width="{W}" height="{H}" rx="18" fill="{T["bg"]}"/>
<rect width="{W}" height="{H}" rx="18" fill="url(#glow)"/>
<g fill="{T["muted"]}" class="up" style="animation-delay:.05s"><path d="{label}"/></g>
<g fill="{T["ink"]}" class="up" style="animation-delay:.15s"><path d="{name}"/></g>
<g fill="{T["ink"]}" opacity=".86" class="up" style="animation-delay:.28s"><path d="{role}"/></g>
<g fill="{T["acc"]}" class="up" style="animation-delay:.4s"><path d="{work}"/></g>
<ellipse cx="{PX + PW / 2}" cy="{PY + PH + 10}" rx="96" ry="8" fill="url(#shadow)" opacity=".7"/>
{phone(T)}
<ellipse class="shadow" cx="{KX}" cy="312" rx="70" ry="9" fill="url(#shadow)"/>
<g class="gem"><g class="float">
  <g stroke-width="0.6" stroke-linejoin="round">{body}</g>
</g></g>
</svg>'''

if __name__ == "__main__":
    for th in THEMES:
        p = os.path.join(ROOT, "assets", f"header-{th}.svg")
        open(p, "w").write(build(th))
        print(p, os.path.getsize(p) // 1024, "KB")
