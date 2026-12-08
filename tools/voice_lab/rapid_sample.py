"""Voice samples with the production chain (tts/rapid_take.py) and config [tts.rapid]: one take, then every
polish variant applied to that same take, so the comparison is only the filter.

    .venv/bin/python tools/voice_lab/rapid_sample.py data/stories/<id>.json OUT_DIR [polish names ...]
"""
import json
import subprocess
import sys
from pathlib import Path

import soundfile as sf

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from inthistown.config import load_config            # noqa: E402
from inthistown.tts import rapid as R                 # noqa: E402
from inthistown.tts import rapid_take as RT           # noqa: E402

story = json.load(open(sys.argv[1], encoding="utf-8"))
out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
names = sys.argv[3:] or ["none", "natural", "warm"]
text = " ".join(b["text"] for b in story["beats"])
cfg = load_config()
cfg["tts"]["rapid"] = dict(cfg["tts"]["rapid"], polish=None)
a, info = RT.generate(cfg, text, story.get("stress"))
report = {"text": text, "info": info, "variants": {}}
for n in names:
    x = a if n == "none" else R.level(RT.polish(a, RT.SR, RT.POLISH.get(n, n)))
    w = out / f"{n}.wav"
    sf.write(w, x, RT.SR, subtype="PCM_16")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(w), "-b:a", "160k", str(out / f"{n}.mp3")], check=True)
    report["variants"][n] = R.measure(x, RT.SR, text)
json.dump(report, open(out / "report.json", "w"), indent=2)
print(json.dumps(report["variants"], indent=1))
print(json.dumps(info.get("post"), indent=1))
