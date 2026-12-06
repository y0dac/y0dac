#!/usr/bin/env python3
"""Builds the tool icon rows (assets/tools-<row>-<theme>.svg).

Most tiles come from skillicons.dev; tiles it lacks (Substance, Rive, JSX, TSX)
are drawn here in the same 256px rounded-tile style.
"""
import os, re, sys, urllib.request
sys.path.insert(0, os.path.dirname(__file__))
from header import text_path  # outlined text helper

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TILE_BG = {"dark": "#242938", "light": "#F4F2ED"}

ROWS = {
    "design": ["figma", "ps", "ai", "ae", "pr", "@rive"],
    "3d": ["blender", "@substance", "unity", "godot"],
    "web": ["react", "nextjs", "@jsx", "@tsx"],
    "code": ["cs", "py", "dart", "flutter", "c", "cpp", "git"],
}

RIVE_PATH = None
def rive_path():
    global RIVE_PATH
    if RIVE_PATH is None:
        req = urllib.request.Request("https://cdn.simpleicons.org/rive", headers={"User-Agent": "curl/8.0"})
        svg = urllib.request.urlopen(req).read().decode()
        RIVE_PATH = re.search(r'<path d="([^"]+)"', svg).group(1)
    return RIVE_PATH

def tile(name, theme):
    bg = TILE_BG[theme]
    if name == "@substance":
        d, _ = text_path("Pt", "InterTight.ttf", 104, 0, 0, tracking=-2, wght=700)
        return (f'<rect width="256" height="256" rx="60" fill="#2A0D08"/>'
                f'<rect x="34" y="34" width="188" height="188" rx="30" fill="none" stroke="#FF5A3C" stroke-width="10"/>'
                f'<path transform="translate(70 166)" fill="#FF5A3C" d="{d}"/>')
    if name == "@rive":
        ink = "#FFFFFF" if theme == "dark" else "#1D1D1D"
        return (f'<rect width="256" height="256" rx="60" fill="{bg}"/>'
                f'<path transform="translate(50 50) scale(6.5)" fill="{ink}" d="{rive_path()}"/>')
    if name in ("@jsx", "@tsx"):
        label = name[1:].upper()
        col = {"@jsx": "#61DAFB" if theme == "dark" else "#087EA4", "@tsx": "#3178C6"}[name]
        d, w = text_path(label, "JetBrainsMono.ttf", 92, 0, 0, tracking=-3, wght=800)
        return (f'<rect width="256" height="256" rx="60" fill="{bg}"/>'
                f'<path transform="translate({(256 - w) / 2:.1f} 161)" fill="{col}" d="{d}"/>')
    raise ValueError(name)

def fetch(icons, theme):
    url = f"https://skillicons.dev/icons?i={','.join(icons)}&theme={theme}"
    req = urllib.request.Request(url, headers={"User-Agent": "curl/8.0"})
    svg = urllib.request.urlopen(req).read().decode()
    # pull out each 256px tile in order
    return re.findall(r'<g transform="translate\([\d.]+, 0\)">(.*?)</g>\s*(?=<g transform|</svg>)', svg, re.S)

def build(row, theme):
    names = ROWS[row]
    stock = [n for n in names if not n.startswith("@")]
    tiles = iter(fetch(stock, theme))
    parts = []
    for i, n in enumerate(names):
        inner = tile(n, theme) if n.startswith("@") else next(tiles)
        if n.startswith("@"):
            inner = f'<svg width="256" height="256" viewBox="0 0 256 256" fill="none">{inner}</svg>'
        parts.append(f'<g transform="translate({i * 300}, 0)">{inner}</g>')
    w = len(names) * 300 - 44
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'width="{w * 48 / 256:.2f}" height="48" viewBox="0 0 {w} 256" fill="none">{"".join(parts)}</svg>')

for row in ROWS:
    for theme in ("dark", "light"):
        p = os.path.join(ROOT, "assets", f"tools-{row}-{theme}.svg")
        open(p, "w").write(build(row, theme))
print("ok")
