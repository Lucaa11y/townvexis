"""Multi-stage story QA: score drafts on 12 criteria, question every beat, revise.

    critique(story, used)  -> report  (scores 0-100 per criterion, per-beat answers, issues, passed)
    revise(story, report)  -> (story, changes)  automatic fixes, then critique again

The criteria are measured from the narration text, the stage directions and the causal
annotations of each beat (see stories.py).  Each per-beat question is answered from data,
not assumed:

  why          what causes this beat?                   -> b["why"] (or the beat is the hook)
  link         how does it connect to the previous one? -> b["link"]; a location jump needs a travel cue
  matters      why does it matter to the hero?          -> b["stakes"]
  advances     how does it move the story?              -> b["adv"] in ADV and not a near-repeat
  clear        is it understandable?                    -> <= 16 words, short words, one idea
  animatable   can the engine show it?                  -> known location / marks / actions / effects

A story passes when every criterion reaches its minimum and no beat fails a question.
Stories written by the local LLM or typed by the user have no annotations: they are
scored the same way, so missing causality shows up as failed questions (and the UI shows it).
"""
from __future__ import annotations

import copy
import re

from ..plan.anim import KNOWN_ACTIONS
from ..world.locations import LOCATIONS, get_location
from .scorer import score_story, similarity

# narration length model, fitted on 180 real Kokoro syntheses of the production voice
# (am_michael+am_puck, speed 1.15): mean abs. error 0.12 s per beat (tools: see docs/REVISION.md)
DUR_COEF = {"letters": 0.0464, "words": 0.0495, "sents": 0.5327, "commas": 0.1438, "const": -0.1395}
# V6 (Luca 2026-12-09): In This Town aims at 35-45 s, absolute maximum 50 s ([formats.town] in
# config/default.toml); the narration leaves room for the short video tail.
TARGET = (33.0, 45.0)  # seconds of narration
HARD_MAX = 49.0

PHASES = ("hook", "rule", "conflict", "action", "twist", "ending")
ADV = {"reveal", "escalate", "decision", "action", "consequence", "setup", "payoff"}
FX_TYPES = {"label", "aura", "portal", "hologram", "glow", "particles", "beam", "lightning"}
UI_TYPES = {"money", "countdown", "warning", "status", "rarity", "stamp", "meter"}
ENVS = {"alarm", "dark", "golden", "glitch", "flash", "freeze", "red"}
PHYSICAL = {"chase", "grab", "shove", "pull", "reach", "hide", "bang", "collapse", "run_to", "run_away", "run",
            "jump", "fall", "hug", "give", "pick_up", "startle", "walk_to"}
STRONG_PHYSICAL = {"chase", "grab", "shove", "pull", "bang", "run_to", "run_away", "run", "jump", "reach", "collapse",
                   "grow", "shrink", "bighead", "float", "teleport"}
EMOTIONS = {"afraid", "scared", "angry", "cry", "sad", "shocked", "surprised", "happy", "laugh", "smug",
            "determined", "confused", "think", "smile", "cheer", "collapse"}
TIME_WORDS = re.compile(r"\b(seconds?|minutes?|midnight|tonight|morning|left|four o'clock|by dinner|"
                        r"hours?|eleven|noon|three fifty)\b", re.I)
MIN = {"originality": 55, "clarity": 65, "logic": 75, "character": 60, "motivation": 70, "tension": 65,
       "action": 60, "emotion": 60, "hook": 65, "twist": 70, "feasibility": 85, "ending": 65}
WEIGHTS = {"originality": 0.07, "clarity": 0.08, "logic": 0.12, "character": 0.07, "motivation": 0.07,
           "tension": 0.10, "action": 0.10, "emotion": 0.07, "hook": 0.12, "twist": 0.10, "feasibility": 0.05,
           "ending": 0.05}
ROLE_WORDS = {"mom": r"\bmom|mother", "dad": r"\bdad|father", "friend": r"\bfriend|max\b", "max": r"\bfriend|max\b",
              "rich": r"\brich", "guard": r"\bguard|officers?|police", "officer": r"\bofficers?|police|guard",
              "grandpa": r"\bgrandpa|old man", "sister": r"\bsister", "doctor": r"\bdoctor", "teacher": r"\bteacher",
              "mayor": r"\bmayor|man in", "bully": r"\bbully", "girl": r"\bgirl|\bshe\b", "lily": r"\bgirl|lily|\bshe\b",
              "stranger": r"\bstranger|man\b", "scientist": r"\bscientist", "leo": r"\bleo\b"}


def _words(t):
    return re.findall(r"[A-Za-z0-9$%']+", t)


