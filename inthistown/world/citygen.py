"""Dense-city generator (binding for every outdoor town scene, see STYLE_GUIDE.md "Dichte Stadt").

The town must read as a real, densely built Roblox city - never as single buildings on a big green
base plate.  This module provides:

* ``CityPlan``      - occupancy plan of a set: everything already placed (roads, plaza, lawns,
                      story lots, action zones the camera needs) is registered, then
* ``street_front``  - fills a street side with a continuous row of houses / shops / small blocks
                      (gaps 1.5-3 studs), facing the street, with trees, parked cars and fences;
* ``fill``          - packs every still-free plot of a region with buildings (no empty lots);
* ``skyline``       - staggered rows of tall blocks in the background so the city never ends;
* ``urban_ground``  - paved ground (grass only where a yard / park is placed on purpose);
* ``density`` / ``largest_gap`` - measurements used by tests and QA (building coverage of a
                      region and the largest empty ground square visible from above).

All buildings come from the V5 model library (models_v5), so the Roblox style stays identical.
Clarity rule: action zones registered with ``keep_clear`` stay free (characters must stay readable).
"""
from __future__ import annotations

import math
import random

import numpy as np

from . import models_v5 as M

PAL = ["#e8d5b7", "#cfd8dc", "#f6c9b0", "#d1e8e2", "#ffe0a3", "#c9b6e4", "#a8d8ea", "#f8b4a6", "#b8e0b0",
       "#fdebd0", "#d6eaf8"]
SHOP_COLORS = ["#ff7675", "#74b9ff", "#55efc4", "#ffeaa7", "#a29bfe", "#fab1a0", "#81ecec", "#fd79a8"]
AWNINGS = ["#e74c3c", "#0984e3", "#00b894", "#6c5ce7", "#e17055"]
SHOP_NAMES = ["ARCADE", "BURGER", "SKIN SHOP", "XP GYM", "LOOT BOX", "BANK", "BAKERY", "TOYS", "PHARMACY", "TACO",
              "PIZZA", "CAFE", "GAME SHOP", "DONUTS", "BOOKS", "SALON"]
BUILDING_TAGS = {"house", "shop", "building", "apartment"}


