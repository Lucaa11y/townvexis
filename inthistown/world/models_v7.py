"""V7 models for "In this town, your parents can spectate you" - reusable props.

Conventions as models_v5/v6: dynamic objects carry LOCAL parts under one pivot (front = -y), Roblox-style
bevelled boxes, cylinders and spheres.  Generic: a laptop with a hinged lid, pizza box, snacks, a big
screen with switchable text, an underground-club entrance with a buzzer door, lounge furniture
(sofa, arcade cabinet, pool table, bar, beanbag, TV wall) for any hideout / club / lounge scene.
"""
from __future__ import annotations

import math
import random

from .models_v5 import _shade, obj
from .props import Prop


# ======================================================================= laptop
def laptop(oid, x, y, z, yaw=0, color="#aab4be", screen="#7b2ff7", text=None):
    """Laptop: base object + lid object (child, hinge at the back edge, channel rx: 0 = open 105 deg,
    -105 = shut).  Front = -y (the user sits at -y).  Returns [base, lid]."""
    b = Prop(0, 0, 0)
    b.box((3.6, 2.5, 0.18), (0, 0, 0.09), color, "metal", bevel=0.06)
    b.box((3.1, 1.3, 0.04), (0, 0.25, 0.2), "#16161a", solid=False, bevel=0.0)                 # keyboard
    for r_ in range(4):
        for c_ in range(10):
            b.box((0.24, 0.22, 0.04), (-1.35 + c_ * 0.3, -0.18 + r_ * 0.28, 0.22), "#3a3a44", solid=False,
                  bevel=0.0)
    b.box((1.2, 0.7, 0.03), (0, -0.78, 0.2), "#3a3a44", solid=False, bevel=0.0)                 # touchpad
    base = obj(oid, (x, y, z), b.parts, rot=(0, 0, yaw))
    L = Prop(0, 0, 0)
    # lid geometry stands up from the hinge (local +z), tilted back by the pivot's rx
    L.box((3.6, 0.14, 2.4), (0, 0.07, 1.2), color, "metal", bevel=0.06)
    L.box((3.3, 0.05, 2.1), (0, -0.02, 1.22), screen, "emit", glow=1.4, solid=False, bevel=0.0)
    if text:
        L.text(text, 0.32, (0, -0.06, 1.25), "#ffffff", rot=(90, 0, 0), solid=False, glow=1.2)
    lid = obj(f"{oid}_lid", (0, 1.22, 0.18), L.parts, rot=(-15, 0, 0), parent=oid)
    return [base, lid]


def pizza_box(oid, x, y, z, yaw=0, slices=6):
    """Open pizza box with a pepperoni pizza (some slices missing)."""
    p = Prop(0, 0, 0)
    p.box((4.4, 4.4, 0.35), (0, 0, 0.17), "#f5f0e6", bevel=0.04)
    p.box((4.4, 0.2, 4.0), (0, 2.25, 2.0), "#f5f0e6", rot=(-20, 0, 0), bevel=0.04)             # open lid
    p.text("PIZZA", 0.55, (0, 2.1, 2.1), "#e74c3c", rot=(70, 0, 0), solid=False)
    p.cyl(1.95, 0.14, (0, 0, 0.4), "#d08a3a", seg=36)
    p.cyl(1.75, 0.16, (0, 0, 0.44), "#f6c453", seg=36)
    r = random.Random(7)
    for k in range(9):
        a, d = r.uniform(0, 2 * math.pi), r.uniform(0.3, 1.4)
        p.cyl(0.24, 0.06, (math.cos(a) * d, math.sin(a) * d, 0.55), "#c0392b", solid=False)
    if slices < 8:                                       # gap of eaten slices (cardboard shows)
        p.wedge((1.7, 1.9, 0.2), (0.8, -0.95, 0.46), "#f5f0e6", rot=(0, 0, 25), solid=False)
    return obj(oid, (x, y, z), p.parts, rot=(0, 0, yaw))


