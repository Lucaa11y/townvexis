"""Library of 18+ reusable, decorated Roblox-style locations.

A location is a dict:
  name, interior (bool), parts (primitives), lights, world (sky settings),
  bounds  [xmin, ymin, xmax, ymax]  walkable area
  cam     [xmin, ymin, xmax, ymax, zmin, zmax] where the camera may go
  marks   {name: [x, y, yaw]} stage positions; "sit_*" marks carry seat height
Local coordinates; `place()` moves a location to its slot in the scene.
New locations: write a function that returns `_loc(...)` and register it in
LOCATIONS.
"""
from __future__ import annotations

import copy
import random

from . import citygen
from . import props as P

FLOOR_TOP = 0.0


def _room(w, d, h, floor="#c8a273", floor_m="wood", wall="#f3efe6", wall_m="plastic",
          trim="#ffffff", ceiling=True, front_wall=True):
    parts = []
    parts.append({"t": "box", "s": [w + 2, d + 2, 1], "p": [0, 0, -0.5], "c": floor, "m": floor_m,
                  "solid": False, "tag": "floor"})
    walls = [([w + 2, 1, h], [0, d / 2 + 0.5, h / 2]),
             ([1, d + 2, h], [-w / 2 - 0.5, 0, h / 2]),
             ([1, d + 2, h], [w / 2 + 0.5, 0, h / 2])]
    if front_wall:
        walls.append(([w + 2, 1, h], [0, -d / 2 - 0.5, h / 2]))
    for s, p in walls:
        parts.append({"t": "box", "s": s, "p": p, "c": wall, "m": wall_m, "solid": True, "tag": "wall"})
    # baseboard trims make rooms read less "empty box"
    parts.append({"t": "box", "s": [w, 0.3, 0.8], "p": [0, d / 2 - 0.1, 0.4], "c": trim, "m": "plastic",
                  "solid": False, "tag": "trim"})
    parts.append({"t": "box", "s": [0.3, d, 0.8], "p": [-w / 2 + 0.1, 0, 0.4], "c": trim, "m": "plastic",
                  "solid": False, "tag": "trim"})
    parts.append({"t": "box", "s": [0.3, d, 0.8], "p": [w / 2 - 0.1, 0, 0.4], "c": trim, "m": "plastic",
                  "solid": False, "tag": "trim"})
    if ceiling:
        parts.append({"t": "box", "s": [w + 2, d + 2, 0.6], "p": [0, 0, h + 0.3], "c": "#f7f7f7",
                      "m": "plastic", "solid": False, "tag": "ceiling"})
    return parts


def _ground(size=260, color="#4caf50", m="grass"):
    return [{"t": "box", "s": [size, size, 1], "p": [0, 0, -0.5], "c": color, "m": m, "solid": False,
             "tag": "floor"}]


def _road(x, y, w, d, yaw=0):
    p = P.Prop(x, y, yaw, tag="road")
    p.box((w, d, 0.1), (0, 0, 0.03), "#3d3d42", "asphalt", solid=False)
    n = int(d / 6)
    for i in range(n):
        p.box((0.5, 2.6, 0.12), (0, -d / 2 + 3 + i * 6, 0.05), "#f5f5f5", solid=False)
    return p.parts


def _sidewalk(x, y, w, d):
    return [{"t": "box", "s": [w, d, 0.5], "p": [x, y, 0.0], "c": "#bfc4c9", "m": "concrete",
             "solid": False, "tag": "sidewalk"}]


def _loc(name, interior, parts, lights, world, bounds, cam, marks, label):
    return dict(name=name, label=label, interior=interior, parts=parts, lights=lights, world=world,
                bounds=bounds, cam=cam, marks=marks)


def _day_sky(strength=1.0):
    return {"type": "sky", "top": "#5fa8ff", "horizon": "#cfe8ff", "strength": strength,
            "sun": {"dir": [-35, 0, 40], "energy": 4.0, "color": "#fff3dd"}}


def _night_sky():
    return {"type": "sky", "top": "#0b1030", "horizon": "#2a2f5a", "strength": 0.35,
            "sun": {"dir": [-50, 0, -30], "energy": 0.6, "color": "#9fb4ff"}}


def _indoor_world(color="#d9e4f2", strength=0.55):
    return {"type": "flat", "top": color, "horizon": color, "strength": strength, "sun": None}


def _area(x, y, z, size, energy, color="#fff1db"):
    return {"kind": "area", "p": [x, y, z], "size": size, "energy": energy, "color": color}


def _point(x, y, z, energy, color="#ffd9a0", radius=0.5):
    return {"kind": "point", "p": [x, y, z], "energy": energy, "color": color, "radius": radius}


STD_MARKS = lambda w, d: {  # noqa: E731
    "center": [0, -2, 0], "left": [-w * 0.22, -1, 20], "right": [w * 0.22, -1, -20],
    "front": [0, -d * 0.3, 0], "back": [0, d * 0.22, 0], "far_left": [-w * 0.38, -d * 0.1, 30],
    "far_right": [w * 0.38, -d * 0.1, -30], "door": [w * 0.38, -d * 0.38, 0],
}


