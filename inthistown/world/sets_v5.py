"""V5 sets: large, coherent, decorated environments for directed productions.

A set is a dict ``{name, origin, parts, objects, lights, worlds, marks}``:
* parts   - static primitives (world coordinates)
* objects - dynamic objects (models_v5.obj) animated by the director (world state)
* lights  - lamps that belong to the set (shown only while the set is on screen)
* worlds  - named lighting moods for this set (sky, sun, strength), e.g. day / golden / night
* marks   - named points of interest [x, y, z] (and yaw where it matters)

Sets live far apart in one Blender scene (town at x=0, home at 1000, school at 1400, hospital at
1800), so one render worker can show any of them; only the camera decides what is visible.
"""
from __future__ import annotations

import math
import random

import numpy as np

from . import citygen as C
from . import models_v5 as M
from .props import Prop

# ----------------------------------------------------------------------- lighting moods
WORLDS = {
    # bright saturated day: deep blue zenith, light horizon, warm sun with crisp shadows
    "day": {"type": "sky", "top": "#2f8cff", "horizon": "#bfe6ff", "strength": 1.05,
            "sun": {"dir": [-52, 0, 32], "energy": 4.6, "color": "#fff0d4"}},
    # low warm sun, orange sky (luxury / reward moments)
    "golden": {"type": "sky", "top": "#ff9f5a", "horizon": "#ffe2a8", "strength": 1.0,
               "sun": {"dir": [-76, 0, -58], "energy": 4.2, "color": "#ffb45c"}},
    # night with moonlight (season reset)
    "night": {"type": "sky", "top": "#070b26", "horizon": "#25285a", "strength": 0.32,
              "sun": {"dir": [-58, 0, -25], "energy": 0.55, "color": "#a9b8ff"}},
    # interiors: bright room tone + window light from the sun
    "kitchen": {"type": "flat", "top": "#fff4e2", "horizon": "#fff4e2", "strength": 0.38,
                "sun": {"dir": [-55, 0, 145], "energy": 2.4, "color": "#fff0d0"}},
    "classroom": {"type": "flat", "top": "#eef6ff", "horizon": "#eef6ff", "strength": 0.42,
                  "sun": {"dir": [-50, 0, -60], "energy": 2.2, "color": "#fff3dc"}},
    "bedroom": {"type": "flat", "top": "#f3f0ff", "horizon": "#f3f0ff", "strength": 0.40,
                "sun": {"dir": [-50, 0, -70], "energy": 2.2, "color": "#fff3dc"}},
    "hospital": {"type": "flat", "top": "#f2fbff", "horizon": "#f2fbff", "strength": 0.32,
                 "sun": {"dir": [-48, 0, 150], "energy": 2.0, "color": "#ffffff"}},
    # V7: bedroom at night (moonlight through the window, the room lives from monitor / lamp glow)
    "bedroom_night": {"type": "flat", "top": "#2a3470", "horizon": "#2a3470", "strength": 0.3,
                      "sun": {"dir": [-50, 0, -70], "energy": 0.6, "color": "#9fb4ff"}},
    # V7: readable night town (blue night sky, moon light, warm street lamps from the set's lights)
    "night_city": {"type": "sky", "top": "#0a1238", "horizon": "#3b4590", "strength": 0.6,
                   "sun": {"dir": [-58, 0, -25], "energy": 1.1, "color": "#aab9ff"}},
    # V7: underground lounge (no daylight; warm + neon set lights)
    "bunker": {"type": "flat", "top": "#5a4870", "horizon": "#5a4870", "strength": 0.55,
               "sun": {"dir": [-60, 0, 30], "energy": 0.35, "color": "#ffd9b0"}},
}


def _area(x, y, z, size, energy, color="#fff1db"):
    return {"kind": "area", "p": [x, y, z], "size": size, "energy": energy, "color": color}


def _point(x, y, z, energy, color="#ffd9a0", radius=0.5):
    return {"kind": "point", "p": [x, y, z], "energy": energy, "color": color, "radius": radius}


def _room(ox, oy, w, d, h, floor="#c8a273", floor_m="wood", wall="#f3efe6", wall_m="plastic",
          trim="#ffffff", open_front=True, ceiling=True):
    p = Prop(ox, oy, tag="room")
    p.box((w + 2, d + 2, 1), (0, 0, -0.5), floor, floor_m, solid=False, tag="floor")
    p.box((w + 2, 1, h), (0, d / 2 + 0.5, h / 2), wall, wall_m, tag="wall")
    p.box((1, d + 2, h), (-w / 2 - 0.5, 0, h / 2), wall, wall_m, tag="wall")
    p.box((1, d + 2, h), (w / 2 + 0.5, 0, h / 2), wall, wall_m, tag="wall")
    if not open_front:
        p.box((w + 2, 1, h), (0, -d / 2 - 0.5, h / 2), wall, wall_m, tag="wall")
    p.box((w, 0.4, 0.9), (0, d / 2 - 0.1, 0.45), trim, solid=False)
    p.box((0.4, d, 0.9), (-w / 2 + 0.1, 0, 0.45), trim, solid=False)
    p.box((0.4, d, 0.9), (w / 2 - 0.1, 0, 0.45), trim, solid=False)
    p.box((w, 0.4, 0.5), (0, d / 2 - 0.1, h - 0.3), trim, solid=False)      # crown moulding
    if ceiling:
        p.box((w + 2, d + 2, 0.6), (0, 0, h + 0.3), "#fbfbfb", solid=False, tag="ceiling")
    return p.parts


# ======================================================================= TOWN
CROSSING = -60.0                         # zebra crossing on the main road (hook: hero walks over it)
# camera fly zones (orbit around the LV-50 car, pull-back of the mansion reveal): no buildings, poles or trees
CAMERA_CLEAR = [(98.0, -14.0, 134.0, 30.0), (136.0, -64.0, 164.0, 14.0)]
TOWN_LOTS = [-20, 15, 50, 85]            # x centre of the house lots north of the main road
MANSION = (155.0, 68.0)                  # pivot of the mansion object (reward of level 100); gate at y=15


def _in_clear(x, y, m=2.0):
    return any(a0 - m <= x <= a1 + m and b0 - m <= y <= b1 + m for (a0, b0, a1, b1) in CAMERA_CLEAR)


BILLBOARDS_BP = (("BATTLE PASS", "SEASON 1  -  LEVEL UP EVERYTHING"), ("PREMIUM PASS", "UNLOCK RICH PARENTS TODAY"),
                 ("DOUBLE XP", "MOW LAWNS - EARN XP"))


