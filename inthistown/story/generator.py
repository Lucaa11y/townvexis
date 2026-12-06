"""Story generation: candidates -> scoring -> de-duplication -> best story."""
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
from .kits import KITS
from .scorer import score_story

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


def generate_story(idea: str | None = None, theme: str | None = None, seed: int | None = None,
                   script: str | None = None, allow_reuse: bool = False) -> dict:
    cfg = load_config()["story"]
    rng = random.Random(seed if seed is not None else time.time_ns())
    used = db.used_stories()
    if script:
        story = story_from_script(script)
        _normalize_cast(story)
        story["score"] = score_story(story, used)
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
                beats, cast = director.direct(raw["beats"])
                candidates.append({"id": hashlib.sha1(repr(raw).encode()).hexdigest()[:12], "kit": None,
                                   "branch": None, "source": "ollama", "theme": th, "title": raw["title"],
                                   "seed": rng.randrange(1 << 30), "cast": cast, "beats": beats})
    elif backend == "ollama":
        raise StoryError("Ollama backend selected but no Ollama server is running.")

    pool = _builtin_candidates(idea, theme, [] if allow_reuse else used, rng)
    rng.shuffle(pool)
    candidates += pool[: cfg.get("candidates", 24)]
    if not candidates:
        raise StoryError("All built-in stories have been used. Start Ollama (local LLM) for unlimited new "
                         "stories, or type your own story script.")
    for c in candidates:
        _normalize_cast(c)
        c["score"] = score_story(c, [] if allow_reuse else used)
    candidates.sort(key=lambda c: -c["score"]["total"])
    best = candidates[0]
    ok = [c for c in candidates if c["score"]["total"] >= cfg["min_score"]
          and c["score"]["max_similarity"] <= cfg["max_similarity"]]
    if ok:
        best = ok[0]
    else:
        log.warning("no candidate reached min_score %.0f; using best %.1f", cfg["min_score"], best["score"]["total"])
    db.save_story(best)
    return best
