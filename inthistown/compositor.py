"""2D compositing and final encode.

Reads the rendered 3D frames, upscales them to 1080x1920 if they were
rendered at a lower internal resolution, draws subtitles and 2D overlays
(money counters, countdowns, warnings, status pills, rarity cards, stamps),
applies transitions / screen effects and pipes everything into FFmpeg.
"""
from __future__ import annotations

import logging
import math
import re
import subprocess
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .config import load_config, path
from .plan.planner import countdown_value
from .ffmpeg import ffmpeg_exe

log = logging.getLogger(__name__)

DANGER = {"negative", "dead", "die", "jail", "prison", "illegal", "never", "nobody", "run", "fake", "behind",
          "locked", "lie", "lies", "lost", "missing", "forgot", "bleeding", "red", "x", "fire", "worst",
          "scream", "stolen", "trapped", "monsters", "afraid", "losing", "awake"}
GOOD = {"rich", "money", "free", "win", "winning", "legendary", "mythic", "gold", "safe", "real", "thank",
        "hero", "strongest", "rarest", "mayor"}


def _hex(h, a=255):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


@lru_cache(maxsize=32)
def font(size: int, fname: str = "Inter-Black.otf"):
    return ImageFont.truetype(str(path("assets/fonts") / fname), size)


def _norm_word(w):
    return re.sub(r"[^a-z0-9$\-']", "", w.lower())


# ------------------------------------------------------------------ subtitles
def build_chunks(timing: list[dict], words_by_beat: list[list[dict]], cfg) -> list[dict]:
    sc = cfg["subtitles"]
    chunks = []
    for bt, ws in zip(timing, words_by_beat):
        hl = {_norm_word(h) for h in bt.get("hl", []) for h in [h] for _ in [0]}
        hl |= {_norm_word(p) for h in bt.get("hl", []) for p in h.split()}
        cur = []
        for i, w in enumerate(ws):
            cur.append(w)
            txt = " ".join(x["text"] for x in cur)
            end_punct = re.search(r"[.!?,;:\"”]$", w["text"]) is not None
            nxt = ws[i + 1]["text"] if i + 1 < len(ws) else ""
            if (len(cur) >= sc["max_words"] or len(txt) + len(nxt) + 1 > sc["max_chars"] or end_punct
                    or i == len(ws) - 1):
                chunks.append({"words": cur, "hl": hl, "beat_t1": bt["t1"]})
                cur = []
    for i, c in enumerate(chunks):
        c["t0"] = c["words"][0]["start"]
        last_end = c["words"][-1]["end"]
        if i + 1 < len(chunks):
            nxt = chunks[i + 1]["words"][0]["start"]
            c["t1"] = nxt if nxt - last_end < 0.5 else last_end + 0.25
        else:
            c["t1"] = last_end + 0.4
        c["t1"] = max(c["t1"], c["t0"] + 0.12)
    return chunks


def word_color(word: str, hl: set, palette: list[str]):
    n = _norm_word(word)
    if n not in hl and n.strip("$-") not in hl:
        return (255, 255, 255, 255)
    if re.search(r"\d", n) or "$" in word:
        return _hex("#ff4040") if word.startswith("-") else _hex(palette[2])
    if n in DANGER:
        return _hex(palette[1])
    if n in GOOD:
        return _hex(palette[2])
    return _hex(palette[0])


