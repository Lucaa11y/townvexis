"""Modular Roblox-style prop library.

Every prop is a list of primitives in local coordinates, placed with
(x, y, yaw).  Primitive dict keys:
  t     : box | cyl | sphere | wedge | text | plane
  s     : size [x, y, z] (box/wedge/plane) ; r, h for cyl ; r for sphere
  p     : centre position [x, y, z]
  rot   : [rx, ry, rz] degrees (optional)
  c     : colour hex
  m     : material: plastic | wood | metal | glass | emit | fabric | grass |
          concrete | brick | tile | neon | water | gold | marble | asphalt
  solid : True if characters cannot walk through it (auto when omitted)
  bevel : bevel width (default small)
Units are Roblox studs; characters are ~5 studs tall.
"""
from __future__ import annotations

import math
import random


def _rot(x, y, yaw):
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return x * c - y * s, x * s + y * c


class Prop:
    def __init__(self, x=0.0, y=0.0, yaw=0.0, z=0.0, tag=""):
        self.x, self.y, self.z, self.yaw, self.tag = x, y, z, yaw, tag
        self.parts: list[dict] = []

    def add(self, t, p, c, m="plastic", **kw):
        lx, ly = _rot(p[0], p[1], self.yaw)
        d = {"t": t, "p": [round(self.x + lx, 3), round(self.y + ly, 3), round(self.z + p[2], 3)],
             "c": c, "m": m}
        rot = list(kw.pop("rot", (0, 0, 0)))
        rot[2] += self.yaw
        if any(rot):
            d["rot"] = [round(v, 2) for v in rot]
        if self.tag and "tag" not in kw:
            d["tag"] = self.tag
        d.update(kw)
        self.parts.append(d)
        return d

    def box(self, s, p, c, m="plastic", **kw):
        return self.add("box", p, c, m, s=list(s), **kw)

    def cyl(self, r, h, p, c, m="plastic", **kw):
        return self.add("cyl", p, c, m, r=r, h=h, **kw)

    def sphere(self, r, p, c, m="plastic", **kw):
        return self.add("sphere", p, c, m, r=r, **kw)

    def wedge(self, s, p, c, m="plastic", **kw):
        return self.add("wedge", p, c, m, s=list(s), **kw)

    def text(self, body, size, p, c, **kw):
        return self.add("text", p, c, kw.pop("m", "emit"), body=body, size=size, **kw)


# ---------------------------------------------------------------- furniture
def bed(x, y, yaw=0, blanket="#3b6fd8", frame="#7a5230", double=False):
    w = 7 if double else 5
    p = Prop(x, y, yaw, tag="bed")
    p.box((w, 9, 1.4), (0, 0, 0.9), frame, "wood")
    p.box((w - 0.3, 8.6, 0.8), (0, 0, 2.0), "#f2f2f2", "fabric", solid=True)
    p.box((w - 0.2, 6, 0.4), (0, -1.2, 2.5), blanket, "fabric")
    p.box((w - 1.2, 1.6, 0.6), (0, 3.5, 2.6), "#ffffff", "fabric")
    p.box((w + 0.4, 0.6, 4.2), (0, 4.5, 2.1), frame, "wood")
    return p.parts


def desk(x, y, yaw=0, color="#8a5a33", computer=True):
    p = Prop(x, y, yaw, tag="desk")
    p.box((7, 3.5, 0.4), (0, 0, 3.4), color, "wood")
    for sx in (-3.2, 3.2):
        p.box((0.5, 3.2, 3.2), (sx, 0, 1.6), color, "wood")
    if computer:
        p.box((3.2, 0.3, 2.0), (0, 0.9, 5.0), "#1b1b1f", "plastic")
        p.box((2.9, 0.05, 1.7), (0, 0.74, 5.05), "#4aa3ff", "emit", glow=1.4)
        p.box((0.4, 0.4, 0.8), (0, 1.0, 3.9), "#1b1b1f")
        p.box((2.4, 0.9, 0.12), (0, -0.6, 3.66), "#2a2a30")
    return p.parts


