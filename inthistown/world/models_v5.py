"""V5 model library: detailed, reusable Roblox-style models.

Two kinds of output:
* static parts (list of primitive dicts, see props.py), placed in world coordinates;
* dynamic objects ``{"id", "pivot", "rot", "parts", "parent"?, "kind"?}`` whose parts are in the
  object's LOCAL coordinates.  The director animates objects per frame (position, rotation, scale,
  visibility, one free channel - wheel spin, door angle ...), the renderer builds them under one
  pivot.  This is the world-state system: a reward that appears stays an object with a state.

Units are studs (a grown-up character is ~7 studs tall).  Every model is built from bevelled
boxes, cylinders, wedges and spheres in the Roblox style - no photorealism.
"""
from __future__ import annotations

import math
import random

from .props import Prop


def obj(oid, pivot, parts, rot=(0, 0, 0), parent=None, kind="rigid", **kw):
    d = {"id": oid, "pivot": [round(v, 3) for v in pivot], "rot": list(rot), "parts": parts, "kind": kind}
    if parent:
        d["parent"] = parent
    d.update(kw)
    return d


# ======================================================================= nature
GREENS = ["#3fae49", "#4cbb4f", "#2f9e44", "#58c25a", "#37a046"]


def tree(x, y, s=1.0, seed=0, kind=None):
    """Round crown made of several overlapping spheres (reads much better than stacked cubes)."""
    r = random.Random(seed)
    kind = kind or r.choice(["round", "round", "tall", "blossom"])
    p = Prop(x, y, tag="tree")
    p.cyl(0.7 * s, 7 * s, (0, 0, 3.5 * s), "#7b4a26", "wood")
    cols = {"round": GREENS, "tall": ["#2b8a3e", "#2f9e44"], "blossom": ["#ff9ec7", "#ffb3d4", "#ffc9e0"]}[kind]
    if kind == "tall":
        for k in range(3):
            p.sphere((3.2 - k * 0.6) * s, (0, 0, (8 + k * 3) * s), r.choice(cols), "plastic", solid=False)
    else:
        n = 5
        for k in range(n):
            a = k / n * 2 * math.pi + r.random()
            p.sphere(r.uniform(2.4, 3.1) * s, (math.cos(a) * 2.0 * s, math.sin(a) * 2.0 * s,
                                               r.uniform(8.5, 10.0) * s), r.choice(cols), "plastic", solid=False)
        p.sphere(3.2 * s, (0, 0, 11 * s), r.choice(cols), "plastic", solid=False)
    return p.parts


def palm(x, y, s=1.0, seed=0):
    r = random.Random(seed)
    p = Prop(x, y, tag="tree")
    lean = r.uniform(-8, 8)
    for k in range(6):
        p.cyl(0.65 * s - k * 0.04, 2.4 * s, (k * 0.25 * s * math.sin(math.radians(lean)), 0, (1.2 + k * 2.2) * s),
              "#a47148" if k % 2 else "#8d5f3a", "wood")
    top = (1.2 + 6 * 2.2) * s
    tx = 6 * 0.25 * s * math.sin(math.radians(lean))
    for k in range(7):
        a = k / 7 * 360 + r.uniform(-10, 10)
        rx = math.cos(math.radians(a)) * 3.2 * s
        ry = math.sin(math.radians(a)) * 3.2 * s
        p.box((7 * s, 1.6 * s, 0.25), (tx + rx, ry, top - 0.6 * s), r.choice(["#2f9e44", "#3fae49"]), "plastic",
              rot=(0, 18, a), solid=False)
    p.sphere(0.9 * s, (tx, 0, top), "#6b4f2a", "wood", solid=False)
    return p.parts


def bush(x, y, s=1.0, seed=0, flowers=None):
    r = random.Random(seed)
    p = Prop(x, y, tag="bush")
    for k in range(3):
        p.sphere(r.uniform(1.3, 1.8) * s, ((k - 1) * 1.6 * s, r.uniform(-0.4, 0.4), 1.2 * s), r.choice(GREENS),
                 solid=False)
    if flowers:
        for k in range(6):
            p.sphere(0.32 * s, (r.uniform(-2.5, 2.5) * s, r.uniform(-1.2, -0.6) * s, r.uniform(1.4, 2.4) * s),
                     flowers, "plastic", solid=False)
    return p.parts


def hedge(x, y, yaw=0, length=12, h=2.6, color="#2f9e44"):
    p = Prop(x, y, yaw, tag="hedge")
    p.box((length, 2.2, h), (0, 0, h / 2), color, "grass", bevel=0.5)
    return p.parts


def flower_bed(x, y, yaw=0, length=8, seed=0):
    r = random.Random(seed)
    p = Prop(x, y, yaw, tag="flowers")
    p.box((length, 2.2, 0.5), (0, 0, 0.25), "#6b4f2a", "wood")
    for k in range(int(length * 1.5)):
        fx = -length / 2 + 0.5 + k * (length - 1) / max(1, int(length * 1.5) - 1)
        p.cyl(0.08, 0.9, (fx, r.uniform(-0.6, 0.6), 0.9), "#2f9e44", solid=False)
        p.sphere(0.32, (fx, r.uniform(-0.6, 0.6), 1.45), r.choice(["#ff6b6b", "#ffd93d", "#ff9ff3", "#ffffff",
                                                                   "#a29bfe"]), solid=False)
    return p.parts


