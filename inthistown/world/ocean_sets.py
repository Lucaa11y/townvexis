"""In This World asset library: the OCEAN ABOVE THE SKY world (reusable for any "sea / sky / flood" film).

Sets (sets_v5 contract {name, origin, parts, objects, lights, worlds, marks}):
* `sky_city`       - a dense Roblox city under a sky made of water: semi-transparent ocean surface at
                     SURF (does not cast shadows), ripple bands, cloud deck below it, fish schools in it,
                     towers with flying-boat docks, rooftop funnels + tanks, water towers, nets strung
                     between towers.  Dynamic objects: whales, sharks, a falling fish, sky boats with
                     dropping nets, crack segments, waterfall columns + splash rings, a rising flood
                     plane, car rafts, houses on barrels, a pontoon road.
* `floating_world` - the shared world afterwards: endless water, floating city islands on barrels,
                     half-sunken old towers, bridges, boats, whales carrying people, shark couriers,
                     golden light and an EMPTY sky (the ocean is gone from above).

Reusable models: whale, shark, fish, sky_boat, steel_umbrella, funnel_roof, water_tower, sky_tower,
rope_net, crack_segment, waterfall, splash_ring, flood_plane, car_raft, house_raft, pontoon_road,
floating_island.  Coordinates in studs, +x = avenue direction.  Object parts are LOCAL to the pivot.
"""
from __future__ import annotations

import math
import random

from . import citygen as C
from . import models_v5 as M
from .props import Prop

SURF = 150.0           # height of the ocean's underside above the city
FLOAT_X = 3000.0       # origin of the floating_world set

OCEAN_MOODS = {
    # daylight filtered through the ocean overhead: teal sky, warm low horizon, soft sun
    "ocean_day": {"type": "sky", "top": "#1d6fa3", "horizon": "#ffe2b8", "strength": 1.0,
                  "sun": {"dir": [-45, 0, 52], "energy": 4.4, "color": "#fff2d6"}},
    # the morning of the crack: colder, darker water light, white crack glow
    "ocean_crack": {"type": "sky", "top": "#0d3552", "horizon": "#a9c6d8", "strength": 0.8,
                    "sun": {"dir": [-40, 0, 60], "energy": 3.3, "color": "#d9ecff"}},
    # the new shared world: golden hour over open water, an empty sky
    "floating_gold": {"type": "sky", "top": "#3f8fe0", "horizon": "#ffc77a", "strength": 1.1,
                      "sun": {"dir": [-70, 0, 26], "energy": 4.6, "color": "#ffd9a0"}},
}

WHALE_COLS = [("#3d5a80", "#dfe9f3"), ("#476c9b", "#e8eef6"), ("#2f4b6e", "#d6e2ee")]
BOAT_WOOD = ["#9c6b3f", "#b07a45", "#8a5a33"]
ROOF_TANKS = ["#c0392b", "#2980b9", "#16a085", "#f39c12", "#8e44ad"]


def _o(parts, dz=0.0, dx=0.0, dy=0.0):
    out = []
    for p in parts:
        q = dict(p)
        q["p"] = [p["p"][0] + dx, p["p"][1] + dy, p["p"][2] + dz]
        out.append(q)
    return out


def _nosh(parts):
    for p in parts:
        p["noshadow"] = True
        p["solid"] = False
    return parts


# ============================================================================== CREATURES
def whale(oid, x, y, z, yaw=0.0, s=1.0, seed=0, riders_deck=False):
    """Friendly Roblox whale (head +x).  Returns [body, tail] objects; tail pivot = 'oid_tail' (beat: ry)."""
    r = random.Random(seed)
    body, belly = WHALE_COLS[seed % len(WHALE_COLS)]
    p = Prop(0, 0, 0)
    p.sphere(10 * s, (0, 0, 0), body, "plastic", sc=[2.6, 1.0, 0.9], seg=32)
    p.sphere(9.4 * s, (2 * s, 0, -3.2 * s), belly, "plastic", sc=[2.4, 0.92, 0.62], seg=28)
    for k in range(7):                                               # throat grooves
        p.box((26 * s, 0.35 * s, 0.35 * s), (4 * s, (-4.5 + k * 1.5) * s, -8.4 * s), "#b9c8d6", solid=False)
    for sy in (-1, 1):                                               # eyes + pupils + smile
        p.sphere(1.9 * s, (17 * s, sy * 7.3 * s, 0.5 * s), "#ffffff", solid=False)
        p.sphere(1.05 * s, (18.1 * s, sy * 8.4 * s, 0.6 * s), "#111111", solid=False)
        p.box((9 * s, 2.2 * s, 6 * s), (-1 * s, sy * 9.6 * s, -3.5 * s), body, rot=(sy * 28, 20, sy * 18),
              solid=False)                                           # pectoral fins
    p.box((8 * s, 0.6 * s, 0.6 * s), (20 * s, 0, -2.6 * s), "#1d2b3d", rot=(0, 0, 0), solid=False)
    p.wedge((6 * s, 1.2 * s, 3.5 * s), (-10 * s, 0, 8.6 * s), body, rot=(0, 0, 90), solid=False)
    for k in range(9):                                               # barnacles
        a = r.uniform(-0.8, 0.8)
        p.sphere(r.uniform(0.5, 0.9) * s, (r.uniform(-6, 12) * s, math.sin(a) * 8 * s, math.cos(a) * 8.2 * s),
                 "#d6d0c4", solid=False)
    if riders_deck:                                                  # saddle "bus" deck for passengers
        p.box((18 * s, 9 * s, 0.8 * s), (0, 0, 9.1 * s), "#c0392b", "wood", solid=False)
        p.box((18.4 * s, 9.4 * s, 0.5 * s), (0, 0, 8.6 * s), "#f1c40f", solid=False)
        for sy in (-1, 1):
            p.box((18 * s, 0.4 * s, 1.6 * s), (0, sy * 4.7 * s, 10.2 * s), "#f1c40f", "metal", solid=False)
        p.text("BUS 7", 1.8 * s, (0, -5.0 * s, 10.6 * s), "#ffffff", rot=(90, 0, 0), glow=1.2, solid=False)
    t = Prop(0, 0, 0)
    t.sphere(5.5 * s, (-5 * s, 0, 0), body, sc=[1.6, 0.8, 0.7], solid=False)
    for sy in (-1, 1):
        t.box((7 * s, 9 * s, 1.2 * s), (-12 * s, sy * 5.5 * s, 0), body, rot=(0, 0, sy * 22), solid=False)
    return [M.obj(oid, (x, y, z), p.parts, rot=(0, 0, yaw), kind="whale", scale_s=s),
            M.obj(oid + "_tail", (-24 * s, 0, 0), t.parts, parent=oid, kind="tail")]


