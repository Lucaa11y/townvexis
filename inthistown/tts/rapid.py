"""Rapid-Fire Viral AI narration: audio post-processing and measurement (Voice Engine V2).

Engine-independent: works on any mono float32 take (Kokoro, Qwen3-TTS, Chatterbox ...).

* `find_pauses`   - quiet stretches, from 5 ms RMS frames relative to the take's own speech level
* `tighten`       - shortens over-long pauses to short targets (sentence ~0.1 s, phrase ~0.07 s).
                    Only the MIDDLE of a pause is removed: `guard` seconds stay on both sides so word
                    endings (decays, soft fricatives) and word onsets are never cut, and the join is
                    crossfaded.  Pauses shorter than `min_pause` (plosive closures inside words,
                    ordinary word gaps) are never touched.
* `stretch`       - pitch-preserving tempo change through ffmpeg (rubberband if the ffmpeg build has
                    it, otherwise atempo/WSOLA).  The factor is reported, so heavy post-speed-up is
                    visible (Luca: no excessive post-processing acceleration).
* `trim_edges`    - speech starts at 0 s and the take ends right after the last word.
* `measure`       - the numbers the user asked for per variant (WPM, duration, pauses, longest
                    pause, coverage) plus pitch fall at sentence ends.

Measurement never replaces listening: Claude cannot hear (VOICE_PROFILE.md)."""
from __future__ import annotations

import math
import re
import shutil
import subprocess
from dataclasses import dataclass

import numpy as np

FRAME = 0.005          # analysis frame (s)


def _frames_db(a: np.ndarray, sr: int) -> np.ndarray:
    n = max(1, int(FRAME * sr))
    fr = len(a) // n
    if fr == 0:
        return np.zeros(0)
    rms = np.sqrt(np.mean(a[:fr * n].reshape(fr, n).astype(np.float64) ** 2, axis=1))
    return 20 * np.log10(rms + 1e-9)


def speech_level_db(a: np.ndarray, sr: int) -> float:
    db = _frames_db(a, sr)
    return float(np.percentile(db, 95)) if len(db) else -100.0


def silence_threshold_db(a: np.ndarray, sr: int, rel_db: float = 38.0, floor_db: float = -50.0,
                         ceil_db: float = -36.0) -> float:
    """Quiet = `rel_db` below the take's speech level (95th percentile frame), clamped to
    [floor_db, ceil_db] so very quiet or very loud takes are judged sensibly."""
    return float(np.clip(speech_level_db(a, sr) - rel_db, floor_db, ceil_db))


def find_pauses(a: np.ndarray, sr: int, min_len: float = 0.04, thresh_db: float | None = None
                ) -> list[tuple[float, float]]:
    """(start, end) seconds of every quiet stretch >= min_len (including lead-in / tail)."""
    db = _frames_db(a, sr)
    th = silence_threshold_db(a, sr) if thresh_db is None else thresh_db
    quiet = db < th
    out, s = [], None
    for i, q in enumerate(quiet):
        if q and s is None:
            s = i
        elif not q and s is not None:
            if (i - s) * FRAME >= min_len:
                out.append((s * FRAME, i * FRAME))
            s = None
    if s is not None and (len(quiet) - s) * FRAME >= min_len:
        out.append((s * FRAME, len(quiet) * FRAME))
    return out


def inner_pauses(a: np.ndarray, sr: int, min_len: float = 0.04, thresh_db: float | None = None):
    """Pauses between words only (lead-in and tail excluded)."""
    dur = len(a) / sr
    return [(s, e) for s, e in find_pauses(a, sr, min_len, thresh_db) if s > 0.0 and e < dur - 1e-6]


@dataclass
class TightenReport:
    removed_s: float
    changed: int
    before_max: float
    after_max: float
    cuts: list = None            # [(time in the input where the cut starts, seconds removed)]

    def remap(self, t: float) -> float:
        """Input time -> output time (for word timestamps)."""
        out = t
        for c, d in self.cuts or []:
            if t > c:
                out -= min(d, t - c)
        return out