class CityPlan:
    def __init__(self, seed=0):
        self.r = random.Random(seed)
        self.rects: list[tuple[float, float, float, float, str]] = []
        self.parts: list[dict] = []
        self.seed = seed
        self.palette = PAL
        self.low: list[tuple[float, float, float, float]] = []

    # ------------------------------------------------------------ occupancy
    def occupy(self, x0, y0, x1, y1, kind="used"):
        self.rects.append((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1), kind))

    def keep_clear(self, x0, y0, x1, y1):
        """Action / camera zone: never built on (readability)."""
        self.occupy(x0, y0, x1, y1, "clear")

    def low_zone(self, x0, y0, x1, y1):
        """Camera fly-over corridor: still built up, but only with one-storey houses so a high / descending
        camera is not blocked by a rooftop filling half the frame."""
        self.low.append((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))

    def _in_low(self, fp):
        x0, y0, x1, y1 = fp
        return any(x0 < a1 and x1 > a0 and y0 < b1 and y1 > b0 for (a0, b0, a1, b1) in self.low)

    def free(self, x0, y0, x1, y1, margin=0.8):
        for (a0, b0, a1, b1, _) in self.rects:
            if x0 < a1 + margin and x1 > a0 - margin and y0 < b1 + margin and y1 > b0 - margin:
                return False
        return True

    # ------------------------------------------------------------ building pieces
    FRONT = 4.0       # porches, awnings, steps and balconies stick out in front of the walls

    def _footprint(self, cx, cy, w, d, yaw):
        """Axis-aligned footprint incl. the front protrusion (front = -y before yaw)."""
        a = int(round(yaw)) % 360
        hw, hd, f = w / 2, d / 2, self.FRONT
        if a == 0:
            return cx - hw, cy - hd - f, cx + hw, cy + hd
        if a == 180:
            return cx - hw, cy - hd, cx + hw, cy + hd + f
        if a == 90:            # front faces +x
            return cx - hd, cy - hw, cx + hd + f, cy + hw
        return cx - hd - f, cy - hw, cx + hd, cy + hw

    def building(self, cx, cy, yaw, kind=None, w=None, d=None, floors=None, tall=False):
        """One building of a random kind; returns its footprint (registered) or None if not free."""
        r = self.r
        kind = kind or r.choices(["house", "shop", "apartment"], [4, 3, 3])[0]
        if kind == "house":
            w, d = w or r.choice([18, 20, 22]), d or r.choice([14, 16])
        elif kind == "shop":
            w, d = w or r.choice([18, 20, 22]), d or 14
        else:
            w, d = w or r.choice([20, 22, 26]), d or r.choice([16, 18])
        fp = self._footprint(cx, cy, w, d, yaw)
        if not self.free(*fp):
            return None
        if self._in_low(fp):
            kind, floors = "house", 1
        s = self.seed * 7919 + len(self.rects) * 31
        if kind == "house":
            self.parts += M.house(cx, cy, yaw, style=r.randint(0, 9), seed=s, w=w, d=d,
                                  floors=floors or r.choice([1, 2, 2, 3]), garage=r.random() < 0.3)
        elif kind == "shop":
            self.parts += M.shop(cx, cy, yaw, r.choice(SHOP_NAMES), r.choice(SHOP_COLORS),
                                 ("#ffffff", r.choice(AWNINGS)), w=w, d=d, h=r.choice([11, 13, 15]))
        else:
            fl = floors or (r.randint(6, 12) if tall else r.randint(3, 6))
            self.parts += M.apartment(cx, cy, yaw, r.choice(self.palette), floors=fl, w=w, d=d, seed=s)
        self.occupy(*fp, kind)
        return fp

    # ------------------------------------------------------------ generators
    def street_front(self, x0, x1, y, side, gap=(1.5, 3.0), kinds=None, details=True, setback=0.0):
        """Continuous building row along a street running in x.  side=+1: buildings north of the
        street edge y (fronts face -y), side=-1: south (fronts face +y)."""
        r = self.r
        yaw = 0 if side > 0 else 180
        x = x0
        while x < x1:
            kind = r.choice(kinds) if kinds else None
            w = r.choice([18, 20, 22])
            d = 14 if kind == "shop" else r.choice([14, 16, 18])
            cx = x + w / 2
            cy = y + side * (d / 2 + self.FRONT + setback)
            if cx + w / 2 > x1:
                break
            if self.building(cx, cy, yaw, kind, w=w, d=d):
                if details and r.random() < 0.45:
                    tx = cx + w / 2 + 0.8
                    if self.free(tx - 1, y + side * 0.5 - 1, tx + 1, y + side * 0.5 + 1, 0):
                        self.parts += M.tree(tx, y + side * 1.2, 0.6, r.randint(0, 999), "round")
                x = cx + w / 2 + r.uniform(*gap)
            else:
                x += 4.0
        return self

    def fill(self, x0, y0, x1, y1, yaw=0, cell=(24, 20), tall=False, kinds=None):
        """Pack every free plot of a region with buildings (grid with jitter)."""
        r = self.r
        cw, cd = cell
        y = y0
        while y + cd / 2 <= y1:
            x = x0
            while x + cw / 2 <= x1:
                cx = x + cw / 2 + r.uniform(-1.5, 1.5)
                cy = y + cd / 2 + r.uniform(-1.0, 1.0)
                kind = r.choice(kinds) if kinds else ("apartment" if tall else None)
                if not self.building(cx, cy, yaw, kind, w=cw - 2.5, d=cd - 2.5, tall=tall):
                    # try a smaller building in the same plot before leaving it empty
                    self.building(cx, cy, yaw, "house", w=cw - 6, d=cd - 6)
                x += cw
            y += cd
        return self

    def skyline(self, x0, x1, y, yaw=0, rows=2, spacing=30, floors=(6, 12), lod=True):
        """Background: staggered rows of tall blocks so wide / high shots never show the city's end."""
        r = self.r
        for row in range(rows):
            yy = y + (row * 32 if yaw == 0 else -row * 32)
            x = x0 + (row % 2) * spacing / 2
            while x <= x1:
                fl = r.randint(floors[0] + row * 2, floors[1] + row * 2)
                w = r.choice([22, 26, 28])
                fp = self._footprint(x, yy, w, 18, yaw)
                if self.free(*fp, margin=0.5) and not self._in_low(fp):
                    self.parts += M.apartment(x + r.uniform(-2, 2), yy + r.uniform(-3, 3), yaw, r.choice(self.palette),
                                              floors=fl, w=w, d=18, seed=self.seed * 13 + row * 100 + int(x),
                                              lod=lod)
                    self.occupy(*fp, "skyline")
                x += spacing
        return self


def urban_ground(cx, cy, size_x, size_y):
    """Paved city ground (light concrete with a darker block grid): no endless green plate."""
    parts = [{"t": "box", "s": [size_x, size_y, 1], "p": [cx, cy, -0.5], "c": "#b9bcc0", "m": "concrete",
              "solid": False, "tag": "floor"}]
    return parts


def yard(x, y, w, d, color="#5fbf4a"):
    """A deliberate patch of grass (front yard, park) on the paved ground."""
    return [{"t": "box", "s": [w, d, 0.16], "p": [x, y, 0.06], "c": color, "m": "grass", "solid": False,
             "tag": "yard"}]


# ------------------------------------------------------------------ measurements (tests / QA)
def _raster(parts, region, step, pred):
    x0, y0, x1, y1 = region
    nx, ny = int((x1 - x0) / step), int((y1 - y0) / step)
    grid = np.zeros((ny, nx), bool)
    xs = x0 + (np.arange(nx) + 0.5) * step
    ys = y0 + (np.arange(ny) + 0.5) * step
    X, Y = np.meshgrid(xs, ys)
    for p in parts:
        if not pred(p):
            continue
        if p["t"] in ("box", "wedge"):
            sx, sy = p["s"][0] / 2, p["s"][1] / 2
        elif p["t"] in ("cyl", "sphere"):
            sx = sy = p.get("r", 1.0)
        else:
            continue
        a = math.radians(p.get("rot", [0, 0, 0])[2])
        dx, dy = X - p["p"][0], Y - p["p"][1]
        lx = dx * math.cos(a) + dy * math.sin(a)
        ly = -dx * math.sin(a) + dy * math.cos(a)
        grid |= (np.abs(lx) <= sx) & (np.abs(ly) <= sy)
    return grid