# ======================================================================= interiors
def bedroom(seed=0):
    r = random.Random(seed)
    w, d, h = 34, 30, 13
    wall = r.choice(["#cfe3f7", "#f6e3c9", "#e3f0d8", "#e9dcf5"])
    parts = _room(w, d, h, wall=wall)
    parts += P.bed(-9, 9, 0, blanket=r.choice(["#3b6fd8", "#d63b3b", "#2e9e4f", "#8e44ad"]))
    parts += P.desk(9, 12.5, 180)
    parts += P.chair(9, 9.4, 180, "#e67e22")
    parts += P.bookshelf(15, 3, 90, seed=seed)
    parts += P.rug(0, 0, 12, 8, r.choice(["#c0392b", "#2c3e50", "#16a085"]))
    parts += P.window(0, d / 2 - 0.1, 0, w=7, h=5, z=7.5)
    parts += P.lamp(-15, 13)
    parts += P.plant(14.5, -12)
    parts += P.door(-12, -d / 2 + 0.1, 180)
    parts += P.wall_frame(-6, d / 2 - 0.2, 0, seed=seed)
    parts += P.ceiling_light(0, 0, h)
    lights = [_area(0, 0, h - 0.8, 10, 900), _area(0, d / 2 - 2, 8, 6, 250, "#cfe8ff")]
    marks = STD_MARKS(w, d)
    marks.update({"bed": [-9, 6.5, 0], "sit_bed": [-9, 6.0, 0, 2.6], "desk": [9, 6.5, 180],
                  "sit_desk": [9, 9.4, 180, 2.2], "window": [0, 11, 180]})
    return _loc("bedroom", True, parts, lights, _indoor_world(), [-w / 2 + 2, -d / 2 + 2, w / 2 - 2, d / 2 - 2],
                [-w / 2 + 1.5, -d / 2 + 1.5, w / 2 - 1.5, d / 2 - 1.5, 3, h - 1.5], marks, "Bedroom")


def living_room(seed=0):
    r = random.Random(seed)
    w, d, h = 40, 32, 13
    parts = _room(w, d, h, floor="#b78b5a", wall=r.choice(["#f4ead5", "#e8eef5", "#f2e1e1"]))
    parts += P.sofa(0, 10, 180, r.choice(["#6c4ab6", "#2e86de", "#c0392b", "#27ae60"]), w=11)
    parts += P.tv(0, -12.5, 0)
    parts += P.table(0, 2, 0, w=6, d=3.5)
    parts += P.rug(0, 2, 16, 10, "#34495e")
    parts += P.bookshelf(-17, 6, 90, seed=seed + 3)
    parts += P.plant(17, 13)
    parts += P.plant(-17, -13, 0.8)
    parts += P.lamp(8, 13)
    parts += P.window(-8, d / 2 - 0.1, 0, w=6, h=5, z=7.5)
    parts += P.window(10, d / 2 - 0.1, 0, w=6, h=5, z=7.5)
    parts += P.door(17, -d / 2 + 0.1, 180)
    parts += P.wall_frame(0, d / 2 - 0.2, 0, "#2980b9", seed=seed)
    parts += P.ceiling_light(0, 2, h, w=4)
    lights = [_area(0, 2, h - 0.8, 12, 1100), _point(8, 13, 7, 120)]
    marks = STD_MARKS(w, d)
    marks.update({"sofa": [0, 6.5, 0], "sit_sofa": [-2.5, 9.6, 0, 1.6], "sit_sofa2": [2.5, 9.6, 0, 1.6],
                  "tv": [0, -8, 180], "door": [15, -12, 0]})
    return _loc("living_room", True, parts, lights, _indoor_world(), [-w / 2 + 2, -d / 2 + 2, w / 2 - 2, d / 2 - 2],
                [-w / 2 + 1.5, -d / 2 + 1.5, w / 2 - 1.5, d / 2 - 1.5, 3, h - 1.5], marks, "Living room")


def classroom(seed=0):
    w, d, h = 46, 38, 14
    parts = _room(w, d, h, floor="#d7c4a3", floor_m="tile", wall="#f1e9c9")
    parts += P.chalkboard(0, d / 2 - 0.2, 0, "", w=18)
    parts += P.desk(-13, 12, 180, "#8a5a33", computer=False)
    parts += P.chair(-13, 15, 180, "#2d3436")
    for i, x in enumerate((-12, 0, 12)):
        for j, y in enumerate((-1, -11)):
            parts += P.school_desk(x, y, 180 if False else 0)
    parts += P.window(-w / 2 + 0.1, 0, 90, w=8, h=6, z=7.5)
    parts += P.window(-w / 2 + 0.1, -12, 90, w=8, h=6, z=7.5)
    parts += P.bookshelf(20, 10, 90, seed=seed)
    parts += P.plant(21, -16)
    parts += P.door(17, -d / 2 + 0.1, 180)
    for x in (-10, 10):
        parts += P.ceiling_light(x, 0, h, w=4)
    lights = [_area(-10, 0, h - 0.8, 10, 900), _area(10, 0, h - 0.8, 10, 900),
              _area(-w / 2 + 2, -5, 7, 8, 250, "#d7ecff")]
    marks = STD_MARKS(w, d)
    marks.update({"board": [0, 14, 180], "teacher": [-4, 13.5, 0], "sit_desk1": [-12, -3.4, 180, 1.9],
                  "sit_desk2": [0, -3.4, 180, 1.9], "sit_desk3": [12, -3.4, 180, 1.9],
                  "sit_desk4": [0, -13.4, 180, 1.9], "center": [0, 6, 0], "left": [-8, 6, 20],
                  "right": [8, 6, -20], "front": [0, -6.5, 0]})
    return _loc("classroom", True, parts, lights, _indoor_world("#e4eaf0"), [-w / 2 + 2, -d / 2 + 2, w / 2 - 2, d / 2 - 2],
                [-w / 2 + 1.5, -d / 2 + 1.5, w / 2 - 1.5, d / 2 - 1.5, 3, h - 1.5], marks, "Classroom")


