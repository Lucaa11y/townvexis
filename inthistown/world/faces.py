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
STYLES = ["classic", "grin", "lashes", "stern", "smug", "chill", "freckles", "baby"]
# V5: classic Roblox proportions - small oval eyes closer together (the V4 eyes were "cartoon" sized).
# Glasses in the renderer are fitted to EYE_DX / EYE_V.
EYE_DX = 0.13          # eye centres at u = 0.5 -+ EYE_DX
EYE_V = 0.53           # eye centre height (v, from the bottom of the cell)
EYE_W, EYE_H = 15, 24  # half width / half height of a neutral eye (px at 256 per cell)

ATLAS_VERSION = "v5"   # part of the cached atlas file name: a drawing change rebuilds the atlases
S = 2            # supersampling
CELL = 256 * S
BLACK = (20, 20, 24, 255)
WHITE = (255, 255, 255, 255)


def _cell_origin(i):
    return (i % 4) * CELL, (i // 4) * CELL


def _eye(d: ImageDraw.ImageDraw, cx, cy, state, style, side):
    w, h = EYE_W * S, EYE_H * S
    if style == "lashes":
        w, h = (EYE_W + 1) * S, (EYE_H + 2) * S
    if style == "baby":
        w, h = (EYE_W + 2) * S, (EYE_H - 2) * S
    if style == "chill" and state in ("neutral", "determined", "thinking", "look_left", "look_right"):
        # half-closed lids: relaxed, slightly bored look
        d.chord([cx - w, cy - h, cx + w, cy + h], 0, 180, fill=BLACK)
        d.line([cx - w - 2 * S, cy, cx + w + 2 * S, cy], fill=BLACK, width=5 * S)
        return
    if state in ("closed", "sleepy"):
        y = cy + (6 * S if state == "sleepy" else 0)
        d.arc([cx - w - 2 * S, y - 10 * S, cx + w + 2 * S, y + 10 * S], 200, 340, fill=BLACK, width=6 * S)
        return
    if state == "happy":
        d.arc([cx - w - 2 * S, cy - 6 * S, cx + w + 2 * S, cy + 22 * S], 200, 340, fill=BLACK, width=7 * S)
        return
    if state == "dead":
        k = 13 * S
        d.line([cx - k, cy - k, cx + k, cy + k], fill=BLACK, width=6 * S)
        d.line([cx - k, cy + k, cx + k, cy - k], fill=BLACK, width=6 * S)
        return
    if state == "money":
        d.ellipse([cx - w, cy - h, cx + w, cy + h], fill=(40, 170, 70, 255))
        d.text((cx - 8 * S, cy - 18 * S), "$", fill=WHITE, font=_font(30 * S))
        return
    if state == "surprised":
        w, h = w + 4 * S, h + 4 * S
    if state == "scared":
        d.ellipse([cx - w - 4 * S, cy - h - 4 * S, cx + w + 4 * S, cy + h + 4 * S], fill=WHITE,
                  outline=BLACK, width=5 * S)
        d.ellipse([cx - 6 * S, cy - 6 * S, cx + 6 * S, cy + 6 * S], fill=BLACK)
        return
    if state == "angry" or (style == "stern" and state in ("neutral", "determined")):
        h = int(h * 0.8)
    d.ellipse([cx - w, cy - h, cx + w, cy + h], fill=BLACK)
    ox = {"look_left": -6 * S, "look_right": 6 * S, "thinking": 5 * S}.get(state, 0)
    oy = -6 * S if state == "thinking" else 0
    # small catch light (classic Roblox eyes are plain black ovals with one tiny highlight)
    d.ellipse([cx - 8 * S + ox, cy - 15 * S + oy, cx - 1 * S + ox, cy - 6 * S + oy], fill=WHITE)
    if style == "lashes":
        for k in (-1, 0, 1):
            x0 = cx + side * (w - 6 * S) + k * 6 * S * side
            d.line([x0, cy - h + 8 * S, x0 + side * 8 * S, cy - h - 2 * S], fill=BLACK, width=4 * S)
    if state == "crying":
        d.ellipse([cx - 4 * S, cy + h + 2 * S, cx + 8 * S, cy + h + 24 * S], fill=(90, 180, 255, 255))
        d.rectangle([cx - 3 * S, cy + h - 4 * S, cx + 6 * S, cy + h + 12 * S], fill=(90, 180, 255, 255))
    if state == "smug":
        d.rectangle([cx - w - 2 * S, cy - h - 2 * S, cx + w + 2 * S, cy - h * 0.15], fill=(0, 0, 0, 0))
        d.line([cx - w, cy - h * 0.15, cx + w, cy - h * 0.15], fill=BLACK, width=5 * S)


def _brow(d, cx, cy, state, style, side):
    if style in ("classic", "freckles", "baby", "chill") and state in ("neutral", "happy", "closed", "money",
                                                                         "sleepy", "look_left", "look_right"):
        return          # the classic Roblox face has no brows; they only appear for an expression
    y = cy - 38 * S
    L = 18 * S
    tilt = {"angry": 16, "determined": 10, "sad": -14, "crying": -16, "scared": -12, "surprised": 0,
            "thinking": 12 if side > 0 else -4, "smug": 6}.get(state, 4 if style == "stern" else 0)
    lift = {"surprised": -14, "scared": -10, "thinking": -8 if side > 0 else 0}.get(state, 0)
    if state in ("happy", "closed", "dead", "money", "sleepy") and style != "stern":
        lift -= 4
    t = tilt * S * 0.45
    # inner end towards the face centre (side=-1 left eye -> inner end on the right)
    inner = (cx - side * L, y + lift + t)
    outer = (cx + side * L, y + lift - t)
    d.line([inner, outer], fill=BLACK, width=(7 if style in ("stern", "grin") else 5) * S)


def _font(size):
    from PIL import ImageFont
    try:
        return ImageFont.truetype(str(Path(__file__).resolve().parents[2] / "assets/fonts/Inter-Black.otf"), size)
    except Exception:
        return ImageFont.load_default()


def draw_eyes(state: str, style: str) -> Image.Image:
    im = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cy = int(CELL * (1 - EYE_V))
    for side, cx in ((-1, int(CELL * (0.5 - EYE_DX))), (1, int(CELL * (0.5 + EYE_DX)))):
        _eye(d, cx, cy, state, style, side)
        _brow(d, cx, cy, state, style, side)
    if state == "scared":
        d.ellipse([int(CELL * 0.72), int(CELL * 0.3), int(CELL * 0.76), int(CELL * 0.36)],
                  fill=(120, 200, 255, 255))
    if style == "freckles":
        for side in (-1, 1):
            for k, (dx, dy) in enumerate(((10, 52), (22, 56), (16, 64), (28, 48))):
                x = CELL * (0.5 + side * EYE_DX) + side * dx * S
                y = cy + dy * S
                d.ellipse([x - 3 * S, y - 3 * S, x + 3 * S, y + 3 * S], fill=(180, 110, 70, 200))
    if style == "baby":
        for side in (-1, 1):       # rosy cheeks
            x = CELL * (0.5 + side * (EYE_DX + 0.06))
            y = cy + 44 * S
            d.ellipse([x - 16 * S, y - 9 * S, x + 16 * S, y + 9 * S], fill=(255, 130, 140, 110))
    return im


def draw_mouth(state: str, style: str) -> Image.Image:
    im = Image.new("RGBA", (CELL, CELL), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    im2 = Image.new("RGBA", (CELL * 2, CELL * 2), (0, 0, 0, 0))     # drawn 2x, scaled to 0.72
    _draw_mouth(ImageDraw.Draw(im2), state, style)
    k = 0.72
    sm = im2.resize((int(CELL * 2 * k / 2), int(CELL * 2 * k / 2)), Image.LANCZOS)
    # keep the mouth centre (0.5, 0.76) of the original layout at (0.5, 0.70)
    im.alpha_composite(sm, (int(CELL / 2 - sm.width / 2), int(CELL * 0.70 - 0.76 * sm.height)))
    return im


def _draw_mouth(d, state, style):
    S = globals()["S"] * 2
    CELL_ = globals()["CELL"] * 2
    cx, cy = CELL_ // 2, int(CELL_ * 0.76)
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
    if style == "baby" and state in ("smile", "neutral", "closed"):
        pass


def build_atlases(style: str, out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    pe, pm = out_dir / f"face_{style}_{ATLAS_VERSION}_eyes.png", out_dir / f"face_{style}_{ATLAS_VERSION}_mouth.png"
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
