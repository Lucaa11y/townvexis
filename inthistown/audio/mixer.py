"""Audio mix: narrator + the fixed background track (ducked) + synchronised sound effects.

Signal flow (all at 48 kHz, float, no saturation anywhere):

  voice  -> high-pass 90 Hz -> de-esser (5-10 kHz, dynamic) -> RMS compressor (2.5:1, smooth)
         -> look-ahead peak limiter (gain only, no clipping)                         = voice stem
  music  -> leading silence trimmed (starts on the first audible sample) -> cut to the video
         length, 1.4 s fade-out -> static level -> voice-driven ducking so that during speech
         the music sits `duck_below_voice_db` (default 18 dB) under the voice      = music stem
  sfx    -> per-type gains, de-duplication, -4 dB under speech, ambience beds     = sfx stem
  master -> sum -> two-pass EBU R128 loudnorm (-14 LUFS, true peak <= -1.5 dBTP)

The stems are written next to the mix (voice_stem.wav, music_stem.wav, sfx_stem.wav).  The
voice-to-music ratio is *measured* on the stems and the ducking is re-calibrated (up to 3
passes) until the median ratio during speech lies inside the configured window.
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


class MusicMissing(RuntimeError):
    pass


def db(x):
    return 10 ** (x / 20)


def music_file(cfg=None) -> tuple[Path, bool]:
    """(file, exists).  There is deliberately no alternative/fallback music (only the loop files already
    cut from this very file, see music_loop.cached_loop_meta)."""
    cfg = cfg or load_config()
    p = path(cfg["audio"]["music_path"])
    return p, p.exists()


def load_audio(p: Path, sr=SR) -> np.ndarray:
    """Decode any audio file to float32 stereo at `sr` (FFmpeg handles mp3/m4a/ogg...).
    Resampling does not change pitch or tempo."""
    p = Path(p)
    if p.suffix.lower() in (".wav", ".flac"):
        a, r = sf.read(str(p), dtype="float32", always_2d=True)
    else:
        raw = subprocess.run([ffmpeg_exe(), "-v", "error", "-i", str(p), "-map", "0:a:0", "-f", "f32le",
                              "-ac", "2", "-ar", str(sr), "-"], capture_output=True, check=True).stdout
        return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()
    if a.shape[1] == 1:
        a = np.repeat(a, 2, 1)
    if r != sr:
        g = np.gcd(r, sr)
        a = resample_poly(a, sr // g, r // g, axis=0).astype(np.float32)
    return a[:, :2]


# ------------------------------------------------------------------ envelopes / dynamics
def _smooth(x, attack, release, hop):
    """One-pole attack/release follower over a block sequence."""
    a = np.exp(-hop / max(attack, 1e-4))
    r = np.exp(-hop / max(release, 1e-4))
    out = np.empty_like(x)
    acc = float(x[0]) if len(x) else 0.0
    for i, v in enumerate(x):
        acc = a * acc + (1 - a) * v if v > acc else r * acc + (1 - r) * v
        out[i] = acc
    return out


def block_rms(x, hop_s=0.01):
    h = int(hop_s * SR)
    nb = int(np.ceil(len(x) / h))
    pad = np.zeros(nb * h, np.float32)
    pad[:len(x)] = x
    return np.sqrt((pad.reshape(nb, h) ** 2).mean(1) + 1e-12), h


def _upsample_blocks(g, h, n):
    return np.interp(np.arange(n) / h, np.arange(len(g)) + 0.5, g).astype(np.float32)


def envelope(x, attack=0.02, release=0.25, hop=0.01):
    """Peak-ish envelope with separate attack/release (kept for compatibility)."""
    h = int(hop * SR)
    nb = int(np.ceil(len(x) / h))
    pad = np.zeros(nb * h, np.float32)
    pad[:len(x)] = np.abs(x)
    env = _smooth(pad.reshape(nb, h).max(1), attack, release, hop)
    return np.interp(np.arange(len(x)) / h, np.arange(nb), env).astype(np.float32)


def deess(v, thresh_db=-6.0, max_red_db=6.0):
    """Reduce the 5-10 kHz band only while it dominates (sharp 's'/'t' sounds)."""
    hi = sosfilt(butter(4, [5000 / (SR / 2), 10000 / (SR / 2)], "band", output="sos"), v)
    hr, h = block_rms(hi.astype(np.float32), 0.005)
    fr, _ = block_rms(v, 0.005)
    rel = 20 * np.log10(hr / fr)
    red = np.clip(rel - thresh_db, 0, max_red_db)
    red = _smooth(red, 0.002, 0.04, 0.005)
    g = _upsample_blocks(db(-red) - 1.0, h, len(v))       # gain applied to the band only
    return (v + hi * g).astype(np.float32)


def compress(v, thresh_db=-24.0, ratio=2.5, attack=0.01, release=0.15):
    r, h = block_rms(v, 0.005)
    lvl = 20 * np.log10(r)
    over = np.maximum(0, lvl - thresh_db)
    red = over - over / ratio
    red = _smooth(red, attack, release, 0.005)
    return (v * _upsample_blocks(db(-red), h, len(v))).astype(np.float32)


def limit(x, ceiling=0.89, lookahead=0.005, release=0.06):
    """Look-ahead peak limiter: smooth gain reduction, never clips or saturates."""
    mono = np.abs(x).max(1) if x.ndim > 1 else np.abs(x)
    la = int(lookahead * SR)
    from scipy.ndimage import maximum_filter1d
    pk = maximum_filter1d(mono, size=2 * la + 1)
    need = np.minimum(1.0, ceiling / np.maximum(pk, 1e-9))
    # release smoothing (gain may drop instantly - covered by look-ahead window - and recover slowly)
    h = int(0.001 * SR)
    nb = int(np.ceil(len(need) / h))
    padn = np.ones(nb * h, np.float32)
    padn[:len(need)] = need
    g = padn.reshape(nb, h).min(1)
    rr = np.exp(-0.001 / release)
    out = np.empty_like(g)
    acc = 1.0
    for i, v in enumerate(g):
        acc = v if v < acc else rr * acc + (1 - rr) * v
        out[i] = acc
    gain = np.interp(np.arange(len(mono)) / h, np.arange(nb) + 0.5, out).astype(np.float32)
    gain = np.minimum(gain, need)
    return (x * (gain[:, None] if x.ndim > 1 else gain)).astype(np.float32)


def k_level(x, hop=0.1, win=0.4):
    """Short-term loudness proxy (K-weighting approximation, 400 ms windows, dB)."""
    mono = x.mean(1) if x.ndim > 1 else x
    y = sosfilt(butter(2, 60 / (SR / 2), "high", output="sos"), mono)
    y = y + 0.58 * sosfilt(butter(2, 1500 / (SR / 2), "high", output="sos"), y)   # ~ +4 dB shelf
    h, w = int(hop * SR), int(win * SR)
    lv = []
    for i in range(0, max(1, len(y) - w), h):
        seg = y[i:i + w]
        lv.append(10 * np.log10(np.mean(seg ** 2) + 1e-12))
    return np.array(lv), h


# ------------------------------------------------------------------ voice
def process_voice(v):
    v = sosfilt(butter(2, 90 / (SR / 2), "high", output="sos"), v).astype(np.float32)
    act = np.abs(v) > 0.01
    rms = np.sqrt(np.mean(v[act] ** 2)) if act.any() else 0.1
    v = v * (0.12 / max(rms, 1e-4))
    v = deess(v)
    v = compress(v, thresh_db=-22.0, ratio=2.5)
    act = np.abs(v) > 0.01
    rms = np.sqrt(np.mean(v[act] ** 2)) if act.any() else 0.1
    v = v * (0.14 / max(rms, 1e-4))
    return limit(v, 0.89)


def speech_activity(voice, pre=0.08, release=0.35):
    """0..1 per sample: 1 while the narrator speaks (opens slightly before the first syllable)."""
    r, h = block_rms(voice, 0.01)
    on = (20 * np.log10(r) > -38).astype(np.float32)
    shift = int(pre / 0.01)
    on = np.maximum(on, np.concatenate([on[shift:], np.zeros(shift, np.float32)]))   # look-ahead
    env = _smooth(on, 0.03, release, 0.01)
    return np.clip(_upsample_blocks(env, h, len(voice)), 0, 1)


# ------------------------------------------------------------------ music
def prepare_music(m, n, fade_out=1.4):
    """Start on the first audible sample, cut to n samples, fade out.  No pitch/tempo change."""
    mono = np.abs(m).max(1)
    first = int(np.argmax(mono > db(-45))) if (mono > db(-45)).any() else 0
    m = m[first:]
    if len(m) < n:
        # only for videos longer than the track (never with a 2 min track and 40 s videos):
        # restart the track with a short crossfade instead of stretching it
        reps = int(np.ceil(n / len(m))) + 1
        xf = int(0.3 * SR)
        out = m.copy()
        for _ in range(reps):
            f = np.linspace(0, 1, xf)[:, None]
            out[-xf:] = out[-xf:] * (1 - f) + m[:xf] * f
            out = np.concatenate([out, m[xf:]])
        m = out
    m = m[:n].copy()
    fi = int(0.01 * SR)
    m[:fi] *= np.linspace(0, 1, fi)[:, None]
    fo = int(min(fade_out, n / SR * 0.1) * SR)
    m[-fo:] *= (np.linspace(1, 0, fo) ** 1.6)[:, None]
    return m, first / SR


def finish_music(m, fade_out=1.4):
    """10 ms fade-in (no click on the first sample), fade-out at the end of the video."""
    m = m.copy()
    n = len(m)
    fi = int(0.01 * SR)
    m[:fi] *= np.linspace(0, 1, fi)[:, None]
    fo = int(min(fade_out, n / SR * 0.1) * SR)
    m[-fo:] *= (np.linspace(1, 0, fo) ** 1.6)[:, None]
    return m


# ------------------------------------------------------------------ sfx
SFX_GAIN = {"whoosh": -6, "whoosh_short": -8, "tick": -6, "beep": -8, "pop": -6, "alarm": -9, "heartbeat": -2,
            "riser": -7, "bass_hit": 0, "boom": -2, "impact": -3, "grab": -5, "door_slam": -3, "door_creak": -6,
            "gasp_hit": -4, "sting": -6, "cash": -6, "ding": -7, "glitch": -6,
            "grow": -6, "shrink": -6, "teleport": -7, "magic": -8,
            # V5 game interface + action library (levels measured against the voice in the mix QA)
            "ui_click": -9, "ui_pop": -8, "ui_whoosh": -8, "ui_open": -8, "access_denied": -5, "error_buzz": -8,
            "comedy_boing": -6, "comedy_slide": -7, "sad_trombone": -6, "quest_complete": -6, "xp_pop": -9,
            "level_up": -5, "premium_unlock": -4, "coins": -7, "transform_whoosh": -6, "reward_impact": -3,
            "reward_reveal": -5, "legendary": -4, "success_short": -7, "loop_mower": -10, "engine_rev": -5,
            "engine_start": -6, "countdown_beep": -7, "countdown_final": -5, "warning": -8, "glitch_digital": -7,
            "reset_impact": -3, "door_handle": -6, "lock_rattle": -7, "notify": -5, "purchase": -6}


def place_sfx(n, events, sdir, speech, base_db):
    fx = np.zeros((n, 2), np.float32)
    placed, last_t, cache = [], {}, {}
    for e in sorted(events, key=lambda e: e["t"]):
        name = e["name"]
        f = sdir / f"{name}.wav"
        if not f.exists():
            log.warning("unknown sfx %s", name)
            continue
        fam = re.sub(r"_\d+$", "", name)
        min_gap = e.get("min_gap", 0.09 if fam.startswith("step") else 0.35)
        if fam in last_t and e["t"] - last_t[fam] < min_gap:      # avoid machine-gun repeats
            continue
        last_t[fam] = e["t"]
        if name not in cache:
            s, _ = sf.read(str(f), dtype="float32", always_2d=True)
            cache[name] = np.repeat(s, 2, 1) if s.shape[1] == 1 else s
        s = cache[name]
        i = int(max(0.0, e["t"]) * SR)
        if i >= n:
            continue
        if name.startswith("amb_") or name.startswith("loop_"):
            dur = int(e.get("dur", 3.0) * SR)
            reps = int(np.ceil(dur / len(s)))
            s = np.tile(s, (reps, 1))[:dur].copy()
            fl = min(len(s) // 3, int(e.get("fade", 0.12 if name.startswith("loop_") else 0.5) * SR))
            s[:fl] *= np.linspace(0, 1, fl)[:, None]
            s[-fl:] *= np.linspace(1, 0, fl)[:, None]
            g = db(base_db + (SFX_GAIN.get(fam, -10) if name.startswith("loop_") else -22) + e.get("gain_db", 0))
        else:
            g = db(base_db + SFX_GAIN.get(fam, -6 if fam.startswith("step") else -4) + e.get("gain_db", 0))
        j = min(n, i + len(s))
        seg = s[:j - i] * g
        pan = e.get("pan", 0.0)
        if pan:
            seg = seg * np.array([1 - max(0, pan) * 0.6, 1 + min(0, pan) * 0.6], np.float32)
        fx[i:j] += seg
        placed.append({"t": round(e["t"], 3), "name": name})
    # every effect steps back while the narrator talks
    fx *= db(-4.0 * speech)[:, None]
    return fx, placed


# ------------------------------------------------------------------ main
def mix(voice_wav: Path, duration: float, sfx_events: list[dict], out_wav: Path) -> dict:
    cfg = load_config()
    ac = cfg["audio"]
    ensure_assets(path("."))
    mpath, ok = music_file(cfg)
    from . import music_loop
    if not ok and music_loop.cached_loop_meta(mpath, float(ac.get("music_loop_window_s", 10.0))) is None:
        raise MusicMissing(f"Background music file not found: {mpath}. Put the track there (or upload it in "
                           f"'Stimme & Musik'); no substitute music is used (the checked-in loop files cut from it are used "
                           f"when present).")
    v, vsr = sf.read(str(voice_wav), dtype="float32")
    if v.ndim > 1:
        v = v.mean(1)
    if vsr != SR:
        g = np.gcd(vsr, SR)
        v = resample_poly(v, SR // g, vsr // g).astype(np.float32)
    n = int(duration * SR)
    voice = np.zeros(n, np.float32)
    voice[:min(n, len(v))] = v[:n]
    voice = process_voice(voice)
    speech = speech_activity(voice)

    # V3: only the instrumental beginning of the track, as a seamless loop (the song sings later)
    win = float(ac.get("music_loop_window_s", 10.0))
    intro_p, loop_p, loop_meta = music_loop.ensure(mpath, win, cfg.get("qa", {}).get("asr_model", "base.en"))
    intro_a = sf.read(str(intro_p), dtype="float32", always_2d=True)[0]
    body_a = sf.read(str(loop_p), dtype="float32", always_2d=True)[0]
    music_raw = finish_music(music_loop.loop_track(intro_a, body_a, n))
    lead_trim = loop_meta["lead_silence_s"]
    v_lv, hop = k_level(voice)
    m_lv, _ = k_level(music_raw)
    sp_blocks = np.array([speech[min(n - 1, i * hop + hop * 2)] > 0.9 for i in range(len(v_lv))])
    voice_level = float(np.median(v_lv[sp_blocks])) if sp_blocks.any() else -20.0
    music_level = float(np.median(m_lv[m_lv > -60])) if (m_lv > -60).any() else -20.0
    gap_rel = float(ac.get("music_gap_below_voice_db", 9.0))     # music level in pauses / intro
    target = float(ac.get("duck_below_voice_db", 18.0))          # music level under speech
    lo_ok, hi_ok = ac.get("duck_window_db", [15.0, 22.0])
    duck = target - gap_rel
    base = voice_level - gap_rel - music_level
    sdir = path("assets/sfx")
    ratio = None
    for it in range(3):
        mg = db(base - duck * speech)
        music = music_raw * mg[:, None]
        m_lv2, _ = k_level(music)
        k = min(len(v_lv), len(m_lv2))
        diff = v_lv[:k][sp_blocks[:k]] - m_lv2[:k][sp_blocks[:k]]
        ratio = float(np.median(diff)) if len(diff) else None
        if ratio is None or lo_ok + 0.5 <= ratio <= hi_ok - 0.5 and abs(ratio - target) < 1.5:
            break
        duck += target - ratio                                   # measured -> corrected
    fx, placed = place_sfx(n, sfx_events, sdir, speech, ac.get("sfx_gain_db", -8.0) + 20 * np.log10(0.14 / 0.1))
    stems = Path(out_wav).parent
    sf.write(stems / "voice_stem.wav", voice, SR, subtype="FLOAT")
    sf.write(stems / "music_stem.wav", music, SR, subtype="FLOAT")
    sf.write(stems / "sfx_stem.wav", fx, SR, subtype="FLOAT")
    out = voice[:, None] + music + fx
    out = limit(out, 0.95)
    tmp = Path(out_wav).with_suffix(".premaster.wav")
    sf.write(str(tmp), out, SR, subtype="FLOAT")
    stats = loudnorm(tmp, Path(out_wav), ac["target_lufs"], ac["true_peak_db"])
    tmp.unlink(missing_ok=True)
    # measure the music only where it plays at full level: not in the final fade-out after the last word
    body = np.zeros(len(speech), bool)
    body[:max(1, len(speech) - int(1.0 * SR))] = True
    quiet = (speech < 0.05) & body
    if not quiet.any():   # fluent narration with short breaths: no fully speech-free stretch
        quiet = (speech <= np.quantile(speech[body], 0.1)) & body
    music_rms_db = 20 * np.log10(np.sqrt(np.mean(music[quiet] ** 2)) + 1e-9) if quiet.any() else -99
    # SFX must never be louder than the voice where both play
    both = (speech > 0.9)
    sfx_over = float(20 * np.log10((np.abs(fx[both]).max() + 1e-9) / (np.abs(voice[both]).max() + 1e-9))) \
        if both.any() else -99.0
    stats.update(music_loop=dict(start_s=loop_meta['loop_start_s'], end_s=loop_meta['loop_end_s'],
                                 window_s=loop_meta['window_s'], seam_test_passed=loop_meta['seam_test']['passed'],
                                 first_vocal_s=loop_meta['first_vocal_s']))
    stats.update(music_file=str(mpath), music_present=True, music_from_cached_loop=bool(loop_meta.get("from_cached_loop")),
                 music_lead_trim_s=round(lead_trim, 3),
                 music_rms_db=round(float(music_rms_db), 1), voice_music_ratio_db=round(ratio, 1) if ratio else None,
                 duck_db=round(float(duck), 1), sfx=placed, sfx_vs_voice_peak_db=round(sfx_over, 1),
                 music_rights_confirmed=bool(ac.get("music_rights_confirmed", False)))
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