def shark(oid, x, y, z, yaw=0.0, s=1.0, courier=False):
    """Roblox shark (head +x).  courier=True: delivery cap + parcel (the new world's delivery driver)."""
    p = Prop(0, 0, 0)
    p.sphere(5 * s, (0, 0, 0), "#7f8fa6", sc=[2.6, 0.85, 0.85], seg=28)
    p.sphere(4.6 * s, (1 * s, 0, -1.6 * s), "#eef2f5", sc=[2.3, 0.78, 0.55], seg=24)
    p.wedge((5 * s, 0.8 * s, 6 * s), (-1 * s, 0, 5.6 * s), "#6c7a89", rot=(0, 0, 90), solid=False)
    p.wedge((5 * s, 0.8 * s, 6 * s), (-14.5 * s, 0, 2.6 * s), "#6c7a89", rot=(0, -30, 90), solid=False)
    p.wedge((5 * s, 0.8 * s, 5 * s), (-14.5 * s, 0, -2.0 * s), "#6c7a89", rot=(180, 30, 90), solid=False)
    for sy in (-1, 1):
        p.sphere(0.9 * s, (9.5 * s, sy * 3.2 * s, 1.0 * s), "#111111", solid=False)
        p.box((5 * s, 1.0 * s, 3.2 * s), (0, sy * 4.6 * s, -1.6 * s), "#6c7a89", rot=(sy * 40, 15, sy * 20),
              solid=False)
    for k in range(6):                                               # friendly tooth row
        p.box((0.7 * s, 0.4 * s, 0.7 * s), (11 * s, (-2 + k * 0.8) * s, -1.4 * s), "#ffffff", solid=False)
    if courier:
        p.cyl(2.8 * s, 1.6 * s, (5 * s, 0, 4.4 * s), "#e74c3c", solid=False)
        p.box((3.4 * s, 4.2 * s, 0.4 * s), (8.4 * s, 0, 3.8 * s), "#e74c3c", solid=False)
        p.box((5 * s, 4 * s, 3.6 * s), (-4 * s, 0, 6.2 * s), "#c69c6d", "fabric", solid=False)
        p.box((5.1 * s, 0.6 * s, 3.7 * s), (-4 * s, 0, 6.2 * s), "#e74c3c", solid=False)
        p.text("FAST FIN", 0.9 * s, (-4 * s, -2.1 * s, 6.3 * s), "#ffffff", rot=(90, 0, 0), glow=1.0, solid=False)
    return M.obj(oid, (x, y, z), p.parts, rot=(0, 0, yaw), kind="shark")


def fish(oid, x, y, z, yaw=0.0, s=1.0, color="#ff8c1a"):
    p = Prop(0, 0, 0)
    p.sphere(1.0 * s, (0, 0, 0), color, sc=[1.7, 0.7, 1.1], solid=False)
    p.wedge((1.4 * s, 0.3 * s, 1.8 * s), (-2.1 * s, 0, 0), color, rot=(0, 90, 90), solid=False)
    for sy in (-1, 1):
        p.sphere(0.28 * s, (1.1 * s, sy * 0.55 * s, 0.25 * s), "#111111", solid=False)
    p.box((0.4 * s, 0.75 * s, 1.6 * s), (0.2 * s, 0, 0), "#ffffff", solid=False)
    return M.obj(oid, (x, y, z), p.parts, rot=(0, 0, yaw), kind="fish")


def fish_school(cx, cy, cz, n=18, spread=26.0, seed=0, cols=("#ff8c1a", "#ffd23f", "#4cc9f0", "#f72585")):
    """Static school of fish INSIDE the sky ocean (parts, world coords, no shadow)."""
    r = random.Random(seed)
    out = []
    yaw = r.uniform(0, 360)
    for k in range(n):
        f = fish("tmp", 0, 0, 0, 0, r.uniform(1.4, 2.2), r.choice(cols))
        a = math.radians(yaw)
        dx, dy = r.uniform(-spread, spread), r.uniform(-spread * 0.5, spread * 0.5)
        x, y = cx + dx * math.cos(a) - dy * math.sin(a), cy + dx * math.sin(a) + dy * math.cos(a)
        z = cz + r.uniform(-3, 5)
        for q in f["parts"]:
            q = dict(q)
            lx, ly = q["p"][0], q["p"][1]
            q["p"] = [x + lx * math.cos(a) - ly * math.sin(a), y + lx * math.sin(a) + ly * math.cos(a), z + q["p"][2]]
            q["rot"] = [*(q.get("rot") or [0, 0, 0])[:2], (q.get("rot") or [0, 0, 0])[2] + yaw]
            out.append(q)
    return _nosh(out)


# ============================================================================== SKY OCEAN
def sky_ocean(cx, cy, size=3200.0, z=SURF, seed=7):
    """The ocean overhead: a semi-transparent surface seen from below + ripple bands + a deep layer +
    kelp, coral and fish schools inside it.  Nothing of it casts a shadow (the city stays sunny)."""
    r = random.Random(seed)
    # seen from BELOW the surface is in its own shade: self-lit (emit) water keeps the sky bright ocean-blue
    out = [{"t": "box", "s": [size, size, 1.2], "p": [cx, cy, z], "c": "#3fb8ff", "m": "emit", "glow": 0.55,
            "alpha": 0.5, "bevel": 0},
           {"t": "box", "s": [size, size, 1.0], "p": [cx, cy, z + 46], "c": "#1677d8", "m": "emit", "glow": 0.62,
            "alpha": 0.95, "bevel": 0}]
    for k in range(70):                                                # caustic ripple bands (light)
        out.append({"t": "box", "s": [r.uniform(40, 140), r.uniform(1.2, 3.0), 0.3],
                    "p": [cx + r.uniform(-500, 500), cy + r.uniform(-500, 500), z - 0.9], "c": "#bff3ff",
                    "m": "emit", "glow": 0.55, "alpha": 0.4, "rot": [0, 0, r.uniform(-40, 40)], "bevel": 0})
    for k in range(40):                                                # darker wave troughs
        out.append({"t": "sphere", "r": r.uniform(18, 34), "sc": [3.0, 1.0, 0.12],
                    "p": [cx + r.uniform(-520, 520), cy + r.uniform(-520, 520), z + 1.6], "c": "#2a9be8",
                    "m": "emit", "glow": 0.45, "alpha": 0.55, "seg": 16, "rot": [0, 0, r.uniform(0, 180)]})
    for k in range(24):                                                # kelp hanging from the deep layer
        x, y = cx + r.uniform(-420, 420), cy + r.uniform(-420, 420)
        h = r.uniform(14, 30)
        out.append({"t": "box", "s": [1.6, 1.6, h], "p": [x, y, z + 46 - h / 2], "c": r.choice(["#2f9e44", "#5c940d"]),
                    "m": "plastic", "rot": [r.uniform(-12, 12), r.uniform(-12, 12), 0], "bevel": 0.3})
    for k in range(10):
        out += fish_school(cx + r.uniform(-380, 380), cy + r.uniform(-380, 380), z + r.uniform(8, 26),
                           n=r.randint(10, 18), seed=seed * 31 + k)
    return _nosh(out)