def chair(x, y, yaw=0, color="#c0392b"):
    p = Prop(x, y, yaw, tag="chair")
    p.box((2.4, 2.4, 0.4), (0, 0, 2.0), color)
    p.box((2.4, 0.4, 2.4), (0, 1.1, 3.4), color)
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.box((0.3, 0.3, 1.8), (sx, sy, 0.9), "#333333", "metal", solid=False)
    return p.parts


def sofa(x, y, yaw=0, color="#6c4ab6", w=9):
    p = Prop(x, y, yaw, tag="sofa")
    p.box((w, 3.6, 1.6), (0, 0, 0.8), color, "fabric")
    p.box((w - 1.4, 3.0, 0.8), (0, -0.2, 2.0), color, "fabric")
    p.box((w, 1.0, 3.2), (0, 1.5, 2.4), color, "fabric")
    for sx in (-w / 2 + 0.5, w / 2 - 0.5):
        p.box((1.0, 3.6, 2.6), (sx, 0, 1.3), color, "fabric")
    return p.parts


def tv(x, y, yaw=0, screen="#3d7bff"):
    p = Prop(x, y, yaw, tag="tv")
    p.box((8, 2, 2.4), (0, 0, 1.2), "#4a3324", "wood")
    p.box((7, 0.4, 4), (0, 0, 4.6), "#111114")
    p.box((6.6, 0.05, 3.6), (0, -0.23, 4.6), screen, "emit", glow=1.2)
    return p.parts


def bookshelf(x, y, yaw=0, color="#6e4423", seed=0):
    r = random.Random(seed)
    p = Prop(x, y, yaw, tag="shelf")
    p.box((6, 2, 9), (0, 0, 4.5), color, "wood")
    for i in range(4):
        z = 1.2 + i * 2.1
        bx = -2.5
        while bx < 2.3:
            w = r.uniform(0.3, 0.6)
            h = r.uniform(1.1, 1.7)
            p.box((w, 1.4, h), (bx + w / 2, -0.4, z + h / 2),
                  r.choice(["#c0392b", "#2980b9", "#27ae60", "#f1c40f", "#8e44ad", "#ecf0f1", "#d35400"]),
                  solid=False)
            bx += w + 0.08
    return p.parts


def plant(x, y, s=1.0):
    p = Prop(x, y, tag="plant")
    p.cyl(0.9 * s, 1.6 * s, (0, 0, 0.8 * s), "#b5651d", "plastic")
    p.sphere(1.5 * s, (0, 0, 2.9 * s), "#2e9e4f", "plastic", solid=False)
    p.sphere(1.0 * s, (0.6 * s, 0.3 * s, 3.9 * s), "#36b85c", "plastic", solid=False)
    return p.parts


def lamp(x, y, color="#ffe8b0"):
    p = Prop(x, y, tag="lamp")
    p.cyl(0.8, 0.3, (0, 0, 0.15), "#333333", "metal")
    p.cyl(0.15, 6, (0, 0, 3.2), "#333333", "metal")
    p.cyl(1.1, 1.2, (0, 0, 6.6), color, "emit", glow=2.0, solid=False)
    return p.parts


def table(x, y, yaw=0, color="#9b6b43", w=6, d=4):
    p = Prop(x, y, yaw, tag="table")
    p.box((w, d, 0.4), (0, 0, 3.0), color, "wood")
    for sx in (-w / 2 + 0.5, w / 2 - 0.5):
        for sy in (-d / 2 + 0.5, d / 2 - 0.5):
            p.box((0.4, 0.4, 2.8), (sx, sy, 1.4), color, "wood")
    return p.parts


def rug(x, y, w=10, d=7, color="#c0392b", yaw=0):
    p = Prop(x, y, yaw, tag="rug")
    p.box((w, d, 0.08), (0, 0, 0.05), color, "fabric", solid=False)
    p.box((w - 1.2, d - 1.2, 0.09), (0, 0, 0.06), "#f5d76e", "fabric", solid=False)
    p.box((w - 1.6, d - 1.6, 0.1), (0, 0, 0.07), color, "fabric", solid=False)
    return p.parts


