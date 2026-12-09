"""V6 models for "In this town, people can upgrade their parents" - reusable dynamic props.

Same conventions as models_v5: dynamic objects with LOCAL parts under one pivot (front = -y), built
from bevelled boxes, cylinders, spheres and wedges in the Roblox style.  Everything here is generic
(dinners, gifts, a gaming setup, book towers, a study corner, a wall clock with moving hands ...) so
later stories can reuse it.
"""
from __future__ import annotations

import math
import random

from . import props as P
from .models_v5 import _shade, crib, obj
from .props import Prop

BOOK_COLORS = ["#c0392b", "#2980b9", "#27ae60", "#f1c40f", "#8e44ad", "#e67e22", "#16a085", "#d35400",
               "#2c3e50", "#e84393"]


# ======================================================================= food (kitchen)
def dinner_plain(oid, x, y, z):
    """A sad everyday dinner: white plate, grey mash, three peas, a glass of water."""
    p = Prop(0, 0, 0)
    p.cyl(1.6, 0.15, (0, 0, 0.08), "#f5f6fa", solid=False)
    p.sphere(0.9, (0.1, 0.1, 0.35), "#b9b4a8", "plastic", solid=False)
    for k in range(3):
        p.sphere(0.18, (-0.8 + k * 0.3, -0.7, 0.3), "#7bc96f", solid=False)
    p.cyl(0.45, 1.3, (2.2, 0.6, 0.65), "#dff6ff", "glass", solid=False)
    p.box((0.15, 1.8, 0.08), (-2.0, 0, 0.1), "#c9ccd1", "metal", solid=False)
    return obj(oid, (x, y, z), p.parts)


def dinner_luxury(oid, x, y, z):
    """Five-star menu: gold charger plate, steak with garnish, lobster, a three-tier cake, candles,
    a gold-rimmed glass of juice.  Pivot = table top centre."""
    p = Prop(0, 0, 0)
    p.cyl(2.4, 0.12, (0, 0, 0.06), "#f5c542", "gold", solid=False)
    p.cyl(1.9, 0.16, (0, 0, 0.16), "#ffffff", "marble", solid=False)
    p.box((1.6, 1.1, 0.5), (-0.4, 0.1, 0.5), "#7b3f1d", "plastic", solid=False, bevel=0.25)   # steak
    for k in range(4):
        p.box((0.08, 1.0, 0.05), (-0.95 + k * 0.32, 0.1, 0.77), "#4a230f", solid=False)        # grill marks
    p.sphere(0.35, (0.75, -0.5, 0.45), "#ff7f50", solid=False)                                  # lobster tail
    p.sphere(0.3, (1.05, -0.15, 0.42), "#ff7f50", solid=False)
    p.sphere(0.25, (1.25, 0.2, 0.4), "#ff6b3d", solid=False)
    p.box((0.9, 0.12, 0.12), (1.1, -0.9, 0.38), "#ff6b3d", solid=False, rot=(0, 0, 30))
    for k in range(3):
        p.sphere(0.16, (0.3 + k * 0.28, 0.85, 0.42), "#2f9e44", solid=False)                    # herbs
    p.sphere(0.2, (-1.2, -0.8, 0.4), "#e74c3c", solid=False)                                    # tomato
    # three-tier cake to the side
    for k, (r_, c) in enumerate(((1.0, "#fff3e0"), (0.75, "#ffd6e0"), (0.5, "#fff3e0"))):
        p.cyl(r_, 0.55, (3.4, 0.6, 0.3 + k * 0.55), c, "plastic", solid=False)
    p.sphere(0.2, (3.4, 0.6, 1.95), "#e74c3c", solid=False)
    # candles + gold cutlery + glass
    for cx in (-3.2, 3.6):
        p.cyl(0.18, 1.6, (cx, -1.4, 0.8), "#fffaf0", solid=False)
        p.sphere(0.16, (cx, -1.4, 1.75), "#ffcf70", "emit", glow=3.0, solid=False)
    for sx in (-2.6, 2.6):
        p.box((0.14, 1.9, 0.08), (sx, 0, 0.1), "#f5c542", "gold", solid=False)
    p.cyl(0.42, 1.4, (2.3, -1.6, 0.7), "#ffa94d", "glass", solid=False)
    p.cyl(0.45, 0.1, (2.3, -1.6, 1.42), "#f5c542", "gold", solid=False)
    return obj(oid, (x, y, z), p.parts)


