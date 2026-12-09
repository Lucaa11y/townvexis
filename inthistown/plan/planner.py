"""Scene planner: story + speech timing -> fully specified, renderable scene.

Produces
  scene      json for the Blender builder (locations, characters, 3D effects, render settings)
  anim       numpy arrays: chars [C,F,19], camera [F,8], env [F,5], loc_index [F]
  overlays   2D overlays for the compositor (subtitle words, UI widgets, transitions, screen effects)
  sfx        timed sound effects for the mixer
  shots      shot list (for QA, preview and per-shot re-rendering)
"""
from __future__ import annotations

import logging
import math
import re

import numpy as np

from ..world.characters import resolve_cast
from ..world.locations import get_location, place, LOCATION_ALIASES, LOCATIONS
from . import anim as A
from .camera import CameraSolver, shot_motion, SHOT, hfov
from .nav import NavGrid

log = logging.getLogger(__name__)

DEFAULT_MARKS = ["center", "left", "right", "far_left", "far_right", "back", "front"]
ACT_RE = re.compile(r"^\s*(\w+)\s*:\s*(\w+)\s*(?:\(([^)]*)\))?\s*(?:>\s*(\w+))?\s*$")

ENV_PRESETS = {   # r g b (accent colour), world intensity multiplier, accent energy
    None: (1, 1, 1, 1.0, 0), "alarm": (1, 0.1, 0.05, 0.75, 2500), "dark": (0.4, 0.45, 1, 0.38, 0),
    "golden": (1, 0.75, 0.3, 1.1, 1800), "red": (1, 0.1, 0.1, 0.7, 1800), "freeze": (0.5, 0.8, 1, 0.9, 1200),
    "glitch": (1, 1, 1, 1.0, 0), "flash": (1, 1, 1, 1.0, 0),
}


def parse_acts(act: str):
    out = []
    for part in (act or "").split(";"):
        if not part.strip():
            continue
        m = ACT_RE.match(part)
        if not m:
            log.warning("cannot parse action %r", part)
            continue
        who, kind, arg, tgt = m.groups()
        out.append({"who": who, "kind": kind, "arg": arg, "target": tgt})
    return out


def parse_emo(emo: str):
    d = {}
    for part in (emo or "").replace(";", ",").split(","):
        if ":" in part:
            a, b = part.split(":", 1)
            d[a.strip()] = b.strip()
    return d


def countdown_value(ov: dict, t: float) -> float:
    """Remaining seconds shown by a countdown overlay at time t.
    Linear by default; with "keys" [(time, value), ...] it follows the story's own clock
    (e.g. exactly 3 when the narrator says "three seconds left", 0 when the freeze ends)."""
    keys = ov.get("keys")
    if not keys:
        return max(0.0, float(ov.get("seconds", 10)) - (t - ov["t0"]))
    if t <= keys[0][0]:
        return float(keys[0][1])
    for (ta, va), (tb, vb) in zip(keys, keys[1:]):
        if ta <= t <= tb:
            return va + (vb - va) * (t - ta) / max(1e-6, tb - ta)
    last_t, last_v = keys[-1]
    return max(0.0, last_v - (t - last_t))


def _wcount(text):
    return len([w for w in text.split() if re.search(r"[A-Za-z0-9]", w)])


def beat_timing(beats, words, audio_dur, max_seconds):
    idx = 0
    out = []
    for b in beats:
        n = _wcount(b["text"])
        ws = words[idx: idx + n]
        idx += n
        if not ws:
            ws = [words[-1]] if words else [{"start": 0, "end": 0.5, "text": ""}]
        out.append({"t0": ws[0]["start"], "speech_end": ws[-1]["end"], "words": ws})
    for i, bt in enumerate(out):
        bt["t0"] = 0.0 if i == 0 else max(0.0, bt["t0"] - 0.06)
    for i, bt in enumerate(out):
        bt["t1"] = out[i + 1]["t0"] if i + 1 < len(out) else min(max_seconds, audio_dur + 0.9)
    return out


def _along(path, f):
    """Point at fraction f (0..1) of the length of a polyline."""
    pts = [tuple(q[:2]) for q in path]
    total = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))
    if total <= 0 or f <= 0:
        return pts[0]
    want, acc = min(1.0, f) * total, 0.0
    for a, b in zip(pts, pts[1:]):
        seg = math.hypot(b[0] - a[0], b[1] - a[1])
        if acc + seg >= want:
            k = (want - acc) / (seg or 1)
            return (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)
        acc += seg
    return pts[-1]