def school(seed=0):
    """School hallway with lockers."""
    w, d, h = 56, 26, 14
    parts = _room(w, d, h, floor="#c9ced6", floor_m="tile", wall="#f6f1e1")
    parts += P.locker_row(-12, d / 2 - 1.2, 0, n=8, color="#2f6db5")
    parts += P.locker_row(14, d / 2 - 1.2, 0, n=7, color="#c0392b")
    parts += P.door(-26, 0, 90, "#6e8fb5")
    parts += P.water_cooler(25, -10)
    parts += P.plant(-25, -10)
    parts += P.chalkboard(0, -d / 2 + 0.3, 180, "", w=8)
    for x in (-18, 0, 18):
        parts += P.ceiling_light(x, 0, h, w=4)
    lights = [_area(x, 0, h - 0.8, 9, 750) for x in (-18, 0, 18)]
    marks = STD_MARKS(w, d)
    marks.update({"lockers": [-12, 8, 180], "center": [0, 2, 0], "left": [-10, 2, 20], "right": [10, 2, -20]})
    return _loc("school", True, parts, lights, _indoor_world(), [-w / 2 + 2, -d / 2 + 2, w / 2 - 2, d / 2 - 2],
                [-w / 2 + 1.5, -d / 2 + 1.5, w / 2 - 1.5, d / 2 - 1.5, 3, h - 1.5], marks, "School hallway")


def hospital(seed=0):
    w, d, h = 40, 32, 14
    parts = _room(w, d, h, floor="#dfe6e9", floor_m="tile", wall="#e8f6f3")
    parts += P.hospital_bed(-6, 8, 0)
    parts += P.iv_stand(-11, 11)
    parts += P.heart_monitor(-1, 12, 0)
    parts += P.hospital_bed(12, 8, 0)
    parts += P.heart_monitor(17, 12)
    parts += P.chair(4, 2, 180, "#74b9ff")
    parts += P.window(-w / 2 + 0.1, 0, 90, w=8, h=5, z=7.5)
    parts += P.door(14, -d / 2 + 0.1, 180, "#dfe6e9")
    parts += P.plant(-17, -13)
    parts.append({"t": "box", "s": [w, 0.2, 1.4], "p": [0, d / 2 - 0.15, 5], "c": "#55c2b5",
                  "m": "plastic", "solid": False})
    parts += P.ceiling_light(-6, 6, h, w=4) + P.ceiling_light(12, 6, h, w=4) + P.ceiling_light(3, -8, h, w=4)
    lights = [_area(-6, 4, h - 0.8, 10, 900, "#eef8ff"), _area(12, 4, h - 0.8, 10, 900, "#eef8ff"),
              _area(3, -8, h - 0.8, 8, 500, "#eef8ff")]
    marks = STD_MARKS(w, d)
    marks.update({"bed": [-6, 5, 0], "lie_bed": [-6, 8.5, 0, 3.6], "bedside": [-1.5, 5, 270],
                  "sit_chair": [4, 2.3, 180, 2.2]})
    return _loc("hospital", True, parts, lights, _indoor_world("#e6f4f1"), [-w / 2 + 2, -d / 2 + 2, w / 2 - 2, d / 2 - 2],
                [-w / 2 + 1.5, -d / 2 + 1.5, w / 2 - 1.5, d / 2 - 1.5, 3, h - 1.5], marks, "Hospital")


def supermarket(seed=0):
    w, d, h = 56, 44, 16
    parts = _room(w, d, h, floor="#eceff1", floor_m="tile", wall="#fdfdfd")
    for i, x in enumerate((-18, -6, 6, 18)):
        parts += P.store_shelf(x, 9, 90, seed=seed + i, w=14)
    parts += P.checkout(-12, -12, 0)
    parts += P.checkout(8, -12, 0)
    parts.append({"t": "box", "s": [30, 0.3, 3], "p": [0, d / 2 - 0.2, 12], "c": "#e74c3c", "m": "plastic",
                  "solid": False})
    parts.append({"t": "text", "body": "SUPERMARKET", "size": 2.2, "p": [0, d / 2 - 0.5, 11.4],
                  "c": "#ffffff", "m": "emit", "glow": 1.0, "rot": [90, 0, 0], "solid": False})
    parts += P.plant(-25, -19) + P.plant(25, -19)
    for x in (-16, 0, 16):
        for y in (-10, 8):
            parts += P.ceiling_light(x, y, h, w=5)
    lights = [_area(x, y, h - 0.8, 12, 900, "#f5fbff") for x in (-16, 16) for y in (-10, 8)]
    marks = STD_MARKS(w, d)
    marks.update({"checkout": [-12, -8, 180], "cashier": [-12, -15.5, 0], "aisle": [0, 4, 0],
                  "center": [0, -4, 0], "left": [-12, -4, 20], "right": [12, -4, -20]})
    return _loc("supermarket", True, parts, lights, _indoor_world("#f0f4f8"), [-w / 2 + 2, -d / 2 + 2, w / 2 - 2, d / 2 - 2],
                [-w / 2 + 1.5, -d / 2 + 1.5, w / 2 - 1.5, d / 2 - 1.5, 3, h - 1.5], marks, "Supermarket")