def hill(x, y, r_, color="#5cb85c"):
    return [{"t": "sphere", "r": r_, "p": [x, y, -r_ * 0.55], "c": color, "m": "grass", "solid": False,
             "tag": "hill"}]


# ======================================================================= street
def road(x, y, length, width=16, yaw=0, crossing_at=None):
    p = Prop(x, y, yaw, tag="road")
    p.box((length, width, 0.1), (0, 0, 0.03), "#3a3b40", "asphalt", solid=False)
    n = int(length / 7)
    for i in range(n):
        p.box((3.4, 0.45, 0.12), (-length / 2 + 3.5 + i * 7, 0, 0.06), "#f7f1e1", solid=False)
    for sy in (-width / 2 + 0.6, width / 2 - 0.6):
        p.box((length, 0.3, 0.12), (0, sy, 0.06), "#f5d76e", solid=False)
    if crossing_at is not None:
        for k in range(7):
            p.box((1.1, width - 2, 0.13), (crossing_at - 4 + k * 1.4, 0, 0.07), "#f5f5f5", solid=False)
    return p.parts


def sidewalk(x, y, length, width=6, yaw=0):
    p = Prop(x, y, yaw, tag="sidewalk")
    p.box((length, width, 0.5), (0, 0, 0.25), "#c9ccd1", "concrete", solid=False, bevel=0.1)
    p.box((length, 0.6, 0.62), (0, -width / 2 + 0.3, 0.31), "#a5a9ae", "concrete", solid=False, bevel=0.1)
    for k in range(int(length / 6)):
        p.box((0.12, width - 0.8, 0.52), (-length / 2 + 6 + k * 6, 0.3, 0.26), "#b0b4b9", solid=False, bevel=0)
    return p.parts


def streetlight(x, y, yaw=0):
    p = Prop(x, y, yaw, tag="streetlight")
    p.cyl(0.55, 0.8, (0, 0, 0.4), "#2d3436", "metal")
    p.cyl(0.28, 13, (0, 0, 6.8), "#34495e", "metal")
    p.box((0.35, 3.0, 0.35), (0, -1.3, 13.2), "#34495e", "metal", solid=False)
    p.box((1.4, 1.6, 0.5), (0, -2.7, 13.0), "#2d3436", "metal", solid=False)
    p.box((1.1, 1.3, 0.2), (0, -2.7, 12.7), "#fff3c4", "emit", glow=1.5, solid=False)
    return p.parts


def hydrant(x, y):
    p = Prop(x, y, tag="hydrant")
    p.cyl(0.55, 2.0, (0, 0, 1.0), "#e74c3c")
    p.sphere(0.55, (0, 0, 2.0), "#e74c3c")
    p.cyl(0.25, 1.6, (0, 0, 1.3), "#c0392b", rot=(90, 0, 0))
    return p.parts


def mailbox(x, y, yaw=0, color="#2d6cdf"):
    p = Prop(x, y, yaw, tag="mailbox")
    p.box((0.4, 0.4, 3.4), (0, 0, 1.7), "#6d4c41", "wood")
    p.box((1.2, 2.0, 1.1), (0, 0, 3.7), color, bevel=0.3)
    p.box((0.1, 0.5, 0.9), (0.65, 0.4, 4.3), "#e74c3c", solid=False)
    return p.parts


def trash_can(x, y, color="#2e8b57"):
    p = Prop(x, y, tag="trash")
    p.cyl(0.9, 2.6, (0, 0, 1.3), color)
    p.cyl(1.0, 0.25, (0, 0, 2.7), "#2d3436")
    return p.parts


def bench(x, y, yaw=0, color="#b5651d"):
    p = Prop(x, y, yaw, tag="bench")
    for k in range(3):
        p.box((7, 0.6, 0.25), (0, -0.7 + k * 0.7, 2.0), color, "wood")
    for k in range(2):
        p.box((7, 0.25, 0.6), (0, 1.0, 2.8 + k * 0.8), color, "wood")
    for sx in (-3, 3):
        p.box((0.3, 2.0, 2.0), (sx, 0, 1.0), "#2d3436", "metal")
    return p.parts


def fence(x, y, yaw=0, length=20, color="#ffffff", h=3.0):
    p = Prop(x, y, yaw, tag="fence")
    n = int(length / 1.4)
    for k in range(n + 1):
        px = -length / 2 + k * length / n
        p.box((0.35, 0.3, h), (px, 0, h / 2), color, bevel=0.06)
        p.wedge((0.35, 0.3, 0.4), (px, 0, h + 0.2), color, rot=(90, 0, 0), solid=False)
    for z in (h * 0.35, h * 0.78):
        p.box((length, 0.2, 0.3), (0, 0.18, z), color, solid=False)
    return p.parts


def parked_car(x, y, yaw=0, color="#3498db", seed=0):
    """Everyday hatchback (static, background traffic uses car_dynamic)."""
    return _car_parts(Prop(x, y, yaw, tag="car"), color)