def tighten(a: np.ndarray, sr: int, sentence_gap: float = 0.11, phrase_gap: float = 0.07,
            long_from: float = 0.24, min_pause: float = 0.12, guard: float = 0.03,
            xfade: float = 0.008, thresh_db: float | None = None,
            keep_long: list[tuple[float, float]] | None = None) -> tuple[np.ndarray, TightenReport]:
    """Shorten every inner pause longer than `min_pause`.

    Pauses that were >= `long_from` in the raw take are sentence/clause breaks -> `sentence_gap`;
    shorter ones -> `phrase_gap`.  `keep_long` = [(t, seconds)] deliberate pauses (rarely wanted in
    the rapid profile) that get that length instead.  Returns (audio, report)."""
    pauses = inner_pauses(a, sr, 0.02, thresh_db)
    pauses = [(s, e) for s, e in pauses if e - s > min_pause]
    before = max([e - s for s, e in pauses] or [0.0])
    keep_long = keep_long or []
    xf = max(1, int(xfade * sr))
    g = guard
    pieces: list[np.ndarray] = []
    last = 0
    removed = 0.0
    changed = 0
    cuts = []
    for s, e in pauses:
        L = e - s
        target = sentence_gap if L >= long_from else phrase_gap
        for t, d in keep_long:
            if s - 0.05 <= t <= e + 0.05:
                target = d
        target = max(target, 2 * g)
        if L <= target + 0.01:
            continue
        # remove the middle: keep [s, s+target/2] and [e-target/2, e]
        cut_a = int((s + target / 2) * sr)
        cut_b = int((e - target / 2) * sr)
        if cut_b - cut_a <= 2 * xf:
            continue
        head = a[last:cut_a + xf].astype(np.float32).copy()
        tail_start = cut_b - xf
        # crossfade the xf samples before cut_a with the xf samples before cut_b (both near-silent)
        fade_out = np.linspace(1.0, 0.0, xf, dtype=np.float32)
        head[-xf:] = head[-xf:] * fade_out + a[tail_start:cut_b] * (1.0 - fade_out)
        pieces.append(head)
        last = cut_b
        removed += (cut_b - cut_a - xf) / sr
        cuts.append(((cut_a + xf) / sr, (cut_b - cut_a - xf) / sr))
        changed += 1
    pieces.append(a[last:].astype(np.float32))
    out = np.concatenate(pieces) if pieces else a.astype(np.float32)
    after = max([e - s for s, e in inner_pauses(out, sr, 0.02, thresh_db)] or [0.0])
    return out, TightenReport(round(removed, 3), changed, round(before, 3), round(after, 3), cuts)


def trim_edges(a: np.ndarray, sr: int, lead: float = 0.0, tail: float = 0.06,
               thresh_db: float | None = None, return_start: bool = False):
    """Speech starts after `lead` s (0 = immediately) and the take ends `tail` s after the last
    audible frame (enough for the final consonant's decay).  A 3 ms fade-in avoids a click."""
    th = silence_threshold_db(a, sr) if thresh_db is None else thresh_db
    db = _frames_db(a, sr)
    loud = np.nonzero(db >= th)[0]
    if not len(loud):
        return (a, 0.0) if return_start else a
    n = int(FRAME * sr)
    s = max(0, loud[0] * n - int(0.01 * sr))        # 10 ms before the first audible frame
    e = min(len(a), (loud[-1] + 1) * n + int(tail * sr))
    out = a[s:e].astype(np.float32).copy()
    f = min(len(out) // 4, int(0.003 * sr))
    if f > 0:
        out[:f] *= np.linspace(0, 1, f, dtype=np.float32)
        out[-f:] *= np.linspace(1, 0, f, dtype=np.float32)
    if lead > 0:
        out = np.concatenate([np.zeros(int(lead * sr), np.float32), out])
    return (out, s / sr - lead) if return_start else out


def _ffmpeg_has_rubberband() -> bool:
    if not shutil.which("ffmpeg"):
        return False
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True, timeout=20)
        return " rubberband " in r.stdout
    except Exception:
        return False


