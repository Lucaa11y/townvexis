"""Procedural Roblox-style face atlases (eyes + mouths), drawn with Pillow.

Two 1024x1024 RGBA atlases per face style, 4x4 cells of 256 px:
  eyes atlas  : index = EYES[state]
  mouth atlas : index = MOUTHS[state]
The head shader picks a cell per frame, so expressions and lip sync are just
cell changes.
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

EYES = {"neutral": 0, "happy": 1, "sad": 2, "angry": 3, "surprised": 4, "scared": 5, "closed": 6,
        "thinking": 7, "crying": 8, "smug": 9, "determined": 10, "dead": 11, "money": 12,
        "look_left": 13, "look_right": 14, "sleepy": 15}
MOUTHS = {"smile": 0, "neutral": 1, "talk_small": 2, "talk_big": 3, "o": 4, "laugh": 5, "frown": 6,
          "scream": 7, "smirk": 8, "wavy": 9, "talk_ee": 10, "closed": 11, "grin_teeth": 12,
          "gasp": 13, "sad_open": 14, "tongue": 15}
STYLES = ["classic", "grin", "lashes", "stern", "smug"]

S = 2            # supersampling
CELL = 256 * S
BLACK = (20, 20, 24, 255)
WHITE = (255, 255, 255, 255)


def _cell_origin(i):
    return (i % 4) * CELL, (i // 4) * CELL


def _eye(d: ImageDraw.ImageDraw, cx, cy, state, style, side):
    w, h = 26 * S, 40 * S
    if style == "lashes":
        w, h = 28 * S, 42 * S
    if state in ("closed", "sleepy"):
        y = cy + (6 * S if state == "sleepy" else 0)
        d.arc([cx - w, y - 14 * S, cx + w, y + 14 * S], 200, 340, fill=BLACK, width=7 * S)
        return
    if state == "happy":
        d.arc([cx - w, cy - 8 * S, cx + w, cy + 30 * S], 200, 340, fill=BLACK, width=9 * S)
        return
    if state == "dead":
        k = 18 * S
        d.line([cx - k, cy - k, cx + k, cy + k], fill=BLACK, width=8 * S)
        d.line([cx - k, cy + k, cx + k, cy - k], fill=BLACK, width=8 * S)
        return
    if state == "money":
        d.ellipse([cx - w, cy - h, cx + w, cy + h], fill=(40, 170, 70, 255))
        d.text((cx - 12 * S, cy - 26 * S), "$", fill=WHITE, font=_font(44 * S))
        return
    if state == "surprised":
        w, h = w + 6 * S, h + 6 * S
    if state == "scared":
        d.ellipse([cx - w - 4 * S, cy - h - 4 * S, cx + w + 4 * S, cy + h + 4 * S], fill=WHITE,
                  outline=BLACK, width=5 * S)
        d.ellipse([cx - 8 * S, cy - 8 * S, cx + 8 * S, cy + 8 * S], fill=BLACK)
        return
    if state == "angry" or (style == "stern" and state in ("neutral", "determined")):
        h = int(h * 0.8)
    d.ellipse([cx - w, cy - h, cx + w, cy + h], fill=BLACK)
    ox = {"look_left": -10 * S, "look_right": 10 * S, "thinking": 8 * S}.get(state, 0)
    oy = -10 * S if state == "thinking" else 0
    d.ellipse([cx - 12 * S + ox, cy - 22 * S + oy, cx + 2 * S + ox, cy - 6 * S + oy], fill=WHITE)
    if style == "lashes":
        for k in (-1, 0, 1):
            x0 = cx + side * (w - 6 * S) + k * 6 * S * side
            d.line([x0, cy - h + 10 * S, x0 + side * 10 * S, cy - h - 2 * S], fill=BLACK, width=5 * S)
    if state == "crying":
        d.ellipse([cx - 6 * S, cy + h + 4 * S, cx + 10 * S, cy + h + 34 * S], fill=(90, 180, 255, 255))
        d.rectangle([cx - 4 * S, cy + h - 4 * S, cx + 8 * S, cy + h + 18 * S], fill=(90, 180, 255, 255))
    if state == "smug":
        d.rectangle([cx - w - 2 * S, cy - h - 2 * S, cx + w + 2 * S, cy - h * 0.15], fill=(0, 0, 0, 0))
        d.line([cx - w, cy - h * 0.15, cx + w, cy - h * 0.15], fill=BLACK, width=7 * S)


def _brow(d, cx, cy, state, style, side):
    y = cy - 54 * S
    L = 30 * S
    tilt = {"angry": 16, "determined": 10, "sad": -14, "crying": -16, "scared": -12, "surprised": 0,
            "thinking": 12 if side > 0 else -4, "smug": 6}.get(state, 4 if style == "stern" else 0)
    lift = {"surprised": -14, "scared": -10, "thinking": -8 if side > 0 else 0}.get(state, 0)
    if state in ("happy", "closed", "dead", "money", "sleepy") and style != "stern":
        lift -= 4
    t = tilt * S * 0.7
    # inner end towards the face centre (side=-1 left eye -> inner end on the right)
    inner = (cx - side * L, y + lift + t)
    outer = (cx + side * L, y + lift - t)
    d.line([inner, outer], fill=BLACK, width=(10 if style in ("stern", "grin") else 8) * S)


def _font(size):
    from PIL import ImageFont
    try:
        return ImageFont.truetype(str(Path(__file__).resolve().parents[2] / "assets/fonts/Inter-Black.otf"), size)
    except Exception:
        return ImageFont.load_default()


def draw_eyes(state: str, style: str) -> Image.Image:
    im = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cy = int(CELL * 0.47)
    for side, cx in ((-1, int(CELL * 0.34)), (1, int(CELL * 0.66))):
        _eye(d, cx, cy, state, style, side)
        _brow(d, cx, cy, state, style, side)
    if state == "scared":
        d.ellipse([int(CELL * 0.8), int(CELL * 0.26), int(CELL * 0.86), int(CELL * 0.35)],
                  fill=(120, 200, 255, 255))
    return im


def draw_mouth(state: str, style: str) -> Image.Image:
    im = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, cy = CELL // 2, int(CELL * 0.76)
    w = 46 * S
    if style == "grin" and state == "smile":
        state = "grin_teeth"
    if style == "smug" and state == "smile":
        state = "smirk"
    red = (150, 30, 40, 255)
    if state == "smile":
        d.arc([cx - w, cy - 40 * S, cx + w, cy + 22 * S], 20, 160, fill=BLACK, width=8 * S)
    elif state == "neutral":
        d.line([cx - 26 * S, cy, cx + 26 * S, cy], fill=BLACK, width=8 * S)
    elif state == "closed":
        d.arc([cx - 30 * S, cy - 20 * S, cx + 30 * S, cy + 8 * S], 30, 150, fill=BLACK, width=7 * S)
    elif state == "talk_small":
        d.ellipse([cx - 22 * S, cy - 10 * S, cx + 22 * S, cy + 16 * S], fill=BLACK)
        d.ellipse([cx - 12 * S, cy + 2 * S, cx + 12 * S, cy + 14 * S], fill=red)
    elif state == "talk_big":
        d.ellipse([cx - 30 * S, cy - 18 * S, cx + 30 * S, cy + 30 * S], fill=BLACK)
        d.ellipse([cx - 18 * S, cy + 8 * S, cx + 18 * S, cy + 26 * S], fill=red)
    elif state == "talk_ee":
        d.rounded_rectangle([cx - 36 * S, cy - 10 * S, cx + 36 * S, cy + 14 * S], 10 * S, fill=BLACK)
        d.rectangle([cx - 30 * S, cy - 8 * S, cx + 30 * S, cy - 1 * S], fill=WHITE)
    elif state == "o":
        d.ellipse([cx - 16 * S, cy - 16 * S, cx + 16 * S, cy + 22 * S], fill=BLACK)
    elif state == "gasp":
        d.ellipse([cx - 22 * S, cy - 22 * S, cx + 22 * S, cy + 34 * S], fill=BLACK)
        d.ellipse([cx - 13 * S, cy + 10 * S, cx + 13 * S, cy + 30 * S], fill=red)
    elif state == "laugh":
        d.chord([cx - w, cy - 34 * S, cx + w, cy + 40 * S], 0, 180, fill=BLACK)
        d.rectangle([cx - w + 10 * S, cy + 2 * S, cx + w - 10 * S, cy + 10 * S], fill=WHITE)
        d.ellipse([cx - 20 * S, cy + 16 * S, cx + 20 * S, cy + 36 * S], fill=red)
    elif state == "grin_teeth":
        d.chord([cx - w, cy - 30 * S, cx + w, cy + 30 * S], 0, 180, fill=BLACK)
        d.chord([cx - w + 8 * S, cy - 24 * S, cx + w - 8 * S, cy + 16 * S], 0, 180, fill=WHITE)
        for k in range(-2, 3):
            d.line([cx + k * 14 * S, cy, cx + k * 14 * S, cy + 14 * S], fill=(200, 200, 200, 255), width=2 * S)
    elif state == "frown":
        d.arc([cx - w * 0.8, cy, cx + w * 0.8, cy + 44 * S], 200, 340, fill=BLACK, width=8 * S)
    elif state == "sad_open":
        d.chord([cx - 30 * S, cy - 2 * S, cx + 30 * S, cy + 44 * S], 180, 360, fill=BLACK)
    elif state == "scream":
        d.ellipse([cx - 34 * S, cy - 26 * S, cx + 34 * S, cy + 50 * S], fill=BLACK)
        d.ellipse([cx - 22 * S, cy + 14 * S, cx + 22 * S, cy + 44 * S], fill=red)
        d.rectangle([cx - 20 * S, cy - 22 * S, cx + 20 * S, cy - 14 * S], fill=WHITE)
    elif state == "smirk":
        d.arc([cx - w, cy - 34 * S, cx + w * 0.6, cy + 18 * S], 30, 150, fill=BLACK, width=8 * S)
        d.line([cx + w * 0.2, cy + 10 * S, cx + w * 0.75, cy - 6 * S], fill=BLACK, width=8 * S)
    elif state == "wavy":
        pts = [(cx - 34 * S + i * 4 * S, cy + math.sin(i * 0.9) * 6 * S) for i in range(18)]
        d.line(pts, fill=BLACK, width=7 * S, joint="curve")
    elif state == "tongue":
        d.arc([cx - w, cy - 40 * S, cx + w, cy + 22 * S], 20, 160, fill=BLACK, width=8 * S)
        d.ellipse([cx - 4 * S, cy + 12 * S, cx + 24 * S, cy + 40 * S], fill=(230, 80, 110, 255))
    if style in ("classic", "lashes") and state in ("smile", "laugh"):
        pass
    return im


def build_atlases(style: str, out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    pe, pm = out_dir / f"face_{style}_eyes.png", out_dir / f"face_{style}_mouth.png"
    if pe.exists() and pm.exists():
        return pe, pm
    for kind, table, fn, path in (("eyes", EYES, draw_eyes, pe), ("mouth", MOUTHS, draw_mouth, pm)):
        atlas = Image.new("RGBA", (CELL * 4, CELL * 4), (0, 0, 0, 0))
        for state, idx in table.items():
            atlas.alpha_composite(fn(state, style), _cell_origin(idx))
        atlas = atlas.resize((1024, 1024), Image.LANCZOS)
        atlas.save(path)
    return pe, pm


def cell_offset(idx: int) -> tuple[float, float]:
    """UV offset of a cell (Blender UV origin is bottom-left)."""
    col, row = idx % 4, idx // 4
    return col * 0.25, (3 - row) * 0.25
