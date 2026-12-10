"""Self-made sound effects and ambience beds (numpy synthesis).

Everything here is generated procedurally, so it is free of third-party rights.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

SR = 48000


def _t(d):
    return np.arange(int(d * SR)) / SR


def _env(n, a=0.005, r=0.2, sustain=None):
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-4))
    rel = np.exp(-np.maximum(0, t - a) / max(r, 1e-4))
    return e * rel


def _noise(d, seed=0):
    return np.random.default_rng(seed).uniform(-1, 1, int(d * SR))


def _lp(x, cutoff):
    a = math.exp(-2 * math.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):
        acc = (1 - a) * v + a * acc
        y[i] = acc
    return y


def _lp_fast(x, cutoff):
    from scipy.signal import butter, lfilter
    b, a = butter(2, min(0.99, cutoff / (SR / 2)))
    return lfilter(b, a, x)


def _hp_fast(x, cutoff):
    from scipy.signal import butter, lfilter
    b, a = butter(2, min(0.99, cutoff / (SR / 2)), "high")
    return lfilter(b, a, x)


def _norm(x, peak=0.9):
    m = np.abs(x).max() or 1
    return (x / m * peak).astype(np.float32)


def sfx_pop():
    t = _t(0.12)
    f = 900 * np.exp(-t * 25) + 300
    return _norm(np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(len(t), 0.002, 0.03))


def sfx_boom():
    t = _t(1.4)
    f = 110 * np.exp(-t * 3) + 32
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(len(t), 0.004, 0.5)
    x += _lp_fast(_noise(1.4, 1), 900) * _env(len(t), 0.002, 0.18) * 0.8
    return _norm(np.tanh(x * 1.8))


def sfx_sting():
    t = _t(1.2)
    x = np.zeros_like(t)
    for f, g in ((220, 1), (233.1, 0.8), (329.6, 0.6), (466.2, 0.4)):
        x += g * np.sin(2 * np.pi * f * t) * (1 + 0.3 * np.sin(2 * np.pi * 7 * t))
    x *= _env(len(t), 0.01, 0.5)
    x += _hp_fast(_noise(1.2, 2), 3000) * _env(len(t), 0.001, 0.08) * 0.4
    return _norm(x)


def sfx_cash():
    out = np.zeros(int(0.9 * SR))
    for k, (f, d) in enumerate(((2093, 0.0), (2637, 0.08), (3136, 0.16))):
        t = _t(0.6)
        s = (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * 2.01 * f * t)) * _env(len(t), 0.002, 0.18)
        i = int(d * SR)
        out[i:i + len(s)] += s
    out[:int(0.05 * SR)] += _hp_fast(_noise(0.05, 3), 2000) * 0.5
    return _norm(out)


def sfx_heartbeat():
    out = np.zeros(int(1.6 * SR))
    for start in (0.0, 0.28, 0.8, 1.08):
        t = _t(0.25)
        s = np.sin(2 * np.pi * 55 * t) * _env(len(t), 0.003, 0.06)
        i = int(start * SR)
        out[i:i + len(s)] += s * (1 if start in (0.0, 0.8) else 0.7)
    return _norm(np.tanh(out * 2))


def sfx_whoosh():
    d = 0.55
    n = _noise(d, 4)
    t = _t(d)
    env = np.sin(np.pi * t / d) ** 2
    x = _lp_fast(n, 2500) * env
    x = x * (0.6 + 0.4 * np.sin(2 * np.pi * 1.2 * t))
    return _norm(x, 0.7)


def sfx_ding():
    t = _t(1.0)
    x = (np.sin(2 * np.pi * 1568 * t) + 0.4 * np.sin(2 * np.pi * 3136 * t) + 0.2 * np.sin(2 * np.pi * 4704 * t))
    return _norm(x * _env(len(t), 0.002, 0.35))


def sfx_glitch():
    rng = np.random.default_rng(5)
    out = []
    for _ in range(9):
        d = rng.uniform(0.02, 0.06)
        t = _t(d)
        kind = rng.integers(3)
        if kind == 0:
            s = np.sign(np.sin(2 * np.pi * rng.uniform(200, 1200) * t))
        elif kind == 1:
            s = _noise(d, int(rng.integers(100)))
        else:
            s = np.zeros_like(t)
        out.append(s * 0.6)
    return _norm(np.concatenate(out), 0.6)


def sfx_magic():
    t = _t(1.3)
    x = np.zeros_like(t)
    rng = np.random.default_rng(6)
    for k in range(14):
        f = 1200 * 2 ** (k / 7)
        st = k * 0.06
        e = np.where(t > st, np.exp(-(t - st) * 6), 0)
        x += np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) * e
    return _norm(x * _env(len(t), 0.01, 0.6))


def sfx_alarm():
    t = _t(1.6)
    f = 700 + 250 * np.sign(np.sin(2 * np.pi * 2.5 * t))
    x = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.5
    return _norm(_lp_fast(x, 3000) * _env(len(t), 0.01, 1.2), 0.55)


def sfx_sad():
    t = _t(1.8)
    x = np.zeros_like(t)
    for f, st in ((392, 0), (349.2, 0.35), (311.1, 0.7), (293.7, 1.05)):
        e = np.where(t > st, np.exp(-(t - st) * 3), 0) * (t > st)
        x += np.sin(2 * np.pi * f * t) * e
    return _norm(x, 0.6)


def sfx_freeze():
    t = _t(1.2)
    f = 3000 * np.exp(-t * 2) + 400
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(len(t), 0.003, 0.4)
    x += _hp_fast(_noise(1.2, 7), 5000) * _env(len(t), 0.003, 0.3) * 0.5
    return _norm(x, 0.7)


def sfx_tick():
    t = _t(0.05)
    return _norm(_hp_fast(_noise(0.05, 8), 3000) * _env(len(t), 0.0005, 0.008), 0.7)


def sfx_rewind():
    t = _t(0.9)
    f = 300 + 1500 * t
    x = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.4 + _noise(0.9, 9) * 0.2
    return _norm(_lp_fast(x, 4000) * np.sin(np.pi * t / 0.9), 0.6)


def sfx_party():
    x = sfx_pop()
    out = np.zeros(int(1.2 * SR))
    for k in range(6):
        i = int(k * 0.09 * SR)
        out[i:i + len(x)] += x * (1 - k * 0.1)
    out[: int(0.6 * SR)] += _hp_fast(_noise(0.6, 10), 1500) * _env(int(0.6 * SR), 0.01, 0.2) * 0.4
    return _norm(out)


# ------------------------------------------------------------- action / foley (v2)
def _step(seed, run=True):
    """One footstep: low thump + short gritty scuff (sneaker on hard floor)."""
    rng = np.random.default_rng(seed)
    d = 0.16 if run else 0.2
    t = _t(d)
    f0 = rng.uniform(85, 110)
    thump = np.sin(2 * np.pi * np.cumsum(f0 * np.exp(-t * 18) + 45) / SR) * _env(len(t), 0.002, 0.03)
    scuff = _lp_fast(_hp_fast(_noise(d, seed + 50), 900), rng.uniform(3500, 5200)) * _env(len(t), 0.001, 0.018)
    return _norm(thump * 0.9 + scuff * (0.7 if run else 0.45), 0.8)


def sfx_door_slam():
    t = _t(0.9)
    body = np.sin(2 * np.pi * np.cumsum(70 * np.exp(-t * 4) + 40) / SR) * _env(len(t), 0.002, 0.18)
    crack = _lp_fast(_noise(0.9, 21), 2500) * _env(len(t), 0.001, 0.04)
    rattle = _hp_fast(_noise(0.9, 22), 1800) * _env(len(t), 0.02, 0.12) * 0.25 * (np.sin(2 * np.pi * 26 * t) > 0)
    return _norm(np.tanh((body + crack * 0.9 + rattle) * 1.5), 0.9)


def sfx_door_creak():
    t = _t(1.1)
    f = 230 + 90 * np.sin(2 * np.pi * 0.9 * t) + 40 * np.sin(2 * np.pi * 7 * t)
    x = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.3
    x = _lp_fast(_hp_fast(x, 400), 2200) * np.sin(np.pi * t / 1.1) ** 0.5
    return _norm(x, 0.55)


def sfx_impact():
    """Body hit / fall on the floor."""
    t = _t(0.6)
    x = np.sin(2 * np.pi * np.cumsum(95 * np.exp(-t * 9) + 38) / SR) * _env(len(t), 0.001, 0.12)
    x += _lp_fast(_noise(0.6, 23), 1400) * _env(len(t), 0.001, 0.05) * 0.8
    return _norm(np.tanh(x * 1.6), 0.9)


def sfx_grab():
    """Quick cloth grab / hand slap."""
    t = _t(0.25)
    x = _lp_fast(_hp_fast(_noise(0.25, 24), 600), 6000) * _env(len(t), 0.001, 0.035)
    x += np.sin(2 * np.pi * 160 * t) * _env(len(t), 0.001, 0.03) * 0.6
    return _norm(x, 0.75)


def sfx_bass_hit():
    """Cinematic sub drop for reveals / plot twists."""
    t = _t(2.2)
    x = np.sin(2 * np.pi * np.cumsum(60 * np.exp(-t * 1.4) + 28) / SR) * _env(len(t), 0.005, 0.9)
    x += _lp_fast(_noise(2.2, 25), 600) * _env(len(t), 0.002, 0.25) * 0.5
    return _norm(np.tanh(x * 1.4), 0.95)


def sfx_riser():
    """2 s tension build that ends exactly at the end of the file (placed before twists)."""
    d = 2.0
    t = _t(d)
    k = (t / d) ** 2
    x = _hp_fast(_noise(d, 26), 1500) * k * 0.5
    f = 180 + 900 * k
    x += np.sin(2 * np.pi * np.cumsum(f) / SR) * k * 0.35
    x *= np.minimum(1, (d - t) / 0.02)
    return _norm(x, 0.7)


def sfx_beep():
    t = _t(0.16)
    x = np.sign(np.sin(2 * np.pi * 1760 * t)) * 0.4 + np.sin(2 * np.pi * 1760 * t) * 0.6
    return _norm(_lp_fast(x, 5000) * _env(len(t), 0.002, 0.08) * (t < 0.12), 0.6)


def sfx_whoosh_short():
    d = 0.32
    t = _t(d)
    x = _lp_fast(_hp_fast(_noise(d, 27), 300), 3200) * np.sin(np.pi * t / d) ** 3
    return _norm(x, 0.65)


def sfx_gasp_hit():
    """Short dramatic stab for surprises (noise + thump, not musical, to stay clear of the music)."""
    t = _t(0.7)
    x = _lp_fast(_noise(0.7, 28), 3500) * _env(len(t), 0.001, 0.06)
    x += np.sin(2 * np.pi * np.cumsum(140 * np.exp(-t * 6) + 50) / SR) * _env(len(t), 0.002, 0.2)
    return _norm(np.tanh(x * 1.3), 0.85)


def sfx_grow():
    """rising cartoon 'bwoing' (body or head grows)"""
    t = _t(0.55)
    f = 180 * 2 ** (t / 0.55 * 2.2)
    vib = 1 + 0.06 * np.sin(2 * np.pi * 18 * t)
    x = np.sin(2 * np.pi * np.cumsum(f * vib) / SR) + 0.35 * np.sin(4 * np.pi * np.cumsum(f * vib) / SR)
    return _norm(x * _env(len(t), 0.01, 0.35))


def sfx_shrink():
    """falling squeaky slide (character shrinks)"""
    t = _t(0.5)
    f = 1400 * 2 ** (-t / 0.5 * 2.5)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR)
    x = np.sign(x) * np.abs(x) ** 0.6 * 0.5 + x * 0.5
    return _norm(_lp_fast(x, 5000) * _env(len(t), 0.005, 0.3))


def sfx_teleport():
    """phaser sweep up + sparkle tail (vanish / appear)"""
    t = _t(0.6)
    f = 300 * 2 ** (t / 0.6 * 3)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(2 * np.pi * 7 * t) ** 2
    rng = np.random.default_rng(9)
    for k in range(6):
        st = 0.25 + k * 0.05
        e = np.where(t > st, np.exp(-(t - st) * 18), 0)
        x += 0.4 * np.sin(2 * np.pi * (2400 + 300 * k) * t + rng.uniform(0, 6)) * e
    return _norm(x * _env(len(t), 0.01, 0.4))


# ---- ambience beds (seamless loops, mixed very low under the music)
def _loop(x, xf=0.3):
    n = int(xf * SR)
    head, tail = x[:n].copy(), x[-n:].copy()
    f = np.linspace(0, 1, n)
    x = x[:-n].copy()
    x[:n] = head * f + tail * (1 - f)
    return x


def amb_city():
    d = 6.3
    t = _t(d)
    rumble = _lp_fast(_noise(d, 30), 180) * 1.2
    traffic = _lp_fast(_noise(d, 31), 900) * (0.4 + 0.3 * np.sin(2 * np.pi * 0.15 * t) ** 2)
    return _norm(_loop(rumble + traffic * 0.5), 0.5)


def amb_room():
    d = 6.3
    x = _lp_fast(_noise(d, 32), 250) + _hp_fast(_lp_fast(_noise(d, 33), 3000), 1500) * 0.05
    return _norm(_loop(x), 0.35)


def amb_hospital():
    d = 6.3
    x = _lp_fast(_noise(d, 34), 220) * 0.6
    t = _t(0.12)
    beep = np.sin(2 * np.pi * 1000 * t) * _env(len(t), 0.003, 0.05)
    for st in np.arange(0.2, d - 0.5, 1.05):
        i = int(st * SR)
        x[i:i + len(beep)] += beep * 0.35
    return _norm(_loop(x), 0.45)


def amb_crowd():
    d = 6.3
    rng = np.random.default_rng(35)
    x = _lp_fast(_noise(d, 36), 500) * 0.4
    for _ in range(40):          # murmured syllables: band-limited noise blips
        st, ln = rng.uniform(0, d - 0.4), rng.uniform(0.08, 0.25)
        i, n = int(st * SR), int(ln * SR)
        x[i:i + n] += _lp_fast(_hp_fast(_noise(ln, int(rng.integers(1000))), 250), 1600)[:n] * np.hanning(n) * 0.5
    return _norm(_loop(x), 0.4)




# ------------------------------------------------------------- V5 game interface + action library
def _tone(f, d, a=0.003, r=0.1, kind="sine", vib=0.0):
    t = _t(d)
    ph = 2 * np.pi * np.cumsum(np.full(len(t), f) * (1 + vib * np.sin(2 * np.pi * 6 * t))) / SR
    if kind == "square":
        s = np.sign(np.sin(ph)) * 0.6
    elif kind == "saw":
        s = 2 * ((ph / (2 * np.pi)) % 1) - 1
    elif kind == "tri":
        s = 2 * np.abs(2 * ((ph / (2 * np.pi)) % 1) - 1) - 1
    else:
        s = np.sin(ph)
    return s * _env(len(t), a, r)


def _place(total, parts):
    out = np.zeros(int(total * SR))
    for start, s in parts:
        i = int(start * SR)
        j = min(len(out), i + len(s))
        out[i:j] += s[:j - i]
    return out


def _shimmer(d, seed=0, f0=4000):
    rng = np.random.default_rng(seed)
    out = np.zeros(int(d * SR))
    for k in range(int(d * 40)):
        f = rng.uniform(f0, f0 * 2.2)
        s = _tone(f, 0.08, 0.001, 0.03) * rng.uniform(0.2, 0.5)
        i = int(rng.uniform(0, d - 0.08) * SR)
        out[i:i + len(s)] += s
    return out * np.linspace(1, 0.2, len(out))


def sfx_ui_click():
    return _norm(_tone(2400, 0.05, 0.0005, 0.008) + _hp_fast(_noise(0.05, 81), 3000) * _env(int(0.05 * SR), 0.0005, 0.004)
                 * 0.5, 0.7)


def sfx_ui_pop():
    t = _t(0.16)
    f = 500 + 1400 * (t / 0.16) ** 0.5
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(len(t), 0.002, 0.05)
    return _norm(s, 0.75)


def sfx_ui_whoosh():
    d = 0.45
    t = _t(d)
    env = np.sin(np.pi * t / d) ** 1.5
    n = _lp_fast(_hp_fast(_noise(d, 82), 700), 7000) * env
    sweep = np.sin(2 * np.pi * np.cumsum(300 + 2400 * (t / d) ** 2) / SR) * env * 0.25
    x = n + sweep
    x = np.round(x * 24) / 24                      # light bit-crush = "digital"
    return _norm(x, 0.65)


def sfx_ui_open():
    parts = [(k * 0.045, _tone(f, 0.25, 0.002, 0.09, "tri")) for k, f in enumerate((660, 880, 1175, 1568))]
    return _norm(_place(0.45, parts), 0.7)


def sfx_access_denied():
    parts = [(0.0, _tone(311, 0.16, 0.002, 0.12, "square")), (0.17, _tone(233, 0.3, 0.002, 0.2, "square"))]
    x = _lp_fast(_place(0.5, parts), 3500)
    return _norm(x, 0.75)


def sfx_error_buzz():
    t = _t(0.38)
    s = np.sign(np.sin(2 * np.pi * 120 * t)) * 0.5 + np.sign(np.sin(2 * np.pi * 127 * t)) * 0.5
    return _norm(_lp_fast(s, 2500) * _env(len(t), 0.003, 0.25), 0.7)


def sfx_comedy_boing():
    t = _t(0.7)
    f = 180 + 260 * np.exp(-t * 5) * (1 + 0.35 * np.sin(2 * np.pi * 16 * t))
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(len(t), 0.003, 0.3)
    return _norm(s, 0.8)


def sfx_comedy_slide():
    t = _t(0.65)
    f = 500 + 900 * np.sin(np.pi * t / 0.65)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / 0.65) ** 0.4
    return _norm(s + 0.15 * _lp_fast(_noise(0.65, 83), 3000) * np.sin(np.pi * t / 0.65), 0.7)


def sfx_sad_trombone():
    parts = []
    for k, (f, d) in enumerate(((392, 0.32), (370, 0.32), (349, 0.32), (330, 0.9))):
        s = _tone(f, d, 0.02, d * 0.8, "saw", vib=0.012 if k == 3 else 0.004)
        parts.append((k * 0.33, _lp_fast(s, 1400)))
    return _norm(_place(2.0, parts), 0.7)


def sfx_quest_complete():
    notes = (784, 988, 1175, 1568)
    parts = [(k * 0.07, _tone(f, 0.5, 0.002, 0.25, "tri") + 0.3 * _tone(f * 2, 0.5, 0.002, 0.1)) for k, f in
             enumerate(notes)]
    x = _place(0.9, parts) + _shimmer(0.9, 84) * 0.5
    return _norm(x, 0.8)


def _xp_pop(k):
    t = _t(0.14)
    f0 = (880, 988, 1109, 1319)[k]
    f = f0 * (1 + 0.6 * (t / 0.14))
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(len(t), 0.001, 0.05)
    s += 0.3 * np.sin(2 * np.pi * np.cumsum(f * 2) / SR) * _env(len(t), 0.001, 0.03)
    return _norm(s, 0.7)


def sfx_level_up():
    notes = (523, 659, 784, 1047, 1319)
    parts = [(k * 0.06, _tone(f, 0.55, 0.003, 0.28, "square") * 0.5 + _tone(f, 0.55, 0.003, 0.3)) for k, f in
             enumerate(notes)]
    x = _lp_fast(_place(1.0, parts), 6000) + _shimmer(1.0, 85, 3500) * 0.6
    return _norm(x, 0.85)


def sfx_premium_unlock():
    t = _t(1.8)
    chord = sum(_tone(f, 1.8, 0.02, 0.9, "saw") for f in (262, 330, 392, 523, 659))
    chord = _lp_fast(chord, 3200)
    sub = np.sin(2 * np.pi * np.cumsum(70 * np.exp(-t * 2) + 40) / SR) * _env(len(t), 0.005, 0.5)
    x = chord * 0.5 + sub + _shimmer(1.8, 86, 3000) * 0.8
    return _norm(np.tanh(x * 1.2), 0.9)


def sfx_coins():
    rng = np.random.default_rng(87)
    parts = []
    for k in range(9):
        f = rng.uniform(2600, 4200)
        s = (_tone(f, 0.22, 0.0005, 0.07) + 0.6 * _tone(f * 1.48, 0.22, 0.0005, 0.05)) * rng.uniform(0.5, 1)
        parts.append((k * 0.07 + rng.uniform(0, 0.03), s))
    return _norm(_place(1.0, parts), 0.75)


def sfx_transform_whoosh():
    d = 1.1
    t = _t(d)
    env = (t / d) ** 1.6 * np.exp(-np.maximum(0, t - 0.9 * d) * 25)
    n = _lp_fast(_noise(d, 88), 1500 + 0) * env
    sweep = np.sin(2 * np.pi * np.cumsum(200 + 1800 * (t / d) ** 2) / SR) * env * 0.35
    return _norm(n + sweep + _shimmer(d, 89, 2500) * env, 0.8)


def sfx_reward_impact():
    t = _t(1.6)
    sub = np.sin(2 * np.pi * np.cumsum(90 * np.exp(-t * 3.5) + 34) / SR) * _env(len(t), 0.002, 0.6)
    crash = _hp_fast(_noise(1.6, 90), 2500) * _env(len(t), 0.001, 0.35) * 0.45
    return _norm(np.tanh((sub + crash) * 1.6), 0.95)


def sfx_reward_reveal():
    d = 1.6
    t = _t(d)
    riser = _lp_fast(_noise(d, 91), 5000) * (t / d) ** 3 * 0.5
    riser += np.sin(2 * np.pi * np.cumsum(300 + 900 * (t / d) ** 2) / SR) * (t / d) ** 3 * 0.25
    hit = _place(d, [(0.9, sum(_tone(f, 0.7, 0.002, 0.35, "tri") for f in (523, 784, 1047, 1319)))])
    return _norm(riser + hit + _place(d, [(0.9, _shimmer(0.7, 92))]), 0.85)


def sfx_legendary():
    d = 2.4
    t = _t(d)
    chord = np.zeros(len(t))
    for f in (196, 247, 294, 392, 494, 587):
        for det in (-0.004, 0.0, 0.004):
            chord += _tone(f * (1 + det), d, 0.08, 1.4, "saw") * 0.18
    chord = _lp_fast(chord, 2400) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.7 * t))
    sub = np.sin(2 * np.pi * np.cumsum(55 * np.exp(-t * 1.5) + 30) / SR) * _env(len(t), 0.005, 0.8)
    return _norm(np.tanh(chord + sub + _shimmer(d, 93, 3000) * 0.9), 0.9)


def sfx_success_short():
    parts = [(0.0, _tone(1047, 0.2, 0.002, 0.08, "tri")), (0.09, _tone(1568, 0.4, 0.002, 0.2, "tri"))]
    return _norm(_place(0.6, parts), 0.7)


def sfx_loop_mower():
    """2 s loopable push-mower engine (2-stroke pulses + rattle)."""
    d = 2.0
    t = _t(d)
    f = 38.0
    pulses = np.zeros(len(t))
    period = int(SR / f)
    rng = np.random.default_rng(94)
    click = np.exp(-np.arange(int(0.012 * SR)) / (0.003 * SR))
    for i in range(0, len(t) - len(click), period):
        pulses[i:i + len(click)] += click * rng.uniform(0.7, 1.0)
    body = _lp_fast(pulses, 900) * 3
    rattle = _lp_fast(_hp_fast(_noise(d, 95), 1200), 4000) * 0.12 * (0.6 + 0.4 * np.sin(2 * np.pi * f * t))
    hum = 0.25 * np.sin(2 * np.pi * f * 2 * t) + 0.12 * np.sin(2 * np.pi * f * 3 * t)
    return _norm(_loop(np.tanh(body + rattle + hum), 0.2), 0.8)


def sfx_engine_rev():
    d = 2.2
    t = _t(d)
    rpm = 50 + 170 * np.sin(np.pi * np.minimum(1, t / 1.3) / 2) ** 2
    rpm = np.where(t > 1.4, rpm * (1 - 0.25 * (t - 1.4) / 0.8), rpm)
    ph = 2 * np.pi * np.cumsum(rpm) / SR
    x = sum(np.sin(ph * k + k) / k for k in range(1, 7))
    x = np.tanh(x * 1.4) + _lp_fast(_noise(d, 96), 1200) * 0.2
    return _norm(_lp_fast(x, 3500) * _env(len(t), 0.05, 1.5), 0.85)


def sfx_engine_start():
    d = 1.0
    t = _t(d)
    crank = np.sign(np.sin(2 * np.pi * 14 * t)) * (t < 0.35) * 0.3
    rpm = np.where(t < 0.35, 0, 60 + 120 * np.exp(-(t - 0.35) * 4))
    ph = 2 * np.pi * np.cumsum(rpm) / SR
    x = np.tanh(sum(np.sin(ph * k) / k for k in range(1, 6)) * 1.5) * (t >= 0.35)
    return _norm(_lp_fast(crank + x, 3000) * _env(len(t), 0.01, 0.6), 0.85)


def sfx_countdown_beep():
    return _norm(_tone(880, 0.18, 0.002, 0.06, "square") * 0.6 + _tone(880, 0.18, 0.002, 0.08), 0.7)


def sfx_countdown_final():
    return _norm(_tone(1760, 0.6, 0.002, 0.3, "square") * 0.5 + _tone(1760, 0.6, 0.002, 0.35), 0.8)


def sfx_warning():
    parts = [(k * 0.25, _tone(f, 0.24, 0.005, 0.2, "square")) for k, f in enumerate((960, 720, 960, 720))]
    return _norm(_lp_fast(_place(1.1, parts), 4000), 0.7)


def sfx_glitch_digital():
    rng = np.random.default_rng(97)
    out = []
    for _ in range(16):
        d = rng.uniform(0.015, 0.05)
        t = _t(d)
        k = rng.integers(4)
        if k == 0:
            s = np.sign(np.sin(2 * np.pi * rng.uniform(80, 2400) * t))
        elif k == 1:
            s = np.round(_noise(d, int(rng.integers(999))) * 3) / 3
        elif k == 2:
            s = np.sin(2 * np.pi * np.cumsum(np.linspace(rng.uniform(2000, 4000), 100, len(t))) / SR)
        else:
            s = np.zeros_like(t)
        out.append(s * rng.uniform(0.3, 0.8))
    return _norm(np.concatenate(out), 0.65)


def sfx_reset_impact():
    d = 2.0
    t = _t(d)
    down = np.sin(2 * np.pi * np.cumsum(1200 * np.exp(-t * 3) + 40) / SR) * _env(len(t), 0.002, 0.7) * 0.5
    sub = np.sin(2 * np.pi * np.cumsum(70 * np.exp(-t * 2) + 28) / SR) * _env(len(t), 0.003, 0.9)
    return _norm(np.tanh((down + sub + _lp_fast(_noise(d, 98), 800) * _env(len(t), 0.001, 0.2)) * 1.5), 0.95)


def sfx_door_handle():
    rng = np.random.default_rng(99)
    parts = []
    for k in range(5):
        s = _hp_fast(_noise(0.04, 100 + k), 1500) * _env(int(0.04 * SR), 0.0005, 0.01)
        s += _tone(rng.uniform(1800, 2600), 0.04, 0.0005, 0.015) * 0.6
        parts.append((k * 0.075 + rng.uniform(0, 0.02), s))
    return _norm(_place(0.5, parts), 0.7)


def sfx_lock_rattle():
    rng = np.random.default_rng(101)
    parts = []
    for k in range(7):
        f = rng.uniform(1100, 1900)
        s = _tone(f, 0.08, 0.0005, 0.03) + 0.5 * _tone(f * 2.7, 0.08, 0.0005, 0.02)
        parts.append((k * 0.055, s * rng.uniform(0.6, 1.0)))
    return _norm(_place(0.55, parts), 0.7)


def sfx_notify():
    parts = [(0.0, _tone(1319, 0.35, 0.002, 0.15, "tri")), (0.12, _tone(1760, 0.5, 0.002, 0.25, "tri"))]
    return _norm(_place(0.7, parts) + _place(0.7, [(0.12, _shimmer(0.4, 102) * 0.4)]), 0.75)


def sfx_purchase():
    parts = [(0.0, _tone(1047, 0.12, 0.001, 0.05, "square") * 0.5), (0.08, _tone(1568, 0.3, 0.001, 0.12, "tri"))]
    return _norm(_place(0.5, parts) + _place(0.5, [(0.08, _shimmer(0.4, 103))]) * 0.6, 0.75)


def amb_birds():
    rng = np.random.default_rng(104)
    d = 6.0
    out = np.zeros(int(d * SR))
    for k in range(14):
        f0 = rng.uniform(2800, 4800)
        dur = rng.uniform(0.06, 0.16)
        t = _t(dur)
        s = np.sin(2 * np.pi * np.cumsum(f0 + 900 * np.sin(2 * np.pi * rng.uniform(15, 30) * t)) / SR)
        s *= np.sin(np.pi * t / dur) * rng.uniform(0.2, 0.6)
        for rep in range(rng.integers(1, 4)):
            i = int((rng.uniform(0, d - 0.6) + rep * dur * 1.4) * SR)
            out[i:i + len(s)] += s
    out += _lp_fast(_noise(d, 105), 600) * 0.05
    return _norm(_loop(out, 0.4), 0.5)


def amb_classroom():
    rng = np.random.default_rng(106)
    d = 5.0
    out = _lp_fast(_noise(d, 107), 500) * 0.15
    for k in range(40):     # distant murmur / chairs / pencils
        dur = rng.uniform(0.05, 0.25)
        t = _t(dur)
        f = rng.uniform(140, 320)
        s = np.sin(2 * np.pi * f * t) * (0.5 + 0.5 * np.sin(2 * np.pi * rng.uniform(3, 7) * t))
        s = _lp_fast(s * np.sin(np.pi * t / dur), 900) * rng.uniform(0.05, 0.2)
        i = int(rng.uniform(0, d - dur) * SR)
        out[i:i + len(s)] += s
    return _norm(_loop(out, 0.4), 0.5)


def amb_night():
    rng = np.random.default_rng(108)
    d = 6.0
    t = _t(d)
    out = _lp_fast(_noise(d, 109), 300) * 0.2
    cr = np.sin(2 * np.pi * 4300 * t) * (np.sin(2 * np.pi * 18 * t) > 0.6) * (np.sin(2 * np.pi * 0.7 * t) > 0) * 0.08
    return _norm(_loop(out + cr, 0.4), 0.4)


# ====================================================================== V6: In This World sounds
# All procedurally synthesised (no third-party samples).  Variants (_0.._2) avoid identical repeats.

def amb_wind():
    """Loopable open-landscape wind (band-limited noise with slow gusts)."""
    d = 6.0
    t = _t(d)
    gust = 0.55 + 0.45 * np.sin(2 * np.pi * 0.23 * t) * np.sin(2 * np.pi * 0.11 * t + 1)
    x = _lp_fast(_hp_fast(_noise(d, 201), 180), 1400) * gust
    x += _lp_fast(_hp_fast(_noise(d, 202), 2500), 5000) * 0.12 * gust ** 2
    return _norm(_loop(x, 0.6), 0.6)


def loop_city_rumble():
    """Loopable rolling-city machine bed: sub rumble, gear whine and rhythmic wheel clanks."""
    d = 4.0
    t = _t(d)
    x = _lp_fast(_noise(d, 203), 90) * 2.2
    x += 0.35 * np.sin(2 * np.pi * 31 * t) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.5 * t))
    x += 0.06 * np.sin(2 * np.pi * (210 + 6 * np.sin(2 * np.pi * 0.25 * t)) * t)          # gear whine
    clank = np.zeros(len(t))
    k = _lp_fast(_noise(0.12, 204), 1800) * _env(int(0.12 * SR), 0.002, 0.04)
    for c in np.arange(0.0, d, 0.5):                                                       # wheel joints
        i = int(c * SR)
        clank[i:i + len(k)] += k * (1.0 if int(c * 2) % 2 == 0 else 0.6)
    return _norm(_loop(np.tanh(x + clank * 0.8), 0.3), 0.85)


def amb_darkness():
    """Threatening drone of the darkness wall: detuned low tones + breathing noise."""
    d = 6.0
    t = _t(d)
    x = sum(np.sin(2 * np.pi * f * t + k) for k, f in enumerate((41.0, 41.7, 61.5, 82.3))) * 0.25
    x += _lp_fast(_noise(d, 205), 220) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.17 * t)) * 1.5
    return _norm(_loop(np.tanh(x * 1.2), 0.6), 0.7)


def sfx_deep_impact():
    """Cinematic first-frame hit: sub drop + distant boom tail."""
    t = _t(2.6)
    x = np.sin(2 * np.pi * np.cumsum(48 * np.exp(-t * 1.1) + 24) / SR) * _env(len(t), 0.003, 1.2)
    x += _lp_fast(_noise(2.6, 206), 400) * _env(len(t), 0.002, 0.6) * 0.8
    x += _lp_fast(_noise(2.6, 207), 3000) * _env(len(t), 0.001, 0.05) * 0.5
    return _norm(np.tanh(x * 1.6), 0.95)


def _rover(seed, d=3.0):
    t = _t(d)
    rpm = 95 + 12 * np.sin(2 * np.pi * 0.7 * t + seed)
    ph = 2 * np.pi * np.cumsum(rpm) / SR
    x = np.tanh(sum(np.sin(ph * k + k) / k for k in range(1, 6)) * 1.8)
    x += _lp_fast(_noise(d, 210 + seed), 900) * 0.25
    return _norm(_loop(_lp_fast(x, 2600), 0.25), 0.8)


def loop_rover():
    """Small buggy engine (loopable)."""
    return _rover(0)


def sfx_wall_cross():
    """Driving through the darkness wall: rising rush that collapses into a muffled hush."""
    d = 1.8
    t = _t(d)
    k = np.minimum(1, t / 0.9)
    rush = _hp_fast(_noise(d, 211), 400) * k ** 2 * (t < 0.95)
    hush = _lp_fast(_noise(d, 212), 300) * np.exp(-np.maximum(0, t - 0.95) * 2.5) * (t >= 0.95) * 1.4
    thump = np.sin(2 * np.pi * np.cumsum(70 * np.exp(-np.maximum(0, t - 0.95) * 6) + 30) / SR) * \
        _env(len(t), 0.002, 0.4) * 0
    th = np.zeros(len(t))
    i = int(0.95 * SR)
    s2 = np.sin(2 * np.pi * np.cumsum(70 * np.exp(-_t(0.8) * 6) + 30) / SR) * _env(int(0.8 * SR), 0.002, 0.3)
    th[i:i + len(s2)] = s2[:len(th) - i]
    return _norm(rush * 0.7 + hush + th * 0.9 + thump, 0.85)


def sfx_reveal_swell():
    """Big reveal: soft riser into a wide minor-major chord swell."""
    d = 2.4
    t = _t(d)
    rise = _hp_fast(_noise(d, 213), 2000) * np.minimum(1, t / 0.6) * np.exp(-np.maximum(0, t - 0.6) * 3) * 0.3
    chord = sum(np.sin(2 * np.pi * f * t + k) for k, f in enumerate((110.0, 164.8, 220.0, 277.2, 329.6)))
    chord *= np.minimum(1, np.maximum(0, t - 0.3) / 0.5) * np.exp(-np.maximum(0, t - 1.2) * 1.4) * 0.22
    return _norm(rise + _lp_fast(chord, 3000), 0.8)


def sfx_sun_flare():
    """Blinding light reveal: bright shimmer + impact."""
    d = 2.2
    t = _t(d)
    x = _shimmer(d, 214, 5000) * np.exp(-t * 1.2) * 0.6
    x += sum(np.sin(2 * np.pi * f * t) for f in (523.3, 659.3, 784.0, 1046.5)) * np.exp(-t * 1.6) * 0.18
    x += np.sin(2 * np.pi * np.cumsum(70 * np.exp(-t * 4) + 32) / SR) * _env(len(t), 0.002, 0.6)
    return _norm(np.tanh(x * 1.3), 0.9)


def sfx_bump_rattle():
    """The rolling school hits a bump: thud + pencils / books rattling."""
    d = 0.9
    t = _t(d)
    x = np.sin(2 * np.pi * np.cumsum(90 * np.exp(-t * 10) + 40) / SR) * _env(len(t), 0.002, 0.15)
    rng = np.random.default_rng(215)
    for k in range(14):
        i = int(rng.uniform(0.05, 0.6) * SR)
        c = _hp_fast(_noise(0.03, 216 + k), 2500) * _env(int(0.03 * SR), 0.001, 0.008)
        x[i:i + len(c)] += c * rng.uniform(0.2, 0.5)
    return _norm(x, 0.85)


def sfx_planet_whoosh():
    """Long zoom-out to space: airy whoosh that opens into a high sparkle."""
    d = 2.6
    t = _t(d)
    env = np.sin(np.pi * np.minimum(1, t / d)) ** 1.5
    x = _lp_fast(_noise(d, 217), 1800) * env
    x += _shimmer(d, 218, 6000) * np.minimum(1, t / 1.5) * np.exp(-np.maximum(0, t - 1.6) * 2) * 0.25
    return _norm(x, 0.75)


def amb_night_city():
    """Hum of the night civilisation: electric hum, distant machinery, faint crowd."""
    d = 6.0
    t = _t(d)
    hum = (np.sin(2 * np.pi * 60 * t) * 0.3 + np.sin(2 * np.pi * 120 * t) * 0.15) * (0.8 + 0.2 * np.sin(2 * np.pi * 0.3 * t))
    x = hum + _lp_fast(_noise(d, 219), 160) * 1.2 + _lp_fast(_hp_fast(_noise(d, 220), 300), 1200) * 0.15
    return _norm(_loop(x, 0.6), 0.6)


def sfx_tread_clank():
    """Caterpillar tread of the night city: heavy metal clanks."""
    d = 1.2
    out = np.zeros(int(d * SR))
    for k, c in enumerate(np.arange(0, d - 0.15, 0.3)):
        s = _lp_fast(_noise(0.15, 221 + k), 1200) * _env(int(0.15 * SR), 0.001, 0.05)
        s += np.sin(2 * np.pi * 180 * _t(0.15)) * _env(int(0.15 * SR), 0.001, 0.04) * 0.4
        i = int(c * SR)
        out[i:i + len(s)] += s
    return _norm(out, 0.8)


def sfx_gasp_crowd():
    """A crowd watching in shock (several voices' worth of filtered breath)."""
    d = 1.0
    t = _t(d)
    x = sum(_lp_fast(_hp_fast(_noise(d, 222 + k), 500), 2500) * np.sin(np.pi * np.minimum(1, (t - k * 0.04) / 0.5).clip(0)) ** 2
            for k in range(5))
    return _norm(x * np.exp(-np.maximum(0, t - 0.5) * 4), 0.6)


# ------------------------------------------------------------------ V6 (upgrade_parents): kitchen, strict dad, baby
def sfx_sizzle():
    """Pan sizzle: crackling high noise with random fat pops (1.2 s)."""
    d = 1.2
    t = _t(d)
    x = _hp_fast(_noise(d, 601), 2500) * (0.35 + 0.15 * np.sin(2 * np.pi * 9 * t))
    rng = np.random.default_rng(602)
    for _ in range(40):
        i = int(rng.uniform(0, d - 0.02) * SR)
        n = int(0.006 * SR)
        x[i:i + n] += rng.uniform(-1, 1, n) * rng.uniform(0.6, 1.2)
    x *= np.minimum(1, t / 0.05) * np.minimum(1, (d - t) / 0.3)
    return _norm(x, 0.7)


def sfx_pan_flip():
    """Pan toss: short swish up + soft landing thud."""
    t = _t(0.45)
    sw = _lp_fast(_hp_fast(_noise(0.45, 611), 800), 5000) * np.exp(-((t - 0.12) / 0.07) ** 2)
    thud = _tone(140, 0.45, 0.002, 0.06) * (t > 0.3)
    return _norm(sw + 0.8 * np.roll(thud, int(0.3 * SR)), 0.8)


def sfx_baby_cry():
    """Synthetic cartoon baby cry "waaah" x2 (saw voice through moving vowel formants), 1.6 s."""
    from scipy.signal import butter, lfilter
    parts = []
    for k, (st, d, f0) in enumerate(((0.0, 0.7, 470), (0.8, 0.8, 520))):
        t = _t(d)
        f = f0 * (1 + 0.18 * np.sin(np.pi * np.minimum(1, t / d)) + 0.03 * np.sin(2 * np.pi * 7.5 * t))
        ph = 2 * np.pi * np.cumsum(f) / SR
        v = 2 * ((ph / (2 * np.pi)) % 1) - 1
        out = np.zeros_like(v)
        for fc, g in ((1000, 1.0), (1700, 0.6), (3000, 0.25)):          # "aa" vowel formants
            b, a = butter(2, [fc * 0.8 / (SR / 2), fc * 1.2 / (SR / 2)], "band")
            out += g * lfilter(b, a, v)
        env = np.minimum(1, t / 0.06) * np.minimum(1, (d - t) / 0.18)
        parts.append((st, out * env))
    return _norm(_place(1.7, parts), 0.75)


def sfx_baby_giggle():
    """Three quick rising "hee" syllables (0.6 s)."""
    parts = [(k * 0.16, _lp_fast(_tone(700 + 90 * k, 0.12, 0.01, 0.05, "tri", vib=0.03), 3000)) for k in range(3)]
    return _norm(_place(0.6, parts), 0.6)


def sfx_strict_sting():
    """Ominous low brass hit + thunder rumble for the strict-dad reveal (1.6 s)."""
    t = _t(1.6)
    x = np.zeros_like(t)
    for f, g in ((55, 1.0), (82.4, 0.7), (110, 0.5), (116.5, 0.35)):
        x += g * (2 * ((f * t) % 1) - 1)
    x = _lp_fast(x, 900) * _env(len(t), 0.01, 0.7)
    x += _lp_fast(_noise(1.6, 621), 300) * np.exp(-t * 1.6) * 0.9
    return _norm(np.tanh(x * 1.5), 0.9)


def sfx_delete():
    """Digital delete: descending bit-crushed sweep + crunch (0.5 s)."""
    t = _t(0.5)
    f = 1400 * np.exp(-t * 6) + 120
    s = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.5
    s = np.round(s * 4) / 4
    s += _hp_fast(_noise(0.5, 631), 1500) * np.exp(-t * 9) * 0.5
    return _norm(s * _env(len(t), 0.002, 0.2), 0.7)


def sfx_chalk():
    """Chalk scribble on a board (0.9 s)."""
    d = 0.9
    t = _t(d)
    x = _lp_fast(_hp_fast(_noise(d, 641), 2000), 7000) * (0.5 + 0.5 * np.abs(np.sin(2 * np.pi * 6.5 * t)))
    return _norm(x * np.minimum(1, t / 0.03) * np.minimum(1, (d - t) / 0.1), 0.5)


def sfx_clock_fast():
    """Clock ticking faster and faster (1.4 s)."""
    parts, tt, gap = [], 0.0, 0.16
    while tt < 1.35:
        parts.append((tt, _tone(3200, 0.03, 0.0005, 0.006) + 0.5 * _tone(1800, 0.03, 0.0005, 0.01)))
        tt += gap
        gap = max(0.035, gap * 0.86)
    return _norm(_place(1.4, parts), 0.6)


def sfx_stamp():
    """Rubber stamp slam (0.3 s)."""
    t = _t(0.3)
    x = _tone(95, 0.3, 0.001, 0.07) + _lp_fast(_noise(0.3, 651), 1800) * np.exp(-t * 40)
    return _norm(np.tanh(x * 2), 0.85)


SFX_V6 = {"loop_sizzle": sfx_sizzle, "pan_flip": sfx_pan_flip, "baby_cry": sfx_baby_cry, "baby_giggle": sfx_baby_giggle,
          "strict_sting": sfx_strict_sting, "delete": sfx_delete, "chalk": sfx_chalk, "clock_fast": sfx_clock_fast,
          "stamp": sfx_stamp}


# ---------------------------------------------------------------- V7 ("parents can spectate you")
def loop_keyboard():
    """Mechanical keyboard typing + mouse clicks (gaming), 3 s loop."""
    d = 3.0
    rng = np.random.default_rng(701)
    parts, tt = [], 0.0
    while tt < d - 0.08:
        k = _hp_fast(_noise(0.05, int(rng.integers(9999))), 1800) * _env(int(0.05 * SR), 0.0005, 0.009)
        k += _tone(rng.uniform(2400, 3400), 0.05, 0.0005, 0.006) * 0.3
        parts.append((tt, k * rng.uniform(0.5, 1.0)))
        tt += rng.choice([0.06, 0.08, 0.11, 0.07, 0.19])
    x = _place(d, parts)
    return _norm(_loop(x), 0.55)


def sfx_mouse_click():
    """Two-stage gaming mouse click (0.08 s)."""
    x = _place(0.08, [(0.0, _tone(4200, 0.02, 0.0003, 0.004)), (0.018, _tone(2600, 0.03, 0.0003, 0.005) * 0.7)])
    x += _place(0.08, [(0.0, _hp_fast(_noise(0.02, 703), 3000) * 0.4)])
    return _norm(x, 0.6)


def sfx_laptop_slam():
    """Laptop lid slammed shut: plastic clack + low thud (0.4 s)."""
    t = _t(0.4)
    x = _tone(140, 0.4, 0.0005, 0.06) * 0.9
    x += _lp_fast(_hp_fast(_noise(0.4, 711), 700), 5000) * np.exp(-t * 55)
    x += _place(0.4, [(0.012, _tone(1900, 0.04, 0.0003, 0.01) * 0.4)])
    return _norm(np.tanh(x * 2.2), 0.85)


def sfx_spectator_join():
    """Spectator joins: airy upward whoosh + two-note chime + glitter (0.8 s)."""
    d = 0.8
    t = _t(d)
    w = _lp_fast(_hp_fast(_noise(d, 721), 500), 3500) * np.sin(np.pi * np.minimum(1, t / 0.45)) ** 2 * 0.6
    ch = _place(d, [(0.18, _tone(988, 0.4, 0.002, 0.2, "tri") * 0.6), (0.3, _tone(1480, 0.45, 0.002, 0.25, "tri") * 0.6)])
    return _norm(w + ch + _place(d, [(0.2, _shimmer(0.5, 722) * 0.5)]), 0.75)


def sfx_meme_boom():
    """Meme bass hit: deep distorted boom with a hard attack (1.2 s)."""
    t = _t(1.2)
    f = 70 * np.exp(-t * 2.2) + 38
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(len(t), 0.001, 0.55)
    x += _lp_fast(_noise(1.2, 731), 400) * _env(len(t), 0.0005, 0.08) * 0.7
    return _norm(np.tanh(x * 3.0), 0.92)


def sfx_server_alert():
    """Dramatic server-wide alert: impact + minor organ chord + siren sweep (2.2 s)."""
    d = 2.2
    t = _t(d)
    x = np.zeros_like(t)
    for f, g in ((65.4, 1.0), (77.8, 0.7), (98.0, 0.6), (130.8, 0.45), (155.6, 0.3)):
        x += g * (2 * ((f * t) % 1) - 1)
    x = _lp_fast(x, 1400) * _env(len(t), 0.005, 1.2)
    sw = np.sin(2 * np.pi * np.cumsum(700 + 350 * np.sin(2 * np.pi * 1.6 * t)) / SR) * 0.25 * np.minimum(1, t / 0.2)
    x += sw * np.exp(-t * 0.8)
    x += _lp_fast(_noise(d, 741), 300) * np.exp(-t * 2.5) * 0.8
    return _norm(np.tanh(x * 1.6), 0.9)


def sfx_crowd_panic():
    """Crowd panic: many short shouts (band-passed noise with pitch glides) + scrambling (2.5 s)."""
    d = 2.5
    rng = np.random.default_rng(751)
    x = _lp_fast(_noise(d, 752), 600) * 0.25
    for _ in range(26):
        st, ln = rng.uniform(0, d - 0.5), rng.uniform(0.18, 0.45)
        tt = _t(ln)
        f0 = rng.uniform(260, 520)
        v = np.sin(2 * np.pi * np.cumsum(f0 * (1 + 0.5 * tt / ln)) / SR)
        v = np.sign(v) * np.abs(v) ** 0.6
        v = _lp_fast(v + _noise(ln, int(rng.integers(9999))) * 0.3, 2400) * np.hanning(len(tt))
        i = int(st * SR)
        x[i:i + len(v)] += v * rng.uniform(0.3, 0.6)
    for k in range(14):
        i = int(rng.uniform(0, d - 0.2) * SR)
        s = _step(800 + k, True)
        x[i:i + len(s)] += s * 0.5
    return _norm(x * np.minimum(1, (d - _t(d)) / 0.3), 0.7)



def sfx_door_buzz():
    """Electronic door lock buzzer + latch click (0.6 s)."""
    t = _t(0.6)
    bz = np.sign(np.sin(2 * np.pi * 120 * t)) * 0.35 * (t < 0.42)
    bz = _lp_fast(bz, 1800)
    x = bz + _place(0.6, [(0.43, _tone(1500, 0.04, 0.0003, 0.008) + _lp_fast(_noise(0.04, 761), 3000) * 0.5)])
    return _norm(x, 0.7)


def amb_lounge():
    """Underground lounge: low muffled bass groove + crowd murmur + arcade blips (6 s loop)."""
    d = 6.0
    rng = np.random.default_rng(771)
    t = _t(d)
    x = np.zeros_like(t)
    for k in range(int(d * 2)):                      # 120 bpm kick, muffled through a wall
        i = int(k * 0.5 * SR)
        kk = _tone(55, 0.3, 0.002, 0.12)
        x[i:i + len(kk)] += kk[:len(x) - i] * 0.6
    x = _lp_fast(x, 220)
    x += _lp_fast(_noise(d, 772), 450) * 0.18
    for _ in range(22):
        st, ln = rng.uniform(0, d - 0.4), rng.uniform(0.08, 0.22)
        i, n = int(st * SR), int(ln * SR)
        x[i:i + n] += _lp_fast(_hp_fast(_noise(ln, int(rng.integers(1000))), 250), 1500)[:n] * np.hanning(n) * 0.3
    for _ in range(10):
        st = rng.uniform(0, d - 0.2)
        b = _tone(rng.choice([880, 1175, 1568, 1760]), 0.09, 0.001, 0.04, "square") * 0.08
        i = int(st * SR)
        x[i:i + len(b)] += b
    return _norm(_loop(x), 0.45)


SFX_V7 = {"loop_keyboard": loop_keyboard, "mouse_click": sfx_mouse_click, "laptop_slam": sfx_laptop_slam,
          "spectator_join": sfx_spectator_join, "meme_boom": sfx_meme_boom, "server_alert": sfx_server_alert,
          "crowd_panic": sfx_crowd_panic, "door_buzz": sfx_door_buzz, "amb_lounge": amb_lounge}


SFX_WORLD = {"amb_wind": amb_wind, "loop_city_rumble": loop_city_rumble, "amb_darkness": amb_darkness,
             "deep_impact": sfx_deep_impact, "loop_rover": loop_rover, "wall_cross": sfx_wall_cross,
             "reveal_swell": sfx_reveal_swell, "sun_flare": sfx_sun_flare, "bump_rattle": sfx_bump_rattle,
             "planet_whoosh": sfx_planet_whoosh, "amb_night_city": amb_night_city, "tread_clank": sfx_tread_clank,
             "gasp_crowd": sfx_gasp_crowd}


SFX_V5 = {"ui_click": sfx_ui_click, "ui_pop": sfx_ui_pop, "ui_whoosh": sfx_ui_whoosh, "ui_open": sfx_ui_open,
          "access_denied": sfx_access_denied, "error_buzz": sfx_error_buzz, "comedy_boing": sfx_comedy_boing,
          "comedy_slide": sfx_comedy_slide, "sad_trombone": sfx_sad_trombone, "quest_complete": sfx_quest_complete,
          **{f"xp_pop_{k}": (lambda k=k: _xp_pop(k)) for k in range(4)},
          "level_up": sfx_level_up, "premium_unlock": sfx_premium_unlock, "coins": sfx_coins,
          "transform_whoosh": sfx_transform_whoosh, "reward_impact": sfx_reward_impact,
          "reward_reveal": sfx_reward_reveal, "legendary": sfx_legendary, "success_short": sfx_success_short,
          "loop_mower": sfx_loop_mower, "engine_rev": sfx_engine_rev, "engine_start": sfx_engine_start,
          "countdown_beep": sfx_countdown_beep, "countdown_final": sfx_countdown_final, "warning": sfx_warning,
          "glitch_digital": sfx_glitch_digital, "reset_impact": sfx_reset_impact, "door_handle": sfx_door_handle,
          "lock_rattle": sfx_lock_rattle, "notify": sfx_notify, "purchase": sfx_purchase,
          "amb_birds": amb_birds, "amb_classroom": amb_classroom, "amb_night": amb_night}


SFX = {"pop": sfx_pop, "boom": sfx_boom, "sting": sfx_sting, "cash": sfx_cash, "heartbeat": sfx_heartbeat,
       "whoosh": sfx_whoosh, "ding": sfx_ding, "glitch": sfx_glitch, "magic": sfx_magic, "alarm": sfx_alarm,
       "sad": sfx_sad, "freeze": sfx_freeze, "tick": sfx_tick, "rewind": sfx_rewind, "party": sfx_party,
       "door_slam": sfx_door_slam, "door_creak": sfx_door_creak, "impact": sfx_impact, "grab": sfx_grab,
       "bass_hit": sfx_bass_hit, "riser": sfx_riser, "beep": sfx_beep, "whoosh_short": sfx_whoosh_short,
       "gasp_hit": sfx_gasp_hit, "grow": sfx_grow, "shrink": sfx_shrink, "teleport": sfx_teleport,
       **{f"step_run_{k}": (lambda k=k: _step(40 + k, True)) for k in range(4)},
       **{f"step_walk_{k}": (lambda k=k: _step(60 + k, False)) for k in range(4)},
       "amb_city": amb_city, "amb_room": amb_room, "amb_hospital": amb_hospital, "amb_crowd": amb_crowd,
       **SFX_V5, **SFX_WORLD, **SFX_V6, **SFX_V7}

SFX_VERSION = "8"


def ensure_assets(root: Path):
    import soundfile as sf
    sdir = root / "assets" / "sfx"
    sdir.mkdir(parents=True, exist_ok=True)
    vf = sdir / "VERSION"
    force = not vf.exists() or vf.read_text().strip() != SFX_VERSION
    for name, fn in SFX.items():
        p = sdir / f"{name}.wav"
        if force or not p.exists():
            sf.write(p, fn(), SR)
    vf.write_text(SFX_VERSION)
