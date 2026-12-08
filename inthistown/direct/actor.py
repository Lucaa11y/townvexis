"""Directed characters: keyframed channels + locomotion + additive motion layers + IK.

Channel layout = render/blender_scene.apply_frame (V5: 25 channels):
  0 x 1 y 2 z 3 yaw 4 lean 5 twist 6 head pitch(+down) 7 head yaw(+left) 8 head roll
  9 armL fwd 10 armL out 11 armR fwd 12 armR out 13 legL fwd 14 legR fwd 15 eyes 16 mouth
  17 held item 18 root pitch 19 body scale 20 head scale 21 hover 22 outfit sweep 23 outfit reveal
  24 visible
The animation library (POSES, gaits, layers) is generic; a direction script only says WHAT a
character does and WHEN (synchronised to narration words).
"""
from __future__ import annotations

import math

import numpy as np

from ..world.faces import EYES, MOUTHS
from .core import Curve, ease, window

NCH = 25
CH = dict(x=0, y=1, z=2, yaw=3, lean=4, twist=5, hp=6, hy=7, hr=8, alf=9, alo=10, arf=11, aro=12, llf=13,
          lrf=14, eyes=15, mouth=16, held=17, pitch=18, body=19, head=20, hover=21, sweep=22, reveal=23, vis=24)
DEFAULTS = {"body": 1.0, "head": 1.0, "vis": 1.0, "eyes": EYES["neutral"], "mouth": MOUTHS["smile"]}
STEP_CH = {"eyes", "mouth", "held", "vis"}

# ---------------------------------------------------------------- pose library (degrees)
POSES = {
    "stand": dict(lean=0, twist=0, hp=0, hy=0, hr=0, alf=0, alo=4, arf=0, aro=4, llf=0, lrf=0),
    "arms_down": dict(alf=0, alo=4, arf=0, aro=4),
    "cheer": dict(alf=165, alo=22, arf=165, aro=22, lean=-6, hp=-12),
    "fist_pump": dict(arf=150, aro=8, alf=10, alo=6, lean=-4, hp=-8),
    "surprised": dict(alf=35, alo=42, arf=35, aro=42, lean=-9, hp=-8),
    "shocked": dict(alf=70, alo=30, arf=70, aro=30, lean=-12, hp=-10),
    "disappointed": dict(alf=0, alo=0, arf=0, aro=0, lean=16, hp=28),
    "arms_crossed": dict(alf=78, alo=-38, arf=82, aro=-34),
    "hands_hips": dict(alf=-12, alo=48, arf=-12, aro=48),
    "shrug": dict(alf=40, alo=50, arf=40, aro=50, hr=10),
    "point_fwd": dict(arf=88, aro=4),
    "raise_hand": dict(arf=172, aro=6, hp=-6),
    "write": dict(arf=58, aro=-6, lean=14, hp=26),
    "phone": dict(arf=62, aro=-14, alf=20, alo=0, hp=22),
    "relax": dict(alf=165, alo=36, arf=165, aro=36, hp=-6),          # hands behind the head
    "drive": dict(alf=62, alo=-8, arf=62, aro=-8, lean=-6),
    "mow": dict(alf=58, alo=-6, arf=58, aro=-6, lean=10),
    "sit": dict(llf=88, lrf=88),
    "baby_sit": dict(llf=80, lrf=80, alf=35, alo=25, arf=35, aro=25),
    "pray": dict(alf=72, alo=-30, arf=72, aro=-30, hp=10),
    "tap_watch": dict(alf=70, alo=-30, arf=40, aro=-40, hp=24),
}

EXPR = {
    "neutral": ("neutral", "smile"), "smile": ("neutral", "smile"), "happy": ("happy", "laugh"),
    "grin": ("happy", "grin_teeth"), "surprised": ("surprised", "o"), "shocked": ("surprised", "gasp"),
    "sad": ("sad", "frown"), "angry": ("angry", "frown"), "annoyed": ("angry", "neutral"),
    "confused": ("thinking", "wavy"), "think": ("thinking", "neutral"), "smug": ("smug", "smirk"),
    "money": ("money", "grin_teeth"), "scared": ("scared", "scream"), "sleepy": ("sleepy", "neutral"),
    "asleep": ("closed", "closed"), "cry": ("crying", "sad_open"), "determined": ("determined", "neutral"),
    "desperate": ("scared", "wavy"), "dizzy": ("dead", "wavy"), "laugh": ("happy", "laugh"),
}


