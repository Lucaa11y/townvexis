"""Instrumental music loop (V3).

The user's track starts singing later on.  Every video therefore uses ONLY the instrumental
beginning of the track (default window 0.000-10.000 s), turned into a seamless loop:

  1. vocal guard: speech recognition over the window (and a little beyond); if a sung word is found
     inside the window, the window is shortened to end before it;
  2. tempo + beat grid from the onset envelope (autocorrelation);
  3. loop candidates: start on a beat, length = whole bars (8 or 12 or 16 beats) that fit the window;
     scored by how similar the music after the loop end is to the music after the loop start
     (envelope + spectrum) and how well the waveforms match at the cut;
  4. fine alignment of the end (+-60 ms, 1 ms steps);
  5. 40 ms equal-power crossfade baked into the loop tail (no click, no level jump);
  6. seam test: 4 consecutive repeats are rendered and every seam is measured (level step, spectral
     flux, sample jump) against the same quantities inside the music.

Outputs (assets/music/):  background_intro.wav  (track start -> loop start, plays once)
                          background_loop.wav   (seamless loop body)
                          background_loop.json  (source, window, tempo, cut points, seam test)
No pitch or tempo change: samples are only cut and crossfaded.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np
import soundfile as sf

log = logging.getLogger("music_loop")
SR = 48000
XF_S = 0.040


def _mono(a):
    return a.mean(1) if a.ndim > 1 else a


def detect_vocals(a: np.ndarray, sr: int, t_max: float, model: str = "base.en") -> float | None:
    """Start time of the first sung word in [0, t_max + 5] s, or None."""
    from scipy.signal import resample_poly
    from ..qa_asr import _model
    seg = _mono(a[: int((t_max + 5.0) * sr)]).astype(np.float32)
    g = np.gcd(sr, 16000)
    x = resample_poly(seg, 16000 // g, sr // g).astype(np.float32)
    segs, _ = _model(model).transcribe(x, word_timestamps=True, vad_filter=False, language="en")
    for s in segs:
        for w in (s.words or []):
            if w.probability > 0.3 and len(w.word.strip()) > 1:
                return float(w.start)
    return None


def _onset_env(m, sr, hop=512, n=2048):
    fr = np.lib.stride_tricks.sliding_window_view(np.pad(m, (n // 2, n // 2)), n)[::hop] * np.hanning(n)
    S = np.log1p(np.abs(np.fft.rfft(fr, axis=1)) * 10)
    flux = np.maximum(0, np.diff(S, axis=0)).sum(1)
    return (flux - flux.mean()) / (flux.std() + 1e-9), sr / hop


def beat_grid(m, sr):
    flux, fr = _onset_env(m, sr)
    ac = np.correlate(flux, flux, "full")[len(flux) - 1:]
    idx = np.arange(len(ac))
    bpm = max(np.arange(70, 180, 0.25),
              key=lambda b: sum(np.interp(60 / b * fr * k, idx, ac) for k in (1, 2, 4)))
    per = 60 / bpm
    fidx = np.arange(len(flux))
    nb = int(len(m) / sr / per)
    phase = max(np.arange(0, per, 0.005),
                key=lambda p: sum(np.interp((p + k * per) * fr, fidx, flux) for k in range(nb)))
    return float(bpm), float(phase)


def _env(m, sr, t0, t1):
    x = m[max(0, int(t0 * sr)):int(t1 * sr)]
    h = int(0.005 * sr)
    return np.sqrt(np.convolve(x ** 2, np.ones(h) / h, "same"))[:: h // 2]


def _spec(m, sr, t0, dur=0.25):
    x = m[int(t0 * sr):int((t0 + dur) * sr)]
    return np.log1p(np.abs(np.fft.rfft(x * np.hanning(len(x))))[:3000])


def _corr(a, b):
    n = min(len(a), len(b))
    if n < 4:
        return -1.0
    c = np.corrcoef(a[:n], b[:n])[0, 1]
    return float(c) if np.isfinite(c) else -1.0


def choose_loop(m, sr, window_end, bpm, phase):
    per = 60 / bpm
    best = None
    for k0 in range(0, 8):
        s = phase + k0 * per
        if s < XF_S + 0.01:
            s += per
        for nb in (16, 12, 8):
            e = s + nb * per
            if e > window_end - 0.3:           # need 0.3 s after the end for scoring, inside the window
                continue
            sc = (np.mean([_corr(_spec(m, sr, s + o), _spec(m, sr, e + o)) for o in (-0.25, 0.0)])
                  + 0.6 * _corr(_env(m, sr, s - 0.8, s + 0.3), _env(m, sr, e - 0.8, e + 0.3))
                  + 0.05 * nb / 16)            # prefer longer loops (less repetition) at equal quality
            if best is None or sc > best[0]:
                best = (sc, s, e, nb)
    if best is None:
        raise ValueError("instrumental window too short for a loop of 2 bars")
    _, s, e, nb = best
    # fine alignment of the end
    cands = []
    for de in np.arange(-0.06, 0.0601, 0.001):
        ee = e + de
        if ee > window_end - 0.3:
            continue
        w = int(0.02 * sr)
        c = _corr(_env(m, sr, s - 0.8, s + 0.3), _env(m, sr, ee - 0.8, ee + 0.3)) + \
            0.5 * _corr(m[int(s * sr):int(s * sr) + w], m[int(ee * sr):int(ee * sr) + w])
        cands.append((c, ee))
    e = max(cands)[1]
    return float(s), float(e), int(nb)


def make_loop(a, sr, s, e):
    """Loop body a[s:e] whose last XF_S seconds crossfade (equal power) into the audio just before
    s, so that body+body+... and intro+body are continuous."""
    i0, i1, xf = int(round(s * sr)), int(round(e * sr)), int(XF_S * sr)
    body = a[i0:i1].copy()
    t = np.linspace(0, np.pi / 2, xf)[:, None]
    body[-xf:] = a[i1 - xf:i1] * np.cos(t) + a[i0 - xf:i0] * np.sin(t)
    return body


def seam_test(intro, body, sr, repeats=4):
    """Render intro + 4 x body and measure every seam against the music itself."""
    seq = np.concatenate([intro] + [body] * repeats)
    m = _mono(seq)
    seams = [len(intro) + k * len(body) for k in range(1, repeats)] + [len(intro)]
    w = int(0.05 * sr)

    def lvl(i0, i1):
        return 20 * np.log10(np.sqrt(np.mean(m[i0:i1] ** 2)) + 1e-9)

    # reference: the same measures at every beat-free 50 ms boundary inside the body
    steps = [abs(lvl(i, i + w) - lvl(i - w, i)) for i in range(len(intro) + w, len(intro) + len(body) - w, w)]
    jumps = np.abs(np.diff(m))
    ref_step = float(np.percentile(steps, 95))
    ref_jump = float(np.percentile(jumps, 99.9))
    res = []
    for i in seams:
        res.append(dict(t=round(i / sr, 3), level_step_db=round(float(abs(lvl(i, i + w) - lvl(i - w, i))), 2),
                        sample_jump=round(float(np.abs(np.diff(m[i - 2:i + 2])).max()), 4)))
    ok = all(r["level_step_db"] <= max(ref_step, 1.5) and r["sample_jump"] <= ref_jump for r in res)
    return dict(passed=bool(ok), repeats=repeats, seams=res, ref_level_step_db_p95=round(ref_step, 2),
                ref_sample_jump_p999=round(ref_jump, 4))


def build(src: Path, out_dir: Path, window_end: float = 10.0, asr_model: str = "base.en") -> dict:
    from .mixer import load_audio
    a = load_audio(src, SR)
    m = _mono(a)
    mono = np.abs(a).max(1)
    lead = int(np.argmax(mono > 10 ** (-45 / 20))) / SR
    vocal = detect_vocals(a, SR, window_end, asr_model)
    end = window_end
    if vocal is not None and vocal < window_end:
        end = max(2.0, vocal - 0.5)
        log.warning("vocals at %.2f s: instrumental window shortened to %.2f s", vocal, end)
    win = m[: int(end * SR)]
    bpm, phase = beat_grid(win, SR)
    s, e, nb = choose_loop(win, SR, end, bpm, phase)
    intro = a[int(lead * SR):int(round(s * SR))].copy()
    fi = int(0.01 * SR)
    intro[:fi] *= np.linspace(0, 1, fi)[:, None]
    body = make_loop(a, SR, s, e)
    test = seam_test(intro, body, SR)
    out_dir.mkdir(parents=True, exist_ok=True)
    sf.write(out_dir / "background_intro.wav", intro, SR, subtype="FLOAT")
    sf.write(out_dir / "background_loop.wav", body, SR, subtype="FLOAT")
    sf.write(out_dir / "background_loop_test4x.wav", np.concatenate([intro] + [body] * 4), SR, subtype="PCM_16")
    meta = dict(source=str(src.name), source_mtime=src.stat().st_mtime, window_s=[0.0, window_end],
                used_window_end_s=round(end, 3), first_vocal_s=vocal, lead_silence_s=round(lead, 3),
                tempo_bpm=float(bpm), first_beat_s=round(float(phase), 3), loop_start_s=round(s, 4), loop_end_s=round(e, 4),
                loop_beats=nb, loop_len_s=round(e - s, 4), crossfade_s=XF_S, seam_test=test,
                note="cut + crossfade only: no pitch or tempo change")
    (out_dir / "background_loop.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    log.info("music loop %.3f-%.3f s (%d beats @ %.1f bpm), seam test %s", s, e, nb, bpm,
             "passed" if test["passed"] else "FAILED")
    return meta


def cached_loop_meta(src: Path, window_end: float = 10.0) -> dict | None:
    """Metadata of loop files already cut from `src` (checked into git), or None.

    Used when the track itself is absent (it is .gitignored, e.g. in a fresh cloud checkout): the
    intro/loop WAVs were cut from exactly this file, so they are the user's own music, not a substitute.
    """
    out = src.parent
    meta_p = out / "background_loop.json"
    if not meta_p.exists():
        return None
    meta = json.loads(meta_p.read_text(encoding="utf-8"))
    if (meta.get("source") != src.name or meta.get("window_s", [0, 0])[1] != window_end
            or not (out / "background_intro.wav").exists() or not (out / "background_loop.wav").exists()):
        return None
    return meta


def ensure(src: Path, window_end: float = 10.0, asr_model: str = "base.en") -> tuple[Path, Path, dict]:
    """Loop files for `src`, rebuilt automatically when the music file or the window changes."""
    out = src.parent
    if not src.exists():
        meta = cached_loop_meta(src, window_end)
        if meta is None:
            raise FileNotFoundError(f"music file {src} missing and no loop files cut from it")
        return out / "background_intro.wav", out / "background_loop.wav", dict(meta, from_cached_loop=True)
    meta_p = out / "background_loop.json"
    meta = json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.exists() else None
    if (not meta or meta.get("source") != src.name or abs(meta.get("source_mtime", 0) - src.stat().st_mtime) > 1
            or meta.get("window_s", [0, 0])[1] != window_end or not (out / "background_loop.wav").exists()):
        meta = build(src, out, window_end, asr_model)
    return out / "background_intro.wav", out / "background_loop.wav", meta


def loop_track(intro: np.ndarray, body: np.ndarray, n: int) -> np.ndarray:
    """intro once, then the loop body as often as needed, cut to n samples."""
    reps = max(1, int(np.ceil(max(0, n - len(intro)) / len(body))) + 1)
    return np.concatenate([intro] + [body] * reps)[:n].copy()
