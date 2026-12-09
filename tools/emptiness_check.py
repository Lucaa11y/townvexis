"""Empty-area detector (WorldVexis V5 rule 7: KEINE GROSSEN FREIEN FLAECHEN).

A frame is cut into 24x24-px cells.  A cell is "empty" when it is flat (low luminance spread, no edges)
- a bare ground plate, a single-colour wall or floor.  The largest 4-connected blob of empty cells
below the top 30 % of the frame (sky and the sky ocean are allowed to be open, they are judged by eye)
is reported as a share of the whole frame.  Subtitles and UI are drawn later, so run it on raw renders
or accept that a caption word breaks a blob.
Usage: python tools/emptiness_check.py <video.mp4 | frames_dir> [--every N] [--json out.json]"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

CELL = 24
TOP_SKIP = 0.30
EMPTY_WARN = 0.25      # share of the frame: listed for an eye check (floors and roads are legit)
EMPTY_FAIL = 0.40


def empty_share(arr: np.ndarray) -> tuple[float, np.ndarray]:
    y = arr.astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)
    H, W = y.shape
    h, w = H // CELL, W // CELL
    c = y[:h * CELL, :w * CELL].reshape(h, CELL, w, CELL)
    sd = c.std(axis=(1, 3))
    g = np.hypot(ndimage.sobel(y, 0), ndimage.sobel(y, 1))[:h * CELL, :w * CELL].reshape(h, CELL, w, CELL)
    edges = (g > 40).mean(axis=(1, 3))
    empty = (sd < 4.5) & (edges < 0.01)
    empty[: int(h * TOP_SKIP)] = False
    lab, n = ndimage.label(empty)
    if n == 0:
        return 0.0, empty
    sizes = ndimage.sum(empty, lab, index=np.arange(1, n + 1))
    k = int(np.argmax(sizes)) + 1
    return float(sizes.max() / (h * w)), lab == k


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--every", type=int, default=30)
    ap.add_argument("--json")
    ap.add_argument("--out")
    a = ap.parse_args()
    src = Path(a.src)
    if src.is_dir():
        fr = [(f.name, Image.open(f).convert("RGB")) for f in sorted(src.glob("*.jpg")) + sorted(src.glob("*.png"))]
        fr = fr[::a.every]
    else:
        from speckle_check import video_frames
        fr = list(video_frames(src, a.every))
    rows = []
    for name, im in fr:
        arr = np.asarray(im)
        s, m = empty_share(arr)
        rows.append({"frame": name, "empty_share": round(s, 3)})
        if a.out and s > EMPTY_WARN:
            Path(a.out).mkdir(parents=True, exist_ok=True)
            vis = arr.copy()
            big = np.kron(m, np.ones((CELL, CELL), bool))
            sub = vis[:big.shape[0], :big.shape[1]]
            sub[big] = (sub[big] * 0.5 + np.array([255, 0, 255]) * 0.5).astype(np.uint8)
            Image.fromarray(vis).save(Path(a.out) / f"empty_{name}_{int(s * 100)}.jpg", quality=85)
    sh = [r["empty_share"] for r in rows] or [0]
    rep = {"frames": len(rows), "max": max(sh), "mean": round(float(np.mean(sh)), 3),
           "frames_over_warn": sum(s > EMPTY_WARN for s in sh),
           "worst": sorted(rows, key=lambda r: -r["empty_share"])[:8]}
    print(json.dumps(rep, indent=1))
    if a.json:
        Path(a.json).write_text(json.dumps({**rep, "rows": rows}, indent=1))


if __name__ == "__main__":
    main()
