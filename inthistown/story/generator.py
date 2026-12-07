"""Story generation, multi-stage:

  1. drafts     every unused authored story (stories.py) in all its variants (hook versions,
                with / without optional beats, alternative beats), plus LLM drafts if Ollama runs
  2. critique   critic.critique() scores 12 criteria and asks 6 questions of every beat
  3. select     best draft = passed QA first, then highest weighted total
  4. revise     critic.revise() fixes what it can (length, un-animatable beats); LLM drafts get one
                rewrite round with the critic's issues as feedback
  5. re-check   the revised story is critiqued again; the report is stored with the story
"""
from __future__ import annotations

import copy
import hashlib
import logging
import random
import re
import time

from .. import db
from ..config import load_config
from ..world.locations import LOCATIONS
from . import director, llm
from . import critic, ideas
from .kits import KITS
from .scorer import score_story
from .stories import STORIES

log = logging.getLogger(__name__)

NUM_WORDS = {"one million": "1,000,000", "two million": "2,000,000", "five million": "5,000,000"}
DEFAULT_REFS = {"friend": "max", "girl": "lily", "officer": "officer", "teacher": "teacher", "bully": "bully",
                "doctor": "doctor", "mayor": "mayor", "sister": "sister", "grandpa": "grandpa", "mom": "mom",
                "dad": "dad", "scientist": "scientist", "stranger": "stranger", "rich": "rich"}
ROLE_OF = {"cashier": "cashier", "guard": "police", "inmate": "prisoner", "robber": "stranger"}


class StoryError(RuntimeError):
    pass


def _fill(obj, slots):
    if isinstance(obj, str):
        for k, v in slots.items():
            obj = obj.replace("{" + k + "}", v)
        return obj
    if isinstance(obj, list):
        return [_fill(x, slots) for x in obj]
    if isinstance(obj, dict):
        return {k: _fill(v, slots) for k, v in obj.items()}
    return obj


def build_from_kit(kit: dict, hook_i: int, branch: dict, seed: int) -> dict:
    r = random.Random(seed)
    slots = {k: r.choice(v) for k, v in kit.get("slots", {}).items()}
    if "amount" in slots:
        slots["amount_num"] = NUM_WORDS.get(slots["amount"], slots["amount"])
    beats = copy.deepcopy(kit["hooks"][hook_i] + kit["rule"] + branch["beats"])
    beats = _fill(beats, slots)
    for b in beats:
        b["hl"] = [h for h in b.get("hl", []) if h]
    return {
        "id": hashlib.sha1(f"{kit['id']}|{branch['id']}|{hook_i}|{seed}|{time.time()}".encode()).hexdigest()[:12],
        "kit": kit["id"], "branch": branch["id"], "hook": hook_i, "source": "builtin", "theme": kit["theme"],
        "title": kit["title"], "seed": seed, "cast": copy.deepcopy(kit["cast"]), "beats": beats,
    }


def build_from_story(st: dict, hook_i: int, keep_opt: bool, seed: int) -> dict:
    beats = copy.deepcopy(st["hooks"][hook_i] + st["beats"])
    if not keep_opt:
        beats = [b for b in beats if not b.get("opt")]
    for b in beats:
        b["hl"] = [h for h in b.get("hl", []) if h]
    return {
        "id": hashlib.sha1(f"{st['id']}|{hook_i}|{keep_opt}|{seed}|{time.time()}".encode()).hexdigest()[:12],
        "kit": st["id"], "branch": "v2", "hook": hook_i, "variant": f"hook{hook_i + 1}{'' if keep_opt else '-tight'}",
        "source": "builtin", "theme": st["theme"], "title": st["title"], "seed": seed, "logline": st["logline"],
        "goal": st["goal"], "rule": st["rule"], "cast": copy.deepcopy(st["cast"]), "beats": beats,
    }


def _develop(st, rng):
    """All drafts (hook variants x with/without optional beats) of one developed story."""
    out = []
    for hi in range(len(st["hooks"])):
        for keep in (True, False):
            if not keep and not any(b.get("opt") for b in st["beats"]):
                continue
            out.append(build_from_story(st, hi, keep, rng.randrange(1 << 30)))
    return out