def _car_parts(p, color, wheels=True):
    p.box((5.6, 11, 2.2), (0, 0, 2.0), color, "metal", bevel=0.5)
    p.box((5.2, 6.2, 2.4), (0, 0.8, 4.2), color, "metal", bevel=0.6)
    p.box((5.3, 5.8, 1.9), (0, 0.8, 4.25), "#bfe3ff", "glass", solid=False, bevel=0.5)
    p.box((5.0, 0.2, 0.6), (0, -5.55, 2.4), "#d7dadd", "metal", solid=False)
    for sx in (-1.9, 1.9):
        p.box((1.0, 0.2, 0.6), (sx, -5.55, 2.9), "#fff9c4", "emit", glow=1.5, solid=False)
        p.box((1.0, 0.2, 0.5), (sx, 5.55, 2.9), "#ff3b30", "emit", glow=1.2, solid=False)
    if wheels:
        for sx in (-2.7, 2.7):
            for sy in (-3.4, 3.6):
                p.cyl(1.15, 0.9, (sx, sy, 1.15), "#1e1e1e", rot=(0, 90, 0))
                p.cyl(0.6, 0.95, (sx, sy, 1.15), "#c9ccd1", "metal", rot=(0, 90, 0))
    return p.parts


def car_dynamic(oid, x, y, yaw, color):
    """Background car: body object + 4 wheel objects (spin channel)."""
    body = _car_parts(Prop(0, 0, 0), color, wheels=False)
    objs = [obj(oid, (x, y, 0), body, rot=(0, 0, yaw))]
    for k, (sx, sy) in enumerate(((-2.7, -3.4), (2.7, -3.4), (-2.7, 3.6), (2.7, 3.6))):
        objs.append(obj(f"{oid}_w{k}", (sx, sy, 1.15), _wheel(1.15, 0.9, "#c9ccd1"), parent=oid, kind="wheel"))
    return objs


def _wheel(r, w, rim, spokes=5, rim_m="metal"):
    p = Prop(0, 0, 0)
    p.cyl(r, w, (0, 0, 0), "#1c1c1f", rot=(0, 90, 0))
    p.cyl(r * 0.62, w + 0.06, (0, 0, 0), rim, rim_m, rot=(0, 90, 0))
    for k in range(spokes):     # spokes make the rotation visible
        a = k / spokes * 180
        p.box((w + 0.12, r * 1.1, 0.16), (0, 0, 0), "#2d3436", "metal", rot=(a, 0, 0), solid=False)
    p.cyl(r * 0.18, w + 0.16, (0, 0, 0), rim, rim_m, rot=(0, 90, 0))
    return p.parts


# ======================================================================= buildings
HOUSE_STYLES = [
    dict(wall="#f7d9a8", trim="#ffffff", roof="#c0392b", door="#2e86de", m="plastic"),
    dict(wall="#a9d6f5", trim="#ffffff", roof="#34495e", door="#e67e22", m="plastic"),
    dict(wall="#c96f4a", trim="#f5efe6", roof="#4e3b31", door="#27ae60", m="brick"),
    dict(wall="#d8f3dc", trim="#ffffff", roof="#2d6a4f", door="#c0392b", m="plastic"),
    dict(wall="#ffe8f0", trim="#ffffff", roof="#8e44ad", door="#2c3e50", m="plastic"),
    dict(wall="#fff3c4", trim="#8d6e63", roof="#d35400", door="#1e3799", m="plastic"),
]


def window(p, x, z, y, w=3.6, h=3.6, trim="#ffffff", lit=False, shutters=None, sill=True):
    """Framed window with cross bars, glass and optional shutters (local coords of Prop p; facing -y)."""
    p.box((w + 0.6, 0.4, h + 0.6), (x, y - 0.05, z), trim, solid=False, bevel=0.1)
    p.box((w, 0.3, h), (x, y - 0.25, z), "#ffe6a8" if lit else "#8ecdf5", "emit", glow=0.9 if lit else 0.35,
          solid=False, bevel=0.02)
    p.box((0.22, 0.35, h), (x, y - 0.35, z), trim, solid=False, bevel=0.02)
    p.box((w, 0.35, 0.22), (x, y - 0.35, z), trim, solid=False, bevel=0.02)
    if sill:
        p.box((w + 1.0, 0.8, 0.3), (x, y - 0.45, z - h / 2 - 0.35), trim, solid=False)
    if shutters:
        for sx in (-1, 1):
            p.box((w * 0.42, 0.25, h + 0.4), (x + sx * (w / 2 + w * 0.26), y - 0.2, z), shutters, solid=False)
            for k in range(4):
                p.box((w * 0.36, 0.3, 0.12), (x + sx * (w / 2 + w * 0.26), y - 0.3, z - h / 2 + 0.6 + k * h / 4.3),
                      _shade(shutters, 0.8), solid=False, bevel=0)


def gable_roof(p, w, d, h0, rise, color, overhang=1.2, fascia="#ffffff"):
    W, D = w + 2 * overhang, d + 2 * overhang
    p.wedge((W, D / 2, rise), (0, -D / 4, h0 + rise / 2), color, rot=(0, 0, 0))
    p.wedge((W, D / 2, rise), (0, D / 4, h0 + rise / 2), color, rot=(0, 0, 180))
    p.box((W + 0.2, 0.5, 0.5), (0, -D / 2 + 0.1, h0 - 0.1), fascia, solid=False)
    p.box((W + 0.2, 0.5, 0.5), (0, D / 2 - 0.1, h0 - 0.1), fascia, solid=False)
    p.box((W, 0.7, 0.4), (0, 0, h0 + rise + 0.05), _shade(color, 0.8), solid=False)   # ridge


