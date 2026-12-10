"""End-to-end production pipeline with caching, resume and automatic fixes.

  story -> score -> TTS + word timestamps -> plan (scenes, animation, camera, FX)
  -> 3D render -> audio mix -> composite + subtitles -> QA -> auto-fix -> metadata

Every step writes its result into output/<production id>/ together with a
hash of its inputs (state.json).  Re-running a production skips every step
whose inputs did not change, and a crashed render resumes at the first
missing frame.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import uuid
from pathlib import Path

import numpy as np

from . import db
from .config import ROOT, load_config, path, setup_logging

log = logging.getLogger("pipeline")

STEPS = ["story", "tts", "plan", "render", "mix", "composite", "qa", "metadata"]


class Cancelled(Exception):
    pass


def _code_hash(*rel) -> str:
    """Hash of the source files a step depends on: a code update invalidates cached results."""
    base = Path(__file__).resolve().parent
    return hashlib.sha1(b"".join((base / r).read_bytes() for r in rel)).hexdigest()[:12]


def _h(*parts) -> str:
    return hashlib.sha1(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _kill_stale_workers(pid_file: Path):
    """Workers of an earlier, killed run of the same production (their pids are in render.pids)."""
    if not pid_file.exists():
        return
    for tok in pid_file.read_text().split():
        try:
            pid = int(tok)
            if os.name == "nt":
                continue        # pid may be reused; Windows workers stop themselves (parent check)
            else:
                cmdline = Path(f"/proc/{pid}/cmdline").read_bytes() if Path(f"/proc/{pid}").exists() else b""
                if b"blender_scene" in cmdline:
                    os.kill(pid, 9)
                    log.warning("killed stale render worker %d", pid)
        except Exception:
            pass
    pid_file.unlink(missing_ok=True)


class Production:
    def __init__(self, pid: str):
        self.pid = pid
        self.dir = path(load_config()["paths"]["output_dir"]) / pid
        self.fps = load_config()["video"]["fps"]
        self.dir.mkdir(parents=True, exist_ok=True)
        self.state_file = self.dir / "state.json"
        self.state = json.loads(self.state_file.read_text()) if self.state_file.exists() else {"steps": {}}
        self.progress_cb = None
        self.cancel = threading.Event()

    # ---------------------------------------------------------------- utils
    def save_state(self):
        tmp = self.state_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state, indent=1))
        os.replace(tmp, self.state_file)

    def done(self, step, h):
        return self.state["steps"].get(step) == h

    def mark(self, step, h):
        self.state["steps"][step] = h
        # invalidate everything after this step if its hash changed
        self.save_state()

    def invalidate_from(self, step):
        i = STEPS.index(step)
        for s in STEPS[i:]:
            self.state["steps"].pop(s, None)
        self.save_state()

    def report(self, step, frac, msg=""):
        overall = (STEPS.index(step) + max(0.0, min(1.0, frac))) / len(STEPS)
        if step == "render":
            overall = (STEPS.index("render") + frac * 3.0) / (len(STEPS) + 2)
        elif STEPS.index(step) > STEPS.index("render"):
            overall = (STEPS.index(step) + 2 + frac) / (len(STEPS) + 2)
        else:
            overall = (STEPS.index(step) + frac) / (len(STEPS) + 2)
        db.upsert_production(self.pid, status="running", step=step, progress=round(overall, 4))
        if self.progress_cb:
            self.progress_cb(self.pid, step, overall, msg)
        if self.cancel.is_set():
            raise Cancelled()

    def jload(self, name):
        return json.loads((self.dir / name).read_text(encoding="utf-8"))

    def jsave(self, name, data):
        (self.dir / name).write_text(json.dumps(data, indent=1, default=_np_default), encoding="utf-8")

    # ---------------------------------------------------------------- steps
    def step_tts(self, story):
        cfg = load_config()
        t = cfg["tts"]
        text = " ".join(b["text"] for b in story["beats"])
        rapid = t.get("profile") == "rapid"
        h = _h(text, t["voice"], t["speed"], t["sentence_pause"], t.get("stop_pause_max", 0.32),
               t.get("comma_pause_max", 0.15), t.get("max_chunk_chars", 110), t.get("beat_pause"),
               t.get("max_chunk_sentences", 2), "v4-natural-edgetrim", t.get("continuous", False),
               t.get("stop_pause_min", 0.0), t.get("ellipsis_pause"),
               [b["text"] for b in story["beats"]],     # beat split changes pauses
               {k: t.get(k) for k in ("profile", "target_wpm", "emphasis", "flow_punctuation", "sentence_gap",
                                      "phrase_gap")} if rapid else None,
               _code_hash("tts/rapid.py", "tts/emphasis.py", "tts/kokoro_engine.py", "tts/pauses.py") if rapid else None,
               {k: t.get(k) for k in ("pause_mode", "pauses", "speech_wpm")} if rapid else None,
               [bool(b.get("reveal")) for b in story["beats"]])
        if self.done("tts", h) and (self.dir / "voice.wav").exists():
            return self.jload("words.json")
        self.report("tts", 0.1, "synthesising narration")
        from .tts.kokoro_engine import get_engine, write_wav, SR
        eng = get_engine(cfg)
        speed = t["speed"]
        max_audio = cfg["video"]["max_seconds"] - 1.0
        markup = None
        if rapid:
            # Rapid-Fire Viral AI (Voice Engine V2, VOICE_PROFILE.md): sentence ends inside the script
            # become commas (continuation tone), meaning-based stress markup, pauses tightened after
            # synthesis, model speed calibrated to target_wpm (no post speed-up).
            from .tts import emphasis as E
            spoken = E.flow_punctuation(text) if t.get("flow_punctuation", True) else text
            keys = [w for b in story["beats"] for w in (b.get("hl") or [])]
            markup = E.kokoro_markup(E.analyze(spoken, keys)) if t.get("emphasis", True) else spoken

        def synth(sp):
            eng.speed = sp
            a, ws = eng.synthesize(text, t["sentence_pause"],
                                   stop_pause_max=t.get("stop_pause_max", 0.32),
                                   comma_pause_max=t.get("comma_pause_max", 0.15),
                                   max_chunk_chars=t.get("max_chunk_chars", 110),
                                   segments=[b["text"] for b in story["beats"]],
                                   beat_pause=t.get("beat_pause"),
                                   max_chunk_sentences=t.get("max_chunk_sentences", 2),
                                   continuous=t.get("continuous", False),
                                   stop_pause_min=t.get("stop_pause_min", 0.0),
                                   ellipsis_pause=t.get("ellipsis_pause"), markup=markup)
            if rapid:
                a, ws = self._rapid_post(a, ws, t, SR, story)
            return a, ws

        adaptive = rapid and t.get("pause_mode") == "adaptive"
        if rapid and (t.get("target_wpm") or t.get("speech_wpm")):
            from .tts.rapid import wpm, count_words
            audio, words = synth(speed)
            if adaptive and t.get("speech_wpm"):
                # V6: calibrate the ARTICULATION rate (speech without the shaped pauses), so longer
                # meaningful pauses never make the words themselves faster (K4 tempo stays the same)
                paused = sum(b.get("after_s", 0.0) for b in self._pause_report.boundaries if "target_s" in b)
                got = 60.0 * count_words(text) / max(1e-3, len(audio) / SR - paused)
                speed = round(float(np.clip(speed * t["speech_wpm"] / got, 0.8, 1.8)), 3)
            else:
                got = wpm(text, len(audio) / SR)
                speed = round(float(np.clip(speed * t["target_wpm"] / got, 0.8, 1.8)), 3)
        for attempt in range(4):
            audio, words = synth(speed)
            dur = len(audio) / SR
            if dur <= max_audio:
                break
            # too long: speak slightly faster (never more than +10 %), else the story must change
            speed = round(speed * min(1.05, max_audio / dur + 0.01), 3)
            if speed > t["speed"] * 1.1 and not rapid:
                raise StoryTooLong(f"narration {dur:.1f}s > {max_audio:.1f}s even at faster speed")
        else:
            raise StoryTooLong(f"narration {dur:.1f}s > {max_audio:.1f}s")
        write_wav(self.dir / "voice.wav", audio)
        data = {"words": [w.to_dict() for w in words], "duration": len(audio) / SR, "speed": speed,
                "voice": t["voice"]}
        if rapid:
            from .tts.rapid import measure
            data["voice_measure"] = measure(audio, SR, text)
            data["markup"] = markup
            if adaptive:
                data["pauses"] = {"summary": self._pause_report.summary(),
                                  "boundaries": self._pause_report.boundaries}
        self.jsave("words.json", data)
        self.mark("tts", h)
        return data

    _pause_report = None

    def _rapid_post(self, audio, words, t, sr, story=None):
        """trim lead-in -> pauses -> trim tail; word times follow every cut.

        pause_mode "adaptive" (V6, default): every word boundary gets the pause its meaning asks for
        (tts/pauses.py: comma 0.10, comma + transition 0.15, sentence 0.17, thought change 0.22,
        reveal 0.28 s - the WHOLE audible pause); otherwise the old uniform tightening."""
        from .tts import rapid as R
        a, start = R.trim_edges(audio, sr, tail=0.06, return_start=True)
        for w in words:
            w.start, w.end = max(0.0, w.start - start), max(0.0, w.end - start)
        if t.get("pause_mode") == "adaptive":
            from .tts import pauses as P
            reveal = P.reveal_starts(story["beats"]) if story else set()
            classes = P.classify([w.text for w in words], reveal)
            a, rep = P.shape(a, sr, words, classes, t.get("pauses"), t.get("phrase_gap", 0.07))
            self._pause_report = rep
            fix = []
            for e in rep.boundaries:      # a fill inserted between two words belongs to neither word
                if "ins_at" in e:
                    fix.append((e["i"], e["ins_at"]))
        else:
            a, rep = R.tighten(a, sr, t.get("sentence_gap", 0.11), t.get("phrase_gap", 0.07))
            fix = []
        a2, s2 = R.trim_edges(a, sr, tail=0.06, return_start=True)
        end = len(a2) / sr
        for w in words:
            w.start = round(max(0.0, min(end, rep.remap(w.start) - s2)), 4)
            w.end = round(max(w.start + 0.05, min(end, rep.remap(w.end) - s2)), 4)
        for i, t_ins in fix:
            if i + 1 < len(words):
                after = rep.remap(t_ins) - s2           # end of the inserted silence
                words[i + 1].start = round(max(words[i + 1].start, after), 4)
                words[i].end = round(min(words[i].end, words[i + 1].start), 4)
        return R.level(a2), words

    def step_plan(self, story, words):
        cfg = load_config()
        overrides = self.state.get("camera_overrides", {})
        directed = story.get("direction")
        code = ["plan/planner.py", "plan/anim.py", "plan/camera.py", "plan/nav.py", "world/locations.py",
                "world/characters.py"]
        if directed:      # V5 director: hand-directed timeline (inthistown/direct/scripts/<direction>.py)
            code += ["direct/core.py", "direct/actor.py", "direct/camera.py", "direct/director.py",
                     f"direct/scripts/{directed}.py", "world/sets_v5.py", "world/models_v5.py", "world/props.py",
                     "world/world_sets.py", "world/citygen.py"]
        h = _h(story["beats"], story["cast"], words["duration"], cfg["render"], cfg["video"], overrides,
               self.state["steps"].get("tts"), directed, _code_hash(*code))
        if self.done("plan", h) and (self.dir / "anim.npz").exists():
            return self.jload("plan.json")
        self.report("plan", 0.2, "planning scenes, animation and camera")
        from .world.faces import build_atlases, STYLES
        fdir = path(cfg["paths"]["cache_dir"]) / "faces"
        for s in STYLES:
            build_atlases(s, fdir)
        if directed:
            from .direct.director import plan_directed
            res = plan_directed(story, words["words"], words["duration"], cfg, fdir)
        else:
            from .plan.planner import Planner
            P = Planner(story, words["words"], words["duration"], cfg, fdir, seed=story.get("seed", 1),
                        cam_overrides={int(k): v for k, v in overrides.items()})
            res = P.plan()
        old_anim = None
        if (self.dir / "anim.npz").exists():
            with np.load(self.dir / "anim.npz") as z:
                old_anim = {k: z[k].copy() for k in z.files}
        old_scene = (self.dir / "scene.json").read_text() if (self.dir / "scene.json").exists() else None
        self.jsave("scene.json", res["scene"])
        np.savez_compressed(self.dir / "anim.npz", **res["anim"])
        plan = {k: res[k] for k in ("overlays", "sfx", "shots", "timing", "duration", "frames", "issues", "cast",
                                      "punches", "dynamics")}
        for k in ("directed", "interactions"):
            if k in res:
                plan[k] = res[k]
        self.jsave("plan.json", plan)
        # a new plan means old frames are invalid
        if (self.dir / "frames").exists() and self.state["steps"].get("plan") not in (None, h):
            # keep every finished frame whose picture cannot have changed (same scene, same camera,
            # same character poses, same environment); delete only the others
            same_scene = old_scene == (self.dir / "scene.json").read_text()
            new_anim = res["anim"]
            if not same_scene or old_anim is None or any(
                    old_anim.get(k) is None or old_anim[k].shape != new_anim[k].shape for k in new_anim):
                shutil.rmtree(self.dir / "frames")
            else:
                F = new_anim["camera"].shape[0]
                changed = np.zeros(F, bool)
                changed |= np.abs(new_anim["camera"] - old_anim["camera"]).max(1) > 1e-4
                changed |= np.abs(new_anim["env"] - old_anim["env"]).max(1) > 1e-4
                changed |= new_anim["loc_index"] != old_anim["loc_index"]
                for k in ("loc_index2", "loc_mix"):          # V5 lighting-mood blends
                    if k in new_anim:
                        changed |= np.abs(new_anim[k].astype(float) - old_anim[k].astype(float)) > 1e-4
                if "objs" in new_anim and new_anim["objs"].size:   # V5 dynamic objects (world state)
                    changed |= np.abs(new_anim["objs"] - old_anim["objs"]).max(axis=(0, 2)) > 1e-4
                changed |= (np.abs(new_anim["chars"] - old_anim["chars"]).max(axis=(0, 2)) > 1e-4)
                for f in np.where(changed)[0]:
                    for ext in ("jpg", "png"):
                        (self.dir / "frames" / f"{f:05d}.{ext}").unlink(missing_ok=True)
                log.info("plan changed: %d of %d frames invalidated", int(changed.sum()), F)
        self.mark("plan", h)
        return plan

    def render_frames(self, plan, only: list[int] | None = None):
        """Render frames with N parallel Blender processes; restarts crashed workers (finished frames kept)."""
        cfg = load_config()
        frames = self.dir / "frames"
        frames.mkdir(exist_ok=True)
        ext = "jpg" if cfg["render"]["frame_format"] == "JPEG" else "png"
        py = cfg["render"].get("blender_python") or sys.executable
        wanted = sorted(only) if only else list(range(plan["frames"]))

        def missing():
            return [f for f in wanted if not (frames / f"{f:05d}.{ext}").exists()]

        todo = missing()
        if not todo:
            return
        workers = max(1, int(cfg["render"].get("workers", 1)))
        _kill_stale_workers(self.dir / "render.pids")
        env = dict(os.environ, ITT_PARENT_PID=str(os.getpid()))
        logf = open(self.dir / "render.log", "a", encoding="utf-8")
        t0 = time.time()
        n_total = len(todo)
        for attempt in range(3):
            todo = missing()
            if not todo:
                break
            k = max(1, min(workers, len(todo) // 30 or 1))
            size = int(np.ceil(len(todo) / k))
            chunks = [todo[i * size:(i + 1) * size] for i in range(k)]
            procs = []
            for ch in chunks:
                if not ch:
                    continue
                cmd = [py, "-m", "inthistown.render.blender_scene", str(self.dir / "scene.json"),
                       str(self.dir / "anim.npz"), str(frames), str(ch[0]), str(ch[-1])]
                if ch[-1] - ch[0] + 1 != len(ch):          # only list frames when there are gaps
                    cmd.append(",".join(map(str, ch)))     # (keeps Windows' 32k command line short)
                procs.append(subprocess.Popen(cmd, cwd=str(ROOT), stdout=logf, stderr=subprocess.STDOUT, env=env))
            (self.dir / "render.pids").write_text(" ".join(str(p.pid) for p in procs))
            try:
                while any(p.poll() is None for p in procs):
                    time.sleep(2.0)
                    left = len(missing())
                    done_n = n_total - left
                    spf = (time.time() - t0) / max(1, done_n)
                    self.report("render", done_n / n_total,
                                f"frame {done_n}/{n_total}, {spf:.1f}s/frame, ~{left * spf / 60:.0f} min left")
            except Cancelled:
                for p in procs:
                    p.kill()
                raise
            bad = [p.returncode for p in procs if p.returncode != 0]
            if not bad:
                break
            log.warning("render worker(s) exited with %s (attempt %d), resuming", bad, attempt + 1)
        logf.close()
        left = missing()
        if left:
            raise RuntimeError(f"render incomplete: {len(left)} frames missing (see render.log)")

    def step_preview(self, plan):
        """Render one key frame per shot first (they are part of the final frame set, nothing is wasted)
        and save a labelled contact sheet: problems are visible minutes after the start, not after an hour."""
        from PIL import Image, ImageDraw
        h = _h(self.state["steps"].get("plan"), "preview-v1")
        if self.done("preview", h) and (self.dir / "shots_preview.jpg").exists():
            return
        keys = sorted({min(plan["frames"] - 1, (s["f0"] + s["f1"]) // 2) for s in plan["shots"]})
        self.report("render", 0.0, f"preview: {len(keys)} key frames (one per shot)")
        self.render_frames(plan, only=keys)
        ext = "jpg" if load_config()["render"]["frame_format"] == "JPEG" else "png"
        tw, th, cols = 180, 320, 8
        rows = int(np.ceil(len(plan["shots"]) / cols))
        sheet = Image.new("RGB", (cols * tw, rows * (th + 30)), (12, 12, 16))
        d = ImageDraw.Draw(sheet)
        for i, s in enumerate(plan["shots"]):
            f = min(plan["frames"] - 1, (s["f0"] + s["f1"]) // 2)
            fp = self.dir / "frames" / f"{f:05d}.{ext}"
            x, y = (i % cols) * tw, (i // cols) * (th + 30)
            if fp.exists():
                sheet.paste(Image.open(fp).convert("RGB").resize((tw, th)), (x, y + 30))
            d.text((x + 4, y + 2), f"#{i} b{s['beat']} {s['kind']} {s['subject']}", fill=(255, 220, 0))
            d.text((x + 4, y + 15), f"{s['f0'] / self.fps:.1f}-{s['f1'] / self.fps:.1f}s", fill=(200, 200, 200))
        sheet.save(self.dir / "shots_preview.jpg", quality=88)
        self.mark("preview", h)

    def step_render(self, plan):
        rc = _code_hash("render/blender_scene.py")
        h = _h(self.state["steps"].get("plan"), "render-v1", rc)
        if self.done("render", h):
            return
        fdir = self.dir / "frames"
        if self.state.get("render_code") not in (None, rc) and fdir.exists():
            # the scene builder changed: frames rendered with the old code are stale
            old = list(fdir.glob("*.jpg"))
            for fp in old:
                fp.unlink()
            log.info("render code changed: %d cached frames invalidated", len(old))
        self.state["render_code"] = rc
        self.save_state()
        self.step_preview(plan)
        self.report("render", 0.0, "starting 3D render")
        self.render_frames(plan)
        self.mark("render", h)

    def step_mix(self, plan):
        cfg = load_config()
        from .audio.mixer import mix, music_file
        mf, _ = music_file(cfg)
        h = _h(self.state["steps"].get("tts"), plan["sfx"], plan["duration"], cfg["audio"], str(mf),
               mf.stat().st_mtime if mf.exists() else 0, _code_hash("audio/mixer.py", "audio/synth.py", "audio/music_loop.py"))
        if self.done("mix", h) and (self.dir / "mix.json").exists():
            return self.jload("mix.json")
        self.report("mix", 0.3, "mixing voice, music and sound effects")
        stats = mix(self.dir / "voice.wav", plan["duration"], plan["sfx"], self.dir / "audio_mix.wav")
        self.jsave("mix.json", stats)
        self.mark("mix", h)
        return stats

    def step_composite(self, plan, words):
        cfg = load_config()
        h = _h(self.state["steps"].get("render"), self.state["steps"].get("mix"), cfg["subtitles"],
               cfg["video"], self.state.get("rerendered", 0), _code_hash("compositor.py", "ui_game.py"))
        if self.done("composite", h) and (self.dir / "final.mp4").exists():
            return self.jload("composite.json")
        self.report("composite", 0.0, "subtitles, overlays and encoding")
        from .compositor import composite
        res = composite(self.dir / "frames", plan, words["words"], self.dir / "audio_mix.wav",
                        self.dir / "final.mp4", progress=lambda k: self.report("composite", k))
        self.jsave("composite.json", res)
        self.mark("composite", h)
        return res

    def step_qa(self, story, plan, words, comp, mixs):
        from .qa import run_qa
        self.report("qa", 0.1, "quality control")
        prev = [{"id": u["id"], "text": u["text"]} for u in db.used_stories()]
        res = run_qa(self.dir, plan, story, words["words"], comp, mixs, prev)
        self.jsave("qa.json", res)
        return res

    # ---------------------------------------------------------------- run
    def run(self, story: dict | None = None):
        setup_logging()
        if story is None:
            story = self.jload("story.json")
        else:
            self.jsave("story.json", story)
        from .config import set_format
        set_format(story.get("format", "town"))       # V6: format-specific lengths ([formats.*])
        cfg = load_config()
        db.upsert_production(self.pid, story_id=story["id"], status="running", step="story", progress=0.0,
                             error=None)
        try:
            words = self.step_tts(story)
            plan = self.step_plan(story, words)
            self.step_render(plan)
            mixs = self.step_mix(plan)
            comp = self.step_composite(plan, words)
            qa = self.step_qa(story, plan, words, comp, mixs)
            # ---- automatic fixes, then re-check (at most 2 rounds)
            for rnd in range(2):
                fixed = self.auto_fix(qa, story, plan)
                if not fixed:
                    break
                plan = self.jload("plan.json")
                mixs = self.step_mix(plan)
                comp = self.step_composite(plan, words)
                qa = self.step_qa(story, plan, words, comp, mixs)
            from .metadata import build
            meta = build(story)
            meta["qa_summary"] = {"passed": qa["passed"], "fails": qa["fails"],
                                  "human_review": [c["name"] for c in qa["checks"] if c["status"] == "human"]}
            self.jsave("metadata.json", meta)
            db.mark_used(story["id"])
            db.upsert_production(self.pid, status="done" if qa["passed"] else "done_with_warnings",
                                 step="metadata", progress=1.0, video=str(self.dir / "final.mp4"),
                                 qa={"passed": qa["passed"], "fails": qa["fails"]}, meta=meta)
            self.report_final = qa
            return {"video": str(self.dir / "final.mp4"), "qa": qa, "meta": meta}
        except Cancelled:
            db.upsert_production(self.pid, status="cancelled", error="cancelled by user")
            raise
        except Exception as e:
            log.error("production %s failed: %s\n%s", self.pid, e, traceback.format_exc())
            db.upsert_production(self.pid, status="error", error=f"{type(e).__name__}: {e}")
            raise

    def auto_fix(self, qa, story, plan) -> bool:
        """Repair what can be repaired automatically. Returns True if anything changed."""
        changed = False
        fa = qa.get("frame_analysis", {})
        bad = fa.get("bad_shots", [])
        weak = [i for i, s in enumerate(plan["shots"]) if s["subject_visible"] < 0.5]
        targets = sorted(set(bad) | set(weak))
        tried = self.state.setdefault("fix_attempts", {})
        targets = [t for t in targets if tried.get(str(t), 0) < 2]
        if targets and plan.get("directed"):
            # a directed timeline has no automatic camera solver: report, never move the camera blindly
            log.warning("auto-fix skipped for directed plan; weak shots %s need a script change", targets)
            return False
        if targets:
            log.info("auto-fix: re-solving camera for shots %s", targets)
            for t in targets:
                tried[str(t)] = tried.get(str(t), 0) + 1
            self.save_state()
            self.regenerate_shots(targets, reason="qa")
            changed = True
        return changed

    def regenerate_shots(self, shot_ids: list[int], reason="user"):
        """New camera for the given shots; only their frames are re-rendered."""
        plan = self.jload("plan.json")
        story = self.jload("story.json")
        from .config import set_format
        set_format(story.get("format", "town"))
        words = self.jload("words.json")
        ov = self.state.setdefault("camera_overrides", {})
        alt = ["medium", "wide", "close", "low", "ots", "high"]
        for sid in shot_ids:
            s = plan["shots"][sid]
            cur = ov.get(str(sid), {})
            n = cur.get("n", 0) + 1
            kinds = [k for k in alt if k != s["kind"]]
            ov[str(sid)] = {"kind": kinds[(n - 1) % len(kinds)], "side": -1 if n % 2 else 1, "n": n}
        self.save_state()
        old_cam = np.load(self.dir / "anim.npz")["camera"].copy()
        self.state["steps"].pop("plan", None)
        new_plan = self.step_plan(story, words)
        new_cam = np.load(self.dir / "anim.npz")["camera"]
        # delete frames whose camera changed, then render only those
        frames = self.dir / "frames"
        diff = np.where(np.abs(new_cam - old_cam).max(1) > 1e-4)[0].tolist() if old_cam.shape == new_cam.shape \
            else list(range(new_plan["frames"]))
        for f in diff:
            for ext in ("jpg", "png"):
                (frames / f"{f:05d}.{ext}").unlink(missing_ok=True)
        if diff:
            self.render_frames(new_plan, only=diff)
        self.state["steps"]["render"] = _h(self.state["steps"].get("plan"), "render-v1")
        self.state["rerendered"] = self.state.get("rerendered", 0) + 1
        self.save_state()
        return diff


class StoryTooLong(RuntimeError):
    pass


def _np_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


def new_production_id() -> str:
    return time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]


def produce(idea=None, script=None, theme=None, story=None, progress_cb=None, cancel=None, pid=None) -> dict:
    """Generate a story (unless given) and produce one finished short (pid: fixed production folder)."""
    from .story.generator import generate_story
    setup_logging()
    pid = pid or new_production_id()
    P = Production(pid)
    P.progress_cb = progress_cb
    if cancel is not None:
        P.cancel = cancel
    db.upsert_production(pid, status="running", step="story", progress=0.0)
    for attempt in range(4):
        if story is None:
            if progress_cb:
                progress_cb(pid, "story", 0.0, "writing story")
            story = generate_story(idea=idea, theme=theme, script=script)
        db.mark_used(story["id"])          # reserve now so parallel/batch jobs never pick the same story
        try:
            return {"pid": pid, **P.run(story)}
        except StoryTooLong as e:
            if script or (story and story.get("user_script")):
                db.upsert_production(pid, status="error", error=f"Your script is too long for 40 s: {e}")
                raise
            log.warning("story too long (%s), picking another", e)
            db.save_story(story, used=True)    # never pick it again
            story = None
            P.invalidate_from("tts")
        except Exception:
            if not script and not story.get("user_script"):
                db.release(story["id"])        # failed production: the story may be used again later
            raise
    raise RuntimeError("could not find a story that fits 40 seconds")


# ===================================================================== job queue
class JobQueue:
    """Sequential background worker used by the web UI (rendering is CPU/GPU bound)."""

    def __init__(self):
        self.jobs: list[dict] = []
        self.lock = threading.Lock()
        self.cv = threading.Condition(self.lock)
        self.current_cancel = None
        threading.Thread(target=self._worker, daemon=True).start()

    def submit(self, kind="produce", **kw) -> dict:
        job = {"id": uuid.uuid4().hex[:8], "kind": kind, "params": kw, "status": "queued", "progress": 0.0,
               "step": "", "message": "", "pid": None, "error": None, "created": time.time()}
        with self.cv:
            self.jobs.append(job)
            self.cv.notify()
        return job

    def cancel(self, job_id):
        with self.lock:
            for j in self.jobs:
                if j["id"] == job_id:
                    if j["status"] == "queued":
                        j["status"] = "cancelled"
                    elif j["status"] == "running" and self.current_cancel:
                        self.current_cancel.set()
                    return True
        return False

    def list(self):
        with self.lock:
            return [dict(j) for j in self.jobs[-100:]]

    def _worker(self):
        while True:
            with self.cv:
                while not any(j["status"] == "queued" for j in self.jobs):
                    self.cv.wait()
                job = next(j for j in self.jobs if j["status"] == "queued")
                job["status"] = "running"
                self.current_cancel = threading.Event()

            def cb(pid, step, frac, msg, job=job):
                job.update(pid=pid, step=step, progress=round(frac, 4), message=msg)
            try:
                p = job["params"]
                if job["kind"] == "produce":
                    res = produce(idea=p.get("idea"), script=p.get("script"), theme=p.get("theme"),
                                  story=p.get("story"), progress_cb=cb, cancel=self.current_cancel)
                    job["pid"] = res["pid"]
                    job["result"] = {"video": res["video"], "passed": res["qa"]["passed"], "fails": res["qa"]["fails"]}
                elif job["kind"] == "regenerate_shot":
                    P = Production(p["pid"])
                    P.progress_cb = cb
                    P.cancel = self.current_cancel
                    job["pid"] = p["pid"]
                    P.regenerate_shots([int(p["shot"])])
                    P.run()
                elif job["kind"] == "resume":
                    P = Production(p["pid"])
                    P.progress_cb = cb
                    P.cancel = self.current_cancel
                    job["pid"] = p["pid"]
                    P.run()
                job["status"] = "done"
                job["progress"] = 1.0
            except Cancelled:
                job["status"] = "cancelled"
            except Exception as e:
                job["status"] = "error"
                job["error"] = f"{type(e).__name__}: {e}"
                log.error("job %s failed: %s", job["id"], traceback.format_exc())
