"""Self-made sound effects and an original placeholder music loop (numpy synthesis).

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


SFX = {"pop": sfx_pop, "boom": sfx_boom, "sting": sfx_sting, "cash": sfx_cash, "heartbeat": sfx_heartbeat,
       "whoosh": sfx_whoosh, "ding": sfx_ding, "glitch": sfx_glitch, "magic": sfx_magic, "alarm": sfx_alarm,
       "sad": sfx_sad, "freeze": sfx_freeze, "tick": sfx_tick, "rewind": sfx_rewind, "party": sfx_party}


# ----------------------------------------------------------------------- music
def _pluck(freq, dur, seed=0, decay=0.996):
    n = int(dur * SR)
    period = max(2, int(SR / freq))
    buf = np.random.default_rng(seed).uniform(-1, 1, period)
    out = np.empty(n)
    for i in range(n):
        out[i] = buf[i % period]
        buf[i % period] = decay * 0.5 * (buf[i % period] + buf[(i + 1) % period])
    return out


def _note(m):
    return 440 * 2 ** ((m - 69) / 12)


def make_music(seconds=48.0, bpm=104):
    """Original upbeat-but-mysterious loop: pluck chords, bass, bells, light drums."""
    beat = 60 / bpm
    n = int(seconds * SR)
    L = np.zeros(n)
    R = np.zeros(n)
    prog = [(57, [57, 60, 64]), (53, [53, 57, 60]), (48, [48, 52, 55]), (55, [55, 59, 62])]  # Am F C G
    melody = [76, 0, 74, 72, 0, 72, 69, 0, 72, 0, 74, 76, 0, 79, 76, 0]
    bar = 4 * beat
    nbars = int(seconds / bar) + 1
    rng = np.random.default_rng(11)
    for b in range(nbars):
        root, chord = prog[b % 4]
        t0 = b * bar
        # pluck chords on 8ths with a little swing pattern
        for k in range(8):
            if k in (1, 4, 7) and b % 2 == 0:
                continue
            st = t0 + k * beat / 2
            i = int(st * SR)
            if i >= n:
                break
            for j, m in enumerate(chord):
                s = _pluck(_note(m + 12), beat * 0.9, seed=b * 31 + k * 7 + j, decay=0.993) * 0.18
                e = min(n, i + len(s))
                pan = 0.35 + 0.3 * j
                L[i:e] += s[:e - i] * (1 - pan)
                R[i:e] += s[:e - i] * pan
        # bass
        for k in range(4):
            st = t0 + k * beat
            i = int(st * SR)
            if i >= n:
                break
            t = _t(beat * 0.95)
            m = root - 12 if k != 3 else root - 12 + 7
            s = np.sin(2 * np.pi * _note(m) * t) * _env(len(t), 0.01, 0.35) * 0.5
            s += np.sin(2 * np.pi * _note(m) * 2 * t) * _env(len(t), 0.005, 0.12) * 0.12
            e = min(n, i + len(s))
            L[i:e] += s[:e - i]
            R[i:e] += s[:e - i]
        # bell melody every other 2 bars
        if (b // 2) % 2 == 1:
            for k in range(8):
                m = melody[(b % 2) * 8 + k]
                if not m:
                    continue
                st = t0 + k * beat / 2
                i = int(st * SR)
                t = _t(beat * 1.5)
                s = (np.sin(2 * np.pi * _note(m) * t) + 0.3 * np.sin(2 * np.pi * _note(m) * 3 * t)) \
                    * _env(len(t), 0.003, 0.4) * 0.16
                e = min(n, i + len(s))
                if i < n:
                    L[i:e] += s[:e - i] * 0.6
                    R[i:e] += s[:e - i] * 0.9
        # drums
        for k in range(8):
            st = t0 + k * beat / 2
            i = int(st * SR)
            if i >= n:
                break
            if k in (0, 3, 4):     # kick
                t = _t(0.25)
                f = 120 * np.exp(-t * 30) + 45
                s = np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(len(t), 0.002, 0.12) * 0.6
                e = min(n, i + len(s))
                L[i:e] += s[:e - i]
                R[i:e] += s[:e - i]
            if k in (2, 6):        # snap / clap
                t = _t(0.18)
                s = _hp_fast(_noise(0.18, b * 8 + k), 1500) * _env(len(t), 0.001, 0.05) * 0.28
                e = min(n, i + len(s))
                L[i:e] += s[:e - i]
                R[i:e] += s[:e - i]
            t = _t(0.06)            # hats
            s = _hp_fast(_noise(0.06, b * 16 + k + 1000), 7000) * _env(len(t), 0.0005, 0.02) * \
                (0.12 if k % 2 else 0.07)
            e = min(n, i + len(s))
            L[i:e] += s[:e - i] * 0.7
            R[i:e] += s[:e - i]
    st = np.stack([L, R], 1)
    st = np.tanh(st * 1.2)
    return (st / np.abs(st).max() * 0.85).astype(np.float32)


def ensure_assets(root: Path):
    import soundfile as sf
    sdir = root / "assets" / "sfx"
    sdir.mkdir(parents=True, exist_ok=True)
    for name, fn in SFX.items():
        p = sdir / f"{name}.wav"
        if not p.exists():
            sf.write(p, fn(), SR)
    mp = root / "assets" / "music" / "placeholder_loop.wav"
    if not mp.exists():
        mp.parent.mkdir(parents=True, exist_ok=True)
        sf.write(mp, make_music(), SR)