def cloud_deck(cx, cy, n=26, radius=520.0, z0=104.0, z1=128.0, seed=3, keep_clear=None):
    """Fluffy Roblox clouds BELOW the ocean (they hide the gap between towers and the surface)."""
    r = random.Random(seed)
    out = []
    for k in range(n):
        for _ in range(20):
            x, y = cx + r.uniform(-radius, radius), cy + r.uniform(-radius, radius)
            if not keep_clear or not (keep_clear[0] < x < keep_clear[2] and keep_clear[1] < y < keep_clear[3]):
                break
        z = r.uniform(z0, z1)
        for j in range(r.randint(3, 6)):
            out.append({"t": "sphere", "r": r.uniform(7, 14), "p": [x + r.uniform(-16, 16), y + r.uniform(-8, 8),
                                                                    z + r.uniform(-2, 4)],
                        "c": r.choice(["#ffffff", "#f4f8ff", "#e8f1ff"]), "m": "plastic", "alpha": 0.93, "seg": 16,
                        "sc": [1.4, 1.0, 0.7]})
    return _nosh(out)


# ============================================================================== CITY DETAIL
def funnel_roof(x, y, z, r_=6.0, color="#f39c12"):
    """Giant rooftop funnel that catches the salt water drips (bowl + water disc + down pipe)."""
    p = Prop(x, y, tag="funnel")
    p.add("hemi", (0, 0, z + r_ * 0.75), color, "metal", r=r_, rot=(0, 90, 0), sc=[1.0, 1.0, 0.75], seg=32)
    p.cyl(r_ * 0.86, 0.3, (0, 0, z + r_ * 0.76), "#3aa0d8", "water", solid=False)
    p.cyl(r_ * 1.02, 0.6, (0, 0, z + r_ * 0.78), "#d35400", "metal", solid=False)
    p.cyl(0.9, r_ * 0.8, (0, 0, z + r_ * 0.2), "#7f8c8d", "metal", solid=False)
    for a in (0, 120, 240):
        p.box((0.5, 0.5, r_ * 0.9), (math.cos(math.radians(a)) * r_ * 0.7, math.sin(math.radians(a)) * r_ * 0.7,
                                     z + r_ * 0.4), "#555c63", "metal", solid=False)
    return p.parts


def water_tower(x, y, z, color="#c0392b"):
    p = Prop(x, y, tag="wtower")
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.cyl(0.35, 7, (sx * 2.6, sy * 2.6, z + 3.5), "#5b4636", "wood", solid=False)
    p.cyl(3.8, 6, (0, 0, z + 10), color, "wood")
    p.cyl(4.0, 0.4, (0, 0, z + 8.4), "#2d3436", "metal", solid=False)
    p.cyl(4.0, 0.4, (0, 0, z + 11.6), "#2d3436", "metal", solid=False)
    p.cyl(4.2, 1.6, (0, 0, z + 13.8), "#7b4a26", "wood", solid=False)
    return p.parts


