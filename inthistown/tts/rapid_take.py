"""Rapid-Fire narration take for the production pipeline (Voice Engine V2, Battle Pass V2 rework).

One coherent take of the WHOLE script with the engine chosen in `config [tts.rapid]`
(Kokoro in the main venv, Qwen3-TTS / Chatterbox in their own venvs), then the rapid chain
(trim -> tighten only over-long pauses with protected word edges -> pitch-preserving tempo only if
the take misses the target WPM, max x1.12) and forced alignment of the script to the final audio.

Config keys ([tts.rapid]):
  engine       "kokoro" | "qwen" | "chatterbox"
  voice        Kokoro voice / blend  (kokoro)
  model, speaker, instruct           (qwen; instruct "base" | "emphasis" | free text)
  ref_wav, exaggeration, cfg_weight  (chatterbox)
  emphasis     true -> meaning-based emphasis plan (Kokoro stress markup / Qwen focus instruction)
  target_wpm   e.g. 215
  max_tempo    post tempo limit (default 1.12, the speed should come from the engine)
  keywords     focus words for the emphasis plan (a story's "stress" list wins)
generate(..., stress=[...]) appends the story's explicit stress list to the Qwen instruction.
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

from . import emphasis as E
from . import rapid as R

SR = 24000
ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "tools" / "voice_lab"
KOKORO_RAPID = dict(continuous=True, stop_pause_min=0.0, stop_pause_max=0.12, comma_pause_max=0.06,
                    ellipsis_pause=None, max_chunk_chars=380, max_chunk_sentences=12)
QWEN_STYLE = ("Young American male narrator of a viral Roblox short. Speak fast, upbeat and fluent, as one "
              "continuous stream of information with an even quick pace. No dramatic pauses, and keep the "
              "pitch up at the end of sentences instead of dropping it.")


def _venv_python(name: str) -> Path | None:
    for c in (ROOT / f".venv-{name}" / "bin" / "python", ROOT / f".venv-{name}" / "Scripts" / "python.exe"):
        if c.exists():
            return c
    return None


def split_sentences(text: str) -> list[str]:
    """Sentences at . ! ? followed by a space (Mr./Dr. kept)."""
    import re
    parts = re.split(r"(?<!Mr\.)(?<!Dr\.)(?<=[.!?])\s+", text.strip())
    return [p for p in parts if p.strip()]


def join_sentences(segs: list[np.ndarray], sr: int, sents: list[str], pause: float) -> np.ndarray:
    """Each sentence trimmed + tightened on its own, then joined with exactly `pause` seconds."""
    tail = 0.03                     # decay kept after the last audible frame counts toward the pause
    gap = np.zeros(int(round(max(pause - tail, 0.0) * sr)), np.float32)
    out = []
    for i, (seg, t) in enumerate(zip(segs, sents)):
        x = R.trim_edges(seg, sr, tail=tail)
        x, _ = R.tighten(x, sr, 0.11, 0.07)
        x = R.trim_edges(x, sr, tail=tail)
        out += [x] + ([gap] if i < len(segs) - 1 else [])
    return np.concatenate(out)


def polish(a: np.ndarray, sr: int, af: str | None) -> np.ndarray:
    """Optional ffmpeg filter chain on the finished take (EQ / de-esser / gentle compression)."""
    if not af:
        return a
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "pipe:0",
                        "-af", af, "-f", "f32le", "-ar", str(sr), "-ac", "1", "pipe:1"],
                       input=a.astype(np.float32).tobytes(), capture_output=True, check=True)
    return np.frombuffer(r.stdout, dtype=np.float32).copy()


POLISH = {   # named filter chains for config [tts.rapid] polish = "<name>" (or a raw ffmpeg -af string)
    # dry close-mic: rumble cut, a little chest warmth, tame the metallic codec band and the sizzle,
    # gentle 2.5:1 compression for an even "creator mic" level. No reverb.
    "natural": "highpass=f=75,equalizer=f=200:t=q:w=1.0:g=2.5,equalizer=f=3300:t=q:w=1.4:g=-2,"
               "equalizer=f=7500:t=q:w=1.5:g=-3.5,deesser=i=0.35,"
               "acompressor=threshold=-20dB:ratio=2.5:attack=6:release=120:makeup=1.5,lowpass=f=12500",
    # stronger: more body, darker top, a touch of harmonic exciter on the presence band
    "warm": "highpass=f=70,equalizer=f=160:t=q:w=0.9:g=3.5,equalizer=f=450:t=q:w=1.2:g=-1.5,"
            "equalizer=f=3000:t=q:w=1.2:g=-3,equalizer=f=6500:t=q:w=1.4:g=-4,deesser=i=0.45,"
            "aexciter=amount=0.6:drive=4:freq=2500:blend=0,"
            "acompressor=threshold=-22dB:ratio=3:attack=5:release=150:makeup=2,lowpass=f=11500",
}


def _external(name: str, script: str, job: dict, segments: int = 0):
    py = _venv_python(name)
    if py is None:
        raise RuntimeError(f"{name} venv missing (tools/voice_lab/setup_engines.bat)")
    with tempfile.TemporaryDirectory() as td:
        job = dict(job, out=str(Path(td) / "take.wav"))
        jf = Path(td) / "job.json"
        jf.write_text(json.dumps(job), encoding="utf-8")
        r = subprocess.run([str(py), str(LAB / script), str(jf)], capture_output=True, text=True,
                           env=dict(os.environ, PYTHONIOENCODING="utf-8"), timeout=3600)
        if r.returncode != 0 or not Path(job["out"]).exists():
            raise RuntimeError(f"{name} failed: {(r.stderr or r.stdout)[-600:]}")
        if segments:
            segs = [np.asarray(sf.read(f'{job["out"]}.{i}.wav', dtype="float32")[0], np.float32).reshape(-1)
                    for i in range(segments)]
            sr = sf.info(job["out"]).samplerate
        a, sr = sf.read(job["out"], dtype="float32")
        meta = json.loads(Path(job["out"] + ".json").read_text()) if Path(job["out"] + ".json").exists() else {}
    if segments:
        return segs, sr, meta
    return np.asarray(a, np.float32).reshape(-1), sr, meta


def _kokoro(cfg, rc, text, markup, speed):
    from ..config import path
    from .kokoro_engine import KokoroTTS
    tts = KokoroTTS(path(cfg["tts"]["model_dir"]), "am_puck", speed)
    tts.set_voice(rc.get("voice", cfg["tts"]["voice"]))
    a, _ = tts.synthesize(text, 0.08, markup=markup, **KOKORO_RAPID)
    return np.asarray(a, np.float32)


def stress_instruction(stress: list[str] | None) -> str:
    """Explicit stress list (story JSON "stress") as a Qwen instruction sentence."""
    if stress:
        return ("Give a light natural stress to these phrases only, and keep all other words quick and even: "
                + ", ".join(stress) + ".")
    return ("Give a light natural stress only to the key nouns and the punchline words, and keep all other "
            "words quick and even.")


def generate(cfg: dict, text: str, stress: list[str] | None = None) -> tuple[np.ndarray, dict]:
    rc = cfg["tts"]["rapid"]
    eng = rc["engine"]
    plan = E.analyze(text, [w.lower() for w in stress] if stress else rc.get("keywords"))
    target = rc.get("target_wpm")
    info = {"engine": eng, "focus": plan.focus_words}
    if eng == "kokoro":
        markup = E.kokoro_markup(plan) if rc.get("emphasis", True) else None
        s0 = float(rc.get("speed", 1.15))
        a = _kokoro(cfg, rc, text, markup, s0)
        if target:          # model speed reaches the target (no post speed-up): one calibration take
            p0, _ = R.rapid_chain(a, SR, text, None)
            w0 = R.wpm(text, len(p0) / SR)
            s1 = float(np.clip(s0 * target / w0, 0.8, 1.8))
            a = _kokoro(cfg, rc, text, markup, s1)
            info["speed"] = round(s1, 3)
        sr = SR
    elif eng == "qwen":
        ins = rc.get("instruct", "base")
        instr = E.instruct_hint(plan, QWEN_STYLE) if ins == "emphasis" else QWEN_STYLE if ins == "base" else ins
        if ins != "emphasis":
            instr = instr + " " + stress_instruction(stress)
        job = {"model": rc.get("model", "Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice"), "speaker": rc.get("speaker", "Aiden"),
               "language": "English", "text": text, "instruct": instr, "dtype": rc.get("dtype", "auto"),
               "seed": rc.get("seed", 7)}
        if rc.get("per_sentence"):
            # one call per sentence: sentence ends exactly at the full stops (the user heard full-stop
            # melodies in the middle of sentences and none at real ends in the one-take version)
            sents = split_sentences(text)
            segs, sr, meta = _external("qwen", "gen_qwen.py", dict(job, texts=sents), segments=len(sents))
            a = join_sentences(segs, sr, sents, float(rc.get("sentence_pause", 0.1)))
            info["sentences"] = len(sents)
        else:
            a, sr, meta = _external("qwen", "gen_qwen.py", job)
        info.update(model=meta.get("model"), speaker=meta.get("speaker"), instruct=meta.get("instruct_used"))
    elif eng == "chatterbox":
        job = {"variant": rc.get("variant", "standard"), "text": text, "seed": rc.get("seed", 7),
               "ref": str(ROOT / rc["ref_wav"]) if rc.get("ref_wav") else None}
        for k in ("exaggeration", "cfg_weight", "temperature"):
            if k in rc:
                job[k] = rc[k]
        a, sr, meta = _external("chatterbox", "gen_chatterbox.py", job)
        info.update(model="chatterbox " + job["variant"], ref=rc.get("ref_wav"))
    else:
        raise ValueError(f"unknown rapid engine {eng}")
    a = R.resample(a, sr, SR)
    out, post = R.rapid_chain(a, SR, text, target if eng != "kokoro" else None,
                              max_tempo=float(rc.get("max_tempo", 1.12)), min_tempo=0.9,
                              tighten_audio=not (eng == "qwen" and rc.get("per_sentence")))
    if rc.get("polish"):
        out = R.level(polish(out, SR, POLISH.get(rc["polish"], rc["polish"])))
        post["polish"] = rc["polish"]
    info["post"] = post
    info["measure"] = R.measure(out, SR, text)
    return out, info
