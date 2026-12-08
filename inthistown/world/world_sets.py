"""In This World asset library (V6): mobile cities, world walls, landscapes, planet view.

Modular and reusable for future World films (masterplan sections 26-28, 36):
* `rolling_city`   - a complete, DENSE Roblox city on a giant wheeled platform (CityPlan on the deck,
                     wheel objects, engine tower, smoke stacks, rear ramp, railing). Story-neutral
                     parameters: size, palette, seed.
* `night_city`     - a second civilisation with its own architecture (tapered towers, domes, spires,
                     lantern-lit windows, neon trims, sun shields) on caterpillar treads.
* `world_wall`     - a moving wall made of layered semi-transparent slabs (darkness or light): the camera
                     can drive INTO it (fog layers), smoke crest, glowing veins / rays.
* `terrain_scroll` - landscape detail object that scrolls under a moving city (city frame = world
                     frame: the city stands still in the scene, the ground moves -> wheels turn with the
                     real distance, nothing slides).
* `rover`          - small buggy with spinning wheels, roll cage, headlight beams.
* `planet`         - stylised planet with continents, day/night shell that rotates with two mini
                     cities and the two world walls (final world-mechanics shot).
* `rolling_classroom` - complete classroom inside a moving city: windows show the landscape scrolling.

Every set returns the sets_v5 contract {name, origin, parts, objects, lights, worlds, marks}.
Coordinates: travel direction of every city is +x.  Units: studs.
"""
from __future__ import annotations

import math
import random

from . import citygen as C
from . import models_v5 as M
from .props import Prop

# ----------------------------------------------------------------------------- lighting moods
WORLD_MOODS = {
    # saturated warm day over an open plain (the day civilisation)
    "plain_day": {"type": "sky", "top": "#2a7fff", "horizon": "#ffd9a8", "strength": 1.05,
                  "sun": {"dir": [-48, 0, 58], "energy": 4.8, "color": "#fff0d0"}},
    # the light just before the darkness wall: golden-violet, long shadows
    "dusk_edge": {"type": "sky", "top": "#3b2a7a", "horizon": "#ff9a5c", "strength": 0.85,
                  "sun": {"dir": [-70, 0, 60], "energy": 3.6, "color": "#ffb070"}},
    # inside the night side: readable dark blue, cool moonlight (never pitch black)
    "deep_night": {"type": "sky", "top": "#070a24", "horizon": "#2a3270", "strength": 1.3,
                   "sun": {"dir": [-55, 0, -120], "energy": 2.4, "color": "#a9bbff"}},   # moonlit: ground readable
    # night side lit by the rising wall of sunlight (behind the night city, -x)
    "dawn_glare": {"type": "sky", "top": "#141a45", "horizon": "#ffcf73", "strength": 0.9,
                   "sun": {"dir": [-80, 0, -90], "energy": 4.5, "color": "#ffd28a"}},
    # classroom inside the rolling city: bright, warm window light
    "rolling_class": {"type": "flat", "top": "#fff6e8", "horizon": "#fff6e8", "strength": 0.42,
                      "sun": {"dir": [-50, 0, 20], "energy": 2.6, "color": "#fff0d4"}},
    # space: black sky, sun from the camera side so the whole planet reads
    "space": {"type": "sky", "top": "#010208", "horizon": "#0a0d24", "strength": 0.35,
              "sun": {"dir": [-35, 0, -150], "energy": 3.4, "color": "#fff4e0"}},
}

CITY_SPEED = 14.0          # studs per second of every rolling city over the ground


def lift(parts, dz=0.0, dx=0.0, dy=0.0):
    """Move a list of primitives (CityPlan builds at z = 0; a deck is higher)."""
    out = []
    for p in parts:
        q = dict(p)
        q["p"] = [p["p"][0] + dx, p["p"][1] + dy, p["p"][2] + dz]
        out.append(q)
    return out


def _area(x, y, z, size, energy, color="#fff1db"):
    return {"kind": "area", "p": [x, y, z], "size": size, "energy": energy, "color": color}


def _point(x, y, z, energy, color="#ffd9a0", radius=0.5):
    return {"kind": "point", "p": [x, y, z], "energy": energy, "color": color, "radius": radius}


# ============================================================================== wheels / treads
def giant_wheel(oid, parent, x, y, z, r=15.0, w=9.0, rim="#f0b429"):
    """Giant city wheel (local: axle along x before the 90 deg turn -> spin channel rx)."""
    p = Prop(0, 0, 0)
    p.cyl(r, w, (0, 0, 0), "#26272b", "plastic", rot=(0, 90, 0), seg=40)
    for k in range(20):                                   # tread blocks (show the rotation)
        a = k / 20 * 2 * math.pi
        p.box((w + 0.4, 3.0, 1.6), (0, math.cos(a) * (r + 0.3), math.sin(a) * (r + 0.3)), "#1a1b1e",
              rot=(math.degrees(a), 0, 0), solid=False)
    p.cyl(r * 0.66, w + 0.3, (0, 0, 0), "#5c6370", "metal", rot=(0, 90, 0), seg=36)
    for k in range(6):                                    # thick spokes
        p.box((w + 0.6, r * 1.25, 1.6), (0, 0, 0), rim, "metal", rot=(k * 30, 0, 0), solid=False)
    p.cyl(r * 0.2, w + 1.2, (0, 0, 0), "#d9dde3", "metal", rot=(0, 90, 0))
    for k in range(8):                                    # bolts
        a = k / 8 * 2 * math.pi
        p.cyl(0.5, w + 1.5, (0, math.cos(a) * r * 0.13, math.sin(a) * r * 0.13), "#2d3436", "metal",
              rot=(0, 90, 0), solid=False)
    # axle along world y (cities travel +x): yaw 90, the spin channel rx then turns about world +y
    return M.obj(oid, (x, y, z), p.parts, parent=parent, kind="wheel", radius=r, rot=(0, 0, 90))


def tread_unit(x, y, z, length, h=12.0, w=10.0, color="#2b2d42"):
    """Caterpillar tread (static shell + track links; the road wheels are separate wheel objects)."""
    p = Prop(x, y, tag="tread")
    p.box((length - 2 * h * 0.4, w, h * 0.55), (0, 0, z + h * 0.5), color, "metal", bevel=0.4)
    for sx in (-1, 1):
        p.cyl(h * 0.5, w, (sx * (length / 2 - h * 0.5), 0, z + h * 0.5), color, "metal", rot=(90, 0, 0), seg=28)
    n = int(length / 2.6)
    for k in range(n):                                    # links on top and bottom
        xx = -length / 2 + h * 0.5 + k * 2.6
        if abs(xx) > length / 2 - h * 0.5:
            continue
        p.box((1.8, w + 0.6, 0.9), (xx, 0, z + 0.45), "#15161c", "metal", solid=False)
        p.box((1.8, w + 0.6, 0.9), (xx, 0, z + h - 0.45), "#15161c", "metal", solid=False)
    p.box((length * 0.8, 0.6, 1.0), (0, -w / 2 - 0.3, z + h * 0.55), "#4cc9f0", "neon", glow=1.2, solid=False)
    return p.parts