def town(seed=3, billboards=BILLBOARDS_BP):
    """billboards: three (title, line2) texts of the theme billboards (story theme, V6).
Dense town (STYLE_GUIDE "Dichte Stadt"): main road with buildings on both sides, a back street
    north and south, plaza, mowable house lots, the empty LV-100 lot (story), skyline rows behind.
    Story areas are registered in a CityPlan first; every other plot is filled by citygen."""
    r = random.Random(seed)
    parts, objects = [], []
    X0, X1 = -250.0, 390.0
    parts += C.urban_ground(70, 0, 1100, 800)
    plan = C.CityPlan(seed)
    # ---- street grid: main road (y=0) + back streets (y=90 north, y=-56 south)
    parts += M.road(70, 0, X1 - X0, 16, 0, crossing_at=CROSSING)
    parts += M.sidewalk(70, 11, X1 - X0, 6)
    parts += M.sidewalk(70, -11, X1 - X0, 6, yaw=180)
    for yb in (90.0, -56.0):
        parts += M.road(70, yb, X1 - X0, 12, 0)
        parts += M.sidewalk(70, yb + 8.5, X1 - X0, 5)
        parts += M.sidewalk(70, yb - 8.5, X1 - X0, 5, yaw=180)
        plan.occupy(X0, yb - 11, X1, yb + 11, "street")
        for k in range(int((X1 - X0) / 36)):
            parts += M.streetlight(X0 + 10 + k * 36, yb + 7.5, 180)
    plan.occupy(X0, -14, X1, 14, "street")
    for k in range(int((X1 - X0) / 30)):
        x = X0 + 10 + k * 30
        if abs(x - CROSSING) > 6 and not _in_clear(x, 9.5):   # zebra crossing (hook mark) free of poles
            parts += M.streetlight(x, 9.5, 180)
        if not _in_clear(x + 15, -9.5):
            parts += M.streetlight(x + 15, -9.5, 0)
    # ---- plaza with shops (hook establishing shot)
    pz = Prop(-80, 36, tag="plaza")
    pz.box((60, 44, 0.4), (0, 0, 0.2), "#e5d3b3", "tile", solid=False)
    parts += pz.parts
    plan.occupy(-111, 14, -49, 74, "plaza")
    parts += M.fountain(-80, 34)
    parts += M.shop(-102, 66, 0, "GAME SHOP", "#6c5ce7", ("#ffffff", "#a29bfe"), sign="#2d3436")
    parts += M.shop(-80, 66, 0, "CAFE", "#ffeaa7", ("#ffffff", "#e17055"), sign="#6d4c41")
    parts += M.shop(-58, 66, 0, "PIZZA", "#ff7675", ("#ffffff", "#27ae60"), sign="#2d3436")
    for (bx, by, yaw) in ((-96, 26, 0), (-64, 26, 0), (-80, 48, 180)):
        parts += M.bench(bx, by, yaw)
    for (tx, ty) in ((-106, 18), (-54, 18), (-106, 50), (-54, 50)):
        parts += M.tree(tx, ty, 0.95, seed + int(tx))
    parts += M.flower_bed(-88, 20, 0, 8, seed) + M.flower_bed(-72, 20, 0, 8, seed + 1)
    parts += M.trash_can(-60, 22) + M.hydrant(-46, 15)
    # ---- story areas (registered before the city is filled around them)
    plan.occupy(-36, 14, 100, 57, "house_lots")           # 4 houses with mowable front lawns
    plan.occupy(118, 13, 193, 88, "mansion_lot")           # empty lot until level 100
    plan.keep_clear(100, 14, 118, 30)                      # car orbit camera / boy's walk (S7)
    for rc in CAMERA_CLEAR:
        plan.keep_clear(*rc)
    plan.low_zone(-62, -96, -12, -14)                      # hook camera descends over this block (S1)
    # billboards (theme) on corners
    (b1, l1), (b2, l2), (b3, l3) = billboards
    parts += M.billboard(-118, 18, 30, b1, l1, "#6c5ce7", h=10)
    parts += M.billboard(-44, 72, -15, b2, l2, "#e17055", h=16)
    parts += M.billboard(108, 40, -20, b3, l3, "#00b894", h=12)
    plan.occupy(-128, 12, -108, 24, "billboard")
    plan.occupy(-54, 66, -34, 78, "billboard")
    plan.occupy(98, 34, 118, 46, "billboard")
    # ---- dense city around them: both sides of every street, then packed blocks, then skyline
    plan.street_front(X0, X1, 14.0, +1, kinds=["shop", "shop", "apartment", "house"])           # main road N
    plan.street_front(X0, X1, -14.0, -1, kinds=["house", "house", "shop", "apartment"], setback=6.0)  # main S
    plan.street_front(X0, X1, 79.0, -1, kinds=["house", "apartment", "shop"])                   # back N, south side
    plan.street_front(X0, X1, 101.0, +1, kinds=["shop", "apartment", "apartment"])              # back N, north side
    plan.street_front(X0, X1, -45.0, +1, kinds=["house", "house", "apartment"])                 # back S, north side
    plan.street_front(X0, X1, -67.0, -1, kinds=["apartment", "shop", "house"])                  # back S, south side
    plan.fill(X0, 14, X1, 79, yaw=0, cell=(24, 20))
    plan.fill(X0, -45, X1, -14, yaw=180, cell=(24, 18))
    plan.fill(X0, 101, X1, 140, yaw=0, cell=(26, 20), kinds=["apartment"])
    plan.fill(X0, -110, X1, -67, yaw=180, cell=(26, 20), kinds=["apartment", "house"])
    plan.skyline(X0 - 20, X1 + 20, 152, 0, rows=3, floors=(6, 11))
    plan.skyline(X0 - 20, X1 + 20, -124, 180, rows=2, floors=(6, 10))
    parts += plan.parts
    # parked cars along the back streets (the main road keeps its traffic lanes free)
    for yb in (90.0, -56.0):
        for k, x in enumerate(np.arange(X0 + 20, X1 - 20, 29)):
            if r.random() < 0.6:
                parts += M.parked_car(float(x) + r.uniform(-3, 3), yb + (3.6 if k % 2 else -3.6), 90 if k % 2 else -90,
                                      r.choice(["#e74c3c", "#f1c40f", "#ecf0f1", "#00b894", "#3498db", "#9b59b6"]))
    # street trees along the south sidewalk
    for k in range(int((X1 - X0) / 17)):
        x = X0 + 6 + k * 17
        if -64 < x < -56 or _in_clear(x, -15.2):
            continue
        parts += M.tree(x, -15.2, 0.62, seed + 900 + k, "round" if k % 3 else "tall")
    # ---- houses with front lawns (north side); mowable lawn left of each path
    lawns = []
    for i, cx in enumerate(TOWN_LOTS):
        parts += C.yard(cx, 35.5, 32, 41)                                              # lot = front + back yard
        parts += M.house(cx, 47, 0, style=i, seed=seed + i, w=22, d=16, floors=2, garage=(i % 2 == 0))
        g = Prop(cx, 0, tag="lot")
        g.box((3.0, 24, 0.3), (0, 26, 0.15), "#d0d3d6", "concrete", solid=False)      # path to the door
        g.box((0.5, 18, 0.45), (-15.5, 25, 0.22), "#8d6e63", "wood", solid=False)      # lawn edging
        parts += g.parts
        parts += M.fence(cx - 9, 14.6, 0, 12, "#ffffff", 2.4) + M.fence(cx + 9, 14.6, 0, 12, "#ffffff", 2.4)
        parts += M.mailbox(cx + 4.5, 15.6, 0, r.choice(["#2d6cdf", "#e74c3c", "#2d3436"]))
        parts += M.bush(cx - 8, 37.6, 0.9, seed + i, "#ff8fab") + M.bush(cx + 8, 37.6, 0.9, seed + i + 9)
        parts += M.flower_bed(cx + 8.5, 22, 90, 8, seed + i)
        lawns.append(M.lawn(f"lawn{i}", cx - 15, 16.5, 13.5, 19.5, 1.5, seed=i))
        parts.append({"t": "box", "s": [13.5, 19.5, 0.3], "p": [cx - 8.25, 26.25, 0.15], "c": "#5aa83f",
                      "m": "grass", "solid": False, "tag": "lawn_base"})
        parts += M.tree(cx + 13, 30, 0.8, seed + 31 * i, "round" if i % 2 else "blossom")
    objects += lawns
    # ---- mansion lot (empty dirt + level sign until level 100)
    lot = Prop(155, 50, tag="mansion_lot")
    lot.box((72, 74, 0.2), (0, 0, 0.1), "#b08d57", "concrete", solid=False)
    parts += lot.parts
    sign = Prop(0, 0, 0)
    sign.box((0.5, 0.5, 6), (-3, 0, 3), "#6d4c41", "wood")
    sign.box((0.5, 0.5, 6), (3, 0, 3), "#6d4c41", "wood")
    sign.box((9, 0.5, 4.4), (0, -0.3, 6.6), "#2d3436", bevel=0.25)
    sign.text("LV 100", 1.5, (0, -0.65, 7.2), "#ffd23f", rot=(90, 0, 0), solid=False, glow=1.6)
    sign.text("REQUIRED", 0.8, (0, -0.65, 5.6), "#ffffff", rot=(90, 0, 0), solid=False, glow=1.0)
    objects.append(M.obj("lot_sign", (150, 24, 0), sign.parts))
    objects.append(mansion("mansion", *MANSION))
    lights = []
    # V7: warm street-lamp pools for night moods (only lamps near the story street; the rest glow as emitters)
    lamp_lights = [_point(x, 7.2, 12.4, 2600, "#ffcf8a", 0.8) for x in (-30.0, 0.0, 30.0, 60.0, 90.0, 120.0)]
    lamp_lights += [_point(x + 15, -7.2, 12.4, 2200, "#ffcf8a", 0.8) for x in (-30.0, 0.0, 30.0, 60.0, 90.0)]
    marks = {
        "plaza": [-80, 34, 0], "lawn": [TOWN_LOTS[1] - 8.25, 26.25, 0], "mansion": [*MANSION, 0],
        "pool": [MANSION[0] + 26, MANSION[1] - 26, 0],
    }
    return {"name": "town", "origin": [0, 0], "parts": parts, "objects": objects, "lights": lights,
            "worlds": ["day", "golden", "night", "night_city"], "marks": marks,
            "lights_by_world": {"night_city": lamp_lights}}