def stretch(a: np.ndarray, sr: int, tempo: float, method: str = "auto") -> tuple[np.ndarray, str]:
    """Pitch-preserving tempo change (tempo 1.1 = 10 % faster).  Returns (audio, method used)."""
    if abs(tempo - 1.0) < 0.005:
        return a.astype(np.float32), "none"
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg not found - needed for pitch-preserving tempo change")
    if method == "auto":
        method = "rubberband" if _ffmpeg_has_rubberband() else "atempo"
    if method == "rubberband":
        af = f"rubberband=tempo={tempo:.5f}:pitchq=quality:transients=crisp:window=short"
    else:
        t, parts = tempo, []
        while t > 2.0:
            parts.append("atempo=2.0"); t /= 2.0
        while t < 0.5:
            parts.append("atempo=0.5"); t /= 0.5
        parts.append(f"atempo={t:.5f}")
        af = ",".join(parts)
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "f32le", "-ar", str(sr), "-ac", "1",
           "-i", "pipe:0", "-af", af, "-f", "f32le", "-ar", str(sr), "-ac", "1", "pipe:1"]
    r = subprocess.run(cmd, input=a.astype(np.float32).tobytes(), capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg tempo failed: {r.stderr.decode(errors='ignore')[:300]}")
    return np.frombuffer(r.stdout, dtype=np.float32).copy(), method


def count_words(text: str) -> int:
    return len([w for w in re.split(r"\s+", text) if re.search(r"[A-Za-z0-9]", w)])


def wpm(text_or_n, seconds: float) -> float:
    n = text_or_n if isinstance(text_or_n, int) else count_words(text_or_n)
    return 60.0 * n / max(seconds, 1e-6)


def f0_contour(a: np.ndarray, sr: int, hop: float = 0.01, frame: float = 0.04,
               fmin: float = 65.0, fmax: float = 320.0) -> tuple[np.ndarray, np.ndarray]:
    """(times, f0 Hz or nan) - simple autocorrelation pitch, good enough for medians and trends."""
    fl, hl = int(frame * sr), int(hop * sr)
    lo, hi = int(sr / fmax), int(sr / fmin)
    ts, f0 = [], []
    gate = 10 ** ((speech_level_db(a, sr) - 25) / 20)
    for i in range(0, max(0, len(a) - fl), hl):
        x = a[i:i + fl].astype(np.float64)
        ts.append((i + fl / 2) / sr)
        if np.sqrt(np.mean(x ** 2)) < gate:
            f0.append(np.nan); continue
        x = x - x.mean()
        ac = np.correlate(x, x, "full")[fl - 1:]
        if ac[0] <= 0:
            f0.append(np.nan); continue
        k = lo + int(np.argmax(ac[lo:hi]))
        f0.append(sr / k if ac[k] > 0.45 * ac[0] else np.nan)
    return np.array(ts), np.array(f0)


def end_drop_st(a: np.ndarray, sr: int, sentence_ends: list[float], window: float = 0.35) -> float | None:
    """Mean pitch fall (semitones, positive = falls) over the last `window` s before each sentence
    end, relative to the take's median pitch.  Big values = 'every sentence end sinks' (Luca)."""
    ts, f0 = f0_contour(a, sr)
    ok = ~np.isnan(f0)
    if ok.sum() < 20 or not sentence_ends:
        return None
    med = float(np.median(f0[ok]))
    drops = []
    for t in sentence_ends:
        m = ok & (ts > t - window) & (ts <= t)
        if m.sum() >= 3:
            drops.append(12 * np.log2(med / float(np.median(f0[m]))))
    return round(float(np.mean(drops)), 2) if drops else None


def measure(a: np.ndarray, sr: int, text: str, sentence_ends: list[float] | None = None) -> dict:
    dur = len(a) / sr
    inner = inner_pauses(a, sr, 0.05)
    allp = find_pauses(a, sr, 0.02)
    lead = allp[0][1] if allp and allp[0][0] == 0.0 else 0.0
    tail = allp[-1][1] - allp[-1][0] if allp and allp[-1][1] >= dur - 0.006 else 0.0
    quiet = sum(e - s for s, e in find_pauses(a, sr, 0.05))
    ts, f0 = f0_contour(a, sr)
    v = f0[~np.isnan(f0)]
    med = float(np.median(v)) if len(v) else 0.0
    n = count_words(text)
    r = dict(seconds=round(dur, 2), words=n, wpm=round(wpm(n, dur), 1),
             coverage=round(1 - quiet / max(dur, 1e-6), 3),
             pauses_over_015=sum(1 for s, e in inner if e - s > 0.15),
             pauses_over_02=sum(1 for s, e in inner if e - s > 0.2),
             longest_pause=round(max([e - s for s, e in inner] or [0.0]), 3),
             lead_silence=round(lead, 3), tail_silence=round(tail, 3),
             pitch_hz=round(med, 1),
             pitch_var_st=round(float(np.std(12 * np.log2(v / med))), 2) if len(v) else None,
             clip=int((np.abs(a) >= 0.999).sum()))
    if sentence_ends:
        r["end_drop_st"] = end_drop_st(a, sr, sentence_ends)
    return r


def level(a: np.ndarray, target_rms: float = 0.09, ceiling: float = 0.89) -> np.ndarray:
    """One static gain for the whole take (no compression artefacts)."""
    act = np.abs(a) > 0.02 * max(1e-6, float(np.abs(a).max()))
    if act.sum() < 100:
        return a.astype(np.float32)
    rms = float(np.sqrt(np.mean(a[act].astype(np.float64) ** 2)))
    peak = float(np.abs(a).max())
    return (a * min(target_rms / max(rms, 1e-6), ceiling / max(peak, 1e-6))).astype(np.float32)


def resample(a: np.ndarray, sr_in: int, sr_out: int) -> np.ndarray:
    if sr_in == sr_out:
        return a.astype(np.float32)
    from scipy.signal import resample_poly
    g = np.gcd(sr_in, sr_out)
    return resample_poly(a, sr_out // g, sr_in // g).astype(np.float32)


def rapid_chain(a: np.ndarray, sr: int, text: str, target_wpm: float | None = None,
                sentence_gap: float = 0.11, phrase_gap: float = 0.07, max_tempo: float = 1.25,
                min_tempo: float = 0.85, tighten_audio: bool = True) -> tuple[np.ndarray, dict]:
    """trim -> tighten -> (pitch-preserving tempo to target_wpm, clamped) -> tighten -> trim -> level.
    Returns (audio, info with the steps' numbers)."""
    info: dict = {}
    x = trim_edges(a, sr, tail=0.06)
    if tighten_audio:
        x, rep = tighten(x, sr, sentence_gap, phrase_gap)
        info["tighten"] = {k: v for k, v in rep.__dict__.items() if k != "cuts"}
    if target_wpm:
        cur = wpm(text, len(x) / sr)
        want = target_wpm / cur
        tempo = float(np.clip(want, min_tempo, max_tempo))
        x, method = stretch(x, sr, tempo)
        info.update(tempo=round(tempo, 3), tempo_wanted=round(want, 3), tempo_method=method,
                    tempo_clamped=bool(abs(tempo - want) > 1e-3))
        if tighten_audio:
            x, _ = tighten(x, sr, sentence_gap, phrase_gap)
    x = trim_edges(x, sr, tail=0.06)
    return level(x), info


# ------------------------------------------------------------------ adaptive micro-pauses (2026-12-09)
# VOICE_PROFILE.md "Mikropausen" (binding for /town and /world): the TOTAL audible pause at every word
# boundary is set to a target that depends on what the boundary means.  Pauses that are already right are
# left alone (no extra pause on top of the TTS's own pause); too long -> middle cut, too short -> silence
# inserted in the middle of the existing gap.  Word boundaries without punctuation keep the tightened
# rapid-fire gap.  Scene changes get NO extra pause.
PAUSE_TARGETS = {"comma": 0.10, "transition": 0.15, "sentence": 0.175, "thought": 0.225, "reveal": 0.28}
PAUSE_MAX = 0.30
TRANSITION_WORDS = {"but", "so", "then", "instead", "until", "because", "when", "while", "yet", "still",
                    "now", "suddenly", "within", "after", "before", "except", "unless", "which", "and then"}


def _bare(w: str) -> str:
    return re.sub(r"[^a-z']", "", w.lower())


def classify_boundaries(beats: list[dict]) -> list[str | None]:
    """Kind of pause after every spoken word of the script (None = ordinary word gap).

    beats: story beats ({"text", "phase", optional "pause_before": comma|transition|sentence|thought|
    reveal|none}).  Rules: ',' ';' -> comma, or transition when the next word is a connector (but, so,
    then, instead ...); '.' '!' '?' -> sentence; a sentence end where the story phase changes -> thought
    (a new idea); '...' ':' and dashes -> reveal; a beat's own pause_before overrides the boundary before
    it.  The last word gets None (the take ends there)."""
    toks = []          # (display token, beat index)
    for bi, b in enumerate(beats):
        for w in b["text"].split():
            if re.search(r"[A-Za-z0-9]", w):
                toks.append((w, bi))
            elif toks:                       # a lone dash / ellipsis attaches to the previous word
                toks[-1] = (toks[-1][0] + w, toks[-1][1])
    kinds: list[str | None] = []
    for i, (w, bi) in enumerate(toks):
        if i == len(toks) - 1:
            kinds.append(None)
            continue
        nxt, nbi = toks[i + 1]
        k = None
        if re.search(r"(\.\.\.|…|:|—|–| -)$", w) or w.endswith("--"):
            k = "reveal"
        elif re.search(r"[.!?][\"”')\]]*$", w):
            k = "sentence"
            if nbi != bi and beats[nbi].get("phase") != beats[bi].get("phase"):
                k = "thought"
        elif re.search(r"[,;][\"”')\]]*$", w):
            k = "transition" if _bare(nxt) in TRANSITION_WORDS else "comma"
        if nbi != bi and beats[nbi].get("pause_before"):
            pb = beats[nbi]["pause_before"]
            k = None if pb == "none" else pb
        kinds.append(k)
    return kinds


@dataclass
class PauseEdit:
    pos: int          # sample position in the input
    delta: int        # >0 insert that many zeros, <0 remove that many samples starting at pos


def _gap_run(db: np.ndarray, th: float, t0: float, t1: float) -> tuple[float, float] | None:
    """Longest quiet run (s, e) inside [t0, t1]."""
    i0, i1 = max(0, int(t0 / FRAME)), min(len(db), int(math.ceil(t1 / FRAME)))
    best, s = None, None
    for i in range(i0, i1 + 1):
        q = i < i1 and db[i] < th
        if q and s is None:
            s = i
        elif not q and s is not None:
            if best is None or i - s > best[1] - best[0]:
                best = (s, i)
            s = None
    return (best[0] * FRAME, best[1] * FRAME) if best else None


def adapt_pauses(a: np.ndarray, sr: int, words: list, kinds: list[str | None], targets: dict | None = None,
                 tol: float = 0.02) -> tuple:
    """Set the audible pause after every classified word to its target.  words: objects or dicts with
    start/end (s).  Returns (audio, report rows, remap(t) for word times)."""
    T = {**PAUSE_TARGETS, **(targets or {})}
    db = _frames_db(a, sr)
    th = silence_threshold_db(a, sr)
    edits: list[PauseEdit] = []
    rows = []

    def ws(w, k):
        return float(w[k] if isinstance(w, dict) else getattr(w, k))
    for i, kind in enumerate(kinds[:len(words) - 1]):
        if not kind:
            continue
        tgt = min(PAUSE_MAX, float(T[kind]))
        e_i, s_n = ws(words[i], "end"), ws(words[i + 1], "start")
        run = _gap_run(db, th, min(e_i, s_n) - 0.08, max(e_i, s_n) + 0.08)
        gap = (run[1] - run[0]) if run else 0.0
        row = {"after": (words[i]["text"] if isinstance(words[i], dict) else words[i].text), "kind": kind,
               "target": round(tgt, 3), "before": round(gap, 3)}
        if run and gap > tgt + tol:                                  # too long: remove the middle
            mid = (run[0] + run[1]) / 2
            cut = gap - tgt
            edits.append(PauseEdit(int((mid - cut / 2) * sr), -int(cut * sr)))
            row["action"] = "cut"
        elif gap < tgt - tol:                                        # too short: add silence
            if run:
                pos = (run[0] + run[1]) / 2
            else:                                                    # no quiet frame: quietest point
                i0, i1 = int(min(e_i, s_n) / FRAME) - 6, int(max(e_i, s_n) / FRAME) + 6
                i0, i1 = max(0, i0), min(len(db), max(i0 + 1, i1))
                pos = (i0 + int(np.argmin(db[i0:i1])) + 0.5) * FRAME
            edits.append(PauseEdit(int(pos * sr), int((tgt - gap) * sr)))
            row["action"] = "insert"
        else:
            row["action"] = "keep"
        rows.append(row)
    edits.sort(key=lambda e: e.pos)
    pieces, last = [], 0
    fl = int(0.004 * sr)
    x = a.astype(np.float32)
    for e in edits:
        if e.pos < last:
            continue
        head = x[last:e.pos].copy()
        if e.delta > 0:
            if fl and len(head) > fl:
                head[-fl:] *= np.linspace(1, 0, fl, dtype=np.float32)
            pieces += [head, np.zeros(e.delta, np.float32)]
            last = e.pos
            if fl and last + fl < len(x):
                x = x.copy() if x is a else x
                x[last:last + fl] *= np.linspace(0, 1, fl, dtype=np.float32)
        else:
            pieces.append(head)
            last = e.pos - e.delta
    pieces.append(x[last:])
    out = np.concatenate(pieces)

    def remap(t: float) -> float:
        p = t * sr
        d = 0
        for e in edits:
            if e.pos >= p:
                break
            d += e.delta if e.delta > 0 else -min(-e.delta, p - e.pos)
        return (p + d) / sr
    # measure what the listener now hears, and snap the word edges of every punctuated boundary to the
    # real pause (Kokoro's duration-based word times drift by up to ~0.2 s around pauses: the caption word
    # must appear exactly when it is spoken - CAPTION_STANDARD.md)
    db2 = _frames_db(out, sr)
    th2 = silence_threshold_db(out, sr)
    snaps = {}
    for r, (i, kind) in zip(rows, [(i, k) for i, k in enumerate(kinds[:len(words) - 1]) if k]):
        e_i, s_n = remap(ws(words[i], "end")), remap(ws(words[i + 1], "start"))
        run = _gap_run(db2, th2, min(e_i, s_n) - 0.3, max(e_i, s_n) + 0.3)
        if run and run[1] - run[0] >= 0.05:
            r["after_s"] = round(run[1] - run[0], 3)
            snaps[i] = (run[0] + 0.01, run[1])
        else:
            r["after_s"] = 0.0
    return out, rows, remap, snaps
