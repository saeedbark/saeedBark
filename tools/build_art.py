"""Builds the animated SVGs in assets/. Run: python tools/build_art.py

Each scene is real 3D: points are rotated and projected here, and the frames are
written as SVG animations, because GitHub strips scripts and CSS from a README.
Icon paths in icons.json come from Simple Icons (CC0).
"""
import json
from math import sin, cos, pi, radians
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ICONS = json.loads((ROOT / "icons.json").read_text())
OUT = ROOT.parent / "assets"
SANS = "Segoe UI,Helvetica,Arial,sans-serif"
wave01 = lambda t, p=0: (1 + sin(2 * pi * (t + p))) / 2
S = lambda t, p=0: sin(2 * pi * (t + p))


def f(v):
    s = f"{v:.1f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def smooth(x):
    x = max(0, min(1, x))
    return x * x * (3 - 2 * x)


class Cam:
    """angle(t) gives (yaw, pitch) in degrees, bob(t) a vertical offset."""

    def __init__(self, cx, cy, angle, bob=lambda t: 0, d=620, n=36, dur=10):
        self.cx, self.cy, self.angle, self.bob, self.d, self.n, self.dur = cx, cy, angle, bob, d, n, dur

    def full(self, p, t):
        x, y, z = p
        a, b = map(radians, self.angle(t))
        x1, z1 = x * cos(a) + z * sin(a), -x * sin(a) + z * cos(a)
        y1, z2 = y * cos(b) - z1 * sin(b), y * sin(b) + z1 * cos(b)
        s = self.d / (self.d - z2)
        return self.cx + x1 * s, self.cy + self.bob(t) + y1 * s, s, z2

    def anim(self, attr, vals, extra=""):
        return f'<animate attributeName="{attr}" dur="{self.dur}s" repeatCount="indefinite" {extra}values="{";".join(vals)}"/>'

    def poly(self, pts, attr, more=""):
        """pts: list of 3D points, or a function of t returning one."""
        fn = pts if callable(pts) else (lambda t: pts)
        fr = [" ".join(f(c) for p in fn(i / self.n) for c in self.full(p, i / self.n)[:2]) for i in range(self.n + 1)]
        return f'<polygon {attr} points="{fr[0]}">{self.anim("points", fr)}{more}</polygon>'

    def show(self, test):
        """Hide an element on the frames where test(t) is false."""
        v = ["visible" if test((i + .5) / self.n) else "hidden" for i in range(self.n)]
        return self.anim("visibility", v, 'calcMode="discrete" ')

    def sprite(self, pos, inner, sx=lambda t: 1, scale=1, more=""):
        """2D artwork centred on a moving 3D point and scaled by depth."""
        fn = pos if callable(pos) else (lambda t: pos)
        tr, sc = [], []
        for i in range(self.n + 1):
            t = i / self.n
            x, y, s, _ = self.full(fn(t), t)
            tr.append(f"{f(x)} {f(y)}")
            sc.append(f"{s * scale * sx(t):.3f} {s * scale:.3f}")
        T = lambda kind, v: f'<animateTransform attributeName="transform" type="{kind}" dur="{self.dur}s" repeatCount="indefinite" values="{";".join(v)}"/>'
        return (f'<g transform="translate({tr[0]})">{T("translate", tr)}{more}'
                f'<g transform="scale({sc[0]})">{T("scale", sc)}{inner}</g></g>')


def rrect(x, y, w, h, r, z=0, k=3):
    if r <= 0:
        return [(x, y, z), (x + w, y, z), (x + w, y + h, z), (x, y + h, z)]
    P = []
    for cx, cy, a0 in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180)):
        for i in range(k + 1):
            q = radians(a0 + 90 * i / k)
            P.append((cx + r * cos(q), cy + r * sin(q), z))
    return P