def prison(seed=0):
    w, d, h = 44, 34, 14
    parts = _room(w, d, h, floor="#8d8f91", floor_m="concrete", wall="#a7a9a3", wall_m="concrete")
    parts += P.cell_bars(-10, 4, 0, w=20, h=13)
    parts += P.cell_bars(12, 4, 0, w=18, h=13)
    parts.append({"t": "box", "s": [1, 13, 14], "p": [1, 10.5, 7], "c": "#9a9c96", "m": "concrete", "solid": True})
    parts += P.bunk_bed(-16, 11, 90)
    parts += P.bunk_bed(18, 11, 90)
    parts.append({"t": "box", "s": [2.6, 2.6, 2.4], "p": [-5, 14, 1.2], "c": "#dfe6e9", "m": "metal"})
    parts += P.window(-10, d / 2 - 0.1, 0, w=4, h=2.5, z=10, frame="#555555", sky="#bfe2ff")
    parts += P.table(0, -9, 0, "#6d6f72", w=10, d=4)
    parts += P.ceiling_light(-10, 10, h, "#e9ffe9") + P.ceiling_light(10, -6, h, "#e9ffe9")
    lights = [_area(-10, 10, h - 0.8, 8, 450, "#e8ffe6"), _area(10, -6, h - 0.8, 10, 600, "#f2fff0"),
              _area(-10, d / 2 - 1.5, 10, 3, 200, "#cfe8ff")]
    marks = STD_MARKS(w, d)
    marks.update({"cell": [-8, 9, 0], "cell_bars": [-8, 1.5, 0], "guard": [6, -4, 300],
                  "center": [0, -4, 0], "left": [-10, -3, 20], "right": [10, -3, -20]})
    return _loc("prison", True, parts, lights, _indoor_world("#c8d2c8", 0.4), [-w / 2 + 2, -d / 2 + 2, w / 2 - 2, d / 2 - 2],
                [-w / 2 + 1.5, -d / 2 + 1.5, w / 2 - 1.5, d / 2 - 1.5, 3, h - 1.5], marks, "Prison")


def police(seed=0):
    w, d, h = 44, 34, 14
    parts = _room(w, d, h, floor="#5d6d7e", floor_m="tile", wall="#d6dbdf")
    parts += P.police_desk(0, 6, 0)
    parts += P.chair(-3, 9, 180, "#1c2833")
    parts.append({"t": "box", "s": [16, 0.3, 4], "p": [0, d / 2 - 0.2, 10], "c": "#1a3a6b", "m": "plastic",
                  "solid": False})
    parts.append({"t": "text", "body": "POLICE", "size": 2.6, "p": [0, d / 2 - 0.45, 9.4], "c": "#ffffff",
                  "m": "emit", "glow": 1.2, "rot": [90, 0, 0], "solid": False})
    parts += P.office_cubicle(-14, -6, 90)
    parts += P.bookshelf(19, 8, 90, "#2c3e50", seed)
    parts += P.water_cooler(19, -12)
    parts += P.door(-15, -d / 2 + 0.1, 180, "#34495e")
    parts += P.plant(-19, 14)
    parts += P.ceiling_light(0, 4, h, w=5) + P.ceiling_light(-12, -8, h, w=4)
    lights = [_area(0, 4, h - 0.8, 12, 950, "#eef4ff"), _area(-12, -8, h - 0.8, 8, 500, "#eef4ff")]
    marks = STD_MARKS(w, d)
    marks.update({"officer": [-1, 10, 180], "frontdesk": [0, 2, 180], "center": [0, -3, 0],
                  "left": [-7, -2, 20], "right": [7, -2, -20]})
    return _loc("police", True, parts, lights, _indoor_world(), [-w / 2 + 2, -d / 2 + 2, w / 2 - 2, d / 2 - 2],
                [-w / 2 + 1.5, -d / 2 + 1.5, w / 2 - 1.5, d / 2 - 1.5, 3, h - 1.5], marks, "Police station")


def office(seed=0):
    w, d, h = 48, 36, 13
    parts = _room(w, d, h, floor="#7f8c8d", floor_m="fabric", wall="#ecf0f1")
    parts += P.office_cubicle(-14, 8, 0) + P.office_cubicle(0, 8, 0) + P.office_cubicle(14, 8, 0)
    parts += P.desk(0, -10, 0, "#2c3e50")
    parts += P.chair(0, -7, 180, "#111111")
    parts += P.water_cooler(-21, -14)
    parts += P.plant(21, -14)
    parts += P.window(0, d / 2 - 0.1, 0, w=16, h=6, z=7.5)
    for x in (-14, 0, 14):
        parts += P.ceiling_light(x, 2, h, w=4)
    lights = [_area(x, 2, h - 0.8, 9, 750, "#f5f9ff") for x in (-14, 0, 14)]
    marks = STD_MARKS(w, d)
    marks.update({"boss": [0, -13.5, 0], "sit_boss": [0, -7.2, 180, 2.0], "center": [0, -1, 0],
                  "left": [-9, -1, 20], "right": [9, -1, -20]})
    return _loc("office", True, parts, lights, _indoor_world(), [-w / 2 + 2, -d / 2 + 2, w / 2 - 2, d / 2 - 2],
                [-w / 2 + 1.5, -d / 2 + 1.5, w / 2 - 1.5, d / 2 - 1.5, 3, h - 1.5], marks, "Office")


def lab(seed=0):
    w, d, h = 44, 36, 15
    parts = _room(w, d, h, floor="#cfd8dc", floor_m="tile", wall="#dfe6e9", wall_m="metal")
    parts += P.lab_table(-8, 9, 0, seed) + P.lab_table(10, 9, 0, seed + 1)
    parts += P.tank(-17, 12, "#00ff9d") + P.tank(18, 12, "#3dd5ff")
    parts += P.monitor_wall(0, d / 2 - 0.4, 0, "#3dd5ff")
    parts += P.desk(-14, -10, 90, "#b2bec3")
    parts += P.barrel(17, -13, "#f1c40f")
    for x in (-10, 10):
        parts += P.ceiling_light(x, 0, h, "#e0fbff", w=5)
    lights = [_area(-10, 0, h - 0.8, 10, 700, "#dcf6ff"), _area(10, 0, h - 0.8, 10, 700, "#dcf6ff"),
              _point(-17, 9, 5, 250, "#00ff9d", 1.5), _point(18, 9, 5, 250, "#3dd5ff", 1.5)]
    marks = STD_MARKS(w, d)
    marks.update({"labtable": [-8, 5.5, 0], "tank": [-15, 8, 310], "center": [0, 0, 0],
                  "left": [-8, 0, 20], "right": [8, 0, -20]})
    return _loc("lab", True, parts, lights, _indoor_world("#d0f0ff", 0.45), [-w / 2 + 2, -d / 2 + 2, w / 2 - 2, d / 2 - 2],
                [-w / 2 + 1.5, -d / 2 + 1.5, w / 2 - 1.5, d / 2 - 1.5, 3, h - 1.5], marks, "Laboratory")


