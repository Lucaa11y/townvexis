"""Forced alignment of the script to a finished narration take (any TTS engine).

The rapid-fire chain (pause tightening, optional tempo) changes the timing of a take, and external
engines (Qwen3-TTS, Chatterbox) give no word times at all.  So word times are always measured on the
FINAL audio: faster-whisper word timestamps, then the script words are matched to the recognised words
(difflib on normalised tokens).  Script words without a match get times interpolated between their
matched neighbours (proportional to their letter count).  The script text stays the source of truth
for subtitles and director word marks; ASR only provides the clock.
"""
from __future__ import annotations

import difflib
import re

import numpy as np

from .kokoro_engine import Word

_NUM = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8",
        "nine": "9", "ten": "10", "fifty": "50", "hundred": "100"}


def _norm(w: str) -> str:
    w = re.sub(r"[^a-z0-9']", "", w.lower().replace("’", "'"))
    return _NUM.get(w, w)


def _asr_tokens(asr_words):
    """Whisper may write '100' for 'one hundred' or 'level 5'; split numbers into one token each."""
    out = []
    for w, s, e in asr_words:
        n = _norm(w)
        if not n:
            continue
        out.append((n, float(s), float(e)))
    return out


def align(script: str, wav_path, model: str = "small.en") -> tuple[list[Word], dict]:
    from ..qa_asr import transcribe
    hyp, asr_words = transcribe(wav_path, model=model, word_timestamps=True)
    toks = _asr_tokens(asr_words)
    sw = [w for w in script.split() if re.search(r"[A-Za-z0-9]", w)]
    sn = [_norm(w) for w in sw]
    # "one hundred" in the script vs "100" from ASR: treat "one" before "hundred" as part of it
    sn_cmp = list(sn)
    for i in range(len(sn) - 1):
        if sn[i] == "1" and sn[i + 1] == "100":
            sn_cmp[i] = "100"
    an = [t[0] for t in toks]
    sm = difflib.SequenceMatcher(a=sn_cmp, b=an, autojunk=False)
    times: list[tuple[float, float] | None] = [None] * len(sw)
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            i, j = blk.a + k, blk.b + k
            times[i] = (toks[j][1], toks[j][2])
    # number words that share one ASR token ("one hundred" -> "100"): split the token's time
    for i in range(len(sw) - 1):
        if times[i] and times[i + 1] and times[i] == times[i + 1]:
            s, e = times[i]
            mid = s + (e - s) * 0.4
            times[i], times[i + 1] = (s, mid), (mid, e)
    matched = sum(t is not None for t in times)
    # interpolate the gaps
    i = 0
    n = len(sw)
    while i < n:
        if times[i] is not None:
            i += 1
            continue
        j = i
        while j < n and times[j] is None:
            j += 1
        t0 = times[i - 1][1] if i > 0 else 0.0
        t1 = times[j][0] if j < n else (t0 + 0.3 * (j - i))
        L = np.array([max(1, len(sn[k])) for k in range(i, j)], float)
        edges = t0 + (t1 - t0) * np.concatenate([[0], np.cumsum(L) / L.sum()])
        for k in range(i, j):
            times[k] = (float(edges[k - i]), float(edges[k - i + 1]))
        i = j
    # monotonic, non-overlapping
    words = []
    last = 0.0
    for w, (s, e) in zip(sw, times):
        s = max(s, last)
        e = max(e, s + 0.04)
        words.append(Word(w, round(s, 4), round(e, 4)))
        last = s
    info = {"asr_model": model, "script_words": n, "matched": matched, "match_share": round(matched / max(1, n), 3),
            "asr_text": hyp}
    return words, info