def slab(c, x, y, w, h, r, z, depth, edge, face):
    """A rounded plate; stacked outlines read as a solid edge."""
    k = max(2, round(depth / 3))
    return [c.poly(rrect(x, y, w, h, r, z - depth + i * depth / k), f'fill="{edge}"') for i in range(k)] + \
           [c.poly(rrect(x, y, w, h, r, z), f'fill="{face}"')]


def icon(name, color, size):
    k = size / 24
    return f'<path d="{ICONS[name]}" fill="{color}" transform="scale({k:.3f}) translate(-12 -12)"/>'


def waves(w, h, color, scale=1):
    out = ""
    for y, a, dur, op, rev in ((38, 26, 18, .10, 0), (28, 20, 13, .14, 1), (18, 14, 10, .18, 0)):
        q = w / 4
        d = f"M0 {h - y * scale:g}" + f"q{q / 2:g} {-a * scale:g} {q:g} 0t{q:g} 0" + f"t{q:g} 0" * 6 + f"V{h}H0z"
        v = (f"0 0;-{w / 2:g} 0", f"-{w / 2:g} 0;0 0")[rev]
        out += (f'<path d="{d}" fill="{color}" fill-opacity="{op}"><animateTransform attributeName="transform" '
                f'type="translate" dur="{dur}s" repeatCount="indefinite" values="{v}"/></path>')
    return out


def sparks(w, h, seed):
    out = ""
    for i in range(14):
        x, y = (seed * 97 + i * 173) % w, (seed * 53 + i * 61) % int(h * .75) + 8
        out += (f'<circle cx="{x}" cy="{y}" r="{1 + i % 3 * .5}" fill="#fff" opacity=".15"><animate attributeName="opacity" '
                f'dur="{4 + i % 4}s" begin="-{i * .7:.1f}s" repeatCount="indefinite" values=".1;.55;.1"/></circle>')
    return out