def window(x, y, yaw=0, w=6, h=5, z=6, frame="#ffffff", sky="#9fd3ff"):
    p = Prop(x, y, yaw, tag="window")
    p.box((w, 0.3, h), (0, 0, z), sky, "emit", glow=0.9, solid=False)
    p.box((w + 0.6, 0.5, 0.4), (0, 0, z + h / 2), frame, solid=False)
    p.box((w + 0.6, 0.5, 0.4), (0, 0, z - h / 2), frame, solid=False)
    p.box((0.4, 0.5, h), (-w / 2, 0, z), frame, solid=False)
    p.box((0.4, 0.5, h), (w / 2, 0, z), frame, solid=False)
    p.box((0.25, 0.5, h), (0, 0, z), frame, solid=False)
    return p.parts


def door(x, y, yaw=0, color="#8b5a2b"):
    p = Prop(x, y, yaw, tag="door")
    p.box((4.4, 0.4, 7.4), (0, 0, 3.7), "#f0e6d2", solid=False)
    p.box((3.8, 0.5, 7.0), (0, 0, 3.5), color, "wood", solid=False)
    p.sphere(0.25, (1.4, -0.35, 3.5), "#f1c40f", "gold", solid=False)
    return p.parts


def wall_frame(x, y, yaw=0, color="#e74c3c", seed=0):
    r = random.Random(seed)
    p = Prop(x, y, yaw, tag="picture")
    w, h = r.uniform(2.5, 4), r.uniform(2, 3)
    p.box((w + 0.4, 0.2, h + 0.4), (0, 0, 7), "#2c2c2c", solid=False)
    p.box((w, 0.25, h), (0, -0.03, 7), color, solid=False)
    p.box((w * 0.5, 0.27, h * 0.4), (r.uniform(-0.3, 0.3), -0.05, 7 + r.uniform(-0.3, 0.3)),
          r.choice(["#f1c40f", "#3498db", "#2ecc71", "#ecf0f1"]), solid=False)
    return p.parts


def ceiling_light(x, y, z, color="#fff6e0", w=3):
    p = Prop(x, y, tag="ceilinglight")
    p.box((w, w, 0.3), (0, 0, z - 0.15), color, "emit", glow=3.0, solid=False)
    return p.parts


# ---------------------------------------------------------------- school / work
def school_desk(x, y, yaw=0, color="#d9a05b"):
    p = Prop(x, y, yaw, tag="schooldesk")
    p.box((4, 2.6, 0.3), (0, 0, 3.0), color, "wood")
    p.box((3.6, 0.2, 1.4), (0, 1.2, 2.1), "#555555", "metal")
    for sx in (-1.8, 1.8):
        p.box((0.25, 0.25, 2.9), (sx, 0, 1.45), "#555555", "metal")
    p.box((2.4, 2.2, 0.3), (0, -2.4, 1.9), "#3b5998")
    p.box((2.4, 0.3, 2.0), (0, -3.4, 3.0), "#3b5998")
    return p.parts


def chalkboard(x, y, yaw=0, text="", w=16):
    p = Prop(x, y, yaw, tag="board")
    p.box((w + 0.8, 0.3, 6.8), (0, 0, 7), "#7a5230", "wood", solid=False)
    p.box((w, 0.35, 6), (0, -0.05, 7), "#1f4d3a", "plastic", solid=False)
    if text:
        p.text(text, 1.2, (0, -0.3, 7.6), "#f2f2f2", m="emit", glow=0.6, rot=(90, 0, 0))
    return p.parts


def locker_row(x, y, yaw=0, n=6, color="#2f6db5"):
    p = Prop(x, y, yaw, tag="lockers")
    for i in range(n):
        lx = (i - (n - 1) / 2) * 2.1
        p.box((2.0, 2, 8), (lx, 0, 4), color, "metal")
        p.box((1.2, 0.1, 0.2), (lx, -1.02, 6.8), "#1d3f6e", "metal", solid=False)
        p.box((1.2, 0.1, 0.2), (lx, -1.02, 6.4), "#1d3f6e", "metal", solid=False)
    return p.parts