def render_chunk(chunk, cfg, W) -> Image.Image:
    sc = cfg["subtitles"]
    size = sc["size"]
    words = [w["text"].replace("“", "\"").replace("”", "\"") for w in chunk["words"]]
    max_w = W - 2 * sc["safe_margin_x"] - 40
    while True:
        f = font(size)
        space = f.getlength(" ")
        widths = [f.getlength(w) for w in words]
        total = sum(widths) + space * (len(words) - 1)
        if total <= max_w or size <= 54:
            break
        size -= 4
    stroke = max(6, int(sc["outline"] * size / sc["size"]))
    asc, desc = f.getmetrics()
    h = asc + desc + 2 * stroke + 16
    im = Image.new("RGBA", (int(total + 2 * stroke + 24), h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = stroke + 12
    # drop shadow first
    for w, ww in zip(words, widths):
        d.text((x + 4, stroke + 9), w, font=f, fill=(0, 0, 0, 140), stroke_width=stroke, stroke_fill=(0, 0, 0, 140))
        x += ww + space
    x = stroke + 12
    for w, ww in zip(words, widths):
        d.text((x, stroke + 4), w, font=f, fill=word_color(w, chunk["hl"], sc["highlight_colors"]),
               stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
        x += ww + space
    return im


# ------------------------------------------------------------------ V6 single-word centred captions
# Luca 2026-12-09 (CAPTION_STANDARD.md, binding for every video): at most ONE spoken word on screen,
# every word on its own (also "a", "the"), the centre of the VISIBLE word (text + outline) exactly at the
# frame centre (540, 960), white with a thick black outline, yellow for key words, a subtle pop,
# no rotation / sliding / crossfade.  The previous word is gone before the next one appears, and no
# word appears before it is spoken.
def caption_text(word: str, upper: bool = True) -> str:
    """Display form of a spoken word: outer punctuation removed ("parents," -> PARENTS), inner
    apostrophes, hyphens, $, % and digits kept."""
    w = word.replace("“", "").replace("”", "").replace("’", "'")
    w = re.sub(r"^[^\w$%\-]+", "", w)
    w = re.sub(r"[^\w%$']+$", "", w)
    w = w.strip("'") if w.count("'") == 1 and (w.startswith("'") or w.endswith("'")) else w
    return (w.upper() if upper else w) or word


def build_single_words(words: list[dict], timing: list[dict], cfg, fps: int, total_frames: int) -> list[dict]:
    """One caption per spoken word, frame-exact and never overlapping.

    f0 = the frame the word starts in (a word never appears before it is spoken; if two words would
    start in the same frame the later one moves one frame on, so every word is shown >= 1 frame).
    f1 = the next word's f0, or `hold` seconds after the word ends when a real pause follows
    (then the screen is empty until the next word is spoken)."""
    sc = cfg["subtitles"]
    hold = float(sc.get("hold", 0.25))
    # key words of each beat -> highlight
    hl_of = []
    for bt in timing:
        n = len([w for w in bt["text"].split() if re.search(r"[A-Za-z0-9]", w)])
        hl = {_norm_word(p) for h in bt.get("hl", []) for p in str(h).split()}
        hl_of += [hl] * n
    caps, prev = [], -1
    for i, w in enumerate(words):
        f0 = max(int(round(w["start"] * fps)), prev + 1)
        caps.append({"i": i, "f0": f0, "word": w, "hl": hl_of[i] if i < len(hl_of) else set()})
        prev = f0
    for k, c in enumerate(caps):
        nxt = caps[k + 1]["f0"] if k + 1 < len(caps) else total_frames
        end_hold = int(round((c["word"]["end"] + hold) * fps))
        c["f1"] = max(c["f0"] + 1, min(nxt, end_hold, total_frames))
        c["t0"], c["t1"] = c["f0"] / fps, c["f1"] / fps
        c["text"] = c["word"]["text"]
        c["shown"] = caption_text(c["text"], sc.get("uppercase", True))
        c["key"] = _norm_word(c["text"]) in c["hl"] or _norm_word(c["text"]).strip("$-") in c["hl"]
        c["words"] = [c["word"]]
    return caps


def render_caption(text: str, key: bool, cfg, W: int):
    """RGBA image of one caption word + the centre (x, y) of its visible text area (text + outline,
    without the soft shadow halo, which is symmetric anyway) inside that image."""
    sc = cfg["subtitles"]
    size = int(sc.get("word_size", 124))
    max_w = float(sc.get("max_width", W - 2 * 90))
    min_size = int(sc.get("min_size", 84))
    while True:
        f = font(size)
        stroke = max(6, int(round(sc.get("word_outline", 11) * size / sc.get("word_size", 124))))
        l, t, r, b = f.getbbox(text, stroke_width=stroke)
        if r - l <= max_w or size <= min_size:
            break
        size -= 4
    pad = stroke + 30
    im_w, im_h = int(r - l + 2 * pad), int(b - t + 2 * pad)
    fill = _hex(sc.get("highlight_color", "#FFE13B")) if key else (255, 255, 255, 255)
    txt = Image.new("RGBA", (im_w, im_h), (0, 0, 0, 0))
    ImageDraw.Draw(txt).text((pad - l, pad - t), text, font=f, fill=fill, stroke_width=stroke,
                             stroke_fill=(0, 0, 0, 255))
    bbox = txt.getchannel("A").getbbox() or (0, 0, im_w, im_h)
    halo = Image.new("RGBA", (im_w, im_h), (0, 0, 0, 0))
    a = txt.getchannel("A").filter(ImageFilter.GaussianBlur(9)).point(lambda v: int(v * 0.55))
    halo.putalpha(a)
    halo.alpha_composite(txt)
    cx, cy = (bbox[0] + bbox[2]) / 2.0, (bbox[1] + bbox[3]) / 2.0
    return halo, (cx, cy), bbox, size


def caption_pop(age: float, pop: bool = True) -> float:
    """Subtle pop: 0.88 -> 1.04 in 60 ms -> 1.0 at 120 ms (no rotation, no sliding)."""
    if not pop or age >= 0.12:
        return 1.0
    if age < 0.06:
        return 0.88 + 0.16 * ease_out(age / 0.06)
    return 1.04 - 0.04 * (age - 0.06) / 0.06


def place_caption(img: Image.Image, centre: tuple, s: float, W: int, H: int, cfg):
    """Scale about the visible-text centre and return (image, x, y, centre) so that centre lands on
    (word_x_center * W, word_y_center * H) - the same point for every word, every frame."""
    X, Y = caption_point(cfg, W, H)
    cx, cy = centre
    if abs(s - 1.0) > 0.004:
        w0, h0 = img.size
        img = img.resize((max(1, int(round(w0 * s))), max(1, int(round(h0 * s)))), Image.BILINEAR)
        cx, cy = cx * img.width / w0, cy * img.height / h0
    return img, int(round(X - cx)), int(round(Y - cy)), (cx, cy)


def caption_point(cfg, W: int, H: int) -> tuple[float, float]:
    sc = cfg["subtitles"]
    return W * float(sc.get("word_x_center", 0.5)), H * float(sc.get("word_y_center", 0.5))


# ------------------------------------------------------------------ widgets
def _rounded(d, box, r, fill, outline=None, width=0):
    d.rounded_rectangle(box, r, fill=fill, outline=outline, width=width)


def _text_center(d, cx, cy, txt, f, fill, stroke=6):
    w = f.getlength(txt)
    asc, desc = f.getmetrics()
    d.text((cx - w / 2, cy - (asc + desc) / 2), txt, font=f, fill=fill, stroke_width=stroke,
           stroke_fill=(0, 0, 0, 255))


def ease_out(x):
    x = min(1, max(0, x))
    return 1 - (1 - x) ** 3


def pop_scale(age, dur=0.22):
    if age >= dur:
        return 1.0
    k = age / dur
    if k < 0.6:
        return 0.7 + 0.45 * ease_out(k / 0.6)
    return 1.15 - 0.15 * (k - 0.6) / 0.4


# a stamp / warning / rarity card under an active countdown moves down by this fraction of H
WIDGET_STACK_DY = 0.075


def draw_widget(canvas: Image.Image, ov: dict, t: float, dy: float = 0.0):
    """dy: extra downward shift (px) so a second widget never covers the top bar (countdown/status)."""
    W, H = canvas.size
    age = t - ov["t0"]
    left = ov["t1"] - t
    alpha = min(1.0, age / 0.12, max(0.0, left) / 0.15)
    if alpha <= 0:
        return
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    typ = ov["type"]
    if typ == "money":
        a, b = ov.get("from", 0), ov.get("to", 0)
        v = a + (b - a) * ease_out(age / 1.3)
        prefix = ov.get("prefix", "$")
        txt = ("-" if v < 0 else "+" if v > 0 and a < 0 else "") + prefix + f"{abs(int(round(v))):,}"
        col = _hex("#ff4040") if v < 0 else _hex("#4cff6a")
        f = font(118)
        if ov.get("label"):
            _text_center(d, W / 2, H * 0.12, ov["label"], font(56), (255, 255, 255, 255), 5)
        _text_center(d, W / 2, H * 0.18, txt, f, col, 9)
    elif typ == "countdown":
        rem = countdown_value(ov, t)
        s = int(math.ceil(rem - 1e-6))
        txt = f"{s // 60}:{s % 60:02d}"
        box = (W / 2 - 190, H * 0.1, W / 2 + 190, H * 0.1 + 150)
        _rounded(d, box, 34, (15, 15, 20, 200), _hex("#ff3b3b"), 8)
        pulse = 1 + 0.06 * math.sin(age * 2 * math.pi)
        _text_center(d, W / 2, box[1] + 75, txt, font(int(100 * pulse)), _hex("#ff4d4d") if s <= 10 else
                     (255, 255, 255, 255), 6)
    elif typ == "warning":
        blink = 0.75 + 0.25 * math.sin(age * 2 * math.pi * 2)
        y = H * 0.2 + dy
        d.rectangle((0, y, W, y + 140), fill=(200, 20, 20, int(220 * blink)))
        for k in range(-2, int(W / 60) + 2):   # hazard stripes
            x0 = k * 60 + (age * 120) % 60
            d.polygon([(x0, y), (x0 + 30, y), (x0 + 10, y + 16), (x0 - 20, y + 16)], fill=(255, 210, 0, 230))
            d.polygon([(x0, y + 124), (x0 + 30, y + 124), (x0 + 10, y + 140), (x0 - 20, y + 140)],
                      fill=(255, 210, 0, 230))
        f = font(62)
        txt = ov.get("text", "WARNING")
        tw = f.getlength(txt)
        cx = W / 2 + 34
        tri_x = cx - tw / 2 - 70
        d.polygon([(tri_x, y + 100), (tri_x + 36, y + 36), (tri_x + 72, y + 100)], fill=(255, 210, 0, 255),
                  outline=(0, 0, 0, 255))
        d.text((tri_x + 29, y + 50), "!", font=font(44), fill=(0, 0, 0, 255))
        _text_center(d, cx, y + 70, txt, f, (255, 255, 255, 255), 6)
    elif typ == "status":
        label = ov.get("label", "STATUS")
        val = str(ov.get("value", ""))
        f1, f2 = font(44), font(58)
        w = f1.getlength(label + ": ") + f2.getlength(val) + 70
        x0 = (W - w) / 2
        y0 = H * 0.115
        _rounded(d, (x0, y0, x0 + w, y0 + 100), 50, (10, 10, 15, 190), _hex(ov.get("color", "#4cff6a")), 6)
        d.text((x0 + 35, y0 + 24), label + ":", font=f1, fill=(230, 230, 230, 255))
        d.text((x0 + 35 + f1.getlength(label + ": "), y0 + 15), val, font=f2, fill=_hex(ov.get("color", "#4cff6a")),
               stroke_width=4, stroke_fill=(0, 0, 0, 255))
    elif typ == "meter":
        # V3: a game-style bar (health / money / size / luck ...) that animates from 'from' to 'to'
        label = str(ov.get("label", "HP"))
        vmax = float(ov.get("max", 100))
        a_, b_ = float(ov.get("from", vmax)), float(ov.get("to", vmax))
        v = a_ + (b_ - a_) * ease_out(min(1.0, max(0.0, (age - 0.15) / 0.9)))
        frac = max(0.0, min(1.0, v / vmax if vmax else 0))
        col = _hex(ov.get("color", "#4cff6a"))
        if frac < 0.25 and b_ < a_:
            col = _hex("#ff3b3b")
        bw, bh = 640, 64
        x0, y0 = (W - bw) / 2, H * 0.115
        f1 = font(44)
        d.text((x0, y0 - 56), label, font=f1, fill=(255, 255, 255, 255), stroke_width=5, stroke_fill=(0, 0, 0, 255))
        unit = str(ov.get("unit", ""))
        txt = (ov.get("prefix", "") + f"{int(round(v)):,}" + unit)
        tw = f1.getlength(txt)
        d.text((x0 + bw - tw, y0 - 56), txt, font=f1, fill=col, stroke_width=5, stroke_fill=(0, 0, 0, 255))
        _rounded(d, (x0, y0, x0 + bw, y0 + bh), 20, (10, 10, 15, 210), (255, 255, 255, 255), 5)
        if frac > 0.005:
            pulse = 1.0 if b_ >= a_ else (0.85 + 0.15 * math.sin(age * 12))
            _rounded(d, (x0 + 9, y0 + 9, x0 + 9 + (bw - 18) * frac, y0 + bh - 9), 13,
                     tuple(int(c * pulse) for c in col[:3]) + (255,))
    elif typ == "rarity":
        tier = ov.get("tier", "COMMON")
        col = _hex(ov.get("color", "#c8c8c8"))
        sc = pop_scale(age, 0.3)
        cw, ch = 620 * sc, 210 * sc
        cx, cy = W / 2, H * 0.2 + dy
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        _rounded(gd, (cx - cw / 2 - 30, cy - ch / 2 - 30, cx + cw / 2 + 30, cy + ch / 2 + 30), 60,
                 col[:3] + (150,))
        glow = glow.filter(ImageFilter.GaussianBlur(28))
        layer.alpha_composite(glow)
        _rounded(d, (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2), 40, (18, 18, 26, 235), col, 10)
        _text_center(d, cx, cy - ch * 0.2, "RARITY", font(max(10, int(40 * sc))), (220, 220, 220, 255), 3)
        _text_center(d, cx, cy + ch * 0.12, tier, font(max(10, int(96 * sc))), col, 7)
    elif typ == "stamp":
        sc = max(1.0, 2.2 - age * 7)
        txt = ov.get("text", "APPROVED")
        col = _hex(ov.get("color", "#ff3b3b"))
        f = font(int(96 * sc))
        tw = f.getlength(txt)
        st = Image.new("RGBA", (int(tw + 120), int(220 * sc)), (0, 0, 0, 0))
        sd = ImageDraw.Draw(st)
        sd.rounded_rectangle((8, 8, st.width - 8, st.height - 8), 24, outline=col, width=int(12 * sc))
        _text_center(sd, st.width / 2, st.height / 2, txt, f, col, 4)
        st = st.rotate(-12, expand=True, resample=Image.BICUBIC)
        layer.alpha_composite(st, (int(W / 2 - st.width / 2), int(H * 0.22 + dy - st.height / 2)))
    if alpha < 1:
        a = np.array(layer)
        a[..., 3] = (a[..., 3] * alpha).astype(np.uint8)
        layer = Image.fromarray(a)
    canvas.alpha_composite(layer)


# ------------------------------------------------------------------ screen fx
def vignette_mask(W, H, strength=0.35):
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((x - W / 2) / (W / 2)) ** 2 + ((y - H / 2) / (H / 2)) ** 2)
    return np.clip(1 - strength * np.clip(d - 0.55, 0, None) ** 1.6, 0, 1)[..., None]


def apply_screen_fx(img: np.ndarray, fxs: list, t: float, vig: np.ndarray, vig_strong: np.ndarray, rng):
    out = img.astype(np.float32)
    for ov in fxs:
        age = t - ov["t0"]
        k = ov["fx"]
        if k == "glitch" and (age < 0.35 or rng.random() < 0.05):
            sh = 14
            out[..., 0] = np.roll(out[..., 0], sh, 1)
            out[..., 2] = np.roll(out[..., 2], -sh, 1)
            for _ in range(4):
                y0 = rng.integers(0, out.shape[0] - 80)
                hh = rng.integers(20, 80)
                out[y0:y0 + hh] = np.roll(out[y0:y0 + hh], int(rng.integers(-60, 60)), 1)
        elif k == "flash" and age < 0.3:
            a = 1 - age / 0.3
            out = out * (1 - 0.85 * a) + 255 * 0.85 * a
        elif k == "freeze":
            g = out.mean(2, keepdims=True)
            out = out * 0.55 + g * 0.45
            out = out * np.array([0.85, 0.95, 1.12])
        elif k in ("red", "alarm"):
            pulse = 0.5 + 0.5 * math.sin(age * 2 * math.pi * (1.6 if k == "alarm" else 0.8))
            red = (1 - vig_strong) * (120 + 80 * pulse)
            out[..., 0] += red[..., 0]
            out[..., 1:] *= (1 - 0.25 * (1 - vig_strong))
        elif k == "dark":
            out *= vig_strong
        elif k == "golden":
            out = out * np.array([1.08, 1.0, 0.86]) + np.array([12, 6, 0])
    out *= vig
    return np.clip(out, 0, 255).astype(np.uint8)


def whip(img: np.ndarray, k: float):
    """Horizontal motion smear for scene transitions."""
    if k <= 0:
        return img
    acc = img.astype(np.float32)
    n = 6
    for i in range(1, n):
        acc += np.roll(img, int(i * 22 * k), 1)
    return (acc / n).astype(np.uint8)


def punch_state(punches, t):
    """Zoom factor and shake amplitude (px) at time t."""
    zoom, amp = 1.0, 0.0
    for p in punches:
        dt = t - p["t"]
        if dt < 0 or dt > 1.2:
            continue
        if p["kind"] == "punch":
            zoom += p["amount"] * smoothstep_(dt / 0.07) * math.exp(-max(0.0, dt - 0.07) / 0.38)
        elif p["kind"] == "shake" and dt < 0.3:
            amp = max(amp, 16 * p["amount"] * (1 - dt / 0.3))
    return min(zoom, 1.18), amp


def smoothstep_(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def crop_zoom(arr: np.ndarray, z: float, cy_frac: float = 0.42):
    """Zoom into the frame (centre slightly above the middle, where faces usually are)."""
    H, W = arr.shape[:2]
    w, h = int(W / z), int(H / z)
    x0 = (W - w) // 2
    y0 = int(min(max(0, H * cy_frac - h * cy_frac), H - h))
    im = Image.fromarray(arr[y0:y0 + h, x0:x0 + w]).resize((W, H), Image.BILINEAR)
    return np.asarray(im)


# ------------------------------------------------------------------ V5 subtitle placement
_SUB_UI_STATS: dict = {}
SUB_SLOTS = (0.62, 0.69, 0.55, 0.74, 0.48)    # preferred first; all above the YouTube UI (<= 0.75)


def _place_subtitles(chunks, imgs, ui_ovs, v, sc, fps):
    """Choose a vertical slot per subtitle chunk so it never overlaps a game UI widget.
    Measured, not assumed: the UI is drawn (off screen) for every 3rd frame of the chunk."""
    from .ui_game import draw_ui
    W, H = v["width"], v["height"]
    blank = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    out, worst = {}, 0
    for ci, (c, img) in enumerate(zip(chunks, imgs)):
        boxes = []
        f0, f1 = int(c["t0"] * fps), int(c["t1"] * fps)
        for f in range(f0, f1 + 1, 3):
            boxes += draw_ui(blank, ui_ovs, f / fps)
        best, best_ov = sc["y_center"], None
        for slot in SUB_SLOTS:
            yc = H * slot
            sb = (W / 2 - img.width / 2, yc - img.height / 2, W / 2 + img.width / 2, yc + img.height / 2)
            ov = 0.0
            for b in boxes:
                ix = max(0.0, min(sb[2], b[2]) - max(sb[0], b[0]))
                iy = max(0.0, min(sb[3], b[3]) - max(sb[1], b[1]))
                ov = max(ov, ix * iy)
            if best_ov is None or ov < best_ov - 1:
                best, best_ov = yc, ov
            if ov <= 0:
                break
        out[ci] = best
        if best_ov:
            worst = max(worst, best_ov)
    _SUB_UI_STATS.clear()
    _SUB_UI_STATS.update({"chunks": len(chunks), "moved": sum(1 for y in out.values()
                                                               if abs(y - H * sc["y_center"]) > 1),
                          "max_overlap_px2": round(worst, 1)})
    return out


# ------------------------------------------------------------------ main
def composite(frames_dir: Path, plan: dict, words: list[dict], audio_wav: Path, out_mp4: Path,
              progress=None, preview=False) -> dict:
    cfg = load_config()
    v = cfg["video"]
    W, H, fps = v["width"], v["height"], v["fps"]
    if preview:
        W, H = W // 2, H // 2
    F = plan["frames"]
    timing = plan["timing"]
    # words per beat
    words_by_beat = []
    idx = 0
    for bt in timing:
        n = len([w for w in bt["text"].split() if re.search(r"[A-Za-z0-9]", w)])
        words_by_beat.append(words[idx: idx + n])
        idx += n
    sc = cfg["subtitles"]
    single = sc.get("mode", "single_word") == "single_word"
    overlays = plan["overlays"]
    from . import ui_game
    from .ui_game import draw_ui, grade
    ui_game.CAPTION_KEEPOUT = tuple(sc.get("ui_keepout_px", (850, 1070))) if single else None
    ui_ovs = [o for o in overlays if o["type"].startswith("ui_")]
    grades = [o for o in overlays if o["type"] == "grade"]
    if single:
        # V6: one centred word at a time; the caption position never moves (UI must avoid it)
        chunks = build_single_words(words, timing, cfg, fps, F)
        cap_imgs = [render_caption(c["shown"], c["key"], cfg, v["width"]) for c in chunks]
        word_at = -np.ones(F, np.int32)
        for k, c in enumerate(chunks):
            word_at[c["f0"]:min(F, c["f1"])] = k
        chunk_y = {}
    else:
        chunks = build_chunks(timing, words_by_beat, cfg)
        chunk_imgs = [render_chunk(c, cfg, v["width"]) for c in chunks]
        # V5 game UI: subtitles are placed per chunk where they do not collide with the UI
        chunk_y = _place_subtitles(chunks, chunk_imgs, ui_ovs, v, sc, fps) if ui_ovs else {}
    cap_stats = {"frames_with_caption": 0, "max_words_visible": 0, "ui_overlap_frames": 0,
                 "ui_overlap_max_px2": 0.0, "max_centre_err_px": 0.0}
    widgets = [o for o in overlays if o["type"] in ("money", "countdown", "warning", "status", "rarity", "stamp",
                                                    "meter")]
    screen = [o for o in overlays if o["type"] == "screen_fx"]
    trans = [o for o in overlays if o["type"] == "transition"]
    punches = plan.get("punches") or [{"t": e["t"], "kind": "shake", "amount": 1.0}
                                      for e in plan["sfx"] if e["name"] in ("boom",)]
    vig = vignette_mask(v["width"], v["height"], 0.35)
    vig_strong = vignette_mask(v["width"], v["height"], 1.3)
    rng = np.random.default_rng(1)
    ext = "jpg" if (frames_dir / "00000.jpg").exists() else "png"
    cmd = [ffmpeg_exe(), "-hide_banner", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-i", str(audio_wav),
           "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast" if preview else v["preset"],
           "-crf", str(v["crf"] + (6 if preview else 0)), "-pix_fmt", "yuv420p", "-profile:v", "high",
           "-r", str(fps), "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest",
           "-movflags", "+faststart", str(out_mp4)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    sub_report = []
    y_center = int(v["height"] * sc["y_center"])
    x_center = (sc["safe_margin_x"] + (v["width"] - sc["safe_margin_x"] - 40)) / 2 + 0
    prev_img = None
    missing = 0
    try:
        for f in range(F):
            t = f / fps
            fp = frames_dir / f"{f:05d}.{ext}"
            if fp.exists():
                im = Image.open(fp).convert("RGB")
                prev_img = im
            else:
                missing += 1
                im = prev_img or Image.new("RGB", (v["width"], v["height"]), (0, 0, 0))
            if im.size != (v["width"], v["height"]):
                im = im.resize((v["width"], v["height"]), Image.LANCZOS)
            arr = np.asarray(im)
            if plan.get("directed"):
                g = dict(sat=1.16, contrast=1.06, warmth=0.0, bloom=0.22)
                for o in grades:
                    if o["t0"] <= t < o["t1"]:
                        g.update({k: o[k] for k in ("sat", "contrast", "warmth", "bloom", "lift") if k in o})
                arr = grade(arr, **g)
            active_fx = [o for o in screen if o["t0"] <= t < o["t1"]]
            arr = apply_screen_fx(arr, active_fx, t, vig, vig_strong, rng)
            for tr in trans:
                if tr["t0"] - 0.1 <= t < tr["t1"]:
                    k = 1 - abs((t - tr["t0"]) / 0.12)
                    if tr["style"] == "whip":
                        arr = whip(arr, max(0, k))
                    else:
                        a = max(0.0, 1 - (t - tr["t0"]) / 0.22) if t >= tr["t0"] else 0
                        arr = np.clip(arr.astype(np.float32) * (1 - 0.7 * a) + 255 * 0.7 * a, 0, 255).astype(np.uint8)
            # camera layer: punch-in zooms on key words / hits, decaying shake on impacts
            zoom, amp = punch_state(punches, t)
            if zoom > 1.002:
                arr = crop_zoom(arr, zoom)
            if amp > 0.5:
                arr = np.roll(arr, (int(rng.uniform(-amp, amp)), int(rng.uniform(-amp, amp))), (0, 1))
            canvas = Image.fromarray(arr).convert("RGBA")
            active = [ov for ov in widgets if ov["t0"] <= t < ov["t1"]]
            top_bar = any(ov["type"] in ("countdown", "status", "meter") for ov in active)
            for ov in active:
                lower = top_bar and ov["type"] in ("stamp", "warning", "rarity")
                draw_widget(canvas, ov, t, WIDGET_STACK_DY * canvas.size[1] if lower else 0.0)
            ui_boxes = draw_ui(canvas, ui_ovs, t) if ui_ovs else []
            if single:
                k = int(word_at[f]) if f < F else -1
                if k >= 0:
                    c = chunks[k]
                    img, centre, bbox, size = cap_imgs[k]
                    age = t - c["t0"]
                    sim, x, y, (cx, cy) = place_caption(img, centre, caption_pop(age, sc.get("pop", True)),
                                                        v["width"], v["height"], cfg)
                    canvas.alpha_composite(sim, (x, y))
                    sx = sim.width / img.width
                    vb = (x + bbox[0] * sx, y + bbox[1] * sx, x + bbox[2] * sx, y + bbox[3] * sx)
                    PX, PY = caption_point(cfg, v["width"], v["height"])
                    err = max(abs((vb[0] + vb[2]) / 2 - PX), abs((vb[1] + vb[3]) / 2 - PY))
                    cap_stats["frames_with_caption"] += 1
                    cap_stats["max_words_visible"] = max(cap_stats["max_words_visible"], 1)
                    cap_stats["max_centre_err_px"] = round(max(cap_stats["max_centre_err_px"], err), 2)
                    ov_px = 0.0
                    for b in ui_boxes:
                        ix = max(0.0, min(vb[2], b[2]) - max(vb[0], b[0]))
                        iy = max(0.0, min(vb[3], b[3]) - max(vb[1], b[1]))
                        ov_px = max(ov_px, ix * iy)
                    if ov_px > 400:
                        cap_stats["ui_overlap_frames"] += 1
                        cap_stats["ui_overlap_max_px2"] = round(max(cap_stats["ui_overlap_max_px2"], ov_px), 1)
                    if f == c["f0"]:
                        sub_report.append({"i": k, "t0": c["t0"], "t1": c["t1"], "text": c["shown"],
                                           "size": size, "x0": round(vb[0], 1), "x1": round(vb[2], 1),
                                           "y0": round(vb[1], 1), "y1": round(vb[3], 1),
                                           "cx": round((vb[0] + vb[2]) / 2, 1), "cy": round((vb[1] + vb[3]) / 2, 1)})
            # subtitles (legacy word groups)
            for ci, c in enumerate(chunks if not single else []):
                if c["t0"] <= t < c["t1"]:
                    img = chunk_imgs[ci]
                    age = t - c["t0"]
                    s = 1.0
                    if age < 0.12:
                        s = 0.8 + 0.3 * math.sin(age / 0.12 * math.pi / 2) + 0.0
                    elif age < 0.2:
                        s = 1.1 - (age - 0.12) / 0.08 * 0.1
                    if abs(s - 1) > 0.01:
                        img = img.resize((max(1, int(img.width * s)), max(1, int(img.height * s))), Image.BILINEAR)
                    x = int(x_center - img.width / 2)
                    y = int(chunk_y.get(ci, y_center) - img.height / 2)
                    canvas.alpha_composite(img, (max(0, x), y))
                    if age < 1 / fps:
                        sub_report.append({"i": ci, "t0": c["t0"], "t1": c["t1"],
                                           "text": " ".join(w["text"] for w in c["words"]),
                                           "x0": x, "x1": x + img.width, "y0": y, "y1": y + img.height})
            out = canvas.convert("RGB")
            if preview:
                out = out.resize((W, H), Image.BILINEAR)
            proc.stdin.write(out.tobytes())
            if progress and f % 30 == 0:
                progress(f / F)
    finally:
        proc.stdin.close()
        proc.wait()
    if proc.returncode != 0:
        raise RuntimeError("ffmpeg encode failed")
    return {"chunks": [{"t0": c["t0"], "t1": c["t1"], "text": " ".join(w["text"] for w in c["words"]),
                        **({"f0": c["f0"], "f1": c["f1"], "shown": c["shown"], "key": c["key"],
                            "start": c["word"]["start"], "end": c["word"]["end"]} if single else {})}
                       for c in chunks], "subtitle_layout": sub_report, "missing_frames": missing,
            "caption_mode": "single_word" if single else "chunks", "caption_stats": cap_stats,
            "subtitle_ui_overlap": _SUB_UI_STATS.copy(),
            "render_size": list(Image.open(next(frames_dir.glob(f"*.{ext}"))).size) if F else None}