def save(name, w, h, stops, body, label, defs=""):
    g = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in stops)
    (OUT / name).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="{label}">\n<defs>'
        f'<linearGradient id="g" x1="0" y1="0" x2="1" y2="1">{g}</linearGradient>'
        f'<clipPath id="r"><rect width="{w}" height="{h}" rx="14"/></clipPath>{defs}</defs>\n'
        f'<g clip-path="url(#r)"><rect width="{w}" height="{h}" fill="url(#g)"/>\n{body}\n</g></svg>\n',
        encoding="utf-8", newline="\n")
    print(name, (OUT / name).stat().st_size // 1024, "KB")


def typing(lines, x0, y0, cw, total):
    seg = total / len(lines)

    def anim(attr, st, off=0):
        st = sorted(st)
        if st[0][0] > 0:
            st = [(0, st[0][1])] + st
        d, last = [], -1
        for t, v in st:
            k = round(t / total, 5)
            if k > last:
                d.append((k, v + off))
                last = k
        return (f'<animate attributeName="{attr}" dur="{total}s" repeatCount="indefinite" calcMode="discrete" '
                f'keyTimes="{";".join(f"{k:g}" for k, _ in d)}" values="{";".join(f(v) for _, v in d)}"/>')

    clips = txt = ""
    cur = []
    for k, l in enumerate(lines):
        n, s = len(l), k * seg
        st = [(s + 1.3 * i / n, i * cw) for i in range(n + 1)]
        st += [(s + seg - .55 + .5 * (n - i) / n, i * cw) for i in range(n, -1, -2)] + [(s + seg - .02, 0)]
        cur += st
        clips += (f'<clipPath id="t{k}"><rect x="{x0}" y="{y0 - 24}" height="34" width="{0 if k else n * cw}">'
                  f'{anim("width", ([(0, 0)] if k else []) + st)}</rect></clipPath>')
        txt += f'<text x="{x0}" y="{y0}" clip-path="url(#t{k})" textLength="{n * cw}" lengthAdjust="spacingAndGlyphs">{l}</text>'
    body = (f'<g font-family="Consolas,Menlo,monospace" font-size="20" fill="#d8f1ff">{txt}</g>'
            f'<rect x="{x0 + len(lines[0]) * cw + 3}" y="{y0 - 17}" width="2.5" height="22" fill="#ffd166">{anim("x", cur, 3 + x0)}</rect>')
    return clips, body


def header():
    w, h = 720, 280
    c = Cam(576, 134, lambda t: (-20 + 24 * S(t), 9 + 5 * S(t, .25)), lambda t: 5 * S(2 * t), dur=12)
    ring = Cam(576, 138, lambda t: (0, -16), n=48, dur=16, d=520)
    back, front = [], []
    items = [("flutter", "#54c5f8"), ("supabase", "#3ecf8e"), ("googlegemini", "#a99bff"),
             ("python", "#ffd43b"), ("modelcontextprotocol", "#ffffff"), ("react", "#61dafb")]
    for i, (n, col) in enumerate(items):
        ph = i / len(items)
        pos = lambda t, ph=ph: (104 * cos(2 * pi * (t + ph)), 6 * S(2 * t, ph), 104 * sin(2 * pi * (t + ph)))
        near = lambda t, ph=ph: sin(2 * pi * (t + ph)) > 0
        tile = f'<rect x="-17" y="-17" width="34" height="34" rx="10" fill="#0a2742" stroke="{col}" stroke-opacity=".7" stroke-width="1.5"/>' + icon(n, col, 19)
        front.append(ring.sprite(pos, tile, more=ring.show(near)))
        back.append(ring.sprite(pos, f'<g opacity=".6">{tile}</g>', more=ring.show(lambda t, near=near: not near(t))))
    orbit = [(104 * cos(2 * pi * i / 40), 0, 104 * sin(2 * pi * i / 40)) for i in range(41)]
    pt = lambda p: " ".join(f(v) for v in ring.full(p, 0)[:2])
    arc = lambda lo, hi, op: f'<polyline points="{" ".join(pt(p) for p in orbit[lo:hi])}" fill="none" stroke="#8fdcff" stroke-opacity="{op}" stroke-width="1.2" stroke-dasharray="3 5"/>'
    pw, ph_ = 92, 176
    o = slab(c, -pw / 2, -ph_ / 2, pw, ph_, 15, 3, 13, "#7fa6c4", "#c9dcea")
    o.append(c.poly(rrect(-pw / 2 + 2, -ph_ / 2 + 2, pw - 4, ph_ - 4, 13, 5), 'fill="#071a2c"'))
    o.append(c.poly(rrect(-pw / 2 + 6, -ph_ / 2 + 7, pw - 12, ph_ - 14, 9, 5), 'fill="#0f3558"'))
    o.append(c.poly(rrect(-13, -ph_ / 2 + 11, 26, 5, 2.5, 6, 2), 'fill="#071a2c"'))
    o.append(c.poly(rrect(-34, -64, 42, 6, 3, 6, 2), 'fill="#e8f6ff"'))
    for i in range(3):
        o.append(c.poly(rrect(-34, 22 + i * 17, 11, 11, 3, 6, 2), f'fill="{("#54c5f8", "#ffd166", "#7ee0b5")[i]}"'))
        o.append(c.poly(rrect(-18, 25 + i * 17, (46, 36, 42)[i], 5, 2.5, 6, 2), 'fill="#4f86ad"'))
    o.append(c.poly(rrect(-46, -46, 78, 54, 7, 26), 'fill="#04101c" fill-opacity=".28"'))
    o.append(c.poly(rrect(-50, -50, 78, 54, 7, 40), 'fill="#fff"'))
    for i, b in enumerate((14, 22, 18, 30, 36)):
        bar = lambda t, i=i, b=b: rrect(-43 + i * 13, -2 - b * (.8 + .2 * S(t, i * .13)), 9, b * (.8 + .2 * S(t, i * .13)), 0, 42)
        o.append(c.poly(bar, f'fill="{"#0e75b6" if i < 4 else "#22c1dc"}"'))
    clips, line = typing(["Flutter apps for Android, iOS, web", "ERP systems on ERPNext and Frappe", "AI features with RAG and MCP"], 38, 158, 11.6, 13.5)
    body = (sparks(w, h, 3) + waves(w, h, "#6ee7f7") +
            f'<text x="36" y="110" font-family="{SANS}" font-size="50" font-weight="700" fill="#fff">Saeed Bark</text>{line}\n' +
            arc(20, 41, .3) + "\n".join(back) + "\n".join(o) + arc(0, 21, .55) + "\n".join(front))
    save("header.svg", w, h, ((0, "#08213a"), (.55, "#0c4f80"), (1, "#1286b5")), body, "Saeed Bark", clips)


def banner(name, title, sub, stops, tint, scene, seed):
    w, h = 720, 170
    body = (sparks(w, h, seed) + waves(w, h, tint, .55) + "\n".join(scene) +
            f'<text x="36" y="84" font-family="{SANS}" font-size="38" font-weight="700" fill="#fff">{title}</text>'
            f'<text x="38" y="114" font-family="{SANS}" font-size="18" fill="#fff" fill-opacity=".85">{sub}</text>')
    save(name, w, h, stops, body, title)


def mouyassir():
    c = Cam(575, 108, lambda t: (-35 + 14 * S(t), -27), dur=12, n=30)
    o = [c.poly([(-66, 6, -66), (66, 6, -66), (66, 6, 66), (-66, 6, 66)], 'fill="#fff" fill-opacity=".14" stroke="#fff" stroke-opacity=".35"')]
    H = [[62, 40, 30], [44, 56, 24], [30, 26, 46]]
    for r in range(3):
        for q in range(3):
            x0, z0, b = -56 + q * 41, -56 + r * 41, 30
            top = lambda t, r=r, q=q: 4 - H[r][q] * (.72 + .28 * S(t, r * .17 + q * .23))
            col = [("#7fd4ff", "#2f9fe0", "#1c74b0"), ("#ffe29a", "#f5bd3d", "#c98f16"), ("#a5f0d0", "#3fc794", "#25936a")][(r + q) % 3]
            o.append(c.poly(lambda t: [(x0, top(t), z0 + b), (x0 + b, top(t), z0 + b), (x0 + b, 4, z0 + b), (x0, 4, z0 + b)], f'fill="{col[1]}"'))
            o.append(c.poly(lambda t: [(x0 + b, top(t), z0 + b), (x0 + b, top(t), z0), (x0 + b, 4, z0), (x0 + b, 4, z0 + b)], f'fill="{col[2]}"'))
            o.append(c.poly(lambda t: [(x0, top(t), z0), (x0 + b, top(t), z0), (x0 + b, top(t), z0 + b), (x0, top(t), z0 + b)], f'fill="{col[0]}"'))
    banner("mouyassir.svg", "Mouyassir ERP", "20+ modules in one mobile app", ((0, "#0a2342"), (1, "#1667a8")), "#8fd3ff", o, 5)


def hadrami():
    turn = lambda t: 180 * (smooth((t - .30) / .16) + smooth((t - .80) / .16))
    c = Cam(575, 80, lambda t: (turn(t), 0), lambda t: 4 * S(t), n=50, dur=10, d=520)
    still = Cam(575, 80, lambda t: (-24 + 8 * S(t), 6), lambda t: 4 * S(t), n=24, dur=10)
    o = [still.poly(rrect(-76 + dx, -50 + dy, 152, 100, 12, z), f'fill="#fff" fill-opacity="{op}"') for dx, dy, z, op in ((18, 8, -70, .10), (9, 4, -40, .16))]
    fr = lambda t: cos(radians(turn(t)))
    W = [(z, col) for z, col in ((-4, "#d9b98f"), (-2, "#d9b98f"), (0, "#d9b98f"), (2, "#d9b98f"), (4, "#d9b98f"))]
    o += [c.poly(rrect(-72, -47, 144, 94, 12, z), f'fill="{col}"') for z, col in W]
    txt = lambda a, b, col: (f'<text text-anchor="middle" y="6" direction="rtl" font-family="Segoe UI,Tahoma,Geeza Pro,Noto Sans Arabic,sans-serif" font-size="38" font-weight="700" fill="{col}">{a}</text>'
                             f'<text text-anchor="middle" y="32" font-family="{SANS}" font-size="12.5" fill="{col}" fill-opacity=".8">{b}</text>')
    o.append(c.poly(rrect(-72, -47, 144, 94, 12, 5), 'fill="#fff8ee"', c.show(lambda t: fr(t) > 0)))
    o.append(c.poly(rrect(-72, -47, 144, 94, 12, -5), 'fill="#ffd9a0"', c.show(lambda t: fr(t) <= 0)))
    o.append(c.sprite((0, 0, 6), txt("الريم", "Hadrami", "#8a3413"), lambda t: max(fr(t), .001), more=c.show(lambda t: fr(t) > 0)))
    o.append(c.sprite((0, 0, -6), txt("السطح", "Standard Arabic", "#5a2a10"), lambda t: max(-fr(t), .001), more=c.show(lambda t: fr(t) <= 0)))
    banner("hadrami.svg", "Hadrami AI", "Dictionary, translator and assistant", ((0, "#4a1a0b"), (1, "#c2562a")), "#ffc39a", o, 7)


def moosyl():
    c = Cam(572, 82, lambda t: (-26 + 20 * S(t), 16 + 6 * S(t, .25)), lambda t: 4 * S(2 * t), dur=11, n=32)
    o = slab(c, -52, -56, 144, 88, 11, -46, 6, "#0b5a4a", "#14967a")
    o += slab(c, -78, -38, 144, 88, 11, 6, 6, "#b9d9cf", "#ffffff")
    o.append(c.poly(rrect(-78, -24, 144, 15, 0, 7), 'fill="#0c3b33"'))
    o.append(c.poly(rrect(-66, 2, 24, 17, 4, 8), 'fill="#ffd166"'))
    for i in range(4):
        o.append(c.poly(rrect(-66 + i * 23, 30, 17, 6, 3, 8, 2), 'fill="#8fb8ac"'))
    pulse = lambda t: 1 + .07 * S(2 * t)
    check = '<circle r="21" fill="#22c58b" stroke="#fff" stroke-width="3"/><path d="M-9 0l6 7 12-13" fill="none" stroke="#fff" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/>'
    o.append(c.sprite((62, 38, 46), check, pulse))
    banner("moosyl.svg", "Moosyl Flutter SDK", "Mobile payments for Mauritania", ((0, "#052e2a"), (1, "#0f8f78")), "#9af5dc", o, 11)


def montaji():
    c = Cam(578, 76, lambda t: (-30 + 10 * S(t), -8), dur=12, n=32, d=760)
    gap = lambda t: .45 + .55 * wave01(t, -.25)
    L = lambda pts, z: (lambda t: [(x, y, z * gap(t) + dz) for x, y, dz in pts])
    o = []
    o.append(c.poly(L(rrect(-78, -54, 156, 92, 9), -44), 'fill="#1b1036"'))
    o.append(c.poly(L(rrect(-72, -48, 144, 80, 6, 1), -44), 'fill="#ff9f7a"'))
    o.append(c.poly(L(rrect(22, -38, 26, 26, 13, 2, 4), -44), 'fill="#fff1c9"'))
    o.append(c.poly(L([(-72, 32, 2), (-28, -18, 2), (10, 32, 2)], -60), 'fill="#7a3bd1"'))
    o.append(c.poly(L([(-20, 32, 3), (28, -4, 3), (72, 32, 3)], -60), 'fill="#54239e"'))
    o.append(c.poly(L(rrect(-50, 2, 100, 22, 8), 0), 'fill="#fff" fill-opacity=".94"'))
    for i, w in enumerate((26, 34, 18)):
        o.append(c.poly(L(rrect((-42, -11, 28)[i], 10, w, 6, 3, 1, 2), 0), f'fill="{"#ff5d8f" if i == 1 else "#6b4aa8"}"'))
    o.append(c.poly(L(rrect(-84, 22, 168, 40, 8), 44), 'fill="#150b2b" fill-opacity=".94"'))
    for x, y, w, col in ((-78, 28, 50, "#54c5f8"), (-25, 28, 62, "#ff9f7a"), (40, 28, 38, "#b48cff"), (-78, 45, 96, "#7ee0b5"), (21, 45, 57, "#ffd166")):
        o.append(c.poly(L(rrect(x, y, w, 12, 3, 1, 2), 44), f'fill="{col}"'))
    head = lambda t: -74 + 148 * wave01(t, -.25)
    o.append(c.poly(lambda t: [(head(t) + dx, y, 44 * gap(t) + 3) for dx, y in ((-1.5, 18), (1.5, 18), (1.5, 64), (-1.5, 64))], 'fill="#fff"'))
    banner("montaji.svg", "Montaji", "Arabic video editor, open to AI agents", ((0, "#1d0f3d"), (1, "#6a35c9")), "#d9c2ff", o, 13)


def stack():
    w, h = 720, 210
    names = [("flutter", "#54c5f8"), ("dart", "#40c4ff"), ("googlegemini", "#a99bff"), ("modelcontextprotocol", "#ffffff"), ("supabase", "#3ecf8e"),
             ("postgresql", "#7aa7e0"), ("firebase", "#ffa000"), ("python", "#ffd43b"), ("fastapi", "#2ad4b7"), ("nodedotjs", "#7cc46a"),
             ("nextdotjs", "#ffffff"), ("react", "#61dafb"), ("typescript", "#5a9bea"), ("docker", "#4aa8ff"), ("githubactions", "#6cb0ff"), ("expo", "#ffffff")]
    c = Cam(w / 2, 94, lambda t: (0, -8), n=64, dur=36, d=900)
    R, half = 258, 24
    back, front = [], []
    for i, (n, col) in enumerate(names):
        th = lambda t, i=i: 2 * pi * (t + i / len(names))
        ctr = lambda t, th=th: (R * sin(th(t)), 0, R * cos(th(t)))
        quad = lambda t, th=th: [(R * sin(th(t)) + dx * cos(th(t)), dy, R * cos(th(t)) - dx * sin(th(t))) for dx, dy in ((-half, -half), (half, -half), (half, half), (-half, half))]
        vis = lambda t, th=th: cos(th(t)) > 0
        hid = lambda t, vis=vis: not vis(t)
        sx = lambda t, th=th: max(abs(cos(th(t))), .001)
        rim = 'stroke-width="12" stroke-linejoin="round"'
        front.append(c.poly(quad, f'fill="#17507f" stroke="#17507f" {rim}', c.show(vis)) + c.sprite(ctr, icon(n, col, 33), sx, more=c.show(vis)))
        back.append(c.poly(quad, f'fill="#0d3152" stroke="#0d3152" {rim}', c.show(hid)) + c.sprite(ctr, f'<g opacity=".28">{icon(n, col, 33)}</g>', sx, more=c.show(hid)))
    body = sparks(w, h, 17) + waves(w, h, "#6ee7f7", .55) + "\n".join(back) + "\n".join(front)
    save("stack.svg", w, h, ((0, "#08213a"), (1, "#0d5a8c")), body, "Tech stack icons")


if __name__ == "__main__":
    for scene in (header, mouyassir, hadrami, moosyl, montaji, stack):
        scene()
