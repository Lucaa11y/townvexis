"""Grid navigation: occupancy grid + A* + path smoothing + free-spot search."""
from __future__ import annotations

import heapq
import math

import numpy as np

from ..world.locations import obstacles

CELL = 0.5
CHAR_R = 1.35


class NavGrid:
    def __init__(self, loc: dict):
        b = loc["bounds"]
        self.x0, self.y0 = b[0], b[1]
        self.w = int(math.ceil((b[2] - b[0]) / CELL)) + 1
        self.h = int(math.ceil((b[3] - b[1]) / CELL)) + 1
        self.base = np.zeros((self.w, self.h), dtype=bool)
        self.boxes = obstacles(loc)
        for x0, y0, x1, y1, _, _ in self.boxes:
            self._fill(self.base, x0 - CHAR_R, y0 - CHAR_R, x1 + CHAR_R, y1 + CHAR_R)
        # the border of the walkable area is blocked too
        self.base[0, :] = self.base[-1, :] = True
        self.base[:, 0] = self.base[:, -1] = True

    def _fill(self, g, x0, y0, x1, y1):
        i0 = max(0, int((x0 - self.x0) / CELL))
        i1 = min(self.w - 1, int(math.ceil((x1 - self.x0) / CELL)))
        j0 = max(0, int((y0 - self.y0) / CELL))
        j1 = min(self.h - 1, int(math.ceil((y1 - self.y0) / CELL)))
        if i0 <= i1 and j0 <= j1:
            g[i0:i1 + 1, j0:j1 + 1] = True

    def cell(self, x, y):
        return (min(self.w - 1, max(0, int(round((x - self.x0) / CELL)))),
                min(self.h - 1, max(0, int(round((y - self.y0) / CELL)))))

    def pos(self, c):
        return (self.x0 + c[0] * CELL, self.y0 + c[1] * CELL)

    def grid_with(self, others: list[tuple], radius: float = 2.4):
        g = self.base.copy()
        for (x, y) in others:
            self._fill(g, x - radius, y - radius, x + radius, y + radius)
        return g

    def is_free(self, x, y, others=()):
        g = self.grid_with(others) if others else self.base
        i, j = self.cell(x, y)
        return not g[i, j]

    def nearest_free(self, x, y, others=(), max_r: float = 14.0):
        g = self.grid_with(others) if others else self.base
        ci, cj = self.cell(x, y)
        if not g[ci, cj]:
            return self.pos((ci, cj))
        best = None
        R = int(max_r / CELL)
        for r in range(1, R):
            for di in range(-r, r + 1):
                for dj in (-r, r) if abs(di) != r else range(-r, r + 1):
                    i, j = ci + di, cj + dj
                    if 0 <= i < self.w and 0 <= j < self.h and not g[i, j]:
                        d = di * di + dj * dj
                        if best is None or d < best[0]:
                            best = (d, (i, j))
            if best:
                return self.pos(best[1])
        return (x, y)

    def path(self, start, goal, others=()):
        g = self.grid_with(others) if others else self.base.copy()
        s = self.cell(*start)
        e = self.cell(*self.nearest_free(goal[0], goal[1], others))
        g[s] = False             # allow leaving a blocked start
        if s == e:
            return [tuple(start), tuple(goal)]
        openq = [(0.0, s)]
        came = {s: None}
        cost = {s: 0.0}
        nbrs = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414),
                (-1, -1, 1.414)]
        while openq:
            _, c = heapq.heappop(openq)
            if c == e:
                break
            for di, dj, w in nbrs:
                n = (c[0] + di, c[1] + dj)
                if not (0 <= n[0] < self.w and 0 <= n[1] < self.h) or g[n]:
                    continue
                if di and dj and (g[c[0] + di, c[1]] or g[c[0], c[1] + dj]):
                    continue    # no corner cutting
                nc = cost[c] + w
                if nc < cost.get(n, 1e9):
                    cost[n] = nc
                    came[n] = c
                    heapq.heappush(openq, (nc + math.hypot(e[0] - n[0], e[1] - n[1]), n))
        if e not in came:
            return None
        cells = []
        c = e
        while c is not None:
            cells.append(c)
            c = came[c]
        cells.reverse()
        pts = [self.pos(c) for c in cells]
        pts[0] = tuple(start)
        return self._smooth(pts, g)

    def _los(self, a, b, g):
        n = int(math.hypot(b[0] - a[0], b[1] - a[1]) / (CELL * 0.5)) + 1
        for k in range(n + 1):
            x = a[0] + (b[0] - a[0]) * k / n
            y = a[1] + (b[1] - a[1]) * k / n
            if g[self.cell(x, y)]:
                return False
        return True

    def _smooth(self, pts, g):
        out = [pts[0]]
        i = 0
        while i < len(pts) - 1:
            j = len(pts) - 1
            while j > i + 1 and not self._los(pts[i], pts[j], g):
                j -= 1
            out.append(pts[j])
            i = j
        return out


def ray_hits_box(o, d, box, tmax):
    """Slab test. box = (x0,y0,z0,x1,y1,z1). Returns hit distance or None."""
    t0, t1 = 0.0, tmax
    for a in range(3):
        if abs(d[a]) < 1e-9:
            if o[a] < box[a] or o[a] > box[a + 3]:
                return None
        else:
            ta = (box[a] - o[a]) / d[a]
            tb = (box[a + 3] - o[a]) / d[a]
            if ta > tb:
                ta, tb = tb, ta
            t0, t1 = max(t0, ta), min(t1, tb)
            if t0 > t1:
                return None
    return t0