def cloche(oid, x, y, z):
    """Silver dome that lifts off the five-star plate."""
    p = Prop(0, 0, 0)
    p.sphere(2.2, (0, 0, 0.0), "#dfe6e9", "metal", solid=False)
    p.cyl(2.3, 0.15, (0, 0, 0.05), "#c9ccd1", "metal", solid=False)
    p.sphere(0.32, (0, 0, 2.3), "#c9ccd1", "metal", solid=False)
    return obj(oid, (x, y, z), p.parts)


def frying_pan(oid, x, y, z, yaw=0):
    """Pan with a long handle (pivot = pan centre at the bottom)."""
    p = Prop(0, 0, 0)
    p.cyl(1.3, 0.25, (0, 0, 0.12), "#2d3436", "metal", solid=False)
    p.cyl(1.35, 0.45, (0, 0, 0.3), "#3d4447", "metal", solid=False)
    p.box((0.35, 2.6, 0.25), (0, 2.5, 0.45), "#1e1e1e", solid=False, rot=(-8, 0, 0))
    return obj(oid, (x, y, z), p.parts, rot=(0, 0, yaw))


def pan_food(oid, parent, kind="steak"):
    """Food in the pan (child of the pan, flips with its own channels)."""
    p = Prop(0, 0, 0)
    if kind == "steak":
        p.box((1.3, 0.9, 0.35), (0, 0, 0), "#8b4a2b", solid=False, bevel=0.15)
    else:
        p.cyl(0.9, 0.25, (0, 0, 0), "#e0a458", solid=False)
    return obj(oid, (0, 0, 0.75), p.parts, parent=parent)


def chef_hat(oid, x, y, z):
    p = Prop(0, 0, 0)
    p.cyl(0.95, 0.9, (0, 0, 0.45), "#ffffff", "fabric", solid=False)
    for k in range(5):
        a = k / 5 * 2 * math.pi
        p.sphere(0.65, (math.cos(a) * 0.55, math.sin(a) * 0.55, 1.35), "#ffffff", "fabric", solid=False)
    p.sphere(0.8, (0, 0, 1.55), "#ffffff", "fabric", solid=False)
    return obj(oid, (x, y, z), p.parts)


# ======================================================================= rewards (income)
def gift_box(oid, x, y, z=0.0, s=1.0, color="#e74c3c", ribbon="#ffd23f", yaw=0):
    p = Prop(0, 0, 0)
    p.box((2.4 * s, 2.4 * s, 2.0 * s), (0, 0, 1.0 * s), color, bevel=0.12 * s)
    p.box((2.5 * s, 0.4 * s, 2.06 * s), (0, 0, 1.0 * s), ribbon, solid=False)
    p.box((0.4 * s, 2.5 * s, 2.06 * s), (0, 0, 1.0 * s), ribbon, solid=False)
    p.box((2.6 * s, 2.6 * s, 0.45 * s), (0, 0, 2.15 * s), _shade(color, 1.12), bevel=0.1 * s)
    for sgn in (-1, 1):
        p.sphere(0.45 * s, (sgn * 0.45 * s, 0, 2.65 * s), ribbon, solid=False)
    return obj(oid, (x, y, z), p.parts, rot=(0, 0, yaw))


