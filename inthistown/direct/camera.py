"""Directed camera: shot list with real camera moves + projection of world points to the screen.

Shot kinds (all reusable):
  static     fixed position / target
  dolly      straight move pos0 -> pos1 while looking from tgt0 -> tgt1 (push-in, pull-back, crane)
  orbit      circle around a centre (angle a0 -> a1, height h0 -> h1, radius r0 -> r1)
  track      follow a moving point fn(t) with an offset (object / character tracking)
  zoom       lens change (punch-in / dramatic zoom-out) - a dolly with lens keys
Each shot may add a punch (short lens punch-in) and shake (decaying jitter) at given times.
The projection uses the renderer's camera model (vertical 36 mm sensor, 9:16), so UI anchored to
objects sits exactly on them.
"""
from __future__ import annotations

import math

import numpy as np

from .core import ease

SENSOR_H = 36.0
ASPECT = 9 / 16


class Shot:
    def __init__(self, t0, t1, kind="static", name="", subject=None, **kw):
        self.t0, self.t1, self.kind, self.name, self.subject, self.kw = t0, t1, kind, name, subject, kw
        self.punches = kw.pop("punches", [])         # [(t, amount 0..0.3)]
        self.shakes = kw.pop("shakes", [])           # [(t, amount)]

    def raw(self, t):
        kw = self.kw
        u = (t - self.t0) / max(1e-6, self.t1 - self.t0)
        k = ease(kw.get("ease", "inout"), u)
        lens0 = kw.get("lens", 35.0)
        lens = lens0 + (kw.get("lens1", lens0) - lens0) * ease(kw.get("lens_ease", kw.get("ease", "inout")), u)
        roll = kw.get("roll", 0.0) + (kw.get("roll1", kw.get("roll", 0.0)) - kw.get("roll", 0.0)) * k
        if self.kind == "static":
            pos, tgt = np.array(kw["pos"], float), np.array(kw["tgt"], float)
        elif self.kind in ("dolly", "zoom"):
            p0, p1 = np.array(kw["pos"], float), np.array(kw.get("pos1", kw["pos"]), float)
            g0, g1 = np.array(kw["tgt"], float), np.array(kw.get("tgt1", kw["tgt"]), float)
            pos, tgt = p0 + (p1 - p0) * k, g0 + (g1 - g0) * k
        elif self.kind == "orbit":
            c = np.array(kw["center"], float)
            a = math.radians(kw["a0"] + (kw["a1"] - kw["a0"]) * k)
            r = kw["r"] + (kw.get("r1", kw["r"]) - kw["r"]) * k
            h = kw["h"] + (kw.get("h1", kw["h"]) - kw["h"]) * k
            pos = c + np.array([math.cos(a) * r, math.sin(a) * r, h])
            tgt = c + np.array([0, 0, kw.get("tz", 0.0)])
        elif self.kind == "track":
            fn = kw["fn"]
            p = np.array(fn(t), float)
            off0 = np.array(kw["offset"], float)
            off = off0 + (np.array(kw.get("offset1", kw["offset"]), float) - off0) * k
            tgt = p + np.array(kw.get("look", (0, 0, 0)), float)
            pos = p + off
        else:
            raise ValueError(self.kind)
        # lens punch-ins (fast in, slow out) and decaying shake
        for (tp, amt) in self.punches:
            dt = t - tp
            if 0 <= dt < 1.2:
                lens *= 1 + amt * ease("out", dt / 0.08) * math.exp(-max(0.0, dt - 0.08) / 0.35)
        for (ts, amt) in self.shakes:
            dt = t - ts
            if 0 <= dt < 0.45:
                a = amt * (1 - dt / 0.45) ** 2
                pos = pos + a * np.array([math.sin(t * 93.0), math.cos(t * 71.0), math.sin(t * 57.0)]) * 0.35
        return pos, tgt, lens, roll


class CameraTrack:
    def __init__(self, fps, n_frames):
        self.fps, self.F = fps, n_frames
        self.shots: list[Shot] = []

    def add(self, shot: Shot):
        self.shots.append(shot)
        return shot

    def shot_at(self, t):
        cur = None
        for s in self.shots:
            if s.t0 <= t + 1e-9:
                cur = s
        return cur

    def bake(self):
        out = np.zeros((self.F, 8), np.float32)
        for f in range(self.F):
            t = f / self.fps
            s = self.shot_at(t)
            pos, tgt, lens, roll = s.raw(min(t, s.t1 + 0.5))
            out[f, 0:3] = pos
            out[f, 3:6] = tgt
            out[f, 6] = lens
            out[f, 7] = roll
        return out


def basis(cam_row):
    """Camera basis (right, up, forward) like Blender's to_track_quat('-Z', 'Y') + roll."""
    pos, tgt = np.array(cam_row[0:3], float), np.array(cam_row[3:6], float)
    fwd = tgt - pos
    fwd /= max(1e-9, np.linalg.norm(fwd))
    up_w = np.array([0, 0, 1.0])
    right = np.cross(fwd, up_w)
    if np.linalg.norm(right) < 1e-6:
        right = np.array([1.0, 0, 0])
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    roll = math.radians(float(cam_row[7]))
    if roll:
        c, s = math.cos(roll), math.sin(roll)
        right, up = right * c + up * s, -right * s + up * c
    return pos, right, up, fwd


def project(cam_row, p, W=1080, H=1920):
    """World point -> (px, py, depth).  depth <= 0: behind the camera."""
    pos, right, up, fwd = basis(cam_row)
    v = np.array(p, float) - pos
    z = float(v @ fwd)
    if z <= 1e-3:
        return None
    tv = SENSOR_H / 2 / float(cam_row[6])
    th = tv * ASPECT
    x = float(v @ right) / z / th
    y = float(v @ up) / z / tv
    return (W / 2 * (1 + x), H / 2 * (1 - y), z)


def px_per_stud(cam_row, depth, H=1920):
    """How many screen pixels one stud covers at a given depth (for sizing anchored UI)."""
    tv = SENSOR_H / 2 / float(cam_row[6])
    return H / 2 / (tv * depth)
