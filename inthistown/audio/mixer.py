"""Audio mix: narrator + fixed background music (ducked) + sound effects.

Loudness is normalised with FFmpeg's two-pass loudnorm (EBU R128) to the
configured target, with a true-peak ceiling, so there is no clipping.
"""
from __future__ import annotations

import json
import logging
import re
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly, butter, sosfilt

from ..config import load_config, path
from ..ffmpeg import ffmpeg_exe
from .synth import SR, ensure_assets

log = logging.getLogger(__name__)


def db(x):
    return 10 ** (x / 20)


def music_file(cfg=None) -> tuple[Path, bool]:
    """Return (file, is_licensed_user_file)."""
    cfg = cfg or load_config()
    p = path(cfg["audio"]["music_path"])
    if p.exists():
        return p, True
    ensure_assets(path("."))
    return path(cfg["audio"]["fallback_music"]), False


def load_audio(p: Path, sr=SR) -> np.ndarray:
    """Decode any audio file to float32 stereo at `sr` (FFmpeg handles mp3/m4a/ogg...)."""
    p = Path(p)
    if p.suffix.lower() in (".wav", ".flac"):
        a, r = sf.read(str(p), dtype="float32", always_2d=True)
    else:
        raw = subprocess.run([ffmpeg_exe(), "-v", "error", "-i", str(p), "-f", "f32le", "-ac", "2", "-ar", str(sr), "-"],
                             capture_output=True, check=True).stdout
        return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()
    if a.shape[1] == 1:
        a = np.repeat(a, 2, 1)
    if r != sr:
        g = np.gcd(r, sr)
        a = resample_poly(a, sr // g, r // g, axis=0).astype(np.float32)
    return a[:, :2]


def envelope(x, attack=0.02, release=0.25, hop=0.01):
    """Peak-ish envelope with separate attack/release, evaluated on 10 ms blocks."""
    h = int(hop * SR)
    nb = int(np.ceil(len(x) / h))
    pad = np.zeros(nb * h, np.float32)
    pad[:len(x)] = np.abs(x)
    blocks = pad.reshape(nb, h).max(1)
    a = np.exp(-hop / attack)
    r = np.exp(-hop / release)
    env = np.empty(nb, np.float32)
    acc = 0.0
    for i, v in enumerate(blocks):
        acc = a * acc + (1 - a) * v if v > acc else r * acc + (1 - r) * v
        env[i] = acc
    return np.interp(np.arange(len(x)) / h, np.arange(nb), env).astype(np.float32)


def mix(voice_wav: Path, duration: float, sfx_events: list[dict], out_wav: Path) -> dict:
    cfg = load_config()
    ac = cfg["audio"]
    ensure_assets(path("."))
    v, vsr = sf.read(str(voice_wav), dtype="float32")
    if v.ndim > 1:
        v = v.mean(1)
    if vsr != SR:
        g = np.gcd(vsr, SR)
        v = resample_poly(v, SR // g, vsr // g).astype(np.float32)
    n = int(duration * SR)
    voice = np.zeros(n, np.float32)
    voice[:min(n, len(v))] = v[:n]
    # gentle high-pass + presence: cleaner narrator
    sos = butter(2, 80 / (SR / 2), "high", output="sos")
    voice = sosfilt(sos, voice).astype(np.float32)
    rms = np.sqrt(np.mean(voice[np.abs(voice) > 0.01] ** 2)) if np.any(np.abs(voice) > 0.01) else 0.1
    voice *= (0.16 / max(rms, 1e-4)) * db(ac["voice_gain_db"])
    # soft limiter on voice peaks
    voice = np.tanh(voice * 1.3) / 1.3

    mpath, licensed = music_file(cfg)
    m = load_audio(mpath)
    if len(m) < n:
        reps = int(np.ceil(n / len(m)))
        # crossfade loops to avoid an audible seam
        xf = int(0.05 * SR)
        parts = [m]
        for _ in range(reps - 1):
            nxt = m.copy()
            parts[-1] = parts[-1].copy()
            fade = np.linspace(0, 1, xf)[:, None]
            parts[-1][-xf:] = parts[-1][-xf:] * (1 - fade) + nxt[:xf] * fade
            parts.append(nxt[xf:])
        m = np.concatenate(parts)
    m = m[:n].copy()
    # level: normalise music RMS, then base gain
    mrms = np.sqrt(np.mean(m ** 2)) or 0.1
    m *= 0.16 / mrms * db(ac["music_gain_db"])
    # sidechain ducking driven by the voice envelope
    env = envelope(voice, 0.02, 0.3)
    env = np.clip(env / 0.12, 0, 1)
    duck = db(ac["duck_db"] * env)
    m *= duck[:, None]
    # start immediately (8 ms anti-click), smooth ending
    fi = int(0.008 * SR)
    m[:fi] *= np.linspace(0, 1, fi)[:, None]
    fo = int(min(1.2, duration * 0.1) * SR)
    m[-fo:] *= np.linspace(1, 0, fo)[:, None] ** 1.5
    # sound effects
    fx = np.zeros((n, 2), np.float32)
    sdir = path("assets/sfx")
    placed = []
    last_t = {}
    for e in sfx_events:
        name = e["name"]
        f = sdir / f"{name}.wav"
        if not f.exists():
            continue
        if name in last_t and e["t"] - last_t[name] < 0.35:   # avoid machine-gun repeats
            continue
        last_t[name] = e["t"]
        s, _ = sf.read(str(f), dtype="float32", always_2d=True)
        if s.shape[1] == 1:
            s = np.repeat(s, 2, 1)
        i = int(e["t"] * SR)
        if i >= n:
            continue
        j = min(n, i + len(s))
        g = db(ac["sfx_gain_db"] + {"whoosh": -3, "tick": -4, "pop": -2, "alarm": -5, "heartbeat": 0}.get(name, 0))
        fx[i:j] += s[:j - i] * g * 0.5
        placed.append(name)
    out = voice[:, None] + m + fx
    tmp = Path(out_wav).with_suffix(".premaster.wav")
    sf.write(str(tmp), out, SR, subtype="FLOAT")
    stats = loudnorm(tmp, Path(out_wav), ac["target_lufs"], ac["true_peak_db"])
    tmp.unlink(missing_ok=True)
    # music presence check: music RMS where the narrator is silent
    quiet = env < 0.05
    music_rms_db = 20 * np.log10(np.sqrt(np.mean(m[quiet] ** 2)) + 1e-9) if quiet.any() else -99
    stats.update(music_file=str(mpath), music_licensed=licensed, music_rms_db=round(float(music_rms_db), 1),
                 sfx=placed)
    return stats


def loudnorm(src: Path, dst: Path, I=-14.0, TP=-1.5, LRA=11):
    ff = ffmpeg_exe()
    p1 = subprocess.run([ff, "-hide_banner", "-i", str(src), "-af",
                         f"loudnorm=I={I}:TP={TP}:LRA={LRA}:print_format=json", "-f", "null", "-"],
                        capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p1.stderr, re.S)
    meas = json.loads(m.group(0)) if m else None
    if meas:
        af = (f"loudnorm=I={I}:TP={TP}:LRA={LRA}:measured_I={meas['input_i']}:measured_TP={meas['input_tp']}:"
              f"measured_LRA={meas['input_lra']}:measured_thresh={meas['input_thresh']}:"
              f"offset={meas['target_offset']}:linear=true")
    else:
        af = f"loudnorm=I={I}:TP={TP}:LRA={LRA}"
    subprocess.run([ff, "-hide_banner", "-v", "error", "-y", "-i", str(src), "-af", af, "-ar", str(SR),
                    "-c:a", "pcm_s16le", str(dst)], check=True)
    return {"input_lufs": float(meas["input_i"]) if meas else None}