# ============================================================================== DAY CITY
def rolling_city(ox=0.0, oy=0.0, L=300.0, W=150.0, deck=30.0, seed=11, wheels=5):
    """A complete dense Roblox city on a giant wheeled platform (travel +x).

    Deck streets: main avenue along x (y=0), cross streets; every block filled by CityPlan
    (houses, shops, apartments, towers in the centre).  Rear: ramp to the ground (vehicle exit) and
    an observation railing; front: prow with headlights; engine tower with smoke stacks."""
    r = random.Random(seed)
    parts, objects = [], []
    x0, x1, y0, y1 = ox - L / 2, ox + L / 2, oy - W / 2, oy + W / 2
    # ---- hull (layered plating, rivet strips, machinery under the deck)
    h = Prop(ox, oy, tag="hull")
    h.box((L, W, 7), (0, 0, deck - 3.5), "#6b7280", "metal", bevel=0.6)
    h.box((L + 2, W + 2, 1.2), (0, 0, deck - 0.6), "#4b5563", "metal", bevel=0.3)        # deck edge band
    h.box((L - 16, W - 24, 9), (0, 0, deck - 11), "#4a4f59", "metal", bevel=0.8)          # lower hull
    for k in range(int(L / 12)):                                                          # plating seams
        xx = -L / 2 + 6 + k * 12
        for sy in (-1, 1):
            h.box((0.5, 0.4, 6.6), (xx, sy * (W / 2 + 0.05), deck - 3.6), "#3f444d", "metal", solid=False)
    for sy in (-1, 1):                                                                    # warning stripes
        for k in range(int(L / 6)):
            h.box((3.0, 0.3, 1.0), (-L / 2 + 3 + k * 6, sy * (W / 2 + 0.2), deck - 6.2),
                  "#f5c400" if k % 2 else "#1e1e1e", solid=False)
    # pistons / struts down to every wheel hub
    wx = [ox - L / 2 + L * (k + 0.5) / wheels for k in range(wheels)]
    for xx in wx:
        for sy in (-1, 1):
            yy = oy + sy * (W / 2 + 5.5)
            h2 = Prop(xx, yy, tag="hull")
            h2.box((7, 3.5, deck - 15), (0, -sy * 2.0, 15 + (deck - 15) / 2 - 2), "#3a3f47", "metal")
            h2.cyl(1.4, 10, (3.5, -sy * 2.0, deck - 10), "#c9ced6", "metal", rot=(0, 25, 0))
            parts += h2.parts
    parts += h.parts
    for i, xx in enumerate(wx):
        for j, sy in enumerate((-1, 1)):
            objects.append(giant_wheel(f"cw{i}{j}", None, xx, oy + sy * (W / 2 + 6.5), 15.0, 15.0, 9.0))
    # ---- prow (front, +x): wedge nose, headlights, city name
    pr = Prop(x1, oy, tag="hull")
    pr.wedge((20, W - 10, 14), (8, 0, deck - 9), "#5b616b", "metal", rot=(0, 0, 90))
    for sy in (-30, -10, 10, 30):
        pr.cyl(2.4, 1.0, (1.0, sy, deck - 4), "#fff6cf", "emit", rot=(0, 90, 0), glow=3.0, solid=False)
    pr.text("HAVEN", 5.0, (1.2, 0, deck - 9.5), "#ffd23f", rot=(90, 0, 90), glow=1.4, solid=False)
    parts += pr.parts
    # ---- deck surface + streets
    parts += lift(C.urban_ground(ox, oy, L, W), deck)
    plan = C.CityPlan(seed)
    plan.palette = C.PAL + ["#ffcf99", "#b8f2e6", "#ffd6e0"]
    av = 14.0
    parts += lift(M.road(ox, oy, L, av), deck)
    parts += lift(M.sidewalk(ox, oy + av / 2 + 2.5, L, 5), deck)
    parts += lift(M.sidewalk(ox, oy - av / 2 - 2.5, L, 5, yaw=180), deck)
    plan.occupy(x0, oy - av / 2 - 5, x1, oy + av / 2 + 5, "street")
    cross = [ox - L * 0.3, ox + L * 0.03, ox + L * 0.33]
    for cx in cross:
        parts += lift(M.road(cx, oy, W, 10, yaw=90), deck)
        plan.occupy(cx - 7, y0, cx + 7, y1, "street")
    # rear plaza: observation railing + garage + ramp to the ground (the boy's exit)
    plan.occupy(x0, y0, x0 + 34, y1, "rear_plaza")
    rp = Prop(x0 + 17, oy, tag="plaza")
    rp.box((34, W, 0.4), (0, 0, deck + 0.2), "#d9cbb3", "tile", solid=False)
    parts += rp.parts
    for k in range(int(W / 4)):                                                  # railing posts
        yy = oy - W / 2 + 2 + k * 4
        if abs(yy - oy) < 9:
            continue                                                             # ramp gate
        rl = Prop(x0 + 0.8, yy, tag="rail")
        rl.box((0.4, 0.4, 3.2), (0, 0, deck + 1.6), "#f5f6fa", "metal", solid=False)
        parts += rl.parts
    for sy in (-1, 1):
        rl = Prop(x0 + 0.8, oy + sy * (9 + (W / 2 - 9) / 2), tag="rail")
        rl.box((0.5, W / 2 - 9, 0.5), (0, 0, deck + 3.2), "#f5f6fa", "metal", solid=False)
        parts += rl.parts
    ramp = Prop(x0, oy, tag="ramp")
    rl_len, ang = 62.0, math.degrees(math.atan2(deck, 60.0))
    ramp.box((rl_len, 14, 1.2), (-30, 0, deck / 2), "#8a9099", "metal", rot=(0, ang, 0), bevel=0.2)
    for sy in (-1, 1):
        ramp.box((rl_len, 0.8, 2.0), (-30, sy * 7.2, deck / 2 + 1.0), "#f5c400", "metal", rot=(0, ang, 0),
                 solid=False)
    parts += ramp.parts
    gar = Prop(x0 + 22, oy, tag="garage")
    gar.box((16, 16, 0.5), (0, 0, deck + 9), "#4b5563", "metal", solid=False)
    for sy in (-1, 1):
        gar.box((16, 0.8, 9), (0, sy * 8, deck + 4.5), "#4b5563", "metal")
    gar.text("EXIT", 1.6, (-8.2, 0, deck + 10.6), "#ffd23f", rot=(90, 0, -90), glow=1.6, solid=False)
    parts += gar.parts
    # engine tower + smoke stacks (rear, both sides of the plaza)
    for sy in (-1, 1):
        et = Prop(x0 + 17, oy + sy * (W / 2 - 14), tag="engine")
        et.box((22, 18, 22), (0, 0, deck + 11), "#5b616b", "metal", bevel=0.6)
        et.box((22.4, 18.4, 2), (0, 0, deck + 19), "#f5c400", "metal", solid=False)
        for k, sx in enumerate((-6, 0, 6)):
            et.cyl(2.2, 16, (sx, 0, deck + 30), "#3f444d", "metal")
            et.cyl(2.6, 1.2, (sx, 0, deck + 38.2), "#c0392b", "metal", solid=False)
        et.box((10, 0.4, 6), (0, -sy * 9.2, deck + 9), "#1e1e1e", "metal", solid=False)
        for k in range(4):
            et.box((1.4, 0.5, 1.4), (-3 + k * 2, -sy * 9.5, deck + 9), ["#34ff8a", "#ffd23f", "#ff4757", "#34ff8a"][k],
                   "emit", glow=2.0, solid=False)
        parts += et.parts
        plan.occupy(x0 + 5, oy + sy * (W / 2 - 14) - 10, x0 + 29, oy + sy * (W / 2 - 14) + 10, "engine")
    # ---- dense city on the deck (both sides of every street, then fill, taller in the middle)
    plan.street_front(x0 + 34, x1, oy + av / 2 + 5, +1, kinds=["shop", "shop", "apartment", "house"])
    plan.street_front(x0 + 34, x1, oy - av / 2 - 5, -1, kinds=["shop", "apartment", "house", "shop"])
    plan.fill(x0 + 34, oy + av / 2 + 5, x1 - 4, y1 - 2, yaw=0, cell=(22, 20))
    plan.fill(x0 + 34, y0 + 2, x1 - 4, oy - av / 2 - 5, yaw=180, cell=(22, 20))
    parts += lift(plan.parts, deck)
    # centre towers (skyline on the deck so wide shots read as a CITY, not a village)
    for k, (tx, ty) in enumerate(((ox - 40, oy + 48), (ox + 20, oy - 50), (ox + 85, oy + 50), (ox - 95, oy - 50))):
        parts += lift(M.apartment(tx, ty, 0 if ty > 0 else 180, r.choice(plan.palette), floors=r.randint(9, 13),
                                  w=20, d=16, seed=seed * 5 + k), deck)
    # street furniture
    for k in range(int(L / 26)):
        xx = x0 + 40 + k * 26
        parts += lift(M.streetlight(xx, oy + av / 2 + 1.5, 180), deck)
        parts += lift(M.streetlight(xx + 13, oy - av / 2 - 1.5, 0), deck)
        if r.random() < 0.55:
            parts += lift(M.parked_car(xx + 6, oy + av / 2 - 2.2, 90 if k % 2 else -90,
                                       r.choice(["#e74c3c", "#f1c40f", "#ecf0f1", "#00b894", "#3498db"])), deck)
    for k in range(10):
        parts += lift(M.tree(x0 + 45 + k * 26 + r.uniform(-3, 3), oy - av / 2 - 4.8, 0.55, seed + k, "round"), deck)
    marks = {"deck": deck, "rear_rail": [x0 + 2.5, oy, deck], "ramp_top": [x0 + 1, oy, deck],
             "ramp_bottom": [x0 - 60, oy, 0.0], "garage": [x0 + 22, oy, deck], "avenue": [ox, oy, deck],
             "stacks": [[x0 + 17 + sx, oy + sy * (W / 2 - 14), deck + 39] for sy in (-1, 1) for sx in (-6, 0, 6)],
             "wheels_x": wx, "wheel_y": W / 2 + 6.5, "size": [L, W]}
    lights = []
    return {"name": "rolling_city", "origin": [ox, oy], "parts": parts, "objects": objects, "lights": lights,
            "worlds": ["plain_day", "dusk_edge"], "marks": marks}