def snacks(x, y, z, seed=0):
    """Static: energy drink cans + chips bag (desk / table clutter)."""
    r = random.Random(seed)
    p = Prop(x, y)
    for k in range(3):
        c = r.choice(["#00b894", "#e84393", "#0984e3", "#fdcb6e"])
        p.cyl(0.32, 1.0, (k * 0.75 - 0.75, r.uniform(-0.3, 0.3), z + 0.5), c, "metal", solid=False)
        p.cyl(0.33, 0.1, (k * 0.75 - 0.75, 0, z + 1.02), "#c9ccd1", "metal", solid=False)
    p.box((1.3, 0.6, 1.6), (1.7, 0.2, z + 0.8), "#f39c12", rot=(0, 0, 15), solid=False, bevel=0.2)
    return p.parts


# ======================================================================= signs / screens
def screen_text(oid, x, y, z, w, h, text, sub=None, bg="#0b0b1a", color="#3dd5ff", size=1.4, yaw=0,
                start_hidden=False, frame=True):
    """Flat glowing screen (big TV / billboard / hologram panel) with a title and optional sub line.
    Several of them at one spot + vis keys = a screen that switches its content."""
    p = Prop(0, 0, 0)
    if frame:
        p.box((w + 0.8, 0.5, h + 0.8), (0, 0.3, 0), "#15151a", bevel=0.1)
    p.box((w, 0.1, h), (0, 0.0, 0), bg, "emit", glow=0.6, solid=False, bevel=0.0)
    p.box((w - 0.4, 0.06, 0.18), (0, -0.07, h / 2 - 0.4), color, "emit", glow=2.0, solid=False, bevel=0.0)
    p.box((w - 0.4, 0.06, 0.18), (0, -0.07, -h / 2 + 0.4), color, "emit", glow=2.0, solid=False, bevel=0.0)
    p.text(text, size, (0, -0.12, h * 0.1 if sub else 0), color, rot=(90, 0, 0), solid=False, glow=2.2)
    if sub:
        p.text(sub, size * 0.5, (0, -0.12, -h * 0.25), "#ffffff", rot=(90, 0, 0), solid=False, glow=1.4)
    o = obj(oid, (x, y, z), p.parts, rot=(0, 0, yaw))
    if start_hidden:
        o["start_hidden"] = True
    return o


def neon_sign(x, y, z, text, color="#ff3df2", size=1.2, yaw=0, w=None):
    """Static neon sign: dark backing board + glowing tube text + tube border."""
    w = w or len(text) * size * 0.72 + 1.6
    h = size * 1.9
    p = Prop(x, y, yaw)
    p.box((w, 0.3, h), (0, 0.2, z), "#141018", bevel=0.12)
    for sz_ in (h / 2 - 0.15, -h / 2 + 0.15):
        p.box((w - 0.4, 0.12, 0.12), (0, -0.05, z + sz_), color, "emit", glow=3.0, solid=False, bevel=0.0)
    p.text(text, size, (0, -0.1, z), color, rot=(90, 0, 0), solid=False, glow=3.2)
    return p.parts