def _story_drafts(idea, theme, used, rng):
    used_ids = {u["kit"] for u in used}
    pool = [s for s in STORIES if s["id"] not in used_ids]
    # Story-Engine V4: the fallback never returns a standard plot or a story that works without its rule
    pool = [s for s in pool if ideas.v4_story_ok(s)]
    if theme:
        pool = [s for s in pool if theme.lower() in s["theme"].lower()] or pool
    if idea:
        words = set(re.findall(r"[a-z]+", idea.lower())) - {"the", "a", "in", "this", "town", "and", "of", "i"}

        def rel(s):
            blob = (s["title"] + " " + s["theme"] + " " + s["logline"]).lower()
            return sum(1 for w in words if w in blob)
        best = max((rel(s) for s in pool), default=0)
        if best > 0:
            pool = [s for s in pool if rel(s) >= max(1, best - 1)]
    out = []
    for s in pool:
        for hi in range(len(s["hooks"])):
            for keep in (True, False):
                if not keep and not any(b.get("opt") for b in s["beats"]):
                    continue
                out.append(build_from_story(s, hi, keep, rng.randrange(1 << 30)))
    return out


def select_and_revise(candidates: list[dict], used: list[dict], log_fn=None) -> dict:
    """Critique every draft, pick the best, revise it, critique again."""
    for c in candidates:
        _normalize_cast(c)
        c["score"] = score_story(c, used)
        c["critique"] = critic.critique(c, used)
    ranked = sorted(candidates, key=lambda c: (c["critique"]["passed"], c["critique"]["total"]), reverse=True)
    best = ranked[0]
    revised, changes, final = critic.revise(best, best["critique"], used)
    revised["critique"] = final
    revised["revision"] = changes
    revised["drafts"] = [{"title": c["title"], "variant": c.get("variant") or c.get("source"),
                          "total": c["critique"]["total"], "passed": c["critique"]["passed"],
                          "est_seconds": c["critique"]["est_seconds"]} for c in ranked[:12]]
    revised["score"] = score_story(revised, used)
    revised["score"]["critic"] = final["total"]
    if log_fn:
        log_fn(f"{len(candidates)} drafts; best '{revised['title']}' ({revised.get('variant')}) "
               f"critic {final['total']} passed={final['passed']}; {len(changes)} revisions")
    return revised


def _normalize_cast(story: dict):
    ids = []
    for b in story["beats"]:
        for c in b.get("cast", []):
            cid = c.split("@")[0]
            if cid not in ids:
                ids.append(cid)
        for a in re.findall(r"(\w+):", b.get("act", "")):
            if a not in ids:
                ids.append(a)
    known = {c["id"]: c for c in story.get("cast", [])}
    cast = []
    for cid in ["me"] + [i for i in ids if i != "me"]:
        if cid in known:
            cast.append(known[cid])
        elif cid in DEFAULT_REFS:
            cast.append({"id": cid, "ref": DEFAULT_REFS[cid]})
        else:
            cast.append({"id": cid, "role": ROLE_OF.get(cid)})
    story["cast"] = cast


def _builtin_candidates(idea: str | None, theme: str | None, used: list[dict], rng: random.Random):
    used_paths = {(u["kit"], u["branch"]) for u in used}
    kits = KITS
    if theme:
        kits = [k for k in KITS if theme.lower() in k["theme"].lower()] or KITS
    if idea:
        words = set(re.findall(r"[a-z]+", idea.lower())) - {"the", "a", "in", "this", "town", "and", "of", "i"}

        def rel(k):
            blob = (k["title"] + " " + k["theme"] + " " + " ".join(
                b["text"] for b in k["hooks"][0] + k["rule"])).lower()
            return sum(1 for w in words if w in blob)
        scored = sorted(kits, key=rel, reverse=True)
        if scored and rel(scored[0]) > 0:
            kits = [k for k in scored if rel(k) >= max(1, rel(scored[0]) - 1)]
    out = []
    for k in kits:
        for br in k["branches"]:
            if (k["id"], br["id"]) in used_paths:
                continue
            for hi in range(len(k["hooks"])):
                out.append(build_from_kit(k, hi, br, rng.randrange(1 << 30)))
    return out


def story_from_script(text: str, title: str | None = None) -> dict:
    """A user-written script (one sentence per line or a paragraph)."""
    lines = [l.strip() for l in re.split(r"\n+|(?<=[.!?])\s+(?=[A-Z\"])", text.strip()) if l.strip()]
    if not lines:
        raise StoryError("The script is empty.")
    if not lines[0].lower().startswith("in this town"):
        lines[0] = "In this town, " + lines[0][0].lower() + lines[0][1:]
    beats = [{"text": l} for l in lines]
    beats, cast = director.direct(beats)
    return {"id": hashlib.sha1((text + str(time.time())).encode()).hexdigest()[:12], "kit": None,
            "branch": None, "source": "custom", "theme": "custom", "title": title or lines[0][:60],
            "seed": random.randrange(1 << 30), "cast": cast, "beats": beats}


