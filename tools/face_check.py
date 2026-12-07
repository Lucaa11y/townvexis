"""Render real close-ups of every character of a production from several angles and with several
expressions, and put them on one contact sheet (face_check.jpg).

Usage:  python tools/face_check.py <production dir> [out.jpg]

Uses the production's own scene.json (same character builder, same face atlas, same renderer as the
video), with a synthetic animation: characters stand in a row, the camera visits each head from
front, +-35 deg and +-70 deg, alternating neutral / talking / shocked expressions. Used to verify the
face fix (no seam line, no atlas bleeding, no overlapping features) for every future character look.
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

ANGLES = (0, 35, -35, 70, -70)
# (eyes cell, mouth cell) pairs from the 4x4 atlases: neutral, smile/talk, shocked
EXPR = ((0, 0), (4, 5), (5, 7))


def main():
    prod = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else prod / "face_check.jpg"
    spec = json.loads((prod / "scene.json").read_text(encoding="utf-8"))
    anim = dict(np.load(prod / "anim.npz"))
    chars = anim["chars"]
    C = chars.shape[0]
    li = anim["loc_index"]
    # a stage spot: where the first character stands in the first location
    f_on = next(f for f in range(chars.shape[1]) if chars[0, f, 2] > -100 and li[f] == li[0])
    base = chars[0, f_on].copy()
    loc0 = int(li[f_on])
    spec["fx"] = []
    spec["render"] = dict(spec["render"], width=540, height=960)
    frames = []
    pos = []
    for ci in range(C):
        p = base.copy()
        p[0] = base[0]
        p[2] = base[2]
        p[3] = 0.0                      # facing -y (towards the camera side)
        p[4:15] = 0
        p[17] = 0
        pos.append(p)
    scales = [c["look"]["scale"] for c in spec["characters"]]
    for ci in range(C):
        for k, ang in enumerate(ANGLES):
            frames.append((ci, ang, EXPR[k % len(EXPR)]))
    F = len(frames)
    ch = np.zeros((C, F, chars.shape[2]), np.float32)
    cam = np.zeros((F, 8), np.float32)
    for f, (ci, ang, (ey, mo)) in enumerate(frames):
        for cj in range(C):
            ch[cj, f] = pos[cj]
            if cj != ci:
                ch[cj, f, 2] = -300.0      # only the inspected character is on stage
        ch[ci, f, 15], ch[ci, f, 16] = ey, mo
        hx, hy, hz = pos[ci][0], pos[ci][1], pos[ci][2] + 4.7 * scales[ci]
        a = math.radians(ang)
        d = 3.4 * scales[ci]
        cam[f] = (hx + math.sin(a) * d, hy - math.cos(a) * d, hz + 0.25, hx, hy, hz, 50, 0)
    env = np.tile(anim["env"][f_on], (F, 1))
    tmp = prod / "_face_check"
    tmp.mkdir(exist_ok=True)
    import shutil
    shutil.rmtree(tmp)
    tmp.mkdir()
    (tmp / "scene.json").write_text(json.dumps(spec), encoding="utf-8")
    np.savez(tmp / "anim.npz", chars=ch, camera=cam, env=env, loc_index=np.full(F, loc0, np.int16))
    subprocess.run([sys.executable, "-m", "inthistown.render.blender_scene", str(tmp / "scene.json"),
                    str(tmp / "anim.npz"), str(tmp / "frames")], cwd=str(ROOT), check=True)
    ims = sorted((tmp / "frames").glob("*.jpg"))
    cols = len(ANGLES)
    tw, th = 270, 300
    sheet = Image.new("RGB", (cols * tw, C * (th + 22)), (12, 12, 16))
    d = ImageDraw.Draw(sheet)
    for f, fp in enumerate(ims):
        ci, ang, _ = frames[f]
        im = Image.open(fp)
        w, h = im.size
        im = im.crop((0, int(h * 0.22), w, int(h * 0.22) + int(w * th / tw))).resize((tw, th))
        x, y = (f % cols) * tw, ci * (th + 22)
        sheet.paste(im, (x, y + 22))
        d.text((x + 4, y + 4), f"{spec['characters'][ci]['id']} {ang:+d} deg", fill=(255, 220, 80))
    sheet.save(out, quality=90)
    print(out)


if __name__ == "__main__":
    main()
