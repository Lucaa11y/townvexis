"""Cleanup after Luca says "hochgeladen" (standing rule since 2026-12-08).

    .venv/bin/python tools/cleanup_after_upload.py output/<ID> [--package DIR] [--delete]

Without --delete it only LISTS what would go and how much space it frees.  It removes everything of
one production that a later video does not need:
  * output/<ID>/: rendered frames, preview frames, archived/aborted renders, audio stems and mix,
    final.mp4 (only if a package copy of the video exists), render pids/logs, caches
  * output/voice_lab_v2/, output/voice_compare/, output/night_preview/ style test folders (--tests)
  * inside the package folder (--package): the 720p viewing copy and voice.wav are kept, the preview
    image goes (the uploaded video, texts, thumbnail and reports stay)
It KEEPS: the voice (K4 config, assets/audio/stimme reference WAVs, Kokoro models, E:\\TownVexis-engines),
code, config, data/stories/*.json, data/inthistown.sqlite (used-stories DB: originality check),
models, assets, docs (story.json/words.json/plan.json/qa.json of the production stay as small records).
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEEP = {"story.json", "words.json", "plan.json", "qa.json", "metadata.json", "state.json", "mix.json"}
TEST_DIRS = ["voice_lab_v2", "voice_compare", "night_preview", "nc_scaled"]


def size(p: Path) -> int:
    if p.is_file():
        return p.stat().st_size
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file())


def plan_cleanup(prod: Path, package: Path | None, tests: bool) -> list[Path]:
    victims: list[Path] = []
    if prod.exists():
        has_copy = package is not None and any(package.glob("*.mp4"))
        for p in sorted(prod.iterdir()):
            if p.name in KEEP:
                continue
            if p.name == "final.mp4" and not has_copy:
                continue                      # never delete the only copy of the video
            victims.append(p)
    if package is not None and package.exists():
        for name in ("shots_preview.jpg",):          # voice.wav stays (Luca: "die Stimme brauchen wir noch")
            if (package / name).exists():
                victims.append(package / name)
    if tests:
        for d in TEST_DIRS:
            if (ROOT / "output" / d).exists():
                victims.append(ROOT / "output" / d)
    return victims


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prod")
    ap.add_argument("--package")
    ap.add_argument("--tests", action="store_true", help="also remove voice/preview test folders in output/")
    ap.add_argument("--delete", action="store_true")
    a = ap.parse_args()
    prod = Path(a.prod)
    pkg = Path(a.package) if a.package else None
    victims = plan_cleanup(prod, pkg, a.tests)
    total = 0
    for v in victims:
        s = size(v)
        total += s
        print(f"{s / 1e6:9.1f} MB  {v}")
    print(f"{total / 1e6:9.1f} MB  total ({len(victims)} entries)")
    if not a.delete:
        print("dry run - nothing deleted (add --delete)")
        return
    for v in victims:
        if v.is_dir():
            shutil.rmtree(v, ignore_errors=True)
        else:
            v.unlink(missing_ok=True)
    left = [v for v in victims if v.exists()]
    print(f"deleted {len(victims) - len(left)} entries, {len(left)} could not be removed")
    if left:
        print("\n".join(str(v) for v in left))
        sys.exit(1)


if __name__ == "__main__":
    main()