def house(x, y, yaw=0, style=0, seed=0, w=22, d=16, floors=2, garage=None, porch=True, lit=False):
    """Detailed family house (front faces -y before yaw)."""
    r = random.Random(seed)
    st = HOUSE_STYLES[style % len(HOUSE_STYLES)]
    p = Prop(x, y, yaw, tag="house")
    fh = 6.5
    h = floors * fh
    p.box((w + 0.8, d + 0.8, 1.0), (0, 0, 0.5), "#9a9a9a", "concrete")                 # foundation
    p.box((w, d, h), (0, 0, 1.0 + h / 2), st["wall"], st["m"], bevel=0.15)
    if st["m"] != "brick":
        for k in range(int(h / 1.2)):                                                  # siding lines
            p.box((w + 0.06, 0.06, 0.08), (0, -d / 2 - 0.02, 1.6 + k * 1.2), _shade(st["wall"], 0.9), solid=False,
                  bevel=0)
    for sx in (-w / 2, w / 2):                                                         # corner trims
        p.box((0.6, 0.6, h), (sx, -d / 2, 1.0 + h / 2), st["trim"], solid=False)
    p.box((w + 0.4, 0.5, 0.5), (0, -d / 2 - 0.05, 1.0 + fh), st["trim"], solid=False)  # floor band
    gable_roof(p, w, d, 1.0 + h, 6.0, st["roof"], fascia=st["trim"])
    # chimney
    cx = r.choice([-1, 1]) * w * 0.3
    p.box((2.0, 2.0, 7.5), (cx, d * 0.15, 1.0 + h + 3.2), "#b35d3f", "brick")
    p.box((2.4, 2.4, 0.4), (cx, d * 0.15, 1.0 + h + 7.0), "#7f8c8d", "concrete", solid=False)
    # door with frame, knob, steps
    p.box((4.6, 0.5, 7.6), (0, -d / 2 - 0.1, 4.6), st["trim"], solid=False)
    p.box((3.6, 0.4, 7.0), (0, -d / 2 - 0.35, 4.5), st["door"], "wood", solid=False)
    for k in range(2):
        p.box((2.4, 0.2, 2.4), (0, -d / 2 - 0.58, 3.2 + k * 3.0), _shade(st["door"], 0.85), solid=False)
    p.sphere(0.28, (1.2, -d / 2 - 0.65, 4.4), "#f5c542", "gold", solid=False)
    for k in range(2):
        p.box((6 - k * 1.2, 1.4, 0.5), (0, -d / 2 - 1.2 - (1 - k) * 1.2, 0.25 + k * 0.5), "#b0b4b9", "concrete")
    if porch:
        p.box((10, 0.5, 0.6), (0, -d / 2 - 3.4, 1.0 + 7.6), st["trim"], solid=False)
        p.wedge((10.5, 3.8, 1.6), (0, -d / 2 - 1.9, 1.0 + 8.6), st["roof"], solid=False)
        for sx in (-4.6, 4.6):
            p.box((0.6, 0.6, 7.6), (sx, -d / 2 - 3.4, 4.8), st["trim"])
    # windows: ground floor beside the door, upper floor row
    shutters = r.choice([None, _shade(st["door"], 0.9), "#ffffff"])
    for sx in (-w * 0.3, w * 0.3):
        window(p, sx, 1.0 + fh * 0.5 + 0.3, -d / 2, 3.8, 3.4, st["trim"], lit, shutters)
    for f in range(1, floors):
        for k in range(3):
            window(p, -w * 0.32 + k * w * 0.32, 1.0 + fh * (f + 0.5), -d / 2, 3.2, 3.2, st["trim"],
                   lit and k == 1, shutters)
    # side windows (visible from 3/4 angles)
    for sgn in (-1, 1):
        p.box((0.4, 3.6, 3.4), (sgn * (w / 2 + 0.1), 0, 1.0 + fh * 0.5 + 0.3), st["trim"], solid=False)
        p.box((0.45, 3.0, 2.8), (sgn * (w / 2 + 0.15), 0, 1.0 + fh * 0.5 + 0.3), "#8ecdf5", "emit", glow=0.35,
              solid=False)
    if garage:
        gx = w / 2 + 5.5
        p.box((10, d * 0.8, 8), (gx, d * 0.1, 4.5), st["wall"], st["m"])
        p.box((8.4, 0.4, 6.0), (gx, -d * 0.3 - 0.2, 3.8), "#ecf0f1", solid=False)
        for k in range(5):
            p.box((8.4, 0.5, 0.12), (gx, -d * 0.3 - 0.35, 1.4 + k * 1.15), "#c9ccd1", solid=False, bevel=0)
        p.wedge((11, d * 0.8 + 1, 2.0), (gx, d * 0.1, 9.5), st["roof"], rot=(0, 0, 90))
    return p.parts


def shop(x, y, yaw=0, name="SHOP", color="#ff7675", awning=("#ffffff", "#e74c3c"), w=20, d=14, h=12,
         sign="#2d3436"):
    p = Prop(x, y, yaw, tag="shop")
    p.box((w, d, h), (0, 0, h / 2), color, "plastic", bevel=0.2)
    p.box((w + 0.6, d + 0.6, 1.0), (0, 0, h + 0.5), _shade(color, 0.75), solid=False)
    p.box((w - 3, 0.4, 6), (0, -d / 2 - 0.1, 4), "#9fd8ff", "emit", glow=0.45, solid=False)   # shop window
    for k in range(4):
        p.box((0.35, 0.5, 6), (-(w - 3) / 2 + k * (w - 3) / 3, -d / 2 - 0.2, 4), "#2d3436", solid=False)
    p.box((w - 2.4, 0.5, 0.4), (0, -d / 2 - 0.2, 7.1), "#2d3436", solid=False)
    n = 8
    for k in range(n):                                                                # striped awning
        p.wedge(((w - 1) / n, 3.4, 1.4), (-(w - 1) / 2 + (k + 0.5) * (w - 1) / n, -d / 2 - 1.7, 8.2),
                awning[k % 2], "fabric", rot=(0, 0, 0), solid=False)
    p.box((w * 0.7, 0.6, 2.4), (0, -d / 2 - 0.3, h - 1.8), sign, solid=False, bevel=0.2)
    p.text(name, 1.6, (0, -d / 2 - 0.7, h - 1.8), "#ffffff", rot=(90, 0, 0), solid=False, glow=1.2)
    return p.parts