class Planner:
    def __init__(self, story, words, audio_dur, cfg, face_dir, seed=0, cam_overrides=None):
        self.cam_overrides = cam_overrides or {}
        self.story = story
        self.words = [w if isinstance(w, dict) else w.to_dict() for w in words]
        self.cfg = cfg
        self.fps = cfg["video"]["fps"]
        self.seed = seed or story.get("seed", 0)
        self.rng = np.random.default_rng(self.seed % (2 ** 32))
        self.timing = beat_timing(story["beats"], self.words, audio_dur, cfg["video"]["max_seconds"])
        self.duration = self.timing[-1]["t1"]
        self.F = int(round(self.duration * self.fps))
        self.face_dir = face_dir
        self.issues = []

    # ------------------------------------------------------------ helpers
    def _resolve_locs(self):
        beats = self.story["beats"]
        cur = None
        names = []
        for b in beats:
            loc = b.get("loc") or cur or "city"
            loc = LOCATION_ALIASES.get(loc, loc)
            if loc not in LOCATIONS:
                loc = "city"
            b["loc"] = loc
            cur = loc
            if loc not in names:
                names.append(loc)
        self.locs = {}
        for i, n in enumerate(names):
            self.locs[n] = place(get_location(n, self.seed + i), i * 600.0)
        self.loc_order = names
        self.navs = {n: NavGrid(L) for n, L in self.locs.items()}
        self.cams = {n: CameraSolver(L) for n, L in self.locs.items()}

    def _mark(self, loc, name, default=None):
        L = self.locs[loc]
        if name in L["marks"]:
            return L["marks"][name]
        if name and name.startswith("sit_"):
            for k, v in L["marks"].items():
                if k.startswith("sit_"):
                    return v
        return L["marks"].get(default or "center")

    # ------------------------------------------------------------ main
    def plan(self):
        story = self.story
        self._resolve_locs()
        cast = resolve_cast(story["cast"], self.seed)
        ids = [c["id"] for c in cast]
        self.cast = cast
        self.cidx = {c: i for i, c in enumerate(ids)}
        tracks = {c["id"]: A.CharTrack(c["id"], c["look"]["scale"], (0, 0, 0)) for c in cast}
        held_items = {c: [] for c in ids}
        fx, overlays, sfx, env_spans = [], [], [], []
        state = {}           # cid -> dict(pos=[x,y], yaw, stance, seat, held)
        scene_start = 0.0
        prev_loc = None
        beats = story["beats"]
        self.scene_of_beat = []
        scene_id = -1
        for bi, (b, bt) in enumerate(zip(beats, self.timing)):
            t0, t1 = bt["t0"], bt["t1"]
            loc = b["loc"]
            L = self.locs[loc]
            nav = self.navs[loc]
            new_scene = loc != prev_loc
            if new_scene:
                # align the switch with the frame grid: the shot cut and loc_index switch at
                # round(t0*fps); characters must already stand in the new location on that frame
                t0 = min(t0, (round(t0 * self.fps) - 0.5) / self.fps)
                scene_id += 1
                scene_start = t0
                for cid, st in list(state.items()):
                    self._exit(tracks[cid], st, t0, held_items)
                state = {}
                if bi > 0:
                    overlays.append({"type": "transition", "t0": t0, "t1": t0 + 0.22,
                                     "style": "whip" if bi % 2 else "flash"})
                    sfx.append({"t": max(0, t0 - 0.12), "name": "whoosh", "auto": True})
            self.scene_of_beat.append(scene_id)
            prev_loc = loc
            # ---- cast on stage
            cast_entries = b.get("cast")
            if cast_entries is None:
                cast_entries = list(state.keys()) or ["me"]
            wanted = []
            for ce in cast_entries:
                cid, _, mk = ce.partition("@")
                if cid not in tracks:
                    continue
                wanted.append((cid, mk or None))
            acts = parse_acts(b.get("act", ""))
            for a in acts:   # characters acting must be on stage
                if a["who"] in tracks and a["who"] not in [w[0] for w in wanted] and a["who"] not in state:
                    wanted.append((a["who"], None))
            wanted_ids = [w[0] for w in wanted]
            for cid in list(state):
                if cid not in wanted_ids:
                    self._exit(tracks[cid], state.pop(cid), t0, held_items)
            used_marks = {st.get("mark") for st in state.values()}
            for cid, mk in wanted:
                if cid in state:
                    if mk and not new_scene and mk != state[cid].get("mark"):
                        acts.insert(0, {"who": cid, "kind": "walk_to", "arg": mk, "target": None})
                    continue
                if not mk:
                    mk = next((m for m in DEFAULT_MARKS if m not in used_marks and m in L["marks"]), "center")
                used_marks.add(mk)
                m = self._mark(loc, mk)
                others = [tuple(s["pos"]) for s in state.values()]
                seat = None
                stance = "stand"
                if mk.startswith("sit_") or mk.startswith("lie_") or (mk == "bed" and "lie_bed" not in L["marks"]):
                    seat = (m[0], m[1], m[3] if len(m) > 3 else 2.0, m[2])
                    stance = "lie" if mk.startswith("lie_") else "sit"
                    pos = [m[0], m[1]]
                else:
                    pos = list(nav.nearest_free(m[0], m[1], others))
                yaw = m[2]
                state[cid] = dict(pos=pos, yaw=yaw, stance=stance, seat=seat, mark=mk, t_in=t0, held=None)
                tracks[cid].presence.append([t0, None, (pos[0], pos[1], yaw)])
                if stance != "stand":
                    tracks[cid].stance.append((t0, stance, seat))
                else:
                    tracks[cid].stance.append((t0, "stand", None))
            # wake_up from bed: the character starts the scene lying in bed
            for a in acts:
                if a["kind"] == "wake_up" and a["who"] in state:
                    st = state[a["who"]]
                    lm = L["marks"].get("lie_bed") or L["marks"].get("bed")
                    bedm = L["marks"].get("sit_bed")
                    if bedm:
                        # lying: feet at the foot of the bed, facing up
                        seat = (bedm[0], bedm[1] - 1.0, bedm[3], 0.0)
                        tr = tracks[a["who"]]
                        tr.stance = [s for s in tr.stance if s[0] < t0]
                        tr.stance.append((t0, "lie", seat))
                        st.update(stance="lie", seat=seat, pos=[seat[0], seat[1]])
            # ---- schedule actions
            per_char = {}
            for a in acts:
                if a["who"] in state:
                    per_char.setdefault(a["who"], []).append(a)
            # a chased character flees (unless the beat already moves them)
            chased = []
            for a in acts:
                if a["kind"] == "chase" and a["target"] in state and a["who"] in state:
                    own = per_char.get(a["target"], [])
                    if not any(x["kind"] in A.LOCOMOTION or x["kind"] in ("chase", "pull") for x in own):
                        per_char.setdefault(a["target"], []).insert(
                            0, {"who": a["target"], "kind": "run_away", "arg": None, "target": a["who"]})
                    chased.append(a["target"])
            per_char = dict(sorted(per_char.items(), key=lambda kv: 0 if kv[0] in chased else 1))
            emo = parse_emo(b.get("emo", ""))
            focus = b.get("speaker") or (acts[0]["who"] if acts else "me")
            if focus not in state:
                focus = "me" if "me" in state else (next(iter(state)) if state else None)
            b["_focus"] = focus
            b["_targets"] = [a["target"] for a in acts if a.get("target")]
            frozen = {a["who"] for a in acts if a["kind"] == "freeze"}
            for cid, alist in per_char.items():
                tr = tracks[cid]
                st = state[cid]
                cur = t0 + 0.05
                span = t1 - t0
                for k, a in enumerate(alist):
                    remaining = len(alist) - k
                    avail = max(0.4, t1 - cur)
                    kind = a["kind"]
                    tgt = a["target"]
                    if tgt and tgt not in tracks:
                        tgt = None
                    expr = emo.get(cid) or A.ACTION_EXPR.get(kind)
                    if kind in ("grab", "shove", "pull", "reach") and tgt in state and tgt != cid:
                        # close the distance first (running), then act
                        op = state[tgt]["pos"]
                        dx, dy = st["pos"][0] - op[0], st["pos"][1] - op[1]
                        dd = math.hypot(dx, dy) or 1
                        near = (3.6 if kind == "reach" else 2.5) * self._size_pair(tracks, cid, tgt, cur)
                        if dd > near + 0.7 and st["stance"] == "stand":
                            goal = (op[0] + dx / dd * near, op[1] + dy / dd * near)
                            others = [tuple(s2["pos"]) for c2, s2 in state.items() if c2 != cid]
                            path = nav.path(tuple(st["pos"]), goal, others) or [tuple(st["pos"]), goal]
                            dur = max(0.35, min(avail * 0.6, A.path_length(path) / A.RUN_SPEED))
                            tr.segs.append(A.Seg(cur, cur + dur, "run_to", path=path, speed=A.RUN_SPEED))
                            tr.expr.append((cur, cur + dur, "determined"))
                            cur += dur
                            st["pos"] = list(path[-1])
                            avail = max(0.4, t1 - cur)
                    if kind == "chase" and tgt in state and tgt != cid:
                        # run after the target: aim at where the target ends up, start a beat later
                        op = state[tgt]["pos"]
                        dx, dy = st["pos"][0] - op[0], st["pos"][1] - op[1]
                        dd = math.hypot(dx, dy) or 1
                        cn = 3.0 * self._size_pair(tracks, cid, tgt, cur)
                        goal = (op[0] + dx / dd * cn, op[1] + dy / dd * cn)
                        others = [tuple(s2["pos"]) for c2, s2 in state.items() if c2 not in (cid, tgt)]
                        path = nav.path(tuple(st["pos"]), goal, others) or [tuple(st["pos"]), goal]
                        start = cur + 0.2
                        # follow the runner's route (around the obstacles), not a shortcut to its end
                        route = [sg for sg in tracks[tgt].segs if sg.kind in A.LOCOMOTION and sg.t1 > start
                                 and sg.path and len(sg.path) > 2]
                        direct = path
                        flee = [sg for sg in tracks[tgt].segs if sg.kind in A.LOCOMOTION and sg.t1 > start and sg.path]
                        flee_end = max((sg.t1 for sg in flee), default=None)

                        def _dur(pth, s0):
                            d_ = max(0.5, min(avail - 0.2, A.path_length(pth) / A.RUN_SPEED * 1.05))
                            if flee_end is not None:      # never overtake: arrive after the runner has stopped
                                d_ = max(d_, min(avail + 0.6, flee_end - s0 + 0.2))
                            # ...but never run into the next beat (a scene cut there would teleport the chaser)
                            return max(0.4, min(d_, t1 - 0.05 - s0))

                        def _gap(pth, d_, s0):
                            # smallest distance to the runner while both move (sampled)
                            sg = route[-1]
                            best_ = 99.0
                            for i_ in range(41):
                                t_ = s0 + d_ * i_ / 40
                                a_ = _along(pth, (t_ - s0) / d_)
                                b_ = _along(sg.path, min(1.0, max(0.0, (t_ - sg.t0) / max(1e-3, sg.t1 - sg.t0))))
                                best_ = min(best_, math.hypot(a_[0] - b_[0], a_[1] - b_[1]))
                            return best_

                        dur = _dur(path, start)
                        if route:
                            # follow the runner's route (around the obstacles), joining it at the first waypoint the
                            # runner has already left behind: never cross or overtake the runner
                            rp = [tuple(q) for q in route[-1].path]
                            found = False
                            for delay in (0.0, 0.3, 0.6, 0.9):     # a short reaction: let the runner pass
                                s0 = start + delay
                                for kj in range(0, len(rp) - 1):
                                    join = nav.path(tuple(st["pos"]), rp[kj], others)
                                    if not join:
                                        continue
                                    cand = list(join) + [q for q in rp[kj + 1:-1]] + [goal]
                                    cd = _dur(cand, s0)
                                    if (A.path_length(cand) / cd <= A.RUN_SPEED * 1.4 and s0 + cd >= flee_end + 0.1
                                            and _gap(cand, cd, s0) >= 2.2):
                                        path, dur, start, found = cand, cd, s0, True
                                        break
                                if found:
                                    break
                            if not found:
                                # cutting across: also wait until the runner has passed
                                # watch for a moment, then sprint to cut him off (a real run, not a stroll)
                                d0 = _dur(direct, start)
                                sprint = max(0.0, d0 - A.path_length(direct) / (0.72 * A.RUN_SPEED))
                                for delay in sorted({round(sprint, 2), 0.0, 0.3, 0.6, 0.9}, reverse=True):
                                    if delay > sprint + 1e-6:
                                        continue
                                    cd = _dur(direct, start + delay)
                                    if _gap(direct, cd, start + delay) >= 2.2:
                                        path, dur, start = direct, cd, start + delay
                                        break
                        if st["stance"] in ("sit", "lie"):
                            tr.stance.append((cur, "stand", None))
                            st["stance"] = "stand"
                            start += 0.35
                        tr.segs.append(A.Seg(start, start + dur, "run_to", path=path, speed=A.RUN_SPEED))
                        tr.expr.append((start, start + dur, expr or "determined"))
                        tr.looks.append((start, start + dur + 0.4, tgt))
                        st["pos"] = list(path[-1])
                        cur = start + dur
                        continue
                    if kind in ("walk_to", "run_to", "run_away", "run") or (kind in ("sit", "hug", "give") and
                                                                           (a["arg"] or tgt)):
                        goal = None
                        speed = A.RUN_SPEED if kind in ("run_to", "run_away", "run") else A.WALK_SPEED
                        if kind == "sit":
                            sm = self._mark(loc, a["arg"] or "sit_", None)
                            if sm and len(sm) > 3:
                                seat = (sm[0], sm[1], sm[3], sm[2])
                                yr = math.radians(sm[2])
                                goal = (sm[0] + math.sin(yr) * 1.6, sm[1] - math.cos(yr) * 1.6)
                            else:
                                seat = None
                        elif kind in ("hug", "give") or (a["arg"] and a["arg"] in state) or (
                                kind in ("walk_to", "run_to") and not a["arg"] and tgt):
                            other = a["arg"] if a["arg"] in state else tgt
                            if other in state and other != cid:
                                op = state[other]["pos"]
                                dx, dy = st["pos"][0] - op[0], st["pos"][1] - op[1]
                                dd = math.hypot(dx, dy) or 1
                                near = (2.6 if kind == "hug" else 3.4) * self._size_pair(tracks, cid, other, cur)
                                if dd > near + 0.5:
                                    goal = (op[0] + dx / dd * near, op[1] + dy / dd * near)
                                tgt = other
                        elif kind == "run_away":
                            threats = ([state[tgt]["pos"]] if tgt in state and tgt != cid else
                                       [s["pos"] for c2, s in state.items() if c2 != cid]) or [[st["pos"][0], st["pos"][1] - 5]]
                            tx = np.mean([p[0] for p in threats])
                            ty = np.mean([p[1] for p in threats])
                            cands = [v for k2, v in L["marks"].items() if not k2.startswith(("sit_", "lie_"))]
                            px, py = st["pos"]

                            def flee_score(v):
                                # far from the threat, a real run (not two steps into a corner), and the
                                # straight line never passes close to the threat (nobody runs through the chaser)
                                vx, vy = v[0] - px, v[1] - py
                                L2 = vx * vx + vy * vy or 1e-6
                                k = max(0.0, min(1.0, ((tx - px) * vx + (ty - py) * vy) / L2))
                                clear = math.hypot(px + k * vx - tx, py + k * vy - ty)
                                free = all(math.hypot(v[0] - s2["pos"][0], v[1] - s2["pos"][1]) >= 3.0
                                           for c2, s2 in state.items() if c2 != cid)
                                return (free, clear >= 3.0, math.sqrt(L2) >= 6.0, math.hypot(v[0] - tx, v[1] - ty))
                            far = max(cands, key=flee_score)
                            goal = (far[0], far[1])
                            flee_cands = cands
                        elif a["arg"]:
                            m = self._mark(loc, a["arg"])
                            goal = (m[0], m[1])
                            st["mark"] = a["arg"]
                        if goal is not None:
                            others = [tuple(s["pos"]) for c2, s in state.items() if c2 != cid]
                            path = nav.path(tuple(st["pos"]), goal, others)
                            if path is None:
                                # standing up from a seat / bed: step out to the nearest free cell first
                                exit_p = tuple(nav.nearest_free(st["pos"][0], st["pos"][1], others))
                                p2 = nav.path(exit_p, goal, others)
                                if p2:
                                    path = [tuple(st["pos"])] + p2
                            if path is None:
                                path = [tuple(st["pos"]), tuple(nav.nearest_free(goal[0], goal[1], others))]
                                self.issues.append(f"beat {bi}: no path for {cid}, direct move")
                            if kind == "run_away":
                                # a flight that ends after two steps leaves the sentence ("I chased him
                                # around the gold") without action: keep running through further marks
                                # (around the obstacles) until the time of this action is filled
                                want = min(avail * (0.75 if remaining > 1 else 0.9), avail - 0.6) * speed
                                visited = [tuple(path[0])]

                                def _ahead(pth, v):
                                    # keep running forward or around a corner, never back through the chaser
                                    (ax, ay), (bx, by) = pth[-2] if len(pth) > 1 else (px, py), pth[-1]
                                    dx1, dy1, dx2, dy2 = bx - ax, by - ay, v[0] - bx, v[1] - by
                                    n1, n2 = math.hypot(dx1, dy1) or 1, math.hypot(dx2, dy2) or 1
                                    return (dx1 * dx2 + dy1 * dy2) / (n1 * n2) > -0.35
                                for _leg in range(4):
                                    if A.path_length(path) >= want:
                                        break
                                    end = path[-1]
                                    visited.append(tuple(end))
                                    ring = []
                                    for ang in range(0, 360, 30):
                                        for rad in (7.0, 10.0):
                                            q = (end[0] + rad * math.cos(math.radians(ang)),
                                                 end[1] + rad * math.sin(math.radians(ang)))
                                            if nav.is_free(q[0], q[1], others):
                                                ring.append(q)
                                    nxt = [v for v in list(flee_cands) + ring
                                           if math.hypot(v[0] - end[0], v[1] - end[1]) >= 5.0
                                           and all(math.hypot(v[0] - q[0], v[1] - q[1]) >= 4.0 for q in visited)
                                           and math.hypot(v[0] - tx, v[1] - ty) >= 3.0
                                           and _ahead(path, v)]
                                    if not nxt:
                                        break
                                    v = max(nxt, key=lambda v: math.hypot(v[0] - end[0], v[1] - end[1]))
                                    leg = nav.path(tuple(end), (v[0], v[1]), others)
                                    if not leg:
                                        break
                                    path = list(path) + list(leg[1:])
                                if A.path_length(path) > want:
                                    # cut the last leg where the time runs out (no superhuman sprint)
                                    acc, cut = 0.0, [path[0]]
                                    for q0, q1 in zip(path, path[1:]):
                                        seg = math.hypot(q1[0] - q0[0], q1[1] - q0[1])
                                        if acc + seg >= want and len(cut) > 1:
                                            f_ = (want - acc) / (seg or 1)
                                            q = (q0[0] + (q1[0] - q0[0]) * f_, q0[1] + (q1[1] - q0[1]) * f_)
                                            cut.append(tuple(nav.nearest_free(q[0], q[1], others)))
                                            break
                                        cut.append(q1)
                                        acc += seg
                                    path = cut
                            Lp = A.path_length(path)
                            dur = max(0.45, Lp / speed)
                            share = avail * (0.75 if remaining > 1 or kind in ("hug", "give", "sit") else 1.0)
                            if kind == "run_away" and share > 1.5:
                                share = min(share, avail - 0.6)     # leave the chaser time to arrive after
                            if dur > share:
                                # too far for the time available: run instead of walk
                                speed = A.RUN_SPEED
                                dur = max(0.45, min(share, Lp / speed))
                                kind_l = "run_to"
                            else:
                                kind_l = "run_to" if speed == A.RUN_SPEED else "walk_to"
                            if st["stance"] in ("sit", "lie"):
                                tr.stance.append((cur, "stand", None))
                                st["stance"] = "stand"
                                cur += 0.35
                            # two characters walking at the same moment must not walk through each other:
                            # wait until the other one has passed (short delays only)
                            for _w in range(4):
                                hit = self._crossing(tracks, cid, path, cur, dur)
                                if hit is None or hit - cur > 1.0 or hit + dur > t1 + 0.3:
                                    break
                                cur = hit + 0.05
                            tr.segs.append(A.Seg(cur, cur + dur, kind_l, path=path, speed=speed))
                            tr.expr.append((cur, cur + dur, expr or ("afraid" if kind == "run_away" else "neutral")))
                            if kind == "run_away":
                                sfx.append({"t": cur, "name": "whoosh"})
                            cur += dur
                            st["pos"] = list(path[-1])
                        if kind == "sit" and seat:
                            tr.stance.append((cur, "sit", seat))
                            st.update(stance="sit", seat=seat, pos=[seat[0], seat[1]])
                            cur += 0.5
                            continue
                        if kind in ("walk_to", "run_to", "run_away", "run"):
                            continue
                    end = t1 if k == len(alist) - 1 else min(t1, cur + max(0.9, avail / remaining))
                    if kind == "stand_up":
                        tr.stance.append((cur, "stand", None))
                        st["stance"] = "stand"
                    elif kind == "wake_up":
                        if st.get("seat"):
                            tr.stance.append((cur + 0.25, "wake", st["seat"]))
                            st["stance"] = "sit"
                        tr.expr.append((cur, end, "sleepy" if cur - t0 < 0.4 else "neutral"))
                        tr.expr.append((cur + 0.9, end, emo.get(cid) or "neutral"))
                    elif kind == "lie":
                        pass
                    elif kind == "look_at":
                        pass
                    elif kind in ("pick_up",):
                        tr.segs.append(A.Seg(cur, min(end, cur + 1.1), "pick_up"))
                        item = a["arg"] or "phone"
                        if item not in held_items[cid]:
                            held_items[cid].append(item)
                        self._hold(tr, st, cur + 0.55, item, held_items[cid])
                        sfx.append({"t": cur + 0.5, "name": "pop"})
                    elif kind == "give":
                        item = a["arg"] or st.get("held") or "gift"
                        if item not in held_items[cid]:
                            held_items[cid].append(item)
                        if st.get("held") != item:
                            self._hold(tr, st, cur, item, held_items[cid])
                        g_end = min(end, cur + 1.4)
                        tr.segs.append(A.Seg(cur, g_end, "give"))
                        mid = cur + 0.7
                        self._unhold(tr, st, mid)
                        if tgt and tgt in state:
                            ttr, tst = tracks[tgt], state[tgt]
                            if item not in held_items[tgt]:
                                held_items[tgt].append(item)
                            self._hold(ttr, tst, mid, item, held_items[tgt])
                            ttr.looks.append((cur, g_end + 0.5, cid))
                            ttr.expr.append((mid, t1, emo.get(tgt) or "surprised"))
                        sfx.append({"t": mid, "name": "pop"})
                    elif kind in ("grab", "pull"):
                        g_end = end if kind == "grab" else min(end, cur + 0.45)
                        tr.segs.append(A.Seg(cur, max(g_end, cur + 0.6), "grab"))
                        sfx.append({"t": cur + 0.15, "name": "grab", "auto": True})
                        if tgt in state and tgt not in frozen:
                            tracks[tgt].segs.append(A.Seg(cur + 0.12, cur + 0.8, "startle"))
                            tracks[tgt].looks.append((cur, end, cid))
                            tracks[tgt].expr.append((cur + 0.12, end, emo.get(tgt) or "shocked"))
                        if kind == "pull" and a["arg"]:
                            m = self._mark(loc, a["arg"])
                            others = [tuple(s2["pos"]) for c2, s2 in state.items() if c2 not in (cid, tgt)]
                            path = nav.path(tuple(st["pos"]), (m[0], m[1]), others) or [tuple(st["pos"]), (m[0], m[1])]
                            r0 = cur + 0.45
                            dur = max(0.6, min(t1 - r0, A.path_length(path) / A.RUN_SPEED))
                            tr.segs.append(A.Seg(r0, r0 + dur, "run_to", path=path, speed=A.RUN_SPEED))
                            st["pos"] = list(path[-1])
                            if tgt in state:
                                tgoal = nav.nearest_free(m[0] + 2.4, m[1] + 1.0, [tuple(st["pos"])])
                                tp = nav.path(tuple(state[tgt]["pos"]), tuple(tgoal), [tuple(st["pos"])]) or [
                                    tuple(state[tgt]["pos"]), tuple(tgoal)]
                                tracks[tgt].segs.append(A.Seg(r0 + 0.15, r0 + 0.15 + dur, "run_to", path=tp,
                                                              speed=A.RUN_SPEED))
                                state[tgt]["pos"] = list(tp[-1])
                            end = max(end, r0 + dur)
                    elif kind == "shove":
                        tr.segs.append(A.Seg(cur, min(t1, cur + 0.85), "shove"))
                        sfx.append({"t": cur + 0.12, "name": "impact", "auto": True})
                        if tgt in state:
                            tst = state[tgt]
                            dx, dy = tst["pos"][0] - st["pos"][0], tst["pos"][1] - st["pos"][1]
                            dd = math.hypot(dx, dy) or 1
                            others = [tuple(s2["pos"]) for c2, s2 in state.items() if c2 != tgt]
                            dest = nav.nearest_free(tst["pos"][0] + dx / dd * 2.6, tst["pos"][1] + dy / dd * 2.6, others)
                            tracks[tgt].segs.append(A.Seg(cur + 0.12, cur + 0.6, "slide",
                                                          path=[tuple(tst["pos"]), tuple(dest)], speed=6))
                            tracks[tgt].segs.append(A.Seg(cur + 0.12, cur + 1.1, "stagger"))
                            tracks[tgt].expr.append((cur + 0.12, t1, emo.get(tgt) or "shocked"))
                            tracks[tgt].looks.append((cur + 0.3, t1, cid))
                            tst["pos"] = list(dest)
                    elif kind == "bang":
                        tr.segs.append(A.Seg(cur, end, "bang"))
                        for k3 in range(3):
                            if cur + 0.2 + 0.38 * k3 < end:
                                sfx.append({"t": cur + 0.2 + 0.38 * k3, "name": "impact", "gain_db": -6 - 2 * k3,
                                            "auto": True})
                    elif kind == "collapse":
                        tr.segs.append(A.Seg(cur, end, "collapse"))
                        sfx.append({"t": cur + 0.35, "name": "impact", "gain_db": -10, "auto": True})
                    elif kind == "hug":
                        tr.segs.append(A.Seg(cur, end, "hug"))
                        if tgt and tgt in state:
                            tracks[tgt].segs.append(A.Seg(cur + 0.1, end, "hug"))
                            tracks[tgt].looks.append((cur, end, cid))
                    elif kind in ("grow", "shrink", "bighead", "float", "land", "normal"):
                        # V3 body morphs: persistent until changed, with a pop and a matching sound
                        try:
                            val = float(a["arg"]) if a["arg"] else None
                        except ValueError:
                            val = None
                        t_m = cur + 0.1
                        if kind == "grow":
                            tr.morph.append((t_m, 19, val or 1.7, 0.45))
                        elif kind == "shrink":
                            tr.morph.append((t_m, 19, val or 0.45, 0.45))
                        elif kind == "bighead":
                            tr.morph.append((t_m, 20, val or 1.9, 0.4))
                        elif kind == "float":
                            tr.morph.append((t_m, 21, val or 3.0, 0.9))
                        elif kind == "land":
                            tr.morph.append((t_m, 21, 0.0, 0.5))
                        else:
                            for ch_, dv in A.MORPH_DEFAULT.items():
                                tr.morph.append((t_m, ch_, dv, 0.4))
                        tr.segs.append(A.Seg(cur, min(end, cur + 0.8), "startle" if kind != "float" else "cheer"))
                        tr.expr.append((cur, end, emo.get(cid) or {"grow": "surprised", "shrink": "shocked",
                                                                   "bighead": "shocked", "float": "happy",
                                                                   "land": "neutral", "normal": "happy"}[kind]))
                        sfx.append({"t": t_m, "name": {"grow": "grow", "shrink": "shrink", "bighead": "grow",
                                                         "float": "magic", "land": "pop", "normal": "pop"}[kind],
                                    "auto": True, "event": True})
                        fx.append({"type": "particles", "style": "sparkle", "who": cid, "who_index": self.cidx[cid],
                                   "t0": t_m, "t1": t_m + 0.7, "scene": scene_id, "count": 18,
                                   "color": "#ffe14d" if kind in ("grow", "bighead", "float") else "#7fd6ff"})
                    elif kind == "teleport":
                        # vanish with a puff, appear at the mark (or 6 studs ahead) with a puff
                        away = a["arg"] == "away"           # vanish from this scene (lands somewhere else)
                        m = self._mark(loc, a["arg"]) if a["arg"] and not away else None
                        if m is None:
                            yawr = math.radians(st.get("yaw", 0))
                            m = (st["pos"][0] - math.sin(yawr) * 6, st["pos"][1] + math.cos(yawr) * 6, st.get("yaw", 0))
                        others = [tuple(s2["pos"]) for c2, s2 in state.items() if c2 != cid]
                        dest = list(nav.nearest_free(m[0], m[1], others))
                        t_out = cur + 0.15
                        if away:
                            # leaving the scene: a visible wind-up (the sneeze) first, so the shot is not
                            # empty for the rest of the beat
                            t_out = max(cur + 0.15, t1 - 0.35)
                            tr.segs.append(A.Seg(cur, t_out, "startle"))
                        for pr in tr.presence:
                            if pr[1] is None:
                                pr[1] = t_out
                        if not away:
                            tr.presence.append([t_out + 0.06, None, (dest[0], dest[1], m[2] if len(m) > 2 else 0)])
                        puffs = [(st["pos"][0], st["pos"][1], t_out)] + ([] if away else [(dest[0], dest[1], t_out + 0.06)])
                        for (px, py, tt) in puffs:
                            fx.append({"type": "particles", "style": "sparkle", "pos": [px, py, 3.0], "t0": tt,
                                       "t1": tt + 0.6, "scene": scene_id, "count": 22, "color": "#b388ff"})
                        sfx.append({"t": t_out, "name": "teleport", "auto": True, "event": True})
                        st["pos"] = dest
                        tr.expr.append((t_out, end, emo.get(cid) or "surprised"))
                    else:
                        gk = kind if kind != "run" else "afraid"
                        tr.segs.append(A.Seg(cur, end, gk))
                    if tgt and tgt in state and kind not in ("give",):
                        tr.looks.append((cur, end, tgt))
                        # whoever is addressed looks back (unless frozen in time)
                        if tgt not in frozen and kind in ("talk", "argue", "point", "wave", "smug", "laugh", "angry", "afraid", "reach"):
                            tracks[tgt].looks.append((cur + 0.15, end, cid))
                    if expr:
                        tr.expr.append((cur, end, expr))
                    cur = end
            # ---- bystanders watch the focus character
            for cid, st in state.items():
                if cid in per_char:
                    continue
                if focus and focus != cid and focus in state:
                    tracks[cid].looks.append((t0 + 0.2, t1, focus))
                if cid in emo:
                    tracks[cid].expr.append((t0, t1, emo[cid]))
            # ---- lip sync
            sp = b.get("speaker")
            if sp and sp in state:
                txt = b["text"]
                ws = bt["words"]
                if '"' in txt:
                    # only the quoted words are spoken by the character
                    quoted = []
                    inq = False
                    for wtxt in txt.split():
                        if not re.search(r"[A-Za-z0-9]", wtxt):
                            continue
                        starts = wtxt.startswith(("\"", "“"))
                        if starts:
                            inq = True
                        quoted.append(inq)
                        if wtxt.rstrip(".,!?").endswith(("\"", "”")):
                            inq = False
                    ws = [w for w, q in zip(ws, quoted) if q] or ws
                for w in ws:
                    tracks[sp].speech.append((w["start"], w["end"], w.get("phonemes", "")))
                tracks[sp].segs.append(A.Seg(ws[0]["start"], ws[-1]["end"] + 0.2, "talk"))
            # ---- effects
            for e in b.get("fx", []) or []:
                spec = dict(e)
                spec["t0"] = t0 + 0.12
                spec["t1"] = None
                spec["scene"] = scene_id
                if spec.get("who") and spec["who"] in self.cidx:
                    spec["who_index"] = self.cidx[spec["who"]]
                    if spec["who"] not in state:
                        continue
                else:
                    spec.pop("who", None)
                if spec.get("pos_mark"):
                    m = self._mark(loc, spec["pos_mark"])
                    spec["pos"] = [m[0], m[1], 4.5 if spec["type"] != "portal" else 3.6]
                elif "who" not in spec:
                    c = self._mark(loc, "center")
                    spec["pos"] = [c[0], c[1] + 2, 6.0]
                if spec["type"] == "glow" and spec.get("who"):
                    spec.setdefault("offset", [0, -1.2, -3.0])
                if spec["type"] == "label" and not spec.get("text"):
                    for old in fx:
                        if old["type"] == "label" and old.get("who") == spec.get("who") and old["t1"] is None:
                            old["t1"] = spec["t0"]
                    continue
                if spec["type"] == "label":
                    # long labels get smaller so they fit the vertical frame
                    spec.setdefault("size", round(min(0.95, 5.2 / max(1, len(spec.get("text", "")))), 3))
                    spec["color"] = spec.get("color", "#ffe14d")
                    # a new label for the same character replaces the old one
                    for old in fx:
                        if old["type"] == "label" and old.get("who") == spec.get("who") and old["t1"] is None:
                            old["t1"] = spec["t0"]
                    sfx.append({"t": spec["t0"], "name": "pop"})
                if spec["type"] in ("particles", "lightning"):
                    spec["t1"] = spec["t0"] + 2.6
                elif spec["type"] in ("aura", "glow") and spec.get("who") and not spec.get("hold"):
                    # a character effect marks a moment; it must not wrap the character for the whole
                    # scene (it would cover them in every later shot). "hold": N keeps it N beats longer.
                    spec["t1"] = t1 + 0.25
                elif spec.get("hold"):
                    spec["t1"] = self.timing[min(len(self.timing) - 1, bi + int(spec["hold"]))]["t1"]
                elif spec["type"] in ("hologram", "beam"):
                    spec["t1"] = t1 + (0.6 if spec["type"] == "hologram" else 0)
                spec.setdefault("seed", int(self.rng.integers(1 << 20)))
                fx.append(spec)
            for u in b.get("ui", []) or []:
                ov = dict(u)
                ov["t0"] = t0 + 0.05
                ov["t1"] = t1 if u["type"] not in ("stamp", "rarity") else min(self.duration, t1 + 0.3)
                if u.get("hold"):
                    ov["t1"] = self.timing[min(len(self.timing) - 1, bi + int(u["hold"]))]["t1"]
                if u.get("until"):
                    j = next((k for k, bb in enumerate(beats) if bb.get("id") == u["until"]), None)
                    if j is not None:
                        ov["t1"] = self.timing[j]["t0"] + 0.4
                if u.get("keys"):
                    keys = []
                    for anchor, val in u["keys"]:
                        if anchor == "@start":
                            keys.append((ov["t0"], val))
                            continue
                        j = next((k for k, bb in enumerate(beats) if bb.get("id") == anchor), None)
                        if j is not None:
                            # the word that names the number, else the start of the beat
                            keys.append((self.timing[j]["t0"] + 0.15, val))
                    ov["keys"] = sorted(keys)
                overlays.append(ov)
            env = b.get("env")
            if env:
                env_spans.append((t0, t1, env))
                overlays.append({"type": "screen_fx", "fx": env, "t0": t0, "t1": t1})
            if b.get("sfx"):
                # align the hit with the first highlighted word when possible
                ts = t0
                hl = [h.lower().strip(",.") for h in b.get("hl", [])]
                for w in bt["words"]:
                    if re.sub(r"[^\w$,-]", "", w["text"].lower()).strip(",.") in hl:
                        ts = w["start"]
                        break
                sfx.append({"t": max(0.0, ts - 0.03), "name": b["sfx"]})
        # a held pose over several beats (e.g. frozen in time) is one segment, not one per beat
        for tr in tracks.values():
            merged = []
            for sg in sorted(tr.segs, key=lambda x: x.t0):
                if merged and sg.kind == "freeze" and merged[-1].kind == "freeze" and sg.t0 - merged[-1].t1 < 0.2:
                    merged[-1].t1 = max(merged[-1].t1, sg.t1)
                else:
                    merged.append(sg)
            tr.segs = merged
        # close everything at the end
        for cid, st in state.items():
            self._exit(tracks[cid], st, self.duration + 1, held_items)
        for e in fx:
            if e["t1"] is None:
                # until the end of its scene
                e["t1"] = max([bt["t1"] for bi2, bt in enumerate(self.timing)
                               if self.scene_of_beat[bi2] == e["scene"]] + [e["t0"] + 1])
        self.tracks = [tracks[c] for c in ids]
        self.held_items = held_items
        self.fx = fx
        # ---- evaluate animation (2 passes so look-at follows moving characters)
        static = {}
        for tr in self.tracks:
            static[tr.cid] = tr.presence[0][2] if tr.presence else (0, 0, 0)

        def head_static(cid, f):
            p = static.get(cid, (0, 0))
            return (p[0], p[1], 4.6 * tracks[cid].scale)
        arr = A.evaluate(self.tracks, self.fps, self.F, head_static, self.seed)

        def head_dyn(cid, f):
            i = self.cidx[cid]
            a = arr[i, min(f, self.F - 1)]
            return (float(a[0]), float(a[1]), A.head_z(a, tracks[cid].scale) - 0.05 * tracks[cid].scale)
        arr = A.evaluate(self.tracks, self.fps, self.F, head_dyn, self.seed)
        self.arr = arr
        # ---- camera
        loc_index = np.zeros(self.F, dtype=np.int16)
        env = np.zeros((self.F, 5), dtype=np.float32)
        env[:] = ENV_PRESETS[None]
        for (a0, a1, kind) in env_spans:
            f0, f1 = int(a0 * self.fps), min(self.F, int(a1 * self.fps))
            pr = ENV_PRESETS.get(kind, ENV_PRESETS[None])
            for f in range(f0, f1):
                e = list(pr)
                if kind == "alarm":
                    e[4] = pr[4] * (0.5 + 0.5 * math.sin(f / self.fps * 2 * math.pi * 1.6))
                    e[3] = 0.8 + 0.15 * math.sin(f / self.fps * 2 * math.pi * 1.6)
                env[f] = e
        cam, shots = self._plan_camera(loc_index)
        self._post_checks(arr)
        sfx = self._auto_sfx(sfx, overlays, shots)
        punches = self._punches(sfx)
        punches = self._fill_rhythm(shots, overlays, fx, punches)
        punches = self._fill_highlights(shots, overlays, fx, punches, sfx)
        dynamics = self._dynamics(shots, overlays, fx, punches)
        scene = self._scene_spec(fx)
        return {
            "scene": scene,
            "anim": {"chars": arr, "camera": cam, "env": env, "loc_index": loc_index},
            "overlays": overlays, "sfx": sorted(sfx, key=lambda s: s["t"]), "shots": shots,
            "timing": [{"t0": bt["t0"], "t1": bt["t1"], "text": b["text"], "hl": b.get("hl", []),
                        "phase": b.get("phase"), "loc": b["loc"]} for b, bt in zip(beats, self.timing)],
            "duration": self.duration, "frames": self.F, "issues": self.issues, "cast": self.cast,
            "punches": punches, "dynamics": dynamics,
        }

    # ------------------------------------------------------------ sound design synced to the action
    AMBIENCE = {"city": "amb_city", "suburb": "amb_city", "park": "amb_city", "playground": "amb_city",
                "poor_district": "amb_city", "hospital": "amb_hospital", "school": "amb_crowd",
                "supermarket": "amb_crowd", "police": "amb_room", "prison": "amb_room", "classroom": "amb_room",
                "bedroom": "amb_room", "living_room": "amb_room", "office": "amb_room", "lab": "amb_room",
                "mansion": "amb_room", "hideout": "amb_room", "bunker": "amb_room"}

    def _auto_sfx(self, sfx, overlays, shots):
        fps = self.fps
        out = list(sfx)
        beats = self.story["beats"]
        # 1. ambience bed per scene (very quiet, under everything)
        scenes = []
        for bi, b in enumerate(beats):
            sc = self.scene_of_beat[bi]
            if not scenes or scenes[-1][0] != sc:
                scenes.append([sc, self.timing[bi]["t0"], self.timing[bi]["t1"], b["loc"]])
            else:
                scenes[-1][2] = self.timing[bi]["t1"]
        for sc, a, b2, loc in scenes:
            out.append({"t": a, "name": self.AMBIENCE.get(loc, "amb_room"), "dur": b2 - a, "auto": True})
        # 2. footsteps from the gait cycle of every locomotion segment (same formula as anim.evaluate)
        for tr in self.tracks:
            gain = -6.0 if tr.cid == "me" else -11.0
            for sg in tr.segs:
                if sg.kind not in ("walk_to", "run_to", "run_away", "run") or not sg.path:
                    continue
                if A.path_length(sg.path) < 0.6:
                    continue
                run = sg.kind != "walk_to"
                interval = (7.0 / (2 * A.RUN_SPEED)) if run else (5.0 / (2 * A.WALK_SPEED))
                n0 = math.ceil(sg.t0 / interval)
                k = n0
                while k * interval < sg.t1 - 0.05:
                    t = k * interval
                    out.append({"t": t, "name": f"step_{'run' if run else 'walk'}_{k % 4}",
                                "gain_db": gain + (0 if run else -3), "auto": True})
                    k += 1
        # 3. scene entrances through a door
        for bi, b in enumerate(beats):
            if bi and self.scene_of_beat[bi] != self.scene_of_beat[bi - 1]:
                if any(c.endswith("@door") for c in b.get("cast", []) or []):
                    out.append({"t": self.timing[bi]["t0"] + 0.1, "name": "door_creak", "gain_db": -6, "auto": True})
        # 4. a riser that peaks exactly on the twist, a whoosh on fast cuts in action
        tw = next((bt["t0"] for b, bt in zip(beats, self.timing) if b.get("phase") == "twist"), None)
        if tw and tw > 2.5:
            out.append({"t": tw - 2.0, "name": "riser", "gain_db": -4, "auto": True})
        phase_of = {}
        for bi, b in enumerate(beats):
            phase_of[bi] = b.get("phase")
        for a_, b_ in zip(shots, shots[1:]):
            if b_["scene"] == a_["scene"] and phase_of.get(b_["beat"]) == "action":
                out.append({"t": b_["f0"] / fps - 0.08, "name": "whoosh_short", "gain_db": -9, "auto": True})
        # 5. countdown: tick every second, beeps on the last three
        for ov in overlays:
            if ov.get("type") == "countdown":
                prev = None
                t = ov["t0"]
                while t < ov["t1"] - 0.02:
                    shown = math.ceil(countdown_value(ov, t) - 1e-6)
                    if shown != prev and shown > 0:
                        out.append({"t": t, "name": "beep" if shown <= 3 else "tick",
                                    "gain_db": -10 if shown <= 3 else -14, "auto": True})
                    prev = shown
                    t += 1 / fps
        return sorted(out, key=lambda e: e["t"])

    def _punches(self, sfx):
        """Punch-in zooms on key words and shake on impacts (compositor camera layer)."""
        out = []
        for b, bt in zip(self.story["beats"], self.timing):
            hl = [h.lower().strip(",.!?") for h in b.get("hl", [])]
            last = -9.0
            for w in bt["words"]:
                core = re.sub(r"[^\w$%',-]", "", w["text"].lower()).strip(",.")
                if core in hl and w["start"] - last > 0.7:
                    out.append({"t": w["start"], "kind": "punch", "amount": 0.055})
                    last = w["start"]
        for e in sfx:
            if e["name"] in ("impact", "bass_hit", "boom", "door_slam", "gasp_hit") and not e.get("dur"):
                strength = 1.0 if e["name"] in ("bass_hit", "boom") else 0.6
                out.append({"t": e["t"], "kind": "shake", "amount": strength})
                if e["name"] in ("bass_hit", "boom"):
                    out.append({"t": e["t"], "kind": "punch", "amount": 0.09})
        return sorted(out, key=lambda e: e["t"])

    def _events(self, shots, overlays, fx, punches):
        fps = self.fps
        notable = [s["f0"] / fps for s in shots]
        notable += [o["t0"] for o in overlays if o["type"] in ("transition", "money", "countdown", "warning", "meter",
                                                                  "status", "rarity", "stamp", "screen_fx")]
        notable += [e["t0"] for e in fx]
        notable += [p["t"] for p in punches if p["kind"] == "shake"]
        small = list(notable) + [p["t"] for p in punches]
        for tr in self.tracks:
            for sg in tr.segs:
                if sg.kind not in ("idle", "look_at", "freeze"):
                    small.append(sg.t0)
        return sorted(notable), sorted(small)

    def _fill_rhythm(self, shots, overlays, fx, punches, max_gap=1.4):
        """Where nothing changes on screen for longer than max_gap, add a subtle zoom pulse on the
        word closest to the middle of the gap (keeps the 0.5-1.5 s micro-rhythm of Shorts)."""
        words = [w["start"] for w in self.words]
        out = list(punches)
        for _ in range(3):
            _, small = self._events(shots, overlays, fx, out)
            ts = [0.0] + [t for t in small if 0 <= t <= self.duration] + [self.duration]
            added = False
            for a, b in zip(ts, ts[1:]):
                if b - a > max_gap:
                    mid = (a + b) / 2
                    cand = [w for w in words if a + 0.4 < w < b - 0.4]
                    t = min(cand, key=lambda w: abs(w - mid)) if cand else mid
                    out.append({"t": t, "kind": "punch", "amount": 0.03})
                    added = True
            if not added:
                break
        return sorted(out, key=lambda e: e["t"])

    def _highlights(self, shots, overlays, fx, punches):
        """Times of big highlights: a new location, an effect burst (teleport puff, morph, money rain),
        a big widget, a shake or a strong punch-in (bass hit / emphasis)."""
        fps = self.fps
        hl = [s["f0"] / fps for p_, s in zip([None] + shots, shots) if p_ is not None and s.get("scene") != p_.get("scene")]
        hl += [e["t0"] for e in fx]
        hl += [o["t0"] for o in overlays if o["type"] in ("money", "stamp", "rarity", "screen_fx", "meter", "warning",
                                                          "countdown", "status")]
        hl += [p["t"] for p in punches if p["kind"] == "shake" or p.get("amount", 0) >= 0.09]
        return sorted(hl)

    def _fill_highlights(self, shots, overlays, fx, punches, sfx, max_gap=5.5):
        """V3 rhythm: a big highlight every 4-6 s. Where the story leaves a longer gap, the most
        emphasised word inside it gets a strong punch-in with a whoosh (synced to the camera move)."""
        hl_words = []
        for b, bt in zip(self.story["beats"], self.timing):
            keys = {h.lower().strip(".,!?") for h in b.get("hl", [])}
            for w in self.words:
                if bt["t0"] <= w["start"] < bt["t1"] and w["text"].lower().strip(".,!?'\"") in keys:
                    hl_words.append(w["start"])
        words = [w["start"] for w in self.words]
        out = list(punches)
        for _ in range(10):
            ts = [0.0] + [t for t in self._highlights(shots, overlays, fx, out) if 0 <= t <= self.duration] + [self.duration]
            gap = max(zip(ts, ts[1:]), key=lambda ab: ab[1] - ab[0])
            if gap[1] - gap[0] <= max_gap:
                break
            a, b = gap
            mid = (a + b) / 2
            cand = [w for w in hl_words if a + 1.5 < w < b - 1.5] or [w for w in words if a + 1.5 < w < b - 1.5]
            t = min(cand, key=lambda w: abs(w - mid)) if cand else mid
            out = [p for p in out if abs(p["t"] - t) > 0.3]
            out.append({"t": t, "kind": "punch", "amount": 0.1, "highlight": True})
            sfx.append({"t": max(0.0, t - 0.12), "name": "whoosh_short", "auto": True, "event": True})
        return sorted(out, key=lambda e: e["t"])

    def _dynamics(self, shots, overlays, fx, punches):
        """Measure the visual rhythm: a small change every <= 1.5 s, a notable one every <= 3 s."""
        fps = self.fps
        notable, small = self._events(shots, overlays, fx, punches)

        def max_gap(ts):
            ts = sorted(t for t in ts if 0 <= t <= self.duration) + [self.duration]
            gaps = [b - a for a, b in zip([0.0] + ts, ts)]
            return round(max(gaps), 2) if gaps else 0.0
        lens = [(s["f1"] - s["f0"]) / fps for s in shots]
        # big highlights (V3: one every 4-6 s): a new location, an effect burst (teleport puff, morph,
        # money rain...), a big on-screen widget or a shake
        hl = self._highlights(shots, overlays, fx, punches)
        first = [t for t in small if t < 1.0]
        return {"max_gap_small_s": max_gap(small), "max_gap_notable_s": max_gap(notable),
                "max_gap_highlight_s": max_gap(hl), "first_second_events": len(first),
                "shots": len(shots), "avg_shot_s": round(sum(lens) / max(1, len(lens)), 2),
                "longest_shot_s": round(max(lens), 2) if lens else 0}

    # ------------------------------------------------------------ pieces
    def _hold(self, tr, st, t, item, items):
        self._unhold(tr, st, t)
        tr.held.append([t, 1e9, items.index(item) + 1])
        st["held"] = item

    def _unhold(self, tr, st, t):
        for h in tr.held:
            if h[1] > t and h[0] <= t:
                h[1] = t
        st["held"] = None

    @staticmethod
    def _size_pair(tracks, a, b, t):
        """Mean body scale of two characters at time t (morphs): giants keep more distance."""
        sa = A.morph_value(tracks[a], 19, t) if a in tracks else 1.0
        sb = A.morph_value(tracks[b], 19, t) if b in tracks else 1.0
        return max(0.6, (sa + sb) / 2)

    def _exit(self, tr, st, t, held_items):
        for p in tr.presence:
            if p[1] is None:
                p[1] = t
        self._unhold(tr, st, t)

    def _plan_camera(self, loc_index):
        F, fps = self.F, self.fps
        cam = np.zeros((F, 8), dtype=np.float32)
        shots = []
        arr = self.arr
        prev = None
        side_by_scene = {}
        for bi, (b, bt) in enumerate(zip(self.story["beats"], self.timing)):
            loc = b["loc"]
            li = self.loc_order.index(loc)
            f0, f1 = int(round(bt["t0"] * fps)), min(F, int(round(bt["t1"] * fps)))
            loc_index[f0:f1] = li
            if f1 <= f0:
                continue
            on_stage = [c for c in self.cidx if arr[self.cidx[c], (f0 + f1) // 2, 2] > -100]
            focus = b.get("_focus") if b.get("_focus") in on_stage else (on_stage[0] if on_stage else None)
            hint = b.get("shot") or {"hook": "push", "rule": "wide", "conflict": "medium", "twist": "close",
                                     "ending": "low"}.get(b.get("phase"), "medium")
            dur = (f1 - f0) / fps
            parts = self._split_shots(b, bt, f0, f1, hint, focus, on_stage)
            scene = self.scene_of_beat[bi]
            if scene not in side_by_scene:
                side_by_scene[scene] = 1 if self.rng.random() < 0.5 else -1
            side = side_by_scene[scene]
            for (a0, a1, kind, subj) in parts:
                if a1 <= a0:
                    continue
                if prev and prev["kind"] == kind and prev["subject"] == subj and prev["scene"] == scene:
                    kind = {"close": "medium", "medium": "close", "wide": "medium", "push": "medium",
                            "ots": "close", "low": "close", "track": "medium"}.get(kind, "medium")
                if not shots:
                    # the hook frame decides if viewers stay: open close on the narrator, never far away
                    kind = {"wide": "push", "high": "push", "track": "medium", "reveal": "push"}.get(kind, kind)
                    if "me" in on_stage:
                        subj = "me"
                ov = self.cam_overrides.get(len(shots))
                shot_side = side
                if ov:
                    kind = ov.get("kind", kind)
                    shot_side = ov.get("side", side)
                n = a1 - a0

                def solve_for(subj, kind):
                    si = self.cidx.get(subj)
                    n = a1 - a0
                    if si is None:
                        c = self._mark(loc, "center")
                        track = np.tile([c[0], c[1], 4.6], (n, 1))
                        yaw = 0.0
                    else:
                        sc = self.cast[si]["look"]["scale"]
                        seg = arr[si, a0:a1].copy()
                        # frames where the subject is off stage (not entered yet / already left) would
                        # aim the camera at the parking position: hold the nearest on-stage frame instead
                        valid = np.nonzero(seg[:, 2] > -100)[0]
                        if 0 < len(valid) < n:
                            idx = np.searchsorted(valid, np.arange(n)).clip(0, len(valid) - 1)
                            seg = seg[valid[idx]]
                        track = np.stack([seg[:, 0], seg[:, 1], np.array([A.head_z(r, sc) for r in seg])], 1)
                        moved = float(np.linalg.norm(track[-1, :2] - track[0, :2]))
                        if moved > 3.0 and kind not in ("wide", "reveal"):
                            kind = "track"
                        yaw = float(seg[0, 3]) if kind != "track" else float(seg[n // 2, 3])
                        if seg[0, 18] < -45:          # lying: camera from the side/above
                            kind = "high"
                    heads = []
                    mid = track[n // 2]
                    for c in on_stage:
                        i = self.cidx[c]
                        m = arr[i, (a0 + a1) // 2]
                        # a group shot frames the people around the subject; someone far across the street
                        # would push the camera so far back that everybody becomes tiny
                        if c != subj and math.hypot(m[0] - mid[0], m[1] - mid[1]) > 14.0:
                            continue
                        heads.append((float(m[0]), float(m[1]), A.head_z(m, self.cast[i]["look"]["scale"])))
                    char_boxes = []
                    for c in on_stage:
                        if c == subj:
                            continue
                        i = self.cidx[c]
                        m = arr[i, a0]
                        char_boxes.append((m[0] - 1.0 * m[19], m[1] - 1.0 * m[19], m[2], m[0] + 1.0 * m[19], m[1] + 1.0 * m[19],
                                           A.head_z(m, self.cast[i]["look"]["scale"]) + 0.6))
                    solver = self.cams[loc]
                    t_a, t_b = a0 / fps, a1 / fps
                    has_label = any(e["type"] in ("label", "hologram") and e.get("who") == subj and e["t0"] < t_b
                                    and e["t1"] > t_a for e in self.fx)
                    lift, dmul = (1.0, 1.5) if has_label and kind in ("close", "dutch", "push", "ots", "low", "reveal") else (0.0, 1.0)
                    start = track[0] if kind != "track" else track[min(n - 1, int(0.15 * n))]
                    if ov:
                        kind = ov.get("kind", kind)   # an override also beats automatic tracking
                    others_idx = [self.cidx[c] for c in on_stage if c != subj]

                    def attempt(kind, sd):
                        lf, dm = (lift, dmul) if kind in ("close", "dutch", "push", "ots", "low", "reveal") else (0.0, 1.0)
                        st0 = track[0] if kind != "track" else track[min(n - 1, int(0.15 * n))]
                        p, target, lens, q = solver.solve(kind, tuple(st0), yaw, heads, sd, char_boxes, lf, dm)
                        follow = None
                        if kind == "track":
                            sm = track.copy()
                            for i in range(1, n):
                                sm[i] = sm[i - 1] + (track[i] - sm[i - 1]) * (1 - 0.88 ** (60 / self.fps))   # 0.12/frame @60
                            follow = sm
                        elif kind in ("close", "medium", "push", "dutch", "low", "ots"):
                            sm = track.copy()
                            for i in range(1, n):
                                sm[i] = sm[i - 1] + (track[i] - sm[i - 1]) * (1 - 0.92 ** (60 / self.fps))   # 0.08/frame @60
                            follow = sm
                        drop = SHOT.get(kind, SHOT["medium"])[3] - lf
                        if follow is not None:
                            follow = follow - np.array([0, 0, drop])
                        cpos, ctgt = shot_motion(kind, p, target, n, self.rng, follow, self.fps)
                        for i in range(n):      # keep inside room bounds for every frame
                            cpos[i] = solver.clamp(list(cpos[i]))
                        # visibility over the WHOLE shot: props and the other characters where they are
                        # at that moment (they move), face and chest, camera never inside a character
                        samples = list(range(0, n, max(1, n // 10)))
                        vis = 0
                        for i in samples:
                            boxes = []
                            inside = False
                            for oi in others_idx:
                                m = arr[oi, a0 + i]
                                if m[2] < -100:
                                    continue
                                sc2 = self.cast[oi]["look"]["scale"]
                                boxes.append((m[0] - 1.1 * m[19], m[1] - 1.1 * m[19], m[2], m[0] + 1.1 * m[19], m[1] + 1.1 * m[19],
                                               A.head_z(m, sc2) + 0.65))
                                dc = math.hypot(cpos[i][0] - m[0], cpos[i][1] - m[1])
                                if dc < 2.0:
                                    inside = True
                                # foreground intrusion: someone much nearer than the subject fills the frame
                                # (allowed only as the shoulder of an over-the-shoulder shot)
                                ds = math.hypot(cpos[i][0] - track[i][0], cpos[i][1] - track[i][1])
                                # tight framings (close/push/low/dutch): anyone nearer than the subject
                                # and inside the lens fills half the picture -> not allowed
                                near_lim = (ds - 0.4) if kind in ("close", "push", "low", "dutch") else 0.75 * ds
                                if kind != "ots" and dc < near_lim and dc < 6.0:
                                    # angular test with the body's width (arms reach out ~1.4 studs)
                                    fx_, fy_ = ctgt[i][0] - cpos[i][0], ctgt[i][1] - cpos[i][1]
                                    ox, oy = m[0] - cpos[i][0], m[1] - cpos[i][1]
                                    ang = abs(math.degrees(math.atan2(fx_ * oy - fy_ * ox, fx_ * ox + fy_ * oy)))
                                    half = math.degrees(hfov(lens)) / 2
                                    if ang - math.degrees(math.atan2(1.4, dc)) < half:
                                        inside = True
                            if solver.foreground_clutter(cpos[i], ctgt[i], lens):
                                inside = True
                            face = track[i]
                            chest = (face[0], face[1], face[2] - 1.6)
                            if (not inside and solver.in_frame(cpos[i], ctgt[i], face, lens, 0.95)
                                    and not solver.occluded(cpos[i], face, boxes)
                                    and not solver.occluded(cpos[i], chest, boxes)):
                                vis += 1
                        return dict(kind=kind, side=sd, cpos=cpos, ctgt=ctgt, lens=lens, q=q, vis=vis / len(samples))

                    ALTS = {"track": ["medium", "close"], "close": ["medium", "ots"], "medium": ["close", "wide"],
                            "ots": ["close", "medium"], "low": ["medium", "close"], "push": ["close", "medium"],
                            "wide": ["medium", "high"], "reveal": ["medium", "close"], "high": ["medium"],
                            "dutch": ["close", "medium"]}
                    options = [(kind, shot_side), (kind, -shot_side)]
                    if not ov:
                        options += [(k2, sd) for k2 in ALTS.get(kind, ["medium"]) for sd in (shot_side, -shot_side)]
                    best = None
                    for k2, sd in options:
                        r = attempt(k2, sd)
                        if best is None or (r["vis"], r["q"]) > (best["vis"], best["q"]):
                            best = r
                        if r["vis"] >= 0.9 and r["q"] >= 0.5:
                            best = r
                            break
                    best["subject"] = subj
                    return best

                best = solve_for(subj, kind)
                if best["vis"] < 0.7 and not ov:
                    # nobody can see this subject well from anywhere: show whoever can be seen
                    # (usually the other half of the interaction)
                    for alt in [c for c in on_stage if c != subj]:
                        r = solve_for(alt, kind)
                        if r["vis"] > best["vis"] + 0.15:
                            best = r
                        if best["vis"] >= 0.9:
                            break
                subj = best["subject"]
                kind, cpos, ctgt, lens, q, vis_ratio = (best["kind"], best["cpos"], best["ctgt"], best["lens"],
                                                        best["q"], best["vis"])
                if q < 0.5:
                    self.issues.append(f"beat {bi}: camera quality {q:.2f} for {kind} on {subj}")
                if vis_ratio < 0.7:
                    self.issues.append(f"beat {bi}: {subj} visible in only {vis_ratio:.0%} of shot {len(shots)}")
                cam[a0:a1, 0:3] = cpos
                cam[a0:a1, 3:6] = ctgt
                cam[a0:a1, 6] = lens
                cam[a0:a1, 7] = 9.0 * best["side"] if kind == "dutch" else 0.0
                shot = {"beat": bi, "f0": int(a0), "f1": int(a1), "kind": kind, "subject": subj, "loc": loc,
                        "quality": round(float(q), 2), "subject_visible": round(vis_ratio, 2), "scene": scene}
                shots.append(shot)
                prev = shot
        return cam, shots

    # max shot length per phase: fast cutting in action, calmer (but never static) elsewhere
    SHOT_MAX = {"hook": 1.8, "rule": 2.6, "conflict": 2.4, "action": 1.35, "twist": 2.0, "ending": 2.4}
    ALT_KIND = {"close": "medium", "medium": "close", "wide": "medium", "push": "close", "ots": "close",
                "low": "close", "track": "close", "reveal": "close", "high": "medium", "dutch": "medium"}
    ACTION_KINDS = ["close", "low", "medium", "ots"]

    @staticmethod
    def _crossing(tracks, cid, path, t0, dur, min_d=1.9):
        """If walking `path` during [t0, t0+dur] comes closer than min_d to another character's
        simultaneous movement, return the end time of that movement, else None."""
        for oid, otr in tracks.items():
            if oid == cid:
                continue
            for sg in otr.segs:
                if sg.kind not in A.LOCOMOTION or not sg.path or sg.t1 <= t0 or sg.t0 >= t0 + dur:
                    continue
                for i in range(21):
                    t = t0 + dur * i / 20
                    if not (sg.t0 <= t <= sg.t1):
                        continue
                    a = _along(path, (t - t0) / dur)
                    b = _along(sg.path, (t - sg.t0) / max(1e-3, sg.t1 - sg.t0))
                    if math.hypot(a[0] - b[0], a[1] - b[1]) < min_d:
                        return sg.t1
        return None

    def _split_shots(self, b, bt, f0, f1, hint, focus, on_stage):
        """Cut a beat into shots no longer than SHOT_MAX[phase]; cuts land between words and the
        shots alternate between the acting character and whoever reacts to it."""
        fps = self.fps
        dur = (f1 - f0) / fps
        limit = self.SHOT_MAX.get(b.get("phase"), 2.4)
        n = max(1, math.ceil(dur / limit - 0.15))
        if n == 1 or not focus:
            return [(f0, f1, hint, focus)]
        starts = [w["start"] for w in bt["words"]]
        cuts = []
        for k in range(1, n):
            want = (f0 + (f1 - f0) * k / n) / fps
            near = [w for w in starts if abs(w - want) < 0.35]
            c = int(round((min(near, key=lambda w: abs(w - want)) if near else want) * fps))
            if c - (cuts[-1] if cuts else f0) >= int(0.55 * fps) and f1 - c >= int(0.55 * fps):
                cuts.append(c)
        bounds = [f0] + cuts + [f1]
        tgts = [t for t in b.get("_targets", []) if t in on_stage and t != focus]
        other = tgts[0] if tgts else next((c for c in on_stage if c != focus), focus)
        parts = []
        for k in range(len(bounds) - 1):
            if b.get("phase") == "hook" and "me" in on_stage:
                # the first seconds decide whether viewers stay: always the hero, getting closer
                subj = "me"
                kind = hint if k == 0 else ("close" if k % 2 else "medium")
            elif k == 0:
                kind, subj = hint, focus
            elif b.get("phase") == "action":
                # action: alternate the mover and the reaction, varied angles
                subj = other if k % 2 else focus
                kind = self.ACTION_KINDS[(k + int(f0)) % len(self.ACTION_KINDS)]
            else:
                subj = other if (k % 2 and other != focus) else focus
                kind = self.ALT_KIND.get(hint, "close") if k % 2 else hint
            parts.append((bounds[k], bounds[k + 1], kind, subj))
        return parts

    def _post_checks(self, arr):
        """Collision / floating checks on the final animation."""
        F = arr.shape[1]
        coll = 0
        hug_frames = set()
        for tr in self.tracks:
            for s in tr.segs:
                if s.kind == "hug":
                    hug_frames.update(range(int(s.t0 * self.fps), int(s.t1 * self.fps) + 1))
        for f in range(0, F, 3):
            on = [i for i in range(arr.shape[0]) if arr[i, f, 2] > -100]
            for a in range(len(on)):
                for b2 in range(a + 1, len(on)):
                    i, j = on[a], on[b2]
                    d = math.hypot(arr[i, f, 0] - arr[j, f, 0], arr[i, f, 1] - arr[j, f, 1])
                    if d < 0.85 * (arr[i, f, 19] + arr[j, f, 19]) and f not in hug_frames:
                        coll += 1
        self.collision_frames = coll * 3
        if coll:
            self.issues.append(f"character proximity < 1.7 studs in ~{coll * 3} frames")
        # floating: a standing character (not jumping / sitting / lying / falling) must touch the floor
        floating = 0
        for ci, tr in enumerate(self.tracks):
            air = set()
            for sg in tr.segs:
                if sg.kind in ("jump", "fall", "startle"):
                    air.update(range(int(sg.t0 * self.fps), int(sg.t1 * self.fps) + 2))
            for f in range(0, F, 2):
                z, pitch, leg = arr[ci, f, 2], arr[ci, f, 18], arr[ci, f, 13]
                if z > -100 and f not in air and abs(pitch) < 1 and leg < 45 and z > 0.45 and arr[ci, f, 21] < 0.01:
                    floating += 1
        self.floating_frames = floating * 2
        if floating:
            self.issues.append(f"floating standing character in ~{floating * 2} frames")

    def _scene_spec(self, fx):
        r = self.cfg["render"]
        v = self.cfg["video"]
        return {
            "render": {"width": v["width"], "height": v["height"], "fps": v["fps"], "scale": r["scale"],
                       "engine": r["engine"], "eevee_samples": r["eevee_samples"], "device": r["device"],
                       "frame_format": r["frame_format"], "jpeg_quality": r["jpeg_quality"],
                       "raytrace": r.get("raytrace", True), "shadow_scale": r.get("shadow_scale", 1.0), "shadow_rays": r.get("shadow_rays", 4), "shadow_steps": r.get("shadow_steps", 16), "shadow_jitter": r.get("shadow_jitter", True), "shadow_filter": r.get("shadow_filter", 1.0), "eevee_overrides": r.get("eevee_overrides", {}),
                       "exposure": r.get("exposure", 0.15)},
            "face_dir": str(self.face_dir),
            "locations": [self.locs[n] for n in self.loc_order],
            "characters": [{"id": c["id"], "look": c["look"], "held_items": self.held_items[c["id"]]}
                           for c in self.cast],
            "fx": [{k: v for k, v in e.items() if k != "scene"} for e in fx],
        }