def parse_acts(act: str):
    out = []
    for part in (act or "").split(";"):
        part = part.strip()
        m = re.match(r"(\w+):(\w+)(?:\(([^)]*)\))?(?:>(\w+))?$", part)
        if part and not m:
            out.append({"who": None, "kind": None, "raw": part})
        elif m:
            out.append({"who": m.group(1), "kind": m.group(2), "arg": m.group(3), "target": m.group(4)})
    return out


def beat_seconds(text):
    c = DUR_COEF
    sents = len([x for x in re.split(r"(?<=[.!?])\s+", text) if x.strip()]) or 1
    return max(0.4, c["letters"] * len(re.findall(r"[A-Za-z0-9]", text)) + c["words"] * len(_words(text))
               + c["sents"] * sents + c["commas"] * text.count(",") + c["const"])


def estimate_timing(beats):
    t = 0.0
    out = []
    for b in beats:
        d = beat_seconds(b["text"])
        out.append((round(t, 2), round(t + d, 2)))
        t += d
    return out


def _hero_expr(b):
    emo = dict(re.findall(r"(\w+):(\w+)", b.get("emo", "")))
    if "me" in emo:
        return emo["me"]
    for a in parse_acts(b.get("act", "")):
        if a["who"] == "me" and a["kind"] in EMOTIONS:
            return a["kind"]
        if a["who"] == "me" and a["kind"] in ("chase", "run_to", "run_away", "bang", "shove", "grab"):
            return "determined" if a["kind"] != "run_away" else "scared"
    return None


# ------------------------------------------------------------------ per-beat questions
def beat_questions(story):
    beats = story["beats"]
    cast_ids = {c["id"] for c in story.get("cast", [])} | {"me"}
    rows = []
    loc = None
    for i, b in enumerate(beats):
        q = {}
        first = i == 0 or (b.get("phase") == "hook" and all(x.get("phase") == "hook" for x in beats[:i]))
        q["why"] = bool(b.get("why")) or first
        q["link"] = bool(b.get("link")) or first
        q["matters"] = bool(b.get("stakes")) or first
        prev = beats[i - 1]["text"] if i else ""
        q["advances"] = (b.get("adv") in ADV or first) and similarity(b["text"], prev) < 0.5
        nw = len(_words(b["text"]))
        long_w = sum(1 for w in _words(b["text"]) if len(w) > 11)
        q["clear"] = nw <= 16 and long_w == 0 and b["text"].count(",") <= 2
        issues = []
        # location continuity: a jump needs a cause
        bl = b.get("loc") or loc
        if loc and bl != loc and not (b.get("link") or re.search(
                r"\b(went|ran|led|followed|walked|came|into|to the|at|outside|back|through)\b", b["text"].lower())):
            issues.append("location jump without a cause")
            q["link"] = False
        loc = bl
        # animatable
        ok = True
        if bl not in LOCATIONS:
            issues.append(f"unknown location {bl}")
            ok = False
        else:
            marks = get_location(bl)["marks"]
            for c in b.get("cast", []) or []:
                cid, _, mk = c.partition("@")
                if cid not in cast_ids:
                    issues.append(f"cast {cid} not in story cast")
                    ok = False
                if mk and mk not in marks:
                    issues.append(f"unknown mark {mk} in {bl}")
                    ok = False
        acts = parse_acts(b.get("act", ""))
        if not acts:
            issues.append("no action for the animation")
            ok = False
        for a in acts:
            if a["kind"] is None:
                issues.append(f"unparsable action '{a['raw']}'")
                ok = False
            elif a["kind"] not in KNOWN_ACTIONS:
                issues.append(f"unknown action {a['kind']}")
                ok = False
            elif a["who"] not in cast_ids:
                issues.append(f"actor {a['who']} not in cast")
                ok = False
        for e in b.get("fx", []) or []:
            if e.get("type") not in FX_TYPES:
                issues.append(f"unknown effect {e.get('type')}")
                ok = False
        for u in b.get("ui", []) or []:
            if u.get("type") not in UI_TYPES:
                issues.append(f"unknown overlay {u.get('type')}")
                ok = False
        if b.get("env") and b["env"] not in ENVS:
            issues.append(f"unknown screen effect {b['env']}")
            ok = False
        q["animatable"] = ok
        for k, v in q.items():
            if not v and k != "animatable":
                issues.append({"why": "no cause given", "link": "no connection to the previous beat",
                               "matters": "no stakes for the hero", "advances": "does not move the story",
                               "clear": f"hard to follow ({nw} words)"}[k])
        rows.append({"i": i, "text": b["text"], "phase": b.get("phase"), "answers": q, "issues": issues,
                     "ok": all(q.values())})
    return rows