# ---------------------------------------------------------------- rotation helpers
def _rx(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def _ry(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def _rz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def fwd_vec(yaw_deg):
    """World direction a character with this yaw faces (front of the model = -y)."""
    a = math.radians(yaw_deg)
    return np.array([math.sin(a), -math.cos(a), 0.0])


def yaw_to(dx, dy):
    """Yaw that makes a character face direction (dx, dy)."""
    return math.degrees(math.atan2(dx, -dy))


class Actor:
    def __init__(self, cid, look, fps, n_frames):
        self.id = cid
        self.look = look
        self.fps = fps
        self.F = n_frames
        self.curves = {k: Curve(DEFAULTS.get(k, 0.0)) for k in CH}
        self.moves = []          # (t0, t1, path[N,2], run, z)
        self.attach = []         # (t0, t1, fn(t) -> (x, y, z, yaw))
        self.layers = []         # fn(t, ch_dict) -> None (additive)
        self.events = []         # interaction log for QA: (t, kind, target, distance)
        pr = dict(torso=1.0, legs=1.0, arms=1.0, head=1.0, width=1.0)
        pr.update(look.get("proportions") or {})
        self.pr = pr
        self.scale = look.get("scale", 1.0)
        self.blink_seed = sum(map(ord, cid))

    # ------------------------------------------------------------ keys
    def set(self, t, e="inout", **ch):
        for k, v in ch.items():
            if k in ("eyes", "mouth") and isinstance(v, str):
                v = (EYES if k == "eyes" else MOUTHS)[v]
            self.curves[k].key(t, v, "step" if k in STEP_CH else e)
        return self

    def to(self, t, dur=0.25, e="inout", **ch):
        """Blend channels to new values over dur seconds ending at t (holds the old value until t-dur)."""
        for k in ch:
            self.curves[k].key(t - dur, self.curves[k].value(t - dur), "linear")
        return self.set(t, e, **ch)

    def turn(self, t, yaw, dur=0.25, e="inout"):
        cur = self.curves["yaw"].value(t - dur)
        yaw = cur + ((yaw - cur + 180) % 360 - 180)          # shortest way round
        return self.to(t, dur, e, yaw=yaw)

    def pose(self, t, name, e="inout", dur=0.25, **extra):
        """Blend into a named pose over dur seconds ending at t (e="step": hard cut, e.g. scene start)."""
        p = dict(POSES[name])
        p.update(extra)
        if dur and e != "step":
            for k in p:
                self.curves[k].key(t - dur, self.curves[k].value(t - dur), "linear")
        return self.set(t, e, **p)

    def reset(self, t, keep=("x", "y", "z", "yaw", "vis", "held", "sweep", "reveal")):
        """Hard cut to the rest pose (scene change): every body channel back to its default at t."""
        for k, cv in self.curves.items():
            if k not in keep:
                cv.key(t, DEFAULTS.get(k, 0.0), "step")
        return self

    def expr(self, t, name):
        e, m = EXPR[name]
        return self.set(t, eyes=e, mouth=m)

    def place(self, t, x, y, z=0.0, yaw=None):
        self.set(t, "step", x=x, y=y, z=z)
        if yaw is not None:
            self.set(t, "step", yaw=yaw)
        return self

    def look_at_point(self, t, p, e="inout"):
        """Turn the head towards a world point (within neck limits)."""
        x, y, z = self.pos(t)
        yaw = self.yaw_at(t)
        d = np.array(p, float) - np.array([x, y, z + self.head_height()])
        rel = (math.degrees(math.atan2(d[0], -d[1])) - yaw + 180) % 360 - 180
        pitch = -math.degrees(math.atan2(d[2], math.hypot(d[0], d[1])))
        self.set(t, e, hy=max(-60, min(60, -rel)), hp=max(-35, min(40, pitch)))
        return self

    # ------------------------------------------------------------ locomotion
    def move(self, t0, path, speed=None, t1=None, run=False, z=0.0, face=True):
        """Walk / run along a polyline of (x, y) points.  Either speed (studs/s) or t1."""
        pth = np.array(path, float)
        L = float(np.sum(np.linalg.norm(np.diff(pth, axis=0), axis=1)))
        if t1 is None:
            t1 = t0 + L / (speed or (16.0 if run else 8.5)) + 0.2
        self.moves.append((t0, t1, pth, run, z, face))
        self.set(t0, "step", x=pth[0][0], y=pth[0][1], z=z)
        self.set(t1, "step", x=pth[-1][0], y=pth[-1][1], z=z)
        if face:
            d = pth[-1] - pth[-2]
            self.curves["yaw"].key(t1, yaw_to(d[0], d[1]), "step")
        return t1

    def follow(self, t0, t1, fn):
        """Position from a function fn(t) -> (x, y, z, yaw) (riding a car, pushing a mower ...)."""
        self.attach.append((t0, t1, fn))
        x, y, z, yaw = fn(t1)
        self.set(t1 + 1e-4, "step", x=x, y=y, z=z, yaw=yaw)
        x, y, z, yaw = fn(t0)
        self.set(t0, "step", x=x, y=y, z=z, yaw=yaw)

    @staticmethod
    def _trap(u, a=0.12):
        """Arc-length fraction for a move with soft start / stop (accel phase a of the time)."""
        u = min(1.0, max(0.0, u))
        vmax = 1.0 / (1.0 - a)
        if u < a:
            return 0.5 * vmax * u * u / a
        if u > 1 - a:
            r = 1 - u
            return 1 - 0.5 * vmax * r * r / a
        return 0.5 * vmax * a + vmax * (u - a)

    def _move_at(self, t):
        for (t0, t1, pth, run, z, face) in self.moves:
            if t0 <= t <= t1:
                seg = np.linalg.norm(np.diff(pth, axis=0), axis=1)
                L = seg.sum()
                s = self._trap((t - t0) / (t1 - t0)) * L
                acc = 0.0
                for i, sl in enumerate(seg):
                    if acc + sl >= s or i == len(seg) - 1:
                        k = (s - acc) / max(1e-9, sl)
                        p = pth[i] + (pth[i + 1] - pth[i]) * min(1.0, k)
                        d = pth[i + 1] - pth[i]
                        return p, yaw_to(d[0], d[1]), run, z, s, (t0, t1), face
                    acc += sl
        return None

    # ------------------------------------------------------------ layers
    def osc(self, t0, t1, ch, amp, freq, phase=0.0, fade=0.15, bias=0.0):
        """Additive oscillation on one channel (foot tap, scribble, wiggle, steering ...)."""
        def fn(t, c, ch=ch):
            w = window(t, t0, t1, fade, fade)
            if w > 0:
                c[ch] += w * (bias + amp * math.sin(2 * math.pi * freq * (t - t0) + phase))
        self.layers.append(fn)
        return self

    def hop(self, t0, height=1.2, dur=0.45):
        """A jump (z arc + leg tuck)."""
        def fn(t, c):
            u = (t - t0) / dur
            if 0 <= u <= 1:
                c["z"] += 4 * height * u * (1 - u)
                c["llf"] += 25 * math.sin(math.pi * u)
                c["lrf"] += 25 * math.sin(math.pi * u)
        self.layers.append(fn)
        return self

    def shake(self, t0, t1, amp=6, freq=9):
        """Rattle (trying a locked handle, frustration)."""
        self.osc(t0, t1, "twist", amp, freq)
        self.osc(t0, t1, "lean", amp * 0.5, freq, 1.0)
        return self

    def potty_dance(self, t0, t1):
        """Urgent waiting: crossed knees, hip sway, bouncing."""
        self.osc(t0, t1, "llf", 14, 3.2, 0.0, bias=6)
        self.osc(t0, t1, "lrf", 14, 3.2, math.pi, bias=6)
        self.osc(t0, t1, "twist", 9, 1.6)
        self.osc(t0, t1, "z", 0.12, 6.4)
        return self

    def baby_wiggle(self, t0, t1):
        self.osc(t0, t1, "alf", 22, 2.2)
        self.osc(t0, t1, "arf", 22, 2.2, 1.6)
        self.osc(t0, t1, "llf", 12, 2.6, 0.5)
        self.osc(t0, t1, "lrf", 12, 2.6, 2.1)
        self.osc(t0, t1, "hr", 6, 1.1)
        return self

    # ------------------------------------------------------------ queries
    def head_height(self):
        s = self.scale
        p = self.pr
        return (2.0 * p["legs"] + 2.0 * p["torso"] + 0.06 + 0.62 * p["head"]) * s

    def pos(self, t):
        for (t0, t1, fn) in self.attach:
            if t0 <= t <= t1:
                x, y, z, _ = fn(t)
                return x, y, z
        m = self._move_at(t)
        if m:
            p, _, _, z, *_ = m
            return float(p[0]), float(p[1]), z + self.curves["z"].value(t) * 0
        return (self.curves["x"].value(t), self.curves["y"].value(t), self.curves["z"].value(t))

    def yaw_at(self, t):
        for (t0, t1, fn) in self.attach:
            if t0 <= t <= t1:
                return fn(t)[3]
        m = self._move_at(t)
        if m and m[6]:
            return m[1]
        return self.curves["yaw"].value(t)

    def head(self, t):
        x, y, z = self.pos(t)
        return np.array([x, y, z + self.head_height()])

    def chest(self, t):
        x, y, z = self.pos(t)
        return np.array([x, y, z + (2.0 * self.pr["legs"] + 1.2 * self.pr["torso"]) * self.scale])

    # ------------------------------------------------------------ FK / IK
    def hand_world(self, c, side="r"):
        """World position of a hand for one frame's channel dict (same transforms as the renderer)."""
        s = self.scale * c["body"]
        pr = self.pr
        R_root = _rz(math.radians(c["yaw"])) @ _rx(math.radians(c["pitch"]))
        R_hip = _rz(math.radians(c["twist"])) @ _rx(math.radians(-c["lean"]))
        if side == "r":
            R_sh = _ry(math.radians(-c["aro"])) @ _rx(math.radians(-c["arf"]))
            sh = np.array([1.5 * pr["width"], 0, 1.8 * pr["torso"]])
        else:
            R_sh = _ry(math.radians(c["alo"])) @ _rx(math.radians(-c["alf"]))
            sh = np.array([-1.5 * pr["width"], 0, 1.8 * pr["torso"]])
        hand = np.array([0, 0, -1.65 * pr["arms"]])
        hip = np.array([0, 0, 2.0 * pr["legs"]])
        local = hip + R_hip @ (sh + R_sh @ hand)
        return np.array([c["x"], c["y"], c["z"]]) + s * (R_root @ local)

    def solve_reach(self, t, target, side="r", lean=None):
        """Arm angles (fwd, out) that put the hand on a world point; returns (fwd, out, error)."""
        c = self.channels_at(t)
        if lean is not None:
            c["lean"] = lean
        best = (0, 0, 1e9)
        tgt = np.array(target, float)
        k_f, k_o = ("arf", "aro") if side == "r" else ("alf", "alo")
        for f in range(-30, 181, 5):
            for o in range(-40, 81, 5):
                c[k_f], c[k_o] = f, o
                e = float(np.linalg.norm(self.hand_world(c, side) - tgt))
                if e < best[2]:
                    best = (f, o, e)
        f0, o0, _ = best
        for f in np.arange(f0 - 5, f0 + 5.01, 0.5):
            for o in np.arange(o0 - 5, o0 + 5.01, 0.5):
                c[k_f], c[k_o] = f, o
                e = float(np.linalg.norm(self.hand_world(c, side) - tgt))
                if e < best[2]:
                    best = (float(f), float(o), e)
        return best

    def reach_spot(self, target, yaw, side="r", fwd=None, ground=0.0):
        """Root (x, y) from which the hand reaches a world point.  The arms are rigid (no elbow), so by
        default the shoulder stands exactly one arm length from the target (fwd = horizontal part)."""
        s = self.scale
        if fwd is None:
            arm = 1.65 * self.pr["arms"] * s
            dz = target[2] - (ground + (2.0 * self.pr["legs"] + 1.8 * self.pr["torso"]) * s)
            fwd = math.sqrt(max(0.0, arm * arm - dz * dz)) * 0.97
        sx = (1.5 if side == "r" else -1.5) * self.pr["width"] * s
        a = math.radians(yaw)
        side_w = np.array([math.cos(a) * sx, math.sin(a) * sx])      # Rz(yaw) @ (sx, 0)
        f = fwd_vec(yaw)[:2]
        p = np.array(target[:2], float) - f * fwd - side_w
        return float(p[0]), float(p[1])

    def reach(self, t_start, t_contact, target, side="r", hold=0.0, release=0.3, label="reach", lean=None):
        """Animated reach: the arm moves so the HAND is on the target at t_contact (IK), holds, releases."""
        f, o, err = self.solve_reach(t_contact, target, side, lean)
        k_f, k_o = ("arf", "aro") if side == "r" else ("alf", "alo")
        for k in (k_f, k_o):
            self.curves[k].key(t_start, self.curves[k].value(t_start), "linear")
        self.set(t_contact, "out", **{k_f: f, k_o: o})
        if lean is not None:
            self.set(t_contact, "out", lean=lean)
        if hold > 0:
            self.set(t_contact + hold, "linear", **{k_f: f, k_o: o})
        if release:
            self.set(t_contact + hold + release, "inout", **{k_f: 0, k_o: 4})
            if lean is not None:
                self.set(t_contact + hold + release, "inout", lean=0)
        self.events.append({"t": round(t_contact, 3), "kind": label, "actor": self.id, "side": side,
                            "target": [round(float(v), 2) for v in target], "error": round(err, 3)})
        return f, o, err

    # ------------------------------------------------------------ evaluate
    def channels_at(self, t):
        c = {k: cv.value(t) for k, cv in self.curves.items()}
        m = self._move_at(t)
        if m:
            p, yaw, run, z, s, (t0, t1), face = m
            c["x"], c["y"] = float(p[0]), float(p[1])
            if face:
                # smooth turn into the walking direction
                k = min(1.0, (t - t0) / 0.18)
                d = (yaw - c["yaw"] + 180) % 360 - 180
                c["yaw"] = c["yaw"] + d * ease("smooth", k)
            stride = 4.6 if run else 3.0
            ph = s / stride * math.pi
            w = window(t, t0 + 0.05, t1 - 0.1, 0.12, 0.15)
            la, aa = (55, 60) if run else (32, 28)
            c["llf"] += w * la * math.sin(ph)
            c["lrf"] -= w * la * math.sin(ph)
            c["alf"] -= w * aa * math.sin(ph) * (0.0 if self._arms_busy(t) else 1.0)
            c["arf"] += w * aa * math.sin(ph) * (0.0 if self._arms_busy(t) else 1.0)
            c["z"] += w * (0.22 if run else 0.1) * abs(math.sin(ph))
            c["lean"] += w * (12 if run else 3)
        for (t0, t1, fn) in self.attach:
            if t0 <= t <= t1:
                c["x"], c["y"], c["z"], c["yaw"] = fn(t)
        for fn in self.layers:
            fn(t, c)
        # idle life: breathing sway + blinking (never during closed / happy eyes)
        c["hp"] += 1.2 * math.sin(t * 2.1 + self.blink_seed)
        c["alo"] += 1.5 * math.sin(t * 1.7 + self.blink_seed)
        c["aro"] += 1.5 * math.sin(t * 1.7 + self.blink_seed + 1)
        bp = (t + (self.blink_seed % 17) * 0.13) % 3.1
        if bp < 0.09 and int(c["eyes"]) in (EYES["neutral"], EYES["determined"], EYES["look_left"],
                                             EYES["look_right"], EYES["thinking"]):
            c["eyes"] = EYES["closed"]
        return c

    def _arms_busy(self, t):
        return any(t0 <= t <= t1 for (t0, t1) in getattr(self, "busy", []))

    def hands_busy(self, t0, t1):
        """Arms are held by a pose (mower, phone): no arm swing while walking."""
        self.busy = getattr(self, "busy", []) + [(t0, t1)]
        return self

    def bake(self):
        out = np.zeros((self.F, NCH), np.float32)
        for f in range(self.F):
            c = self.channels_at(f / self.fps)
            for k, i in CH.items():
                out[f, i] = c[k]
        return out
