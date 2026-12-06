"""Narrator voice comparison (objective measurements + listening samples).

    python tools/voice_test.py            -> output/voice_test/report.json, report.md, one WAV per candidate

Candidates: every American male Kokoro voice plus style-vector blends (blending happens inside
the model; no pitch shifting).  Measured on the *processed* narration (same chain as production):

  pitch_hz        median F0 - target "young, medium" 100-135 Hz (not shrill, not deep)
  pitch_var_st    F0 spread in semitones (std) - monotone < 1.5, lively narration 2-4
  harsh_db        energy 2.5-5 kHz relative to 200-2500 Hz (higher = shriller / more piercing)
  sibil_db        energy 5-10 kHz relative to 200-2500 Hz (hiss / sharp "s")
  wps             words per second at the tested speed (target 3.0-3.4)
  wer / wer_phone ASR word error rate, clean and through a phone-speaker simulation (300-6000 Hz)
  clip            samples at full scale (must be 0)
  pitch_shift_st  pitch difference speed 1.0 vs 1.15 (proves the speed control does not change pitch)
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.signal import welch, butter, sosfilt

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from inthistown.config import load_config, path  # noqa: E402
from inthistown.tts.kokoro_engine import KokoroTTS, write_wav, SR  # noqa: E402
from inthistown.qa_asr import wer, transcribe  # noqa: E402

TEXT = ("In this town, everyone gets a countdown above their head. When it hits zero, you disappear. "
        "My best friend had eighty years left. I had thirty seconds! So I ran. "
        "The doctors saw my timer, and they locked the doors. Why would they do that?")

CANDIDATES = ["am_fenrir", "am_michael", "am_puck", "am_liam", "am_echo", "am_eric", "am_onyx", "am_adam",
              "am_michael:0.5+am_puck:0.5", "am_michael:0.6+am_fenrir:0.4", "am_puck:0.6+am_liam:0.4",
              "am_michael:0.5+am_liam:0.5"]


def f0_track(a, sr=SR):
    frame, hop = 1024, 256
    out = []
    for i in range(0, len(a) - frame, hop):
        x = a[i:i + frame]
        if np.sqrt(np.mean(x ** 2)) < 0.02:
            continue
        x = x - x.mean()
        ac = np.correlate(x, x, "full")[frame - 1:]
        lo, hi = int(sr / 320), int(sr / 65)
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] > 0.45 * ac[0]:
            out.append(sr / k)
    return np.array(out)


def band_db(a, sr, lo, hi, ref=(200, 2500)):
    f, p = welch(a, sr, nperseg=2048)
    e = p[(f >= lo) & (f < hi)].sum()
    r = p[(f >= ref[0]) & (f < ref[1])].sum()
    return 10 * np.log10(e / r + 1e-12)


def phone(a, sr=SR):
    sos = butter(4, [300 / (sr / 2), 6000 / (sr / 2)], "band", output="sos")
    return sosfilt(sos, a).astype(np.float32)


def measure(tts, voice, speed, out):
    tts.set_voice(voice)
    tts.speed = speed
    a, words = tts.synthesize(TEXT, 0.08)
    tag = voice.replace(":", "").replace("+", "_") + f"_{speed:.2f}"
    f = out / f"{tag}.wav"
    write_wav(f, a)
    fp = out / f"{tag}_phone.wav"
    write_wav(fp, phone(a))
    f0 = f0_track(a)
    f0 = f0[(f0 > 60) & (f0 < 320)]
    med = float(np.median(f0)) if len(f0) else 0
    st = 12 * np.log2(f0 / med) if len(f0) else np.zeros(1)
    n = len(TEXT.split())
    return dict(voice=voice, speed=speed, file=f.name, seconds=round(len(a) / SR, 2), wps=round(n / (len(a) / SR), 2),
                pitch_hz=round(med, 1), pitch_var_st=round(float(np.std(st)), 2),
                harsh_db=round(float(band_db(a, SR, 2500, 5000)), 1), sibil_db=round(float(band_db(a, SR, 5000, 10000)), 1),
                clip=int((np.abs(a) >= 0.999).sum()),
                wer=round(wer(TEXT, transcribe(f)), 3), wer_phone=round(wer(TEXT, transcribe(fp)), 3))


def score(r):
    s = 100.0
    s -= 250 * r["wer"] + 150 * r["wer_phone"]
    p = r["pitch_hz"]
    s -= 0 if 100 <= p <= 135 else min(abs(p - 118) / 3, 25)          # medium register
    s -= max(0, r["harsh_db"] + 16) * 3                                # piercing 2.5-5 kHz
    s -= max(0, r["sibil_db"] + 22) * 2                                # hiss
    s -= max(0, 2.0 - r["pitch_var_st"]) * 12                          # monotone narration
    s -= abs(r["wps"] - 3.2) * 15
    s -= 30 if r["clip"] else 0
    return round(s, 1)


def main():
    cfg = load_config()
    out = path("output/voice_test")
    out.mkdir(parents=True, exist_ok=True)
    tts = KokoroTTS(path(cfg["tts"]["model_dir"]), "am_michael", 1.0)
    rows = []
    for v in CANDIDATES:
        for sp in (1.0, 1.15):
            t = time.time()
            r = measure(tts, v, sp, out)
            r["score"] = score(r)
            r["synth_s"] = round(time.time() - t, 1)
            rows.append(r)
            print(json.dumps(r), flush=True)
    # speed must not change pitch (Kokoro's speed scales phoneme durations inside the model)
    for v in CANDIDATES:
        a = next(r for r in rows if r["voice"] == v and r["speed"] == 1.0)
        b = next(r for r in rows if r["voice"] == v and r["speed"] == 1.15)
        a["pitch_shift_st"] = b["pitch_shift_st"] = round(12 * np.log2(b["pitch_hz"] / a["pitch_hz"]), 2)
    rows.sort(key=lambda r: -r["score"])
    (out / "report.json").write_text(json.dumps(rows, indent=2))
    md = ["| rank | voice | speed | score | pitch Hz | var st | harsh dB | sibil dB | w/s | WER | WER phone |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        md.append(f"| {i} | {r['voice']} | {r['speed']} | {r['score']} | {r['pitch_hz']} | {r['pitch_var_st']} | "
                  f"{r['harsh_db']} | {r['sibil_db']} | {r['wps']} | {r['wer']} | {r['wer_phone']} |")
    (out / "report.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