def _is_building(p):
    return p.get("tag") in BUILDING_TAGS and p["t"] == "box" and p["s"][2] >= 5


def density(parts, region, step=2.0):
    """Share of the region covered by building footprints (0..1)."""
    return float(_raster(parts, region, step, _is_building).mean())


def _is_content(p):
    """Anything that is not bare ground: buildings, streets, sidewalks, plazas, props, trees ...
    Bare = the base floor and plain grass yards/lawns."""
    if p.get("tag") in ("floor",):
        return False
    if p.get("m") == "grass" and p["t"] == "box" and p["s"][2] <= 0.5:
        return False
    return True


def largest_gap(parts, region, step=2.0, where=False):
    """Side length (studs) of the largest square of bare ground in the region (from above).
    where=True: also return the square's centre (x, y) for debugging a set."""
    g = ~_raster(parts, region, step, _is_content)
    dp = np.zeros(g.shape, int)
    best, at = 0, (0, 0)
    for i in range(g.shape[0]):
        for j in range(g.shape[1]):
            if g[i, j]:
                dp[i, j] = 1 if i == 0 or j == 0 else 1 + min(dp[i - 1, j], dp[i, j - 1], dp[i - 1, j - 1])
                if dp[i, j] > best:
                    best, at = dp[i, j], (i, j)
    if where:
        i, j = at
        cx = region[0] + (j + 1 - best / 2) * step
        cy = region[1] + (i + 1 - best / 2) * step
        return best * step, (cx, cy)
    return best * step


GROUND_USED = ("road", "sidewalk", "path", "softfloor", "plaza", "yard", "lawn_base", "lot")


def occupy_existing(plan: CityPlan, parts, ignore=("floor",)):
    """Register the footprint of every placed part as used: buildings, props, and also streets,
    sidewalks, paths, plazas and deliberate yards (nothing is ever built on them)."""
    for p in parts:
        if p.get("tag") in ignore or p["t"] == "text":
            continue
        if p.get("tag") in GROUND_USED and p["t"] == "box":
            sx, sy = p["s"][0] / 2, p["s"][1] / 2
            if p.get("rot") and p["rot"][2] % 180:
                sx, sy = sy, sx
            plan.occupy(p["p"][0] - sx, p["p"][1] - sy, p["p"][0] + sx, p["p"][1] + sy, p["tag"])
            continue
        if p["t"] in ("box", "wedge"):
            sx, sy = p["s"][0] / 2, p["s"][1] / 2
            if p.get("rot") and p["rot"][2] % 180:
                sx = sy = max(sx, sy)
        else:
            sx = sy = p.get("r", 1.0)
        if p["t"] == "box" and p["s"][2] < 0.35:
            continue
        plan.occupy(p["p"][0] - sx, p["p"][1] - sy, p["p"][0] + sx, p["p"][1] + sy, "existing")


def surround(parts, cam_rect, north_y, south_y=None, x_span=(-170, 170), seed=0, kinds=None,
             skyline_floors=(5, 10), second_row=True, palette=None):
    """Make an outdoor location part of a dense city (used by world/locations.py):
    the camera area stays clear, every street side gets a continuous building row, a second row
    behind it and a skyline, so no shot shows empty ground or the end of the city.
    north_y / south_y: street edge where the northern (+y) / southern (-y) building rows start."""
    plan = CityPlan(seed)
    if palette:
        plan.palette = palette
    occupy_existing(plan, parts)
    x0, y0, x1, y1 = cam_rect
    plan.keep_clear(x0, y0, x1, y1)
    plan.street_front(x_span[0], x_span[1], north_y, +1, kinds=kinds)
    if second_row:
        plan.fill(x_span[0], north_y + 22, x_span[1], north_y + 68, yaw=0, cell=(24, 23), kinds=kinds)
    plan.skyline(x_span[0] - 30, x_span[1] + 30, north_y + 82, 0, rows=2, floors=skyline_floors)
    if south_y is not None:
        plan.street_front(x_span[0], x_span[1], south_y, -1, kinds=kinds)
        plan.fill(x_span[0], south_y - 50, x_span[1], south_y - 24, yaw=180, cell=(24, 23), kinds=kinds)
        plan.skyline(x_span[0] - 30, x_span[1] + 30, south_y - 64, 180, rows=1, floors=skyline_floors)
        # the band between both rows left and right of the scene (streets / yards stay free)
        plan.fill(x_span[0], south_y, x_span[1], north_y, yaw=0, cell=(24, 22), kinds=kinds)
    return plan.parts