def mansion(seed=0):
    w, d, h = 56, 44, 20
    parts = _room(w, d, h, floor="#f2efe9", floor_m="marble", wall="#fbf3e4", trim="#d4af37")
    parts += P.chandelier(0, 0, h)
    for x in (-16, 16):
        for y in (-12, 12):
            parts += P.pillar(x, y, h)
    parts += P.sofa(-10, 6, 90, "#8b1e3f", w=10)
    parts += P.table(-4, 6, 90, "#5b3a1a", w=5, d=3)
    parts += P.rug(-4, 6, 16, 12, "#8b1e3f")
    parts += P.gold_pile(18, 17, seed)
    parts += P.safe(22, 17, 0)
    parts += P.window(-10, d / 2 - 0.1, 0, w=10, h=10, z=10, frame="#d4af37")
    parts += P.window(10, d / 2 - 0.1, 0, w=10, h=10, z=10, frame="#d4af37")
    parts += P.wall_frame(0, d / 2 - 0.2, 0, "#d4af37", seed) + P.plant(-25, -19, 1.3) + P.plant(25, -19, 1.3)
    parts += P.tv(24, 0, 270)
    lights = [_point(0, 0, h - 3, 1800, "#ffe2a8", 2.5), _area(0, 0, h - 1, 20, 900, "#fff3dd"),
              _area(0, d / 2 - 2, 10, 14, 300, "#e8f3ff")]
    marks = STD_MARKS(w, d)
    marks.update({"sit_sofa": [-9.4, 6, 90, 1.6], "gold": [16, 13, 135], "center": [2, -2, 0],
                  "left": [-6, -3, 20], "right": [10, -3, -20]})
    return _loc("mansion", True, parts, lights, _indoor_world("#fff4e0", 0.6), [-w / 2 + 2, -d / 2 + 2, w / 2 - 2, d / 2 - 2],
                [-w / 2 + 1.5, -d / 2 + 1.5, w / 2 - 1.5, d / 2 - 1.5, 3, h - 2], marks, "Luxury mansion")


def vault(seed=0):
    """Bank vault: steel room, open round vault door, gold piles in the middle, cash shelves."""
    w, d, h = 44, 36, 14
    parts = _room(w, d, h, floor="#7b8a8b", floor_m="metal", wall="#a9b4b6", wall_m="metal", trim="#d4af37")
    parts += P.vault_door(-12, d / 2 - 0.6, 0)
    parts += P.cash_shelf(8, d / 2 - 1.6, 0, w=10, seed=seed) + P.cash_shelf(-w / 2 + 1.6, 2, 90, w=10, seed=seed + 1)
    parts += P.cash_shelf(w / 2 - 1.6, 2, 270, w=10, seed=seed + 2)
    for gx, gy in ((6, 6), (10, 3), (-4, 8)):
        parts += P.gold_pile(gx, gy, seed + gx)
    parts += P.safe(18, 12, 200) + P.safe(-18, 12, 160)
    parts.append({"t": "text", "body": "VAULT", "size": 2.2, "p": [8, d / 2 - 0.45, 11], "c": "#d4af37",
                  "m": "emit", "glow": 0.8, "rot": [90, 0, 0], "solid": False})
    for x in (-10, 10):
        parts += P.ceiling_light(x, 0, h, "#fff2d6", w=4)
    lights = [_area(-10, 0, h - 0.8, 10, 800, "#fff2d6"), _area(10, 0, h - 0.8, 10, 800, "#fff2d6"),
              _point(6, 5, 4, 220, "#ffd36b", 2.0)]
    marks = STD_MARKS(w, d)
    marks.update({"gold": [8, 0.5, 200], "center": [0, -2, 0], "left": [-8, -1, 20], "right": [8, -3, -20],
                  "door": [-12, d / 2 - 6, 180]})
    return _loc("vault", True, parts, lights, _indoor_world("#e8ecef", 0.5), [-w / 2 + 2, -d / 2 + 2, w / 2 - 2, d / 2 - 2],
                [-w / 2 + 1.5, -d / 2 + 1.5, w / 2 - 1.5, d / 2 - 1.5, 3, h - 1.5], marks, "Bank vault")


def hideout(seed=0):
    """Secret hideout: cosy hidden room with screens, maps and crates."""
    w, d, h = 36, 30, 12
    parts = _room(w, d, h, floor="#5b4636", floor_m="wood", wall="#3e3a46", wall_m="brick", trim="#2b2833")
    parts += P.monitor_wall(0, d / 2 - 0.4, 0, "#ff4d6d")
    parts += P.table(0, 3, 0, "#6e4423", w=8, d=5)
    parts.append({"t": "box", "s": [5, 3.5, 0.1], "p": [0, 3, 3.25], "c": "#e8d9b5", "m": "fabric", "solid": False})
    parts += P.crate(-13, 10, 3.4) + P.crate(-13, 6.4, 2.6) + P.crate(14, -9, 3)
    parts += P.sofa(13, 8, 270, "#2d3436", w=8)
    parts += P.lamp(-14, -10, "#ffb86b")
    parts.append({"t": "box", "s": [10, 0.1, 0.2], "p": [0, -6, h - 1], "c": "#ffcc66", "m": "emit",
                  "glow": 3, "solid": False})
    lights = [_point(0, 3, 9, 500, "#ffb86b", 1.0), _point(-14, -10, 7, 200, "#ffb86b"),
              _area(0, d / 2 - 2, 8, 8, 200, "#ff4d6d")]
    marks = STD_MARKS(w, d)
    marks.update({"table": [0, -0.5, 0], "screens": [0, 10, 180], "center": [0, -3, 0]})
    return _loc("hideout", True, parts, lights, _indoor_world("#3a3550", 0.3), [-w / 2 + 2, -d / 2 + 2, w / 2 - 2, d / 2 - 2],
                [-w / 2 + 1.5, -d / 2 + 1.5, w / 2 - 1.5, d / 2 - 1.5, 3, h - 1.5], marks, "Secret hideout")