def mansion(oid, x, y):
    """Golden mansion (one object so the reward can rise out of the ground and later dissolve).
    Local coordinates, front = -y.  Three floors, columns with gold capitals, big lit windows,
    balcony, gold dome, garage, driveway, gold fountain, pool with loungers, palms, hedges, gate."""
    p = Prop(0, 0, 0)
    cream, gold, glass_lit = "#fff4dc", "#f5c542", "#ffe3a3"
    W, D = 44.0, 24.0
    # garden plate (covers the dirt lot once the mansion has risen)
    p.box((70, 72, 0.2), (0, -20, 0.2), "#5fbf4a", "grass", solid=False)          # top at z 0.3
    # main body + wings
    p.box((W + 1.2, D + 1.2, 1.4), (0, 0, 0.7), "#e8dcc2", "marble")
    for z0, h, ww in ((1.4, 9.0, W), (10.4, 8.0, W - 6), (18.4, 7.0, 20)):
        p.box((ww, D - (z0 > 10) * 4, h), (0, (z0 > 10) * 2, z0 + h / 2), cream, "marble", bevel=0.25)
        p.box((ww + 0.8, D - (z0 > 10) * 4 + 0.8, 0.7), (0, (z0 > 10) * 2, z0 + h + 0.1), gold, "gold",
              solid=False)                                                            # gold cornice
    # gold dome on top
    p.cyl(6.0, 1.0, (0, 2, 26.4), gold, "gold")
    p.sphere(5.6, (0, 2, 26.6), gold, "gold", solid=False)
    p.cyl(0.4, 3.0, (0, 2, 33.5), gold, "gold", solid=False)
    p.sphere(0.7, (0, 2, 35.2), gold, "gold", solid=False)
    # columns portico
    for k in range(6):
        cx = -12.5 + k * 5
        p.cyl(0.9, 16.6, (cx, -D / 2 - 4.5, 9.7), "#fffaf0", "marble")
        p.box((2.4, 2.4, 0.8), (cx, -D / 2 - 4.5, 18.4), gold, "gold", solid=False)
        p.box((2.4, 2.4, 0.8), (cx, -D / 2 - 4.5, 1.8), gold, "gold", solid=False)
    p.box((30, 7, 1.2), (0, -D / 2 - 3.5, 19.2), cream, "marble", solid=False)
    p.wedge((30, 7, 3.2), (0, -D / 2 - 3.5, 21.4), cream, "marble", solid=False, rot=(0, 0, 0))
    p.box((31, 0.6, 0.6), (0, -D / 2 - 7.0, 18.7), gold, "gold", solid=False)
    # windows: big, warm, gold frames (3 rows)
    for row, (z, n, ww) in enumerate(((5.6, 6, W), (14.4, 5, W - 6), (21.6, 3, 20))):
        for k in range(n):
            wx = -ww / 2 + (k + 0.5) * ww / n
            if row == 0 and abs(wx) < 4:
                continue
            p.box((3.6, 0.4, 5.0 if row < 2 else 3.8), (wx, -D / 2 + (row > 0) * 4 - 0.1, z), gold, "gold",
                  solid=False)
            p.box((3.0, 0.4, 4.4 if row < 2 else 3.2), (wx, -D / 2 + (row > 0) * 4 - 0.25, z), glass_lit, "emit",
                  glow=1.1, solid=False)
            p.box((0.2, 0.45, 4.4 if row < 2 else 3.2), (wx, -D / 2 + (row > 0) * 4 - 0.35, z), gold, "gold",
                  solid=False)
    # golden double door with steps
    p.box((6.6, 0.6, 8.4), (0, -D / 2 - 0.2, 5.6), gold, "gold", solid=False)
    p.box((5.6, 0.6, 7.6), (0, -D / 2 - 0.4, 5.2), "#8b5a2b", "wood", solid=False)
    p.box((0.2, 0.7, 7.6), (0, -D / 2 - 0.6, 5.2), gold, "gold", solid=False)
    for k in range(4):
        p.box((16 - k * 2, 2.2, 0.5), (0, -D / 2 - 7.5 + k * 1.6, 0.25 + k * 0.45), "#f5efe6", "marble")
    # balcony with gold railing (2nd floor)
    p.box((14, 4, 0.6), (0, -D / 2 + 2.0, 10.6), cream, "marble", solid=False)
    for k in range(15):
        p.box((0.2, 0.2, 1.8), (-7 + k, -D / 2 + 0.2, 11.8), gold, "gold", solid=False)
    p.box((14, 0.35, 0.35), (0, -D / 2 + 0.2, 12.7), gold, "gold", solid=False)
    # side garage wing (supercar parks here)
    p.box((14, 16, 8), (W / 2 + 7, 3, 5.4), cream, "marble")
    p.box((11, 0.5, 6), (W / 2 + 7, -5.2, 4.4), "#d9d2c3", solid=False)
    p.box((15, 17, 0.7), (W / 2 + 7, 3, 9.6), gold, "gold", solid=False)
    # driveway with gold edging + gate
    p.box((8, 36, 0.3), (-4, -D / 2 - 26, 0.35), "#d9d2c3", "concrete", solid=False)
    for sx in (-8.3, 0.3):
        p.box((0.4, 36, 0.4), (sx, -D / 2 - 26, 0.45), gold, "gold", solid=False)
    for sx in (-10.5, 2.5):
        p.box((2.4, 2.4, 6.5), (sx, -D / 2 - 41, 3.25), cream, "marble")
        p.sphere(1.0, (sx, -D / 2 - 41, 7.4), gold, "gold", solid=False)
    # hedges + gold fountain + garden
    for hx in (-24, 22):
        p.box((26, 2.2, 3.0), (hx, -D / 2 - 41, 1.5), "#2f9e44", "grass", bevel=0.5)
    for (fx, fy) in ((-20, -D / 2 - 18),):
        for part in M.fountain(fx, fy, gold=True):
            p.parts.append(part)
    for (tx, ty) in ((-30, -D / 2 - 34), (-30, -D / 2 - 6), (30, -D / 2 - 34), (36, -D / 2 - 6), (-34, 8)):
        p.parts += M.palm(tx, ty, 1.0, int(tx * 7 + ty))
    for (bx, by) in ((-14, -D / 2 - 3), (14, -D / 2 - 3)):
        p.parts += M.bush(bx, by, 1.0, int(bx), "#ffd23f")
    # pool (front right) with loungers + umbrella
    px, py = 26, -D / 2 - 18
    p.box((18, 11, 0.8), (px, py, 0.4), "#f5efe6", "marble", solid=False)
    p.box((15.5, 8.5, 0.85), (px, py, 0.45), "#29b6f6", "water", solid=False)
    p.box((16.2, 0.4, 0.95), (px, py - 4.4, 0.5), gold, "gold", solid=False)
    for k in range(2):
        lx = px - 4 + k * 8
        ly = py + 8.5
        p.box((3.0, 7.0, 0.6), (lx, ly, 1.6), "#ffffff", "fabric", bevel=0.2)       # lounger
        p.box((3.0, 2.6, 0.6), (lx, ly + 3.6, 2.4), "#ffffff", "fabric", rot=(35, 0, 0), bevel=0.2)
        for sy in (-3, 3):
            p.box((2.8, 0.4, 1.3), (lx, ly + sy, 0.65), gold, "gold", solid=False)
    p.cyl(0.18, 7.5, (px, py + 13, 3.75), "#ffffff", solid=False)
    p.cyl(4.5, 0.5, (px, py + 13, 7.5), "#ff6b6b", "fabric", solid=False)
    p.cyl(3.0, 0.55, (px, py + 13, 7.8), "#ffffff", "fabric", solid=False)
    return M.obj(oid, (x, y, 0), p.parts, kind="reward", pool_lounger=[px - 4, py + 8.5, 1.9],
                 garage=[W / 2 + 7, -12.0, 0])


