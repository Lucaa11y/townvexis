"""Director: turns a direction script into the pipeline's plan / scene / animation data.

A direction script (``inthistown/direct/scripts/<name>.py``) defines ``direct(D)`` and uses the
reusable API of this class:
  D.word(i, "text")     time of a narration word (synchronisation)
  D.actor(id)           a character (actor.Actor): poses, moves, reaches, expressions
  D.objects[id]         dynamic objects with keyframed state (ObjState): appear, move, spin, open
  D.shot(...)           camera shots (camera.Shot)
  D.ui(...)             game UI events (compositor ui_game), optionally anchored to world points
  D.sfx(t, name)        sound events (audio/synth.py library)
  D.emit(...)           particle emitters (XP gems, coins, sparkles, clippings, pixels)
  D.mood(t, set_world)  lighting mood / time-lapse blends
Everything is evaluated per frame at the real frame rate (config [video] fps, 30 since 2026-12-09; no frame doubling).
"""
from __future__ import annotations

import copy
import importlib
import math

import numpy as np

from ..world import ocean_sets, sets_v5, world_sets
from ..world.characters import resolve_cast
from .actor import Actor, NCH
from .camera import CameraTrack, Shot, project, px_per_stud
from .core import Curve, ease

OBJ_CH = ["x", "y", "z", "rx", "ry", "rz", "sx", "sy", "sz", "vis", "aux"]
ALL_SETS = {**sets_v5.SETS, **world_sets.WORLD_SETS, **ocean_sets.OCEAN_SETS}          # V6: In This World sets join the library
ALL_WORLDS = {**sets_v5.WORLDS, **world_sets.WORLD_MOODS, **ocean_sets.OCEAN_MOODS}


class ObjState:
    """Keyframed state of one dynamic object (+ optional function overrides)."""

    def __init__(self, spec):
        self.spec = spec
        p, r = spec["pivot"], spec.get("rot", [0, 0, 0])
        init = dict(x=p[0], y=p[1], z=p[2], rx=r[0], ry=r[1], rz=r[2], sx=1.0, sy=1.0, sz=1.0, vis=1.0, aux=0.0)
        self.curves = {k: Curve(v) for k, v in init.items()}
        self.fns = []        # (t0, t1, fn(t) -> dict of channels)
        self.parent = spec.get("parent")

    def set(self, t, e="inout", **ch):
        for k, v in ch.items():
            self.curves[k].key(t, v, "step" if k == "vis" else e)
        return self

    def drive(self, t0, t1, fn):
        self.fns.append((t0, t1, fn))
        return self

    def at(self, t):
        c = {k: cv.value(t) for k, cv in self.curves.items()}
        for (t0, t1, fn) in self.fns:
            if t0 <= t <= t1:
                c.update(fn(t))
        return c


