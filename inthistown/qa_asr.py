"""Speech intelligibility helpers (faster-whisper ASR + word error rate)."""
from __future__ import annotations

import logging
import re
from functools import lru_cache

log = logging.getLogger(__name__)

_NUM_WORDS = {"0": "zero", "1": "one", "2": "two", "3": "three", "4": "four", "5": "five",
              "6": "six", "7": "seven", "8": "eight", "9": "nine", "10": "ten"}


def _normalize(text: str) -> list[str]:
    text = text.lower().replace("’", "'")
    try:
        from num2words import num2words
        def rep(m):
            s = m.group(0).replace(",", "")
            try:
                return " " + num2words(int(s)) + " "
            except Exception:
                return s
        text = re.sub(r"\d[\d,]*", rep, text)
    except ImportError:
        pass
    text = text.replace("-", " ")
    text = re.sub(r"[^a-z' ]", " ", text)
    words = [w.strip("'") for w in text.split()]
    return [w for w in words if w and w not in ("dollars", "dollar", "and")]


def wer(ref: str, hyp: str) -> float:
    r, h = _normalize(ref), _normalize(hyp)
    if not r:
        return 0.0
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            cur = d[j]
            d[j] = min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
            prev = cur
    return d[len(h)] / len(r)


@lru_cache(maxsize=2)
def _model(name: str):
    import os
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    from faster_whisper import WhisperModel
    return WhisperModel(name, device="cpu", compute_type="int8")


def transcribe(wav_path, model: str = "base.en", word_timestamps: bool = False):
    import numpy as np
    import soundfile as sf
    from scipy.signal import resample_poly
    m = _model(model)
    a, sr = sf.read(str(wav_path), dtype="float32", always_2d=True)
    a = a.mean(axis=1)
    if sr != 16000:
        g = np.gcd(sr, 16000)
        a = resample_poly(a, 16000 // g, sr // g).astype(np.float32)
    segs, _ = m.transcribe(a, language="en", beam_size=1,
                           word_timestamps=word_timestamps, vad_filter=False)
    segs = list(segs)
    text = " ".join(s.text.strip() for s in segs)
    if word_timestamps:
        words = [(w.word.strip(), w.start, w.end) for s in segs for w in (s.words or [])]
        return text, words
    return text