# ------------------------------------------------------------------ criteria
def critique(story, used=None):
    beats = story["beats"]
    texts = [b["text"] for b in beats]
    full = " ".join(texts)
    low = full.lower()
    timing = estimate_timing(beats)
    total_s = timing[-1][1] if timing else 0
    phases = [b.get("phase") for b in beats]
    rows = beat_questions(story)
    base = score_story(story, used or [])
    issues = []
    s = {}

    def first_t(p):
        return next((timing[i][0] for i, ph in enumerate(phases) if ph == p), None)

    # hook: first 3 seconds
    h = base["hook"]
    first_s = timing[0][1] if timing else 99
    if first_s > 3.6:
        h -= 15
        issues.append(f"hook sentence takes {first_s:.1f}s (should be <= 3.5 s)")
    if not texts or not texts[0].lower().startswith("in this town"):
        h -= 20
        issues.append("first sentence does not start with 'In this town'")
    s["hook"] = h

    # clarity: short sentences, rule stated early
    sents = [x for x in re.split(r"(?<=[.!?])\s+", full) if x.strip()]
    avg = len(_words(full)) / max(1, len(sents))
    c = 100 - max(0, avg - 9) * 6 - 10 * sum(1 for r in rows if not r["answers"]["clear"])
    rule_t = first_t("rule")
    if rule_t is not None and rule_t > 9:
        c -= 20
        issues.append(f"rule only explained at {rule_t:.1f}s")
    s["clarity"] = c

    # logic: causal chain, every payoff planted earlier, meaningful characters
    unlinked = sum(1 for r in rows if not (r["answers"]["why"] and r["answers"]["link"]))
    g = 100 - 12 * unlinked
    planted = set()
    pays_ok, pays_bad = 0, 0
    for b in beats:
        for p in filter(None, (b.get("pay") or "").split(",")):
            if p in planted:
                pays_ok += 1
            else:
                pays_bad += 1
                issues.append(f"payoff '{p}' was never set up before")
        for p in filter(None, (b.get("plant") or "").split(",")):
            planted.add(p)
    g -= 25 * pays_bad
    unpaid = planted - {p for b in beats for p in (b.get("pay") or "").split(",") if p}
    for p in unpaid:
        issues.append(f"setup '{p}' is never paid off")
        g -= 10
    for cmem in story.get("cast", []):
        cid = cmem["id"]
        if cid == "me":
            continue
        pat = ROLE_WORDS.get(cid) or ROLE_WORDS.get(cmem.get("ref", ""), r"\b" + re.escape(cid) + r"\b")
        acts = sum(1 for b in beats for a in parse_acts(b.get("act", "")) if a["who"] == cid)
        if not re.search(pat, low) and acts < 2:
            issues.append(f"character '{cid}' has no purpose (never mentioned, barely acts)")
            g -= 12
    s["logic"] = g

    # character development: the hero's emotional arc
    arc = [e for e in (_hero_expr(b) for b in beats) if e]
    distinct = len(set(arc))
    ch = 40 + 10 * min(distinct, 6)
    if arc and arc[0] == arc[-1]:
        ch -= 15
    if not any(b.get("adv") == "decision" for b in beats):
        ch -= 15
        issues.append("the hero never makes a decision")
    s["character"] = ch

    # motivation: an explicit goal and stakes in the conflict / action
    m = 50 + (25 if story.get("goal") else 0)
    m += 25 * min(1.0, sum(1 for b in beats if b.get("phase") in ("conflict", "action") and b.get("stakes"))
                  / max(1, sum(1 for p in phases if p in ("conflict", "action"))))
    s["motivation"] = m

    # tension: escalation, time pressure, danger
    esc = sum(1 for b in beats if b.get("adv") == "escalate")
    timep = bool(TIME_WORDS.search(full)) or any(u.get("type") in ("countdown", "warning") for b in beats
                                                  for u in b.get("ui", []) or [])
    t_ = 40 + 10 * min(esc, 3) + (20 if timep else 0) + min(20, base["tension"] / 5)
    if not timep:
        issues.append("no time pressure")
    s["tension"] = t_

    # action: physical, story-driven movement
    kinds = [a["kind"] for b in beats for a in parse_acts(b.get("act", ""))]
    strong = sum(1 for k in kinds if k in STRONG_PHYSICAL)
    n_action = phases.count("action")
    a_ = 30 + 8 * min(strong, 6) + 6 * min(n_action, 4)
    if n_action < 3:
        issues.append(f"only {n_action} action beats")
    s["action"] = a_

    # emotion: variety of on-screen emotions across the cast + emotional words
    emos = {a["kind"] for b in beats for a in parse_acts(b.get("act", "")) if a["kind"] in EMOTIONS}
    emos |= set(re.findall(r":(\w+)", " ".join(b.get("emo", "") for b in beats))) & EMOTIONS
    s["emotion"] = 40 + 9 * min(len(emos), 6) + (6 if re.search(r"\b(love|lied|forgot|mom|best friend|cry|alone)\b", low) else 0)

    # twist: in the right window, pays off a setup, not in the first half
    tt = first_t("twist")
    tw = 40
    if tt is not None:
        frac = tt / max(1, total_s)
        tw += 20 if 0.55 <= frac <= 0.9 else 5
        if not 20 <= tt <= 34:
            tw -= 15     # flexible retention window for the twist (a 33 s story twists around 22-28 s)
        twist_pays = sum(1 for b in beats if b.get("phase") in ("twist", "ending") and b.get("pay"))
        tw += 30 if twist_pays else 0
        if not twist_pays:
            issues.append("the twist does not pay off any earlier setup")
        tw += 10 if any(b.get("phase") == "twist" and b.get("sfx") in ("bass_hit", "boom", "sting") for b in beats) else 0
    else:
        issues.append("no twist")
    s["twist"] = tw

    # visual feasibility
    bad = sum(1 for r in rows if not r["answers"]["animatable"])
    s["feasibility"] = 100 - 20 * bad

    # ending: closes with a consequence, short last line, within the time limit
    e = 50
    if phases and phases[-1] == "ending":
        e += 15
    if beats and beats[-1].get("adv") in ("consequence", "decision", "payoff"):
        e += 15
    if beats and len(_words(texts[-1])) <= 12:
        e += 10
    if total_s <= TARGET[1]:
        e += 10
    s["ending"] = e

    # originality
    s["originality"] = base["originality"]

    # first-person narration (binding default for In This Town since 2026-12-10)
    if story.get("narration") == "first_person":
        fp = sum(1 for t in texts if set(w.lower().strip(".,!?'") for w in t.split()) & {"i", "me", "my", "i'm", "mine"})
        if not story.get("protagonist"):
            issues.append("first-person story without a protagonist (name, age, trait)")
        if fp < max(3, len(texts) // 3):
            issues.append(f"first-person narration too weak: only {fp} sentences with I/me/my")

    # timing windows of the retention structure (flexible, but the hard limit is binding)
    if total_s > HARD_MAX:
        issues.append(f"too long: ~{total_s:.1f}s of narration")
    win = {"conflict": (3, 18), "action": (9, 30), "twist": (15, 44)}
    for p, (lo, hi) in win.items():
        tp = first_t(p)
        if tp is None:
            issues.append(f"missing phase '{p}'")
        elif not lo <= tp <= hi:
            issues.append(f"{p} starts at {tp:.1f}s (window {lo}-{hi}s)")

    s = {k: round(max(0.0, min(100.0, v)), 1) for k, v in s.items()}
    total = round(sum(s[k] * WEIGHTS[k] for k in WEIGHTS), 1)
    failed = [k for k in MIN if s[k] < MIN[k]]
    beat_fail = [r for r in rows if not r["ok"]]
    passed = not failed and not beat_fail and total_s <= HARD_MAX
    return {"scores": s, "total": total, "failed_criteria": failed, "beats": rows,
            "beat_failures": len(beat_fail), "issues": issues, "est_seconds": round(total_s, 1),
            "passed": passed, "hero_arc": arc}


# ------------------------------------------------------------------ revision
def revise(story, report, used=None, max_rounds=3):
    """Automatic, rule-based fixes.  Returns (story, changes, final_report)."""
    from . import director
    st = copy.deepcopy(story)
    changes = []
    for _ in range(max_rounds):
        rep = critique(st, used)
        did = False
        # 1. too long -> drop optional beats (latest optional first in action, then others)
        while rep["est_seconds"] > TARGET[1]:
            opts = [i for i, b in enumerate(st["beats"]) if b.get("opt")]
            if not opts:
                break
            i = opts[-1]
            changes.append(f"dropped optional beat to fit {TARGET[1]:.0f}s: \"{st['beats'][i]['text']}\"")
            del st["beats"][i]
            did = True
            rep = critique(st, used)
        # 2. beats the engine cannot animate -> let the auto-director restage them
        for r in rep["beats"]:
            if not r["answers"]["animatable"]:
                b = st["beats"][r["i"]]
                b.pop("act", None)
                kept = [c for c in b.get("cast", []) or [] if c.partition("@")[2] == "" or
                        c.partition("@")[2] in get_location(b.get("loc") or "city")["marks"]] if b.get("cast") else None
                if kept is not None:
                    b["cast"] = kept
                b["fx"] = [e for e in b.get("fx", []) or [] if e.get("type") in FX_TYPES]
                b["ui"] = [u for u in b.get("ui", []) or [] if u.get("type") in UI_TYPES]
                if b.get("env") not in ENVS:
                    b.pop("env", None)
                director.direct([b])
                changes.append(f"restaged beat {r['i']} ({'; '.join(map(str, r['issues']))})")
                did = True
        if not did:
            break
    final = critique(st, used)
    return st, changes, final
