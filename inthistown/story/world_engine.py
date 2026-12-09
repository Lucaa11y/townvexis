"""In This World - creative engine (masterplan V2.0, sections 7-11).

In This World is NOT "a town rule applied to the whole earth" and NOT a what-if explainer.  A world
story starts from a complete surreal world with its own internal logic (world dossier), shows how
civilisation adapted, then tells one clear story with an event, a surprising development, escalation
and a real resolution.

This module is the code half of `/world` (`.claude/skills/world/SKILL.md`):
* `WORLD_PATTERNS`   17 narrative patterns (vary them between productions)
* `WORLD_QUESTIONS`  the 10 world-building questions every concept must answer (`world_dossier`)
* `WORLD_WEIGHTS`    11 scoring criteria (originality ... retention potential), editorial 0-10 values
* `world_generic_hits` anti-generic filter for world stories (ordinary war, plain explainer, random
                     facts, meaningless cliffhanger, interchangeable villain ...)
* `world_story_gates` hard gates for a developed story (dossier, exchangeability, structure, retention
                     plan, length) - used by `check-world` before anything is rendered
* `pick_top`         20+ concepts -> drop boring/generic -> top 5 worlds -> top 3 stories -> best

Humour, surprise and world-building quality are judged by Claude/the user (editorial values on the
concept); the code measures what it can (coverage of the dossier, rule dependence, structure, timing)
and never invents numbers.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import ideas as town

WORLD_PATTERNS = {
    "W1": "Surreal Civilization", "W2": "Apocalyptic Survival", "W3": "Alternative Reality",
    "W4": "Extreme World Rules", "W5": "Zombie Civilization", "W6": "Fictional War",
    "W7": "Infinite Escalation", "W8": "Civilization vs. Nature", "W9": "Civilization vs. Monsters",
    "W10": "Civilization vs. Time", "W11": "Gaming World", "W12": "Dark Comedy",
    "W13": "Unexpected Discovery", "W14": "Absurd Social Evolution", "W15": "Planetary Transformation",
    "W16": "Emotional Story", "W17": "Surreal Mystery",
}

# section 7: answer these before any plot is written (dossier keys)
WORLD_QUESTIONS = {
    "mechanics": "How does this world work?",
    "people": "How do people live?",
    "cities": "What do their cities look like?",
    "society": "Which social changes appeared?",
    "technology": "Which technologies were developed?",
    "everyday": "How does everyday life work?",
    "dangers": "Which dangers exist?",
    "solutions": "Which unusual solutions did people find?",
    "absurd": "Which absurd consequences follow?",
    "imbalance": "What happens when the balance changes?",
}
MIN_DOSSIER = 9                   # at least 9 of the 10 questions answered concretely

# section 10: evaluation criteria (weights sum to 1.0)
WORLD_WEIGHTS = {"originality": 0.13, "surreality": 0.10, "worldbuilding": 0.12, "hook": 0.11,
                 "visual": 0.11, "tension": 0.08, "humor": 0.07, "surprise": 0.08, "escalation": 0.07,
                 "ending": 0.07, "retention": 0.06}

WORLD_GENERIC = {
    "ordinary war": r"\b(soldiers? (fight|fought|attack)|the war (began|started)|two armies fought)\b(?!.*(respawn|burger|lag|level|update))",
    "plain explainer": r"\b(scientists (say|believe|think)|would happen if|let'?s find out|here'?s what)\b",
    "interchangeable villain": r"\b(evil (king|emperor|scientist|mayor|overlord)|dark lord|villain)\b",
    "saving the world": r"\b(saved the (world|planet|humanity)|saves the world)\b",
    "meaningless cliffhanger": r"\b(to be continued|part 2|what happens next|find out next time)\b",
    "dream ending": r"\b(it was all a dream|woke up and it was)\b",
}
WORLD_GENERIC_LIMIT = 1           # one marker is already one too many for a world story

# section 11: the order of a world story (beat "phase" values)
STRUCTURE = ["hook", "demo", "consequence", "event", "twist", "escalation", "resolution"]
REQUIRED_PHASES = {"hook", "event", "twist", "resolution"}

# sections 12-15: retention targets (both formats) - window (s) by which each moment must have happened
RETENTION_TARGETS = {"hook": 2.0, "first_consequence": 8.0, "development": 14.0, "big_moment": 19.5,
                     "new_question": 23.5, "resolution": 60.0}
# V6 (Luca 2026-12-09): In This Town runs 35-45 s (max 50 s); the extra time goes into more
# consequences, so the windows stretch - and the big surprise must land between 15 and 25 s.
RETENTION_TARGETS_TOWN = {"hook": 3.0, "first_consequence": 8.0, "development": 13.0, "big_moment": 25.0,
                          "new_question": 37.0, "resolution": 50.0}
RETENTION_EARLIEST = {"town": {"big_moment": 15.0}}
MAX_GAP_TOWN = 8.0               # never more than 8 s between two planned retention moments (town)


def retention_targets(fmt: str = "world") -> dict:
    return RETENTION_TARGETS_TOWN if fmt == "town" else RETENTION_TARGETS
IDEAL_SECONDS = (25.0, 32.0)
MAX_SECONDS = 60.0               # Luca 2026-12-09: In This World may run up to 60 s (ideal unchanged)
WORDS_PER_SECOND = 3.75           # Rapid-Fire voice (K4, 226 WPM measured on the PC), planning before TTS only


def dossier_coverage(story: dict) -> int:
    d = story.get("world_dossier") or {}
    return sum(1 for k in WORLD_QUESTIONS if len(str(d.get(k, "")).split()) >= 4)


def world_generic_hits(story: dict) -> list[str]:
    txt = " ".join([story.get("rule", ""), story.get("logline", "")] +
                   [b.get("text", "") for b in story.get("beats", [])]).lower()
    hits = [k for k, rx in WORLD_GENERIC.items() if re.search(rx, txt)]
    if story.get("generic_ok"):
        return []
    return hits


def est_seconds(story: dict) -> float:
    n = sum(len(b["text"].split()) for b in story.get("beats", []))
    return round(n / WORDS_PER_SECOND + 0.18 * len(story.get("beats", [])), 1)


def retention_check(story: dict, words: list[dict] | None = None, fmt: str | None = None) -> dict:
    """Retention plan (story['retention']) against the targets.  Before TTS the planned times are used,
    after TTS the moments are re-timed from the real word times (`at_word`).  fmt: town | world
    (default: the story's "format", else world)."""
    plan = story.get("retention") or []
    fmt = fmt or story.get("format", "world")
    targets = retention_targets(fmt)
    earliest = RETENTION_EARLIEST.get(fmt, {})
    out, ok = [], True
    for m in plan:
        t = m.get("t")
        if words and m.get("at_word"):
            key = re.sub(r"[^a-z0-9]", "", m["at_word"].lower())
            hit = [w for w in words if re.sub(r"[^a-z0-9]", "", w["text"].lower()) == key]
            if hit:
                t = hit[0]["start"]
        lim = targets.get(m.get("kind"))
        lo = earliest.get(m.get("kind"))
        good = t is not None and (lim is None or t <= lim) and (lo is None or t >= lo)
        ok &= good
        out.append({**m, "t": None if t is None else round(float(t), 2), "limit": lim, "earliest": lo, "ok": good})
    kinds = {m.get("kind") for m in plan}
    missing = [k for k in ("hook", "big_moment", "resolution") if k not in kinds]
    gap = None
    if fmt == "town":
        ts = sorted(m["t"] for m in out if m["t"] is not None)
        gap = round(max([b - a for a, b in zip(ts, ts[1:])] or [0.0]), 2)
        ok &= gap <= MAX_GAP_TOWN
    return {"ok": ok and not missing, "moments": out, "missing": missing, "max_gap_s": gap, "format": fmt}


def world_story_gates(story: dict, used: list[dict] | None = None, words: list[dict] | None = None) -> dict:
    """Hard gates of a developed In-This-World story.  Returns {passed, problems, metrics}."""
    probs = []
    cov = dossier_coverage(story)
    if cov < MIN_DOSSIER:
        probs.append(f"world dossier: only {cov}/{len(WORLD_QUESTIONS)} world questions answered")
    if story.get("pattern") not in WORLD_PATTERNS:
        probs.append(f"pattern '{story.get('pattern')}' is not a world pattern (W1-W17)")
    gen = world_generic_hits(story)
    if len(gen) >= WORLD_GENERIC_LIMIT:
        probs.append("generic: " + ", ".join(gen))
    sw = town.swap_share(story, story.get("rule", "") + " " + " ".join(story.get("rule_words", [])))
    if sw is not None and sw < town.MIN_SWAP_SHARE:
        probs.append(f"exchangeability: only {int(sw * 100)} % of the beats need the world rule")
    if not story.get("swap_test"):
        probs.append("exchangeability test not documented ('swap_test')")
    phases = {b.get("phase") for b in story.get("beats", [])}
    miss = REQUIRED_PHASES - phases
    if miss:
        probs.append("structure: missing phases " + ", ".join(sorted(miss)))
    for i, b in enumerate(story.get("beats", [])):
        if len(b["text"].split()) < 3 and not b.get("deliberate_short"):
            probs.append(f"beat {i + 1} has no new information (too short)")
    sec = est_seconds(story)
    if sec > MAX_SECONDS - 1:
        probs.append(f"too long: ~{sec} s planned (max {MAX_SECONDS})")
    rc = retention_check(story, words)
    if not rc["ok"]:
        bad = [f"{m['kind']} at {m['t']} s (limit {m['limit']})" for m in rc["moments"] if not m["ok"]]
        probs.append("retention plan: " + ", ".join(bad + [f"missing {k}" for k in rc["missing"]]))
    if used:
        for u in used:
            if u.get("id") != story.get("id") and town._overlap(u.get("rule", "") or "", story.get("rule", "")) > 0.6:
                probs.append(f"repeats used story '{u.get('id')}'")
    ending = " ".join(b["text"] for b in story.get("beats", [])[-2:]).lower()
    if re.search(town.BANNED_ENDINGS, ending):
        probs.append("banned ending")
    return {"passed": not probs, "problems": probs,
            "metrics": {"dossier": cov, "swap_share": sw, "generic": gen, "est_seconds": sec,
                        "retention": rc, "pattern": WORLD_PATTERNS.get(story.get("pattern"), "?")}}


def concept_score(c: dict) -> float:
    """Weighted 0-10 score of a world concept from its editorial criterion values (c['scores'])."""
    s = c.get("scores", {})
    return round(sum(WORLD_WEIGHTS[k] * float(s.get(k, 0)) for k in WORLD_WEIGHTS), 2)


def pick_top(concepts: list[dict], used: list[dict], last_pattern: str | None = None) -> dict:
    """Section 10 selection: drop boring/generic/repeated concepts, top 5 worlds, top 3, best.
    Concepts: {id, rule, pattern, consequences[...], scores{...}, plots[...]}."""
    rows, rejected = [], []
    used_rules = [u.get("rule", "") or "" for u in used]
    for c in concepts:
        sc = concept_score(c)
        why = None
        if len(c.get("consequences", [])) < 5:
            why = "too few creative consequences"
        elif any(town._overlap(c["rule"], r) > 0.6 for r in used_rules):
            why = "already used"
        elif world_generic_hits({"rule": c["rule"], "logline": c.get("premise", "")}):
            why = "generic"
        elif min(c.get("scores", {}).get(k, 0) for k in ("originality", "surreality", "hook")) < 5:
            why = "boring (originality/surreality/hook < 5)"
        (rejected if why else rows).append({**c, "score": sc, "rejected": why})
    rows.sort(key=lambda c: -c["score"])
    top5 = rows[:5]
    top3 = sorted(top5, key=lambda c: -(c["score"] - (0.4 if c.get("pattern") == last_pattern else 0)))[:3]
    return {"considered": len(concepts), "rejected": rejected, "top5": [c["id"] for c in top5],
            "top3": [c["id"] for c in top3], "chosen": top3[0]["id"] if top3 else None, "ranked": rows}


def load_concepts(path: str | Path) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8"))