def apartment(x, y, yaw=0, color="#e8d5b7", floors=5, w=24, d=18, seed=0, lod=False):
    """Apartment block.  lod=True (background skyline): each floor's windows are one glazed band with
    mullions - the same look from afar with a fraction of the parts (render/build time)."""
    r = random.Random(seed)
    p = Prop(x, y, yaw, tag="building")
    h = floors * 6 + 2
    p.box((w, d, h), (0, 0, h / 2), color, "plastic", bevel=0.2)
    p.box((w + 1, d + 1, 1.2), (0, 0, h + 0.6), _shade(color, 0.7), solid=False)
    if lod:
        for f in range(floors):
            lit = r.random() < 0.3
            p.box((w * 0.86, 0.3, 3.2), (0, -d / 2 - 0.1, 6 + f * 6), "#ffe6a8" if lit else "#8ecdf5", "emit",
                  glow=0.8 if lit else 0.3, solid=False)
            p.box((w + 0.3, 0.4, 0.5), (0, -d / 2 - 0.15, 3 + f * 6), _shade(color, 0.85), solid=False)
        for k in range(1, 4):
            p.box((0.5, 0.45, h - 4), (-w * 0.43 + k * w * 0.215, -d / 2 - 0.2, h / 2 + 1), _shade(color, 0.9),
                  solid=False)
        if r.random() < 0.6:
            p.box((2.6, 2.2, 1.6), (r.uniform(-w / 3, w / 3), 0, h + 2.0), "#b2bec3", "metal", solid=False)
        return p.parts
    for f in range(floors):
        p.box((w + 0.3, 0.3, 0.4), (0, -d / 2 - 0.05, 3 + f * 6), _shade(color, 0.85), solid=False)
        for k in range(4):
            window(p, -w * 0.36 + k * w * 0.24, 6 + f * 6, -d / 2, 2.8, 3.2, "#ffffff", r.random() < 0.25,
                   sill=False)
        if f > 0 and r.random() < 0.5:
            bx = -w * 0.24 + r.choice([0, 1]) * w * 0.48
            p.box((5, 2.0, 0.4), (bx, -d / 2 - 1.0, 3.6 + f * 6), "#dfe6e9", solid=False)
            p.box((5, 0.2, 1.6), (bx, -d / 2 - 2.0, 4.4 + f * 6), "#2d3436", "metal", solid=False)
    # rooftop clutter (AC units, water tank, antenna): wide shots read as a busy city
    for k in range(r.randint(2, 4)):
        p.box((2.4, 2.0, 1.4), (r.uniform(-w / 2 + 2, w / 2 - 2), r.uniform(-d / 2 + 2, d / 2 - 2), h + 1.9),
              "#b2bec3", "metal", solid=False)
    if r.random() < 0.6:
        tx, ty = r.uniform(-w / 3, w / 3), r.uniform(-d / 4, d / 4)
        p.cyl(1.6, 3.0, (tx, ty, h + 3.6), "#8d6e63", "wood", solid=False)
        for sx in (-1, 1):
            p.box((0.3, 0.3, 2.2), (tx + sx * 1.1, ty, h + 1.4), "#636e72", solid=False)
    if r.random() < 0.5:
        p.cyl(0.12, 5, (r.uniform(-w / 3, w / 3), r.uniform(-d / 3, d / 3), h + 3.6), "#636e72", "metal",
              solid=False)
    return p.parts


def billboard(x, y, yaw=0, title="BATTLE PASS", line2="SEASON 1 - BUY NOW", color="#6c5ce7", h=14):
    """Big roadside / rooftop billboard on two posts (glowing text, gradient-like two-tone board)."""
    p = Prop(x, y, yaw, tag="billboard")
    for sx in (-5, 5):
        p.box((0.8, 0.8, h), (sx, 0.6, h / 2), "#636e72", "metal")
    p.box((18, 0.8, 8.5), (0, 0, h + 3.6), color, bevel=0.3)
    p.box((18.6, 1.0, 1.0), (0, 0, h - 0.4), _shade(color, 0.6), solid=False)
    p.box((16.8, 0.3, 2.2), (0, -0.5, h + 1.4), _shade(color, 0.7), solid=False)
    p.text(title, 2.4, (0, -0.65, h + 5.0), "#ffd23f", rot=(90, 0, 0), solid=False, glow=2.0)
    p.text(line2, 1.0, (0, -0.75, h + 1.4), "#ffffff", rot=(90, 0, 0), solid=False, glow=1.4)
    return p.parts


