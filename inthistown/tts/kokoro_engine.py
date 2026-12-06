"""Local Kokoro-82M text-to-speech (ONNX) with exact word timestamps.

The ONNX export used here (onnx-community/Kokoro-82M-v1.0-ONNX-timestamped)
returns the predicted duration of every phoneme token next to the waveform,
so word timings come straight from the model ("forced alignment by
construction") instead of being guessed.
"""
from __future__ import annotations

import json
import logging
import re
import threading
from dataclasses import dataclass, asdict
from pathlib import Path

import numpy as np

log = logging.getLogger(__name__)

SR = 24000
_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+")


@dataclass
class Word:
    text: str          # display text (as written in the script)
    start: float       # seconds
    end: float
    phonemes: str = ""

    def to_dict(self):
        return asdict(self)


def _init_espeak():
    import espeakng_loader
    from phonemizer.backend.espeak.wrapper import EspeakWrapper
    EspeakWrapper.set_library(espeakng_loader.get_library_path())
    EspeakWrapper.data_path = espeakng_loader.get_data_path()


class KokoroTTS:
    _lock = threading.Lock()

    def __init__(self, model_dir: str | Path, voice: str = "am_puck", speed: float = 1.1):
        import onnxruntime as ort
        import warnings
        warnings.filterwarnings("ignore", category=SyntaxWarning)
        _init_espeak()
        from misaki import en, espeak
        model_dir = Path(model_dir)
        model_file = model_dir / "model.onnx"
        if not model_file.exists():
            raise FileNotFoundError(
                f"Kokoro model missing: {model_file}. Run 'python -m inthistown.setup_models'.")
        tok = json.loads((model_dir / "tokenizer.json").read_text(encoding="utf-8"))
        self.vocab: dict[str, int] = tok["model"]["vocab"]
        so = ort.SessionOptions()
        so.intra_op_num_threads = 0
        providers = [p for p in ("CUDAExecutionProvider", "DmlExecutionProvider", "CPUExecutionProvider")
                     if p in ort.get_available_providers()]
        self.sess = ort.InferenceSession(str(model_file), so, providers=providers)
        self.g2p = en.G2P(trf=False, british=False, fallback=espeak.EspeakFallback(british=False))
        self.model_dir = model_dir
        self.speed = speed
        self.set_voice(voice)

    def set_voice(self, voice: str):
        """A voice name ("am_michael") or a weighted blend ("am_michael:0.6+am_puck:0.4").

        Blending averages Kokoro's style vectors - this changes timbre/prosody inside the
        model (no signal-processing pitch shift)."""
        parts = []
        for item in voice.split("+"):
            name, _, w = item.strip().partition(":")
            f = self.model_dir / "voices" / f"{name}.bin"
            if not f.exists():
                raise FileNotFoundError(f"voice file missing: {f}")
            parts.append((np.fromfile(f, dtype=np.float32).reshape(-1, 1, 256), float(w or 1.0)))
        tot = sum(w for _, w in parts)
        self.voice = voice
        self.style = sum(v * (w / tot) for v, w in parts).astype(np.float32)

    # ------------------------------------------------------------------ core
    def _phonemize(self, text: str):
        ps, tokens = self.g2p(text)
        # rebuild phoneme string from tokens so we know which chars belong to which token
        pieces, spans = [], []
        pos = 0
        for t in tokens:
            ph = t.phonemes or ""
            ph = "".join(c for c in ph if c in self.vocab)
            spans.append((pos, pos + len(ph), t.text))
            pieces.append(ph)
            pos += len(ph)
            if t.whitespace:
                pieces.append(" ")
                pos += 1
        return "".join(pieces), spans

    def _infer(self, phonemes: str):
        ids = [self.vocab[c] for c in phonemes if c in self.vocab][:508]
        inp = np.array([[0, *ids, 0]], dtype=np.int64)
        style = self.style[min(len(ids), len(self.style) - 1)]
        with self._lock:
            wav, dur = self.sess.run(None, {"input_ids": inp, "style": style,
                                            "speed": np.array([self.speed], dtype=np.float32)})
        return wav[0].astype(np.float32), dur[0].astype(np.float64)

    def synthesize(self, text: str, sentence_pause: float = 0.1, comma_pause: float = 0.0):
        """Return (audio float32 @24k, [Word]) for the full text."""
        sentences = [s.strip() for s in _SENT_SPLIT.split(text.strip()) if s.strip()]
        audio_parts: list[np.ndarray] = []
        words: list[Word] = []
        t0 = 0.0
        for si, sent in enumerate(sentences):
            ph, spans = self._phonemize(sent)
            wav, dur = self._infer(ph)
            total_units = dur.sum()
            spu = len(wav) / total_units if total_units else 600.0   # samples per duration unit
            # cumulative start of every phoneme char (index+1 because of the leading pad)
            cum = np.concatenate([[0.0], np.cumsum(dur)]) * spu / SR
            lead = cum[1]                     # leading pad duration
            n = len(ph)
            end_speech = cum[n + 1 - 0] if n + 1 < len(cum) else cum[-1]
            # trim: keep a tiny bit of the lead-in, drop the trailing pad
            cut_start = max(0.0, lead - 0.03)
            cut_end = min(len(wav) / SR, cum[n + 1] + 0.06) if n + 1 < len(cum) else len(wav) / SR
            # cap the silence carried by final punctuation so pacing stays snappy
            if n >= 1 and ph[-1] in ".!?…" and n + 1 < len(cum):
                cut_end = min(cut_end, cum[n] + 0.12)
            seg = _level(wav[int(cut_start * SR):int(cut_end * SR)].copy())
            # tiny fades to avoid clicks at chunk joins
            fl = min(len(seg) // 4, int(0.006 * SR))
            if fl > 0:
                seg[:fl] *= np.linspace(0, 1, fl)
                seg[-fl:] *= np.linspace(1, 0, fl)
            for a, b, txt in spans:
                if not re.search(r"[A-Za-z0-9]", txt):
                    continue
                ws = cum[a + 1] - cut_start + t0
                we = cum[b + 1] - cut_start + t0 if b + 1 < len(cum) else ws + 0.2
                words.append(Word(txt, round(float(ws), 4), round(float(max(we, ws + 0.05)), 4),
                                  ph[a:b]))
            audio_parts.append(seg)
            t0 += len(seg) / SR
            if si < len(sentences) - 1 and sentence_pause > 0:
                audio_parts.append(np.zeros(int(sentence_pause * SR), np.float32))
                t0 += sentence_pause
        audio = np.concatenate(audio_parts) if audio_parts else np.zeros(1, np.float32)
        words = _align_to_display(text, words)
        return audio, words


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _align_to_display(text: str, words: list[Word]) -> list[Word]:
    """Map G2P tokens back onto the whitespace-separated display words.

    G2P may split ("don't" -> "do","n't") or merge tokens; the subtitle system
    needs one entry per display word with correct timing.
    """
    disp = [w for w in text.split() if re.search(r"[A-Za-z0-9]", w)]
    out: list[Word] = []
    ti = 0
    for d in disp:
        target = _norm(d)
        if ti >= len(words):
            # ran out: extend from last word
            last = out[-1] if out else Word("", 0, 0.2)
            out.append(Word(d, last.end, last.end + 0.2))
            continue
        start = words[ti].start
        acc = _norm(words[ti].text)
        end = words[ti].end
        ph = words[ti].phonemes
        ti += 1
        # merge following tokens while they are part of this display word
        while ti < len(words) and len(acc) < len(target) and target.startswith(acc + _norm(words[ti].text)[:1]):
            acc += _norm(words[ti].text)
            end = words[ti].end
            ph += words[ti].phonemes
            ti += 1
        out.append(Word(d, start, end, ph))
    # tokens that the display text merged (numbers like "$5,000" -> several words) are covered
    # by extending each word to the start of the next one when the gap is tiny
    for i in range(len(out) - 1):
        if out[i + 1].start - out[i].end < 0.03:
            out[i].end = max(out[i].end, out[i + 1].start)
    return out


_ENGINE: KokoroTTS | None = None


def get_engine(cfg: dict) -> KokoroTTS:
    global _ENGINE
    from ..config import path
    t = cfg["tts"]
    if _ENGINE is None:
        _ENGINE = KokoroTTS(path(t["model_dir"]), t["voice"], t["speed"])
    else:
        if _ENGINE.voice != t["voice"]:
            _ENGINE.set_voice(t["voice"])
        _ENGINE.speed = t["speed"]
    return _ENGINE


def _level(seg: np.ndarray, target_rms: float = 0.085, ceiling: float = 0.89) -> np.ndarray:
    """Even loudness from sentence to sentence, without clipping.

    Kokoro's raw output differs by several dB between sentences and occasionally exceeds
    full scale (hard clipping = clicks/harshness).  Each sentence gets one static gain:
    towards a common speech RMS, but never so much that its peak passes the ceiling.
    A static gain cannot add distortion (unlike a saturating limiter)."""
    act = np.abs(seg) > 0.02
    if act.sum() < 100:
        return seg
    rms = float(np.sqrt(np.mean(seg[act] ** 2)))
    peak = float(np.abs(seg).max())
    g = min(target_rms / max(rms, 1e-5), ceiling / max(peak, 1e-5))
    return (seg * g).astype(np.float32)


def write_wav(path: str | Path, audio: np.ndarray, sr: int = SR):
    import soundfile as sf
    peak = float(np.abs(audio).max()) if len(audio) else 0.0
    if peak > 0.98:                       # scale, never clip
        audio = audio * (0.98 / peak)
    sf.write(str(path), audio, sr, subtype="PCM_16")