# ======================================================================= underground club entrance
def club_entrance(oid, x, y, yaw=0, title="NO SPECTATOR ZONE", price="ENTRY: $500"):
    """Freestanding underground entrance (like a subway stair house): brick block with a steel sliding
    door (front = -y; animate the leaf's x to the right to open), neon sign over the door, price board,
    glowing stairs behind the door, rope barrier.
    Returns (static_parts, [door_leaf], door_handle_world_point, door_inside_point)."""
    p = Prop(x, y, yaw, tag="building")
    W, D, H = 14.0, 10.0, 11.0
    p.box((W, D, H), (0, 2.0, H / 2), "#7a4b3a", "brick", bevel=0.1)
    p.box((W + 0.8, D + 0.8, 0.8), (0, 2.0, H + 0.4), "#3d2b24", bevel=0.1)
    for sx in (-2.65, 2.65):                                                                  # door frame (open)
        p.box((0.6, 0.7, 8.4), (sx, -3.2, 4.2), "#1b1b22", bevel=0.05)
    p.box((5.9, 0.7, 0.6), (0, -3.2, 8.4), "#1b1b22", bevel=0.05)
    p.box((4.7, 0.06, 8.1), (0, -3.03, 4.05), "#6b2bd9", "emit", glow=1.8, solid=False, bevel=0.0)  # light inside
    for k in range(4):                                                                        # glowing steps going down
        p.box((4.4, 0.05, 0.22), (0, -3.07, 1.9 - k * 0.5), "#ff3df2", "emit", glow=2.4 - k * 0.4, solid=False,
              bevel=0.0)
    p.box((W - 1.0, 0.5, 2.8), (0, -3.3, 9.5), "#141018", bevel=0.1)
    p.text(title, 1.05, (0, -3.62, 9.6), "#ff3df2", rot=(90, 0, 0), solid=False, glow=3.4)
    p.box((4.6, 0.4, 2.6), (-4.8, -3.25, 6.0), "#141018", bevel=0.1)                       # price board
    p.text(price, 0.6, (-4.8, -3.5, 6.35), "#ffd23f", rot=(90, 0, 0), solid=False, glow=2.4)
    p.text("NO PARENTS", 0.42, (-4.8, -3.5, 5.4), "#ffffff", rot=(90, 0, 0), solid=False, glow=1.2)
    for sx in (-6.0, -3.6):                                                                    # rope barrier
        p.cyl(0.18, 3.0, (sx, -5.6, 1.5), "#f5c542", "gold")
        p.sphere(0.3, (sx, -5.6, 3.1), "#f5c542", "gold", solid=False)
    p.box((2.4, 0.18, 0.18), (-4.8, -5.6, 2.4), "#c0392b", "fabric", solid=False)
    p.cyl(0.9, 0.15, (5.4, -4.2, 4.3), "#ffd9a0", "emit", glow=1.5, solid=False, rot=(90, 0, 0))   # wall lamp
    d = Prop(0, 0, 0)
    d.box((4.6, 0.35, 7.8), (2.3, 0, 3.9), "#2d3436", "metal", bevel=0.06)
    d.box((0.6, 0.2, 0.6), (2.3, -0.25, 6.3), "#ff3b5c", "emit", glow=2.0, solid=False)       # peep slot light
    d.box((0.3, 0.3, 1.4), (4.0, -0.3, 3.9), "#c9ccd1", "metal", solid=False)
    c, s_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))

    def w(lx, ly):
        return (x + lx * c - ly * s_, y + lx * s_ + ly * c)
    leaf = obj(f"{oid}_door", (*w(-2.3, -3.4), 0.05), d.parts, rot=(0, 0, yaw), kind="door")
    hx, hy = w(1.7, -3.6)
    ix, iy = w(0.0, -1.0)
    return p.parts, [leaf], (hx, hy, 3.9), (ix, iy, 0.0)


# ======================================================================= lounge furniture (static)
def sofa(x, y, yaw=0, color="#6c5ce7", w=9.0):
    p = Prop(x, y, yaw)
    p.box((w, 3.6, 1.6), (0, 0, 1.3), _shade(color, 0.85), "fabric", bevel=0.35)
    p.box((w, 1.2, 3.0), (0, 1.3, 2.9), color, "fabric", bevel=0.4)
    for sx in (-w / 2 + 0.6, w / 2 - 0.6):
        p.box((1.2, 3.6, 2.4), (sx, 0, 2.0), color, "fabric", bevel=0.4)
    n = max(2, int(w / 3.2))
    for k in range(n):
        p.box((w / n - 0.4, 2.8, 0.6), (-w / 2 + (k + 0.5) * w / n, -0.2, 2.35), _shade(color, 1.08), "fabric",
              bevel=0.25, solid=False)
    return p.parts


def armchair(x, y, yaw=0, color="#8e2b2b"):
    return sofa(x, y, yaw, color, w=4.4)


