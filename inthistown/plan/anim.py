"""Procedural character animation (pure Python / numpy, engine independent).

Channel layout of one character frame (see render/blender_scene.apply_frame):
  0 x, 1 y, 2 z, 3 yaw, 4 torso lean (+forward), 5 torso twist, 6 head pitch (+down),
  7 head yaw (+left), 8 head roll, 9 armL fwd, 10 armL out, 11 armR fwd, 12 armR out,
  13 legL fwd, 14 legR fwd, 15 eyes cell, 16 mouth cell, 17 held item (0 = none),
  18 root pitch (lying down)

Actions are layered: a base stance (stand / walk / run / sit / lie) plus a
gesture with a smooth weight envelope, plus head look-at, blinking, an
expression and lip sync.  Every action is chosen by the story beat, never at
random; only idle micro-motion uses noise.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from ..world.faces import EYES, MOUTHS

NCH = 22
# 19 body scale (x look scale), 20 head scale, 21 hover height: persistent body morphs (V3:
# shrink / grow / bighead / float), animated with a small overshoot so a change reads as a 'pop'
MORPH_CH = {"body": 19, "head": 20, "hover": 21}
MORPH_DEFAULT = {19: 1.0, 20: 1.0, 21: 0.0}
J = dict(lean=4, twist=5, hpitch=6, hyaw=7, hroll=8, alf=9, alo=10, arf=11, aro=12, llf=13, lrf=14)

# expression presets: (eyes, mouth)
EXPR = {
    "neutral": ("neutral", "smile"), "happy": ("happy", "laugh"), "smile": ("neutral", "smile"),
    "sad": ("sad", "frown"), "angry": ("angry", "frown"), "surprised": ("surprised", "o"),
    "afraid": ("scared", "wavy"), "scared": ("scared", "scream"), "think": ("thinking", "neutral"),
    "cry": ("crying", "sad_open"), "laugh": ("happy", "laugh"), "smug": ("smug", "smirk"),
    "confused": ("thinking", "wavy"), "determined": ("determined", "neutral"), "money": ("money", "grin_teeth"),
    "dizzy": ("dead", "wavy"), "shocked": ("surprised", "gasp"), "sleepy": ("sleepy", "neutral"),
}

ACTION_EXPR = {
    "talk": "neutral", "point": "determined", "wave": "happy", "pick_up": "neutral", "give": "smile",
    "startle": "shocked", "cry": "cry", "laugh": "laugh", "argue": "angry", "run_away": "scared",
    "think": "think", "surprised": "shocked", "afraid": "afraid", "scared": "scared", "angry": "angry",
    "happy": "happy", "cheer": "happy", "jump": "happy", "wake_up": "sleepy", "shrug": "confused",
    "facepalm": "sad", "hug": "happy", "fall": "dizzy", "dance": "happy", "look_around": "afraid",
    "look_up": "surprised", "sneeze": "shocked", "dizzy": "dizzy", "dig": "determined", "confused": "confused",
    "determined": "determined", "sad": "sad", "smug": "smug", "nod": "smile", "shake_head": "angry",
    "walk_to": None, "run_to": "determined", "run": "determined", "sit": None, "stand_up": None,
    "look_at": None, "idle": None, "lie": "sleepy",
    # physical story actions (v2)
    "chase": "determined", "grab": "determined", "shove": "angry", "pull": "determined", "reach": "afraid",
    "hide": "afraid", "bang": "scared", "collapse": "cry", "freeze": "neutral", "smile": "smile",
    "sleepy": "sleepy", "shocked": "shocked", "stagger": "shocked",
}

LOCOMOTION = {"walk_to", "run_to", "run_away", "run", "slide"}
GESTURES = {"talk", "argue", "point", "wave", "pick_up", "give", "hold", "startle", "cry", "laugh", "think",
            "surprised", "shocked", "afraid", "scared", "angry", "happy", "cheer", "shrug", "facepalm", "nod",
            "shake_head", "hug", "dance", "look_around", "look_up", "sneeze", "dizzy", "dig", "confused",
            "determined", "sad", "smug", "grab", "shove", "stagger", "reach", "hide", "bang", "collapse",
            "freeze", "smile", "sleepy"}
KNOWN_ACTIONS = GESTURES | LOCOMOTION | {"sit", "stand_up", "wake_up", "look_at", "jump", "fall", "lie", "idle",
                                         "chase", "pull",
                                         # V3 body morphs and magic movement
                                         "grow", "shrink", "bighead", "float", "land", "normal", "teleport"}
WALK_SPEED, RUN_SPEED = 9.0, 17.0


def smoothstep(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def envelope(t, t0, t1, fin=0.18, fout=0.22):
    if t < t0 or t > t1:
        return 0.0
    return min(smoothstep((t - t0) / fin), smoothstep((t1 - t) / fout))


# ------------------------------------------------------------------ gestures
def gesture_pose(kind: str, lt: float, dur: float, rng_phase: float = 0.0) -> dict:
    """Joint targets for a gesture at local time lt (seconds since start)."""
    s = math.sin
    w = 2 * math.pi
    p = {}
    if kind == "talk":
        p = dict(arf=25 + 18 * s(w * 1.4 * lt + rng_phase), aro=12, alf=10 + 10 * s(w * 1.1 * lt + 1),
                 alo=8, hpitch=4 * s(w * 2.2 * lt), lean=3)
    elif kind == "argue":
        p = dict(arf=45 + 30 * s(w * 2.2 * lt), aro=25, alf=45 + 30 * s(w * 2.2 * lt + 2.5), alo=25,
                 lean=9, hpitch=-4 + 6 * s(w * 2.2 * lt))
    elif kind == "point":
        p = dict(arf=88, aro=4, alf=5, alo=6, lean=4, hpitch=-2)
    elif kind == "wave":
        p = dict(arf=15, aro=150 + 22 * s(w * 2.6 * lt), alf=0, alo=6, hroll=5 * s(w * 1.3 * lt))
    elif kind == "pick_up":
        k = smoothstep(lt / 0.35) * (1 - smoothstep((lt - 0.55) / 0.35))
        p = dict(lean=38 * k, arf=75 * k + 40 * (1 - k), aro=6, alf=60 * k, alo=6, hpitch=20 * k,
                 llf=-10 * k, lrf=-10 * k)
    elif kind == "give":
        p = dict(arf=80, aro=2, alf=10, alo=6, lean=6)
    elif kind == "hold":
        p = dict(arf=40, aro=6)
    elif kind == "startle":
        k = math.exp(-lt * 4)
        p = dict(alf=40 + 60 * k, alo=55 + 40 * k, arf=40 + 60 * k, aro=55 + 40 * k, lean=-14 * k - 3,
                 hpitch=-10 * k)
    elif kind == "cry":
        p = dict(arf=150, aro=-28, alf=150, alo=-28, hpitch=24, lean=10 + 2 * s(w * 3 * lt),
                 hroll=3 * s(w * 3.3 * lt))
    elif kind == "laugh":
        p = dict(lean=-10 + 6 * s(w * 3 * lt), hpitch=-14 + 6 * s(w * 3 * lt), arf=28, aro=-18, alf=28,
                 alo=-18)
    elif kind == "think":
        p = dict(arf=140, aro=-30, alf=35, alo=-25, hroll=10, hpitch=-6, hyaw=10)
    elif kind in ("surprised", "shocked"):
        k = 1 - math.exp(-lt * 10)
        p = dict(alf=30 * k, alo=55 * k, arf=30 * k, aro=55 * k, lean=-6 * k, hpitch=-8 * k)
    elif kind in ("afraid", "scared"):
        sh = 2.5 * s(w * 9 * lt)
        p = dict(alf=70, alo=-25 + sh, arf=70, aro=-25 - sh, lean=12, hpitch=8, llf=-12, lrf=-12,
                 hroll=sh)
    elif kind == "angry":
        p = dict(alf=8, alo=22 + 4 * s(w * 4 * lt), arf=8, aro=22 + 4 * s(w * 4 * lt), lean=7, hpitch=4)
    elif kind in ("happy",):
        p = dict(alo=22, aro=22, alf=10, arf=10, hroll=6 * s(w * 1.2 * lt), lean=-3)
    elif kind == "cheer":
        p = dict(alo=165 + 10 * s(w * 3 * lt), aro=165 + 10 * s(w * 3 * lt + 1), alf=5, arf=5, lean=-6)
    elif kind == "shrug":
        k = smoothstep(lt / 0.25)
        p = dict(alf=25 * k, alo=40 * k, arf=25 * k, aro=40 * k, hroll=12 * k, hpitch=-3)
    elif kind == "facepalm":
        p = dict(arf=150, aro=-32, alf=5, alo=5, hpitch=22, lean=6)
    elif kind == "nod":
        p = dict(hpitch=12 * s(w * 2.2 * lt))
    elif kind == "shake_head":
        p = dict(hyaw=28 * s(w * 2.4 * lt), alo=12, aro=12)
    elif kind == "hug":
        p = dict(alf=88, alo=-22, arf=88, aro=-22, lean=6)
    elif kind == "dance":
        p = dict(alo=100 + 60 * s(w * 2 * lt), aro=100 - 60 * s(w * 2 * lt), lean=6 * s(w * 2 * lt),
                 hroll=10 * s(w * 2 * lt), llf=20 * s(w * 2 * lt), lrf=-20 * s(w * 2 * lt))
    elif kind == "look_around":
        p = dict(hyaw=55 * s(w * 0.55 * lt), hpitch=-4, alo=8, aro=8)
    elif kind == "look_up":
        p = dict(hpitch=-38, lean=-6, alo=14, aro=14)
    elif kind == "sneeze":
        k = smoothstep(lt / 0.45)
        b = math.exp(-max(0, lt - 0.45) * 6) if lt > 0.45 else 0
        p = dict(lean=-14 * k * (1 - b) + 26 * b, hpitch=-20 * k * (1 - b) + 30 * b, arf=60 * b, aro=-20 * b,
                 alf=60 * b, alo=-20 * b)
    elif kind == "dizzy":
        p = dict(hroll=14 * s(w * 0.9 * lt), hyaw=14 * math.cos(w * 0.9 * lt), lean=4 * s(w * 0.9 * lt),
                 alo=25, aro=25)
    elif kind == "dig":
        sw = s(w * 1.8 * lt)
        p = dict(lean=32, arf=80 + 40 * sw, aro=-12, alf=80 + 40 * sw, alo=-12, hpitch=18)
    elif kind == "confused":
        p = dict(hroll=16, alf=20, alo=30, arf=40, aro=10, hpitch=-4)
    elif kind == "determined":
        p = dict(lean=6, alo=14, aro=14, alf=6, arf=6, hpitch=3)
    elif kind == "sad":
        p = dict(hpitch=18, lean=7, alf=3, arf=3, alo=2, aro=2)
    elif kind == "smug":
        p = dict(alf=58, alo=-42, arf=62, aro=-40, lean=-5, hroll=-7, hpitch=-6)
    elif kind == "grab":
        # fast lunge: right arm shoots forward, body leans in, then holds
        k = smoothstep(lt / 0.18)
        p = dict(arf=92 * k, aro=-6 * k, alf=25 * k, alo=10, lean=16 * k - 4 * smoothstep((lt - 0.3) / 0.4),
                 hpitch=6 * k)
    elif kind == "shove":
        k = smoothstep(lt / 0.12)
        back = smoothstep((lt - 0.35) / 0.35)
        p = dict(arf=95 * k - 25 * back, alf=95 * k - 25 * back, aro=-8, alo=-8, lean=22 * k - 12 * back,
                 hpitch=4)
    elif kind == "stagger":
        k = math.exp(-lt * 3.5)
        p = dict(alf=50 * k + 20, alo=60 * k + 10, arf=50 * k + 20, aro=60 * k + 10, lean=-18 * k,
                 hpitch=-14 * k, hroll=8 * k * s(w * 3 * lt))
    elif kind == "reach":
        k = smoothstep(lt / 0.3)
        p = dict(arf=88 * k, aro=-4, alf=55 * k, alo=4, lean=14 * k, hpitch=-4)
    elif kind == "hide":
        k = smoothstep(lt / 0.3)
        p = dict(lean=34 * k, hpitch=10 * k + 14 * s(w * 0.6 * lt) * k, alf=95 * k, alo=-20, arf=95 * k,
                 aro=-20, llf=-18 * k, lrf=-18 * k)
    elif kind == "bang":
        hit = abs(s(w * 2.6 * lt))
        p = dict(arf=70 + 45 * hit, aro=-6, alf=70 + 45 * abs(s(w * 2.6 * lt + 1.6)), alo=-6, lean=10 + 4 * hit,
                 hpitch=4)
    elif kind == "collapse":
        k = smoothstep(lt / 0.5)
        p = dict(lean=40 * k, hpitch=26 * k, alf=40 * k, arf=40 * k, alo=-10, aro=-10, llf=-30 * k, lrf=-30 * k)
    elif kind == "freeze":
        p = dict(alf=22, alo=14, arf=-12, aro=10, lean=2, llf=12, lrf=-10)
    elif kind == "dizzy_fall":
        p = {}
    return p


# ------------------------------------------------------------------ data
@dataclass
class Seg:
    t0: float
    t1: float
    kind: str
    target: object = None          # char id or position
    item: str | None = None
    path: list | None = None       # [(x,y)] for locomotion
    speed: float = 0.0
    seat: tuple | None = None      # (x, y, z, yaw) for sit / lie


@dataclass
class CharTrack:
    cid: str
    scale: float
    start_pos: tuple               # per scene (x, y, yaw)
    segs: list = field(default_factory=list)
    stance: list = field(default_factory=list)       # (t0, kind, seat)
    presence: list = field(default_factory=list)     # (t0, t1, (x,y,yaw)) on stage intervals
    expr: list = field(default_factory=list)         # (t0, t1, name)
    looks: list = field(default_factory=list)        # (t0, t1, target)
    held: list = field(default_factory=list)         # (t0, t1, item)
    speech: list = field(default_factory=list)       # (t0, t1, phonemes)
    morph: list = field(default_factory=list)        # (t0, channel, target value, duration)


# ------------------------------------------------------------------ lip sync
VOWEL_BIG = set("ɑæaʌɔAOWIYɐ")
VOWEL_EE = set("iɪeɛE")
VOWEL_O = set("uʊoQɒw")
CLOSED = set("mbp")


def mouth_for(phonemes: str, frac: float) -> str:
    chars = [c for c in phonemes if c.isalpha() or c in "ɑæʌɔɐɪɛʊɒðθŋʃʒɹɾʔ"]
    if not chars:
        return "talk_small"
    c = chars[min(len(chars) - 1, int(frac * len(chars)))]
    if c in CLOSED:
        return "closed"
    if c in VOWEL_BIG:
        return "talk_big"
    if c in VOWEL_EE:
        return "talk_ee"
    if c in VOWEL_O:
        return "o"
    return "talk_small"


# ------------------------------------------------------------------ evaluation
def _path_pos(path, d):
    """Position and heading at distance d along a polyline."""
    for (x0, y0), (x1, y1) in zip(path, path[1:]):
        L = math.hypot(x1 - x0, y1 - y0)
        if d <= L or L == 0:
            k = d / L if L else 0
            return x0 + (x1 - x0) * k, y0 + (y1 - y0) * k, math.degrees(math.atan2(x1 - x0, -(y1 - y0)))
        d -= L
    (x0, y0), (x1, y1) = path[-2], path[-1]
    return x1, y1, math.degrees(math.atan2(x1 - x0, -(y1 - y0)))


def path_length(path):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(path, path[1:]))


def yaw_to(dx, dy):
    return math.degrees(math.atan2(dx, -dy))


def ang_diff(a, b):
    return (a - b + 180) % 360 - 180


def head_z(row, scale):
    """Height of the eyes for one frame row [x, y, z, ..., body, head, hover], so the camera and the
    effects follow a grown / shrunk / big-headed / floating character."""
    body = float(row[19]) if len(row) > 19 and row[19] > 0 else 1.0
    head = float(row[20]) if len(row) > 20 and row[20] > 0 else 1.0
    return float(row[2]) + (4.75 + 0.9 * (head - 1)) * scale * body


def ease_back(x, over=1.6):
    """0..1 with a small overshoot (a squash-and-stretch 'pop')."""
    x = min(1.0, max(0.0, x)) - 1
    return 1 + x * x * ((over + 1) * x + over)


def morph_value(tr, ch, t):
    v = MORPH_DEFAULT[ch]
    for (t0, c, target, dur) in sorted(tr.morph, key=lambda m: m[0]):
        if c != ch or t0 > t:
            continue
        k = (t - t0) / max(0.05, dur)
        v = v + (target - v) * (ease_back(k) if ch != 21 else smoothstep(k))
    return v


def evaluate(tracks: list[CharTrack], fps: int, n_frames: int, head_pos_fn=None, seed: int = 0) -> np.ndarray:
    """Return array [C, F, NCH]."""
    out = np.zeros((len(tracks), n_frames, NCH), dtype=np.float32)
    rng = np.random.default_rng(seed)
    for ci, tr in enumerate(tracks):
        yaw_s = None
        blink_next = rng.uniform(1.0, 3.0)
        phase = rng.uniform(0, 6.28)
        pos = None
        cur_pres = None
        for f in range(n_frames):
            t = f / fps
            fr = out[ci, f]
            for ch_ in MORPH_DEFAULT:
                fr[ch_] = morph_value(tr, ch_, t) if tr.morph else MORPH_DEFAULT[ch_]
            # ---- presence
            pres = next((p for p in tr.presence if p[0] <= t < p[1]), None)
            if pres is None:
                fr[2] = -300.0
                fr[15] = EYES["neutral"]
                fr[16] = MOUTHS["smile"]
                yaw_s = None
                pos = None
                continue
            if pos is None or pres is not cur_pres:
                pos = [pres[2][0], pres[2][1]]
                yaw_s = pres[2][2]
                cur_pres = pres
            base_yaw = yaw_s
            # ---- locomotion
            # only movements of the current stay on stage: a run that the previous scene cut off must not
            # drag the character back to the old location
            loco = next((s for s in tr.segs if s.kind in LOCOMOTION and s.t0 <= t < s.t1 and s.path
                         and s.t0 >= pres[0] - 1e-6), None)
            moving = False
            gait = None
            gait_v = 0.0
            if loco:
                L = path_length(loco.path)
                dur = max(0.05, loco.t1 - loco.t0)
                k = (t - loco.t0) / dur
                # ease in/out on the distance
                d = L * (k * k * (3 - 2 * k) * 0.35 + k * 0.65)
                x, y, hd = _path_pos(loco.path, min(L, d))
                pos = [x, y]
                if loco.kind == "slide":
                    # pushed backwards: position moves, body keeps facing the pusher, no steps
                    k = (t - loco.t0) / dur
                    d = L * (1 - (1 - k) ** 3)
                    x, y, _ = _path_pos(loco.path, min(L, d))
                    pos = [x, y]
                elif L > 0.3:
                    base_yaw = hd
                    moving = True
                    gait = "run" if loco.kind in ("run_to", "run_away", "run") else "walk"
                    # steps follow the real speed (a stretched run is a jog/walk, no sliding feet)
                    v_real = L / dur
                    if gait == "run" and v_real < 0.6 * RUN_SPEED:
                        gait = "walk"
                    gait_v = v_real
            else:
                done = [s for s in tr.segs if s.kind in LOCOMOTION and s.t1 <= t and s.path and s.t1 > pres[0]]
                if done:
                    last = done[-1]
                    pos = list(last.path[-1])
            # ---- stance (sit / lie / stand)
            st = None
            for s in tr.stance:
                if s[0] <= t and s[0] >= pres[0]:
                    st = s
            stance_kind = st[1] if st else "stand"
            seat = st[2] if st else None
            st_age = t - st[0] if st else 99
            # ---- target yaw from look target when standing still
            look = next((l for l in reversed(tr.looks) if l[0] <= t < l[1]), None)
            look_pos = None
            if look is not None and look[2] is not None:
                look_pos = head_pos_fn(look[2], f) if head_pos_fn and isinstance(look[2], str) else look[2]
            if not moving and stance_kind == "stand" and look_pos is not None:
                want = yaw_to(look_pos[0] - pos[0], look_pos[1] - pos[1])
                if abs(ang_diff(want, base_yaw)) > 35:
                    base_yaw = base_yaw + ang_diff(want, base_yaw) * 0.85
            if stance_kind in ("sit", "lie") and seat:
                base_yaw = seat[3]
            # smooth yaw (critically damped style)
            if yaw_s is None:
                yaw_s = base_yaw
            else:
                rate = 0.28 if moving else 0.12
                yaw_s = yaw_s + ang_diff(base_yaw, yaw_s) * rate
            if not moving and stance_kind == "stand":
                pass
            fr[0], fr[1] = pos
            fr[3] = yaw_s
            fr[2] = 0.0
            j = {k: 0.0 for k in J}
            # ---- base pose
            if moving:
                spd = min(gait_v, RUN_SPEED * 1.3) if gait_v else (RUN_SPEED if gait == "run" else WALK_SPEED)
                cyc = t * spd / (7.0 if gait == "run" else 5.0) * 2 * math.pi
                amp_l = 52 if gait == "run" else 32
                amp_a = 48 if gait == "run" else 26
                j["llf"] = amp_l * math.sin(cyc)
                j["lrf"] = -amp_l * math.sin(cyc)
                j["alf"] = -amp_a * math.sin(cyc)
                j["arf"] = amp_a * math.sin(cyc)
                j["lean"] = 12 if gait == "run" else 3
                fr[2] = abs(math.sin(cyc)) * (0.35 if gait == "run" else 0.15)
            elif stance_kind == "sit" and seat:
                k = smoothstep(st_age / 0.45)
                fr[0] += (seat[0] - fr[0]) * k
                fr[1] += (seat[1] - fr[1]) * k
                fr[2] = (seat[2] + 0.5 - 2.0) * k
                j["llf"] = j["lrf"] = 90 * k
                j["alf"] = j["arf"] = 20 * k
                j["lean"] = -3
            elif stance_kind == "lie" and seat:
                fr[0], fr[1] = seat[0], seat[1]
                fr[2] = seat[2] + 0.5
                fr[18] = -90
            elif stance_kind == "wake":
                # lying -> sitting up in bed
                k = smoothstep(st_age / 0.8)
                yr = math.radians(seat[3])
                fr[0] = seat[0] - math.sin(yr) * 2.0 * k
                fr[1] = seat[1] + math.cos(yr) * 2.0 * k
                fr[2] = seat[2] + 0.5 - 2.0 * k
                fr[18] = -90 * (1 - k)
                j["llf"] = j["lrf"] = 90 * k
                j["lean"] = 5 * k
            else:
                br = math.sin(t * 2.1 + phase)
                j["lean"] = 1.2 * br
                j["alo"] = 4 + 1.5 * br
                j["aro"] = 4 + 1.5 * br
                j["alf"] = 2 * math.sin(t * 1.3 + phase)
                j["arf"] = 2 * math.sin(t * 1.1 + phase + 1)
            # ---- gestures (layered with envelope)
            for s in tr.segs:
                if s.kind in LOCOMOTION or s.kind in ("sit", "stand_up", "lie", "wake_up", "look_at", "idle"):
                    continue
                wgt = envelope(t, s.t0, s.t1)
                if wgt <= 0:
                    continue
                lt = t - s.t0
                if s.kind == "jump":
                    jt = (lt % 0.8) / 0.8 if s.t1 - s.t0 > 1.0 else min(1, lt / 0.7)
                    fr[2] += 3.0 * 4 * jt * (1 - jt) * (1 if lt < 1.6 else 0)
                    g = dict(alo=60, aro=60, llf=25, lrf=-10)
                elif s.kind == "fall":
                    k = smoothstep(lt / 0.45)
                    fr[18] = -90 * k * wgt
                    fr[2] += 0.6 * k
                    g = dict(alo=40, aro=40)
                else:
                    g = gesture_pose(s.kind, lt, s.t1 - s.t0, phase)
                if moving:   # keep legs walking, gestures only on upper body
                    g = {k: v for k, v in g.items() if k not in ("llf", "lrf", "lean")}
                elif stance_kind in ("sit", "wake", "lie"):   # seated / in bed: legs stay where they are
                    g = {k: v for k, v in g.items() if k not in ("llf", "lrf")}
                for k2, v in g.items():
                    j[k2] = j[k2] * (1 - wgt) + v * wgt
                if s.kind in ("hide", "collapse"):
                    fr[2] -= (0.7 if s.kind == "hide" else 1.1) * smoothstep(lt / 0.4) * wgt
                if s.kind == "startle":
                    yawr = math.radians(fr[3])
                    back = 1.2 * smoothstep(lt / 0.2) * wgt
                    fr[0] -= math.sin(yawr) * back
                    fr[1] += math.cos(yawr) * back
            # ---- hovering (float): lifted with a gentle bob
            if fr[21] > 0.01:
                fr[2] += fr[21] + 0.18 * math.sin(t * 3.1 + phase) * min(1.0, fr[21])
            # ---- head look-at (relative to body)
            if look_pos is not None and stance_kind != "lie":
                hx, hy = look_pos[0] - fr[0], look_pos[1] - fr[1]
                want = ang_diff(yaw_to(hx, hy), fr[3])
                hz = (look_pos[2] if len(look_pos) > 2 else 4.6) - (4.6 * tr.scale * fr[19] + fr[2])
                pitch = -math.degrees(math.atan2(hz, max(0.5, math.hypot(hx, hy))))
                lw = envelope(t, look[0], look[1], 0.25, 0.25)
                j["hyaw"] += max(-70, min(70, want)) * lw
                j["hpitch"] += max(-30, min(30, pitch)) * lw
            # ---- write joints
            for k2, idx in J.items():
                fr[idx] = j[k2]
            # ---- face
            ex = next((e for e in reversed(tr.expr) if e[0] <= t < e[1]), None)
            eyes, mouth = EXPR.get(ex[2] if ex else "neutral", EXPR["neutral"])
            sp = next((s for s in tr.speech if s[0] <= t < s[1]), None)
            if sp:
                mouth = mouth_for(sp[2], (t - sp[0]) / max(0.01, sp[1] - sp[0]))
            frozen_now = any(s.kind == "freeze" and s.t0 <= t < s.t1 for s in tr.segs)
            if frozen_now:
                blink_next = max(blink_next, t + 0.5)
            if t >= blink_next and eyes not in ("closed", "happy", "dead", "sleepy"):
                eyes = "closed"
                if t >= blink_next + 0.11:
                    blink_next = t + rng.uniform(2.2, 4.5)
            fr[15] = EYES.get(eyes, 0)
            fr[16] = MOUTHS.get(mouth, 0)
            # ---- held item
            hd_ = next((h for h in reversed(tr.held) if h[0] <= t < h[1]), None)
            fr[17] = hd_[2] if hd_ else 0
            if hd_ and not moving:
                fr[J["arf"]] = max(fr[J["arf"]], 35)
    return out