# ======================================================================= HOME (kitchen + hall)
def home(ox=1000.0, oy=0.0):
    parts, objects = [], []
    W, D, H = 44, 30, 14
    parts += _room(ox, oy, W, D, H, floor="#f2efe9", floor_m="tile", wall="#ffe9c7", trim="#ffffff")
    pr = Prop(ox, oy)
    # tile pattern floor accents + rug
    pr.box((16, 10, 0.08), (-4, -1, 0.05), "#4f7cac", "fabric", solid=False, bevel=0.0)
    # partition wall between kitchen and hall (x = 10) with an opening
    pr.box((1, 14, H), (10, 8, H / 2), "#d9e7f5", tag="wall")
    pr.box((12, 0.4, 0.9), (16, D / 2 - 0.1, 0.45), "#ffffff", solid=False)
    pr.box((12, 0.6, H), (16, D / 2 + 0.2, H / 2), "#d9e7f5", tag="wall")       # hall wall colour
    # kitchen counter run along the back wall
    for k in range(5):
        cx = -19 + k * 5.2
        if k == 0:
            continue                                    # fridge stands here
        pr.box((5.0, 4.2, 4.4), (cx, 12.6, 2.2), "#4f8a8b", "wood", bevel=0.15)   # lower cabinet
        pr.box((4.4, 0.2, 3.6), (cx, 10.45, 2.3), "#5f9ea0", solid=False)         # door panel
        pr.box((0.9, 0.3, 0.25), (cx + 1.4, 10.3, 3.6), "#c9ccd1", "metal", solid=False)
        pr.box((5.2, 4.6, 0.5), (cx, 12.5, 4.65), "#f7f3ea", "marble", solid=False)  # countertop
        pr.box((5.0, 2.6, 3.6), (cx, 13.6, 10.4), "#4f8a8b", "wood", bevel=0.15)  # upper cabinet
        pr.box((4.4, 0.2, 3.0), (cx, 12.25, 10.4), "#5f9ea0", solid=False)
    pr.box((21, 0.3, 4.4), (-6.0, 14.75, 7.1), "#ffffff", "tile", solid=False)     # backsplash
    # stove + pan + sink
    pr.box((4.0, 3.4, 0.2), (-3.4, 12.6, 4.95), "#2d3436", solid=False)
    for sx, sy in ((-4.4, 11.9), (-2.4, 13.2)):
        pr.cyl(0.75, 0.12, (sx, sy, 5.06), "#636e72", solid=False)
    pr.cyl(1.0, 0.4, (-4.4, 11.9, 5.3), "#2d3436", "metal", solid=False)
    pr.box((3.4, 2.6, 0.4), (3.0, 12.4, 4.75), "#c9ccd1", "metal", solid=False)
    pr.cyl(0.15, 1.6, (3.0, 13.8, 5.6), "#c9ccd1", "metal", solid=False)
    # window above the sink (daylight)
    M.window(pr, 3.0, 9.8, 14.9, 6.0, 4.4, "#ffffff", False, None)
    # dining table with chairs + breakfast (locked at level 5)
    pr.box((10, 6, 0.5), (-4, -1, 3.9), "#b5835a", "wood", bevel=0.15)
    for sx in (-4.4, 4.4):
        for sy in (-2.4, 2.4):
            pr.box((0.6, 0.6, 3.6), (-4 + sx, -1 + sy, 1.8), "#8d6e63", "wood")
    for (cx, cy, yaw) in ((-9.8, -1, 90), (1.8, -1, -90), (-4, 3.4, 180)):
        c = Prop(ox + cx, oy + cy, yaw)
        c.box((2.6, 2.6, 0.4), (0, 0, 2.4), "#e17055", "wood")
        c.box((2.6, 0.4, 3.0), (0, 1.2, 4.0), "#e17055", "wood")
        for sx in (-1.1, 1.1):
            for sy in (-1.1, 1.1):
                c.box((0.3, 0.3, 2.3), (sx, sy, 1.15), "#8d6e63", "wood")
        parts += c.parts
    # breakfast on the counter right of the fridge: plate with pancakes, juice, cereal box
    bf = Prop(0, 0, 0)
    bf.cyl(1.5, 0.15, (0, 0, 0.08), "#ffffff", solid=False)
    for k in range(4):
        bf.cyl(1.1, 0.28, (0, 0, 0.3 + k * 0.3), "#e0a458", solid=False)
    bf.box((0.7, 0.7, 0.2), (0, 0, 1.5), "#fff3b0", solid=False)                   # butter
    bf.cyl(0.9, 0.08, (0, 0, 1.45), "#a0522d", solid=False)                        # syrup
    bf.cyl(0.55, 1.6, (2.4, 0.4, 0.8), "#ffa94d", "glass", solid=False)             # juice
    bf.box((1.8, 0.9, 2.8), (-2.6, 0.6, 1.4), "#ff6b6b", solid=False)               # cereal box
    bf.box((1.4, 0.92, 1.0), (-2.6, 0.6, 1.8), "#ffd23f", solid=False)
    objects.append(M.obj("breakfast", (ox - 13.6, oy + 12.0, 4.9), bf.parts, kind="rigid"))
    # glass dome over the breakfast (locked reward)
    dome = Prop(0, 0, 0)
    dome.cyl(3.4, 0.15, (0, 0, 0.08), "#c9ccd1", "metal", solid=False)
    dome.sphere(3.3, (0, 0, 0.1), "#cfefff", "glass", solid=False)
    objects.append(M.obj("breakfast_dome", (ox - 13.6, oy + 12.0, 4.9), dome.parts, kind="rigid"))
    # fridge (door object) with a padlock on the handle
    fparts, fobjs, handle = M.fridge("fridge", ox - 19.0, oy + 11.6, 0)
    parts += fparts
    objects += fobjs
    objects.append(M.padlock("fridge_lock", (handle[0] + 0.1, handle[1] - 0.45, handle[2] - 0.6), s=0.9))
    # hall: bathroom door in the back wall of the hall + padlock
    dparts, dobjs, dhandle = M.interior_door("bath", ox + 16, oy + D / 2 - 0.4, 0, "#ffffff", sign="WC")
    parts += dparts
    objects += dobjs
    objects.append(M.padlock("bath_lock", (dhandle[0] + 0.15, dhandle[1] - 0.35, dhandle[2] - 1.2), s=0.95))
    # hall decoration: picture frames, plant, shoe rack, lamp
    for k, c in enumerate(("#ff7675", "#74b9ff")):
        pr.box((3.0, 0.3, 2.4), (12.6 + k * 6.6, D / 2 - 0.5, 8.4), "#2d3436", solid=False)
        pr.box((2.4, 0.35, 1.8), (12.6 + k * 6.6, D / 2 - 0.6, 8.4), c, solid=False)
    pr.cyl(1.0, 2.0, (11.0, 12.5, 1.0), "#c0763c")
    for k in range(5):
        pr.sphere(0.9, (11.0 + math.cos(k * 1.3) * 0.7, 12.5 + math.sin(k * 1.3) * 0.7, 2.8 + k * 0.35),
                  "#2f9e44", solid=False)
    # living side (right of the room front): sofa + TV for the parents
    pr.box((9, 3.4, 1.8), (16, -6, 1.6), "#6c5ce7", "fabric", bevel=0.4)
    pr.box((9, 1.2, 3.2), (16, -4.6, 3.0), "#6c5ce7", "fabric", bevel=0.4)
    # kitchen wall clock + hanging lamps
    pr.cyl(1.2, 0.3, (-12, 14.7, 11.8), "#ffffff", rot=(90, 0, 0), solid=False)
    pr.box((0.12, 0.1, 0.9), (-12, 14.5, 12.0), "#2d3436", solid=False)
    for lx in (-8, 0):
        pr.cyl(0.08, 3.0, (lx, -1, H - 1.5), "#2d3436", solid=False)
        pr.cyl(1.2, 1.0, (lx, -1, H - 3.3), "#ffcf70", "emit", glow=0.8, solid=False)
    parts += pr.parts
    # gold chandelier that drops in when the parents become rich (world state of the transformation)
    ch = Prop(0, 0, 0)
    ch.cyl(0.12, 3.0, (0, 0, 1.5), "#f5c542", "gold", solid=False)
    ch.cyl(2.6, 0.4, (0, 0, 0), "#f5c542", "gold", solid=False)
    for k in range(8):
        a = k / 8 * 2 * math.pi
        ch.sphere(0.32, (math.cos(a) * 2.6, math.sin(a) * 2.6, 0.5), "#fff6d0", "emit", glow=2.0, solid=False)
        ch.sphere(0.22, (math.cos(a) * 1.4, math.sin(a) * 1.4, -0.9), "#dff6ff", "glass", solid=False)
    objects.append(M.obj("chandelier", (ox - 4, oy - 1, H - 4.2), ch.parts))
    lights = [_area(ox - 6, oy - 2, H - 0.5, 16, 900, "#fff1db"), _area(ox + 16, oy + 4, H - 0.5, 10, 450),
              _area(ox + 3, oy - 14, 9, 14, 500, "#ffffff")]
    marks = {"fridge_handle": list(handle), "bath_handle": list(dhandle), "table": [ox - 4, oy - 1, 0],
             "breakfast": [ox - 13.6, oy + 12.0, 4.9]}
    return {"name": "home", "origin": [ox, oy], "parts": parts, "objects": objects, "lights": lights,
            "worlds": ["kitchen"], "marks": marks}