def _llm_story(raw, theme, rng):
    beats, cast = director.direct(raw["beats"])
    return {"id": hashlib.sha1(repr(raw).encode()).hexdigest()[:12], "kit": None, "branch": None,
            "source": "ollama", "theme": theme, "title": raw["title"], "seed": rng.randrange(1 << 30),
            "cast": cast, "beats": beats, "goal": raw.get("goal"), "rule": raw.get("rule")}


def _feedback(rep):
    lines = [f"- {k}: {v}/100" for k, v in rep["scores"].items() if v < critic.MIN[k]]
    lines += [f"- {i}" for i in rep["issues"][:10]]
    lines += [f"- beat {r['i'] + 1} \"{r['text']}\": {', '.join(map(str, r['issues']))}"
              for r in rep["beats"] if not r["ok"]][:10]
    return "\n".join(lines)


def generate_story(idea: str | None = None, theme: str | None = None, seed: int | None = None,
                   script: str | None = None, allow_reuse: bool = False) -> dict:
    cfg = load_config()["story"]
    rng = random.Random(seed if seed is not None else time.time_ns())
    used = db.used_stories()
    if script:
        story = story_from_script(script)
        _normalize_cast(story)
        story["score"] = score_story(story, used)
        story["critique"] = critic.critique(story, used)
        story["score"]["critic"] = story["critique"]["total"]
        db.save_story(story)
        return story

    candidates = []
    backend = cfg.get("backend", "auto")
    if backend in ("auto", "ollama") and llm.available(cfg["ollama_url"]):
        avoid = [u["text"][:80] for u in used[-25:]]
        for _ in range(3):
            th = theme or rng.choice(llm.THEMES)
            raw = llm.generate(cfg["ollama_url"], cfg["ollama_model"], th, idea or "", avoid, list(LOCATIONS))
            if raw:
                cand = _llm_story(raw, th, rng)
                rep = critic.critique(cand, used)
                if not rep["passed"]:
                    # one rewrite round with the critic's findings as feedback
                    fixed = llm.revise(cfg["ollama_url"], cfg["ollama_model"], raw, _feedback(rep), list(LOCATIONS))
                    if fixed:
                        cand = _llm_story(fixed, th, rng)
                candidates.append(cand)
    elif backend == "ollama":
        raise StoryError("Ollama backend selected but no Ollama server is running.")

    ideation = None
    u = [] if allow_reuse else used
    try:
        stories = [st for st in STORIES if not theme or theme.lower() in st["theme"].lower()] or STORIES
        res = ideas.ideate(stories, u, idea=idea,
                           develop=lambda st: _develop(st, rng),
                           critic_fn=lambda d: (_normalize_cast(d), critic.critique(d, u))[1])
        ideation = res["report"]
        pool = res["finalists"][0]["drafts"] if res["finalists"] else []
        log.info("ideation: %d ideas, %d rejected, top3 %s -> %s", ideation["ideas_considered"],
                 sum(1 for i in ideation["ideas"] if i["rejected"]), [t["id"] for t in ideation["top3"]],
                 ideation.get("chosen"))
    except Exception:
        log.exception("ideation failed; falling back to all unused stories")
        pool = []
    if not pool:
        pool = _story_drafts(idea, theme, u, rng)
    if cfg.get("legacy_kits", False):
        legacy = _builtin_candidates(idea, theme, [] if allow_reuse else used, rng)
        rng.shuffle(legacy)
        pool += legacy[: cfg.get("candidates", 24)]
    candidates += pool
    if not candidates:
        raise StoryError("All V4 stories have been used (standard plots are filtered out). Run /town to "
                         "develop new stories, start Ollama (local LLM), or type your own story script.")
    best = select_and_revise(candidates, [] if allow_reuse else used, log.info)
    if ideation:
        best["ideation"] = ideation
    if not best["critique"]["passed"]:
        log.warning("best story did not pass every QA check: %s", best["critique"]["failed_criteria"])
    db.save_story(best)
    return best