def fountain(x, y, gold=False):
    p = Prop(x, y, tag="fountain")
    c = "#f5c542" if gold else "#d5d8dc"
    m = "gold" if gold else "concrete"
    p.cyl(6, 1.4, (0, 0, 0.7), "#bdc3c7", "concrete")
    p.cyl(5.3, 1.45, (0, 0, 0.75), "#4fc3f7", "water", solid=False)
    p.cyl(0.9, 4, (0, 0, 2.6), c, m)
    p.cyl(2.6, 0.6, (0, 0, 4.4), c, m)
    p.cyl(2.2, 0.62, (0, 0, 4.45), "#4fc3f7", "water", solid=False)
    p.sphere(0.9, (0, 0, 5.4), c, m, solid=False)
    return p.parts


# ======================================================================= dynamic props
def supercar(oid, x, y, yaw=0, color="#9be22d", accent="#1e1e1e", roof=True):
    """Wedge-shaped supercar in the style of an Italian supercar (no logos): low body, sharp hood,
    angled intakes, LED light bars, rear wing, scissor doors (objects f"{oid}_doorL/R", hinge at the
    front) and four wheels (objects f"{oid}_w0..3", spin channel).  Front = -y."""
    b = Prop(0, 0, 0)
    L, W = 13.0, 6.2
    b.box((W, L, 1.3), (0, 0.2, 1.55), color, "metal", bevel=0.35)                 # lower body
    b.box((W - 0.2, 4.2, 1.0), (0, -4.3, 2.55), color, "metal", bevel=0.3)         # front deck
    b.wedge((W - 0.3, 3.4, 1.0), (0, -6.0, 2.55), color, "metal", rot=(0, 0, 180))  # hood slope
    b.box((W - 0.2, 4.6, 1.3), (0, 3.6, 2.7), color, "metal", bevel=0.3)           # rear deck
    b.wedge((W - 0.6, 2.8, 1.5), (0, -1.1, 3.25), "#1b2633", "glass", rot=(0, 0, 180), solid=False)  # windshield
    if roof:
        b.box((W - 0.9, 2.6, 0.5), (0, 0.9, 3.75), color, "metal", bevel=0.2)      # roof
        b.wedge((W - 0.9, 2.4, 1.2), (0, 3.0, 3.35), "#1b2633", "glass", solid=False)  # rear window
    else:
        for sx in (-1.3, 1.3):                                                     # roll hoops behind the seats
            b.wedge((1.6, 2.2, 1.1), (sx, 2.6, 3.9), color, "metal", solid=False)
        b.box((W - 1.0, 2.0, 0.3), (0, 2.6, 3.4), accent, solid=False)             # engine cover vents
    for sx in (-1, 1):
        b.box((0.3, 3.0, 1.0), (sx * (W / 2 - 0.05), 3.0, 2.0), accent, solid=False)   # side intakes
        b.wedge((0.35, 2.2, 0.9), (sx * (W / 2 + 0.05), 1.1, 2.0), accent, rot=(0, 0, 180), solid=False)
        b.box((0.6, 0.5, 0.35), (sx * (W / 2 + 0.25), -1.8, 3.35), color, "metal", solid=False)  # mirrors
        # LED headlight bar (angled) + taillight
        b.box((1.9, 0.3, 0.32), (sx * 1.75, -6.55, 2.35), "#f2fbff", "emit", glow=3.0, solid=False,
              rot=(0, sx * 8, 0))
        b.box((2.2, 0.3, 0.35), (sx * 1.5, 5.95, 2.75), "#ff2d2d", "emit", glow=2.4, solid=False)
    b.box((3.6, 0.3, 0.5), (0, -6.6, 1.5), accent, solid=False)                    # front grille
    b.box((W - 1, 0.3, 0.7), (0, 6.0, 1.6), accent, solid=False)                    # diffuser
    for sx in (-0.5, 0.5):
        b.cyl(0.28, 0.6, (sx, 6.1, 1.4), "#c9ccd1", "metal", rot=(90, 0, 0), solid=False)  # exhausts
    b.box((W - 0.4, 1.0, 0.2), (0, 5.3, 4.2), accent, solid=False)                 # wing
    for sx in (-1.8, 1.8):
        b.box((0.25, 0.5, 0.9), (sx, 5.3, 3.7), accent, solid=False)
    b.box((W - 1.6, 1.6, 0.5), (0, 0.3, 2.9), "#2d3436", solid=False)              # cockpit tub
    b.box((1.6, 1.2, 1.2), (-1.3, 0.8, 3.0), "#c0392b", "fabric", solid=False)     # seats
    b.box((1.6, 1.2, 1.2), (1.3, 0.8, 3.0), "#c0392b", "fabric", solid=False)
    b.cyl(0.55, 0.15, (-1.3, -0.6, 3.6), "#1e1e1e", rot=(60, 0, 0), solid=False)  # steering wheel
    objs = [obj(oid, (x, y, 0), b.parts, rot=(0, 0, yaw), kind="car", length=L, width=W)]
    for k, (sx, sy, r) in enumerate(((-2.85, -4.0, 1.25), (2.85, -4.0, 1.25), (-2.85, 4.0, 1.35),
                                     (2.85, 4.0, 1.35))):
        objs.append(obj(f"{oid}_w{k}", (sx, sy, r), _wheel(r, 1.0, "#2d3436", 5, "metal"), parent=oid,
                        kind="wheel", radius=r))
    for side, sx in (("L", -1), ("R", 1)):
        d = Prop(0, 0, 0)
        # door panel + window; the hinge (pivot) sits at the front top of the door
        d.box((0.3, 3.4, 1.2), (0, 1.7, -0.9), color, "metal", bevel=0.15)
        d.wedge((0.25, 2.6, 1.0), (0, 1.5, 0.15), "#1b2633", "glass", rot=(0, 0, 180), solid=False)
        objs.append(obj(f"{oid}_door{side}", (sx * (W / 2 + 0.05), -1.9, 3.3), d.parts, parent=oid,
                        kind="door"))
    return objs