def sky_tower(x, y, h, w=22.0, d=20.0, color="#e8d5b7", seed=0, dock=None, funnel=True, sign=None):
    """Tall tower with window bands, a rooftop funnel/tank and (dock=+1/-1) a flying-boat dock on the
    +y / -y side at the top (platform, railings, mooring posts, crane).  Returns (parts, dock_point)."""
    r = random.Random(seed)
    p = Prop(x, y, tag="building")
    p.box((w, d, h), (0, 0, h / 2), color, "plastic", bevel=0.25)
    trim = M._shade(color, 0.72)
    for f in range(int(h // 7)):                                      # window bands (cheap, reads as floors)
        z = 6 + f * 7
        if z > h - 3:
            break
        for sy in (-1, 1):
            p.box((w - 3, 0.3, 3.2), (0, sy * (d / 2 + 0.1), z), "#9fd3ff", "glass", solid=False, bevel=0)
        for sx in (-1, 1):
            p.box((0.3, d - 3, 3.2), (sx * (w / 2 + 0.1), 0, z), "#9fd3ff", "glass", solid=False, bevel=0)
        p.box((w + 0.6, d + 0.6, 0.6), (0, 0, z + 2.4), trim, solid=False, bevel=0)
    p.box((w + 1.4, d + 1.4, 1.4), (0, 0, h + 0.7), trim, solid=False)
    parts = p.parts
    if funnel:
        parts += funnel_roof(x - w * 0.18, y, h + 1.4, min(w, d) * 0.36, r.choice(["#f39c12", "#e67e22", "#f1c40f"]))
        parts += water_tower(x + w * 0.3, y + d * 0.22, h + 1.4, r.choice(ROOF_TANKS))
    if sign:
        q = Prop(x, y, tag="sign")
        q.box((w * 0.8, 0.6, 4.4), (0, -d / 2 - 0.5, h - 4), "#1e272e", solid=False)
        q.text(sign, 2.4, (0, -d / 2 - 0.9, h - 4.1), "#ffd23f", rot=(90, 0, 0), glow=1.6, solid=False)
        parts += q.parts
    dock_pt = None
    if dock:
        sy = dock
        q = Prop(x, y, tag="dock")
        zz = h - 6
        q.box((w + 4, 16, 1.2), (0, sy * (d / 2 + 8), zz), "#8a5a33", "wood", bevel=0.15)
        for k in range(int((w + 4) / 3)):                              # planks
            q.box((0.2, 15.6, 1.25), (-w / 2 - 2 + 1.5 + k * 3, sy * (d / 2 + 8), zz + 0.01), "#6e4423", "wood",
                  solid=False, bevel=0)
        for sx in (-1, 1):                                             # support struts
            q.box((1, 1, 12), (sx * (w / 2 - 1), sy * (d / 2 + 6), zz - 6), "#555c63", "metal", rot=(sy * 35, 0, 0),
                  solid=False)
        for k in range(6):                                             # railing + mooring posts
            q.cyl(0.25, 3, (-w / 2 + k * w / 5, sy * (d / 2 + 16), zz + 1.5), "#f1c40f", "metal", solid=False)
        q.box((w + 4, 0.3, 0.3), (0, sy * (d / 2 + 16), zz + 3), "#f1c40f", "metal", solid=False)
        q.cyl(0.8, 4, (w / 2 - 2, sy * (d / 2 + 14), zz + 2), "#2d3436", "metal", solid=False)
        q.box((0.8, 12, 0.8), (w / 2 - 2, sy * (d / 2 + 18), zz + 4), "#e67e22", "metal", solid=False)    # crane
        q.box((10, 0.5, 0.5), (0, sy * (d / 2 + 1), zz + 9), "#2d3436", "metal", solid=False)
        q.text("SKY DOCK", 1.8, (0, sy * (d / 2 + 0.4), zz + 6), "#ffffff", rot=(90, 0, 0 if sy < 0 else 180),
               glow=1.3, solid=False)
        parts += q.parts
        dock_pt = (x, y + sy * (d / 2 + 8), zz + 0.6)
    return parts, dock_pt


def rope_net(a, b, z_top, sag=10.0, rows=6, cols=14, color="#d9b97a"):
    """Fishing net strung between two points (a, b = (x, y)) at height z_top: rope lattice + floats."""
    ax, ay = a
    bx, by = b
    L = math.hypot(bx - ax, by - ay)
    yaw = math.degrees(math.atan2(by - ay, bx - ax))
    p = Prop(ax, ay, yaw, tag="net")
    for i in range(cols + 1):
        u = i / cols
        dz = -sag * 4 * u * (1 - u)
        p.box((0.25, 0.25, rows * 2.0), (u * L, 0, z_top + dz - rows), color, "fabric", solid=False, bevel=0)
    for j in range(rows + 1):
        for i in range(cols):
            u0, u1 = i / cols, (i + 1) / cols
            z0 = z_top - sag * 4 * u0 * (1 - u0) - j * 2.0
            z1 = z_top - sag * 4 * u1 * (1 - u1) - j * 2.0
            seg = math.hypot(L / cols, z1 - z0)
            p.box((seg, 0.22, 0.22), ((u0 + u1) / 2 * L, 0, (z0 + z1) / 2), color, "fabric",
                  rot=(0, -math.degrees(math.atan2(z1 - z0, L / cols)), 0), solid=False, bevel=0)
    for i in range(0, cols + 1, 2):                                   # orange floats along the top rope
        u = i / cols
        p.sphere(0.8, (u * L, 0, z_top - sag * 4 * u * (1 - u) + 0.4), "#ff7f11", solid=False)
    for k in range(5):                                                # caught fish in the net
        u = 0.2 + k * 0.15
        p.sphere(0.9, (u * L, 0.3, z_top - sag * 4 * u * (1 - u) - rows * 1.6), ["#ff8c1a", "#ffd23f", "#4cc9f0"][k % 3],
                 sc=[1.7, 0.7, 1.0], solid=False)
    return p.parts


# ============================================================================== DYNAMIC PROPS
def sky_boat(oid, x, y, z, yaw=0.0, color=None, name="SALTY"):
    """Flying wooden fishing boat (bow +x): hull, cabin, two rotor pods (children 'oid_r0/1', spin rz),
    crane with a net bag (child 'oid_net', pivot at the crane tip: scale sz 0.05 -> 1 = net drops)."""
    color = color or BOAT_WOOD[0]
    p = Prop(0, 0, 0)
    p.box((20, 8, 3), (0, 0, 0), color, "wood", bevel=0.3)
    p.wedge((6, 8, 3), (12.8, 0, 0), color, "wood", rot=(0, 0, 90))
    p.box((20.4, 8.4, 0.6), (0, 0, 1.6), "#f1c40f", "wood", solid=False)
    p.box((21, 0.5, 0.8), (0, -4.3, -0.6), "#ffffff", solid=False)
    p.box((21, 0.5, 0.8), (0, 4.3, -0.6), "#ffffff", solid=False)
    p.box((6, 6, 4), (-5, 0, 3.6), "#ecf0f1", "plastic", bevel=0.2)                   # cabin
    p.box((6.4, 6.4, 0.6), (-5, 0, 5.9), "#c0392b", solid=False)
    for sy in (-1, 1):
        p.box((3.6, 0.2, 1.8), (-5, sy * 3.05, 3.9), "#9fd3ff", "glass", solid=False)
    p.text(name, 1.3, (2, -4.35, 0.1), "#ffffff", rot=(90, 0, 0), glow=1.0, solid=False)
    for sy in (-1, 1):                                                                  # outriggers + pods
        p.box((2, 7, 1), (-1, sy * 7, 1.0), "#555c63", "metal", solid=False)
        p.cyl(2.2, 3.2, (-1, sy * 11, 1.0), "#2d3436", "metal", solid=False)
        p.cyl(2.4, 0.5, (-1, sy * 11, 2.8), "#f39c12", "metal", solid=False)
    p.box((0.7, 0.7, 9), (6, 0, 6), "#555c63", "metal", solid=False)                    # crane mast
    p.box((0.7, 7, 0.7), (6, 3.2, 10.3), "#e67e22", "metal", solid=False)               # crane arm (+y)
    objs = [M.obj(oid, (x, y, z), p.parts, rot=(0, 0, yaw), kind="boat")]
    for k, sy in enumerate((-1, 1)):
        rp = Prop(0, 0, 0)
        for a in (0, 90):
            rp.box((7.5, 0.9, 0.2), (0, 0, 0), "#dfe6e9", "metal", rot=(0, 0, a), solid=False)
        rp.cyl(0.5, 0.6, (0, 0, 0.2), "#2d3436", "metal", solid=False)
        objs.append(M.obj(f"{oid}_r{k}", (-1, sy * 11, 3.4), rp.parts, parent=oid, kind="rotor"))
    nt = Prop(0, 0, 0)
    nt.box((0.25, 0.25, 12), (0, 0, 6), "#d9b97a", "fabric", solid=False, bevel=0)       # rope (goes UP)
    for i in range(8):                                                                  # net bag (cone of rings)
        a = i / 8 * 2 * math.pi
        nt.box((0.22, 0.22, 7), (math.cos(a) * 2.2, math.sin(a) * 2.2, 15.5), "#d9b97a", "fabric", solid=False,
               bevel=0, rot=(math.sin(a) * 14, -math.cos(a) * 14, 0))
    for j in range(4):
        nt.cyl(1.2 + j * 0.6, 0.25, (0, 0, 12.5 + j * 2.0), "#d9b97a", "fabric", solid=False)
    nt.sphere(0.7, (0, 0, 19.2), "#ff7f11", solid=False)
    objs.append(M.obj(f"{oid}_net", (6, 6.4, 10.3), nt.parts, parent=oid, kind="net"))
    return objs


def steel_umbrella(oid, x, y, z, color="#b8c2cc"):
    """Steel umbrella (pivot at the handle): dome, ribs, rivets, a dent sticker."""
    p = Prop(0, 0, 0)
    p.cyl(0.18, 4.2, (0, 0, 2.1), "#555c63", "metal", solid=False)
    p.box((0.8, 0.25, 0.25), (0.35, 0, 0.1), "#555c63", "metal", solid=False)
    p.add("hemi", (0, 0, 4.0), color, "metal", r=3.4, rot=(0, -90, 0), sc=[1.0, 1.0, 0.55], seg=24)
    for a in range(0, 360, 45):
        p.box((3.5, 0.14, 0.14), (math.cos(math.radians(a)) * 1.7, math.sin(math.radians(a)) * 1.7, 5.2),
              "#7f8c8d", "metal", rot=(0, -28, a), solid=False, bevel=0)
    p.sphere(0.32, (0, 0, 5.95), "#2d3436", "metal", solid=False)
    return M.obj(oid, (x, y, z), p.parts, kind="umbrella")


def crack_segment(oid, a, b, z=SURF - 0.8, w=2.4, branch_seed=None):
    """One glowing piece of the crack across the sky ocean (from a to b, pivot at a: sx 0 -> 1 = it rips)."""
    ax, ay = a
    bx, by = b
    L = math.hypot(bx - ax, by - ay)
    yaw = math.degrees(math.atan2(by - ay, bx - ax))
    p = Prop(0, 0, 0)
    p.box((L, w * 2.6, 0.5), (L / 2, 0, 0.3), "#0a2238", "plastic", solid=False, bevel=0)
    p.box((L, w, 0.4), (L / 2, 0, -0.1), "#e9fbff", "emit", glow=3.2, solid=False, bevel=0)
    p.box((L, w * 0.4, 0.4), (L / 2, 0, -0.3), "#ffffff", "emit", glow=5.0, solid=False, bevel=0)
    if branch_seed is not None:
        r = random.Random(branch_seed)
        for k in range(2):
            u = r.uniform(0.25, 0.8)
            bl = r.uniform(10, 24)
            ang = r.choice((-1, 1)) * r.uniform(30, 60)
            ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
            p.box((bl, w * 0.5, 0.4), (u * L + ca * bl / 2, sa * bl / 2, -0.15), "#d6f6ff", "emit", glow=2.4,
                  rot=(0, 0, ang), solid=False, bevel=0)
    return M.obj(oid, (ax, ay, z), _nosh(p.parts), rot=(0, 0, yaw), kind="crack")


def waterfall(oid, x, y, top=SURF, r_=11.0, seed=0):
    """Falling column of ocean (pivot at the TOP: sz 0 -> 1 = the water reaches the ground)."""
    rr = random.Random(seed)
    p = Prop(0, 0, 0)
    p.cyl(r_, top, (0, 0, -top / 2), "#3fa3dc", "water", alpha=0.88, seg=28)
    p.cyl(r_ * 0.7, top, (0, 0, -top / 2), "#a6e3ff", "emit", glow=0.5, alpha=0.5, seg=20)
    for k in range(14):                                                # white streaks
        a = rr.uniform(0, 2 * math.pi)
        h = rr.uniform(top * 0.2, top * 0.6)
        p.box((0.8, 0.8, h), (math.cos(a) * (r_ + 0.2), math.sin(a) * (r_ + 0.2), -rr.uniform(h / 2, top - h / 2)),
              "#ffffff", "emit", glow=0.9, alpha=0.75, solid=False, bevel=0)
    p.cyl(r_ * 1.5, 2.0, (0, 0, -0.5), "#e9fbff", "emit", glow=1.4, alpha=0.7, seg=28)     # torn edge at the top
    return M.obj(oid, (x, y, top), _nosh(p.parts), kind="waterfall")


def splash_ring(oid, x, y, z=0.0, r_=11.0, seed=0):
    """Foam crown where a waterfall hits the street (pivot on the ground, scale in xyz)."""
    rr = random.Random(seed)
    p = Prop(0, 0, 0)
    for k in range(16):
        a = k / 16 * 2 * math.pi
        rad = r_ * rr.uniform(1.0, 1.6)
        p.sphere(rr.uniform(3, 6), (math.cos(a) * rad, math.sin(a) * rad, rr.uniform(1, 5)),
                 rr.choice(["#ffffff", "#e9fbff", "#d1f2ff"]), alpha=0.9, seg=12, solid=False)
    p.cyl(r_ * 2.0, 0.6, (0, 0, 0.3), "#ffffff", "emit", glow=0.8, alpha=0.6, seg=28, solid=False)
    return M.obj(oid, (x, y, z), _nosh(p.parts), kind="splash")


def flood_plane(oid, cx, cy, size=1400.0, color="#2f8fd0"):
    """Flood water: its TOP is at the pivot height (drive z to raise the water)."""
    p = Prop(0, 0, 0)
    p.box((size, size, 4), (0, 0, -2), color, "water", alpha=0.9, bevel=0)
    rr = random.Random(5)
    for k in range(90):                                                # floating foam / debris
        p.box((rr.uniform(2, 7), rr.uniform(0.6, 2), 0.2), (rr.uniform(-260, 260), rr.uniform(-160, 160), 0.1),
              rr.choice(["#ffffff", "#e9fbff"]), alpha=0.7, rot=(0, 0, rr.uniform(0, 180)), solid=False, bevel=0)
    return M.obj(oid, (cx, cy, -6.0), _nosh(p.parts), kind="flood")


def _barrels(p, n, length, width, z, color="#c0392b"):
    for i in range(n):
        for sy in (-1, 1):
            x = -length / 2 + (i + 0.5) * length / n
            p.cyl(1.6, width / 2 - 0.6, (x, sy * width / 4, z), color, "plastic", rot=(90, 0, 0), seg=16)
            p.cyl(1.65, 0.3, (x, sy * width / 4, z), "#2d3436", "metal", rot=(90, 0, 0), solid=False)


def car_raft(oid, x, y, z, yaw=0.0, cols=("#e74c3c", "#f1c40f"), seed=0):
    """Two cars tied onto a barrel deck (pivot at the water line)."""
    p = Prop(0, 0, 0)
    _barrels(p, 4, 22, 14, 0.4, ["#c0392b", "#2980b9", "#16a085"][seed % 3])
    p.box((23, 14, 0.8), (0, 0, 2.2), "#8a5a33", "wood", bevel=0.1)
    parts = p.parts
    parts += _o(M.parked_car(-5.5, 0, 90, cols[0]), 2.6)
    parts += _o(M.parked_car(5.5, 0, 90, cols[1]), 2.6)
    q = Prop(0, 0, 0)
    for sx in (-1, 1):                                                 # ropes tying the cars down
        q.box((0.25, 14, 0.25), (sx * 5.5, 0, 6.6), "#d9b97a", "fabric", solid=False, bevel=0)
    q.box((0.4, 0.4, 8), (10.5, 5.5, 6.2), "#6e4423", "wood", solid=False)              # flag
    q.box((0.1, 4, 2.4), (10.5, 3.4, 9.2), "#f1c40f", "fabric", solid=False)
    parts += q.parts
    return M.obj(oid, (x, y, z), parts, rot=(0, 0, yaw), kind="raft")


def house_raft(oid, x, y, z, yaw=0.0, style=3, seed=0):
    """A whole house bolted onto barrels."""
    p = Prop(0, 0, 0)
    _barrels(p, 5, 26, 20, 0.4, "#f39c12")
    p.box((27, 21, 0.9), (0, 0, 2.2), "#6e4423", "wood", bevel=0.1)
    for sx in (-1, 1):
        for sy in (-1, 1):
            p.cyl(0.6, 2.4, (sx * 12, sy * 9, 3.2), "#7f8c8d", "metal", solid=False)    # bolts
    parts = p.parts + _o(M.house(0, 0, 0, style=style, seed=seed, w=20, d=14, floors=1, garage=False, porch=False),
                         2.6)
    return M.obj(oid, (x, y, z), parts, rot=(0, 0, yaw), kind="raft")


def pontoon_road(oid, x, y, z, length=90.0, yaw=0.0):
    """A bridge turned into a floating road: road deck on a barrel row, railings, lamps."""
    p = Prop(0, 0, 0)
    _barrels(p, int(length / 7), length, 16, 0.4, "#e67e22")
    p.box((length, 16, 1.2), (0, 0, 2.2), "#7f8c8d", "concrete", bevel=0.1)
    parts = p.parts + _o(M.road(0, 0, length, 12), 2.85)
    q = Prop(0, 0, 0)
    for sy in (-1, 1):
        q.box((length, 0.5, 0.5), (0, sy * 7.6, 4.6), "#ffffff", "metal", solid=False)
        for k in range(int(length / 8) + 1):
            q.box((0.4, 0.4, 2), (-length / 2 + k * 8, sy * 7.6, 3.6), "#ffffff", "metal", solid=False)
    q.text("FLOATING ROAD", 1.6, (0, -8.0, 4.0), "#ffd23f", rot=(90, 0, 0), glow=1.2, solid=False)
    parts += q.parts
    return M.obj(oid, (x, y, z), parts, rot=(0, 0, yaw), kind="raft")


# ============================================================================== SET: SKY CITY
def sky_city(ox=0.0, oy=0.0, seed=41):
    """Dense city under the ocean.  Avenue along x at y=oy; hero towers with docks; nets; funnels.
    Camera-friendly marks: avenue, crossing, school path, plaza, rooftop, docks, waterfall spots."""
    r = random.Random(seed)
    L, Wd = 460.0, 360.0
    x0, x1, y0, y1 = ox - L / 2, ox + L / 2, oy - Wd / 2, oy + Wd / 2
    parts = C.urban_ground(ox, oy, 1600, 1600)
    plan = C.CityPlan(seed)
    plan.palette = C.PAL + ["#bde0fe", "#ffd6a5", "#caffbf"]
    av = 16.0
    parts += M.road(ox, oy, L + 400, av, crossing_at=60.0)
    parts += M.sidewalk(ox, oy + av / 2 + 3, L + 400, 6)
    parts += M.sidewalk(ox, oy - av / 2 - 3, L + 400, 6, yaw=180)
    plan.occupy(x0 - 200, oy - av / 2 - 6.5, x1 + 200, oy + av / 2 + 6.5, "street")
    cross = [ox - 140.0, ox + 60.0, ox + 200.0]
    for cx in cross:
        parts += M.road(cx, oy, Wd + 200, 12, yaw=90)
        plan.occupy(cx - 8, y0 - 100, cx + 8, y1 + 100, "street")
    # school-path plaza (kids with steel umbrellas) and a small park with a fountain
    plaza = (ox - 40.0, oy - 34.0)
    plan.occupy(plaza[0] - 22, plaza[1] - 14, plaza[0] + 22, plaza[1] + 9, "plaza")
    pz = Prop(*plaza, tag="plaza")
    pz.box((44, 23, 0.3), (0, -2.5, 0.15), "#e6d3b3", "tile", solid=False)
    parts += pz.parts + M.fountain(plaza[0], plaza[1] - 4)
    for k in range(4):
        parts += M.bench(plaza[0] - 15 + k * 10, plaza[1] - 12, 0)
    parts += M.tree(plaza[0] - 19, plaza[1] + 4, 0.8, 3, "round") + M.tree(plaza[0] + 19, plaza[1] + 4, 0.8, 4, "blossom")
    school = Prop(plaza[0] - 50, plaza[1] - 6, tag="building")                 # small school with a sign
    plan.occupy(plaza[0] - 66, plaza[1] - 20, plaza[0] - 34, plaza[1] + 9, "school")
    school.box((30, 22, 14), (0, -4, 7), "#f6c9b0", bevel=0.2)
    school.box((31, 23, 1.2), (0, -4, 14.6), "#c0392b", solid=False)
    school.text("SCHOOL", 3.0, (0, 7.2, 10.5), "#ffffff", rot=(90, 0, 180), glow=1.0, solid=False)
    for k in range(5):
        school.box((3.6, 0.3, 3.6), (-11 + k * 5.5, 7.1, 5.5), "#9fd3ff", "glass", solid=False)
    parts += school.parts + funnel_roof(plaza[0] - 50, plaza[1] - 4, 15.2, 6.5, "#f1c40f")
    # hero towers (docks face the avenue)
    hero = [(-95.0, 46.0, 118, -1, "#bde0fe", "HARBOR TOWER"), (25.0, 48.0, 104, -1, "#ffd6a5", None),
            (130.0, 52.0, 126, -1, "#e8d5b7", "NET CO."), (-60.0, -52.0, 96, 1, "#caffbf", None),
            (95.0, -54.0, 112, 1, "#f8b4a6", "SKY FISH"), (175.0, -50.0, 92, 1, "#c9b6e4", None)]
    docks = []
    for k, (hx, hy, h, side, col, sign) in enumerate(hero):
        hx, hy = ox + hx, oy + hy
        tp, dp = sky_tower(hx, hy, h, 24, 20, col, seed * 3 + k, dock=side, sign=sign)
        parts += tp
        docks.append(dp)
        plan.occupy(hx - 13, hy - 10 - (17 if side < 0 else 0), hx + 13, hy + 10 + (17 if side > 0 else 0), "tower")
    nets = [((ox - 95, oy + 58), (ox + 25, oy + 60), 100.0), ((ox + 95, oy - 66), (ox + 175, oy - 62), 88.0),
            ((ox - 60, oy - 64), (ox + 95, oy - 66), 90.0)]
    for a, b, zt in nets:
        parts += rope_net(a, b, zt, sag=12, rows=6, cols=int(math.hypot(b[0] - a[0], b[1] - a[1]) / 7))
    # dense city: street fronts on both sides, then fill, skyline rows at the back
    plan.street_front(x0, x1, oy + av / 2 + 6.5, +1, kinds=["shop", "shop", "apartment", "house"])
    plan.street_front(x0, x1, oy - av / 2 - 6.5, -1, kinds=["shop", "apartment", "shop", "house"])
    plan.fill(x0, oy + av / 2 + 6.5, x1, y1, yaw=0, cell=(24, 20))
    plan.fill(x0, y0, x1, oy - av / 2 - 6.5, yaw=180, cell=(24, 20))
    plan.skyline(x0 - 160, x1 + 160, y1 + 30, 0, rows=2, spacing=30, floors=(8, 14))
    plan.skyline(x0 - 160, x1 + 160, y0 - 30, 180, rows=2, spacing=30, floors=(8, 14))
    plan.skyline(x1 + 40, x1 + 40, oy, 90, rows=1)
    parts += plan.parts
    # rooftop funnels / tanks on the generated apartments (every roof catches the rain)
    for q in list(plan.parts):
        if q.get("tag") == "building" and q["t"] == "box" and q["s"][2] > 14 and q["s"][0] * q["s"][1] > 250:
            top = q["p"][2] + q["s"][2] / 2 + 1.2
            if r.random() < 0.7:
                parts += funnel_roof(q["p"][0] - q["s"][0] * 0.15, q["p"][1], top, min(q["s"][0], q["s"][1]) * 0.3,
                                     r.choice(["#f39c12", "#e67e22", "#f1c40f", "#d35400"]))
            if r.random() < 0.45:
                parts += water_tower(q["p"][0] + q["s"][0] * 0.28, q["p"][1] + q["s"][1] * 0.2, top,
                                     r.choice(ROOF_TANKS))
    for k in range(int(L / 24)):                                             # street furniture
        xx = x0 + 10 + k * 24
        parts += M.streetlight(xx, oy + av / 2 + 1.6, 180) + M.streetlight(xx + 12, oy - av / 2 - 1.6, 0)
        if r.random() < 0.5:
            parts += M.parked_car(xx + 6, oy + av / 2 - 2.4, 90 if k % 2 else -90,
                                  r.choice(["#e74c3c", "#f1c40f", "#ecf0f1", "#00b894", "#3498db"]), seed=k)
    parts += sky_ocean(ox, oy, z=SURF, seed=seed)
    parts += cloud_deck(ox, oy, n=30, radius=560, seed=seed + 1)
    # ---- dynamic objects
    objects = []
    whales = [("whale_a", ox + 40, oy + 10, SURF + 3, 0.0, 1.5), ("whale_b", ox - 160, oy + 120, SURF + 6, 20.0, 1.2),
              ("whale_c", ox + 220, oy - 140, SURF + 6, 160.0, 1.3)]
    for k, (wid, wx, wy, wz, yaw, s) in enumerate(whales):
        objects += whale(wid, wx, wy, wz, yaw, s, seed=k)
    objects += [shark("shark_a", ox - 80, oy - 60, SURF + 2, 30.0, 1.4), shark("shark_b", ox + 160, oy + 90, SURF + 4,
                                                                                200.0, 1.2)]
    objects.append(fish("fish_fall", ox, oy, SURF + 1, 0.0, 1.6, "#ff8c1a"))
    objects += sky_boat("boat_a", ox + 25, oy + 18, 80.0, 0.0, BOAT_WOOD[0], "SALTY")
    objects += sky_boat("boat_b", ox - 95, oy + 22, 92.0, 180.0, BOAT_WOOD[1], "REEL DEAL")
    objects += sky_boat("boat_c", ox + 130, oy + 24, 104.0, 0.0, BOAT_WOOD[2], "NET GAIN")
    for k in range(3):
        objects.append(steel_umbrella(f"umb{k}", plaza[0] + k * 4, plaza[1], 0.0))
    # crack: zig-zag across the whole sky (rips +x), each segment with branches
    rc = random.Random(seed + 9)
    pts = [(ox - 420.0, oy + 40.0)]
    while pts[-1][0] < ox + 420:
        pts.append((pts[-1][0] + rc.uniform(28, 44), oy + 40 + rc.uniform(-26, 26)))
    for k in range(len(pts) - 1):
        objects.append(crack_segment(f"crack{k:02d}", pts[k], pts[k + 1], w=4.0, branch_seed=k))
    falls = [(ox - 120.0, oy + 2.0), (ox + 20.0, oy + 30.0), (ox + 150.0, oy - 8.0), (ox - 260.0, oy + 60.0),
             (ox + 300.0, oy + 50.0), (ox + 70.0, oy + 120.0)]
    for k, (fx, fy) in enumerate(falls):
        objects.append(waterfall(f"fall{k}", fx, fy, SURF, 12.0 if k < 3 else 15.0, seed=k))
        objects.append(splash_ring(f"splash{k}", fx, fy, 0.0, 12.0, seed=k))
    objects.append(flood_plane("flood", ox, oy))
    objects += [car_raft("raft_a", ox - 30, oy - 2, 0.0, 90.0, seed=0),
                car_raft("raft_b", ox + 40, oy + 3, 0.0, 70.0, ("#3498db", "#ecf0f1"), seed=1),
                house_raft("hraft_a", ox + 10, oy - 20, 0.0, 10.0, style=2, seed=4),
                house_raft("hraft_b", ox - 70, oy + 26, 0.0, -15.0, style=6, seed=9),
                pontoon_road("pontoon", ox + 60, oy, 0.0, 120.0, 90.0)]
    marks = {"avenue": [ox, oy, 0.0], "plaza": [plaza[0], plaza[1], 0.0], "crossing": [ox + 60.0, oy, 0.0],
             "docks": docks, "falls": falls, "crack_pts": pts, "surf": SURF, "cross": cross,
             "school": [plaza[0] - 50, plaza[1] + 8, 0.0]}
    return {"name": "sky_city", "origin": [ox, oy], "parts": parts, "objects": objects, "lights": [],
            "worlds": ["ocean_day", "ocean_crack"], "marks": marks}


# ============================================================================== SET: FLOATING WORLD
def floating_island(cx, cy, r_=48.0, seed=0, kinds=None):
    """A round city island floating on a ring of barrels: deck, harbour edge, houses/shops/apartments."""
    rr = random.Random(seed)
    p = Prop(cx, cy, tag="island")
    p.cyl(r_, 4, (0, 0, 1.6), "#8a5a33", "wood", seg=48)
    p.cyl(r_ + 0.6, 0.8, (0, 0, 3.7), "#f1c40f", "wood", seg=48, solid=False)
    for k in range(int(r_ / 2.4)):                                             # barrel ring
        a = k / int(r_ / 2.4) * 2 * math.pi
        p.cyl(2.2, 5, (math.cos(a) * (r_ - 1), math.sin(a) * (r_ - 1), -0.6), rr.choice(["#c0392b", "#e67e22", "#2980b9"]),
              rot=(0, 0, 0), seg=16, solid=False)
    p.cyl(r_ - 2, 0.3, (0, 0, 3.75), "#d9cbb3", "tile", seg=48, solid=False)
    parts = p.parts
    plan = C.CityPlan(seed)
    plan.palette = C.PAL + ["#ffd6a5", "#bde0fe"]
    lim = r_ * 0.62
    plan.fill(cx - lim, cy - lim, cx + lim, cy + lim, yaw=rr.choice([0, 180]), cell=(22, 20),
              kinds=kinds or ["house", "shop", "apartment", "house"])
    parts += _o(plan.parts, 3.9)
    for k in range(6):
        a = rr.uniform(0, 2 * math.pi)
        parts += _o(M.tree(cx + math.cos(a) * (r_ - 5), cy + math.sin(a) * (r_ - 5), 0.7, seed * 10 + k, "round"), 3.9)
    for k in range(5):                                                         # lanterns on the edge
        a = k / 5 * 2 * math.pi + 0.3
        parts += _o(M.streetlight(cx + math.cos(a) * (r_ - 2), cy + math.sin(a) * (r_ - 2), math.degrees(a) + 90), 3.9)
    return parts


def floating_world(ox=FLOAT_X, oy=0.0, seed=52):
    """The new shared world: open water to the horizon, floating islands, bridges, sunken towers."""
    r = random.Random(seed)
    parts = [{"t": "box", "s": [6000, 6000, 2], "p": [ox, oy, -1.0], "c": "#2f8fd0", "m": "water", "bevel": 0}]
    for k in range(160):                                                       # sparkle / wave strips
        parts.append({"t": "box", "s": [r.uniform(8, 30), r.uniform(0.6, 1.4), 0.15],
                      "p": [ox + r.uniform(-700, 700), oy + r.uniform(-700, 700), 0.08],
                      "c": r.choice(["#ffffff", "#e9fbff", "#ffe8b0"]), "m": "emit", "glow": 0.6, "alpha": 0.6,
                      "rot": [0, 0, r.uniform(-10, 10)], "bevel": 0, "solid": False})
    islands = [(ox, oy + 60, 54, ["shop", "apartment", "house"]), (ox + 150, oy + 40, 46, None),
               (ox - 140, oy + 70, 50, None), (ox + 40, oy + 210, 60, ["apartment"]), (ox - 60, oy - 140, 44, None),
               (ox + 190, oy - 120, 42, None), (ox - 260, oy + 220, 56, ["apartment"]),
               (ox + 320, oy + 200, 58, ["apartment"])]
    for k, (ix, iy, ir, kinds) in enumerate(islands):
        parts += floating_island(ix, iy, ir, seed + k, kinds)
    bridges = [(0, 1), (0, 2), (0, 3), (1, 5), (2, 6), (1, 7)]
    for a, b in bridges:                                                        # pontoon bridges between islands
        ax, ay, ar, _ = islands[a]
        bx, by, br, _ = islands[b]
        L = math.hypot(bx - ax, by - ay) - ar - br + 6
        if L <= 4:
            continue
        ang = math.atan2(by - ay, bx - ax)
        mx = ax + math.cos(ang) * (ar - 3 + L / 2)
        my = ay + math.sin(ang) * (ar - 3 + L / 2)
        bp = Prop(mx, my, math.degrees(ang), tag="bridge")
        bp.box((L, 8, 0.8), (0, 0, 3.2), "#b07a45", "wood", bevel=0.1)
        for k in range(int(L / 6)):
            bp.cyl(1.4, 4, (-L / 2 + 3 + k * 6, 0, 1.0), "#c0392b", rot=(90, 0, 0), seg=12, solid=False)
        for sy in (-1, 1):
            bp.box((L, 0.3, 0.3), (0, sy * 4, 5.0), "#ffffff", "metal", solid=False)
        parts += bp.parts
    for k in range(6):                                                          # half-sunken old towers
        sx, sy = ox + r.uniform(-420, 420), oy + r.uniform(250, 520)
        parts += _o(M.apartment(sx, sy, r.choice([0, 180]), r.choice(C.PAL), floors=r.randint(8, 14), w=24, d=18,
                                seed=k, lod=True), -r.uniform(18, 34))
    for k in range(4):
        sx, sy = ox + r.uniform(-420, 420), oy - r.uniform(240, 420)
        parts += _o(M.apartment(sx, sy, 0, r.choice(C.PAL), floors=r.randint(6, 10), w=22, d=18, seed=40 + k,
                                lod=True), -r.uniform(14, 26))
    for k in range(12):                                                         # moored boats
        a = r.uniform(0, 2 * math.pi)
        ix, iy, ir, _ = islands[r.randrange(len(islands))]
        b = sky_boat("tmp", 0, 0, 0)[0]["parts"]
        yaw = math.degrees(a) + 90
        ca, sa = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        bx, by = ix + math.cos(a) * (ir + 12), iy + math.sin(a) * (ir + 12)
        for q in b:
            q = dict(q)
            lx, ly = q["p"][0], q["p"][1]
            q["p"] = [bx + lx * ca - ly * sa, by + lx * sa + ly * ca, q["p"][2] + 1.2]
            q["rot"] = [*(q.get("rot") or [0, 0, 0])[:2], (q.get("rot") or [0, 0, 0])[2] + yaw]
            parts.append(q)
    for k in range(26):                                                         # raft huts + buoys on the water
        hx, hy = ox + r.uniform(-320, 360), oy + r.uniform(-260, -20)
        hp = Prop(hx, hy, r.uniform(0, 360), tag="raft_hut")
        hp.box((10, 8, 0.8), (0, 0, 0.5), "#b07a45", "wood", bevel=0.1)
        for sx in (-1, 1):
            hp.cyl(1.0, 7.4, (sx * 3.4, 0, 0.0), "#e67e22", rot=(90, 0, 90), seg=12, solid=False)
        hp.box((5, 5, 4), (-1.5, 0, 3.0), r.choice(["#ffd6a5", "#bde0fe", "#caffbf", "#f8b4a6"]), bevel=0.2)
        hp.wedge((5.6, 5.6, 2), (-1.5, 0, 6.0), r.choice(["#c0392b", "#2980b9", "#16a085"]))
        hp.box((0.3, 0.3, 6), (3.5, 2.5, 3.5), "#6e4423", "wood", solid=False)
        hp.box((0.1, 2.4, 1.6), (3.5, 1.2, 6.0), r.choice(["#f1c40f", "#e74c3c", "#4cc9f0"]), "fabric", solid=False)
        parts += hp.parts
    for k in range(40):
        parts.append({"t": "sphere", "r": 1.2, "p": [ox + r.uniform(-360, 400), oy + r.uniform(-300, 0), 0.4],
                      "c": r.choice(["#ff7f11", "#ffffff", "#e74c3c"]), "m": "plastic", "solid": False})
    for k in range(10):                                                         # seagull-free empty sky: few clouds
        parts += _nosh([{"t": "sphere", "r": r.uniform(14, 26), "p": [ox + r.uniform(-900, 900), oy + r.uniform(500, 900),
                                                                       r.uniform(140, 220)],
                         "c": "#fff4e0", "m": "plastic", "alpha": 0.85, "seg": 16, "sc": [2.2, 1.0, 0.6]}])
    objects = []
    objects += whale("fwhale_a", ox + 40, oy - 30, -2.0, 90.0, 1.5, seed=0, riders_deck=True)
    objects += whale("fwhale_b", ox - 120, oy - 20, -2.5, 60.0, 1.3, seed=1, riders_deck=True)
    objects.append(shark("fshark", ox + 90, oy - 40, -0.8, 180.0, 1.3, courier=True))
    objects.append(shark("fshark_b", ox - 40, oy + 140, -0.8, 30.0, 1.1, courier=True))
    marks = {"plaza": [ox, oy + 60, 3.9], "islands": [[i[0], i[1], i[2]] for i in islands], "water": 0.0,
             "swim": [ox - 20, oy - 10, 0.0]}
    return {"name": "floating_world", "origin": [ox, oy], "parts": parts, "objects": objects, "lights": [],
            "worlds": ["floating_gold"], "marks": marks}


OCEAN_SETS = {"sky_city": sky_city, "floating_world": floating_world}
