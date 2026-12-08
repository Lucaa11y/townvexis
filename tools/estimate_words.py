"""Planning-only word timings for a story BEFORE the real TTS take exists (e.g. in a cloud session without
the Kokoro model).  Marked "estimated": true; the production always re-times from the real narration.

    .venv/bin/python tools/estimate_words.py data/stories/<id>.json output/<preview_dir> [--wps 3.2]
"""
import argparse
import json
import re
import shutil
from pathlib import Path


def syllables(w):
    w = re.sub(r"[^a-z]", "", w.lower())
    return max(1, len(re.findall(r"[aeiouy]+", w)) - (1 if w.endswith("e") and len(w) > 3 else 0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("story")
    ap.add_argument("out")
    ap.add_argument("--wps", type=float, default=3.2)
    a = ap.parse_args()
    st = json.loads(Path(a.story).read_text(encoding="utf-8"))
    words = [w for b in st["beats"] for w in b["text"].split()]
    syl = [syllables(w) for w in words]
    speech = len(words) / a.wps
    per = speech / sum(syl)
    t, out = 0.0, []
    for w, s in zip(words, syl):
        d = s * per
        out.append({"text": w, "start": round(t, 3), "end": round(t + d, 3)})
        t += d
        if w.endswith("..."):
            t += 0.36
        elif w[-1] in ".!?":
            t += 0.2
        elif w[-1] in ",;:":
            t += 0.06
    o = Path(a.out)
    o.mkdir(parents=True, exist_ok=True)
    shutil.copy(a.story, o / "story.json")
    (o / "words.json").write_text(json.dumps({"words": out, "duration": round(t - 0.2, 3), "estimated": True}, indent=1))
    print(f"{len(words)} words, ~{t - 0.2:.1f} s (estimated)")


if __name__ == "__main__":
    main()