def office_cubicle(x, y, yaw=0, color="#8395a7"):
    p = Prop(x, y, yaw, tag="cubicle")
    p.box((8, 0.4, 5), (0, 2.2, 2.5), color, "fabric")
    p.box((0.4, 5, 5), (-4, 0, 2.5), color, "fabric")
    p.parts += desk(x + _rot(0, 0.8, yaw)[0], y + _rot(0, 0.8, yaw)[1], yaw, "#d5d8dc")
    return p.parts


def water_cooler(x, y):
    p = Prop(x, y, tag="cooler")
    p.box((1.8, 1.8, 4), (0, 0, 2), "#ecf0f1")
    p.cyl(0.8, 2, (0, 0, 5), "#74b9ff", "glass")
    return p.parts


# ---------------------------------------------------------------- shop / hospital / prison
def store_shelf(x, y, yaw=0, seed=0, w=10):
    r = random.Random(seed)
    p = Prop(x, y, yaw, tag="storeshelf")
    p.box((w, 2.5, 0.3), (0, 0, 0.3), "#bdc3c7", "metal")
    p.box((w, 0.3, 7), (0, 0, 3.5), "#bdc3c7", "metal")
    for z in (1.0, 3.2, 5.4):
        p.box((w, 2.5, 0.2), (0, 0, z), "#95a5a6", "metal")
        bx = -w / 2 + 0.4
        while bx < w / 2 - 0.6:
            pw, ph = r.uniform(0.6, 1.1), r.uniform(0.9, 1.7)
            col = r.choice(["#e74c3c", "#f39c12", "#27ae60", "#2980b9", "#9b59b6", "#f1c40f", "#ffffff"])
            for side in (-0.7, 0.7):
                p.box((pw, 0.8, ph), (bx + pw / 2, side, z + 0.1 + ph / 2), col, solid=False)
            bx += pw + 0.15
    return p.parts


def checkout(x, y, yaw=0):
    p = Prop(x, y, yaw, tag="checkout")
    p.box((8, 3, 3.6), (0, 0, 1.8), "#34495e")
    p.box((8, 3.2, 0.2), (0, 0, 3.7), "#2c3e50", "metal")
    p.box((2, 1.6, 1.6), (2.5, 0, 4.6), "#7f8c8d", "metal")
    p.box((1.6, 0.1, 1.0), (2.5, -0.8, 4.8), "#55efc4", "emit", glow=1.0)
    return p.parts


def hospital_bed(x, y, yaw=0):
    p = Prop(x, y, yaw, tag="hospitalbed")
    p.box((5, 9, 0.6), (0, 0, 2.4), "#bdc3c7", "metal")
    p.box((4.8, 8.6, 0.8), (0, 0, 3.1), "#ecf0f1", "fabric")
    p.box((4.9, 5, 0.3), (0, -1.5, 3.6), "#74b9ff", "fabric")
    p.box((3.5, 1.4, 0.6), (0, 3.4, 3.7), "#ffffff", "fabric")
    p.box((5, 0.4, 3), (0, 4.5, 3.5), "#95a5a6", "metal")
    for sx in (-2, 2):
        for sy in (-4, 4):
            p.box((0.3, 0.3, 2.2), (sx, sy, 1.1), "#7f8c8d", "metal", solid=False)
    return p.parts


def iv_stand(x, y):
    p = Prop(x, y, tag="iv")
    p.cyl(0.8, 0.2, (0, 0, 0.1), "#7f8c8d", "metal")
    p.cyl(0.1, 7.5, (0, 0, 3.8), "#bdc3c7", "metal")
    p.box((0.9, 0.4, 1.4), (0.5, 0, 7.0), "#dff9fb", "glass", solid=False)
    return p.parts


def heart_monitor(x, y, yaw=0):
    p = Prop(x, y, yaw, tag="monitor")
    p.cyl(0.15, 5, (0, 0, 2.5), "#7f8c8d", "metal")
    p.box((2.6, 1.2, 2), (0, 0, 5.8), "#2d3436")
    p.box((2.3, 0.05, 1.7), (0, -0.62, 5.8), "#00e676", "emit", glow=1.3, solid=False)
    return p.parts


