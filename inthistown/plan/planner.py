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
from .camera import CameraSolver, shot_motion, SHOT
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
                scene_id += 1
                scene_start = t0
                for cid, st in list(state.items()):
                    self._exit(tracks[cid], st, t0, held_items)
                state = {}
                if bi > 0:
                    overlays.append({"type": "transition", "t0": t0, "t1": t0 + 0.22,
                                     "style": "whip" if bi % 2 else "flash"})
                    sfx.append({"t": max(0, t0 - 0.12), "name": "whoosh"})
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
            emo = parse_emo(b.get("emo", ""))
            focus = b.get("speaker") or (acts[0]["who"] if acts else "me")
            if focus not in state:
                focus = "me" if "me" in state else (next(iter(state)) if state else None)
            b["_focus"] = focus
            b["_targets"] = [a["target"] for a in acts if a.get("target")]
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
                                near = 2.6 if kind == "hug" else 3.4
                                if dd > near + 0.5:
                                    goal = (op[0] + dx / dd * near, op[1] + dy / dd * near)
                                tgt = other
                        elif kind == "run_away":
                            threats = [s["pos"] for c2, s in state.items() if c2 != cid] or [[st["pos"][0], st["pos"][1] - 5]]
                            tx = np.mean([p[0] for p in threats])
                            ty = np.mean([p[1] for p in threats])
                            cands = [v for k2, v in L["marks"].items() if not k2.startswith(("sit_", "lie_"))]
                            far = max(cands, key=lambda v: math.hypot(v[0] - tx, v[1] - ty))
                            goal = (far[0], far[1])
                        elif a["arg"]:
                            m = self._mark(loc, a["arg"])
                            goal = (m[0], m[1])
                            st["mark"] = a["arg"]
                        if goal is not None:
                            others = [tuple(s["pos"]) for c2, s in state.items() if c2 != cid]
                            path = nav.path(tuple(st["pos"]), goal, others)
                            if path is None:
                                path = [tuple(st["pos"]), tuple(nav.nearest_free(goal[0], goal[1], others))]
                                self.issues.append(f"beat {bi}: no path for {cid}, direct move")
                            Lp = A.path_length(path)
                            dur = max(0.45, Lp / speed)
                            share = avail * (0.75 if remaining > 1 or kind in ("hug", "give", "sit") else 1.0)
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
                    elif kind == "hug":
                        tr.segs.append(A.Seg(cur, end, "hug"))
                        if tgt and tgt in state:
                            tracks[tgt].segs.append(A.Seg(cur + 0.1, end, "hug"))
                            tracks[tgt].looks.append((cur, end, cid))
                    else:
                        gk = kind if kind != "run" else "afraid"
                        tr.segs.append(A.Seg(cur, end, gk))
                    if tgt and tgt in state and kind not in ("give",):
                        tr.looks.append((cur, end, tgt))
                        # whoever is addressed looks back
                        if kind in ("talk", "argue", "point", "wave", "smug", "laugh", "angry", "afraid"):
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
                elif spec["type"] in ("hologram", "beam"):
                    spec["t1"] = t1 + (0.6 if spec["type"] == "hologram" else 0)
                spec.setdefault("seed", int(self.rng.integers(1 << 20)))
                fx.append(spec)
            for u in b.get("ui", []) or []:
                ov = dict(u)
                ov["t0"] = t0 + 0.05
                ov["t1"] = t1 if u["type"] not in ("stamp", "rarity") else min(self.duration, t1 + 0.3)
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
            return (float(a[0]), float(a[1]), float(a[2]) + 4.7 * tracks[cid].scale)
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
        scene = self._scene_spec(fx)
        return {
            "scene": scene,
            "anim": {"chars": arr, "camera": cam, "env": env, "loc_index": loc_index},
            "overlays": overlays, "sfx": sorted(sfx, key=lambda s: s["t"]), "shots": shots,
            "timing": [{"t0": bt["t0"], "t1": bt["t1"], "text": b["text"], "hl": b.get("hl", []),
                        "phase": b.get("phase"), "loc": b["loc"]} for b, bt in zip(beats, self.timing)],
            "duration": self.duration, "frames": self.F, "issues": self.issues, "cast": self.cast,
        }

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
            parts = [(f0, f1, hint, focus)]
            if dur > 3.4 and len(on_stage) > 1:
                cut = f0 + int((f1 - f0) * 0.55)
                # put the cut between words, not in the middle of one
                for w in bt["words"]:
                    wf = int(w["start"] * fps)
                    if abs(wf - cut) < fps * 0.4:
                        cut = wf
                        break
                tgts = [t for t in b.get("_targets", []) if t in on_stage and t != focus]
                second = tgts[0] if tgts else next((c for c in on_stage if c != focus), focus)
                alt = {"close": "medium", "medium": "close", "wide": "medium", "push": "close"}.get(hint, "close")
                parts = [(f0, cut, hint, focus), (cut, f1, alt, second)]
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
                si = self.cidx.get(subj)
                n = a1 - a0
                if si is None:
                    c = self._mark(loc, "center")
                    track = np.tile([c[0], c[1], 4.6], (n, 1))
                    yaw = 0.0
                else:
                    sc = self.cast[si]["look"]["scale"]
                    seg = arr[si, a0:a1]
                    track = np.stack([seg[:, 0], seg[:, 1], seg[:, 2] + 4.75 * sc], 1)
                    moved = float(np.linalg.norm(track[-1, :2] - track[0, :2]))
                    if moved > 3.0 and kind not in ("wide", "reveal"):
                        kind = "track"
                    yaw = float(seg[0, 3]) if kind != "track" else float(seg[n // 2, 3])
                    if seg[0, 18] < -45:          # lying: camera from the side/above
                        kind = "high"
                heads = []
                for c in on_stage:
                    i = self.cidx[c]
                    m = arr[i, (a0 + a1) // 2]
                    heads.append((float(m[0]), float(m[1]), float(m[2]) + 4.75 * self.cast[i]["look"]["scale"]))
                char_boxes = []
                for c in on_stage:
                    if c == subj:
                        continue
                    i = self.cidx[c]
                    m = arr[i, a0]
                    char_boxes.append((m[0] - 1.0, m[1] - 1.0, m[2], m[0] + 1.0, m[1] + 1.0, m[2] + 5.3))
                solver = self.cams[loc]
                t_a, t_b = a0 / fps, a1 / fps
                has_label = any(e["type"] in ("label", "hologram") and e.get("who") == subj and e["t0"] < t_b
                                and e["t1"] > t_a for e in self.fx)
                lift, dmul = (1.0, 1.5) if has_label and kind in ("close", "dutch", "push", "ots", "low", "reveal") else (0.0, 1.0)
                start = track[0] if kind != "track" else track[min(n - 1, int(0.15 * n))]
                if ov:
                    kind = ov.get("kind", kind)   # an override also beats automatic tracking
                p, target, lens, q = solver.solve(kind, tuple(start), yaw, heads, shot_side, char_boxes, lift, dmul)
                if q < 0.5:
                    self.issues.append(f"beat {bi}: camera quality {q:.2f} for {kind} on {subj}")
                # smooth subject following for tracking shots
                follow = None
                if kind == "track":
                    sm = track.copy()
                    for i in range(1, n):
                        sm[i] = sm[i - 1] + (track[i] - sm[i - 1]) * 0.12
                    follow = sm
                elif kind in ("close", "medium", "push", "dutch", "low", "ots"):
                    sm = track.copy()
                    for i in range(1, n):
                        sm[i] = sm[i - 1] + (track[i] - sm[i - 1]) * 0.08
                    follow = sm
                drop = SHOT.get(kind, SHOT["medium"])[3] - lift
                if follow is not None:
                    follow = follow - np.array([0, 0, drop])
                cpos, ctgt = shot_motion(kind, p, target, n, self.rng, follow)
                # keep inside room bounds and out of objects for every frame
                for i in range(n):
                    cp = solver.clamp(list(cpos[i]))
                    cpos[i] = cp
                cam[a0:a1, 0:3] = cpos
                cam[a0:a1, 3:6] = ctgt
                cam[a0:a1, 6] = lens
                cam[a0:a1, 7] = 9.0 * side if kind == "dutch" else 0.0
                vis = 0
                for i in range(0, n, max(1, n // 8)):
                    if solver.in_frame(cpos[i], ctgt[i], track[i], lens, 0.95) and not solver.occluded(
                            cpos[i], track[i]):
                        vis += 1
                vis_ratio = vis / len(range(0, n, max(1, n // 8)))
                shot = {"beat": bi, "f0": int(a0), "f1": int(a1), "kind": kind, "subject": subj, "loc": loc,
                        "quality": round(float(q), 2), "subject_visible": round(vis_ratio, 2), "scene": scene}
                shots.append(shot)
                prev = shot
        return cam, shots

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
                    if d < 1.7 and f not in hug_frames:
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
                if z > -100 and f not in air and abs(pitch) < 1 and leg < 45 and z > 0.45:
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
                       "raytrace": r.get("raytrace", True), "shadow_scale": r.get("shadow_scale", 1.0),
                       "exposure": r.get("exposure", 0.15)},
            "face_dir": str(self.face_dir),
            "locations": [self.locs[n] for n in self.loc_order],
            "characters": [{"id": c["id"], "look": c["look"], "held_items": self.held_items[c["id"]]}
                           for c in self.cast],
            "fx": [{k: v for k, v in e.items() if k != "scene"} for e in fx],
        }
