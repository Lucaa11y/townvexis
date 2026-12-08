"""Output package of a finished production (masterplan V2.0, output section) - never uploads anything.

    .venv/bin/python tools/world_package.py output/<ID> [--name in_this_world_night_is_chasing_humanity]
                                                          [--dest DIR]

Creates <dest>/<YYYY-MM-DD_HHMM>_<name>_vN/ (N = first free version, older packages are never
overwritten) with:
  <name>_vN.mp4          the video (copy of final.mp4)
  script.txt             narration as spoken (display text)
  title.txt / description.txt / hashtags.txt
  thumbnail.jpg          frame of the big moment (retention plan), 1080x1920
  scene_plan.json        shots with times + beats
  retention_plan.json    retention moments re-timed from the real word times, with pass/fail
  quality_report.json    qa.json + measured loudness / true peak + voice measurement
  production_info.json   ids, git commit, voice, render settings, durations
  contact_sheet.jpg, shots_preview.jpg, voice.wav (TTS take)
Missing inputs are listed in production_info.json["missing"], nothing is invented."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from inthistown.config import load_config  # noqa: E402
from inthistown.metadata import build  # noqa: E402
from inthistown.story.world_engine import retention_check  # noqa: E402


def _j(p: Path):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def loudness(mp4: Path) -> dict:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(mp4), "-af", "ebur128=peak=true",
                        "-f", "null", "-"], capture_output=True, text=True)
    s = r.stderr
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", s)
    tp = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", s)
    return {"integrated_lufs": float(i[-1]) if i else None, "true_peak_dbtp": float(tp[-1]) if tp else None}


def probe(mp4: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,r_frame_rate:format=duration",
                        "-of", "json", str(mp4)], capture_output=True, text=True)
    try:
        d = json.loads(r.stdout)
    except Exception:
        return {}
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), {})
    return {"width": v.get("width"), "height": v.get("height"), "fps": v.get("r_frame_rate"),
            "seconds": round(float(d.get("format", {}).get("duration", 0)), 3)}


def git_sha() -> str | None:
    r = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    return r.stdout.strip() or None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prod")
    ap.add_argument("--name")
    ap.add_argument("--dest", default=str(ROOT / "output" / "packages"))
    a = ap.parse_args()
    prod = Path(a.prod)
    story = _j(prod / "story.json")
    words = _j(prod / "words.json")
    plan = _j(prod / "plan.json")
    qa = _j(prod / "qa.json")
    if story is None or not (prod / "final.mp4").exists():
        sys.exit(f"{prod}: story.json or final.mp4 missing - finish the production first")
    fmt = "in_this_world" if story.get("format") == "world" else "in_this_town"
    name = a.name or f"{fmt}_" + re.sub(r"[^a-z0-9]+", "_", story.get("title", story["id"]).lower()).strip("_")
    dest_root = Path(a.dest)
    dest_root.mkdir(parents=True, exist_ok=True)
    n = 1
    while list(dest_root.glob(f"*_{name}_v{n}")) or list(dest_root.glob(f"*/{name}_v{n}.mp4")):
        n += 1
    out = dest_root / f"{time.strftime('%Y-%m-%d_%H%M')}_{name}_v{n}"
    out.mkdir()
    missing = []
    video = out / f"{name}_v{n}.mp4"
    shutil.copy2(prod / "final.mp4", video)

    text = " ".join(b["text"] for b in story["beats"])
    (out / "script.txt").write_text(text + "\n", encoding="utf-8")
    meta = build(story)
    (out / "title.txt").write_text(meta["title"] + "\n", encoding="utf-8")
    (out / "description.txt").write_text(meta["description"] + "\n", encoding="utf-8")
    (out / "upload_notes.txt").write_text("Manual upload only.\n" + "\n".join(f"- {n}" for n in meta["policy_notes"])
                                          + "\n", encoding="utf-8")
    (out / "hashtags.txt").write_text(" ".join(meta["hashtags"]) + "\n", encoding="utf-8")

    ret = retention_check(story, words["words"] if words else None)
    (out / "retention_plan.json").write_text(json.dumps(ret, indent=2, ensure_ascii=False), encoding="utf-8")
    big = next((m for m in ret.get("moments", []) if m.get("kind") == "big_moment"), None)
    t_thumb = float(big["t"]) + 0.6 if big and big.get("t") is not None else 0.5
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t_thumb:.2f}", "-i", str(video),
                        "-frames:v", "1", "-q:v", "2", str(out / "thumbnail.jpg")])
    if r.returncode != 0 or not (out / "thumbnail.jpg").exists():
        missing.append("thumbnail.jpg (no frame at the big moment)")

    if plan:
        fps = load_config()["video"]["fps"]
        shots = [{"name": s.get("name"), "kind": s.get("kind"), "subject": s.get("subject"), "beat": s.get("beat"),
                  "start_s": round(s["f0"] / fps, 2) if "f0" in s else None,
                  "end_s": round(s["f1"] / fps, 2) if "f1" in s else None} for s in plan.get("shots", [])]
        (out / "scene_plan.json").write_text(json.dumps({"shots": shots, "beats": story["beats"],
                                                         "duration": plan.get("duration")}, indent=2,
                                                        ensure_ascii=False), encoding="utf-8")
    else:
        missing.append("scene_plan.json (plan.json missing)")

    quality = {"qa": qa, "loudness": loudness(video), "video": probe(video),
               "voice": (words or {}).get("voice_measure"),
               "note": "Measured values. Human checks (look/listen) are listed in qa['checks'] with status 'human'."}
    if qa is None:
        missing.append("qa.json")
    (out / "quality_report.json").write_text(json.dumps(quality, indent=2, ensure_ascii=False), encoding="utf-8")

    for f in ("contact_sheet.jpg", "shots_preview.jpg", "voice.wav"):
        if (prod / f).exists():
            shutil.copy2(prod / f, out / f)
        else:
            missing.append(f)
    cfg = load_config()
    info = {"production_id": prod.name, "story_id": story["id"], "format": story.get("format", "town"),
            "title": story.get("title"), "git_commit": git_sha(), "created": time.strftime("%Y-%m-%d %H:%M"),
            "video_file": video.name, "voice": {k: cfg["tts"].get(k) for k in ("engine", "voice", "profile",
                                                                                "target_wpm", "emphasis")},
            "voice_speed_used": (words or {}).get("speed"), "narration_seconds": (words or {}).get("duration"),
            "render": {k: cfg["render"].get(k) for k in ("engine", "samples", "workers") if k in cfg["render"]},
            "video": cfg["video"], "missing": missing, "uploaded": False}
    (out / "production_info.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    print(out)
    if missing:
        print("missing:", ", ".join(missing))


if __name__ == "__main__":
    main()