# ============================================================================== NIGHT CITY
NIGHT_WALLS = ["#2b2d42", "#3d405b", "#22223b", "#4a4e69", "#1f2a44", "#2e1f47"]
NIGHT_ROOFS = ["#5e548e", "#3c096c", "#1b4965", "#6d597a"]
NEON = ["#4cc9f0", "#f72585", "#b5179e", "#7df9ff", "#80ffdb"]
LANTERN = ["#ffb347", "#ffd166", "#ff9f1c"]


def night_tower(x, y, seed=0, h=40.0, w=14.0, kind=None):
    """Night-civilisation building: tapered tiers, lantern windows, neon trims, dome or spire roof."""
    r = random.Random(seed)
    kind = kind or r.choice(["spire", "dome", "tiers", "spire", "dome"])
    p = Prop(x, y, tag="building")
    col = r.choice(NIGHT_WALLS)
    tiers = r.randint(2, 4)
    z = 0.0
    ww = w
    for k in range(tiers):
        th = h / tiers
        p.box((ww, ww, th), (0, 0, z + th / 2), col, "concrete", bevel=0.3)
        p.box((ww + 0.8, ww + 0.8, 0.6), (0, 0, z + th), r.choice(NEON), "neon", glow=1.6, solid=False)
        for f in range(int(th // 5)):                                  # lantern windows on all four sides
            for side in range(4):
                for j in range(max(1, int(ww // 5))):
                    if r.random() < 0.62:
                        off = -ww / 2 + 2.5 + j * (ww - 5) / max(1, int(ww // 5) - 1) if int(ww // 5) > 1 else 0
                        c = r.choice(LANTERN)
                        a = side * 90
                        lx, ly = (off, -ww / 2 - 0.12) if side == 0 else (ww / 2 + 0.12, off) if side == 1 else \
                            (-off, ww / 2 + 0.12) if side == 2 else (-ww / 2 - 0.12, -off)
                        p.box((1.8, 0.2, 2.4), (lx, ly, z + 3 + f * 5), c, "emit", glow=1.6, rot=(0, 0, a),
                              solid=False)
        z += th
        ww *= 0.78
    if kind == "dome":
        p.add("hemi", (0, 0, z), r.choice(NIGHT_ROOFS), "metal", r=ww * 0.55, rot=(0, -90, 0), seg=32, solid=False)
        p.sphere(0.8, (0, 0, z + ww * 0.55 + 0.8), r.choice(NEON), "emit", glow=3.0, solid=False)
    elif kind == "spire":
        for k in range(5):
            p.cyl(ww * 0.4 * (1 - k * 0.18), 3.2, (0, 0, z + 1.6 + k * 3.2), r.choice(NIGHT_ROOFS), "metal", solid=False)
        p.cyl(0.25, 8, (0, 0, z + 20), "#c9d6ff", "metal", solid=False)
        p.sphere(0.9, (0, 0, z + 24.5), "#ff4d6d", "emit", glow=3.5, solid=False)
    else:
        p.box((ww, ww, 1.2), (0, 0, z + 0.6), r.choice(NIGHT_ROOFS), "metal", solid=False)
        for k in range(3):
            p.cyl(0.6, 2.4, (r.uniform(-ww / 3, ww / 3), r.uniform(-ww / 3, ww / 3), z + 1.8), r.choice(LANTERN),
                  "emit", glow=2.0, solid=False)
    return p.parts


def night_city(ox=5000.0, oy=0.0, L=280.0, W=150.0, deck=26.0, seed=23):
    """Second civilisation: dark, densely built, lantern-lit city on four caterpillar treads (travel +x).
    Own identity: tapered towers with domes and spires, neon trims, hanging lanterns, glowing streets,
    giant black sun shields on the rear (they flee the light)."""
    r = random.Random(seed)
    parts, objects = [], []
    x0, x1, y0, y1 = ox - L / 2, ox + L / 2, oy - W / 2, oy + W / 2
    h = Prop(ox, oy, tag="hull")
    h.box((L, W, 8), (0, 0, deck - 4), "#2a2a3d", "metal", bevel=0.8)
    h.box((L + 2, W + 2, 1.4), (0, 0, deck - 0.7), "#3a3355", "metal", bevel=0.3)
    for sy in (-1, 1):
        h.box((L * 0.96, 0.5, 0.8), (0, sy * (W / 2 + 0.3), deck - 2.5), "#f72585", "neon", glow=1.5, solid=False)
        h.box((L * 0.96, 0.5, 0.5), (0, sy * (W / 2 + 0.3), deck - 5.5), "#4cc9f0", "neon", glow=1.3, solid=False)
    parts += h.parts
    # four treads under the hull (two per side) + road wheels as spinning objects
    for i, cx in enumerate((ox - L * 0.27, ox + L * 0.27)):
        for j, sy in enumerate((-1, 1)):
            ty = oy + sy * (W / 2 - 14)
            parts += tread_unit(cx, ty, 0.0, L * 0.42, h=13.0, w=14.0)
            for k in range(5):
                wxx = cx - L * 0.15 + k * L * 0.075
                objects.append(giant_wheel(f"nw{i}{j}{k}", None, wxx, ty + sy * 7.6, 6.5, 5.5, 1.4, rim="#7df9ff"))
            hp = Prop(cx, ty, tag="hull")
            hp.box((L * 0.3, 8, deck - 13), (0, 0, 13 + (deck - 13) / 2), "#22223b", "metal")
            parts += hp.parts
    # front: glowing eye-like headlights, name
    pr = Prop(x1, oy, tag="hull")
    pr.wedge((18, W - 12, 12), (7, 0, deck - 8), "#2a2a3d", "metal", rot=(0, 0, 90))
    for sy in (-40, -14, 14, 40):
        pr.cyl(2.2, 1.0, (1.0, sy, deck - 3.6), "#7df9ff", "emit", rot=(0, 90, 0), glow=3.0, solid=False)
    pr.text("NOX", 5.5, (1.2, 0, deck - 8.5), "#f72585", rot=(90, 0, 90), glow=2.0, solid=False)
    parts += pr.parts
    # deck: glowing streets
    parts.append({"t": "box", "s": [L, W, 1], "p": [ox, oy, deck - 0.5], "c": "#1b1b2b", "m": "concrete",
                  "solid": False, "tag": "floor"})
    for yy in (oy - 22, oy + 22):
        parts.append({"t": "box", "s": [L, 10, 0.12], "p": [ox, yy, deck + 0.06], "c": "#23233a", "m": "asphalt",
                      "solid": False, "tag": "road"})
        for k in range(int(L / 8)):
            parts.append({"t": "box", "s": [3.0, 0.4, 0.14], "p": [x0 + 4 + k * 8, yy, deck + 0.08], "c": "#7df9ff",
                          "m": "neon", "glow": 1.2, "solid": False, "tag": "road"})
    # dense towers (grid with jitter, taller to the centre), avoid the two streets and the rear shields
    occ = []
    gx = 0
    xx = x0 + 34
    while xx < x1 - 8:
        yy = y0 + 9
        while yy < y1 - 8:
            if abs(yy - (oy - 22)) < 12 or abs(yy - (oy + 22)) < 12:
                yy += 6
                continue
            w = r.choice([10, 12, 14, 16])
            cdist = 1 - min(1.0, math.hypot((xx - ox) / (L / 2), (yy - oy) / (W / 2)))
            hh = r.uniform(18, 30) + cdist * r.uniform(20, 45)
            parts += lift(night_tower(xx + r.uniform(-1.5, 1.5), yy, seed * 101 + gx, hh, w), deck)
            occ.append((xx, yy))
            gx += 1
            yy += w + r.uniform(2.5, 4.5)
        xx += 18 + r.uniform(0, 3)
    # bridges with lanterns between towers across the streets
    for k in range(6):
        bx = x0 + 50 + k * 38
        for yy in (oy - 22, oy + 22):
            b = Prop(bx, yy, tag="bridge")
            b.box((3, 16, 1.0), (0, 0, deck + 16 + (k % 3) * 6), "#3d405b", "metal", solid=False)
            for sy in (-5, 0, 5):
                b.cyl(0.18, 2.2, (0, sy, deck + 14.4 + (k % 3) * 6), "#c9d6ff", "metal", solid=False)
                b.sphere(0.8, (0, sy, deck + 13.2 + (k % 3) * 6), r.choice(LANTERN), "emit", glow=2.6, solid=False)
            parts += b.parts
    # street lanterns
    for k in range(int(L / 14)):
        for yy in (oy - 16.5, oy + 16.5, oy - 27.5, oy + 27.5):
            lp = Prop(x0 + 36 + k * 14, yy, tag="lamp")
            lp.cyl(0.25, 6, (0, 0, deck + 3), "#1e1e2e", "metal", solid=False)
            lp.sphere(0.9, (0, 0, deck + 6.4), r.choice(LANTERN), "emit", glow=2.8, solid=False)
            parts += lp.parts
    # rear (-x): giant black sun shields (curved panels) - they flee the light
    for k, sy in enumerate((-48, -16, 16, 48)):
        sh = Prop(x0 + 10, oy + sy, tag="shield")
        sh.box((2.0, 30, 46), (0, 0, deck + 23), "#0b0b12", "metal", rot=(0, -12, 0), bevel=0.5)
        sh.box((2.4, 30.6, 1.2), (-0.6, 0, deck + 46), "#f72585", "neon", glow=1.4, rot=(0, -12, 0), solid=False)
        sh.cyl(1.0, 40, (4, 0, deck + 18), "#2a2a3d", "metal", rot=(0, 30, 0), solid=False)
        parts += sh.parts
    marks = {"deck": deck, "front": [x1 + 10, oy, 0.0], "rear": [x0, oy, deck], "street_a": [ox, oy - 22, deck],
             "street_b": [ox, oy + 22, deck], "size": [L, W]}
    lights = []
    return {"name": "night_city", "origin": [ox, oy], "parts": parts, "objects": objects, "lights": lights,
            "worlds": ["deep_night", "dawn_glare"], "marks": marks}


# ============================================================================== WORLD WALLS
def world_wall(oid, x, y, kind="dark", width=2600.0, height=320.0, layers=9, depth=60.0, seed=5):
    """A moving wall of darkness (kind="dark") or light (kind="light") built from semi-transparent
    layers: from afar it reads as one solid wall, the camera can drive INTO it like into fog.
    Local x = 0 is the wall's front (towards +x for "dark": it chases a city ahead of it)."""
    r = random.Random(seed)
    p = Prop(0, 0, 0)
    if kind == "dark":
        cols = ["#020107", "#05030d", "#0a0618", "#120a26", "#1a0f35"]
        for k in range(layers):
            a = 0.9 if k < 3 else 0.55 - (k - 3) * 0.07
            p.box((1.0, width, height), (-depth + k * depth / layers, 0, height / 2 - 4),
                  cols[min(len(cols) - 1, k // 2)], "plastic", alpha=round(max(0.12, a), 2), solid=False, bevel=0)
        for k in range(int(width / 30)):                       # rolling smoke crest: flat, overlapping
            yy = -width / 2 + k * 30 + r.uniform(-10, 10)       # billows (round balls read as a row of
            rr = r.uniform(30, 52)                              # black spheres from the city)
            p.sphere(rr, (-depth * 0.5 + r.uniform(-8, 8), yy, height - rr * 0.25 + r.uniform(-10, 4)),
                     r.choice(["#05030d", "#0d0820", "#140b2b"]), "plastic", seg=16, alpha=0.8, solid=False,
                     sc=[0.7, r.uniform(1.4, 2.0), r.uniform(0.35, 0.5)])
        for k in range(int(width / 30)):                       # violet veins of energy
            yy = -width / 2 + r.uniform(0, width)
            zz = r.uniform(20, height - 30)
            p.box((0.6, r.uniform(1.0, 2.0), r.uniform(20, 60)), (2.0, yy, zz), r.choice(["#7b2cff", "#b14dff", "#5a189a"]),
                  "emit", glow=r.uniform(1.0, 2.2), rot=(r.uniform(-40, 40), 0, 0), solid=False, bevel=0)
        for k in range(5):                                      # the ground goes dark in front of the wall
            p.box((26, width, 0.2), (10 + k * 22, 0, 0.12 + k * 0.01), "#0b0716", "plastic",
                  alpha=round(0.75 - k * 0.14, 2), solid=False, bevel=0)
    else:
        cols = ["#fffbe6", "#fff2b3", "#ffe08a", "#ffc94d", "#ffb02e"]
        for k in range(layers):
            a = 0.95 if k < 2 else 0.6 - (k - 2) * 0.07
            p.box((1.0, width, height), (depth - k * depth / layers, 0, height / 2 - 4), cols[min(len(cols) - 1, k // 2)],
                  "emit", glow=round(2.6 - k * 0.2, 2), alpha=round(max(0.1, a), 2), solid=False, bevel=0)
        for k in range(int(width / 40)):                        # light rays reaching into the night
            yy = -width / 2 + r.uniform(0, width)
            p.box((r.uniform(60, 140), r.uniform(3, 7), 0.8), (-r.uniform(30, 70), yy, r.uniform(40, height)),
                  "#fff0b3", "emit", glow=1.6, alpha=0.35, rot=(0, r.uniform(-25, 10), 0), solid=False, bevel=0)
        for k in range(5):                                      # the ground burns bright in front of it
            p.box((26, width, 0.2), (-10 - k * 22, 0, 0.12 + k * 0.01), "#ffcf66", "emit", glow=1.2,
                  alpha=round(0.7 - k * 0.13, 2), solid=False, bevel=0)
    return M.obj(oid, (x, y, 0.0), p.parts, kind="wall")


# ============================================================================== LANDSCAPE
def ground_plane(cx, cy, size, color="#d2a86a", m="concrete"):
    return [{"t": "box", "s": [size, size, 1.0], "p": [cx, cy, -0.5], "c": color, "m": m, "solid": False,
             "tag": "ground"}]


def terrain_scroll(oid, cx, cy, period=600.0, span_y=900.0, reps=3, style="plain", seed=9, lane=None):
    """Landscape detail that scrolls under a moving city.  The object is moved by the director with
    x(t) = cx - (v*t mod period); the content repeats every `period` studs so the loop is seamless.
    `lane` = (y0, y1) relative band where vehicles/characters stand still while the land scrolls:
    only flat details there (a scrolling boulder would swallow a parked rover - preview 2026-12-08)."""
    def tall_ok(y, reach):
        return lane is None or not (lane[0] - reach <= y <= lane[1] + reach)
    r = random.Random(seed)
    p = Prop(0, 0, 0)
    pal = {"plain": dict(rock=["#a47148", "#8d6e63", "#b08968"], tuft=["#7cb342", "#9ccc65", "#c0ca33"],
                         crack="#b3874e", dune="#e0b878"),
           "night": dict(rock=["#2e2a45", "#3a3554", "#24213a"], tuft=["#3c6e71", "#2f4858", "#4a4e69"],
                         crack="#191728", dune="#2f2b48")}[style]
    n_rock, n_tuft = int(period * span_y / 7000), int(period * span_y / 5000)
    for rep in range(-(reps // 2), reps // 2 + 1):
        rr = random.Random(seed)              # identical content per repetition -> seamless loop
        ox = rep * period
        for _ in range(n_rock):
            x, y = ox + rr.uniform(-period / 2, period / 2), rr.uniform(-span_y / 2, span_y / 2)
            s = rr.uniform(1.5, 6.0)
            if s > 2.5 and not tall_ok(y, s * 1.4):
                continue
            p.sphere(s, (x, y, s * 0.25), rr.choice(pal["rock"]), "concrete", sc=[1.4, 1.0, 0.6], seg=10,
                     solid=False)
        for _ in range(n_tuft):
            x, y = ox + rr.uniform(-period / 2, period / 2), rr.uniform(-span_y / 2, span_y / 2)
            p.sphere(rr.uniform(1.0, 2.2), (x, y, 0.4), rr.choice(pal["tuft"]), "grass", sc=[1.3, 1.3, 0.55], seg=8,
                     solid=False)
        for _ in range(int(period / 18)):        # cracks / dry stream beds / sand ripples
            x, y = ox + rr.uniform(-period / 2, period / 2), rr.uniform(-span_y / 2, span_y / 2)
            p.box((rr.uniform(14, 40), rr.uniform(0.8, 2.4), 0.1), (x, y, 0.06), pal["crack"], "concrete",
                  rot=(0, 0, rr.uniform(-40, 40)), solid=False, bevel=0)
        for _ in range(int(period / 60)):        # low dunes
            x, y = ox + rr.uniform(-period / 2, period / 2), rr.uniform(-span_y / 2, span_y / 2)
            if not tall_ok(y, 40.0):
                continue
            p.sphere(rr.uniform(12, 26), (x, y, -4), pal["dune"], "concrete", sc=[2.2, 1.4, 0.35], seg=14, solid=False)
        for _ in range(int(period / 40)):        # bigger boulders: readable motion in wide shots
            x, y = ox + rr.uniform(-period / 2, period / 2), rr.uniform(-span_y / 2, span_y / 2)
            s = rr.uniform(6, 12)
            if not tall_ok(y, s * 1.4):
                continue
            p.sphere(s, (x, y, s * 0.3), rr.choice(pal["rock"]), "concrete", sc=[1.3, 1.1, 0.75], seg=12, solid=False)
    del r
    return M.obj(oid, (cx, cy, 0.0), p.parts, kind="terrain", period=period)


def dark_sky_stars(cx, cy, n=220, radius=820.0, seed=3):
    r = random.Random(seed)
    parts = []
    for _ in range(n):
        a = r.uniform(0, 2 * math.pi)
        el = r.uniform(0.12, 1.2)
        x = cx + math.cos(a) * math.cos(el) * radius
        y = cy + math.sin(a) * math.cos(el) * radius
        z = math.sin(el) * radius
        parts.append({"t": "sphere", "r": r.uniform(0.9, 2.2), "p": [x, y, z], "c": r.choice(["#ffffff", "#cfe3ff", "#fff1c1"]),
                      "m": "emit", "glow": r.uniform(1.5, 3.5), "solid": False, "tag": "star", "seg": 6})
    return parts


# ============================================================================== ROVER
def rover(oid, x, y, yaw=0.0, color="#ff7a00"):
    """Small buggy (front = -y in local coordinates, like models_v5 cars).  Seat for one kid driver at
    local (0, 1.2, 2.2); headlight beams are soft cones (fake volumetric light, visible in the dark)."""
    p = Prop(0, 0, 0)
    p.box((5.6, 9.0, 1.6), (0, 0, 2.2), color, "metal", bevel=0.4)
    p.box((4.6, 3.0, 1.2), (0, -3.2, 3.4), color, "metal", bevel=0.4)                   # hood
    p.box((3.4, 2.2, 1.0), (0, 1.6, 3.4), "#2d3436", "fabric", bevel=0.3)               # seat
    p.box((3.4, 0.7, 2.6), (0, 2.8, 4.4), "#2d3436", "fabric", bevel=0.3)               # backrest
    for sx in (-2.4, 2.4):                                                              # roll cage
        p.box((0.35, 0.35, 5.0), (sx, 3.4, 5.0), "#e8e8e8", "metal", solid=False)
        p.box((0.35, 6.4, 0.35), (sx, 0.2, 7.4), "#e8e8e8", "metal", solid=False)
        p.box((0.35, 0.35, 3.8), (sx, -2.9, 5.5), "#e8e8e8", "metal", rot=(-18, 0, 0), solid=False)
    p.box((5.2, 0.35, 0.35), (0, 3.4, 7.4), "#e8e8e8", "metal", solid=False)
    p.box((5.2, 0.35, 0.35), (0, -3.0, 7.3), "#e8e8e8", "metal", solid=False)
    p.cyl(0.9, 0.3, (0, -1.0, 4.6), "#1e1e1e", rot=(60, 0, 0), solid=False)              # steering wheel
    p.box((1.6, 0.3, 1.0), (0, -2.0, 4.4), "#0b3d2e", "emit", glow=0.8, solid=False)      # nav screen
    p.box((0.9, 0.32, 0.5), (0, -2.05, 4.45), "#34ff8a", "emit", glow=2.5, solid=False)
    for sx in (-1.8, 1.8):
        p.cyl(0.7, 0.5, (sx, -4.75, 3.2), "#fff6cf", "emit", rot=(90, 0, 0), glow=3.5, solid=False)
    p.cyl(0.9, 1.0, (0, 4.8, 2.6), "#ff3b30", "emit", rot=(90, 0, 0), glow=1.2, solid=False)
    p.box((0.2, 0.2, 4.0), (2.2, 3.8, 6.2), "#2d3436", "metal", solid=False)               # antenna + flag
    p.box((0.1, 1.6, 1.0), (2.2, 4.6, 7.8), "#ffd23f", solid=False)
    # no fake beam cones: on screen they read as a bright translucent box over the rover (preview
    # 2026-12-08); the glowing lamp discs carry the headlights
    objs = [M.obj(oid, (x, y, 0.0), p.parts, rot=(0, 0, yaw))]
    for k, (sx, sy) in enumerate(((-3.1, -3.0), (3.1, -3.0), (-3.1, 3.0), (3.1, 3.0))):
        objs.append(M.obj(f"{oid}_w{k}", (sx, sy, 1.6), M._wheel(1.6, 1.2, "#ffd23f", 6), parent=oid, kind="wheel",
                          radius=1.6))
    return objs


# ============================================================================== PLANET
def _euler_m(rx, ry, rz):
    a, b, g = map(math.radians, (rx, ry, rz))
    ca, sa, cb, sb, cg, sg = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(g), math.sin(g)
    Rx = [[1, 0, 0], [0, ca, -sa], [0, sa, ca]]
    Ry = [[cb, 0, sb], [0, 1, 0], [-sb, 0, cb]]
    Rz = [[cg, -sg, 0], [sg, cg, 0], [0, 0, 1]]
    return _mm(Rz, _mm(Ry, Rx))


def _mm(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _m_euler(Mx):
    """Rotation matrix -> Blender XYZ euler (degrees)."""
    sy = -Mx[2][0]
    ry = math.asin(max(-1.0, min(1.0, sy)))
    if abs(math.cos(ry)) > 1e-6:
        rx = math.atan2(Mx[2][1], Mx[2][2])
        rz = math.atan2(Mx[1][0], Mx[0][0])
    else:
        rx, rz = math.atan2(-Mx[1][2], Mx[1][1]), 0.0
    return [round(math.degrees(v), 3) for v in (rx, ry, rz)]


def on_sphere(parts, R, ang_deg, lift_=0.0):
    """Stand a small model (local x = travel direction, z = up) on the equator of a sphere of radius R
    at longitude ang_deg, travelling counter-clockwise (+z rotation)."""
    a = math.radians(ang_deg)
    radial = (math.cos(a), math.sin(a), 0.0)
    tangent = (-math.sin(a), math.cos(a), 0.0)
    zax = (0.0, 0.0, 1.0)
    side = (zax[1] * tangent[2] - zax[2] * tangent[1], zax[2] * tangent[0] - zax[0] * tangent[2],
            zax[0] * tangent[1] - zax[1] * tangent[0])
    # local y must complete a right-handed frame with x = tangent, z = radial: y = z x x
    ly = (radial[1] * tangent[2] - radial[2] * tangent[1], radial[2] * tangent[0] - radial[0] * tangent[2],
          radial[0] * tangent[1] - radial[1] * tangent[0])
    del side
    F = [[tangent[i], ly[i], radial[i]] for i in range(3)]
    out = []
    for q in parts:
        lx, lyv, lz = q["p"]
        lz += R + lift_
        q2 = dict(q)
        q2["p"] = [round(tangent[i] * lx + ly[i] * lyv + radial[i] * lz, 3) for i in range(3)]
        q2["rot"] = _m_euler(_mm(F, _euler_m(*q.get("rot", (0, 0, 0)))))
        out.append(q2)
    return out

def planet(ox=10000.0, oy=0.0, R=60.0, seed=4):
    """Stylised planet for the final world-mechanics shot.  Static: ocean sphere + continents.
    Dynamic 'shell' (rotates about z): the night half (translucent dark hemisphere with city lights),
    the darkness wall (dusk line, violet) and the light wall (dawn line, gold) as glowing meridian fences,
    and both mini cities sitting just ahead of their wall, each with direction chevrons."""
    r = random.Random(seed)
    parts, objects = [], []
    zc = 0.0
    parts.append({"t": "sphere", "r": R, "p": [ox, oy, zc], "c": "#2f86d6", "m": "water", "seg": 64,
                  "solid": False, "tag": "planet"})
    for k in range(16):                                         # continents: flattened blobs on the surface
        th, ph = r.uniform(0, 2 * math.pi), r.uniform(-1.0, 1.0)
        n = (math.cos(ph) * math.cos(th), math.cos(ph) * math.sin(th), math.sin(ph))
        s = r.uniform(9, 17)
        parts.append({"t": "sphere", "r": s, "p": [ox + n[0] * (R - s * 0.28), oy + n[1] * (R - s * 0.28), zc + n[2] * (R - s * 0.28)],
                      "c": r.choice(["#5cb85c", "#7bc950", "#4caf50", "#d4b483"]), "m": "grass", "seg": 20,
                      "sc": [1.0, 1.0, 1.0], "solid": False, "tag": "land"})
    parts.append({"t": "sphere", "r": R * 1.04, "p": [ox, oy, zc], "c": "#9fd3ff", "m": "emit", "glow": 0.25,
                  "alpha": 0.12, "seg": 48, "solid": False, "tag": "atmo"})
    parts += dark_sky_stars(ox, oy, 260, 700, 13)
    sh = Prop(0, 0, 0)
    # night half: x < 0 in shell coordinates (hemi keeps x >= 0, so rotate it by 180 deg about z)
    sh.add("hemi", (0, 0, 0), "#070a24", "plastic", r=R * 1.02, rot=(0, 0, 180), seg=64, alpha=0.8, solid=False)
    for k in range(70):                                         # city lights on the night side
        th = r.uniform(math.pi * 0.55, math.pi * 1.45)
        ph = r.uniform(-1.1, 1.1)
        n = (math.cos(ph) * math.cos(th), math.cos(ph) * math.sin(th), math.sin(ph))
        sh.sphere(0.35, (n[0] * R * 1.025, n[1] * R * 1.025, n[2] * R * 1.025), r.choice(LANTERN), "emit",
                  glow=3.0, seg=6, solid=False)
    # terminator fences: dusk line at angle +90 deg (darkness chases the day side, rotation +z),
    # dawn line at -90 deg (light chases the night side)
    for name, ang, col in (("dusk", 90.0, "#9d4edd"), ("dawn", -90.0, "#ffd166")):
        a = math.radians(ang)
        for k in range(40):
            ph = -math.pi / 2 + (k + 0.5) / 40 * math.pi
            n = (math.cos(ph) * math.cos(a), math.cos(ph) * math.sin(a), math.sin(ph))
            sh.box((1.6, 1.6, 5.0), (n[0] * R * 1.03, n[1] * R * 1.03, n[2] * R * 1.03), col, "emit", glow=2.6,
                   rot=(0, 90 - math.degrees(ph), ang), solid=False, bevel=0)
    # mini cities just AHEAD of their wall in the direction of rotation (+z rotation = counter-clockwise
    # from above): day city ahead of the dusk line, night city ahead of the dawn line
    for name, ang, cols in (("day", 90.0 + 16, ["#ffd166", "#ef476f", "#06d6a0", "#118ab2", "#ffffff"]),
                            ("night", -90.0 + 16, ["#3d405b", "#22223b", "#4a4e69", "#f72585", "#4cc9f0"])):
        c = Prop(0, 0, 0)                              # local: x = travel, y = sideways, z = up (outwards)
        c.box((9, 6, 1.6), (0, 0, 0.6), "#6b7280" if name == "day" else "#2a2a3d", "metal")
        for k in range(10):
            hh = r.uniform(1.5, 4.5)
            c.box((1.4, 1.4, hh), (-3.6 + (k % 5) * 1.8, -1.5 + (k // 5) * 3.0, 1.4 + hh / 2), r.choice(cols),
                  "emit" if name == "night" and k % 3 == 0 else "plastic", glow=1.5, solid=False)
        for sx in (-3, 0, 3):
            for sy in (-3.4, 3.4):
                c.cyl(1.0, 0.8, (sx, sy, -0.2), "#1e1e1e", rot=(90, 0, 0), solid=False)
        for k in range(3):                             # chevrons: direction of travel
            c.box((0.8, 2.6, 0.4), (6.5 + k * 2.2, -0.9, 0.8), "#ffffff", "emit", glow=2.0, rot=(0, 0, 35), solid=False)
            c.box((0.8, 2.6, 0.4), (6.5 + k * 2.2, 0.9, 0.8), "#ffffff", "emit", glow=2.0, rot=(0, 0, -35), solid=False)
        sh.parts += on_sphere(c.parts, R, ang)
    objects.append(M.obj("planet_shell", (ox, oy, zc), sh.parts, kind="shell"))
    marks = {"center": [ox, oy, zc], "R": R}
    return {"name": "planet", "origin": [ox, oy], "parts": parts, "objects": objects, "lights": [],
            "worlds": ["space"], "marks": marks}


# ============================================================================== CLASSROOM (rolling)
def rolling_classroom(ox=1400.0, oy=0.0, seed=7):
    """Classroom inside the rolling city: big window wall (-y) shows the plain scrolling past and the
    darkness wall far behind; desks, students' materials, chalkboard about the night, globe, lamps."""
    parts, objects = [], []
    W, D, H = 46, 34, 15
    p = Prop(ox, oy, tag="room")
    p.box((W + 2, D + 2, 1), (0, 0, -0.5), "#c99a63", "wood", solid=False, tag="floor")
    p.box((W + 2, 1, H), (0, D / 2 + 0.5, H / 2), "#ffe8c2", "plastic", tag="wall")         # board wall (+y)
    p.box((1, D + 2, H), (-W / 2 - 0.5, 0, H / 2), "#ffe8c2", "plastic", tag="wall")
    p.box((1, D + 2, H), (W / 2 + 0.5, 0, H / 2), "#ffe8c2", "plastic", tag="wall")
    p.box((W + 2, D + 2, 0.6), (0, 0, H + 0.3), "#fbfbfb", solid=False, tag="ceiling")
    # window wall (-y): sill, mullions, frame; glass left open so the landscape is clear
    p.box((W + 2, 1, 4.0), (0, -D / 2 - 0.5, 2.0), "#ffe8c2", "plastic", tag="wall")
    p.box((W + 2, 1, 2.0), (0, -D / 2 - 0.5, H - 1.0), "#ffe8c2", "plastic", tag="wall")
    p.box((W + 2, 1.6, 0.5), (0, -D / 2 - 0.2, 4.2), "#ffffff", solid=False)
    for k in range(7):
        p.box((0.6, 1.0, H - 6), (-W / 2 + k * W / 6, -D / 2 - 0.5, 4 + (H - 6) / 2), "#ffffff", solid=False)
    p.box((W, 0.2, H - 6), (0, -D / 2 - 0.9, 4 + (H - 6) / 2), "#dff3ff", "glass", alpha=0.12, solid=False)
    # chalkboard (+y wall) with the lesson about the night
    p.box((24, 0.4, 8.6), (0, D / 2 - 0.3, 8.0), "#7a5230", "wood")
    p.box((22.8, 0.5, 7.4), (0, D / 2 - 0.45, 8.0), "#2e6b4f", solid=False)
    p.text("HISTORY OF THE NIGHT", 0.95, (0, D / 2 - 0.75, 10.8), "#ffffff", rot=(90, 0, 0), glow=0.6, solid=False)
    p.box((4.0, 0.2, 4.0), (-6.5, D / 2 - 0.75, 7.2), "#101010", solid=False)                    # drawing: wall
    p.box((5.0, 0.2, 1.4), (1.0, D / 2 - 0.75, 6.0), "#ffffff", solid=False)                     # drawing: city
    for k in range(3):
        p.cyl(0.5, 0.2, (-0.6 + k * 1.6, D / 2 - 0.75, 5.1), "#ffffff", rot=(90, 0, 0), solid=False)
    p.text("STAY AHEAD!", 0.8, (6.5, D / 2 - 0.75, 6.8), "#ffd23f", rot=(90, 0, 0), glow=0.6, solid=False)
    p.box((22, 1.0, 0.3), (0, D / 2 - 0.9, 3.6), "#7a5230", "wood", solid=False)
    # posters + clock + shelf
    for k, (c, t) in enumerate((("#ff7675", "NO NIGHT"), ("#74b9ff", "MATH"), ("#55efc4", "WHEELS 101"))):
        q = Prop(ox + W / 2 - 0.2, oy - 6 + k * 7, 90)
        q.box((5, 0.3, 3.6), (0, 0, 8.5), c, solid=False)
        q.text(t, 0.7, (0, -0.25, 8.5), "#ffffff", rot=(90, 0, 0), solid=False, glow=0.5)
        parts += q.parts
    p.box((7, 2.4, 6.5), (-18, D / 2 - 1.4, 3.25), "#8d6e63", "wood")
    for k in range(3):
        for j in range(5):
            p.box((0.9, 1.8, 1.4), (-20.6 + j * 1.3, D / 2 - 2.3, 1.4 + k * 2.0),
                  ["#e74c3c", "#3498db", "#f1c40f", "#2ecc71", "#9b59b6"][(j + k) % 5], solid=False)
    # teacher desk
    p.box((9, 4, 0.6), (13, 9, 3.9), "#8d6e63", "wood")
    p.box((8.6, 3.6, 3.6), (13, 9.2, 1.8), "#7a5230", "wood")
    parts += p.parts
    # student desks 3 x 2 facing the board
    desks = []
    for row in range(2):
        for col in range(3):
            dx, dy = -12 + col * 12, -3 - row * 9
            d = Prop(ox + dx, oy + dy, 0)
            d.box((6.2, 3.6, 0.4), (0, 1.2, 3.6), "#e0b07a", "wood")
            for sx in (-2.8, 2.8):
                d.box((0.3, 3.2, 3.4), (sx, 1.2, 1.7), "#2d3436", "metal")
            d.box((4.4, 3.0, 0.08), (0, 1.0, 3.84), "#ffffff", solid=False)
            d.box((3.4, 3.0, 0.3), (0, -2.0, 2.3), "#ff7a00", "plastic")
            d.box((3.4, 0.3, 2.8), (0, -3.4, 3.8), "#ff7a00", "plastic")
            for sx in (-1.4, 1.4):
                d.box((0.25, 0.25, 2.2), (sx, -2.0, 1.1), "#2d3436", "metal")
            parts += d.parts
            desks.append([ox + dx, oy + dy - 2.0, 0])
    # dynamic objects that react to the bump: pencil cups, books, globe, two hanging lamps
    for k, (dx, dy) in enumerate(((-10.5, -1.6), (13.5, -10.6), (1.5, -1.8))):
        c = Prop(0, 0, 0)
        c.cyl(0.45, 1.0, (0, 0, 0.5), ["#e74c3c", "#3498db", "#f1c40f"][k], solid=False)
        for j in range(3):
            c.box((0.12, 0.12, 1.6), (-0.15 + j * 0.15, 0, 1.4), ["#ffd23f", "#e17055", "#00b894"][j], solid=False,
                  rot=(j * 6 - 6, 0, 0))
        objects.append(M.obj(f"cup{k}", (ox + dx, oy + dy, 3.8), c.parts, kind="rigid"))
    for k, (dx, dy) in enumerate(((-13.5, -1.4), (10.5, -10.8))):
        b = Prop(0, 0, 0)
        b.box((1.8, 2.4, 0.5), (0, 0, 0.25), "#6c5ce7", solid=False)
        b.box((1.7, 2.3, 0.45), (0, 0, 0.72), "#e84393", solid=False)
        objects.append(M.obj(f"books{k}", (ox + dx, oy + dy, 3.8), b.parts))
    g = Prop(0, 0, 0)
    g.cyl(0.6, 0.3, (0, 0, 0.15), "#8d6e63", solid=False)
    g.cyl(0.12, 1.0, (0, 0, 0.6), "#8d6e63", solid=False)
    g.sphere(1.3, (0, 0, 2.2), "#4dabf7", seg=20, solid=False)
    g.add("hemi", (0, 0, 2.2), "#1b1f3b", "plastic", r=1.33, rot=(0, 0, 180), seg=20, solid=False)  # night half!
    objects.append(M.obj("globe", (ox - 16.0, oy + D / 2 - 1.6, 6.5), g.parts))   # on the shelf, out of the
    #                                                                     window shot's foreground
    for k, dx in enumerate((-10.0, 10.0)):
        l = Prop(0, 0, 0)
        l.cyl(0.1, 3.0, (0, 0, -1.5), "#2d3436", solid=False)
        l.cyl(1.6, 0.8, (0, 0, -3.2), "#ffe08a", "emit", glow=1.4, solid=False)
        objects.append(M.obj(f"lamp{k}", (ox + dx, oy - 3.0, H), l.parts))
    # outside: the plain far below (the classroom sits on the deck, 30 studs above the ground),
    # neighbour rooftops, the darkness wall on the horizon (behind = -x), landscape scrolls -x
    parts += [{"t": "box", "s": [3000, 1400, 1.0], "p": [ox, oy - 700, -31], "c": "#d2a86a", "m": "concrete",
               "solid": False, "tag": "ground"}]
    for k in range(5):
        rx = ox - 60 + k * 30
        parts += [{"t": "box", "s": [20, 16, 8 + (k % 3) * 6], "p": [rx, oy - D / 2 - 30, -3 + (k % 3) * 3],
                   "c": ["#f8b4a6", "#a8d8ea", "#ffe0a3", "#c9b6e4", "#b8e0b0"][k], "m": "plastic", "solid": False,
                   "tag": "building"}]
    objects.append(terrain_scroll("class_terrain", ox, oy - 420, 600.0, 600.0, 3, "plain", seed + 40))
    objects[-1]["pivot"][2] = -30.5
    wall = world_wall("class_dark_wall", ox - 900, oy - 400, "dark", width=2400, height=420, layers=5, seed=seed)
    objects.append(wall)
    lights = [_area(ox, oy, H - 0.5, 26, 1400, "#fff6e8"), _area(ox, oy - D / 2 + 3, 9, 20, 900, "#fff0d4")]
    marks = {"board": [ox, oy + D / 2 - 0.5, 8.0], "desks": desks, "teacher": [ox + 8, oy + 11, 0],
             "window": [ox, oy - D / 2, 8.0]}
    return {"name": "rolling_classroom", "origin": [ox, oy], "parts": parts, "objects": objects, "lights": lights,
            "worlds": ["rolling_class"], "marks": marks}


def day_plain(ox=0.0, oy=0.0, seed=12):
    """Landscape around the day city: ground to the horizon, scrolling details, wheel ruts, dark wall."""
    parts = ground_plane(ox, oy, 6000, "#d6ab6b")
    for sy in (-81, 81):        # the giant wheels' ruts behind the city (continuous -> no visible scroll)
        parts.append({"t": "box", "s": [2400, 10, 0.12], "p": [ox - 1350, oy + sy, 0.05], "c": "#b48a52",
                      "m": "concrete", "solid": False, "tag": "rut"})
    objects = [terrain_scroll("day_terrain", ox, oy, 600.0, 1000.0, 3, "plain", seed, lane=(-30.0, 12.0)),
               world_wall("dark_wall", ox - 470, oy, "dark", seed=seed)]
    return {"name": "day_plain", "origin": [ox, oy], "parts": parts, "objects": objects, "lights": [],
            "worlds": ["plain_day"], "marks": {"wall_x": ox - 470}}


def night_plain(ox=5000.0, oy=0.0, seed=31):
    parts = ground_plane(ox, oy, 6000, "#4b4770")
    parts += dark_sky_stars(ox, oy, 240, 840, seed)
    for sy in (-61, 61):
        parts.append({"t": "box", "s": [2400, 16, 0.12], "p": [ox - 1350, oy + sy, 0.05], "c": "#1b1929",
                      "m": "concrete", "solid": False, "tag": "rut"})
    objects = [terrain_scroll("night_terrain", ox, oy, 600.0, 1000.0, 3, "night", seed, lane=(-135.0, 20.0)),
               world_wall("light_wall", ox - 700, oy, "light", height=420, seed=seed)]
    return {"name": "night_plain", "origin": [ox, oy], "parts": parts, "objects": objects, "lights": [],
            "worlds": ["deep_night"], "marks": {"wall_x": ox - 700}}


WORLD_SETS = {"rolling_city": rolling_city, "night_city": night_city, "planet": planet,
              "rolling_classroom": rolling_classroom, "day_plain": day_plain, "night_plain": night_plain}
