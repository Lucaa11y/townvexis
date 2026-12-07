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


SFX = {"pop": sfx_pop, "boom": sfx_boom, "sting": sfx_sting, "cash": sfx_cash, "heartbeat": sfx_heartbeat,
       "whoosh": sfx_whoosh, "ding": sfx_ding, "glitch": sfx_glitch, "magic": sfx_magic, "alarm": sfx_alarm,
       "sad": sfx_sad, "freeze": sfx_freeze, "tick": sfx_tick, "rewind": sfx_rewind, "party": sfx_party,
       "door_slam": sfx_door_slam, "door_creak": sfx_door_creak, "impact": sfx_impact, "grab": sfx_grab,
       "bass_hit": sfx_bass_hit, "riser": sfx_riser, "beep": sfx_beep, "whoosh_short": sfx_whoosh_short,
       "gasp_hit": sfx_gasp_hit, "grow": sfx_grow, "shrink": sfx_shrink, "teleport": sfx_teleport,
       **{f"step_run_{k}": (lambda k=k: _step(40 + k, True)) for k in range(4)},
       **{f"step_walk_{k}": (lambda k=k: _step(60 + k, False)) for k in range(4)},
       "amb_city": amb_city, "amb_room": amb_room, "amb_hospital": amb_hospital, "amb_crowd": amb_crowd}

SFX_VERSION = "3"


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
