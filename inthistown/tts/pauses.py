"""Adaptive micro-pauses (Speech Update V6, Luca 2026-12-09).

The rapid profile used to squeeze EVERY pause to 0.07-0.11 s, so clauses and sentences ran into each
other ("keine erkennbare Trennung").  Now every word boundary gets a pause that depends on what the
boundary means.  The value is the WHOLE audible pause (what the engine produced counts): a pause that is
already long enough is cut to the target, a too-short one is filled up to it, never both added.

| class              | where                                                      | default |
|--------------------|------------------------------------------------------------|---------|
| comma              | , ; -                                                      | 0.10 s  |
| comma_transition   | comma/colon followed by a linking word (and, so, but ...)  | 0.15 s  |
| sentence           | . ! ?                                                      | 0.17 s  |
| shift              | sentence end + next sentence opens a new thought (But ...) | 0.22 s  |
| reveal             | before a beat marked "reveal": true, or an ellipsis        | 0.28 s  |
| word               | any other gap: only shortened when > min_pause             | 0.07 s  |

Scene changes (beat borders) add nothing: a beat border is classified by its punctuation only.

Measurement: the quiet stretch between two words (RMS frames below the take's own silence threshold,
see rapid.find_pauses).  Claude cannot hear: the numbers say how long the pauses are, not whether the
narration sounds natural - that judgement is Luca's (VOICE_PROFILE.md)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np

from . import rapid as R

DEFAULT_TARGETS = {"comma": 0.10, "comma_transition": 0.15, "sentence": 0.17, "shift": 0.22, "reveal": 0.28}
PAUSE_HARD_MAX = 0.30          # Luca: "maximal ungefähr 300 Millisekunden"

# a comma followed by one of these starts a new piece of content ("..., so kids earn points")
TRANSITION = {"and", "so", "but", "then", "because", "until", "while", "when", "which", "instead", "including",
              "or", "now", "suddenly", "where", "who", "except", "unless", "although", "before", "after"}
# a sentence opening with one of these turns the story ("But the boy wanted ...")
SHIFT = {"but", "so", "then", "when", "now", "suddenly", "instead", "until", "meanwhile", "within", "finally",
         "except", "unfortunately", "however", "luckily", "only"}


def _bare(w: str) -> str:
    return re.sub(r"[^a-z0-9']", "", w.lower())


def classify(words: list[str], reveal_before: set[int] | None = None) -> list[str | None]:
    """Class of the boundary after every word (len(words) - 1 entries).

    words: display words incl. punctuation ("parents,", "town.").  reveal_before: indices of words
    that start a reveal/punchline (the boundary BEFORE them gets the reveal pause)."""
    reveal_before = reveal_before or set()
    out: list[str | None] = []
    for i in range(len(words) - 1):
        w, nxt = words[i].rstrip("\"'”’)"), _bare(words[i + 1])
        if i + 1 in reveal_before or w.endswith("…") or w.endswith("..."):
            out.append("reveal")
        elif re.search(r"[.!?]$", w):
            out.append("shift" if nxt in SHIFT else "sentence")
        elif w.endswith(":"):
            out.append("comma_transition")
        elif re.search(r"[,;—–-]$", w):
            out.append("comma_transition" if nxt in TRANSITION else "comma")
        else:
            out.append(None)
    return out


def reveal_starts(beats: list[dict]) -> set[int]:
    """Word indices that open a beat with "reveal": true (the beat's first word)."""
    out, n = set(), 0
    for b in beats:
        k = len([w for w in b["text"].split() if re.search(r"[A-Za-z0-9]", w)])
        if b.get("reveal") and n > 0:
            out.add(n)
        n += k
    return out


@dataclass
class PauseReport:
    boundaries: list = field(default_factory=list)   # dicts: i, after, cls, before_s, target_s, after_s
    edits: list = field(default_factory=list)        # ("cut", t0, t1) | ("ins", t, seconds) in input time

    def remap(self, t: float) -> float:
        d = 0.0
        for e in self.edits:
            if e[0] == "cut":
                a, b = e[1], e[2]
                if t >= b:
                    d -= b - a
                elif t > a:
                    d -= t - a
            elif t >= e[1]:
                d += e[2]
        return t + d

    def summary(self) -> dict:
        b = [x for x in self.boundaries if x["cls"]]
        dev = [abs(x["after_s"] - x["target_s"]) for x in b if x.get("after_s") is not None]
        by = {}
        for x in b:
            by.setdefault(x["cls"], []).append(x["after_s"])
        return {"punctuated": len(b), "within_40ms": sum(1 for d in dev if d <= 0.04),
                "max_dev_s": round(max(dev or [0.0]), 3),
                "median_by_class": {k: round(float(np.median([v for v in vs if v is not None] or [0])), 3)
                                    for k, vs in by.items()},
                "shortened_word_gaps": sum(1 for x in self.boundaries if not x["cls"] and x.get("changed"))}


def _quiet_runs(a, sr, th):
    return R.find_pauses(a, sr, 0.02, th)


def _boundary_run(runs, w0s, w0e, w1s, w1e, extra=0.0):
    """The quiet stretch that belongs to the boundary between word 0 (w0s..w0e) and word 1 (w1s..w1e).

    Preferred: the longest run touching the core [w0e - 0.04, w1s + 0.04 + extra] (Kokoro word times end
    where the punctuation token's pause starts).  Fallback: the run nearest to the boundary within
    0.1 s.  Runs inside a word (stop closures, e.g. the 'ct' in strictness) are never chosen when the
    real boundary has one.  The run is returned whole (only limited to the two words' outer edges),
    so a cut or fill sees the full audible pause."""
    lo_lim, hi_lim = w0s + 0.02, w1e - 0.02
    core_lo, core_hi = min(w0e, w1s) - 0.04, max(w0e, w1s) + 0.04 + extra
    best = None
    for s, e in runs:
        s2, e2 = max(s, lo_lim), min(e, hi_lim)
        if e2 <= s2:
            continue
        if e2 > core_lo and s2 < core_hi and (best is None or e2 - s2 > best[1] - best[0]):
            best = (s2, e2)
    if best is not None:
        return best
    mid = (w0e + w1s) / 2
    near = [(abs((max(s, lo_lim) + min(e, hi_lim)) / 2 - mid), (max(s, lo_lim), min(e, hi_lim))) for s, e in runs
            if min(e, hi_lim) > max(s, lo_lim)]
    near = [x for x in near if x[0] <= 0.1]
    return min(near)[1] if near else None


def shape(a: np.ndarray, sr: int, words: list, classes: list[str | None], targets: dict | None = None,
          phrase_gap: float = 0.07, min_pause: float = 0.12, guard: float = 0.025,
          xfade: float = 0.008) -> tuple[np.ndarray, PauseReport]:
    """Set the pause at every word boundary to its class target (cut or fill), shorten unpunctuated
    gaps longer than `min_pause` to `phrase_gap`.  words: objects with .start/.end/.text (seconds in
    `a`); they are NOT modified - use report.remap()."""
    tg = dict(DEFAULT_TARGETS)
    tg.update(targets or {})
    th = R.silence_threshold_db(a, sr)
    runs = _quiet_runs(a, sr, th)
    db = R._frames_db(a, sr)
    rep = PauseReport()
    dur = len(a) / sr
    for i in range(len(words) - 1):
        w, n = words[i], words[i + 1]
        cls = classes[i] if i < len(classes) else None
        run = _boundary_run(runs, w.start, w.end, n.start, n.end)
        lo = max(w.start + 0.02, min(w.end, n.start) - 0.04)
        hi = min(n.end - 0.02, max(n.start, w.end) + 0.04)
        before = (run[1] - run[0]) if run else 0.0
        entry = {"i": i, "after": w.text, "cls": cls, "before_s": round(before, 3)}
        if cls is None:
            if run and before > min_pause:
                target = phrase_gap
            else:
                rep.boundaries.append(entry)
                continue
        else:
            target = min(tg[cls], PAUSE_HARD_MAX)
        entry["target_s"] = round(target, 3)
        if run and before > target + 0.01:
            keep = max(target, 2 * guard)
            c0, c1 = run[0] + keep / 2, run[1] - keep / 2
            if c1 - c0 > 2 * xfade:
                rep.edits.append(("cut", c0 + xfade, c1))     # removed span = [c0 + xfade, c1)
                entry["changed"] = True
        elif before < target - 0.01:
            if run:
                t_ins = (run[0] + run[1]) / 2
            else:       # the engine ran the words together: insert at the quietest frame in between
                f0 = max(0, int(lo / R.FRAME))
                f1 = min(len(db), max(f0 + 1, int(max(hi, lo + R.FRAME) / R.FRAME)))
                t_ins = (f0 + int(np.argmin(db[f0:f1]))) * R.FRAME + R.FRAME / 2 if f1 > f0 else n.start
                t_ins = float(np.clip(t_ins, 0.0, dur))
            rep.edits.append(("ins", t_ins, target - before))
            entry["changed"] = True
            entry["ins_at"] = round(t_ins, 3)
        rep.boundaries.append(entry)
    rep.edits.sort(key=lambda e: e[1])
    out, rep.edits = _apply(a, sr, rep.edits, xfade)
    # measure what really came out (same method as before) -> after_s
    th2 = R.silence_threshold_db(out, sr)
    runs2 = _quiet_runs(out, sr, th2)
    for e in rep.boundaries:
        if "target_s" not in e:
            continue
        i = e["i"]
        w, n = words[i], words[i + 1]
        ws, we, ns, ne = (rep.remap(w.start), rep.remap(w.end), rep.remap(n.start), rep.remap(n.end))
        if "ins_at" in e:          # the filled silence lies between the two words in the new timeline
            ns = max(ns, rep.remap(e["ins_at"]))
            we = min(we, rep.remap(e["ins_at"]) - e["target_s"])
        r2 = _boundary_run(runs2, ws, we, ns, ne)
        e["after_s"] = round((r2[1] - r2[0]) if r2 else 0.0, 3)
    return out, rep


def _apply(a: np.ndarray, sr: int, edits: list, xfade: float) -> tuple[np.ndarray, list]:
    """Cut / insert; returns the audio and the edits that were really applied (for remap)."""
    a = a.astype(np.float32, copy=True)
    xf = max(1, int(xfade * sr))
    fl = max(1, int(0.004 * sr))
    pieces, done = [], []
    last = 0
    for e in edits:
        if e[0] == "cut":
            ca, cb = int(round((e[1] - xfade) * sr)), int(round(e[2] * sr))
            if ca < last or cb - ca <= 2 * xf:
                continue
            head = a[last:ca + xf].astype(np.float32).copy()
            fade = np.linspace(1.0, 0.0, xf, dtype=np.float32)
            head[-xf:] = head[-xf:] * fade + a[cb - xf:cb] * (1.0 - fade)
            pieces.append(head)
            last = cb
            done.append(e)
        else:
            k = max(int(e[1] * sr), last)
            done.append(("ins", k / sr, int(round(e[2] * sr)) / sr))
            head = a[last:k].astype(np.float32).copy()
            if len(head) > fl:
                head[-fl:] *= np.linspace(1.0, 0.0, fl, dtype=np.float32)
            pieces.append(head)
            pieces.append(np.zeros(int(round(e[2] * sr)), np.float32))
            last = k
            if last + fl <= len(a):     # fade the following audio in (no click when inserted mid-signal)
                a[last:last + fl] *= np.linspace(0.0, 1.0, fl, dtype=np.float32)
    pieces.append(a[last:])
    return np.concatenate(pieces), done
