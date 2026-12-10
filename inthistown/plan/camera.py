"""Automatic camera: shot selection, placement with occlusion tests, motion.

Every shot is solved against the real geometry of the location:
  * the camera may not be inside any object or outside the room
  * rays from the camera to the subject's face (and chest) must be free
  * in group shots every on-stage head must be in frame
If the preferred angle fails, alternative azimuths / distances are tried.
"""
from __future__ import annotations

import math

import numpy as np

from .. import config as _cfg
_FPS = _cfg.load_config()["video"]["fps"]

from .nav import ray_hits_box

SENSOR_H = 36.0
ASPECT = 9 / 16

# V6: captions sit in the exact frame centre (CAPTION_STANDARD.md), so the aim point drops further below
# the head: faces land in the upper part of the frame, not under the word (pre-V6 drops in brackets).
SHOT = {   # distance, height offset vs head, lens, target drop below head
    "close": (5.2, 0.1, 42, 0.85),       # (0.35)
    "medium": (9.5, 0.6, 35, 1.4),       # (1.0)
    "wide": (17.0, 3.5, 28, 1.8),
    "ots": (7.5, 0.4, 38, 0.9),          # (0.6)
    "push": (11.0, 0.5, 36, 1.0),        # (0.7)
    "low": (8.0, -3.0, 30, 0.6),
    "high": (10.0, 7.0, 32, 1.2),
    "dutch": (5.8, 0.2, 40, 0.8),        # (0.4)
    "track": (9.0, 1.0, 33, 1.3),        # (1.0)
    "reveal": (5.5, 0.4, 36, 0.9),       # (0.5)
}


def vfov(lens):
    return 2 * math.atan(SENSOR_H / 2 / lens)


def hfov(lens):
    return 2 * math.atan(math.tan(vfov(lens) / 2) * ASPECT)


def boxes3d(loc):
    out = []
    for p in loc["parts"]:
        if p.get("tag") in ("floor", "ceiling", "rug", "road", "sidewalk", "softfloor", "path"):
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
        if abs(rot[0]) > 45 or abs(rot[1]) > 45:
            sy, sz = sz, sy
        if max(sx, sy, sz) < 0.6:
            continue
        yaw = math.radians(rot[2])
        c, s = abs(math.cos(yaw)), abs(math.sin(yaw))
        ex, ey = (sx * c + sy * s) / 2, (sx * s + sy * c) / 2
        x, y, z = p["p"]
        out.append((x - ex, y - ey, z - sz / 2, x + ex, y + ey, z + sz / 2))
    return out


