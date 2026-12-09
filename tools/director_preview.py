"""Draft renders of a directed (V5) production: single frames or short clips with the game UI and
colour grading composited, without running the whole pipeline.

    .venv/bin/python tools/director_preview.py output/<ID> --times 1.0 3.2 7.5      # test images
    .venv/bin/python tools/director_preview.py output/<ID> --range 14.0 17.0 --every 4 --clip
    options: --scale 0.4 (render size), --out <dir> (default output/<ID>/preview), --workers 2

The production folder needs story.json + words.json (after the TTS step).  The plan is rebuilt from
the direction script every run, so script edits show up immediately.  Output: one JPG per frame
(UI composited), sheet.jpg (labelled contact sheet), clip.mp4 for --clip (30 fps, no audio),
plan_issues.txt (interaction misses, subject visibility).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from inthistown.config import for_story, load_config, path  # noqa: E402
from inthistown.direct.director import plan_directed  # noqa: E402
from inthistown.ui_game import draw_ui, grade  # noqa: E402
from inthistown.world.faces import STYLES, build_atlases  # noqa: E402


def build_plan(prod: Path, out: Path, scale: float):
    story = json.loads((prod / "story.json").read_text())
    cfg = for_story(load_config(), story)          # /world films: 45-60 s limits from [formats.world]
    words = json.loads((prod / "words.json").read_text())
    fdir = path(cfg["paths"]["cache_dir"]) / "faces"
    for s in STYLES:
        build_atlases(s, fdir)
    res = plan_directed(story, words["words"], words["duration"], cfg, fdir)
    res["scene"]["render"]["scale"] = scale
    out.mkdir(parents=True, exist_ok=True)
    (out / "scene.json").write_text(json.dumps(res["scene"]))
    np.savez_compressed(out / "anim.npz", **res["anim"])
    return res


def render(out: Path, frames: list[int], workers: int):
    fdir = out / "frames"
    fdir.mkdir(exist_ok=True)
    # a re-plan may move anything: never reuse stale draft frames
    for f in frames:
        (fdir / f"{f:05d}.jpg").unlink(missing_ok=True)
    env = dict(os.environ, ITT_RENDER_LOG=str(out / "render.log"))
    for attempt in range(8):                 # GPU device loss: the worker exits, restart with the rest
        left = [f for f in frames if not (fdir / f"{f:05d}.jpg").exists()]
        if not left:
            break
        k = max(1, min(workers, len(left)))
        procs = []
        for ch in [left[i::k] for i in range(k)]:
            ch = sorted(ch)
            cmd = [sys.executable, "-m", "inthistown.render.blender_scene", str(out / "scene.json"),
                   str(out / "anim.npz"), str(fdir), str(ch[0]), str(ch[-1]), ",".join(map(str, ch))]
            procs.append(subprocess.Popen(cmd, cwd=str(ROOT), stdout=open(out / "render.log", "a"),
                                          stderr=subprocess.STDOUT, env=env))
        for p in procs:
            p.wait()
    return fdir


def compose(res, fdir: Path, f: int, W=1080, H=1920):
    fps = res["frames"] / res["duration"]
    t = f / fps
    im = Image.open(fdir / f"{f:05d}.jpg").convert("RGB").resize((W, H), Image.LANCZOS)
    g = dict(sat=1.16, contrast=1.06, warmth=0.0, bloom=0.22)
    for o in res["overlays"]:
        if o["type"] == "grade" and o["t0"] <= t < o["t1"]:
            g.update({k: o[k] for k in ("sat", "contrast", "warmth", "bloom", "lift") if k in o})
    canvas = Image.fromarray(grade(np.asarray(im), **g)).convert("RGBA")
    draw_ui(canvas, [o for o in res["overlays"] if o["type"].startswith("ui_")], t)
    return canvas.convert("RGB")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prod")
    ap.add_argument("--times", type=float, nargs="*")
    ap.add_argument("--range", type=float, nargs=2)
    ap.add_argument("--every", type=int, default=6, help="frame step inside --range")
    ap.add_argument("--clip", action="store_true")
    ap.add_argument("--scale", type=float, default=0.4)
    ap.add_argument("--workers", type=int, default=1)   # 4 GB GPUs lose the device with 2 big scenes
    ap.add_argument("--out")
    ap.add_argument("--no-render", action="store_true", help="only rebuild the plan and print issues")
    a = ap.parse_args()
    prod = Path(a.prod)
    out = (Path(a.out) if a.out else prod / "preview").resolve()   # Blender needs absolute paths
    res = build_plan(prod, out, a.scale)
    fps = res["frames"] / res["duration"]
    lines = [f"duration {res['duration']:.2f}s frames {res['frames']}"]
    lines += [f"ISSUE {i}" for i in res["issues"]]
    lines += [f"interaction {e['kind']:<14} {e['actor']:<8} t={e['t']:<7} miss={e['error']}" for e in
              res["interactions"]]
    lines += [f"shot {k:2d} {s['f0'] / fps:6.2f}-{s['f1'] / fps:6.2f} {s['kind']:<6} {s['name']:<22} "
              f"visible={s['subject_visible']}" for k, s in enumerate(res["shots"])]
    lines.append(json.dumps(res["dynamics"]))
    (out / "plan_issues.txt").write_text("\n".join(lines))
    print("\n".join(lines))
    if a.no_render:
        return
    if a.range:
        frames = list(range(int(a.range[0] * fps), int(a.range[1] * fps) + 1, a.every))
    else:
        frames = [min(res["frames"] - 1, int(round(t * fps))) for t in (a.times or [])]
    frames = sorted(set(frames))
    if not frames:
        return
    fdir = render(out, frames, a.workers)
    imgs = []
    for f in frames:
        if not (fdir / f"{f:05d}.jpg").exists():
            print("missing frame", f, "(see render.log)")
            continue
        im = compose(res, fdir, f)
        im.save(out / f"ui_{f:05d}.jpg", quality=88)
        imgs.append((f, im))
    if not imgs:
        return
    tw, th = 270, 480
    cols = min(6, len(imgs))
    rows = (len(imgs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * (th + 22)), (12, 12, 16))
    d = ImageDraw.Draw(sheet)
    for i, (f, im) in enumerate(imgs):
        x, y = (i % cols) * tw, (i // cols) * (th + 22)
        sheet.paste(im.resize((tw, th)), (x, y + 22))
        d.text((x + 4, y + 4), f"f{f}  {f / fps:.2f}s", fill=(255, 220, 0))
    sheet.save(out / "sheet.jpg", quality=88)
    if a.clip and len(imgs) > 1:
        from inthistown.compositor import ffmpeg_exe
        rate = fps / a.every
        cmd = [ffmpeg_exe(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "540x960",
               "-r", f"{rate:.3f}", "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(out / "clip.mp4")]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for _, im in imgs:
            p.stdin.write(im.resize((540, 960)).tobytes())
        p.stdin.close()
        p.wait()
    print("sheet:", out / "sheet.jpg")


if __name__ == "__main__":
    main()
