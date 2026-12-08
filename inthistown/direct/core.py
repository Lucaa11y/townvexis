"""Keyframe curves and easing (engine independent, pure numpy)."""
from __future__ import annotations

import bisect
import math

import numpy as np


def ease(name: str, x: float) -> float:
    x = min(1.0, max(0.0, x))
    if name == "linear":
        return x
    if name == "in":
        return x * x * x
    if name == "out":
        return 1 - (1 - x) ** 3
    if name == "inout":
        return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2
    if name == "smooth":
        return x * x * (3 - 2 * x)
    if name == "back":                       # overshoot then settle (pop / snap)
        c1 = 1.70158 * 1.2
        c3 = c1 + 1
        return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2
    if name == "elastic":
        if x in (0.0, 1.0):
            return x
        return 2 ** (-10 * x) * math.sin((x * 10 - 0.75) * (2 * math.pi) / 3) + 1
    if name == "step":
        return 1.0 if x >= 1.0 else 0.0
    if name == "bounce":
        n1, d1 = 7.5625, 2.75
        if x < 1 / d1:
            return n1 * x * x
        if x < 2 / d1:
            x -= 1.5 / d1
            return n1 * x * x + 0.75
        if x < 2.5 / d1:
            x -= 2.25 / d1
            return n1 * x * x + 0.9375
        x -= 2.625 / d1
        return n1 * x * x + 0.984375
    return x * x * (3 - 2 * x)


class Curve:
    """Keyframes (t, value, ease-into-this-key).  Values may be scalars or tuples.
    Before the first key the default (rest value) holds, after the last key the last value."""

    def __init__(self, default=0.0):
        self.ts: list[float] = []
        self.vs: list = []
        self.es: list[str] = []
        self.default = default

    def key(self, t, v, e="inout"):
        i = bisect.bisect_left(self.ts, t)
        if i < len(self.ts) and abs(self.ts[i] - t) < 1e-9:
            self.vs[i], self.es[i] = v, e
            return self
        self.ts.insert(i, t)
        self.vs.insert(i, v)
        self.es.insert(i, e)
        return self

    def hold(self, t0, t1, v):
        """Keep value v from t0 to t1 (two keys)."""
        self.key(t0, v, "step" if not self.ts else "inout")
        self.key(t1, v, "linear")
        return self

    def value(self, t):
        if not self.ts:
            return self.default
        if t < self.ts[0]:
            return self.default          # a channel keeps its rest value until its first key
        if t == self.ts[0]:
            return self.vs[0]
        if t >= self.ts[-1]:
            return self.vs[-1]
        i = bisect.bisect_right(self.ts, t)
        t0, t1 = self.ts[i - 1], self.ts[i]
        k = ease(self.es[i], (t - t0) / max(1e-9, t1 - t0))
        a, b = self.vs[i - 1], self.vs[i]
        if isinstance(a, (tuple, list, np.ndarray)):
            return tuple(x + (y - x) * k for x, y in zip(a, b))
        return a + (b - a) * k

    def sample(self, times):
        return np.array([self.value(t) for t in times], dtype=np.float64)


def lerp(a, b, k):
    return a + (b - a) * k


def window(t, t0, t1, fin=0.15, fout=0.15):
    """0..1 envelope that is 1 inside [t0, t1] with smooth edges."""
    if t < t0 - fin or t > t1 + fout:
        return 0.0
    if t < t0:
        return ease("smooth", (t - (t0 - fin)) / fin)
    if t > t1:
        return ease("smooth", 1 - (t - t1) / fout)
    return 1.0