def gaming_setup(oid, x, y, yaw=0, rgb=("#3dd5ff", "#b14bff", "#ff3df2")):
    """Gaming desk: two glowing monitors, RGB light strip, PC tower with fans, keyboard, headset stand.
    Front = -y (the player sits at -y)."""
    p = Prop(0, 0, 0)
    p.box((9.0, 3.6, 0.4), (0, 0, 3.5), "#1e1e24", bevel=0.1)
    for sx in (-4.1, 4.1):
        p.box((0.5, 3.2, 3.3), (sx, 0, 1.65), "#1e1e24")
    p.box((9.0, 0.15, 0.15), (0, -1.85, 3.3), rgb[0], "emit", glow=3.0, solid=False)       # RGB strip
    for k, sx in enumerate((-2.2, 2.2)):
        p.box((3.8, 0.3, 2.3), (sx, 0.9, 5.7), "#111114", bevel=0.08)
        p.box((3.5, 0.05, 2.0), (sx, 0.73, 5.7), rgb[k], "emit", glow=1.8, solid=False)
        p.box((0.4, 0.4, 1.0), (sx, 1.1, 4.2), "#111114")
    p.box((3.4, 1.0, 0.15), (0, -0.7, 3.78), "#2a2a30", solid=False)
    p.box((3.2, 0.9, 0.05), (0, -0.7, 3.88), rgb[1], "emit", glow=1.5, solid=False)          # glowing keys
    p.box((1.8, 3.2, 4.0), (5.8, 0.2, 2.0), "#15151a", bevel=0.1)                            # PC tower
    for k in range(3):
        p.cyl(0.55, 0.06, (4.88, -0.6 + k * 0.0, 1.0 + k * 1.2), rgb[k % 3], "emit", glow=2.5,
              rot=(0, 90, 0), solid=False)
    p.cyl(0.08, 1.6, (-3.6, 0.8, 4.5), "#2d3436", "metal", solid=False)                     # headset stand
    p.box((1.1, 0.3, 0.9), (-3.6, 0.8, 5.4), "#ff3df2", "emit", glow=1.0, solid=False)
    return obj(oid, (x, y, 0), p.parts, rot=(0, 0, yaw))


def gaming_chair(oid, x, y, yaw=0, color="#b14bff"):
    p = Prop(0, 0, 0)
    p.box((3.0, 3.0, 0.6), (0, 0, 2.5), "#1e1e24", "fabric", bevel=0.25)
    p.box((3.0, 0.7, 4.6), (0, 1.4, 4.9), "#1e1e24", "fabric", bevel=0.3)
    p.box((1.4, 0.75, 4.2), (0, 1.38, 5.0), color, "fabric", solid=False)
    p.box((2.0, 0.8, 0.9), (0, 1.3, 7.4), color, "fabric", solid=False)
    p.cyl(0.25, 1.8, (0, 0, 1.2), "#636e72", "metal", solid=False)
    for k in range(5):
        a = k / 5 * 2 * math.pi
        p.box((1.6, 0.3, 0.25), (math.cos(a) * 0.8, math.sin(a) * 0.8, 0.3), "#2d3436", solid=False,
              rot=(0, 0, math.degrees(a)))
    return obj(oid, (x, y, 0), p.parts, rot=(0, 0, yaw))


def game_shelf(oid, x, y, yaw=0, seed=3):
    """Shelf full of game cases and a console (the games the strict dad deletes)."""
    r = random.Random(seed)
    p = Prop(0, 0, 0)
    p.box((7.0, 2.0, 8.0), (0, 0.4, 4.0), "#2d3436", bevel=0.12)
    for row in range(3):
        z = 1.0 + row * 2.4
        bx = -3.1
        while bx < 2.9:
            w = r.uniform(0.35, 0.5)
            p.box((w, 1.5, 1.8), (bx + w / 2, -0.25, z + 0.9), r.choice(["#e74c3c", "#3498db", "#2ecc71", "#9b59b6",
                                                                          "#f1c40f", "#ff3df2", "#1abc9c"]),
                  solid=False)
            bx += w + 0.06
    p.box((3.0, 1.6, 0.6), (0, -0.2, 8.3), "#f5f6fa", bevel=0.15)                         # console on top
    p.box((2.4, 0.05, 0.12), (0, -1.02, 8.3), "#3dd5ff", "emit", glow=2.5, solid=False)
    return obj(oid, (x, y, 0), p.parts, rot=(0, 0, yaw))


