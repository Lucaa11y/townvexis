"""Classic Viral AI voice comparison (masterplan V2.0, section 21) - measured, never "listened" by Claude.

    .venv/bin/python tools/voice_compare.py [--text-file script.txt] [--out output/voice_compare]

Every take reads the SAME text (default: the first In This World script) through the production chain
(continuous mode, pause shaping, levelling).  Per take it writes <tag>.wav and measures:

  seconds / wps        length and words per second (profile: fast and even, target 3.0-3.5 w/s)
  coverage             share of the take that is speech (target 0.90-0.95, section 19)
  pauses_015 / max     silences >= 0.15 s (-40 dB) and the longest one inside the text
  over_03              unintended pauses > 0.3 s (the deliberate "..." pause is reported separately)
  pitch_hz / var_st    median F0 (young male, medium to slightly higher: 105-150 Hz) and its spread
  harsh_db / sibil_db  2.5-5 kHz and 5-10 kHz energy relative to 200-2500 Hz (shrill / hiss)
  rate_cv              variation of the speaking rate between sentences (evenness; lower = steadier)
  wer / wer_phone      faster-whisper word error rate, clean and through a phone-speaker band-pass

The score only ranks the takes by these numbers.  Whether a voice *sounds* right is decided by the
user listening to the WAVs (VOICE_PROFILE.md); the report says so.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from inthistown.config import load_config, path  # noqa: E402
from inthistown.tts.kokoro_engine import KokoroTTS, write_wav, SR  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from voice_test import f0_track, band_db, phone  # noqa: E402

TEXT = ("In this world, nighttime is chasing humanity. Entire cities were built on giant wheels to escape a "
        "moving wall of darkness. Even schools never stop driving. But this boy accidentally drove straight "
        "into the night. Everyone thought he was gone forever. Instead, he discovered thousands of people "
        "living in the darkness. And they were running too. Not from the night... but from the sun. "
        "Both civilizations had been running around the same planet for centuries, terrified of each "
        "other's world.")

CONT = dict(continuous=True, stop_pause_min=0.16, stop_pause_max=0.26, comma_pause_max=0.12,
            ellipsis_pause=0.36, max_chunk_chars=380, max_chunk_sentences=12, sentence_pause=0.2)
OLD_V3 = dict(continuous=False, stop_pause_max=0.32, comma_pause_max=0.15, max_chunk_chars=110,
              max_chunk_sentences=1, sentence_pause=0.28, beat_pause=0.38)

# (tag, voice blend, model speed, synthesis settings) - all candidates fit the profile on paper:
# young US male, medium to slightly higher register, slightly synthetic Kokoro timbre.
CANDIDATES = [
    ("A_michael_puck_115", "am_michael:0.5+am_puck:0.5", 1.15, CONT),
    ("B_puck_115", "am_puck", 1.15, CONT),
    ("C_puck_liam_115", "am_puck:0.7+am_liam:0.3", 1.15, CONT),
    ("D_michael_puck_eric_112", "am_michael:0.4+am_puck:0.4+am_eric:0.2", 1.12, CONT),
    ("E_liam_puck_118", "am_liam:0.5+am_puck:0.5", 1.18, CONT),
    ("F_echo_puck_115", "am_echo:0.5+am_puck:0.5", 1.15, CONT),
    ("G_michael_puck_120", "am_michael:0.5+am_puck:0.5", 1.20, CONT),
    ("REF_v3_sentence_mode", "am_michael:0.5+am_puck:0.5", 1.15, OLD_V3),   # door_loading v3 settings
]


def silences(a, thresh_db=-40.0, min_len=0.15, win=0.01):
    n = int(win * SR)
    fr = len(a) // n
    rms = np.sqrt(np.mean(a[:fr * n].reshape(fr, n) ** 2, axis=1))
    quiet = rms < 10 ** (thresh_db / 20)
    out, s = [], None
    for i, q in enumerate(quiet):
        if q and s is None:
            s = i
        if not q and s is not None:
            if (i - s) * win >= min_len:
                out.append((s * win, i * win))
            s = None
    if s is not None and (fr - s) * win >= min_len:
        out.append((s * win, fr * win))
    return out


def measure(tts, tag, voice, speed, kw, text, out, asr=True):
    tts.set_voice(voice)
    tts.speed = speed
    t = time.time()
    a, words = tts.synthesize(text, kw.get("sentence_pause", 0.2), **{k: v for k, v in kw.items()
                                                                       if k != "sentence_pause"})
    synth = time.time() - t
    f = out / f"{tag}.wav"
    write_wav(f, a)
    dur = len(a) / SR
    sil = [s for s in silences(a) if s[0] > 0.05 and s[1] < dur - 0.05]
    # the pause after "night..." is deliberate (ellipsis) - find it by word times
    ell_t = None
    for i, w in enumerate(words[:-1]):
        if w.text.endswith("...") or w.text.endswith("…"):
            ell_t = (w.end + words[i + 1].start) / 2
    deliberate = [s for s in sil if ell_t is not None and s[0] - 0.3 <= ell_t <= s[1] + 0.3]
    unintended = [s for s in sil if s not in deliberate]
    # evenness: words/s per sentence (sentence = words up to . ! ?)
    rates, cur = [], []
    for w in words:
        cur.append(w)
        if re.search(r"[.!?]$", w.text) and len(cur) >= 3:
            rates.append(len(cur) / max(0.3, cur[-1].end - cur[0].start))
            cur = []
    f0 = f0_track(a)
    f0 = f0[(f0 > 60) & (f0 < 320)]
    med = float(np.median(f0)) if len(f0) else 0.0
    st = 12 * np.log2(f0 / med) if len(f0) else np.zeros(1)
    n = len(text.split())
    r = dict(tag=tag, voice=voice, speed=speed, mode="continuous" if kw.get("continuous") else "sentence",
             file=f.name, seconds=round(dur, 2), wps=round(n / dur, 2),
             coverage=round(1 - sum(b - a_ for a_, b in sil) / dur, 3),
             pauses_015=len(sil), max_pause=round(max([b - a_ for a_, b in unintended] or [0]), 2),
             over_03=len([1 for a_, b in unintended if b - a_ > 0.3]),
             ellipsis_pause=round(max([b - a_ for a_, b in deliberate] or [0]), 2),
             pitch_hz=round(med, 1), pitch_var_st=round(float(np.std(st)), 2),
             harsh_db=round(float(band_db(a, SR, 2500, 5000)), 1), sibil_db=round(float(band_db(a, SR, 5000, 10000)), 1),
             rate_cv=round(float(np.std(rates) / np.mean(rates)), 3) if rates else None,
             clip=int((np.abs(a) >= 0.999).sum()), synth_s=round(synth, 1))
    if asr:
        from inthistown.qa_asr import wer, transcribe
        fp = out / f"{tag}_phone.wav"
        write_wav(fp, phone(a))
        r["wer"] = round(wer(text, transcribe(f)), 3)
        r["wer_phone"] = round(wer(text, transcribe(fp)), 3)
        fp.unlink()
    return r


def score(r):
    """Ranking by the measurable parts of the Classic Viral AI profile (VOICE_PROFILE.md)."""
    s = 100.0
    s -= 250 * r.get("wer", 0) + 150 * r.get("wer_phone", 0)
    p = r["pitch_hz"]
    s -= 0 if 105 <= p <= 150 else min(abs(p - 128) / 2, 25)          # medium to slightly higher
    s -= max(0, r["harsh_db"] + 16) * 3                               # shrill
    s -= max(0, r["sibil_db"] + 22) * 2                               # hiss
    s -= max(0, 1.8 - r["pitch_var_st"]) * 12                         # flat / robotic
    s -= max(0, r["pitch_var_st"] - 4.0) * 8                          # over-dramatic
    s -= 0 if 3.0 <= r["wps"] <= 3.5 else abs(r["wps"] - 3.25) * 25   # fast and even
    s -= max(0, 0.90 - r["coverage"]) * 200                           # near-continuous speech
    s -= 6 * r["over_03"]                                             # unintended long pauses
    s -= (r["rate_cv"] or 0) * 40                                     # uneven pace
    s -= 30 if r["clip"] else 0
    return round(s, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text-file")
    ap.add_argument("--out", default="output/voice_compare")
    ap.add_argument("--no-asr", action="store_true")
    a = ap.parse_args()
    text = Path(a.text_file).read_text(encoding="utf-8").strip() if a.text_file else TEXT
    cfg = load_config()
    out = path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    tts = KokoroTTS(path(cfg["tts"]["model_dir"]), "am_michael", 1.0)
    rows = []
    for tag, voice, sp, kw in CANDIDATES:
        r = measure(tts, tag, voice, sp, kw, text, out, asr=not a.no_asr)
        r["score"] = score(r)
        rows.append(r)
        print(json.dumps(r), flush=True)
    rows.sort(key=lambda r: -r["score"])
    (out / "report.json").write_text(json.dumps({"text": text, "takes": rows}, indent=2))
    md = ["# Voice comparison (measured - listening is done by the user)", "", f"Text: {text}", "",
          "| rank | take | voice | speed | mode | score | s | w/s | coverage | pauses | max pause | >0.3 s | "
          "'...' pause | pitch Hz | var st | rate cv | harsh | WER | WER phone |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        md.append(f"| {i} | {r['tag']} | {r['voice']} | {r['speed']} | {r['mode']} | {r['score']} | {r['seconds']} | "
                  f"{r['wps']} | {r['coverage']} | {r['pauses_015']} | {r['max_pause']} | {r['over_03']} | "
                  f"{r['ellipsis_pause']} | {r['pitch_hz']} | {r['pitch_var_st']} | {r['rate_cv']} | {r['harsh_db']} | "
                  f"{r.get('wer', '-')} | {r.get('wer_phone', '-')} |")
    (out / "report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