def bunker(seed=0):
    w, d, h = 44, 34, 13
    parts = _room(w, d, h, floor="#5f6a6a", floor_m="concrete", wall="#6c7a6c", wall_m="concrete", trim="#3d4a3d")
    for i in range(5):
        parts += P.crate(-18 + i * 3.6, 14, 3.2, color="#556b2f")
    parts += P.crate(-16, 10.5, 3.2, color="#556b2f")
    parts += P.bunk_bed(17, 8, 90, "#4d5656")
    parts += P.barrel(16, -12, "#c0392b") + P.barrel(13, -13, "#556b2f")
    parts += P.table(-4, -2, 0, "#4d5656", w=8, d=4)
    parts += P.monitor_wall(4, d / 2 - 0.4, 0, "#00e676")
    parts.append({"t": "cyl", "r": 4.5, "h": 0.8, "p": [-18, -10, 6], "c": "#7f8c8d", "m": "metal",
                  "rot": [0, 90, 0], "solid": False, "tag": "hatch"})
    for x in (-10, 10):
        parts.append({"t": "box", "s": [1.5, 1.5, 0.5], "p": [x, 0, h - 0.4], "c": "#ffcc80", "m": "emit",
                      "glow": 4, "solid": False})
    lights = [_point(-10, 0, h - 1.5, 450, "#ffcc80"), _point(10, 0, h - 1.5, 450, "#ffcc80"),
              _area(4, d / 2 - 2, 9, 8, 150, "#00e676")]
    marks = STD_MARKS(w, d)
    marks.update({"table": [-4, -5.5, 0], "center": [0, -6, 0], "left": [-8, -6, 20], "right": [8, -6, -20]})
    return _loc("bunker", True, parts, lights, _indoor_world("#47524a", 0.3), [-w / 2 + 2, -d / 2 + 2, w / 2 - 2, d / 2 - 2],
                [-w / 2 + 1.5, -d / 2 + 1.5, w / 2 - 1.5, d / 2 - 1.5, 3, h - 1.5], marks, "Bunker")


# ======================================================================= exteriors
def city(seed=0, night=False):
    r = random.Random(seed)
    parts = _ground(590, "#6b6f74", "concrete")
    parts += _road(0, 0, 18, 420, 90)
    parts += _sidewalk(0, 14, 420, 10)
    parts += _sidewalk(0, -14, 420, 10)
    for i, x in enumerate((-60, -38, -16, 8, 30, 54)):
        parts += P.building(x, 34, w=20, d=20, h=r.choice([36, 48, 60, 42]), seed=seed + i,
                            color=r.choice(["#7f8c8d", "#95a5a6", "#a68a64", "#5d6d7e", "#b9770e", "#839192"]))
    for i, x in enumerate((-50, -20, 10, 40)):
        parts += P.building(x, -40, w=22, d=20, h=r.choice([30, 40, 50]), seed=seed + 20 + i,
                            color=r.choice(["#7f8c8d", "#a68a64", "#5d6d7e"]), yaw=180)
    for x in (-30, -6, 18, 42):
        parts += P.streetlight(x, 17, 0)
    parts += P.car(-14, -4, 90, r.choice(["#e74c3c", "#3498db", "#f1c40f"]))
    parts += P.car(26, 4, 270, r.choice(["#2ecc71", "#ecf0f1", "#9b59b6"]))
    parts += P.bench(2, 17.5, 0) + P.tree(-40, 17, 0.8, seed) + P.tree(36, 17, 0.8, seed + 1)
    for x in (-150, -126, -102, -78, 66, 90, 114, 138):
        parts += P.streetlight(x, 17, 0)
    # dense city (STYLE_GUIDE "Dichte Stadt"): continuous street fronts, second row, skyline
    parts += citygen.surround(parts, [-70, -30, 70, 22], 24.0, -30.0, (-180, 180), seed + 11,
                              kinds=["apartment", "shop", "apartment"], skyline_floors=(7, 13))
    lights = [_point(x, 14, 13, 600 if night else 80, "#ffe7b0", 1) for x in (-30, -6, 18, 42)]
    marks = {"center": [0, 12, 0], "left": [-8, 12, 20], "right": [8, 12, -20], "front": [0, 10, 0],
             "back": [0, 16, 0], "far_left": [-16, 13, 30], "far_right": [16, 13, -30], "door": [8, 22, 180],
             "street": [0, 3, 0]}
    return _loc("city", False, parts, lights, _night_sky() if night else _day_sky(),
                [-60, -10, 60, 22], [-70, -30, 70, 22, 3, 30], marks, "City street")