def mower(oid, x, y, yaw=0, color="#e74c3c"):
    """Push lawn mower. Pivot on the ground below the deck centre; front = -y; the handle rises to
    the back (+y) where the character holds it (grip at local (0, 3.4, 3.6))."""
    p = Prop(0, 0, 0)
    p.box((3.2, 3.4, 0.9), (0, 0, 0.95), color, "metal", bevel=0.3)
    p.cyl(1.0, 1.0, (0, -0.2, 1.8), "#2d3436", "metal")
    p.cyl(0.5, 0.3, (0, -0.2, 2.4), "#c9ccd1", "metal")
    p.box((2.4, 1.4, 1.4), (0, 2.0, 1.4), "#2f9e44", "fabric", bevel=0.3)        # grass bag
    for sx in (-0.9, 0.9):
        p.box((0.18, 0.18, 4.0), (sx, 2.4, 2.5), "#2d3436", "metal", rot=(-28, 0, 0), solid=False)
    p.cyl(0.14, 2.2, (0, 3.4, 3.6), "#2d3436", "metal", rot=(0, 90, 0), solid=False)
    p.cyl(0.2, 1.2, (0, 3.4, 3.6), "#111111", rot=(0, 90, 0), solid=False)
    objs = [obj(oid, (x, y, 0), p.parts, rot=(0, 0, yaw), kind="mower", grip=[0, 3.4, 3.6])]
    for k, (sx, sy) in enumerate(((-1.6, -1.2), (1.6, -1.2), (-1.6, 1.2), (1.6, 1.2))):
        objs.append(obj(f"{oid}_w{k}", (sx, sy, 0.55), _wheel(0.55, 0.35, "#f5f6fa", 4), parent=oid,
                        kind="wheel", radius=0.55))
    return objs


def padlock(oid, pivot, parent=None, s=1.0, color="#f5c542"):
    p = Prop(0, 0, 0)
    p.box((1.4 * s, 0.6 * s, 1.2 * s), (0, 0, 0), color, "gold", bevel=0.2 * s)
    for sx in (-0.45, 0.45):
        p.box((0.22 * s, 0.25 * s, 0.9 * s), (sx * s, 0, 0.95 * s), "#c9ccd1", "metal", solid=False)
    p.box((1.12 * s, 0.25 * s, 0.22 * s), (0, 0, 1.36 * s), "#c9ccd1", "metal", solid=False)
    p.cyl(0.14 * s, 0.1, (0, -0.33 * s, 0.05), "#2d3436", rot=(90, 0, 0), solid=False)
    return obj(oid, pivot, p.parts, parent=parent, kind="lock")


def fridge(oid, x, y, yaw=0, color="#e9eef2"):
    """Fridge body (static parts) + door object (hinge on the left, channel = opening angle) with a
    handle; returns (static_parts, objects).  Front = -y.  Handle grip world point: see 'handle'."""
    p = Prop(x, y, yaw, tag="fridge")
    p.box((5.2, 4.4, 10.6), (0, 0, 5.3), _shade(color, 0.93), bevel=0.25)
    p.box((5.0, 0.3, 0.2), (0, -2.22, 7.4), "#9aa3ab", solid=False)
    d = Prop(0, 0, 0)
    d.box((5.0, 0.5, 7.0), (2.5, -0.25, 3.5), color, bevel=0.2)             # lower door (local hinge at x=0)
    d.box((0.35, 0.45, 3.2), (4.4, -0.75, 4.4), "#b2bec3", "metal", solid=False)
    d.box((5.0, 0.5, 3.0), (2.5, -0.25, 8.75), color, bevel=0.2)             # freezer door
    d.box((0.35, 0.45, 1.6), (4.4, -0.75, 8.5), "#b2bec3", "metal", solid=False)
    for k, (mx, mz, mc) in enumerate(((1.2, 5.5, "#ff6b6b"), (2.3, 6.0, "#ffd93d"), (1.8, 4.6, "#4dabf7"))):
        d.box((0.6, 0.2, 0.6), (mx, -0.55, mz), mc, solid=False)
    import math as _m
    c, s_ = _m.cos(_m.radians(yaw)), _m.sin(_m.radians(yaw))
    hx, hy = -2.5, -2.25
    door = obj(f"{oid}_door", (x + hx * c - hy * s_, y + hx * s_ + hy * c, 0.0), d.parts, rot=(0, 0, yaw),
               kind="door")
    hl = (4.4, -0.75, 4.4)
    handle = (door["pivot"][0] + hl[0] * c - hl[1] * s_, door["pivot"][1] + hl[0] * s_ + hl[1] * c, hl[2])
    return p.parts, [door], handle