def cell_bars(x, y, yaw=0, w=12, h=10):
    p = Prop(x, y, yaw, tag="bars")
    n = int(w / 1.2)
    for i in range(n + 1):
        p.cyl(0.15, h, (-w / 2 + i * w / n, 0, h / 2), "#5d6d7e", "metal")
    p.box((w + 0.4, 0.4, 0.4), (0, 0, h), "#4d5656", "metal", solid=False)
    p.box((w + 0.4, 0.4, 0.4), (0, 0, 4.0), "#4d5656", "metal", solid=False)
    return p.parts


def bunk_bed(x, y, yaw=0, color="#7f8c8d"):
    p = Prop(x, y, yaw, tag="bunk")
    for z in (2.0, 6.0):
        p.box((4.6, 8.4, 0.5), (0, 0, z), color, "metal")
        p.box((4.2, 8.0, 0.6), (0, 0, z + 0.5), "#e9e6d9", "fabric")
    for sx in (-2.2, 2.2):
        for sy in (-4.0, 4.0):
            p.box((0.3, 0.3, 8), (sx, sy, 4), color, "metal")
    return p.parts


def police_desk(x, y, yaw=0):
    p = Prop(x, y, yaw, tag="frontdesk")
    p.box((12, 3, 4.2), (0, 0, 2.1), "#2c3e50", "wood")
    p.box((12.4, 3.4, 0.3), (0, 0, 4.3), "#1c2833", "wood")
    p.box((3, 0.2, 1.6), (-3, 1.0, 5.4), "#111111")
    p.box((2.8, 0.05, 1.4), (-3, 0.88, 5.4), "#5dade2", "emit", glow=1.0, solid=False)
    p.box((4, 0.2, 1.2), (0, -1.6, 3.2), "#f4d03f", "plastic", solid=False)
    return p.parts


# ---------------------------------------------------------------- lab / bunker / hideout
def lab_table(x, y, yaw=0, seed=0):
    r = random.Random(seed)
    p = Prop(x, y, yaw, tag="labtable")
    p.box((9, 4, 3.4), (0, 0, 1.7), "#dfe6e9", "metal")
    p.box((9.2, 4.2, 0.3), (0, 0, 3.55), "#2d3436", "plastic")
    for i in range(4):
        col = r.choice(["#00ff9d", "#ff3df2", "#3dd5ff", "#fff23d"])
        bx = -3.2 + i * 2.1
        p.cyl(0.45, 1.6, (bx, 0.2, 4.5), "#dff9fb", "glass", solid=False)
        p.cyl(0.38, 1.0, (bx, 0.2, 4.2), col, "emit", glow=2.2, solid=False)
    return p.parts


def tank(x, y, color="#00ff9d"):
    p = Prop(x, y, tag="tank")
    p.cyl(2.2, 0.8, (0, 0, 0.4), "#2d3436", "metal")
    p.cyl(1.9, 7, (0, 0, 4.3), "#dff9fb", "glass")
    p.cyl(1.7, 6.6, (0, 0, 4.3), color, "emit", glow=0.9, solid=False)
    p.cyl(2.2, 0.8, (0, 0, 8.2), "#2d3436", "metal")
    return p.parts


def crate(x, y, s=3, yaw=0, color="#a0522d"):
    p = Prop(x, y, yaw, tag="crate")
    p.box((s, s, s), (0, 0, s / 2), color, "wood")
    p.box((s + 0.05, s * 0.2, s + 0.05), (0, 0, s / 2), "#6e3b1e", "wood", solid=False)
    return p.parts


def barrel(x, y, color="#c0392b"):
    p = Prop(x, y, tag="barrel")
    p.cyl(1.2, 3.6, (0, 0, 1.8), color, "metal")
    p.cyl(1.25, 0.25, (0, 0, 1.0), "#555555", "metal", solid=False)
    p.cyl(1.25, 0.25, (0, 0, 2.6), "#555555", "metal", solid=False)
    return p.parts


def safe(x, y, yaw=0):
    p = Prop(x, y, yaw, tag="safe")
    p.box((4, 3.5, 5), (0, 0, 2.5), "#4d5656", "metal")
    p.cyl(0.7, 0.3, (0, -1.85, 3), "#bdc3c7", "metal", rot=(90, 0, 0), solid=False)
    return p.parts


