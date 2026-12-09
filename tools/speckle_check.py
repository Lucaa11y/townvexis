"""Black pixel artefact detector ("schwarze Punkte", Luca 2026-12-09).

Counts isolated dark specks: pixels (or 1-3 px clusters) that are much darker than the median of their
5x5 neighbourhood while that neighbourhood is bright.  Real edges / outlines are long, not isolated,
so they are excluded by requiring that the dark cluster is tiny (opening by a 3x3 median).
Usage:  python tools/speckle_check.py <video.mp4 | frames_dir> [--every N] [--out dir] [--json report.json]
Also used by the QA (inthistown/qa.py: speckle_scan)."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def grain(arr: np.ndarray) -> float:
    """% of the frame covered by speckle noise on otherwise flat surfaces (shadow / GI sampling noise).
    Calibrated 2026-12-09 on night_chase frame 300: 1 shadow ray = 1.42 %, 4 rays / 16 steps = 0.13 %."""
    y = arr.astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)
    m = ndimage.median_filter(y, size=5)
    noise = ndimage.uniform_filter(np.abs(y - m), 15)
    g = ndimage.gaussian_filter(m, 2)
    edge = np.hypot(ndimage.sobel(g, 0), ndimage.sobel(g, 1))
    flat = ndimage.maximum_filter(edge, 9) < 20
    return float(((noise > 3.0) & flat).mean() * 100)


GRAIN_WARN = 0.4      # % of the frame
GRAIN_FAIL = 0.8


def specks(arr: np.ndarray, drop: float = 70.0, min_bright: float = 70.0) -> np.ndarray:
    """Boolean mask of isolated dark specks in an RGB uint8 frame."""
    y = arr.astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)
    med = ndimage.median_filter(y, size=5)
    dark = (med - y > drop) & (med > min_bright)
    if not dark.any():
        return dark
    lab, n = ndimage.label(dark)
    if n == 0:
        return dark
    sizes = ndimage.sum(dark, lab, index=np.arange(1, n + 1))
    keep = np.zeros(n + 1, bool)
    keep[1:] = sizes <= 6                      # isolated dots only, not outlines
    return keep[lab]


def scan_frames(frames, every=1):
    rows = []
    for i, (name, im) in enumerate(frames):
        if i % every:
            continue
        arr = np.asarray(im.convert("RGB"))
        lab, n = ndimage.label(specks(arr))
        rows.append({"frame": name, "specks": int(n), "grain_pct": round(grain(arr), 3)})
    return rows


def video_frames(mp4: Path, every: int):
    from inthistown.ffmpeg import ffmpeg_exe
    r = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", str(mp4)], capture_output=True, text=True).stderr
    import re
    W, H = map(int, re.search(r", (\d{3,5})x(\d{3,5})", r).groups())
    p = subprocess.Popen([ffmpeg_exe(), "-v", "error", "-i", str(mp4), "-vf", r"select=not(mod(n\,%d))" % every,
                          "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    k = 0
    while True:
        b = p.stdout.read(W * H * 3)
        if len(b) < W * H * 3:
            break
        yield k * every, Image.frombytes("RGB", (W, H), b)
        k += 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--every", type=int, default=10)
    ap.add_argument("--out")
    ap.add_argument("--json")
    a = ap.parse_args()
    src = Path(a.src)
    if src.is_dir():
        fr = ((f.name, Image.open(f)) for f in sorted(src.glob("*.jpg")) + sorted(src.glob("*.png")))
        rows = scan_frames(fr, a.every)
    else:
        rows = []
        for idx, im in video_frames(src, a.every):
            arr = np.asarray(im)
            m = specks(arr)
            n = ndimage.label(m)[1]
            rows.append({"frame": idx, "specks": int(n), "grain_pct": round(grain(arr), 3)})
            if a.out and n >= 20:
                Path(a.out).mkdir(parents=True, exist_ok=True)
                im.save(Path(a.out) / f"f{idx:05d}_{n}.jpg", quality=95)
                vis = np.asarray(im).copy()
                ys, xs = np.nonzero(ndimage.binary_dilation(m, iterations=4))
                vis[ys, xs] = [255, 0, 255]
                Image.fromarray(vis).save(Path(a.out) / f"f{idx:05d}_{n}_mark.jpg", quality=90)
    tot = [r["specks"] for r in rows]
    gr = [r["grain_pct"] for r in rows] or [0.0]
    rep = {"frames": len(rows), "max": max(tot or [0]), "mean": round(float(np.mean(tot or [0])), 2),
           "grain_max_pct": max(gr), "grain_mean_pct": round(float(np.mean(gr)), 3),
           "frames_grain_over_warn": sum(g > GRAIN_WARN for g in gr),
           "worst": sorted(rows, key=lambda r: -r["grain_pct"])[:10]}
    print(json.dumps(rep, indent=1))
    if a.json:
        Path(a.json).write_text(json.dumps({**rep, "rows": rows}, indent=1))


if __name__ == "__main__":
    main()