def suburb(seed=0):
    r = random.Random(seed)
    parts = _ground(590, "#b9bcc0", "concrete")
    parts += citygen.yard(4, 20, 128, 22)                       # front yards of the house row
    parts += _road(0, -14, 14, 420, 90)
    parts += _sidewalk(0, -4.5, 420, 5)
    parts += _sidewalk(0, -23.5, 420, 5)
    for i, x in enumerate((-48, -22, 4, 30, 56)):
        parts += P.house(x, 22, 0, wall=r.choice(["#f5e6ca", "#d6eaf8", "#fdebd0", "#e8daef", "#d5f5e3"]),
                         roof=r.choice(["#b03a2e", "#5d6d7e", "#784212", "#1f618d"]), seed=seed + i)
        parts += P.fence(x, 10.5, 0, 20)
    parts += P.tree(-34, 8, 0.9, seed) + P.tree(17, 6, 1.0, seed + 2) + P.tree(44, 7, 0.8, seed + 3)
    parts += P.car(-10, -14, 90, r.choice(["#3498db", "#e74c3c", "#ecf0f1"]))
    parts += P.streetlight(-4, -2, 0) + P.streetlight(36, -2, 0)
    for x in (-130, -90, -60, 70, 100, 140):
        parts += P.streetlight(x, -2, 0)
    parts += citygen.surround(parts, [-60, -35, 60, 9], 10.0, -36.0, (-180, 180), seed + 12,
                              kinds=["house", "house", "house", "apartment"], skyline_floors=(3, 7))
    lights = []
    marks = {"center": [4, 3, 0], "left": [-4, 3, 20], "right": [12, 3, -20], "front": [4, 0, 0],
             "back": [4, 8, 0], "far_left": [-12, 4, 30], "far_right": [20, 4, -30], "door": [4, 9, 180],
             "street": [4, -10, 0]}
    return _loc("suburb", False, parts, lights, _day_sky(), [-40, -20, 50, 9], [-60, -35, 60, 9, 3, 26],
                marks, "Neighbourhood")


def poor_district(seed=0):
    r = random.Random(seed)
    parts = _ground(590, "#8d7b5f", "concrete")
    parts += _road(0, -14, 12, 420, 90)
    for i, x in enumerate((-40, -16, 8, 32)):
        parts += P.house(x, 20, 0, wall=r.choice(["#9c8f7a", "#7d7461", "#a08b6d"]), roof="#4d4a42",
                         w=16, d=12, h=9, seed=seed + i, broken=True)
    for x in (-28, -4, 20):
        parts += P.trash_pile(x, 8, seed + x)
    parts += P.fence(-30, 12, 0, 14, "#6d5b45")
    parts += P.barrel(12, 9, "#6e2c00") + P.crate(26, 9, 2.4, 10)
    parts += P.tree(-50, 8, 0.7, seed) + P.streetlight(0, -3, 0)
    parts.append({"t": "box", "s": [10, 0.2, 3], "p": [-16, 13.9, 4], "c": "#b03a2e", "m": "plastic",
                  "solid": False, "rot": [0, 6, 0]})
    parts += citygen.surround(parts, [-60, -35, 60, 8], 12.0, -36.0, (-180, 180), seed + 13, kinds=["apartment"],
                              skyline_floors=(3, 7), palette=["#9c8f7a", "#7d7461", "#a08b6d", "#8a8f94", "#a3876a"])
    lights = [_point(0, -4, 13, 150, "#ffc36b")]
    marks = {"center": [-2, 3, 0], "left": [-10, 3, 20], "right": [6, 3, -20], "front": [-2, 0, 0],
             "back": [-2, 7, 0], "far_left": [-18, 4, 30], "far_right": [14, 4, -30], "door": [-16, 12, 180],
             "street": [0, -10, 0]}
    w = {"type": "sky", "top": "#9aa4ae", "horizon": "#d9c9a8", "strength": 0.8,
         "sun": {"dir": [-55, 0, 30], "energy": 2.6, "color": "#ffd9a8"}}
    return _loc("poor_district", False, parts, lights, w, [-40, -18, 40, 8], [-60, -35, 60, 8, 3, 24],
                marks, "Poor neighbourhood")


def park(seed=0):
    r = random.Random(seed)
    parts = _ground(590, "#b9bcc0", "concrete")
    parts += citygen.yard(0, -4, 116, 84, "#4caf50")              # the park itself inside the city
    parts.append({"t": "box", "s": [8, 84, 0.12], "p": [0, -4, 0.08], "c": "#d9c8a0", "m": "concrete",
                  "solid": False, "tag": "path"})
    parts += _road(0, 44, 10, 420, 90) + _sidewalk(0, 40.5, 420, 3)
    parts += P.fountain(0, 14)
    for i, (x, y) in enumerate(((-18, 18), (20, 22), (-26, -6), (24, -10), (-12, 30), (34, 8))):
        parts += P.tree(x, y, r.uniform(0.8, 1.15), seed + i)
    parts += P.bench(-8, 2, 90) + P.bench(9, 2, 270)
    parts += P.lamp(-6, -8, "#fff1c1") + P.lamp(6, -8, "#fff1c1")
    for x in (-14, 14):
        parts += P.plant(x, 8, 1.2)
    marks = {"center": [0, 2, 0], "left": [-5, 2, 20], "right": [5, 2, -20], "front": [0, -4, 0],
             "back": [0, 7, 0], "far_left": [-14, 0, 30], "far_right": [14, 0, -30], "door": [0, -20, 0],
             "sit_bench": [-8.2, 2, 270, 1.6], "fountain": [0, 7.5, 180]}
    for i, (x, y) in enumerate(((-44, -34), (44, -30), (-48, 22), (46, 26), (30, -40), (-28, -42), (-46, -4),
                                (48, -6), (16, 34), (-34, 34))):
        parts += P.tree(x, y, r.uniform(0.75, 1.05), seed + 40 + i)
    parts += P.bench(-30, -18, 90) + P.bench(30, -22, 270) + P.lamp(-20, 24, "#fff1c1") + P.lamp(22, 24, "#fff1c1")
    parts += citygen.surround(parts, [-45, -40, 45, 12], 50.0, -48.0, (-180, 180), seed + 14,
                              kinds=["apartment", "shop", "house"], skyline_floors=(6, 11))
    return _loc("park", False, parts, [], _day_sky(), [-30, -25, 30, 10], [-45, -40, 45, 12, 3, 24],
                marks, "Park")