def _rot_matrix(rx, ry, rz):
    a, b, g = map(math.radians, (rx, ry, rz))
    Rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    Ry = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    Rz = np.array([[math.cos(g), -math.sin(g), 0], [math.sin(g), math.cos(g), 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


class Director:
    def __init__(self, story, words, audio_dur, cfg, face_dir):
        self.story, self.words, self.cfg = story, words, cfg
        self.fps = cfg["video"]["fps"]
        self.audio_dur = audio_dur
        self.duration = min(cfg["video"]["max_seconds"], audio_dur + float(story.get("tail", 1.2)))
        self.F = int(round(self.duration * self.fps))
        self.face_dir = face_dir
        self.cam = CameraTrack(self.fps, self.F)
        self.actors: dict[str, Actor] = {}
        self.cast = []
        self.sets = {}
        self.objects: dict[str, ObjState] = {}
        self.obj_order: list[str] = []
        self.locs = []           # (name, set, world key)
        self.loc_keys = []       # (t, loc index, blend-to index, blend start, blend end)
        self.overlays = []
        self.sfx_events = []
        self.emitters = []
        self.env = Curve((1.0, 1.0, 1.0, 1.0, 0.0))
        self.issues = []
        self.beat_index = 0
        self._wi = self._index_words()

    # ------------------------------------------------------------ words / beats
    def _index_words(self):
        import re
        out = []
        for i, w in enumerate(self.words):
            out.append((re.sub(r"[^a-z0-9]", "", w["text"].lower()), w))
        return out

    def word(self, n, text=None, end=False):
        """Time of the n-th narration word (0-based); text is checked so a script never drifts."""
        w = self.words[n]
        if text is not None:
            import re
            if re.sub(r"[^a-z0-9]", "", w["text"].lower()) != re.sub(r"[^a-z0-9]", "", text.lower()):
                raise ValueError(f"word {n} is '{w['text']}', script expected '{text}'")
        return w["end"] if end else w["start"]

    def find(self, text, after=0.0, end=False):
        import re
        key = re.sub(r"[^a-z0-9]", "", text.lower())
        for k, w in self._wi:
            if k == key and w["start"] >= after - 1e-6:
                return w["end"] if end else w["start"]
        raise ValueError(f"word '{text}' not found after {after}")

    def beats(self):
        from ..plan.planner import beat_timing
        return beat_timing(self.story["beats"], self.words, self.audio_dur, self.duration)

    # ------------------------------------------------------------ building blocks
    def use_set(self, name, **kw):
        if name not in self.sets:
            s = ALL_SETS[name](**kw)
            self.sets[name] = s
            for o in s["objects"]:
                self.add_object(o)
        return self.sets[name]

    def add_object(self, spec):
        spec = copy.deepcopy(spec)
        self.objects[spec["id"]] = ObjState(spec)
        self.obj_order.append(spec["id"])
        return self.objects[spec["id"]]

    def location(self, name, set_name, world_key):
        self.use_set(set_name)
        self.locs.append((name, set_name, world_key))
        return len(self.locs) - 1

    def loc(self, t, name, blend_to=None, b0=None, b1=None):
        idx = [n for n, *_ in self.locs].index(name)
        j = [n for n, *_ in self.locs].index(blend_to) if blend_to else -1
        self.loc_keys.append((t, idx, j, b0, b1))

    def setup_cast(self, ids):
        req = [{"id": i} if isinstance(i, str) else i for i in ids]
        cast = resolve_cast(req, self.story.get("seed", 1))
        for c, r in zip(cast, req):
            if r.get("held_items"):
                c["held_items"] = list(r["held_items"])
            self.cast.append(c)
            a = Actor(c["id"], c["look"], self.fps, self.F)
            a.set(0.0, "step", vis=0.0, x=-5000.0 - 20 * len(self.actors), y=-5000.0)
            self.actors[c["id"]] = a
        return [self.actors[c["id"]] for c in cast]

    def actor(self, cid) -> Actor:
        return self.actors[cid]

    def show(self, cid, t0, t1, x=None, y=None, z=0.0, yaw=None):
        """Actor on stage from t0 to t1 (hidden and parked away otherwise)."""
        a = self.actors[cid]
        a.set(t0, "step", vis=1.0)
        if x is not None:
            a.place(t0, x, y, z, yaw)
        a.set(t1, "step", vis=0.0)
        return a

    def shot(self, t0, t1, kind="static", name="", subject=None, **kw):
        return self.cam.add(Shot(t0, t1, kind, name, subject, **kw))

    def sfx(self, t, name, gain_db=0.0, **kw):
        self.sfx_events.append({"t": round(float(t), 3), "name": name, "gain_db": gain_db, **kw})

    def ui(self, kind, t0, t1, anchor=None, **params):
        """Game UI event. anchor: world point (tuple) or fn(t)->point; the widget follows it on screen."""
        ov = {"type": "ui_" + kind, "t0": round(float(t0), 3), "t1": round(float(t1), 3), **params}
        if anchor is not None:
            ov["_anchor"] = anchor
        self.overlays.append(ov)
        return ov

    def screen_fx(self, kind, t0, t1, **kw):
        self.overlays.append({"type": "screen_fx", "fx": kind, "t0": t0, "t1": t1, **kw})

    def transition(self, t, style="whip"):
        self.overlays.append({"type": "transition", "style": style, "t0": t, "t1": t + 0.2})

    def emit(self, t0, t1, style, pos=None, track=None, **kw):
        e = {"t0": round(t0, 3), "t1": round(t1, 3), "style": style, "fps": self.fps, "seed": len(self.emitters) + 3,
             **kw}
        if track is not None:
            f0 = int(t0 * self.fps)
            f1 = int((t1 + kw.get("life", 0.8)) * self.fps)
            e["f0"] = f0
            e["track"] = [[round(float(v), 3) for v in track(f / self.fps)] for f in range(f0, f1 + 1)]
        else:
            e["pos"] = [round(float(v), 3) for v in pos]
        self.emitters.append(e)
        return e

    def glow(self, t0, t1, color=(1.0, 0.85, 0.4), energy=6000.0, fin=0.15, fout=0.4):
        """Accent light near the camera target (golden glow of a reward, red alarm ...)."""
        self.env.key(t0 - fin, (1.0, 1.0, 1.0, 1.0, 0.0), "linear")
        self.env.key(t0, (*color, 1.0, energy), "out")
        self.env.key(t1, (*color, 1.0, energy), "linear")
        self.env.key(t1 + fout, (1.0, 1.0, 1.0, 1.0, 0.0), "inout")

    # ------------------------------------------------------------ camera queries
    def cam_row(self, t):
        s = self.cam.shot_at(t)
        pos, tgt, lens, roll = s.raw(min(t, s.t1 + 0.5))
        return np.array([*pos, *tgt, lens, roll], float)

    def screen_point(self, t, px, py, depth):
        """World point that the camera at time t sees at pixel (px, py) and the given depth
        (XP gems flying into the progress bar, ...)."""
        from .camera import basis, SENSOR_H, ASPECT
        row = self.cam_row(t)
        pos, right, up, fwd = basis(row)
        W, H = self.cfg["video"]["width"], self.cfg["video"]["height"]
        tv = SENSOR_H / 2 / row[6]
        x = (px / (W / 2) - 1) * tv * ASPECT
        y = (1 - py / (H / 2)) * tv
        return pos + depth * (fwd + right * x + up * y)

    # ------------------------------------------------------------ world queries
    def obj_matrix(self, oid, t):
        st = self.objects[oid]
        c = st.at(t)
        R = _rot_matrix(c["rx"], c["ry"], c["rz"]) @ np.diag([c["sx"], c["sy"], c["sz"]])
        T = np.array([c["x"], c["y"], c["z"]])
        if st.parent:
            PR, PT = self.obj_matrix(st.parent, t)
            return PR @ R, PR @ T + PT
        return R, T

    def obj_point(self, oid, t, local=(0, 0, 0)):
        R, T = self.obj_matrix(oid, t)
        return R @ np.array(local, float) + T

    def mow(self, lawn_id, mower_id, t0, t1, deck=(3.4, 3.6)):
        """World state of a lawn: every tile under the mower deck is cut at the moment the deck
        reaches it (physically consistent stripes).  Returns the number of tiles cut."""
        spec = self.objects[lawn_id].spec
        tiles = np.array(spec["tiles"], float)
        cut = np.array(spec["cut_t"], float)
        hw, hd = deck[0] / 2 + 0.35, deck[1] / 2 + 0.2
        for f in range(int(t0 * self.fps), int(t1 * self.fps) + 1):
            t = f / self.fps
            R, T = self.obj_matrix(mower_id, t)
            loc = (tiles - T[:2]) @ R[:2, :2]          # world -> mower local (rotation only, z ignored)
            hit = (np.abs(loc[:, 0]) <= hw) & (np.abs(loc[:, 1]) <= hd) & (cut > t)
            cut[hit] = t
        spec["cut_t"] = [round(float(c), 4) if c < 1e8 else 1e9 for c in cut]
        return int((cut < 1e8).sum())

    def spin_wheels(self, parent_id, t0, t1):
        """Wheels of a vehicle turn with the distance the vehicle actually travels."""
        dist = [0.0]
        prev = self.obj_point(parent_id, t0)
        ts = [t0 + k / self.fps for k in range(int((t1 - t0) * self.fps) + 2)]
        R0, _ = self.obj_matrix(parent_id, t0)
        for t in ts[1:]:
            p = self.obj_point(parent_id, t)
            R, _ = self.obj_matrix(parent_id, t)
            fwd = R @ np.array([0, -1.0, 0])
            dist.append(dist[-1] + float((p - prev) @ fwd))
            prev = p
        dist = np.array(dist)
        for oid in self.obj_order:
            st = self.objects[oid]
            if st.parent == parent_id and st.spec.get("kind") == "wheel":
                r = st.spec.get("radius", 1.2)
                st.drive(t0, t1, lambda t, r=r: {"rx": math.degrees(np.interp(t, ts, dist) / r)})
                st.set(t1 + 1e-3, "step", rx=math.degrees(dist[-1] / r))

    # ------------------------------------------------------------ bake
    def _bake_locs(self):
        li = np.zeros(self.F, np.int32)
        li2 = -np.ones(self.F, np.int32)
        mix = np.zeros(self.F, np.float32)
        keys = sorted(self.loc_keys)
        for f in range(self.F):
            t = f / self.fps
            cur = None
            for k in keys:
                if k[0] <= t + 1e-9:
                    cur = k
            if cur is None:
                cur = keys[0]
            li[f] = cur[1]
            if cur[2] >= 0:
                li2[f] = cur[2]
                mix[f] = ease("inout", (t - cur[3]) / max(1e-6, cur[4] - cur[3]))
        return li, li2, mix

    def _bake_overlays(self, cam):
        W, H = self.cfg["video"]["width"], self.cfg["video"]["height"]
        out = []
        for ov in self.overlays:
            ov = dict(ov)
            anc = ov.pop("_anchor", None)
            if anc is not None:
                f0 = max(0, int(ov["t0"] * self.fps))
                f1 = min(self.F - 1, int(ov["t1"] * self.fps) + 1)
                tr = []
                for f in range(f0, f1 + 1):
                    p = anc(f / self.fps) if callable(anc) else anc
                    pr = project(cam[f], p, W, H)
                    if pr is None:
                        tr.append([0, 0, 0, 0])
                    else:
                        tr.append([round(pr[0], 1), round(pr[1], 1), round(px_per_stud(cam[f], pr[2], H), 2), 1])
                ov["track"] = tr
                ov["f0"] = f0
            out.append(ov)
        return out

    def _shots_info(self, cam, chars):
        W, H = self.cfg["video"]["width"], self.cfg["video"]["height"]
        shots = []
        bts = self.beats()
        for i, s in enumerate(self.cam.shots):
            f0 = int(round(s.t0 * self.fps))
            f1 = int(round((self.cam.shots[i + 1].t0 if i + 1 < len(self.cam.shots) else self.duration) * self.fps))
            f1 = min(f1, self.F)
            vis, inband = [], []
            band = self._caption_band()
            for f in range(f0, f1, 6):
                t = f / self.fps
                subj = s.subject
                if subj is None:
                    vis.append(1.0)
                    continue
                p = subj(t) if callable(subj) else (self.actors[subj].head(t) if subj in self.actors else
                                                    self.obj_point(subj, t))
                pr = project(cam[f], p, W, H)
                vis.append(1.0 if pr and 0.04 * W < pr[0] < 0.96 * W and 0.03 * H < pr[1] < 0.97 * H else 0.0)
                if band and pr and s.subject in self.actors:
                    # a face under the centred caption word: the head must not sit in the caption band
                    inband.append(1.0 if band[0] < pr[0] < band[2] and band[1] - 40 < pr[1] < band[3] + 40 else 0.0)
            beat = max([k for k, b in enumerate(bts) if b["t0"] <= s.t0 + 1e-6] or [0])
            shots.append({"f0": f0, "f1": f1, "kind": s.kind, "name": s.name,
                          "subject": s.subject if isinstance(s.subject, str) else (s.name or "point"),
                          "beat": beat, "subject_visible": round(float(np.mean(vis)) if vis else 1.0, 2),
                          "face_in_caption_band": round(float(np.mean(inband)), 2) if inband else 0.0,
                          "quality": 1.0})
        return shots

    def _camera_clearance(self, cam, shots, step=4):
        """V7: the camera must never sit INSIDE a building / solid block (renders a black or one-colour
        frame; ocean_sky test frames).  Axis-aligned boxes (yaw 0/90/180/270) of every loaded set."""
        boxes = []
        for s in self.sets.values():
            for p in s.get("parts", []):
                if p.get("t") != "box" or p.get("alpha", 1.0) < 1.0:
                    continue
                rot = p.get("rot") or [0, 0, 0]
                if abs(rot[0]) > 1 or abs(rot[1]) > 1:
                    continue
                a = int(round(rot[2])) % 180
                if a not in (0, 90):
                    continue
                sx, sy, sz = p["s"]
                if a == 90:
                    sx, sy = sy, sx
                if min(sx, sy, sz) < 1.0:
                    continue
                boxes.append((*p["p"], sx / 2, sy / 2, sz / 2))
        if not boxes:
            return []
        B = np.array(boxes, np.float32)
        out = []
        for sh in shots:
            fr = list(range(sh["f0"], max(sh["f0"] + 1, sh["f1"]), step))
            inside = 0
            for f in fr:
                c = cam[f][:3]
                d = np.abs(B[:, :3] - c)
                if np.any(np.all(d < B[:, 3:6] - 0.05, axis=1)):
                    inside += 1
            if inside:
                out.append(f"shot {sh['name'] or sh['f0']} ({sh['f0'] / self.fps:.2f} s): camera inside a solid block "
                           f"in {inside}/{len(fr)} sampled frames")
        return out

    def _caption_band(self):
        from ..compositor import caption_box
        return caption_box(self.cfg) if self.cfg["subtitles"].get("mode") == "single_word" else None

    def _dynamics(self, shots, overlays):
        cuts = [s["f0"] / self.fps for s in shots]
        ui = [o["t0"] for o in overlays]
        sfx = [e["t"] for e in self.sfx_events]
        em = [e["t0"] for e in self.emitters]
        small = sorted(cuts + ui + sfx + em)
        notable = sorted(cuts + ui + em)
        hl = sorted(em + [o["t0"] for o in overlays if o.get("big")])

        def gap(ts):
            ts = [t for t in ts if 0 <= t <= self.duration] + [self.duration]
            g = [b - a for a, b in zip([0.0] + ts, ts)]
            return round(max(g), 2)
        lens = [(s["f1"] - s["f0"]) / self.fps for s in shots]
        return {"max_gap_small_s": gap(small), "max_gap_notable_s": gap(notable), "max_gap_highlight_s": gap(hl),
                "first_second_events": len([t for t in small if t < 1.0]), "shots": len(shots),
                "avg_shot_s": round(sum(lens) / max(1, len(lens)), 2), "longest_shot_s": round(max(lens), 2)}

    def bake(self):
        r, v = self.cfg["render"], self.cfg["video"]
        cam = self.cam.bake()
        chars = np.stack([self.actors[c["id"]].bake() for c in self.cast]) if self.cast else \
            np.zeros((0, self.F, NCH), np.float32)
        objs = np.zeros((len(self.obj_order), self.F, len(OBJ_CH)), np.float32)
        for i, oid in enumerate(self.obj_order):
            st = self.objects[oid]
            for f in range(self.F):
                c = st.at(f / self.fps)
                objs[i, f] = [c[k] for k in OBJ_CH]
        li, li2, mix = self._bake_locs()
        env = np.array([self.env.value(f / self.fps) for f in range(self.F)], np.float32)
        # scene spec: every set's geometry once; one location entry per lighting mood
        locations, built = [], set()
        for (name, set_name, wk) in self.locs:
            S = self.sets[set_name]
            entry = {"name": name, "world": copy.deepcopy(ALL_WORLDS[wk]), "origin": S["origin"],
                     "parts": [] if set_name in built else S["parts"],
                     "lights": S["lights"] + (S.get("night_lights", []) if wk == "night" else [])}
            built.add(set_name)
            locations.append(entry)
        obj_specs = [self.objects[o].spec for o in self.obj_order]
        scene = {"render": {"width": v["width"], "height": v["height"], "fps": v["fps"], "scale": r["scale"],
                            "engine": r["engine"], "eevee_samples": r["eevee_samples"], "device": r["device"],
                            "frame_format": r["frame_format"], "jpeg_quality": r["jpeg_quality"],
                            "raytrace": r.get("raytrace", True), "shadow_scale": r.get("shadow_scale", 1.0), "shadow_rays": r.get("shadow_rays", 4), "shadow_steps": r.get("shadow_steps", 16), "shadow_jitter": r.get("shadow_jitter", True), "shadow_filter": r.get("shadow_filter", 1.0), "shadow_pool": r.get("shadow_pool", 512), "eevee_overrides": r.get("eevee_overrides", {}),
                            "exposure": r.get("exposure", 0.15)},
                 "clip_end": float(self.story.get("clip_end", 900.0)),
                 "face_dir": str(self.face_dir), "locations": locations,
                 "characters": [{"id": c["id"], "look": c["look"], "held_items": c.get("held_items", [])}
                                for c in self.cast],
                 "fx": [], "objects": obj_specs, "emitters": self.emitters}
        overlays = self._bake_overlays(cam)
        shots = self._shots_info(cam, chars)
        for sh in shots:
            if sh.get("face_in_caption_band", 0) > 0.5 and (sh["f1"] - sh["f0"]) / self.fps > 0.8:
                self.issues.append(f"shot {sh['name'] or sh['f0']} ({sh['f0'] / self.fps:.2f} s): face of "
                                   f"{sh['subject']} sits under the centred caption ({sh['face_in_caption_band']:.0%})")
        self.issues += self._camera_clearance(cam, shots)
        bts = self.beats()
        timing = [{"t0": bt["t0"], "t1": bt["t1"], "text": b["text"], "hl": b.get("hl", []),
                   "loc": None} for bt, b in zip(bts, self.story["beats"])]
        interactions = [e for a in self.actors.values() for e in a.events]
        for e in interactions:
            # re-measure on the FINAL animation (later keys/layers may have moved the body)
            a = self.actors[e["actor"]]
            hw = a.hand_world(a.channels_at(e["t"]), e.get("side", "r"))
            e["error"] = round(float(np.linalg.norm(hw - np.array(e["target"]))), 3)
            if e["error"] > 0.35:
                self.issues.append(f"interaction {e['kind']} of {e['actor']} at {e['t']} s misses by {e['error']} studs")
        anim = {"chars": chars, "camera": cam, "env": env, "loc_index": li, "loc_index2": li2, "loc_mix": mix,
                "objs": objs}
        plan = {"overlays": overlays, "sfx": sorted(self.sfx_events, key=lambda e: e["t"]), "shots": shots,
                "timing": timing, "duration": self.duration, "frames": self.F, "fps": self.fps, "issues": self.issues,
                "cast": self.cast, "punches": [], "dynamics": self._dynamics(shots, overlays),
                "interactions": interactions, "directed": True}
        return {"scene": scene, "anim": anim, **plan}


def plan_directed(story, words, audio_dur, cfg, face_dir):
    mod = importlib.import_module(f"inthistown.direct.scripts.{story['direction']}")
    D = Director(story, words, audio_dur, cfg, face_dir)
    mod.direct(D)
    return D.bake()
