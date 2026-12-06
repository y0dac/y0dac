"""Tiny flat-shaded low-poly mesh toolkit shared by header.py and cards.py.

Meshes are lists of triangles/quads in model space (y down, z toward the
viewer). A Camera turns them into shaded, back-face culled SVG polygons, and
`animated` builds SMIL keyframes for parts that move.
"""
import math

def norm(v):
    l = math.sqrt(sum(c * c for c in v)) or 1.0; return tuple(c / l for c in v)
def sub(a, b): return tuple(x - y for x, y in zip(a, b))
def add(a, b): return tuple(x + y for x, y in zip(a, b))
def dot(a, b): return sum(x * y for x, y in zip(a, b))
def cross(a, b): return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])

def rot_x(v, a):
    x, y, z = v; return (x, y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a))
def rot_y(v, a):
    x, y, z = v; return (x * math.cos(a) + z * math.sin(a), y, -x * math.sin(a) + z * math.cos(a))
def rot_z(v, a):
    x, y, z = v; return (x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a), z)

def ramp(stops, k):
    k = max(0.0, min(1.0, k)) * (len(stops) - 1)
    i = min(int(k), len(stops) - 2); f = k - i
    return "#%02X%02X%02X" % tuple(round(stops[i][j] + (stops[i + 1][j] - stops[i][j]) * f) for j in range(3))

# ---------------- primitives ----------------
def _outward(faces, center):
    out = []
    for f in faces:
        n = cross(sub(f[1], f[0]), sub(f[2], f[0]))
        c = tuple(sum(p[k] for p in f) / len(f) for k in range(3))
        out.append(f if dot(n, sub(c, center)) > 0 else f[::-1])
    return out

def icosphere(c, r, sub_=1, squash=(1, 1, 1)):
    t = (1 + 5 ** 0.5) / 2
    vs = [norm(v) for v in [(-1,t,0),(1,t,0),(-1,-t,0),(1,-t,0),(0,-1,t),(0,1,t),(0,-1,-t),(0,1,-t),(t,0,-1),(t,0,1),(-t,0,-1),(-t,0,1)]]
    fs = [(0,11,5),(0,5,1),(0,1,7),(0,7,10),(0,10,11),(1,5,9),(5,11,4),(11,10,2),(10,7,6),(7,1,8),
          (3,9,4),(3,4,2),(3,2,6),(3,6,8),(3,8,9),(4,9,5),(2,4,11),(6,2,10),(8,6,7),(9,8,1)]
    tris = [tuple(vs[i] for i in f) for f in fs]
    for _ in range(sub_):
        nt = []
        for a, b, cc in tris:
            ab, bc, ca = norm(add(a, b)), norm(add(b, cc)), norm(add(cc, a))
            nt += [(a, ab, ca), (ab, b, bc), (ca, bc, cc), (ab, bc, ca)]
        tris = nt
    tris = [tuple((c[0] + p[0] * r * squash[0], c[1] + p[1] * r * squash[1], c[2] + p[2] * r * squash[2]) for p in tri) for tri in tris]
    return _outward(tris, c)

def frustum(y0, r0, y1, r1, sides=7, x=0.0, z=0.0, phase=0.3):
    ring = lambda y, r: [(x + r * math.cos(phase + 2 * math.pi * i / sides), y, z + r * math.sin(phase + 2 * math.pi * i / sides)) for i in range(sides)]
    a, b = ring(y0, r0), ring(y1, r1)
    faces = [(a[i], a[(i + 1) % sides], b[(i + 1) % sides], b[i]) for i in range(sides)]
    faces += [tuple(a), tuple(b)]
    return _outward(faces, (x, (y0 + y1) / 2, z))

def box(c, s):
    x, y, z = c; w, h, d = s[0] / 2, s[1] / 2, s[2] / 2
    P = [(x+i*w, y+j*h, z+k*d) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]
    q = [(0,1,3,2),(4,5,7,6),(0,1,5,4),(2,3,7,6),(0,2,6,4),(1,3,7,5)]
    return _outward([tuple(P[i] for i in f) for f in q], c)

# ---------------- camera ----------------
class Camera:
    def __init__(self, cx, cy, scale, yaw=0.0, tilt=0.0, roll=0.0, persp=9.0, light=(-0.5, -0.78, 0.55)):
        self.cx, self.cy, self.s = cx, cy, scale
        self.yaw, self.tilt, self.roll, self.persp = yaw, tilt, roll, persp
        self.L = norm(light); self.H = norm((self.L[0], self.L[1], self.L[2] + 1))
    def view(self, v):
        return rot_z(rot_x(rot_y(v, self.yaw), self.tilt), self.roll)
    def proj(self, v):
        k = self.persp / (self.persp - v[2]); return (self.cx + v[0] * self.s * k, self.cy + v[1] * self.s * k)
    def shade(self, f, stops, base=0.16):
        """f in view space -> (visible, colour)"""
        n = norm(cross(sub(f[1], f[0]), sub(f[2], f[0])))
        c = tuple(sum(p[k] for p in f) / len(f) for k in range(3))
        vis = dot(n, sub((0, 0, self.persp), c)) > 0
        # y is down, so flip n.y against a light that comes from above
        lam = max(0.0, dot(n, self.L)); spec = max(0.0, dot(n, self.H)) ** 14; rim = (1 - max(0.0, n[2])) ** 3
        return vis, ramp(stops, base + 0.62 * lam + 0.32 * spec + 0.16 * rim)
    def pts(self, f):
        return " ".join("%.1f,%.1f" % self.proj(p) for p in f)

def depth(f): return sum(p[2] for p in f) / len(f)

def static(cam, faces, stops, sort=True):
    vf = [tuple(cam.view(p) for p in f) for f in faces]
    if sort: vf.sort(key=depth)
    out = []
    for f in vf:
        vis, col = cam.shade(f, stops)
        if vis: out.append(f'<polygon points="{cam.pts(f)}" fill="{col}" stroke="{col}"/>')
    return "".join(out)

def animated(cam, faces, xform, ts, stops, dur, extra=""):
    """faces in model space, xform(p, t) -> moved point, ts = keyframe params.
    Each face becomes one polygon whose points/fill/visibility are keyframed."""
    out = []
    for f in faces:
        P, C, O = [], [], []
        for t in ts:
            vf = tuple(cam.view(xform(p, t)) for p in f)
            vis, col = cam.shade(vf, stops)
            P.append(cam.pts(vf)); C.append(col); O.append("1" if vis else "0")
        if "1" not in O: continue
        a = f'dur="{dur}s" repeatCount="indefinite" {extra}'
        out.append(f'<polygon points="{P[0]}" fill="{C[0]}" stroke="{C[0]}" opacity="{O[0]}">'
                   f'<animate attributeName="points" {a} values="{";".join(P)}"/>'
                   f'<animate attributeName="fill" {a} values="{";".join(C)}"/>'
                   f'<animate attributeName="stroke" {a} values="{";".join(C)}"/>'
                   f'<animate attributeName="opacity" {a} calcMode="discrete" values="{";".join(O)}"/></polygon>')
    return "".join(out)
