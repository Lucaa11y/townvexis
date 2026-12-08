"""Pause statistics of a narration track (what a listener hears as 'choppy' or 'run together').

Usage: .venv/bin/python tools/voice_pauses.py output/<ID> [output/<ID2> ...]
       (a directory with voice.wav + words.json)

Measures real silence with ffmpeg silencedetect (-40 dB, >= 0.15 s). The gaps in words.json are
not usable for this: Kokoro's word end times include the silence after a word.
Target corridor (user feedback 2026-12-08): typical sentence pause 0.25-0.4 s, no pause > 0.6 s.
"""
import json
import re
import subprocess
import sys

import numpy as np


def stats(d: str) -> str:
    wav = f"{d}/voice.wav"
    ws = json.load(open(f"{d}/words.json"))["words"]
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", wav, "-af",
                          "silencedetect=n=-40dB:d=0.15", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", err)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                "csv=p=0", wav], capture_output=True, text=True).stdout)
    if len(en) < len(st):
        en.append(dur)
    sil = list(zip(st, en))
    inner = [s for s in sil if s[0] >= 0.05 and s[1] <= dur - 0.05]
    d_ = [b - a for a, b in inner]

    def before(t):
        p = [w for w in ws if w["start"] <= t + 0.02]
        return p[-1]["text"] if p else ""

    sent = [b - a for a, b in inner if before(a)[-1:] in ".!?"]
    speech = dur - sum(b - a for a, b in sil)
    if not d_:
        return f"{d}: {dur:.2f} s, no pauses >= 0.15 s"
    i = int(np.argmax(d_))
    return (f"{d}: length {dur:.2f} s | pauses {len(d_)} sum {sum(d_):.2f} s | >=0.4 s {sum(x >= 0.4 for x in d_)}"
            f" | >0.6 s {sum(x > 0.6 for x in d_)} | longest {max(d_):.2f} s after '{before(inner[i][0])}'"
            f" | sentence pause median {np.median(sent) if sent else 0:.2f} s"
            f" | {len(ws) / speech:.2f} words/s without pauses")


if __name__ == "__main__":
    for arg in sys.argv[1:] or ["."]:
        print(stats(arg.rstrip("/")))