def playground(seed=0):
    parts = _ground(590, "#b9bcc0", "concrete")
    parts += citygen.yard(0, 0, 100, 76, "#4caf50")
    parts += _road(0, 44, 10, 420, 90) + _sidewalk(0, 40.5, 420, 3)
    parts.append({"t": "box", "s": [44, 34, 0.15], "p": [0, 6, 0.04], "c": "#e67e22", "m": "fabric",
                  "solid": False, "tag": "softfloor"})
    parts += P.swing(-12, 14, 0) + P.slide(12, 14, 0) + P.sandbox(0, -2)
    parts += P.fence(0, 24, 0, 44, "#e74c3c")
    parts += P.tree(-28, 10, 1.0, seed) + P.tree(28, 4, 0.9, seed + 1) + P.bench(-16, -10, 0)
    marks = {"center": [0, 6, 0], "left": [-7, 6, 20], "right": [7, 6, -20], "front": [0, -8, 0],
             "back": [0, 10, 0], "far_left": [-16, 4, 30], "far_right": [16, 4, -30], "door": [0, -18, 0],
             "swing": [-12, 9.5, 0], "slide": [12, 6, 0]}
    for i, (x, y) in enumerate(((-42, -30), (42, -30), (-44, 30), (44, 30), (0, -34), (-24, -36), (24, -36))):
        parts += P.tree(x, y, 0.85, seed + 50 + i)
    parts += P.bench(16, -10, 0) + P.bench(-34, 0, 90) + P.bench(34, 0, 270)
    parts += citygen.surround(parts, [-40, -40, 40, 12], 50.0, -46.0, (-180, 180), seed + 15,
                              kinds=["house", "apartment", "shop"], skyline_floors=(5, 9))
    return _loc("playground", False, parts, [], _day_sky(), [-22, -16, 22, 10], [-40, -40, 40, 12, 3, 24],
                marks, "Playground")


LOCATIONS = {
    "city": city, "suburb": suburb, "school": school, "classroom": classroom, "bedroom": bedroom,
    "living_room": living_room, "hospital": hospital, "supermarket": supermarket, "prison": prison,
    "police": police, "park": park, "playground": playground, "office": office, "lab": lab,
    "mansion": mansion, "vault": vault, "poor_district": poor_district, "hideout": hideout, "bunker": bunker,
}

LOCATION_ALIASES = {
    "street": "city", "downtown": "city", "neighborhood": "suburb", "house": "suburb", "home": "living_room",
    "hallway": "school", "class": "classroom", "room": "bedroom", "kitchen": "living_room",
    "store": "supermarket", "shop": "supermarket", "jail": "prison", "police_station": "police",
    "work": "office", "laboratory": "lab", "villa": "mansion", "bank": "vault", "bank_vault": "vault", "slum": "poor_district",
    "ghetto": "poor_district", "base": "hideout", "shelter": "bunker", "garden": "park",
}


def get_location(name: str, seed: int = 0) -> dict:
    name = LOCATION_ALIASES.get(name, name)
    if name not in LOCATIONS:
        name = "city"
    return LOCATIONS[name](seed)


def place(loc: dict, ox: float, oy: float = 0.0) -> dict:
    """Return a copy of loc translated by (ox, oy)."""
    L = copy.deepcopy(loc)
    for part in L["parts"]:
        part["p"][0] += ox
        part["p"][1] += oy
    for li in L["lights"]:
        li["p"][0] += ox
        li["p"][1] += oy
    b = L["bounds"]
    L["bounds"] = [b[0] + ox, b[1] + oy, b[2] + ox, b[3] + oy]
    c = L["cam"]
    L["cam"] = [c[0] + ox, c[1] + oy, c[2] + ox, c[3] + oy, c[4], c[5]]
    L["marks"] = {k: [v[0] + ox, v[1] + oy, *v[2:]] for k, v in L["marks"].items()}
    L["origin"] = [ox, oy]
    return L


def obstacles(loc: dict, min_top: float = 0.4, max_bottom: float = 3.5):
    """Axis-aligned 2D footprints [xmin, ymin, xmax, ymax] of solid parts."""
    import math
    out = []
    for p in loc["parts"]:
        solid = p.get("solid")
        if solid is False or p.get("tag") in ("floor", "ceiling", "rug", "road", "sidewalk"):
            continue
        if p["t"] in ("box", "wedge"):
            sx, sy, sz = p["s"]
        elif p["t"] == "cyl":
            sx = sy = 2 * p["r"]
            sz = p["h"]
        elif p["t"] == "sphere":
            sx = sy = sz = 2 * p["r"]
        else:
            continue
        rot = p.get("rot", [0, 0, 0])
        if abs(rot[0]) > 45 or abs(rot[1]) > 45:   # lying cylinders etc.
            sx, sz = max(sx, sz), min(sx, sz)
        bottom = p["p"][2] - sz / 2
        top = p["p"][2] + sz / 2
        if top < min_top or bottom > max_bottom:
            continue
        yaw = math.radians(rot[2])
        c, s = abs(math.cos(yaw)), abs(math.sin(yaw))
        ex, ey = (sx * c + sy * s) / 2, (sx * s + sy * c) / 2
        out.append([p["p"][0] - ex, p["p"][1] - ey, p["p"][0] + ex, p["p"][1] + ey, bottom, top])
    return out