# ======================================================================= SCHOOL
def classroom(ox=1400.0, oy=0.0, board="DAILY QUESTS"):
    parts, objects = [], []
    W, D, H = 46, 36, 15
    parts += _room(ox, oy, W, D, H, floor="#d9b98c", floor_m="wood", wall="#e3f2fd", trim="#ffffff",
                   open_front=False)
    p = Prop(ox, oy)
    # chalkboard (back wall, +y) with frame and chalk tray; daily quests are drawn as UI on it
    p.box((24, 0.4, 9.0), (0, D / 2 - 0.3, 8.0), "#7a5230", "wood")
    p.box((22.8, 0.5, 7.8), (0, D / 2 - 0.45, 8.0), "#2e6b4f", "plastic", solid=False)
    p.box((22, 1.0, 0.3), (0, D / 2 - 0.9, 3.6), "#7a5230", "wood", solid=False)
    p.text(board, 1.1, (0, D / 2 - 0.75, 11.0), "#ffffff", rot=(90, 0, 0), solid=False, glow=0.6)
    # windows on the left wall with daylight
    for k in range(3):
        wy = -10 + k * 10
        w = Prop(ox - W / 2 - 0.1, oy + wy, -90)
        M.window(w, 0, 8.0, 0, 7.0, 6.0, "#ffffff", False, None)
        parts += w.parts
    # posters, clock, shelf, globe, door, lockers
    for k, (c, t) in enumerate((("#ff7675", "READ!"), ("#74b9ff", "MATH"), ("#55efc4", "XP = FUN"))):
        q = Prop(ox + W / 2 - 0.2, oy - 8 + k * 7, 90)
        q.box((5, 0.3, 3.6), (0, 0, 8.5), c, solid=False)
        q.text(t, 0.8, (0, -0.25, 8.5), "#ffffff", rot=(90, 0, 0), solid=False, glow=0.5)
        parts += q.parts
    p.cyl(1.3, 0.3, (16, D / 2 - 0.4, 12.2), "#ffffff", rot=(90, 0, 0), solid=False)
    p.box((0.15, 0.12, 1.0), (16, D / 2 - 0.6, 12.4), "#2d3436", solid=False)
    p.box((7, 2.4, 6.5), (-18, D / 2 - 1.4, 3.25), "#8d6e63", "wood")
    for k in range(3):
        for j in range(5):
            p.box((0.9, 1.8, 1.4), (-20.6 + j * 1.3, D / 2 - 2.3, 1.4 + k * 2.0),
                  ["#e74c3c", "#3498db", "#f1c40f", "#2ecc71", "#9b59b6"][(j + k) % 5], solid=False)
    p.cyl(0.6, 0.3, (-17, D / 2 - 1.4, 6.65), "#8d6e63", solid=False)
    p.sphere(1.3, (-17, D / 2 - 1.4, 8.1), "#4dabf7", solid=False)
    # teacher desk
    p.box((9, 4, 0.6), (13, 10, 3.9), "#8d6e63", "wood")
    p.box((8.6, 3.6, 3.6), (13, 10.2, 1.8), "#7a5230", "wood")
    p.box((1.6, 1.0, 1.4), (10, 10, 4.9), "#e74c3c", solid=False)                    # apple box
    p.sphere(0.6, (15.5, 9.6, 4.8), "#e74c3c", solid=False)
    parts += p.parts
    # student desks: 3 columns x 2 rows, facing the board (+y)
    desks = []
    for row in range(2):
        for col in range(3):
            dx, dy = -12 + col * 12, -2 - row * 10
            d = Prop(ox + dx, oy + dy, 0)
            d.box((6.2, 3.6, 0.4), (0, 1.2, 3.6), "#e0b07a", "wood")
            for sx in (-2.8, 2.8):
                d.box((0.3, 3.2, 3.4), (sx, 1.2, 1.7), "#2d3436", "metal")
            d.box((4.4, 3.0, 0.08), (0, 1.0, 3.84), "#ffffff", solid=False)          # worksheet
            d.box((3.4, 3.0, 0.3), (0, -2.0, 2.3), "#2d6cdf", "plastic")             # chair seat
            d.box((3.4, 0.3, 2.8), (0, -3.4, 3.8), "#2d6cdf", "plastic")
            for sx in (-1.4, 1.4):
                d.box((0.25, 0.25, 2.2), (sx, -2.0, 1.1), "#2d3436", "metal")
            parts += d.parts
            desks.append([ox + dx, oy + dy - 2.0, 0])
    lights = [_area(ox, oy, H - 0.5, 26, 1500, "#fff6e8"), _area(ox - W / 2 + 2, oy, 8, 14, 700, "#e8f4ff")]
    marks = {"board": [ox, oy + D / 2 - 0.5, 8.0], "desks": desks, "teacher": [ox + 8, oy + 12, 0]}
    return {"name": "classroom", "origin": [ox, oy], "parts": parts, "objects": objects, "lights": lights,
            "worlds": ["classroom"], "marks": marks}