def interior_door(oid, x, y, yaw=0, color="#ffffff", sign=None, frame="#8d6e63"):
    """Door in a wall (front = -y): frame (static) + door leaf object hinged on the left + handle
    object (channel = press angle). Returns (static_parts, objects, handle_world_point)."""
    p = Prop(x, y, yaw, tag="door")
    p.box((5.6, 0.9, 0.6), (0, 0, 8.3), frame, "wood")
    for sx in (-2.65, 2.65):
        p.box((0.6, 0.9, 8.3), (sx, 0, 4.15), frame, "wood")
    if sign:
        p.box((2.4, 0.2, 1.2), (0, -0.55, 9.3), "#2d3436", solid=False, bevel=0.2)
        p.text(sign, 0.8, (0, -0.7, 9.3), "#ffffff", rot=(90, 0, 0), solid=False, glow=1.0)
    d = Prop(0, 0, 0)
    d.box((4.6, 0.35, 8.0), (2.3, 0, 4.0), color, "wood", bevel=0.08)
    for k in range(2):
        d.box((3.4, 0.1, 2.8), (2.3, -0.2, 2.2 + k * 3.6), _shade(color, 0.9), solid=False)
    import math as _m
    c, s_ = _m.cos(_m.radians(yaw)), _m.sin(_m.radians(yaw))
    hx, hy = -2.3, 0.0
    leaf = obj(f"{oid}_leaf", (x + hx * c - hy * s_, y + hx * s_ + hy * c, 0.0), d.parts, rot=(0, 0, yaw),
               kind="door")
    hp = Prop(0, 0, 0)
    hp.cyl(0.18, 0.3, (0, -0.15, 0), "#c9ccd1", "metal", rot=(90, 0, 0))
    hp.box((0.95, 0.22, 0.22), (-0.45, -0.32, 0), "#c9ccd1", "metal")
    handle = obj(f"{oid}_handle", (4.0, -0.2, 4.2), hp.parts, parent=leaf["id"], kind="handle")
    lx, ly = 4.0, -0.5
    hw = (leaf["pivot"][0] + lx * c - ly * s_, leaf["pivot"][1] + lx * s_ + ly * c, 4.2)
    return p.parts, [leaf, handle], hw


def crib(x, y, yaw=0, color="#ffffff", blanket="#9ad0ff", front_low=True):
    """Crib; front_low lowers the front side rail (-y) so the baby's face stays visible to the camera."""
    p = Prop(x, y, yaw, tag="crib")
    W, D = 7.0, 4.6
    p.box((W, D, 0.5), (0, 0, 2.2), color, "wood")
    p.box((W - 0.4, D - 0.4, 0.7), (0, 0, 2.75), "#ffffff", "fabric", bevel=0.2)    # mattress
    p.box((W - 1.0, D - 0.6, 0.35), (0.6, 0, 3.2), blanket, "fabric", bevel=0.15)   # blanket
    p.box((1.6, 2.6, 0.5), (-2.4, 0, 3.3), "#fdfdfd", "fabric", bevel=0.2)          # pillow
    for sx in (-W / 2, W / 2):
        for sy in (-D / 2, D / 2):
            p.box((0.5, 0.5, 5.8), (sx, sy, 2.9), color, "wood")
    for sy in (-D / 2, D / 2):
        top = 3.9 if (front_low and sy < 0) else 5.6
        p.box((W, 0.4, 0.4), (0, sy, top), color, "wood", solid=False)
        for k in range(9):
            h = top - 2.6
            p.box((0.18, 0.18, h), (-W / 2 + 0.7 + k * (W - 1.4) / 8, sy, 2.6 + h / 2), color, "wood", solid=False)
    for sx in (-W / 2, W / 2):
        p.box((0.4, D, 0.4), (sx, 0, 5.6), color, "wood", solid=False)
        p.box((0.3, D, 2.6), (sx, 0, 4.2), "#fff6d6", "wood", solid=False)
    return p.parts


def mobile(oid, x, y, z):
    """Baby mobile above a crib (spins slowly: background motion)."""
    p = Prop(0, 0, 0)
    p.cyl(0.06, 2.0, (0, 0, 1.0), "#ffffff", solid=False)
    p.box((4.0, 0.15, 0.15), (0, 0, 0), "#ffffff", solid=False)
    p.box((0.15, 4.0, 0.15), (0, 0, 0), "#ffffff", solid=False)
    for k, (dx, dy, c) in enumerate(((2, 0, "#ff8fab"), (-2, 0, "#ffd93d"), (0, 2, "#74c0fc"), (0, -2, "#8ce99a"))):
        p.cyl(0.03, 1.0, (dx, dy, -0.5), "#ffffff", solid=False)
        if k % 2:
            p.sphere(0.45, (dx, dy, -1.2), c, solid=False)
        else:
            p.box((0.8, 0.8, 0.8), (dx, dy, -1.2), c, solid=False, rot=(0, 0, 45))
    return obj(oid, (x, y, z), p.parts, kind="spin")


def lawn(oid, x0, y0, w, d, tile=1.5, tall="#4fbf4f", cut="#7bd65f", seed=0):
    """Mowable lawn: grid of tiles (world coords). The director fills 'cut_t' (time each tile is cut);
    the renderer shrinks the tall grass of a tile at that time and shows the light mowed stripe."""
    nx, ny = int(w / tile), int(d / tile)
    tiles = [[round(x0 + (i + 0.5) * tile, 3), round(y0 + (j + 0.5) * tile, 3)] for j in range(ny) for i in range(nx)]
    return {"id": oid, "kind": "lawn", "pivot": [0, 0, 0], "rot": [0, 0, 0], "parts": [], "tiles": tiles,
            "tile": tile, "tall": tall, "cut": cut, "cut_t": [1e9] * len(tiles), "nx": nx, "ny": ny,
            "seed": seed}


def _shade(hexc, k):
    h = hexc.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "#%02x%02x%02x" % (min(255, int(r * k)), min(255, int(g * k)), min(255, int(b * k)))