class CameraSolver:
    def __init__(self, loc):
        self.loc = loc
        self.boxes = boxes3d(loc)
        self.cb = loc["cam"]

    def inside_object(self, p, pad=0.45):
        for b in self.boxes:
            if (b[0] - pad < p[0] < b[3] + pad and b[1] - pad < p[1] < b[4] + pad
                    and b[2] - pad < p[2] < b[5] + pad):
                return True
        return False

    def occluded(self, cam, target, extra_boxes=()):
        d = np.array(target) - np.array(cam)
        L = float(np.linalg.norm(d))
        if L < 1e-6:
            return False
        d = d / L
        for b in list(self.boxes) + list(extra_boxes):
            # ignore boxes containing the target (e.g. character standing in a doorway frame)
            if b[0] <= target[0] <= b[3] and b[1] <= target[1] <= b[4] and b[2] <= target[2] <= b[5]:
                continue
            h = ray_hits_box(cam, d, b, L - 0.6)
            if h is not None and h > 0.3:
                return True
        return False

    def foreground_clutter(self, cam, target, lens, near=3.5):
        """A prop right in front of the lens (a car roof, a counter) that fills part of the frame.
        The ray tests only look at the subject, so this is checked separately: a 4x4x3 grid of points
        on each nearby box, any point closer than 1.6*near and inside the frame counts."""
        for b in self.boxes:
            c = [min(max(cam[k], b[k]), b[k + 3]) for k in range(3)]
            if math.dist(c, cam) >= near or (b[5] - b[2]) <= 0.4:
                continue
            for fx in (0.0, 0.33, 0.67, 1.0):
                for fy in (0.0, 0.33, 0.67, 1.0):
                    for fz in (0.0, 0.5, 1.0):
                        q = (b[0] + (b[3] - b[0]) * fx, b[1] + (b[4] - b[1]) * fy, b[2] + (b[5] - b[2]) * fz)
                        if math.dist(q, cam) < near * 1.6 and self.in_frame(cam, target, q, lens, 1.0):
                            return True
        return False

    def clamp(self, p):
        c = self.cb
        return [min(max(p[0], c[0]), c[2]), min(max(p[1], c[1]), c[3]), min(max(p[2], c[4]), c[5])]

    def in_frame(self, cam, target, point, lens, margin=0.85):
        f = np.array(target) - np.array(cam)
        f /= np.linalg.norm(f) + 1e-9
        up = np.array([0, 0, 1.0])
        r = np.cross(f, up)
        r /= np.linalg.norm(r) + 1e-9
        u = np.cross(r, f)
        v = np.array(point) - np.array(cam)
        z = v @ f
        if z <= 0.3:
            return False
        x, y = (v @ r) / z, (v @ u) / z
        return abs(x) < math.tan(hfov(lens) / 2) * margin and abs(y) < math.tan(vfov(lens) / 2) * margin

    def solve(self, kind, subject, facing_yaw, heads, side=1, char_boxes=(), lift=0.0, dist_mul=1.0):
        """Find a camera position for a shot.

        subject: (x,y,zhead) ; heads: list of all on-stage head positions (for wide / checks)
        Returns (cam_pos, target, lens, quality) where quality 1.0 = fully clean.
        """
        dist, hoff, lens, drop = SHOT.get(kind, SHOT["medium"])
        dist *= dist_mul
        drop -= lift
        if kind == "wide" and len(heads) > 1:
            xs = [h[0] for h in heads]
            ys = [h[1] for h in heads]
            spread = max(max(xs) - min(xs), max(ys) - min(ys))
            dist = max(dist, spread / (2 * math.tan(hfov(lens) / 2)) * 1.25 + 4)
            subject = (float(np.mean(xs)), float(np.mean(ys)), float(np.mean([h[2] for h in heads])))
        target = [subject[0], subject[1], subject[2] - drop]
        base = math.radians(facing_yaw)
        best = None
        az_offsets = [25 * side, 40 * side, 10 * side, 55 * side, -10 * side, -30 * side, 70 * side,
                      -50 * side, 85 * side, -70 * side, 110 * side, 180]
        if kind == "ots":
            az_offsets = [32 * side, 45 * side, 25 * side, -32 * side] + az_offsets
        for scale in (1.0, 0.82, 0.66, 0.5, 1.25):
            for k, off in enumerate(az_offsets):
                a = base + math.radians(off)
                fwd = (math.sin(a), -math.cos(a))
                d = dist * scale
                p = [subject[0] + fwd[0] * d, subject[1] + fwd[1] * d, subject[2] + hoff * (0.6 + 0.4 * scale)]
                p = self.clamp(p)
                if self.inside_object(p):
                    continue
                if math.dist(p[:2], subject[:2]) < 2.6:
                    continue
                bad = 0.0
                if self.occluded(p, subject, char_boxes):
                    bad += 1.0
                if self.occluded(p, (subject[0], subject[1], subject[2] - 1.5), char_boxes):
                    bad += 0.4
                if not self.in_frame(p, target, subject, lens):
                    bad += 1.0
                if self.foreground_clutter(p, target, lens):
                    bad += 0.6
                if kind == "wide":
                    for h in heads:
                        if not self.in_frame(p, target, h, lens, 0.92):
                            bad += 0.5
                        if self.occluded(p, h):
                            bad += 0.3
                q = 1.0 - min(1.0, bad) - 0.012 * k - 0.15 * abs(1 - scale)
                if best is None or q > best[3]:
                    best = (p, target, lens, q)
                if bad == 0 and k < 3 and scale == 1.0:
                    return best
            if best and best[3] > 0.8:
                return best
        if best is None:   # fall back: straight in front, high up
            p = self.clamp([subject[0], subject[1] - dist, subject[2] + 3])
            best = (p, target, lens, 0.0)
        return best


def shot_motion(kind, cam0, target, n, rng, subj_track=None):
    """Per-frame camera positions/targets for one shot.

    subj_track: array [n, 3] of subject head positions to follow (moving subjects).
    """
    cam0 = np.array(cam0, dtype=float)
    tgt0 = np.array(target, dtype=float)
    out_c = np.zeros((n, 3))
    out_t = np.zeros((n, 3))
    off = cam0 - tgt0
    # gentle handheld drift (low frequency, small amplitude -> no shaking)
    ph = rng.uniform(0, 6.28, 3)
    for i in range(n):
        k = i / max(1, n - 1)
        e = k * k * (3 - 2 * k)
        if subj_track is not None:
            tgt = subj_track[i] - np.array([0, 0, tgt0[2] * 0 + (subj_track[0][2] - tgt0[2])])
        else:
            tgt = tgt0
        if kind == "push":
            c = tgt + off * (1.25 - 0.45 * e)
        elif kind == "reveal":
            c = tgt + off * (0.85 + 1.0 * e) + np.array([0, 0, 2.5 * e])
        elif kind in ("close", "dutch"):
            c = tgt + off * (1.0 - 0.10 * e)
        elif kind == "wide":
            c = tgt + off * (1.0 - 0.06 * e)
            c[0] += 1.5 * (e - 0.5)
        elif kind == "low":
            c = tgt + off * (1.0 - 0.12 * e)
        else:
            c = tgt + off * (1.0 - 0.08 * e)
        ts = i / _FPS                                # drift speed in seconds, not frames
        drift = np.array([math.sin(ts * 0.7 + ph[0]), math.sin(ts * 0.53 + ph[1]),
                          math.sin(ts * 0.61 + ph[2])]) * 0.06
        out_c[i] = c + drift
        out_t[i] = tgt + drift * 0.5
    return out_c, out_t