# ======================================================================= HOSPITAL (nursery)
def hospital(ox=1800.0, oy=0.0):
    parts, objects = [], []
    W, D, H = 34, 28, 14
    parts += _room(ox, oy, W, D, H, floor="#e8f1f5", floor_m="tile", wall="#e6f4f1", trim="#ffffff")
    p = Prop(ox, oy)
    p.box((W, 0.4, 3.0), (0, D / 2 - 0.3, 1.5), "#b8e0d8", solid=False)              # wainscot
    for k in range(9):                                                               # wallpaper dots
        p.sphere(0.45, (-14 + k * 3.5, D / 2 - 0.4, 9 + (k % 2) * 2), ["#ffd6e0", "#cfe8ff", "#fff3b0"][k % 3],
                 solid=False)
    M.window(p, 10, 8.0, D / 2, 7.0, 5.0, "#ffffff", False, None)
    parts += M.crib(ox, oy + 2, 0)
    objects.append(M.mobile("mobile", ox - 2.2, oy + 2, 10.2))     # above the pillow end
    # heart monitor, IV stand, chair, shelf with toys, teddy bear
    p.box((0.4, 0.4, 7), (-8, 6, 3.5), "#c9ccd1", "metal")
    p.box((3.6, 1.6, 2.6), (-8, 5.6, 7.6), "#2d3436", bevel=0.2)
    p.box((3.0, 0.2, 2.0), (-8, 4.75, 7.6), "#0b3d2e", "emit", glow=0.6, solid=False)
    for k in range(5):
        p.box((0.5, 0.25, 0.14), (-9.2 + k * 0.6, 4.6, 7.6 + (0.5 if k == 2 else 0)), "#34ff8a", "emit",
              glow=3.0, solid=False)
    p.cyl(0.15, 9, (9, 6, 4.5), "#c9ccd1", "metal")
    p.box((1.2, 0.6, 1.8), (9, 6, 9.2), "#d6f0ff", "glass", solid=False)
    p.box((4, 4, 0.6), (11, -4, 2.4), "#f78fb3", "fabric", bevel=0.3)
    p.box((4, 0.6, 3.6), (11, -2.2, 4.2), "#f78fb3", "fabric", bevel=0.3)
    p.box((8, 2.0, 0.4), (-12, D / 2 - 1.2, 6.5), "#ffffff", solid=False)
    for k, c in enumerate(("#ff6b6b", "#ffd93d", "#4dabf7", "#69db7c")):
        p.box((1.2, 1.2, 1.2), (-14.8 + k * 1.8, D / 2 - 1.2, 7.3), c, solid=False, rot=(0, 0, k * 12))
    # teddy bear on the floor
    tb = (-4.5, 5.0)
    p.sphere(1.0, (tb[0], tb[1], 1.0), "#c68642", solid=False)
    p.sphere(0.75, (tb[0], tb[1], 2.5), "#c68642", solid=False)
    for sx in (-0.55, 0.55):
        p.sphere(0.3, (tb[0] + sx, tb[1], 3.15), "#c68642", solid=False)
    p.cyl(1.6, 0.2, (0, -2, 0.1), "#cfe8ff", "fabric", solid=False)
    parts += p.parts
    lights = [_area(ox, oy, H - 0.5, 18, 1300, "#ffffff"), _area(ox + 6, oy + D / 2 - 3, 9, 8, 500, "#fff7e6")]
    marks = {"crib": [ox, oy + 2, 3.0]}
    return {"name": "hospital", "origin": [ox, oy], "parts": parts, "objects": objects, "lights": lights,
            "worlds": ["hospital"], "marks": marks}


