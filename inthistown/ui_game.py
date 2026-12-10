"""V5 game UI: an original, reusable "season pass" interface drawn with Pillow.

Visual language (own style, not a copy of any game): dark navy glass panels, a cyan -> violet
neon edge for the free track, gold -> orange for premium, mint green for XP, red for locks and
errors.  Every widget is animated from its own parameters and time (pop-in with overshoot,
counters, filling bars, shakes, sweeps, bursts) - nothing is a static picture.

Widgets (overlay "type" = "ui_" + name), see draw_ui():
  level_badge  anchored "LV 12" badge with a mini XP bar (levels can change over time)
  lock_tag     anchored lock + "LV 5 REQUIRED", shakes/flashes red at deny times
  xp_pop       anchored floating "+50 XP"
  xp_bar       top HUD: level circle + XP bar driven by keys [(t, level, fraction)]
  level_up     big "LEVEL UP" burst with the new level
  bp_panel     battle pass track (free + premium rows, locked / unlocked rewards, premium unlock)
  purchase     premium purchase dialog with button press and unlock
  quest_board  anchored quest list with ticking checkboxes and +XP
  toast        slide-in notification ("QUEST COMPLETE", "REWARD UNLOCKED")
  reward       reward reveal (rays, rarity, name, icon)
  countdown    big season countdown that reaches 0
  season       "SEASON 2" / "NEW SEASON" banner
  reset        level counter rolling 100 -> 1 with rewards being re-locked
  notify       anchored quest notification above a head ("LEVEL 1 / NEW QUEST / ...")
  tag          anchored pill label
  points       top HUD counter with rolling number and +N chips (V6)
  stat_panel   upgrade screen: stat rows with filling bars, danger row, pressable button (V6)
  dialog       generic game dialog: title, timed lines, buttons (locked / pressed), stamp (V6)
  bubble       anchored comic speech bubble with speaker chip (V7)
  toggle       settings switch OFF -> ON (V7)
  map          minimap with animated route and pulsing pin (V7)
  banner       full-width server alert banner (V7)
draw_ui() returns the bounding box it drew (for subtitle collision avoidance).
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def _degenerate_safe(name):
    """Pillow >= 11 raises ValueError for boxes with x1 < x0 or y1 < y0 (older versions drew nothing).
    Widgets pop in from scale ~0, so inner details (gloss strips, borders) can be inverted for a frame
    or two: draw nothing then, as before (crashed the export of night_chase_v1 on Pillow 13)."""
    orig = getattr(ImageDraw.ImageDraw, name)
    if getattr(orig, "_itt_safe", False):
        return

    def safe(self, xy, *a, **k):
        try:
            if len(xy) == 4 and not isinstance(xy[0], (tuple, list)):
                x0, y0, x1, y1 = xy
            else:
                (x0, y0), (x1, y1) = xy
            if x1 < x0 or y1 < y0:
                return None
        except (TypeError, ValueError):
            pass
        return orig(self, xy, *a, **k)
    safe._itt_safe = True
    setattr(ImageDraw.ImageDraw, name, safe)


for _n in ("rounded_rectangle", "rectangle", "ellipse"):
    _degenerate_safe(_n)

from .config import path

NAVY = (14, 18, 40)
CYAN, VIOLET = (54, 226, 255), (163, 91, 255)
GOLD, ORANGE = (255, 204, 51), (255, 138, 0)
MINT, RED, WHITE = (93, 255, 140), (255, 59, 92), (255, 255, 255)


@lru_cache(maxsize=64)
def F(size: int):
    from PIL import ImageFont
    return ImageFont.truetype(str(path("assets/fonts") / "Inter-Black.otf"), max(6, int(size)))


def ease_out(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def back(x, s=2.0):
    x = min(1.0, max(0.0, x))
    return 1 + (s + 1) * (x - 1) ** 3 + s * (x - 1) ** 2


def clamp01(x):
    return min(1.0, max(0.0, x))


# ------------------------------------------------------------------ primitives
def text_c(d, cx, cy, txt, size, fill=WHITE, stroke=None, sw=0):
    f = F(size)
    w = f.getlength(txt)
    asc, desc = f.getmetrics()
    kw = {}
    if stroke is not None and sw:
        kw = dict(stroke_width=int(sw), stroke_fill=stroke)
    d.text((cx - w / 2, cy - (asc + desc) / 2 + desc * 0.15), txt, font=F(size), fill=fill, **kw)
    return w


def grad_rect(layer, box, r, c0, c1, alpha=255, vertical=False):
    """Rounded rectangle filled with a linear gradient c0 -> c1."""
    x0, y0, x1, y1 = [int(round(v)) for v in box]
    w, h = max(1, x1 - x0), max(1, y1 - y0)
    if vertical:
        g = np.linspace(0, 1, h)[:, None, None]
        g = np.repeat(g, w, 1)
    else:
        g = np.linspace(0, 1, w)[None, :, None]
        g = np.repeat(g, h, 0)
    arr = (np.array(c0)[None, None, :] * (1 - g) + np.array(c1)[None, None, :] * g).astype(np.uint8)
    im = Image.fromarray(arr, "RGB").convert("RGBA")
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), int(r), fill=int(alpha))
    im.putalpha(mask)
    layer.alpha_composite(im, (x0, y0))


def panel(layer, box, r=26, edge=(CYAN, VIOLET), fill=NAVY, alpha=225, ew=5, glow=0):
    x0, y0, x1, y1 = box
    if glow:
        g = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).rounded_rectangle((x0 - 8, y0 - 8, x1 + 8, y1 + 8), r + 8, fill=edge[0] + (int(glow),))
        layer.alpha_composite(g.filter(ImageFilter.GaussianBlur(18)))
    grad_rect(layer, box, r, edge[0], edge[1], 255)
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle((x0 + ew, y0 + ew, x1 - ew, y1 - ew), max(2, r - ew), fill=fill + (alpha,))
    # glassy top highlight
    d.rounded_rectangle((x0 + ew + 4, y0 + ew + 3, x1 - ew - 4, y0 + ew + (y1 - y0) * 0.22), max(2, r - ew - 4),
                        fill=(255, 255, 255, 18))


def bar(layer, box, frac, c0=MINT, c1=CYAN, r=None, bg=(255, 255, 255, 40)):
    x0, y0, x1, y1 = box
    r = r if r is not None else (y1 - y0) / 2
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle(box, int(r), fill=bg)
    if frac > 0.003:
        xe = x0 + (x1 - x0) * clamp01(frac)
        grad_rect(layer, (x0, y0, max(x0 + 2 * r, xe), y1), r, c0, c1)
        if y1 - y0 >= 10:              # glossy highlight only where the bar is tall enough
            d.rounded_rectangle((x0 + 3, y0 + 3, max(x0 + 2 * r, xe) - 3, y0 + (y1 - y0) * 0.42), int(r * 0.6),
                                fill=(255, 255, 255, 70))


def glow_text(layer, cx, cy, txt, size, color, glow=150, stroke=(0, 0, 0, 255), sw=None):
    g = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    text_c(ImageDraw.Draw(g), cx, cy, txt, size, color[:3] + (glow,))
    layer.alpha_composite(g.filter(ImageFilter.GaussianBlur(max(4, size // 7))))
    text_c(ImageDraw.Draw(layer), cx, cy, txt, size, color[:3] + (255,), stroke, sw if sw is not None
           else max(3, size // 14))


def rays(layer, cx, cy, r, n, ang, color, alpha=90):
    d = ImageDraw.Draw(layer)
    for k in range(n):
        a = ang + k * 2 * math.pi / n
        w = math.pi / n * 0.45
        d.polygon([(cx, cy), (cx + math.cos(a - w) * r, cy + math.sin(a - w) * r),
                   (cx + math.cos(a + w) * r, cy + math.sin(a + w) * r)], fill=color[:3] + (alpha,))


def sparkles(layer, cx, cy, r, n, t, color=GOLD, seed=1):
    d = ImageDraw.Draw(layer)
    rng = np.random.default_rng(seed)
    for k in range(n):
        a = rng.uniform(0, 2 * math.pi)
        rr = r * (0.4 + 0.6 * ((t * rng.uniform(0.4, 1.0) + rng.uniform(0, 1)) % 1))
        x, y = cx + math.cos(a) * rr, cy + math.sin(a) * rr
        s = 4 + 7 * abs(math.sin(t * 6 + k))
        d.polygon([(x, y - s * 2), (x + s * 0.5, y - s * 0.5), (x + s * 2, y), (x + s * 0.5, y + s * 0.5),
                   (x, y + s * 2), (x - s * 0.5, y + s * 0.5), (x - s * 2, y), (x - s * 0.5, y - s * 0.5)],
                  fill=color[:3] + (230,))


# ------------------------------------------------------------------ icons (vector, any size)
def icon(d, name, cx, cy, s, col=WHITE):
    """Simple flat icons drawn from shapes. s = half size."""
    c = col[:3] + (255,) if len(col) == 3 else col
    dark = (20, 22, 40, 255)
    if name == "lock":
        d.rounded_rectangle((cx - s * 0.75, cy - s * 0.1, cx + s * 0.75, cy + s * 0.9), s * 0.18, fill=c)
        d.arc((cx - s * 0.5, cy - s * 0.85, cx + s * 0.5, cy + s * 0.25), 180, 360, fill=c, width=max(2, int(s * 0.22)))
        d.ellipse((cx - s * 0.14, cy + s * 0.25, cx + s * 0.14, cy + s * 0.53), fill=dark)
    elif name == "unlock":
        d.rounded_rectangle((cx - s * 0.75, cy - s * 0.1, cx + s * 0.75, cy + s * 0.9), s * 0.18, fill=c)
        d.arc((cx - s * 0.2, cy - s * 0.95, cx + s * 0.8, cy + s * 0.15), 180, 330, fill=c, width=max(2, int(s * 0.22)))
    elif name == "star":
        pts = []
        for k in range(10):
            a = -math.pi / 2 + k * math.pi / 5
            rr = s if k % 2 == 0 else s * 0.45
            pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
        d.polygon(pts, fill=c)
    elif name == "crown":
        d.polygon([(cx - s, cy + s * 0.6), (cx - s, cy - s * 0.5), (cx - s * 0.5, cy), (cx, cy - s * 0.8),
                   (cx + s * 0.5, cy), (cx + s, cy - s * 0.5), (cx + s, cy + s * 0.6)], fill=c)
    elif name == "gem":
        d.polygon([(cx - s * 0.8, cy - s * 0.3), (cx - s * 0.4, cy - s * 0.8), (cx + s * 0.4, cy - s * 0.8),
                   (cx + s * 0.8, cy - s * 0.3), (cx, cy + s * 0.9)], fill=c)
        d.line([(cx - s * 0.8, cy - s * 0.3), (cx + s * 0.8, cy - s * 0.3)], fill=(255, 255, 255, 160), width=2)
    elif name == "coin":
        d.ellipse((cx - s, cy - s, cx + s, cy + s), fill=GOLD + (255,), outline=ORANGE + (255,), width=max(2, int(s * 0.15)))
        text_c(d, cx, cy, "$", int(s * 1.2), ORANGE + (255,))
    elif name == "car":
        d.rounded_rectangle((cx - s, cy - s * 0.05, cx + s, cy + s * 0.45), s * 0.15, fill=c)
        d.polygon([(cx - s * 0.55, cy - s * 0.05), (cx - s * 0.2, cy - s * 0.45), (cx + s * 0.45, cy - s * 0.45),
                   (cx + s * 0.75, cy - s * 0.05)], fill=c)
        for wx in (-0.55, 0.55):
            d.ellipse((cx + wx * s - s * 0.25, cy + s * 0.25, cx + wx * s + s * 0.25, cy + s * 0.75), fill=dark)
    elif name == "house":
        d.polygon([(cx - s, cy - s * 0.1), (cx, cy - s), (cx + s, cy - s * 0.1)], fill=c)
        d.rectangle((cx - s * 0.75, cy - s * 0.15, cx + s * 0.75, cy + s * 0.85), fill=c)
        d.rectangle((cx - s * 0.18, cy + s * 0.3, cx + s * 0.18, cy + s * 0.85), fill=dark)
    elif name == "food":
        for k in range(3):
            d.ellipse((cx - s * 0.85, cy - s * 0.1 - k * s * 0.32, cx + s * 0.85, cy + s * 0.35 - k * s * 0.32),
                      fill=(233, 164, 88, 255), outline=(150, 90, 40, 255), width=2)
        d.rectangle((cx - s * 0.25, cy - s * 0.8, cx + s * 0.25, cy - s * 0.55), fill=(255, 240, 170, 255))
    elif name == "toilet":
        d.rounded_rectangle((cx - s * 0.55, cy - s, cx + s * 0.55, cy - s * 0.3), s * 0.15, fill=c)
        d.ellipse((cx - s * 0.8, cy - s * 0.4, cx + s * 0.8, cy + s * 0.35), fill=c)
        d.polygon([(cx - s * 0.45, cy + s * 0.2), (cx + s * 0.45, cy + s * 0.2), (cx + s * 0.3, cy + s),
                   (cx - s * 0.3, cy + s)], fill=c)
    elif name == "parents":
        for ox, sc in ((-0.42, 0.95), (0.42, 0.95)):
            d.rounded_rectangle((cx + ox * s - s * 0.3, cy - s * 0.95, cx + ox * s + s * 0.3, cy - s * 0.35),
                                s * 0.1, fill=c)
            d.rounded_rectangle((cx + ox * s - s * 0.42, cy - s * 0.28, cx + ox * s + s * 0.42, cy + s * 0.9),
                                s * 0.12, fill=c)
    elif name == "mower":
        d.rounded_rectangle((cx - s * 0.8, cy, cx + s * 0.6, cy + s * 0.5), s * 0.12, fill=c)
        d.line([(cx + s * 0.4, cy), (cx + s * 0.95, cy - s * 0.9)], fill=c, width=max(2, int(s * 0.18)))
        for wx in (-0.55, 0.4):
            d.ellipse((cx + wx * s - s * 0.22, cy + s * 0.4, cx + wx * s + s * 0.22, cy + s * 0.85), fill=dark)
    elif name == "book":
        d.rectangle((cx - s * 0.8, cy - s * 0.7, cx + s * 0.8, cy + s * 0.7), fill=c)
        d.line([(cx, cy - s * 0.7), (cx, cy + s * 0.7)], fill=dark, width=max(2, int(s * 0.12)))
    elif name == "run":
        d.ellipse((cx + s * 0.1, cy - s, cx + s * 0.5, cy - s * 0.6), fill=c)
        d.line([(cx + s * 0.2, cy - s * 0.5), (cx - s * 0.1, cy + s * 0.2), (cx - s * 0.6, cy + s * 0.9)], fill=c,
               width=max(2, int(s * 0.2)))
        d.line([(cx - s * 0.1, cy + s * 0.2), (cx + s * 0.4, cy + s * 0.9)], fill=c, width=max(2, int(s * 0.2)))
        d.line([(cx - s * 0.6, cy - s * 0.3), (cx + s * 0.2, cy - s * 0.4), (cx + s * 0.7, cy)], fill=c,
               width=max(2, int(s * 0.18)))
    elif name == "test":
        d.rectangle((cx - s * 0.65, cy - s * 0.85, cx + s * 0.65, cy + s * 0.85), fill=c)
        for k in range(3):
            d.line([(cx - s * 0.4, cy - s * 0.4 + k * s * 0.35), (cx + s * 0.4, cy - s * 0.4 + k * s * 0.35)],
                   fill=dark, width=max(2, int(s * 0.1)))
        text_c(d, cx + s * 0.35, cy + s * 0.5, "A+", int(s * 0.7), RED + (255,))
    elif name == "check":
        d.line([(cx - s * 0.6, cy), (cx - s * 0.15, cy + s * 0.5), (cx + s * 0.7, cy - s * 0.6)], fill=c,
               width=max(3, int(s * 0.3)), joint="curve")
    elif name == "excl":
        d.rounded_rectangle((cx - s * 0.18, cy - s * 0.9, cx + s * 0.18, cy + s * 0.3), s * 0.12, fill=c)
        d.ellipse((cx - s * 0.2, cy + s * 0.5, cx + s * 0.2, cy + s * 0.9), fill=c)
    elif name == "baby":
        d.ellipse((cx - s * 0.7, cy - s * 0.9, cx + s * 0.7, cy + s * 0.5), fill=c)
        d.ellipse((cx - s * 0.3, cy - s * 0.3, cx - s * 0.1, cy - s * 0.1), fill=dark)
        d.ellipse((cx + s * 0.1, cy - s * 0.3, cx + s * 0.3, cy - s * 0.1), fill=dark)
        d.ellipse((cx - s * 0.22, cy + s * 0.5, cx + s * 0.22, cy + s * 0.95), fill=(120, 200, 255, 255))
    elif name == "xp":
        text_c(d, cx, cy, "XP", int(s * 1.2), c)
    elif name == "eye":                       # V7 spectator symbol
        d.ellipse((cx - s, cy - s * 0.55, cx + s, cy + s * 0.55), fill=c)
        d.ellipse((cx - s * 0.42, cy - s * 0.42, cx + s * 0.42, cy + s * 0.42), fill=dark)
        d.ellipse((cx - s * 0.16, cy - s * 0.3, cx + s * 0.06, cy - s * 0.08), fill=c)
    elif name == "pizza":
        d.polygon([(cx - s * 0.8, cy - s * 0.6), (cx + s * 0.8, cy - s * 0.6), (cx, cy + s * 0.9)], fill=(255, 200, 80, 255))
        d.rounded_rectangle((cx - s * 0.9, cy - s * 0.85, cx + s * 0.9, cy - s * 0.5), s * 0.15, fill=(208, 138, 58, 255))
        for (px, py) in ((-0.3, -0.25), (0.25, -0.2), (0.0, 0.25)):
            d.ellipse((cx + (px - 0.15) * s, cy + (py - 0.15) * s, cx + (px + 0.15) * s, cy + (py + 0.15) * s),
                      fill=(192, 57, 43, 255))
    elif name == "pin":
        d.ellipse((cx - s * 0.7, cy - s, cx + s * 0.7, cy + s * 0.4), fill=c)
        d.polygon([(cx - s * 0.55, cy), (cx + s * 0.55, cy), (cx, cy + s)], fill=c)
        d.ellipse((cx - s * 0.28, cy - s * 0.58, cx + s * 0.28, cy - s * 0.02), fill=dark)
    elif name == "cash":
        d.rounded_rectangle((cx - s, cy - s * 0.55, cx + s, cy + s * 0.55), s * 0.15, fill=(46, 204, 113, 255))
        text_c(d, cx, cy, "$", int(s * 1.0), dark)
    elif name == "grandma":
        d.ellipse((cx - s * 0.75, cy - s * 0.7, cx + s * 0.75, cy + s * 0.8), fill=c)
        d.ellipse((cx - s * 0.4, cy - s * 1.1, cx + s * 0.4, cy - s * 0.45), fill=(232, 232, 232, 255))
        for sx in (-0.32, 0.32):
            d.ellipse((cx + (sx - 0.2) * s, cy - s * 0.1, cx + (sx + 0.2) * s, cy + s * 0.3), outline=dark,
                      width=max(2, int(s * 0.1)))
    else:
        d.ellipse((cx - s * 0.6, cy - s * 0.6, cx + s * 0.6, cy + s * 0.6), fill=c)


# ------------------------------------------------------------------ helpers for animated values
def keyed(keys, t, default=0.0):
    """keys: [(t, v), ...] -> eased value at t (smooth between keys)."""
    if not keys:
        return default
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t0 <= t <= t1:
            k = (t - t0) / max(1e-6, t1 - t0)
            k = k * k * (3 - 2 * k)
            return v0 + (v1 - v0) * k
    return keys[-1][1]


def track_at(ov, t, fps=None):
    tr = ov.get("track")
    if not tr:
        return None
    fps = fps or ov.get("fps", 60)       # tracks are sampled at the production frame rate
    i = int(round(t * fps)) - ov.get("f0", 0)
    i = min(len(tr) - 1, max(0, i))
    x, y, pps, ok = tr[i]
    return (x, y, pps) if ok else None


# ------------------------------------------------------------------ widgets
def _pop(age, dur=0.28):
    return back(age / dur, 2.2) if age < dur else 1.0


_BADGES: list = []          # level badges drawn in the current frame (reset by draw_ui)


def w_level_badge(L, ov, t, age, out):
    a = track_at(ov, t)
    if a is None:
        return
    x, y, pps = a
    s = max(0.55, min(1.5, pps / ov.get("ref_pps", 55.0))) * _pop(age) * ov.get("scale", 1.0)
    lv = int(round(keyed(ov.get("levels", [(0, ov.get("level", 1))]), t)))
    col = tuple(ov.get("color", CYAN))
    prem = ov.get("premium")
    edge = (GOLD, ORANGE) if prem else (col, VIOLET)
    txt = f"LV {lv}"
    tw = F(int(40 * s)).getlength(txt)
    w, h = tw + 60 * s, 64 * s
    y -= ov.get("lift", 0) * pps
    # badges of people standing close together must not cover each other: stack upwards
    for _ in range(6):
        hit = [b for b in _BADGES if x - w / 2 < b[2] and x + w / 2 > b[0] and y - h < b[3] and y > b[1]]
        if not hit:
            break
        y = min(b[1] for b in hit) - 4 * s
    box = (x - w / 2, y - h, x + w / 2, y)
    _BADGES.append(box)
    panel(L, box, 18 * s, edge, alpha=230, ew=max(2, int(4 * s)))
    d = ImageDraw.Draw(L)
    if prem:
        icon(d, "crown", box[0] + 22 * s, y - h / 2 - 4 * s, 13 * s, GOLD)
    text_c(d, x + (8 * s if prem else 0), y - h / 2 - 4 * s, txt, int(40 * s), WHITE)
    bar(L, (box[0] + 12 * s, y - 12 * s, box[2] - 12 * s, y - 5 * s), ov.get("xp", 0.6), MINT, CYAN)
    out.append(box)


def w_lock_tag(L, ov, t, age, out):
    a = track_at(ov, t)
    if a is None:
        return
    x, y, pps = a
    s = ov.get("scale", 1.0) * _pop(age, 0.3)
    deny = [td for td in ov.get("deny", []) if 0 <= t - td < 0.55]
    shake = 0
    red_k = 0.0
    if deny:
        dt = t - deny[-1]
        shake = 16 * math.sin(dt * 55) * (1 - dt / 0.55)
        red_k = 1 - dt / 0.55
    if ov.get("unlocked_t") is not None and t >= ov["unlocked_t"]:
        # unlocked: green, shackle open, fades away
        u = t - ov["unlocked_t"]
        if u > 0.9:
            return
        s *= 1 + 0.25 * math.sin(min(1, u / 0.3) * math.pi)
    x += shake
    lbl = ov.get("text", "LV 5 REQUIRED")
    f = int(38 * s)
    tw = F(f).getlength(lbl)
    w, h = tw + 110 * s, 78 * s
    box = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
    c0 = tuple(int(RED[i] * (0.75 + 0.25 * red_k) + 40 * red_k) for i in range(3))
    unl = ov.get("unlocked_t") is not None and t >= ov["unlocked_t"]
    panel(L, box, 22 * s, ((MINT, CYAN) if unl else (c0, (180, 20, 60))), alpha=235, ew=max(2, int(5 * s)),
          glow=120 * red_k)
    d = ImageDraw.Draw(L)
    icon(d, "unlock" if unl else "lock", box[0] + 42 * s, y - 4 * s, 22 * s, MINT if unl else GOLD)
    text_c(d, x + 30 * s, y, lbl, f, WHITE)
    if deny and red_k > 0.4:
        glow_text(L, x, box[1] - 40 * s, ov.get("deny_text", "ACCESS DENIED"), int(44 * s), RED)
    out.append(box)


def w_xp_pop(L, ov, t, age, out):
    a = track_at(ov, t)
    if a is None:
        return
    x, y, pps = a
    dur = ov["t1"] - ov["t0"]
    y -= 160 * ease_out(age / dur)
    s = ov.get("scale", 1.0) * _pop(age, 0.2)
    txt = ov.get("text", "+50 XP")
    col = tuple(ov.get("color", MINT))
    glow_text(L, x, y, txt, int(64 * s), col)
    out.append((x - 150, y - 50, x + 150, y + 50))


def w_xp_bar(L, ov, t, age, out):
    W, H = L.size
    keys = ov["keys"]                            # [(t, level, frac)]
    lv = keys[0][1]
    frac = keys[0][2]
    for (t0, l0, f0), (t1, l1, f1) in zip(keys, keys[1:]):
        if t0 <= t <= t1:
            k = (t - t0) / max(1e-6, t1 - t0)
            k = k * k * (3 - 2 * k)
            if l1 == l0:
                lv, frac = l0, f0 + (f1 - f0) * k
            else:                               # bar fills to 100 %, level increments, refills
                total = (1 - f0) + (l1 - l0 - 1) + f1
                pos = total * k
                if pos < 1 - f0:
                    lv, frac = l0, f0 + pos
                else:
                    pos -= 1 - f0
                    lv = l0 + 1 + int(pos)
                    frac = pos - int(pos)
                    if lv >= l1:
                        lv, frac = l1, f1 if pos >= (l1 - l0 - 1) else frac
            break
        if t > t1:
            lv, frac = l1, f1
    y0 = H * ov.get("y", 0.085)
    slide = ease_out(age / 0.3)
    y0 -= (1 - slide) * 140
    x0, x1 = 120, W - 120
    prem = ov.get("premium_t") is not None and t >= ov["premium_t"]
    edge = (GOLD, ORANGE) if prem else (CYAN, VIOLET)
    panel(L, (x0, y0, x1, y0 + 118), 30, edge, alpha=225)
    d = ImageDraw.Draw(L)
    # level circle
    lu = [tk for tk in ov.get("levelups", []) if 0 <= t - tk < 0.5]
    pulse = 1 + (0.22 * math.sin(min(1, (t - lu[-1]) / 0.5) * math.pi) if lu else 0)
    r = 66 * pulse
    cx, cy = x0 + 70, y0 + 59
    grad_rect(L, (cx - r, cy - r, cx + r, cy + r), r, edge[0], edge[1], 255, vertical=True)
    d.ellipse((cx - r + 7, cy - r + 7, cx + r - 7, cy + r - 7), fill=NAVY + (255,))
    text_c(d, cx, cy - 22 * pulse, "LEVEL", int(22 * pulse), (200, 210, 255, 255))
    text_c(d, cx, cy + 14 * pulse, str(int(lv)), int(56 * pulse), WHITE)
    title = ov.get("title", "BATTLE PASS")
    d.text((cx + 90, y0 + 16), title + ("  PREMIUM" if prem else ""), font=F(30),
           fill=(GOLD if prem else (190, 205, 255)) + (255,))
    bar(L, (cx + 90, y0 + 62, x1 - 30, y0 + 96), frac, MINT, CYAN)
    pct = f"{int(frac * 1000):,} / 1,000 XP"
    d.text((x1 - 30 - F(24).getlength(pct), y0 + 22), pct, font=F(24), fill=(220, 230, 255, 255))
    if lu:
        k = (t - lu[-1]) / 0.5
        g = Image.new("RGBA", L.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).rounded_rectangle((x0, y0, x1, y0 + 118), 30, fill=MINT + (int(140 * (1 - k)),))
        L.alpha_composite(g.filter(ImageFilter.GaussianBlur(14)))
    out.append((x0, y0, x1, y0 + 118))


def w_level_up(L, ov, t, age, out):
    W, H = L.size
    cx, cy = W / 2, H * ov.get("y", 0.36)
    dur = ov["t1"] - ov["t0"]
    s = back(age / 0.32, 2.5) if age < 0.32 else 1.0
    fade = clamp01((dur - age) / 0.25)
    rays(L, cx, cy, 520 * s, 16, age * 0.8, tuple(ov.get("color", MINT)), int(70 * fade))
    sparkles(L, cx, cy, 380, 14, age, tuple(ov.get("color", MINT)), seed=int(ov["t0"] * 10))
    glow_text(L, cx, cy - 80 * s, "LEVEL UP!", int(108 * s), tuple(ov.get("color", MINT)))
    lv = ov.get("level", 2)
    r = 120 * s
    grad_rect(L, (cx - r, cy + 70 * s - r * 0.55, cx + r, cy + 70 * s + r * 0.55), r * 0.55, GOLD, ORANGE, 255)
    text_c(ImageDraw.Draw(L), cx, cy + 70 * s, f"LV {lv}", int(80 * s), WHITE, (90, 40, 0, 255), 5)
    out.append((cx - 420, cy - 200, cx + 420, cy + 160))


def _reward_card(L, cx, cy, w, h, rw, t, s=1.0):
    """One reward tile of the pass. rw: {lv, icon, label, premium, unlocked_t, relock_t}"""
    d = ImageDraw.Draw(L)
    prem = rw.get("premium")
    unl = rw.get("unlocked_t") is not None and t >= rw["unlocked_t"]
    if rw.get("relock_t") is not None and t >= rw["relock_t"]:
        unl = False
    edge = (GOLD, ORANGE) if prem else (CYAN, VIOLET)
    box = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
    panel(L, box, 16 * s, edge if unl or not prem else ((140, 120, 70), (110, 80, 40)), alpha=235, ew=max(2, int(4 * s)))
    col = WHITE if unl else (150, 160, 190)
    icon(d, rw.get("icon", "star"), cx, cy - h * 0.1, h * 0.24, (GOLD if prem and unl else col))
    lab = rw.get("label", "")
    fs = int(min(22 * s, (w - 12) / max(1, len(lab)) * 1.7))
    text_c(d, cx, cy + h * 0.27, lab, fs, (230, 235, 255, 255) if unl else (150, 160, 190, 255))
    d.rounded_rectangle((cx - w * 0.3, box[1] - 14 * s, cx + w * 0.3, box[1] + 18 * s), 12 * s,
                        fill=(30, 34, 70, 255), outline=edge[0] + (255,), width=2)
    text_c(d, cx, box[1] + 2 * s, f"{rw['lv']}", int(22 * s), WHITE)
    if not unl:
        dk = Image.new("RGBA", L.size, (0, 0, 0, 0))
        ImageDraw.Draw(dk).rounded_rectangle(box, 16 * s, fill=(5, 8, 20, 120))
        L.alpha_composite(dk)
        icon(ImageDraw.Draw(L), "lock", cx + w * 0.3, cy - h * 0.3, h * 0.12, GOLD if prem else (220, 225, 240))
    if rw.get("relock_t") is not None and 0 <= t - rw["relock_t"] < 0.35:
        k = (t - rw["relock_t"]) / 0.35
        sl = 1 + 1.2 * (1 - k)
        icon(ImageDraw.Draw(L), "lock", cx, cy, h * 0.28 * sl, RED)
    if rw.get("unlocked_t") is not None and 0 <= t - rw["unlocked_t"] < 0.5:
        k = (t - rw["unlocked_t"]) / 0.5
        g = Image.new("RGBA", L.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).rounded_rectangle(box, 16 * s, fill=edge[0] + (int(200 * (1 - k)),))
        L.alpha_composite(g.filter(ImageFilter.GaussianBlur(12)))


def w_bp_panel(L, ov, t, age, out):
    """Battle pass track: two rows (FREE / PREMIUM) of reward tiles, scrolling to a level."""
    W, H = L.size
    dur = ov["t1"] - ov["t0"]
    s_in = ease_out(age / 0.3)
    s_out = clamp01((dur - age) / 0.25)
    y0 = H * ov.get("y", 0.16) + (1 - s_in) * 220
    x0, x1 = 60, W - 60
    h = 560
    sc = 0.85 + 0.15 * back(age / 0.35, 2) if age < 0.35 else 1.0
    prem_t = ov.get("premium_t")
    prem = prem_t is not None and t >= prem_t
    edge = (GOLD, ORANGE) if prem else (CYAN, VIOLET)
    cx = W / 2
    bx = (cx - (x1 - x0) / 2 * sc, y0, cx + (x1 - x0) / 2 * sc, y0 + h * sc)
    panel(L, bx, 34, edge, alpha=int(232 * s_out), glow=60 if prem else 0)
    d = ImageDraw.Draw(L)
    text_c(d, cx, y0 + 50 * sc, ov.get("title", "BATTLE PASS"), int(54 * sc), WHITE)
    text_c(d, cx, y0 + 98 * sc, ov.get("subtitle", "SEASON 1"), int(26 * sc), (190, 205, 255, 255))
    rewards = ov.get("rewards", [])
    scroll = keyed(ov.get("scroll", [(0, 0)]), t)
    cw, ch, gap = 172 * sc, 170 * sc, 24 * sc
    ncol = len({rw["lv"] for rw in rewards})
    if ov.get("fit") and ncol:            # shrink the tiles so the whole track fits without scrolling
        k = min(1.0, (bx[2] - bx[0] - 80 * sc - gap * (ncol - 1)) / (cw * ncol))
        cw, ch = cw * k, ch * k
    rows = {False: y0 + 230 * sc, True: y0 + 440 * sc}
    d.text((bx[0] + 26, rows[False] - 108 * sc), "FREE", font=F(int(26 * sc)), fill=CYAN + (255,))
    d.text((bx[0] + 26, rows[True] - 108 * sc), "PREMIUM", font=F(int(26 * sc)), fill=GOLD + (255,))
    clip = Image.new("RGBA", L.size, (0, 0, 0, 0))
    cols = sorted({rw["lv"] for rw in rewards})
    for rw in rewards:
        i = cols.index(rw["lv"])
        x = bx[0] + 40 * sc + cw / 2 + i * (cw + gap) - scroll * (cw + gap)
        if x < bx[0] - cw or x > bx[2] + cw:
            continue
        _reward_card(clip, x, rows[bool(rw.get("premium"))], cw, ch, rw, t, sc)
    ca = np.array(clip)
    ca[:, :max(0, int(bx[0] + 12)), 3] = 0
    ca[:, int(bx[2] - 12):, 3] = 0
    L.alpha_composite(Image.fromarray(ca))
    if prem_t is not None and 0 <= t - prem_t < 0.8:
        k = (t - prem_t) / 0.8
        xs = bx[0] + (bx[2] - bx[0]) * k
        g = Image.new("RGBA", L.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).polygon([(xs - 80, bx[1]), (xs + 20, bx[1]), (xs - 40, bx[3]), (xs - 140, bx[3])],
                                  fill=GOLD + (170,))
        L.alpha_composite(g.filter(ImageFilter.GaussianBlur(10)))
    out.append(bx)


def w_purchase(L, ov, t, age, out):
    W, H = L.size
    cx, cy = W / 2, H * ov.get("y", 0.33)
    s = _pop(age, 0.3)
    press = ov.get("press_t", ov["t0"] + 0.8)
    done = t >= press + 0.12
    w, h = 820 * s, 560 * s
    box = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
    panel(L, box, 40 * s, (GOLD, ORANGE), alpha=240, glow=110)
    rays(L, cx, cy - 60 * s, 380 * s, 12, age * 0.6, GOLD, 45)
    d = ImageDraw.Draw(L)
    icon(d, "crown", cx, cy - 170 * s, 64 * s, GOLD)
    glow_text(L, cx, cy - 60 * s, "PREMIUM", int(96 * s), GOLD)
    text_c(d, cx, cy + 20 * s, ov.get("subtitle", "BATTLE PASS"), int(40 * s), WHITE)
    # button
    bp = 1.0
    if 0 <= t - press < 0.2:
        bp = 1 - 0.12 * math.sin((t - press) / 0.2 * math.pi)
    bw, bh = 460 * s * bp, 110 * s * bp
    by = cy + 150 * s
    if done:
        grad_rect(L, (cx - bw / 2, by - bh / 2, cx + bw / 2, by + bh / 2), bh / 2, MINT, CYAN)
        text_c(ImageDraw.Draw(L), cx, by, ov.get("done_text", "UNLOCKED!"), int(50 * s), NAVY + (255,))
    else:
        grad_rect(L, (cx - bw / 2, by - bh / 2, cx + bw / 2, by + bh / 2), bh / 2, GOLD, ORANGE)
        icon(ImageDraw.Draw(L), "coin", cx - bw / 2 + 60 * s, by, 28 * s)
        text_c(ImageDraw.Draw(L), cx + 30 * s, by, ov.get("price", "BUY  950"), int(50 * s), NAVY + (255,))
    # finger tap ripple at the press
    if 0 <= t - press < 0.45:
        k = (t - press) / 0.45
        rr = 40 + 160 * k
        ImageDraw.Draw(L).ellipse((cx + 120 * s - rr, by - rr, cx + 120 * s + rr, by + rr),
                                  outline=WHITE + (int(220 * (1 - k)),), width=8)
    if done:
        sparkles(L, cx, cy, 450 * s, 16, t, GOLD, 7)
    out.append(box)


def w_quest_board(L, ov, t, age, out):
    a = track_at(ov, t)
    if a is None:
        return
    x, y, pps = a
    s = pps / ov.get("ref_pps", 40.0) * ov.get("scale", 1.0) * (_pop(age, 0.3))
    quests = ov["quests"]                       # [{text, icon, done_t, xp}]
    w, rh = 700 * s, 96 * s
    h = 90 * s + rh * len(quests)
    box = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
    panel(L, box, 28 * s, (MINT, CYAN), alpha=225, ew=max(2, int(5 * s)))
    d = ImageDraw.Draw(L)
    text_c(d, x, box[1] + 46 * s, ov.get("title", "DAILY QUESTS"), int(44 * s), MINT + (255,))
    for i, q in enumerate(quests):
        qy = box[1] + 90 * s + rh * (i + 0.5)
        done = q.get("done_t") is not None and t >= q["done_t"]
        d.rounded_rectangle((box[0] + 24 * s, qy - rh * 0.4, box[2] - 24 * s, qy + rh * 0.4), 18 * s,
                            fill=(255, 255, 255, 30 if not done else 55))
        cbx = box[0] + 64 * s
        d.rounded_rectangle((cbx - 24 * s, qy - 24 * s, cbx + 24 * s, qy + 24 * s), 8 * s,
                            fill=(MINT if done else (40, 48, 90)) + (255,), outline=WHITE + (255,), width=max(2, int(3 * s)))
        if done:
            k = clamp01((t - q["done_t"]) / 0.2)
            sc2 = 1 + 0.6 * (1 - k)
            icon(d, "check", cbx, qy, 22 * s * sc2, NAVY)
        icon(d, q.get("icon", "star"), cbx + 70 * s, qy, 26 * s, (220, 230, 255))
        d.text((cbx + 115 * s, qy - 22 * s), q["text"], font=F(int(38 * s)),
               fill=(255, 255, 255, 255) if not done else (180, 255, 200, 255))
        if done:
            tw = F(int(38 * s)).getlength(q["text"])
            k = clamp01((t - q["done_t"]) / 0.25)
            d.line([(cbx + 112 * s, qy + 2 * s), (cbx + 112 * s + (tw + 6) * k, qy + 2 * s)], fill=MINT + (255,),
                   width=max(2, int(5 * s)))
            xp = q.get("xp", "+100 XP")
            xp = f"+{xp} XP" if isinstance(xp, (int, float)) else str(xp)
            d.text((box[2] - 40 * s - F(int(30 * s)).getlength(xp), qy - 17 * s), xp, font=F(int(30 * s)),
                   fill=MINT + (255,))
            if 0 <= t - q["done_t"] < 0.4:
                g = Image.new("RGBA", L.size, (0, 0, 0, 0))
                ImageDraw.Draw(g).rounded_rectangle((box[0] + 24 * s, qy - rh * 0.4, box[2] - 24 * s, qy + rh * 0.4),
                                                    18 * s, fill=MINT + (int(160 * (1 - (t - q["done_t"]) / 0.4)),))
                L.alpha_composite(g.filter(ImageFilter.GaussianBlur(8)))
    out.append(box)


def w_toast(L, ov, t, age, out):
    W, H = L.size
    dur = ov["t1"] - ov["t0"]
    k = ease_out(age / 0.25) * clamp01((dur - age) / 0.2)
    y = H * ov.get("y", 0.2)
    w, h = 760, 130
    x = W / 2 + (1 - k) * (W * 0.8) * (1 if ov.get("from", "right") == "right" else -1)
    col = tuple(ov.get("color", MINT))
    box = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
    panel(L, box, 36, (col, CYAN if col != GOLD else ORANGE), alpha=235, glow=80)
    d = ImageDraw.Draw(L)
    icon(d, ov.get("icon", "check"), box[0] + 70, y, 34, col)
    d.text((box[0] + 130, y - 50), ov.get("title", "QUEST COMPLETE"), font=F(46), fill=WHITE + (255,))
    d.text((box[0] + 132, y + 4), ov.get("text", ""), font=F(32), fill=col + (255,))
    out.append(box)


def w_reward(L, ov, t, age, out):
    W, H = L.size
    dur = ov["t1"] - ov["t0"]
    a = track_at(ov, t)
    cx, cy = (a[0], a[1]) if a and ov.get("follow") else (W / 2, H * ov.get("y", 0.3))
    s = back(age / 0.35, 2.4) if age < 0.35 else 1.0
    fade = clamp01((dur - age) / 0.25)
    col = tuple(ov.get("color", GOLD))
    rays(L, cx, cy + 40, 520 * s, 16, age * 0.5, col, int(42 * fade))
    sparkles(L, cx, cy + 40, 520, 20, age, col, seed=int(ov["t0"] * 7))
    glow_text(L, cx, cy - 130 * s, ov.get("title", "REWARD UNLOCKED"), int(70 * s), WHITE, glow=120)
    rar = ov.get("rarity", "LEGENDARY")
    rw = F(int(40 * s)).getlength(rar) + 60 * s
    grad_rect(L, (cx - rw / 2, cy - 70 * s, cx + rw / 2, cy - 14 * s), 28 * s, col, ORANGE if col == GOLD else VIOLET)
    text_c(ImageDraw.Draw(L), cx, cy - 42 * s, rar, int(40 * s), NAVY + (255,))
    glow_text(L, cx, cy + 50 * s, ov.get("name", "SUPERCAR"), int(ov.get("name_size", 96) * s), col)
    out.append((cx - 460, cy - 190, cx + 460, cy + 110))


def w_countdown(L, ov, t, age, out):
    W, H = L.size
    t_zero = ov["t_zero"]
    rem = max(0.0, t_zero - t)
    n = int(math.ceil(rem - 1e-6))
    cx, cy = W / 2, H * ov.get("y", 0.3)
    frac_s = rem - math.floor(rem) if rem > 0 else 0
    s = 1 + 0.25 * (frac_s ** 3)
    red = n <= 3
    col = RED if red else WHITE
    panel(L, (cx - 380, cy - 230, cx + 380, cy + 170), 40, (RED, VIOLET) if red else (CYAN, VIOLET), alpha=225,
          glow=90 if red else 30)
    text_c(ImageDraw.Draw(L), cx, cy - 165, ov.get("title", "SEASON 1 ENDS IN"), 42, (210, 220, 255, 255))
    if rem > 0:
        glow_text(L, cx, cy + 10, f"00:0{n}" if n < 10 else f"00:{n}", int(170 * s), col)
    else:
        glow_text(L, cx, cy + 10, "00:00", 170, RED)
    out.append((cx - 380, cy - 230, cx + 380, cy + 170))


def w_season(L, ov, t, age, out):
    W, H = L.size
    cx, cy = W / 2, H * ov.get("y", 0.3)
    s = back(age / 0.3, 3.0) if age < 0.3 else 1.0
    dur = ov["t1"] - ov["t0"]
    fade = clamp01((dur - age) / 0.25)
    rays(L, cx, cy, 650 * s, 18, -age * 0.7, VIOLET, int(80 * fade))
    g = Image.new("RGBA", L.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    gd.rectangle((0, cy - 150 * s, W, cy + 150 * s), fill=(90, 30, 200, int(170 * fade)))
    L.alpha_composite(g)
    glow_text(L, cx, cy - 60 * s, ov.get("small", "NEW SEASON"), int(58 * s), CYAN)
    glow_text(L, cx + 6 * math.sin(age * 40) * (age < 0.4), cy + 40 * s, ov.get("text", "SEASON 2"),
              int(150 * s), WHITE, glow=200)
    out.append((0, cy - 160 * s, W, cy + 160 * s))


def w_reset(L, ov, t, age, out):
    """Level counter rolling from 100 to 1 with a glitching panel; rewards get locked again."""
    W, H = L.size
    cx, cy = W / 2, H * ov.get("y", 0.3)
    t_go, t_end = ov.get("go_t", ov["t0"] + 0.3), ov.get("end_t", ov["t0"] + 1.3)
    k = clamp01((t - t_go) / max(1e-6, t_end - t_go))
    k = k ** 0.6
    a, b = ov.get("from", 100), ov.get("to", 1)
    lv = int(round(a + (b - a) * k))
    panel(L, (cx - 420, cy - 200, cx + 420, cy + 230), 40, (RED, VIOLET), alpha=230, glow=90)
    d = ImageDraw.Draw(L)
    text_c(d, cx, cy - 140, "LEVEL RESET", 50, RED + (255,))
    jit = (8 * math.sin(t * 77) if 0 < k < 1 else 0)
    glow_text(L, cx + jit, cy + 10, f"LV {lv}", 170, WHITE if lv > 1 else RED, glow=200)
    bar(L, (cx - 340, cy + 150, cx + 340, cy + 190), (1 - k) * 1.0 if k < 1 else 0.02, RED, VIOLET)
    out.append((cx - 420, cy - 200, cx + 420, cy + 230))


def w_notify(L, ov, t, age, out):
    a = track_at(ov, t)
    if a is None:
        return
    x, y, pps = a
    s = ov.get("scale", 1.0) * (back(age / 0.35, 2.6) if age < 0.35 else 1.0)
    bob = 8 * math.sin(age * 4)
    lines = ov.get("lines", ["LEVEL 1", "NEW QUEST", "COMPLETE THE TUTORIAL"])
    reveal = ov.get("reveal", [0, 0, 0])
    w, h = 820 * s, 330 * s
    y = y - h / 2 + bob - ov.get("lift", 0) * pps
    box = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
    panel(L, box, 36 * s, (GOLD, ORANGE), alpha=240, glow=110)
    d = ImageDraw.Draw(L)
    # pointer to the head
    d.polygon([(x - 34 * s, box[3] - 6), (x + 34 * s, box[3] - 6), (x, box[3] + 46 * s)], fill=ORANGE + (255,))
    ex = box[0] + 82 * s
    grad_rect(L, (ex - 52 * s, y - 52 * s, ex + 52 * s, y + 52 * s), 52 * s, GOLD, ORANGE, 255)
    icon(ImageDraw.Draw(L), "excl", ex, y, 38 * s, NAVY)
    sizes = [56, 40, 46]
    cols = [WHITE, GOLD, MINT]
    ys = [-90, -20, 72]
    for i, ln in enumerate(lines):
        if t < ov["t0"] + reveal[i]:
            continue
        k = clamp01((t - ov["t0"] - reveal[i]) / 0.2)
        fs = int(sizes[i] * s * (1 + 0.3 * (1 - k)))
        tw = F(fs).getlength(ln)
        tx = box[0] + 160 * s
        maxw = box[2] - tx - 30 * s
        if tw > maxw:
            fs = int(fs * maxw / tw)
        ImageDraw.Draw(L).text((tx, y + ys[i] * s - fs * 0.55), ln, font=F(fs), fill=cols[i] + (255,),
                               stroke_width=max(2, fs // 16), stroke_fill=(0, 0, 0, 200))
    out.append(box)


def w_tag(L, ov, t, age, out):
    a = track_at(ov, t)
    if a is None:
        return
    x, y, pps = a
    s = ov.get("scale", 1.0) * _pop(age, 0.25)
    y -= ov.get("lift", 0) * pps
    txt = ov.get("text", "")
    col = tuple(ov.get("color", GOLD))
    fs = int(44 * s)
    tw = F(fs).getlength(txt)
    ic = ov.get("icon")
    w, h = tw + (110 if ic else 60) * s, 84 * s
    box = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
    panel(L, box, 26 * s, (col, ORANGE if col == GOLD else VIOLET), alpha=235, ew=max(2, int(5 * s)), glow=60)
    d = ImageDraw.Draw(L)
    if ic:
        icon(d, ic, box[0] + 46 * s, y, 22 * s, col)
    text_c(d, x + (26 * s if ic else 0), y, txt, fs, WHITE)
    out.append(box)


WIDGETS = {"level_badge": w_level_badge, "lock_tag": w_lock_tag, "xp_pop": w_xp_pop, "xp_bar": w_xp_bar,
           "level_up": w_level_up, "bp_panel": w_bp_panel, "purchase": w_purchase, "quest_board": w_quest_board,
           "toast": w_toast, "reward": w_reward, "countdown": w_countdown, "season": w_season, "reset": w_reset,
           "notify": w_notify, "tag": w_tag}


# ------------------------------------------------------------------ V6 widgets (generic)
def _fmt(v, fmt="{:,}"):
    return fmt.format(int(round(v)))


def w_points(L, ov, t, age, out):
    """Top HUD counter: icon + title + rolling number driven by keys [(t, value)]; a flash and a
    '+N' chip on every increase listed in gains [(t, '+250')]."""
    W, H = L.size
    v = keyed(ov.get("keys", [(0, 0)]), t)
    y0 = H * ov.get("y", 0.075) - (1 - ease_out(age / 0.3)) * 140
    col = tuple(ov.get("color", MINT))
    w = ov.get("w", 620)
    x0, x1 = W / 2 - w / 2, W / 2 + w / 2
    gains = [g for g in ov.get("gains", []) if 0 <= t - g[0] < 0.7]
    pulse = 1 + (0.06 * math.sin(min(1, (t - gains[-1][0]) / 0.3) * math.pi) if gains else 0)
    h = 112 * pulse
    box = (x0, y0, x1, y0 + h)
    panel(L, box, 34, (col, CYAN), alpha=228, glow=60 if gains else 0)
    d = ImageDraw.Draw(L)
    icon(d, ov.get("icon", "star"), x0 + 64, y0 + h / 2, 30, col)
    d.text((x0 + 112, y0 + 12), ov.get("title", "POINTS"), font=F(28), fill=(190, 205, 255, 255))
    d.text((x0 + 112, y0 + 42), ov.get("fmt", "{:,}").format(int(round(v))), font=F(56), fill=WHITE + (255,))
    for (tg, txt) in gains:
        k = (t - tg) / 0.7
        cx, cy = x1 - 110, y0 + h / 2 - 40 * k
        glow_text(L, cx, cy, txt, 46, col + (255,), glow=int(160 * (1 - k)))
    out.append(box)


def w_stat_panel(L, ov, t, age, out):
    """Upgrade screen: title + rows {label, icon, keys [(t, value)], max, color, danger} with filling
    bars and level numbers, plus an optional button {text, press_t, color} that is pressed at press_t.
    A row with danger=True turns red and shakes once its value passes 80 % of max."""
    W, H = L.size
    s = (back(age / 0.32, 2.2) if age < 0.32 else 1.0) * ov.get("scale", 1.0)
    rows = ov.get("rows", [])
    btn = ov.get("button")
    rh = 86 * s
    head = 112 * s
    h = head + rh * len(rows) + (130 * s if btn else 24 * s)
    w = 900 * s
    cx = W / 2
    y0 = H * ov.get("y", 0.1)
    box = (cx - w / 2, y0, cx + w / 2, y0 + h)
    edge = tuple(tuple(c) for c in ov.get("edge", (CYAN, VIOLET)))
    panel(L, box, 38 * s, edge, alpha=235, glow=70)
    d = ImageDraw.Draw(L)
    text_c(d, cx, y0 + 46 * s, ov.get("title", "UPGRADES"), int(50 * s), WHITE)
    if ov.get("subtitle"):
        text_c(d, cx, y0 + 88 * s, ov["subtitle"], int(26 * s), (190, 205, 255, 255))
    for i, r in enumerate(rows):
        ry = y0 + head + rh * (i + 0.5)
        mx = r.get("max", 100)
        v = keyed(r.get("keys", [(0, 0)]), t)
        frac = v / max(1e-6, mx)
        col = tuple(r.get("color", MINT))
        danger = r.get("danger") and frac > 0.8
        jit = 6 * math.sin(t * 70) * s if danger else 0
        if danger:
            col = RED
        rx0 = box[0] + 40 * s + jit
        icon(d, r.get("icon", "star"), rx0 + 26 * s, ry, 22 * s, col)
        d.text((rx0 + 66 * s, ry - 22 * s), r.get("label", ""), font=F(int(36 * s)), fill=WHITE + (255,))
        bx0, bx1 = box[0] + 380 * s + jit, box[2] - 170 * s + jit
        bar(L, (bx0, ry - 16 * s, bx1, ry + 16 * s), frac, col, RED if danger else CYAN)
        num = "MAX" if frac >= 0.999 else f"{int(round(v))}"
        tc = (RED if danger else (GOLD if frac >= 0.999 else WHITE)) + (255,)
        text_c(ImageDraw.Draw(L), box[2] - 90 * s + jit, ry, num, int(40 * s), tc)
        # flash on increase
        ks = r.get("keys", [])
        ups = [b for a, b in zip(ks, ks[1:]) if b[1] > a[1] and 0 <= t - b[0] < 0.35]
        if ups:
            g = Image.new("RGBA", L.size, (0, 0, 0, 0))
            ImageDraw.Draw(g).rounded_rectangle((box[0] + 20 * s, ry - rh / 2 + 6 * s, box[2] - 20 * s,
                                                 ry + rh / 2 - 6 * s), int(20 * s), fill=col + (90,))
            L.alpha_composite(g.filter(ImageFilter.GaussianBlur(10)))
    if btn:
        press = btn.get("press_t", 1e9)
        bp = 1.0
        if 0 <= t - press < 0.2:
            bp = 1 - 0.12 * math.sin((t - press) / 0.2 * math.pi)
        bw, bh = 520 * s * bp, 96 * s * bp
        by = box[3] - 72 * s
        bc = tuple(btn.get("color", GOLD))
        done = t >= press + 0.1
        grad_rect(L, (cx - bw / 2, by - bh / 2, cx + bw / 2, by + bh / 2), bh / 2, bc, ORANGE if bc == GOLD else CYAN)
        text_c(ImageDraw.Draw(L), cx, by, btn.get("done_text", btn["text"]) if done else btn["text"],
               int(46 * s), NAVY + (255,))
        if 0 <= t - press < 0.45:
            k = (t - press) / 0.45
            rr = 40 + 170 * k
            ImageDraw.Draw(L).ellipse((cx + 140 * s - rr, by - rr, cx + 140 * s + rr, by + rr),
                                      outline=WHITE + (int(220 * (1 - k)),), width=8)
    out.append(box)


def w_dialog(L, ov, t, age, out):
    """Game dialog: title, lines {text, t, color, size, big} revealed over time, buttons
    {text, t, press_t, color, locked, sub} and a stamp {text, t, color, size, at, angle, fill}; shakes at shake [t, ...]."""
    W, H = L.size
    s = (back(age / 0.3, 2.3) if age < 0.3 else 1.0) * ov.get("scale", 1.0)
    shk = [ts for ts in ov.get("shake", []) if 0 <= t - ts < 0.4]
    jx = 14 * math.sin((t - shk[-1]) * 80) * (1 - (t - shk[-1]) / 0.4) if shk else 0
    lines = ov.get("lines", [])
    btns = ov.get("buttons", [])
    w = ov.get("w", 900) * s
    lh = [(r.get("size", 44) + 26) * s for r in lines]
    h = (112 * s if ov.get("title") else 30 * s) + sum(lh) + len(btns) * 118 * s + 30 * s
    cx = W / 2 + jx
    y0 = H * ov.get("y", 0.12)
    box = (cx - w / 2, y0, cx + w / 2, y0 + h)
    edge = tuple(tuple(c) for c in ov.get("edge", (RED, VIOLET)))
    panel(L, box, 40 * s, edge, alpha=238, glow=90)
    d = ImageDraw.Draw(L)
    y = y0 + 30 * s
    if ov.get("title"):
        ic = ov.get("icon")
        if ic:
            icon(d, ic, box[0] + 70 * s, y0 + 56 * s, 28 * s, edge[0])
        glow_text(L, cx, y0 + 56 * s, ov["title"], int(54 * s), edge[0], glow=110)
        y = y0 + 112 * s
    for r, hh in zip(lines, lh):
        if t >= r.get("t", 0):
            a = clamp01((t - r.get("t", 0)) / 0.12)
            sz = int(r.get("size", 44) * s * (1 + 0.25 * (1 - ease_out((t - r.get("t", 0)) / 0.2))))
            col = tuple(r.get("color", WHITE))
            if r.get("big"):
                glow_text(L, cx, y + hh / 2, r["text"], sz, col, glow=int(150 * a))
            else:
                text_c(ImageDraw.Draw(L), cx, y + hh / 2, r["text"], sz, col[:3] + (int(255 * a),))
        y += hh
    for b in btns:
        if t < b.get("t", 0):
            y += 118 * s
            continue
        press = b.get("press_t", 1e9)
        k = back((t - b.get("t", 0)) / 0.25, 2.0) if t - b.get("t", 0) < 0.25 else 1.0
        bp = 1 - 0.12 * math.sin((t - press) / 0.2 * math.pi) if 0 <= t - press < 0.2 else 1.0
        bw, bh = (w - 120 * s) * k * bp, 96 * s * k * bp
        by = y + 59 * s
        bc = tuple(b.get("color", MINT))
        if b.get("locked"):
            ImageDraw.Draw(L).rounded_rectangle((cx - bw / 2, by - bh / 2, cx + bw / 2, by + bh / 2), int(bh / 2),
                                                fill=(70, 74, 96, 255))
            icon(ImageDraw.Draw(L), "lock", cx - bw / 2 + 56 * s, by, 22 * s, (200, 200, 210))
            text_c(ImageDraw.Draw(L), cx + 20 * s, by, b["text"], int(40 * s * k), (200, 200, 210, 255))
        else:
            if t >= press + 0.08:
                g = Image.new("RGBA", L.size, (0, 0, 0, 0))
                ImageDraw.Draw(g).rounded_rectangle((cx - bw / 2 - 10, by - bh / 2 - 10, cx + bw / 2 + 10,
                                                     by + bh / 2 + 10), int(bh / 2 + 10), fill=bc + (160,))
                L.alpha_composite(g.filter(ImageFilter.GaussianBlur(14)))
            grad_rect(L, (cx - bw / 2, by - bh / 2, cx + bw / 2, by + bh / 2), bh / 2, bc,
                      tuple(b.get("color2", CYAN)))
            text_c(ImageDraw.Draw(L), cx, by, b["text"], int(42 * s * k), NAVY + (255,))
        if 0 <= t - press < 0.45:
            kk = (t - press) / 0.45
            rr = 40 + 170 * kk
            ImageDraw.Draw(L).ellipse((cx + bw / 4 - rr, by - rr, cx + bw / 4 + rr, by + rr),
                                      outline=WHITE + (int(220 * (1 - kk)),), width=8)
        y += 118 * s
    st = ov.get("stamp")
    if st and t >= st["t"]:
        k = clamp01((t - st["t"]) / 0.18)
        sz = int(st.get("size", 92) * (2.2 - 1.2 * ease_out(k)))
        col = tuple(st.get("color", RED))
        g = Image.new("RGBA", L.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(g)
        tw = F(sz).getlength(st["text"])
        sy = y0 + h * st.get("at", 0.5)
        fill = tuple(st["fill"]) + (240,) if st.get("fill") else None     # solid plate: no text shows through
        gd.rounded_rectangle((cx - tw / 2 - 30, sy - sz * 0.75, cx + tw / 2 + 30, sy + sz * 0.75), 18,
                             fill=fill, outline=col + (255,), width=10)
        text_c(gd, cx, sy, st["text"], sz, col + (255,))
        g = g.rotate(st.get("angle", 12), center=(cx, sy), resample=Image.BICUBIC)
        L.alpha_composite(g)
    out.append(box)


WIDGETS.update({"points": w_points, "stat_panel": w_stat_panel, "dialog": w_dialog})


# ------------------------------------------------------------------ V7 widgets (spectator story)
def w_bubble(L, ov, t, age, out):
    """Comic speech bubble anchored to a head: white, black outline, bold coloured text, tail to the
    speaker; optional speaker chip (e.g. MOM + eye icon). Pops in, wobbles, shakes at shake [t]."""
    a = track_at(ov, t)
    if a is None:
        return
    x, y, pps = a
    s = ov.get("scale", 1.0) * (back(age / 0.3, 2.8) if age < 0.3 else 1.0)
    shk = [ts for ts in ov.get("shake", []) if 0 <= t - ts < 0.35]
    jx = 12 * math.sin((t - shk[-1]) * 90) * (1 - (t - shk[-1]) / 0.35) if shk else 0
    txt = ov.get("text", "")
    fs = int(ov.get("size", 64) * s)
    tw = F(fs).getlength(txt)
    w, h = tw + 90 * s, fs * 1.7
    side = ov.get("side", 1)                  # bubble right (1) or left (-1) of the anchor
    cx = x + side * (w / 2 + 30 * s) * ov.get("offset", 0.35) + jx
    cy = y - ov.get("lift", 2.2) * pps - h / 2 + 6 * math.sin(age * 5)
    box = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
    d = ImageDraw.Draw(L)
    tip = (x + side * 10 * s, y - ov.get("lift", 2.2) * pps * 0.45)
    base = [(cx - side * w * 0.12 - 22 * s, box[3] - 8), (cx - side * w * 0.12 + 22 * s, box[3] - 8)]
    d.polygon([base[0], base[1], tip], fill=(0, 0, 0, 255))
    d.rounded_rectangle((box[0] - 7, box[1] - 7, box[2] + 7, box[3] + 7), int(h / 2 + 7), fill=(0, 0, 0, 255))
    d.polygon([(base[0][0] + 7, base[0][1]), (base[1][0] - 7, base[1][1]),
               (tip[0] * 0.85 + (base[0][0] + base[1][0]) / 2 * 0.15, tip[1] * 0.85 + base[0][1] * 0.15)],
              fill=(255, 255, 255, 255))
    d.rounded_rectangle(box, int(h / 2), fill=(255, 255, 255, 255))
    col = tuple(ov.get("color", RED))
    text_c(d, cx, cy, txt, fs, col + (255,), stroke=(0, 0, 0, 255), sw=max(2, fs // 18))
    if ov.get("speaker"):
        sc = tuple(ov.get("speaker_color", CYAN))
        sfs = int(30 * s)
        sw_ = F(sfs).getlength(ov["speaker"]) + 74 * s
        sb = (box[0] + 20 * s, box[1] - 44 * s, box[0] + 20 * s + sw_, box[1] + 4 * s)
        d.rounded_rectangle(sb, int(24 * s), fill=NAVY + (255,), outline=sc + (255,), width=max(2, int(4 * s)))
        icon(d, "eye", sb[0] + 30 * s, (sb[1] + sb[3]) / 2, 16 * s, sc)
        text_c(d, (sb[0] + 50 * s + sb[2]) / 2, (sb[1] + sb[3]) / 2, ov["speaker"], sfs, WHITE + (255,))
        box = (box[0], sb[1], box[2], box[3])
    out.append(box)


def w_toggle(L, ov, t, age, out):
    """Settings switch: label + pill switch that flips OFF -> ON at press_t (glow, burst)."""
    W, H = L.size
    s = (back(age / 0.3, 2.4) if age < 0.3 else 1.0) * ov.get("scale", 1.0)
    w, h = 900 * s, 170 * s
    cx, cy = W / 2, H * ov.get("y", 0.2)
    box = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
    col = tuple(ov.get("color", VIOLET))
    press = ov.get("press_t", 1e9)
    on = clamp01((t - press) / 0.18)
    panel(L, box, 44 * s, (col, CYAN), alpha=240, glow=int(60 + 120 * on))
    d = ImageDraw.Draw(L)
    d.text((box[0] + 50 * s, cy - 34 * s), ov.get("label", "MODE"), font=F(int(58 * s)), fill=WHITE + (255,),
           stroke_width=2, stroke_fill=(0, 0, 0, 200))
    pw, ph = 210 * s, 96 * s
    px0 = box[2] - 50 * s - pw
    pill = (px0, cy - ph / 2, px0 + pw, cy + ph / 2)
    off_c, on_c = (70, 74, 96), col
    pc = tuple(int(off_c[i] + (on_c[i] - off_c[i]) * on) for i in range(3))
    if on > 0:
        g = Image.new("RGBA", L.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).rounded_rectangle((pill[0] - 14, pill[1] - 14, pill[2] + 14, pill[3] + 14), int(ph / 2 + 14),
                                            fill=col + (int(170 * on),))
        L.alpha_composite(g.filter(ImageFilter.GaussianBlur(16)))
    d = ImageDraw.Draw(L)
    d.rounded_rectangle(pill, int(ph / 2), fill=pc + (255,))
    kx = pill[0] + ph / 2 + (pw - ph) * ease_out(on)
    d.ellipse((kx - ph / 2 + 8, cy - ph / 2 + 8, kx + ph / 2 - 8, cy + ph / 2 - 8), fill=WHITE + (255,))
    st = "ON" if on >= 0.5 else "OFF"
    text_c(d, pill[0] + (pw * 0.3 if on >= 0.5 else pw * 0.68), cy, st, int(36 * s), WHITE + (255,))
    if 0 <= t - press < 0.45:
        kk = (t - press) / 0.45
        rr = 50 + 200 * kk
        d.ellipse((kx - rr, cy - rr, kx + rr, cy + rr), outline=WHITE + (int(220 * (1 - kk)),), width=8)
    out.append(box)


def w_map(L, ov, t, age, out):
    """Minimap: night town grid, YOU dot, a dashed route drawn by keys [(t, 0..1)] to a pulsing pin
    with a label (e.g. NO SPECTATOR ZONE)."""
    W, H = L.size
    s = (back(age / 0.3, 2.0) if age < 0.3 else 1.0) * ov.get("scale", 1.0)
    w, h = 880 * s, 640 * s
    cx, cy = W / 2, H * ov.get("y", 0.22)
    box = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
    col = tuple(ov.get("color", (255, 61, 242)))
    panel(L, box, 40 * s, (col, CYAN), fill=(10, 14, 34), alpha=245, glow=90)
    d = ImageDraw.Draw(L)
    ix0, iy0, ix1, iy1 = box[0] + 34 * s, box[1] + 100 * s, box[2] - 34 * s, box[3] - 34 * s
    d.rounded_rectangle((ix0, iy0, ix1, iy1), int(20 * s), fill=(22, 30, 62, 255))
    import random as _r
    rr = _r.Random(4)
    nx, ny = 6, 4
    gw, gh = (ix1 - ix0) / nx, (iy1 - iy0) / ny
    for i in range(nx):                                    # blocks between streets
        for j in range(ny):
            bx, by = ix0 + i * gw, iy0 + j * gh
            c = rr.choice([(52, 64, 110), (60, 74, 125), (44, 56, 98), (70, 60, 120)])
            d.rounded_rectangle((bx + 12 * s, by + 12 * s, bx + gw - 12 * s, by + gh - 12 * s), int(8 * s),
                                fill=c + (255,))
    title = ov.get("title", "SECRET MAP")
    glow_text(L, cx, box[1] + 52 * s, title, int(48 * s), col, glow=90)
    d = ImageDraw.Draw(L)
    you = (ix0 + gw * 1.0, iy0 + gh * 3.0)
    dst = (ix0 + gw * 5.0, iy0 + gh * 1.0)
    path_ = [you, (ix0 + gw * 3.0, you[1]), (ix0 + gw * 3.0, dst[1]), dst]
    prog = keyed(ov.get("keys", [(0, 0), (1, 1)]), t)
    segs = [(a_, b_) for a_, b_ in zip(path_, path_[1:])]
    lens = [math.hypot(b_[0] - a_[0], b_[1] - a_[1]) for a_, b_ in segs]
    tot, acc = sum(lens), 0.0
    lim = prog * tot
    for (a_, b_), ln in zip(segs, lens):
        if acc >= lim:
            break
        k = min(1.0, (lim - acc) / ln)
        e = (a_[0] + (b_[0] - a_[0]) * k, a_[1] + (b_[1] - a_[1]) * k)
        n = int(ln * k / (26 * s))
        for q in range(n):
            u0, u1 = q / max(1, ln * k / (26 * s)), (q + 0.55) / max(1, ln * k / (26 * s))
            d.line([(a_[0] + (e[0] - a_[0]) * u0, a_[1] + (e[1] - a_[1]) * u0),
                    (a_[0] + (e[0] - a_[0]) * min(1, u1), a_[1] + (e[1] - a_[1]) * min(1, u1))],
                   fill=(255, 210, 63, 255), width=max(4, int(10 * s)))
        acc += ln
    d.ellipse((you[0] - 20 * s, you[1] - 20 * s, you[0] + 20 * s, you[1] + 20 * s), fill=CYAN + (255,),
              outline=WHITE + (255,), width=4)
    text_c(d, you[0], you[1] + 44 * s, "YOU", int(30 * s), WHITE + (255,))
    pin_t = ov.get("pin_t", ov["t0"])
    if t >= pin_t:
        k = back((t - pin_t) / 0.3, 2.5) if t - pin_t < 0.3 else 1.0
        pulse = (t - pin_t) % 0.8 / 0.8
        rr_ = 30 * s + 70 * s * pulse
        d.ellipse((dst[0] - rr_, dst[1] - rr_, dst[0] + rr_, dst[1] + rr_), outline=col + (int(255 * (1 - pulse)),),
                  width=6)
        icon(d, "pin", dst[0], dst[1] - 40 * s * k, 46 * s * k, col)
        lab = ov.get("label", "NO SPECTATOR ZONE")
        lfs = int(34 * s * k)
        lw = F(lfs).getlength(lab) + 40 * s
        lb = (dst[0] - lw * 0.75, dst[1] + 18 * s, dst[0] + lw * 0.25, dst[1] + 70 * s)
        d.rounded_rectangle(lb, int(24 * s), fill=col + (255,))
        text_c(d, (lb[0] + lb[2]) / 2, (lb[1] + lb[3]) / 2, lab, lfs, NAVY + (255,))
    out.append(box)


def w_banner(L, ov, t, age, out):
    """Server-wide alert banner: full-width dark red band with flashing edges, icon, a huge first line
    and a second line; glitch slices in the first 0.35 s, shakes at shake [t]."""
    W, H = L.size
    col = tuple(ov.get("color", RED))
    k = ease_out(age / 0.22)
    shk = [ts for ts in ov.get("shake", [ov["t0"]]) if 0 <= t - ts < 0.45]
    jx = 18 * math.sin((t - shk[-1]) * 70) * (1 - (t - shk[-1]) / 0.45) if shk else 0
    h = ov.get("h", 330) * k
    cy = H * ov.get("y", 0.2)
    box = (0, cy - h / 2, W, cy + h / 2)
    g = Image.new("RGBA", L.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(g)
    gd.rectangle(box, fill=(40, 0, 10, 235))
    flash = 0.5 + 0.5 * math.sin(age * 18)
    for yy in (box[1], box[3] - 10):
        gd.rectangle((0, yy, W, yy + 10), fill=col + (int(150 + 105 * flash),))
    L.alpha_composite(g)
    d = ImageDraw.Draw(L)
    l1, l2 = ov.get("line1", "ALERT"), ov.get("line2", "")
    fs1 = int(ov.get("size1", 120) * k)
    tw = F(fs1).getlength(l1)
    if tw > W - 140:
        fs1 = int(fs1 * (W - 140) / tw)
    glow_text(L, W / 2 + jx, cy - h * 0.16, l1, fs1, col, glow=200)
    d = ImageDraw.Draw(L)
    if l2:
        text_c(d, W / 2 - jx * 0.5, cy + h * 0.26, l2, int(ov.get("size2", 58) * k), WHITE + (255,),
               stroke=(0, 0, 0, 255), sw=3)
    if ov.get("icon") and k > 0.5:
        icon(d, ov["icon"], 90, cy - h * 0.16, 44 * k, col)
        icon(d, ov["icon"], W - 90, cy - h * 0.16, 44 * k, col)
    if age < 0.35:                                         # glitch slices
        import random as _r
        rr = _r.Random(int(age * 60))
        arr = np.array(L)
        for _ in range(5):
            y0 = int(rr.uniform(box[1], box[3] - 20))
            hh = int(rr.uniform(8, 30))
            arr[y0:y0 + hh] = np.roll(arr[y0:y0 + hh], int(rr.uniform(-60, 60)), axis=1)
        L.paste(Image.fromarray(arr))
    out.append(box)


WIDGETS.update({"bubble": w_bubble, "toggle": w_toggle, "map": w_map, "banner": w_banner})


# V6.1 single-word captions: the caption never moves, so game UI is pushed out of this band (px, y0..y1).
# Set by the compositor in single-word mode; None = no keep-out (chunk captions place themselves).
CAPTION_KEEPOUT: tuple | None = None


def _keepout_shift(bxs) -> int:
    """Vertical shift (px) that moves a widget's boxes out of CAPTION_KEEPOUT: up if the widget's centre
    is above the band centre, else down. 0 when it does not touch the band."""
    bxs = [b for b in bxs if len(b) >= 4]
    if not bxs:
        return 0
    y0, y1 = CAPTION_KEEPOUT
    top, bot = min(b[1] for b in bxs), max(b[3] for b in bxs)
    if bot <= y0 or top >= y1:
        return 0
    return int(round(y0 - bot)) if (top + bot) / 2 < (y0 + y1) / 2 else int(round(y1 - top))


def _inside_shift(bxs, width: int, margin: int = 24) -> int:
    """Horizontal shift (px) that keeps an object-anchored widget fully inside the frame."""
    bxs = [b for b in bxs if len(b) >= 4]
    if not bxs:
        return 0
    l, r = min(b[0] for b in bxs), max(b[2] for b in bxs)
    if r - l > width - 2 * margin:
        return 0
    if l < margin:
        return int(round(margin - l))
    if r > width - margin:
        return int(round(width - margin - r))
    return 0


def draw_ui(canvas: Image.Image, overlays: list, t: float) -> list:
    """Draw all active ui_* overlays (in list order) onto canvas. Returns drawn boxes."""
    boxes = []
    _BADGES.clear()
    active = [o for o in overlays if o["type"].startswith("ui_") and o["t0"] <= t < o["t1"]]
    if not active:
        return boxes
    L = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    for ov in active:
        kind = ov["type"][3:]
        fn = WIDGETS.get(kind)
        if not fn:
            continue
        age = t - ov["t0"]
        left = ov["t1"] - t
        alpha = min(1.0, age / 0.08, left / 0.15) if ov.get("fade", True) else 1.0
        if alpha >= 0.999 and not CAPTION_KEEPOUT:
            fn(L, ov, t, age, boxes)
            continue
        tmp = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        n0 = len(boxes)
        fn(tmp, ov, t, age, boxes)
        dy = _keepout_shift(boxes[n0:]) if CAPTION_KEEPOUT else 0
        dx = _inside_shift(boxes[n0:], canvas.size[0]) if CAPTION_KEEPOUT else 0
        if dy or dx:
            moved = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
            moved.paste(tmp, (dx, dy))
            tmp = moved
            for i in range(n0, len(boxes)):
                b = boxes[i]
                boxes[i] = (b[0] + dx, b[1] + dy, b[2] + dx, b[3] + dy) + tuple(b[4:])
        if alpha < 0.999:
            a = np.array(tmp)
            a[..., 3] = (a[..., 3] * max(0.0, alpha)).astype(np.uint8)
            tmp = Image.fromarray(a)
        L.alpha_composite(tmp)
    canvas.alpha_composite(L)
    return boxes


# ------------------------------------------------------------------ grading + bloom (V5 look)
def grade(arr: np.ndarray, sat=1.16, contrast=1.06, warmth=0.0, bloom=0.22, lift=0.0) -> np.ndarray:
    """Colour grading on the rendered frame: saturation, gentle S-curve contrast, warmth, bloom."""
    x = arr.astype(np.float32) / 255.0
    g = x.mean(2, keepdims=True)
    x = g + (x - g) * sat
    x = 0.5 + (x - 0.5) * contrast
    if warmth:
        x = x * np.array([1 + 0.06 * warmth, 1 + 0.01 * warmth, 1 - 0.06 * warmth], np.float32)
    if lift:
        x = x + lift
    x = np.clip(x, 0, 1)
    if bloom > 0:
        H, W = arr.shape[:2]
        small = Image.fromarray((x * 255).astype(np.uint8)).resize((W // 6, H // 6), Image.BILINEAR)
        s = np.asarray(small).astype(np.float32) / 255.0
        hi = np.clip((s - 0.72) / 0.28, 0, 1) ** 1.5 * s
        b = Image.fromarray((hi * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(7))
        b = np.asarray(b.resize((W, H), Image.BILINEAR)).astype(np.float32) / 255.0
        x = 1 - (1 - x) * (1 - b * bloom * 1.6)
    return (np.clip(x, 0, 1) * 255).astype(np.uint8)
