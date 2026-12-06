"""Objective comparison of Kokoro voices for the narrator role.

For every candidate voice and speed it measures:
  * median pitch (young male narrators sit around 105-150 Hz)
  * speaking rate (words per second; the format runs ~2.9-3.4 w/s)
  * intelligibility: word error rate of a faster-whisper transcript
  * clipping and long internal silences
Results are written to output/voice_test/report.json plus one WAV per test,
so a human can listen to the top candidates.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from inthistown.config import load_config, path  # noqa: E402
from inthistown.tts.kokoro_engine import KokoroTTS, write_wav, SR  # noqa: E402
from inthistown.qa_asr import wer, transcribe  # noqa: E402

TEXT = ("In this town, every kid gets a number above their head that shows how many days "
        "they have left. Mine said three. My best friend's said nine thousand. "
        "So I asked him to trade, and he actually said yes.")


def pitch_median(a: np.ndarray, sr: int = SR) -> float:
    frame, hop = 1024, 512
    f0s = []
    for i in range(0, len(a) - frame, hop):
        x = a[i:i + frame]
        if np.sqrt(np.mean(x ** 2)) < 0.02:
            continue
        x = x - x.mean()
        ac = np.correlate(x, x, "full")[frame - 1:]
        lo, hi = int(sr / 300), int(sr / 70)
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] > 0.3 * ac[0]:
            f0s.append(sr / k)
    return float(np.median(f0s)) if f0s else 0.0


def longest_silence(a: np.ndarray, sr: int = SR) -> float:
    env = np.abs(a)
    win = int(0.02 * sr)
    rms = np.sqrt(np.convolve(env ** 2, np.ones(win) / win, "same"))
    quiet = rms < 0.01
    best = run = 0
    for q in quiet[int(0.2 * sr):-int(0.2 * sr)]:
        run = run + 1 if q else 0
        best = max(best, run)
    return best / sr


def main():
    cfg = load_config()
    out = path("output/voice_test")
    out.mkdir(parents=True, exist_ok=True)
    voices = sorted(p.stem for p in path(cfg["tts"]["model_dir"]).joinpath("voices").glob("am_*.bin"))
    tts = KokoroTTS(path(cfg["tts"]["model_dir"]), voices[0], 1.0)
    rows = []
    for v in voices:
        tts.set_voice(v)
        for sp in (1.0, 1.1, 1.2):
            tts.speed = sp
            t = time.time()
            a, words = tts.synthesize(TEXT, 0.1)
            f = out / f"{v}_{sp:.2f}.wav"
            write_wav(f, a)
            hyp = transcribe(f)
            row = dict(voice=v, speed=sp, seconds=round(len(a) / SR, 2),
                       wps=round(len(TEXT.split()) / (len(a) / SR), 2),
                       pitch_hz=round(pitch_median(a), 1), wer=round(wer(TEXT, hyp), 3),
                       peak=round(float(np.abs(a).max()), 3), longest_gap=round(longest_silence(a), 2),
                       synth_s=round(time.time() - t, 2), transcript=hyp)
            # score: intelligibility first, then youthful pitch, then pace
            pitch_pen = 0 if 105 <= row["pitch_hz"] <= 150 else min(abs(row["pitch_hz"] - 127) / 40, 1.5)
            pace_pen = abs(row["wps"] - 3.15) / 0.6
            row["score"] = round(100 - 220 * row["wer"] - 12 * pitch_pen - 10 * pace_pen
                                 - 15 * max(0, row["longest_gap"] - 0.45), 1)
            rows.append(row)
            print(json.dumps({k: row[k] for k in row if k != "transcript"}))
    rows.sort(key=lambda r: -r["score"])
    (out / "report.json").write_text(json.dumps(rows, indent=2))
    print("BEST:", rows[0]["voice"], rows[0]["speed"])


if __name__ == "__main__":
    main()