def cash_stack(oid, x, y, z=0.0, n=6, yaw=0):
    p = Prop(0, 0, 0)
    for k in range(n):
        p.box((2.2, 1.1, 0.35), (0, 0, 0.18 + k * 0.36), "#2ecc71", bevel=0.05)
        p.box((2.24, 0.3, 0.37), (0, 0, 0.18 + k * 0.36), "#f5f6fa", solid=False)
    return obj(oid, (x, y, z), p.parts, rot=(0, 0, yaw))


# ======================================================================= study room (strict dad)
def book_stack(oid, x, y, height=12.0, seed=0, yaw=0):
    """Tower of books; pivot on the floor (animate sz from ~0 to 1 to let it grow)."""
    r = random.Random(seed)
    p = Prop(0, 0, 0)
    z = 0.0
    while z < height:
        h = r.uniform(0.45, 0.8)
        w, d = r.uniform(2.6, 3.4), r.uniform(1.9, 2.4)
        p.box((w, d, h), (r.uniform(-0.25, 0.25), r.uniform(-0.2, 0.2), z + h / 2), r.choice(BOOK_COLORS),
              bevel=0.05, rot=(0, 0, r.uniform(-12, 12)))
        p.box((w - 0.1, d + 0.04, h * 0.6), (0, 0, z + h / 2), "#fbf7ee", solid=False, rot=(0, 0, 0))
        z += h
    return obj(oid, (x, y, 0), p.parts, rot=(0, 0, yaw))


def study_desk(oid, x, y, yaw=0):
    """School desk + chair (V5 classroom dimensions: desk top 3.6, seat 2.3), with an open book."""
    d = Prop(0, 0, 0)
    d.box((6.2, 3.6, 0.4), (0, -1.2, 3.6), "#e0b07a", "wood")
    for sx in (-2.8, 2.8):
        d.box((0.3, 3.2, 3.4), (sx, -1.2, 1.7), "#2d3436", "metal")
    d.box((2.0, 1.4, 0.12), (-0.9, -1.4, 3.86), "#fbf7ee", solid=False, rot=(0, -6, 0))     # open book
    d.box((2.0, 1.4, 0.12), (0.9, -1.4, 3.86), "#fbf7ee", solid=False, rot=(0, 6, 0))
    d.box((3.4, 3.0, 0.3), (0, 2.0, 2.3), "#2d6cdf", "plastic")                               # chair seat
    d.box((3.4, 0.3, 2.8), (0, 3.4, 3.8), "#2d6cdf", "plastic")
    for sx in (-1.4, 1.4):
        d.box((0.25, 0.25, 2.2), (sx, 2.0, 1.1), "#2d3436", "metal")
    return obj(oid, (x, y, 0), d.parts, rot=(0, 0, yaw))


def chalkboard_obj(oid, x, y, z, text="STUDY 24/7", w=16.0, sub=None):
    p = Prop(0, 0, 0)
    p.box((w + 0.8, 0.4, 7.0), (0, 0, 0), "#7a5230", "wood")
    p.box((w, 0.45, 6.2), (0, -0.05, 0), "#2e6b4f", "plastic", solid=False)
    p.box((w - 1.0, 1.0, 0.3), (0, -0.6, -3.3), "#7a5230", "wood", solid=False)
    p.text(text, 1.3, (0, -0.35, 1.2), "#ffffff", rot=(90, 0, 0), solid=False, glow=0.8)
    if sub:
        p.text(sub, 0.75, (0, -0.35, -0.9), "#ffd23f", rot=(90, 0, 0), solid=False, glow=0.8)
    return obj(oid, (x, y, z), p.parts)