def gold_pile(x, y, seed=0):
    r = random.Random(seed)
    p = Prop(x, y, tag="gold")
    for i in range(9):
        p.box((1.4, 0.7, 0.5), (r.uniform(-1.5, 1.5), r.uniform(-1, 1), 0.25 + 0.5 * (i // 4)),
              "#f5c542", "gold", rot=(0, 0, r.uniform(0, 90)))
    return p.parts


def monitor_wall(x, y, yaw=0, color="#ff3b3b"):
    p = Prop(x, y, yaw, tag="screens")
    for i in range(3):
        for j in range(2):
            p.box((3.6, 0.3, 2.3), (-4 + i * 4, 0, 6 + j * 2.6), "#111111", solid=False)
            p.box((3.3, 0.05, 2.0), (-4 + i * 4, -0.18, 6 + j * 2.6), color, "emit", glow=1.4, solid=False)
    return p.parts


# ---------------------------------------------------------------- outdoor
def tree(x, y, s=1.0, seed=0):
    r = random.Random(seed)
    p = Prop(x, y, tag="tree")
    p.cyl(0.8 * s, 6 * s, (0, 0, 3 * s), "#7b4a26", "wood")
    g = r.choice(["#2f9e44", "#37b24d", "#2b8a3e"])
    p.box((6 * s, 6 * s, 4 * s), (0, 0, 8 * s), g, "plastic", solid=False)
    p.box((4.4 * s, 4.4 * s, 2.6 * s), (0, 0, 11 * s), g, "plastic", solid=False)
    return p.parts


def streetlight(x, y, yaw=0):
    p = Prop(x, y, yaw, tag="streetlight")
    p.cyl(0.3, 14, (0, 0, 7), "#2d3436", "metal")
    p.box((0.4, 3.2, 0.4), (0, -1.4, 14), "#2d3436", "metal", solid=False)
    p.box((1.2, 1.4, 0.4), (0, -2.8, 13.7), "#fff3c4", "emit", glow=2.5, solid=False)
    return p.parts


def bench(x, y, yaw=0, color="#8e5b34"):
    p = Prop(x, y, yaw, tag="bench")
    p.box((7, 2.2, 0.4), (0, 0, 2.0), color, "wood")
    p.box((7, 0.4, 1.8), (0, 1.0, 3.2), color, "wood")
    for sx in (-3, 3):
        p.box((0.4, 2.2, 1.8), (sx, 0, 0.9), "#2d3436", "metal")
    return p.parts


def car(x, y, yaw=0, color="#e74c3c"):
    p = Prop(x, y, yaw, tag="car")
    p.box((6, 12, 3), (0, 0, 2.3), color, "metal")
    p.box((5.4, 6, 2.6), (0, 0.6, 5.0), color, "metal")
    p.box((5.5, 5.6, 2.0), (0, 0.6, 5.0), "#9fd3ff", "glass", solid=False)
    for sx in (-3, 3):
        for sy in (-3.8, 3.8):
            p.cyl(1.3, 1, (sx, sy, 1.3), "#1e1e1e", "plastic", rot=(0, 90, 0))
    p.box((1.2, 0.2, 0.6), (-2, -6.05, 2.8), "#fff9c4", "emit", glow=2, solid=False)
    p.box((1.2, 0.2, 0.6), (2, -6.05, 2.8), "#fff9c4", "emit", glow=2, solid=False)
    return p.parts


def house(x, y, yaw=0, wall="#f5e6ca", roof="#b03a2e", w=20, d=16, h=12, seed=0, broken=False):
    r = random.Random(seed)
    p = Prop(x, y, yaw, tag="house")
    p.box((w, d, h), (0, 0, h / 2), wall, "brick" if broken else "plastic")
    p.wedge((w + 1, d / 2 + 0.5, 5), (0, -d / 4, h + 2.5), roof, "plastic")
    p.wedge((w + 1, d / 2 + 0.5, 5), (0, d / 4, h + 2.5), roof, "plastic", rot=(0, 0, 180))
    p.box((4, 0.3, 7), (0, -d / 2 - 0.1, 3.5), "#6e4423" if not broken else "#4a3b2a", "wood", solid=False)
    for sx in (-w / 3, w / 3):
        lit = r.random() < 0.6
        p.box((4, 0.3, 3.5), (sx, -d / 2 - 0.1, 7), "#ffe8a3" if lit else "#7fb8e6", "emit",
              glow=1.2 if lit else 0.3, solid=False)
        p.box((4.6, 0.35, 0.4), (sx, -d / 2 - 0.12, 8.9), "#ffffff", solid=False)
    if broken:
        p.box((3, 0.4, 2), (w / 3, -d / 2 - 0.2, 7), "#6b4f2a", "wood", rot=(0, 25, 0), solid=False)
    return p.parts


def building(x, y, w=18, d=18, h=40, color="#7f8c8d", seed=0, yaw=0):
    r = random.Random(seed)
    p = Prop(x, y, yaw, tag="building")
    p.box((w, d, h), (0, 0, h / 2), color, "concrete")
    rows = int((h - 6) / 5)
    cols = int(w / 4.5)
    for i in range(rows):
        for j in range(cols):
            lit = r.random() < 0.35
            p.box((2.6, 0.3, 3), (-w / 2 + 2.4 + j * (w - 4.8) / max(1, cols - 1), -d / 2 - 0.1, 8 + i * 5),
                  "#ffe9a8" if lit else "#4b6584", "emit", glow=1.0 if lit else 0.15, solid=False)
    p.box((6, 0.3, 6), (0, -d / 2 - 0.1, 3), "#2c3e50", "glass", solid=False)
    return p.parts


def fence(x, y, yaw=0, length=20, color="#ffffff"):
    p = Prop(x, y, yaw, tag="fence")
    n = int(length / 2)
    for i in range(n + 1):
        p.box((0.5, 0.5, 4), (-length / 2 + i * length / n, 0, 2), color, "wood")
    p.box((length, 0.3, 0.5), (0, 0, 3.2), color, "wood")
    p.box((length, 0.3, 0.5), (0, 0, 1.6), color, "wood")
    return p.parts


def swing(x, y, yaw=0):
    p = Prop(x, y, yaw, tag="swing")
    for sx in (-5, 5):
        p.box((0.5, 0.5, 11), (sx, -2, 5.5), "#e74c3c", "metal", rot=(-12, 0, 0))
        p.box((0.5, 0.5, 11), (sx, 2, 5.5), "#e74c3c", "metal", rot=(12, 0, 0))
    p.box((10.5, 0.5, 0.5), (0, 0, 10.7), "#e74c3c", "metal", solid=False)
    for sx in (-2.3, 2.3):
        p.box((0.1, 0.1, 7.5), (sx - 0.9, 0, 6.8), "#555555", "metal", solid=False)
        p.box((0.1, 0.1, 7.5), (sx + 0.9, 0, 6.8), "#555555", "metal", solid=False)
        p.box((2.2, 1.2, 0.3), (sx, 0, 3.0), "#2d3436", solid=False)
    return p.parts


def slide(x, y, yaw=0):
    p = Prop(x, y, yaw, tag="slide")
    p.box((4, 4, 8), (0, 3, 4), "#3498db")
    p.box((3, 10, 0.4), (0, -3.5, 4.0), "#f1c40f", rot=(-38, 0, 0), solid=False)
    p.box((0.4, 4, 4), (-2, 6.5, 2), "#3498db", solid=False)
    return p.parts


def sandbox(x, y):
    p = Prop(x, y, tag="sandbox")
    p.box((10, 10, 0.8), (0, 0, 0.4), "#c0392b", "wood")
    p.box((9, 9, 0.85), (0, 0, 0.43), "#f6d68b", "plastic", solid=False)
    return p.parts


def fountain(x, y):
    p = Prop(x, y, tag="fountain")
    p.cyl(5, 1.6, (0, 0, 0.8), "#b2bec3", "concrete")
    p.cyl(4.4, 1.7, (0, 0, 0.9), "#4fc3f7", "water", solid=False)
    p.cyl(0.8, 4, (0, 0, 2.5), "#b2bec3", "concrete")
    p.cyl(2, 0.6, (0, 0, 4.5), "#b2bec3", "concrete")
    return p.parts


def trash_pile(x, y, seed=0):
    r = random.Random(seed)
    p = Prop(x, y, tag="trash")
    for _ in range(6):
        s = r.uniform(0.6, 1.5)
        p.box((s, s, s * 0.7), (r.uniform(-2, 2), r.uniform(-2, 2), s * 0.35),
              r.choice(["#5d4037", "#424242", "#6d4c41", "#827717", "#37474f"]), solid=False)
    p.cyl(1.0, 3, (0, 2.5, 1.5), "#4e5a5c", "metal")
    return p.parts


def pool(x, y, w=16, d=10):
    p = Prop(x, y, tag="pool")
    p.box((w + 2, d + 2, 0.5), (0, 0, 0.25), "#ecf0f1", "marble", solid=False)
    p.box((w, d, 0.55), (0, 0, 0.28), "#2ec4f1", "water", solid=False)
    return p.parts


def chandelier(x, y, z):
    p = Prop(x, y, tag="chandelier")
    p.cyl(0.1, 3, (0, 0, z - 1.5), "#f5c542", "gold", solid=False)
    p.cyl(2.5, 0.4, (0, 0, z - 3.2), "#f5c542", "gold", solid=False)
    for a in range(0, 360, 45):
        cx, cy = math.cos(math.radians(a)) * 2.4, math.sin(math.radians(a)) * 2.4
        p.sphere(0.35, (cx, cy, z - 2.7), "#fff4c2", "emit", glow=3.0, solid=False)
    return p.parts


def pillar(x, y, h=14, color="#f8f4ec"):
    p = Prop(x, y, tag="pillar")
    p.cyl(1.0, h, (0, 0, h / 2), color, "marble")
    p.box((2.6, 2.6, 0.6), (0, 0, 0.3), color, "marble")
    p.box((2.6, 2.6, 0.6), (0, 0, h - 0.3), color, "marble", solid=False)
    return p.parts


def vault_door(x, y, yaw=0, r=5.5):
    """Round bank vault door standing open against the wall (steel ring, bolts, wheel)."""
    p = Prop(x, y, yaw, tag="vault_door")
    p.cyl(r + 0.8, 0.8, (0, 0, r + 1.2), "#7f8c8d", "metal", rot=(90, 0, 0))
    p.cyl(r, 1.0, (0, -0.5, r + 1.2), "#aab7b8", "metal", rot=(90, 0, 0), solid=False)
    for k in range(8):
        a = k * math.pi / 4
        p.cyl(0.35, 0.6, (math.cos(a) * (r - 0.8), -1.1, r + 1.2 + math.sin(a) * (r - 0.8)), "#566573", "metal",
              rot=(90, 0, 0), solid=False)
    p.cyl(1.6, 0.3, (0, -1.25, r + 1.2), "#d4af37", "gold", rot=(90, 0, 0), solid=False)
    for k in range(3):
        p.box((4.4, 0.3, 0.35), (0, -1.4, r + 1.2), "#d4af37", "gold", rot=(0, k * 60, 0), solid=False)
    return p.parts


def cash_shelf(x, y, yaw=0, w=8, seed=0):
    """Metal shelf full of banded cash stacks."""
    r = random.Random(seed)
    p = Prop(x, y, yaw, tag="cash")
    for z in (0.2, 3.0, 5.8):
        p.box((w, 2.2, 0.25), (0, 0, z), "#5d6d7e", "metal")
        for i in range(int(w / 1.3)):
            hgt = r.choice((0.6, 0.9, 1.2))
            p.box((1.0, 1.6, hgt), (-w / 2 + 0.75 + i * 1.3, 0, z + 0.15 + hgt / 2), "#58b368", "plastic", solid=False)
            p.box((1.05, 0.3, hgt + 0.02), (-w / 2 + 0.75 + i * 1.3, 0, z + 0.15 + hgt / 2), "#f4f1de", solid=False)
    for sx in (-w / 2, w / 2):
        p.box((0.3, 2.2, 8.2), (sx, 0, 4.1), "#566573", "metal")
    return p.parts