def arcade_cabinet(x, y, yaw=0, color="#e84393", screen="#3dd5ff", title="SPACE BLAST"):
    p = Prop(x, y, yaw)
    p.box((3.2, 2.8, 7.6), (0, 0.4, 3.8), "#1b1b22", bevel=0.12)
    for sx in (-1.65, 1.65):
        p.box((0.12, 2.9, 7.7), (sx, 0.4, 3.85), color, "emit", glow=1.2, solid=False)
    p.box((2.6, 0.1, 2.0), (0, -1.0, 5.4), screen, "emit", glow=1.6, solid=False, rot=(-12, 0, 0))
    p.box((3.0, 1.4, 0.3), (0, -1.4, 3.9), "#2d3436", rot=(15, 0, 0))
    p.cyl(0.12, 0.6, (-0.6, -1.4, 4.3), "#2d3436", solid=False)
    p.sphere(0.25, (-0.6, -1.4, 4.65), "#e74c3c", solid=False)
    for k, c in enumerate(("#f1c40f", "#2ecc71", "#3498db")):
        p.cyl(0.18, 0.12, (0.3 + k * 0.45, -1.45, 4.1), c, solid=False)
    p.box((3.0, 0.4, 1.0), (0, -0.85, 7.0), color, "emit", glow=1.6, solid=False)
    p.text(title, 0.36, (0, -1.08, 7.0), "#ffffff", rot=(90, 0, 0), solid=False, glow=1.4)
    return p.parts


def pool_table(x, y, yaw=0):
    p = Prop(x, y, yaw)
    p.box((11.0, 6.0, 0.6), (0, 0, 3.0), "#1e8449", "fabric", bevel=0.05)
    for sy in (-3.15, 3.15):
        p.box((11.6, 0.6, 0.9), (0, sy, 3.2), "#6d3b1f", "wood", bevel=0.1)
    for sx in (-5.65, 5.65):
        p.box((0.6, 6.6, 0.9), (sx, 0, 3.2), "#6d3b1f", "wood", bevel=0.1)
    for sx in (-4.8, 4.8):
        for sy in (-2.3, 2.3):
            p.box((0.8, 0.8, 2.8), (sx, sy, 1.4), "#5a2f17", "wood")
    r = random.Random(3)
    for k in range(7):
        p.sphere(0.25, (r.uniform(-3.5, 3.5), r.uniform(-2, 2), 3.55),
                 ["#f1c40f", "#e74c3c", "#3498db", "#2d3436", "#9b59b6", "#e67e22", "#ffffff"][k], solid=False)
    p.cyl(0.07, 9.0, (1.0, 1.0, 3.5), "#c8a273", "wood", rot=(0, 88, 20), solid=False)
    return p.parts


def bar_counter(x, y, yaw=0, w=16.0):
    """Bar with stools, back shelf with glowing bottles, snack jars and a drink fridge. Front = -y."""
    p = Prop(x, y, yaw)
    p.box((w, 2.6, 4.2), (0, 0, 2.1), "#3d2b24", "wood", bevel=0.12)
    p.box((w + 0.6, 3.0, 0.35), (0, 0, 4.35), "#d9c5a0", "marble", solid=False)
    p.box((w, 0.15, 0.2), (0, -1.35, 3.6), "#ff3df2", "emit", glow=2.4, solid=False)
    for k in range(int(w / 3.2)):
        sx = -w / 2 + 1.6 + k * 3.2
        p.cyl(0.9, 0.35, (sx, -2.8, 3.0), "#c0392b", "fabric", solid=False)
        p.cyl(0.15, 2.8, (sx, -2.8, 1.4), "#c9ccd1", "metal", solid=False)
        p.cyl(0.7, 0.12, (sx, -2.8, 0.06), "#c9ccd1", "metal", solid=False)
    p.box((w, 1.4, 0.3), (0, 5.2, 6.0), "#3d2b24", "wood", solid=False)
    p.box((w, 1.4, 0.3), (0, 5.2, 8.6), "#3d2b24", "wood", solid=False)
    r = random.Random(11)
    for row, z in enumerate((6.15, 8.75)):
        for k in range(int(w / 1.1)):
            c = r.choice(["#00b894", "#e84393", "#0984e3", "#fdcb6e", "#e17055", "#55efc4"])
            p.cyl(0.32, r.uniform(1.0, 1.6), (-w / 2 + 0.6 + k * 1.1, 5.2, z + 0.7), c, "glass", solid=False)
    for k in range(3):
        p.cyl(0.6, 1.4, (-w / 2 + 2 + k * 1.6, 0.4, 5.2), "#f5f6fa", "glass", solid=False)
        p.sphere(0.45, (-w / 2 + 2 + k * 1.6, 0.4, 5.0), ["#f39c12", "#e74c3c", "#6c5ce7"][k], solid=False)
    p.box((3.4, 2.6, 7.0), (w / 2 + 2.4, 4.4, 3.5), "#dfe6e9", "metal", bevel=0.15)
    p.box((2.8, 0.1, 5.6), (w / 2 + 2.4, 3.05, 3.9), "#9fd8ff", "emit", glow=0.8, solid=False)
    return p.parts


