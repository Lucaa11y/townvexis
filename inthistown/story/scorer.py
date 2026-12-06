"""Story quality scoring.

Heuristic, transparent sub-scores (0-100).  They are estimates, not truth:
the UI shows them so a human can make the final call.

  hook          first 3 seconds: "In this town", short, shock/contrast words, numbers
  structure     hook -> rule -> conflict -> twist -> ending, twist in the last third
  pacing        total spoken length fits 28-38 s, short sentences
  clarity       sentence length, word length, no run-ons
  tension       stakes / conflict vocabulary, escalation, open loop at the end
  originality   distance to every story produced before (word 3-gram overlap)
  retention     weighted mix used for ranking
"""
from __future__ import annotations

import re

WPS = 3.2   # measured speaking rate of the narrator voice (words / second incl. pauses)

SHOCK = {"negative", "never", "illegal", "only", "worst", "locked", "opened", "nobody", "dead", "fake",
         "zero", "million", "everyone", "except", "secret", "forbidden", "common", "losing", "x", "allergic",
         "blank", "memories", "spoon", "freezes", "red"}
STAKES = {"jail", "prison", "die", "dead", "run", "ran", "lost", "missing", "forgot", "afraid", "scared",
          "betray", "betrayed", "locked", "fire", "behind", "waiting", "stolen", "sirens", "monster", "monsters",
          "fake", "secret", "proof", "trapped", "bunker", "nobody", "alone", "crying", "cried", "bleeding"}
TWIST_MARKERS = ("but", "turns out", "then", "instead", "actually", "wasn't", "isn't", "aren't", "don't mean",
                 "realized", "except", "the real", "it was me", "it showed")


def _words(t):
    return re.findall(r"[A-Za-z0-9$']+", t.lower())


def _ngrams(words, n=3):
    return {tuple(words[i:i + n]) for i in range(len(words) - n + 1)}


def similarity(a: str, b: str) -> float:
    A, B = _ngrams(_words(a)), _ngrams(_words(b))
    if not A or not B:
        return 0.0
    return len(A & B) / min(len(A), len(B))


def score_story(story: dict, previous: list[dict] | None = None) -> dict:
    beats = story["beats"]
    texts = [b["text"] for b in beats]
    full = " ".join(texts)
    words = _words(full)
    n_words = len(words)
    est_seconds = n_words / WPS + 0.12 * len(beats)
    sents = [s for s in re.split(r"(?<=[.!?])\s+", full) if s.strip()]

    # ---- hook
    first = texts[0]
    hook_words = _words(" ".join(texts[:2]))
    h = 40.0
    if first.lower().startswith("in this town"):
        h += 15
    fw = len(_words(first))
    h += 15 if fw <= 14 else 8 if fw <= 18 else 0
    h += min(20, 7 * sum(1 for w in hook_words if w in SHOCK))
    if re.search(r"\d|million|thousand|hundred", " ".join(texts[:2]).lower()):
        h += 5
    if re.search(r"\b(but|mine|me|today|tonight|i )\b", texts[1].lower() if len(texts) > 1 else ""):
        h += 10
    hook = min(100, h)

    # ---- structure
    phases = [b.get("phase") for b in beats]
    s = 40.0
    for p in ("hook", "rule", "conflict", "twist", "ending"):
        if p in phases:
            s += 10
    if "twist" in phases:
        first_twist = phases.index("twist") / max(1, len(phases) - 1)
        s += 10 if 0.45 <= first_twist <= 0.8 else 0
    if phases and phases[-1] == "ending":
        s += 0
    structure = min(100, s)

    # ---- pacing
    if 29 <= est_seconds <= 37:
        pacing = 100
    elif 26 <= est_seconds <= 39:
        pacing = 75
    else:
        pacing = max(0, 75 - 12 * min(abs(est_seconds - 26), abs(est_seconds - 39)))
    long_beats = sum(1 for t in texts if len(_words(t)) > 18)
    pacing = max(0, pacing - 8 * long_beats)

    # ---- clarity
    avg_sent = n_words / max(1, len(sents))
    long_words = sum(1 for w in words if len(w) > 10) / max(1, n_words)
    clarity = max(0, min(100, 115 - 3.0 * max(0, avg_sent - 9) - 300 * long_words))

    # ---- tension
    st = sum(1 for w in words if w in STAKES)
    tw = sum(1 for t in texts if any(m in t.lower() for m in TWIST_MARKERS))
    last = texts[-1].lower()
    open_loop = any(k in last for k in ("behind", "waiting", "towards", "still", "who", "?", "next", "just",
                                         "know", "noticed", "me", "run", "too", "bleeding"))
    tension = min(100, 35 + 5 * st + 6 * min(tw, 4) + (15 if open_loop else 0))

    # ---- originality
    sims = [similarity(full, p["text"]) for p in (previous or []) if p.get("text")]
    max_sim = max(sims) if sims else 0.0
    same_path = any(p.get("kit") == story.get("kit") and p.get("branch") == story.get("branch")
                    and story.get("kit") for p in (previous or []))
    originality = max(0, 100 - 140 * max_sim - (60 if same_path else 0))

    retention = 0.30 * hook + 0.20 * tension + 0.15 * structure + 0.15 * pacing + 0.10 * clarity + 0.10 * originality
    return {
        "hook": round(hook, 1), "structure": round(structure, 1), "pacing": round(pacing, 1),
        "clarity": round(clarity, 1), "tension": round(tension, 1), "originality": round(originality, 1),
        "total": round(retention, 1), "words": n_words, "est_seconds": round(est_seconds, 1),
        "max_similarity": round(max_sim, 3),
    }