# ======================================================================= KID BEDROOM (V6)
def bedroom(ox=2200.0, oy=0.0):
    """Kid bedroom that can turn into a study room and a nursery (world state of "upgrade_parents").
    Gaming objects (setup, chair, shelf, posters), the bed and the toys are dynamic so a director can
    dissolve them; study objects (board, desk, book towers) and the crib start hidden (vis 0)."""
    from . import models_v6 as M6
    parts, objects = [], []
    W, D, H = 40, 30, 14
    parts += _room(ox, oy, W, D, H, floor="#c8a273", floor_m="wood", wall="#cfe3ff", trim="#ffffff")
    p = Prop(ox, oy)
    # wallpaper stripes + rug + window (left wall) + ceiling lamp
    for k in range(10):
        p.box((1.2, 0.2, H - 1.4), (-17 + k * 3.8, D / 2 - 0.05, H / 2), "#bcd6fb", solid=False)
    p.cyl(7.5, 0.08, (-1, -2, 0.05), "#ff9f43", "fabric", solid=False)
    p.cyl(5.5, 0.1, (-1, -2, 0.06), "#feca57", "fabric", solid=False)
    w = Prop(ox - W / 2 - 0.1, oy - 2, -90)
    M.window(w, 0, 8.0, 0, 7.0, 6.0, "#ffffff", False, None)
    parts += w.parts
    p.cyl(1.8, 0.3, (0, 0, H - 0.15), "#fff3c4", "emit", glow=0.9, solid=False)      # flush ceiling lamp
    # nightstand + lamp, wardrobe (right front), toy box, plant, football, skateboard
    p.box((3.0, 3.0, 3.0), (-17.5, 13.0, 1.5), "#8d6e63", "wood", bevel=0.12)
    p.cyl(0.5, 1.6, (-17.5, 13.0, 3.8), "#2d3436", solid=False)
    p.cyl(1.0, 1.0, (-17.5, 13.0, 5.0), "#ffd166", "emit", glow=0.6, solid=False)
    p.box((6.0, 3.0, 10.5), (16.5, -9.5, 5.25), "#e17055", "wood", bevel=0.15)
    p.box((0.2, 0.25, 2.0), (16.3, -11.1, 5.2), "#ffffff", "metal", solid=False)
    p.box((0.2, 0.25, 2.0), (16.9, -11.1, 5.2), "#ffffff", "metal", solid=False)
    p.box((4.4, 3.0, 2.6), (-16.5, -10.5, 1.3), "#00b894", bevel=0.2)
    p.box((4.6, 3.2, 0.5), (-16.5, -10.5, 2.75), "#55efc4", bevel=0.15)
    p.cyl(1.0, 1.8, (17.8, 12.8, 0.9), "#c0763c")
    for k in range(5):
        p.sphere(0.95, (17.8 + math.cos(k * 1.3) * 0.7, 12.8 + math.sin(k * 1.3) * 0.7, 2.6 + k * 0.4),
                 "#2f9e44", solid=False)
    p.sphere(0.9, (-9.0, -9.0, 0.9), "#ffffff", solid=False)
    p.box((1.6, 4.0, 0.3), (8.0, -10.5, 0.45), "#6c5ce7", solid=False, rot=(0, 0, 25))
    parts += p.parts
    # ---- gaming room (dynamic, can be deleted)
    objects.append(M6.bed_obj("bed", ox - 12.5, oy + 7.5, 0, "#3b6fd8"))
    objects.append(M6.gaming_setup("gaming", ox + 5.0, oy + 12.6, 0))
    objects.append(M6.gaming_chair("gchair", ox + 5.0, oy + 8.0, 180))
    objects.append(M6.game_shelf("games", ox + 18.4, oy + 4.0, -90))
    for k, (x, txt, c) in enumerate(((-3.5, "GG", "#6c5ce7"), (12.5, "LV 99", "#e84393"))):
        objects.append(M6.poster(f"poster{k}", ox + x, oy + D / 2 - 0.3, 9.0, txt, c, w=4.2, h=5.4, size=1.1))
    # ---- study room (hidden until the strict upgrade)
    objects.append(M6.chalkboard_obj("board", ox + 0.5, oy + D / 2 - 0.4, 8.2, "STUDY 24/7", w=17.0,
                                     sub="NO GAMES. NO SLEEP."))
    objects.append(M6.study_desk("sdesk", ox + 1.0, oy + 3.0, 0))
    for k, (bx, by, hh) in enumerate(((-6.5, 6.5, 9.0), (8.5, 6.0, 11.0), (-17.0, -5.5, 7.0), (12.5, -1.5, 8.0),
                                      (-4.0, 11.5, 12.0), (14.5, 10.5, 10.0))):
        objects.append(M6.book_stack(f"books{k}", ox + bx, oy + by, hh, seed=11 + k, yaw=k * 17))
    for oid in ["board", "sdesk"] + [f"books{k}" for k in range(6)]:
        next(o for o in objects if o["id"] == oid)["start_hidden"] = True
    # ---- nursery (hidden until the factory reset)
    objects.append(M6.crib_obj("crib", ox - 12.0, oy + 3.0, 0))
    objects[-1]["start_hidden"] = True
    objects += M6.wall_clock("clock", ox + 12.5, oy + D / 2 - 0.3, 11.2, 1.8)
    lights = [_area(ox, oy, H - 0.5, 20, 1300, "#fff4e2"), _area(ox - W / 2 + 2, oy - 2, 8, 10, 600, "#e8f4ff"),
              _area(ox + 5, oy + 10, 7, 6, 160, "#b14bff")]
    night = [_area(ox + 5.0, oy + 9.0, 8.5, 6, 260, "#7fd3ff"),             # monitor glow over the desk
             _area(ox - W / 2 + 2, oy - 2, 8, 9, 140, "#8fa8ff"),           # moonlight through the window
             _point(ox - 17.5, oy + 13.0, 6.0, 160, "#ffb46b", 0.6),       # nightstand lamp
             _area(ox + 5, oy + 10, 7, 6, 120, "#b14bff"),                 # RGB strip
             _area(ox, oy - 8, 13.5, 18, 900, "#6f7fe8"),                  # moonlit fill (faces stay readable)
             _area(ox - 12.5, oy - 1.0, 9.0, 8, 420, "#a99cff"),           # soft key on the bed (laptop / phone glow)
             _point(ox - 12.5, oy + 4.0, 7.0, 500, "#9fb4ff", 0.8)]        # screen glow in front of the bed (faces)
    marks = {"center": [ox, oy, 0], "desk_seat": [ox + 1.0, oy + 5.0, 0], "crib": [ox - 12.0, oy + 3.0, 2.75],
             "gaming": [ox + 5.0, oy + 12.6, 0], "games": [ox + 18.4, oy + 4.0, 0], "bed": [ox - 12.5, oy + 7.5, 0]}
    return {"name": "bedroom", "origin": [ox, oy], "parts": parts, "objects": objects, "lights": lights,
            "worlds": ["bedroom", "bedroom_night"], "marks": marks, "lights_by_world": {"bedroom_night": night}}