def beanbag(x, y, color="#ff7675", s=1.0):
    p = Prop(x, y)
    p.sphere(1.9 * s, (0, 0, 1.0 * s), color, "fabric", solid=False)
    p.sphere(1.4 * s, (0, 0.8 * s, 2.0 * s), _shade(color, 0.92), "fabric", solid=False)
    return p.parts


def coffee_table(x, y, yaw=0, w=6.0, d=3.4, clutter=True):
    p = Prop(x, y, yaw)
    p.box((w, d, 0.4), (0, 0, 2.0), "#3d2b24", "wood", bevel=0.1)
    for sx in (-w / 2 + 0.5, w / 2 - 0.5):
        for sy in (-d / 2 + 0.5, d / 2 - 0.5):
            p.box((0.4, 0.4, 1.8), (sx, sy, 0.9), "#2d1f1a", "wood")
    if clutter:
        p.cyl(1.2, 0.5, (-1.5, 0, 2.45), "#f5f6fa", solid=False)
        for k in range(6):
            p.sphere(0.32, (-1.5 + math.cos(k) * 0.6, math.sin(k) * 0.6, 2.8), "#e0a458", solid=False)   # donuts
        p.box((2.0, 0.9, 0.12), (1.2, 0.3, 2.26), "#2d3436", solid=False)                              # controller
        p.cyl(0.3, 0.9, (2.2, -0.8, 2.65), "#e84393", "metal", solid=False)
    return p.parts


def tv_wall(x, y, z, w=12.0, h=7.0, yaw=0, color="#3dd5ff", text="GG"):
    """Wall TV with a game on it (static)."""
    p = Prop(x, y, yaw)
    p.box((w + 0.6, 0.5, h + 0.6), (0, 0.2, z), "#111114", bevel=0.08)
    p.box((w, 0.1, h), (0, -0.05, z), "#152238", "emit", glow=0.9, solid=False)
    r = random.Random(5)
    for k in range(6):                                          # game scene: blocks + sky gradient bands
        p.box((r.uniform(1, 3), 0.06, r.uniform(1, 3)), (r.uniform(-w / 2 + 1.5, w / 2 - 1.5), -0.1,
                                                          z - h / 2 + r.uniform(1, 3)),
              r.choice(["#2ecc71", "#e67e22", "#9b59b6", "#f1c40f"]), "emit", glow=1.4, solid=False, bevel=0.0)
    p.box((w, 0.06, 1.2), (0, -0.08, z + h / 2 - 0.6), color, "emit", glow=1.4, solid=False, bevel=0.0)
    p.text(text, 0.7, (0, -0.15, z + h / 2 - 0.6), "#ffffff", rot=(90, 0, 0), solid=False, glow=1.5)
    return p.parts


def exit_door(x, y, yaw=0):
    """Static double door with a green EXIT sign (front = -y)."""
    p = Prop(x, y, yaw)
    p.box((7.2, 0.6, 8.8), (0, 0, 4.4), "#2d3436", bevel=0.06)
    for sx in (-1.75, 1.75):
        p.box((3.3, 0.4, 8.2), (sx, -0.2, 4.1), "#7f8c8d", "metal", bevel=0.05)
        p.box((2.4, 0.3, 0.3), (sx, -0.5, 4.2), "#c9ccd1", "metal", solid=False)
    p.box((3.6, 0.4, 1.3), (0, -0.25, 9.6), "#0b3d2e", bevel=0.1)
    p.text("EXIT", 0.8, (0, -0.5, 9.6), "#34ff8a", rot=(90, 0, 0), solid=False, glow=3.0)
    return p.parts