def wall_clock(oid, x, y, z, r_=2.2):
    """Wall clock facing -y; hands are child objects f"{oid}_h" / f"{oid}_m" (spin with 'ry')."""
    p = Prop(0, 0, 0)
    p.cyl(r_, 0.4, (0, 0, 0), "#2d3436", rot=(90, 0, 0))
    p.cyl(r_ - 0.25, 0.45, (0, -0.03, 0), "#ffffff", rot=(90, 0, 0), solid=False)
    for k in range(12):
        a = k / 12 * 2 * math.pi
        p.box((0.16, 0.1, 0.45 if k % 3 else 0.7), (math.sin(a) * (r_ - 0.6), -0.28, math.cos(a) * (r_ - 0.6)),
              "#2d3436", solid=False, rot=(0, math.degrees(a), 0))
    hh, mm = Prop(0, 0, 0), Prop(0, 0, 0)
    hh.box((0.22, 0.08, 1.1), (0, 0, 0.5), "#2d3436", solid=False)
    mm.box((0.14, 0.08, 1.6), (0, 0, 0.75), "#e74c3c", solid=False)
    return [obj(oid, (x, y, z), p.parts),
            obj(f"{oid}_h", (0, -0.32, 0), hh.parts, parent=oid),
            obj(f"{oid}_m", (0, -0.36, 0), mm.parts, parent=oid)]


def poster(oid, x, y, z, text, color="#6c5ce7", w=4.6, h=6.0, text_color="#ffffff", size=0.8):
    p = Prop(0, 0, 0)
    p.box((w, 0.2, h), (0, 0, 0), color, solid=False)
    p.box((w - 0.4, 0.22, h - 0.4), (0, -0.02, 0), _shade(color, 0.8), solid=False)
    p.text(text, size, (0, -0.2, 0), text_color, rot=(90, 0, 0), solid=False, glow=0.8)
    return obj(oid, (x, y, z), p.parts)


def bed_obj(oid, x, y, yaw=0, blanket="#3b6fd8"):
    """V5-size kid bed (mattress top ~3.2) as a dynamic object."""
    p = Prop(0, 0, 0)
    p.box((7.0, 11.0, 1.6), (0, 0, 1.0), "#7a5230", "wood", bevel=0.15)
    p.box((6.6, 10.4, 1.0), (0, 0, 2.3), "#f2f2f2", "fabric", bevel=0.2)
    p.box((6.8, 7.0, 0.45), (0, -1.6, 2.95), blanket, "fabric", bevel=0.15)
    p.box((5.0, 2.0, 0.8), (0, 4.0, 3.1), "#ffffff", "fabric", bevel=0.3)
    p.box((7.4, 0.7, 5.0), (0, 5.4, 2.5), "#7a5230", "wood", bevel=0.15)
    return obj(oid, (x, y, 0), p.parts, rot=(0, 0, yaw))


def crib_obj(oid, x, y, yaw=0, blanket="#ffd6a5"):
    return obj(oid, (x, y, 0), crib(0, 0, 0, blanket=blanket), rot=(0, 0, yaw))


def high_chair(oid, x, y, yaw=0, color="#ffffff"):
    """Baby high chair (seat at z ~4.4, tray in front, -y)."""
    p = Prop(0, 0, 0)
    for sx in (-1.3, 1.3):
        for sy in (-1.2, 1.2):
            p.box((0.3, 0.3, 4.2), (sx * (1.0 + 0.15), sy * 1.05, 2.1), color, "plastic")
    p.box((3.0, 3.0, 0.4), (0, 0, 4.2), "#7fd3ff", bevel=0.15)
    p.box((3.0, 0.4, 3.0), (0, 1.4, 5.8), color, bevel=0.15)
    p.box((3.6, 2.0, 0.3), (0, -1.9, 5.3), color, bevel=0.12)                              # tray
    p.cyl(0.4, 0.5, (0.8, -1.9, 5.7), "#ffd23f", solid=False)                               # cup
    return obj(oid, (x, y, 0), p.parts, rot=(0, 0, yaw))