# ======================================================================= UNDERGROUND LOUNGE (V7)
def bunker(ox=2600.0, oy=0.0):
    """Secret underground lounge ("no spectator zone"): brick walls, neon, big screen with switchable
    text (bigscreen_a -> bigscreen_b), sofas + wall TV (left), mayor's armchair (centre back), bar
    (back right), pool table, arcade row (right wall), beanbags (front), exit doors left and right.
    Open front (camera side, -y)."""
    from . import models_v7 as M7
    parts, objects = [], []
    W, D, H = 60, 40, 17
    parts += _room(ox, oy, W, D, H, floor="#4a3328", floor_m="wood", wall="#5c3b32", wall_m="brick", trim="#2a1d18")
    p = Prop(ox, oy)
    p.cyl(9.0, 0.08, (-17, -2, 0.05), "#6c5ce7", "fabric", solid=False)                      # rugs
    p.box((20, 12, 0.08), (12, 0, 0.05), "#8e2b2b", "fabric", solid=False)
    p.box((W, 0.3, 1.2), (0, D / 2 - 0.2, H - 3.2), "#1b1418", solid=False)                    # pipes / ducts
    for k in range(3):
        p.cyl(0.6, W, (0, D / 2 - 1.2 - k * 1.4, H - 1.2), "#7f8c8d", "metal", rot=(0, 90, 0), solid=False)
    for k in range(12):                                                                        # string lights
        x = -W / 2 + 3 + k * (W - 6) / 11
        p.sphere(0.32, (x, D / 2 - 3.0, H - 2.6 - 0.8 * math.sin(k * 0.9) ** 2),
                 ["#ffd23f", "#ff3df2", "#3dd5ff", "#55efc4"][k % 4], "emit", glow=3.0, solid=False)
    for lx in (-14, 0, 14):                                                                     # pendant lamps
        p.cyl(0.08, 3.0, (lx, -4, H - 1.5), "#2d3436", solid=False)
        p.cyl(1.4, 1.0, (lx, -4, H - 3.4), "#ffcf70", "emit", glow=1.0, solid=False)
    parts += p.parts
    parts += M7.neon_sign(ox - 19.0, oy + D / 2 - 0.4, 11.5, "NO SPECTATOR ZONE", "#ff3df2", 1.2)
    parts += M7.neon_sign(ox + 19.5, oy + D / 2 - 0.4, 12.2, "PARENTS: 0", "#3dd5ff", 1.0)
    for k, (x, txt, c) in enumerate(((-26.0, "HIDE FROM MOM", "#e17055"), (24.0, "NO DADS", "#0984e3"))):
        q = Prop(ox + x, oy + D / 2 - 0.35)
        q.box((5.2, 0.2, 6.4), (0, 0, 7.5), c, solid=False, bevel=0.05)
        q.text(txt, 0.55, (0, -0.15, 7.5), "#ffffff", rot=(90, 0, 0), solid=False, glow=0.8)
        parts += q.parts
    # big screen (switches content: a -> b)
    objects.append(M7.screen_text("bigscreen_a", ox + 0.5, oy + D / 2 - 0.7, 9.0, 18.0, 7.2, "NO SPECTATORS",
                                  sub="SAFE ZONE - PARENTS: 0", color="#3dd5ff", size=1.5))
    objects.append(M7.screen_text("bigscreen_b", ox + 0.5, oy + D / 2 - 0.75, 9.0, 18.0, 7.2, "GRANDMA HAS JOINED",
                                  sub="THE SERVER", bg="#2a0008", color="#ff3b5c", size=1.25, start_hidden=True))
    # left: sofa corner facing the wall TV
    parts += M7.tv_wall(ox - W / 2 + 0.3, oy - 2.0, 7.5, 13.0, 7.0, yaw=90, text="BOSS FIGHT")
    parts += M7.sofa(ox - 17.0, oy - 2.0, -90, "#6c5ce7", 11.0)
    parts += M7.sofa(ox - 21.0, oy + 9.5, 0, "#6c5ce7", 7.0)
    parts += M7.coffee_table(ox - 23.5, oy - 2.0, 90)
    # centre back: the mayor's armchair + side table
    parts += M7.armchair(ox + 0.5, oy + 9.5, 0, "#8e2b2b")
    parts += M7.coffee_table(ox + 0.5, oy + 4.6, 0, w=4.4, d=2.6)
    # right back: bar; right: arcade row; centre right: pool table
    parts += M7.bar_counter(ox + 15.0, oy + 13.0, 0, w=14.0)
    for k, (c, sc, tt) in enumerate((("#e84393", "#3dd5ff", "SPACE BLAST"), ("#00b894", "#ffd23f", "NPC RUSH"),
                                    ("#6c5ce7", "#ff7675", "MOM RUN"))):
        parts += M7.arcade_cabinet(ox + W / 2 - 2.0, oy - 12.0 + k * 4.4, -90, c, sc, tt)
    parts += M7.pool_table(ox + 11.0, oy - 3.0, 0)
    for k, (bx, by, c) in enumerate(((-7.0, -11.0, "#ff7675"), (-2.5, -13.5, "#55efc4"), (3.5, -12.0, "#fdcb6e"))):
        parts += M7.beanbag(ox + bx, oy + by, c)
    parts += M7.exit_door(ox + W / 2 - 0.2, oy + 6.0, -90)
    parts += M7.exit_door(ox - W / 2 + 0.2, oy + 12.0, 90)
    parts += M7.snacks(ox + 9.0, oy + 12.0, 4.5, seed=3)
    pl = Prop(ox, oy)
    for (x, y) in ((-28.0, -17.0), (28.0, 17.5), (-8.0, 18.0)):                                 # plants
        pl.cyl(1.0, 2.0, (x, y, 1.0), "#c0763c")
        for k in range(5):
            pl.sphere(1.0, (x + math.cos(k * 1.3) * 0.8, y + math.sin(k * 1.3) * 0.8, 2.8 + k * 0.45), "#2f9e44",
                      solid=False)
    parts += pl.parts
    lights = [_area(ox, oy - 2, H - 0.6, 34, 6500, "#ffd9b0"), _area(ox - 18, oy, H - 1, 14, 1800, "#c4a4ff"),
              _area(ox + 16, oy + 8, H - 1, 14, 2000, "#ffc4ec"), _area(ox, oy + 14, 12, 16, 900, "#9fe0ff"),
              _area(ox, oy - 24, 10, 34, 2600, "#ffe6cc")]
    marks = {"entry": [ox - 4.0, oy - 19.0, 0], "armchair": [ox + 0.5, oy + 9.5, 0], "bar": [ox + 15.0, oy + 13.0, 0],
             "sofa": [ox - 17.0, oy - 2.0, 0], "pool": [ox + 11.0, oy - 3.0, 0], "beanbag": [ox - 2.5, oy - 13.5, 0],
             "arcade": [ox + W / 2 - 2.0, oy - 12.0, 0], "exit_r": [ox + W / 2 - 1.0, oy + 6.0, 0],
             "exit_l": [ox - W / 2 + 1.0, oy + 12.0, 0], "screen": [ox + 0.5, oy + D / 2 - 0.7, 9.0]}
    return {"name": "bunker", "origin": [ox, oy], "parts": parts, "objects": objects, "lights": lights,
            "worlds": ["bunker"], "marks": marks}


SETS = {"town": town, "home": home, "classroom": classroom, "hospital": hospital, "bedroom": bedroom,
        "bunker": bunker}
