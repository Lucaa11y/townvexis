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

# Fluent narration (fix 2026-12-07, user report: "the voice stops after 'Mr.' for a second, and pauses
# almost everywhere"). Causes: (1) the text was cut into single sentences at every '.', so "Mr." became
# a sentence of its own; (2) every sentence was synthesised separately, so Kokoro restarted its
# intonation each time and every sentence got its own trailing silence + a fixed gap; (3) pauses that
# the model puts on punctuation were never limited.  Now: abbreviations are spoken words, several
# sentences go to the model together (natural prosody), and punctuation pauses are capped.
ABBREVIATIONS = {   # written form -> spoken form (one word each, so subtitle words stay 1:1)
    "Mr.": "Mister", "Mrs.": "Missus", "Ms.": "Miz", "Dr.": "Doctor", "Jr.": "Junior", "Sr.": "Senior",
    "Prof.": "Professor", "vs.": "versus", "etc.": "etcetera", "St.": "Saint", "Mt.": "Mount",
    "No.": "Number", "approx.": "approximately", "a.m.": "AM", "p.m.": "PM",
}
# v3 (user feedback on v2: "not human any more, too fast in places, sentences just strung together"):
# short chunks of one or two sentences keep natural phrasing; pauses are only trimmed when they are
# really long, never squeezed to a minimum.
MAX_CHUNK_CHARS = 110      # about two short sentences per model call (Kokoro limit: 510 tokens)
STOP_PUNCT, PAUSE_PUNCT = ".!?…", ",;:—–"


def spoken_text(text: str) -> str:
    """Replace written abbreviations by their spoken form (keeps the number of words where possible)."""
    out = []
    for w in text.split():
        core = w.rstrip("\"')")
        tail = w[len(core):]
        out.append(ABBREVIATIONS.get(core, core) + tail)
    return " ".join(out)


def split_sentences(text: str) -> list[str]:
    """Sentence split that does not cut after abbreviations such as 'Mr.'."""
    parts = [s for s in _SENT_SPLIT.split(text.strip()) if s.strip()]
    out: list[str] = []
    for s in parts:
        if out and out[-1].split()[-1] in ABBREVIATIONS:
            out[-1] = out[-1] + " " + s
        else:
            out.append(s)
    return out


MAX_CHUNK_SENTENCES = 2


def chunk_sentences(sentences: list[str], max_chars: int = MAX_CHUNK_CHARS,
                    max_sentences: int = MAX_CHUNK_SENTENCES) -> list[str]:
    """Group consecutive sentences (at most `max_sentences`) into chunks the model reads in one go."""
    chunks: list[str] = []
    count = 0
    split: list[str] = []
    for s in sentences:          # a sentence longer than the model limit is split at commas
        if len(s) <= max_chars:
            split.append(s)
            continue
        cur = ""
        for part in re.split(r"(?<=,)\s+", s):
            if cur and len(cur) + 1 + len(part) > max_chars:
                split.append(cur)
                cur = part
            else:
                cur = f"{cur} {part}".strip()
        if cur:
            split.append(cur)
    for s in split:
        if chunks and count < max_sentences and len(chunks[-1]) + 1 + len(s) <= max_chars:
            chunks[-1] += " " + s
            count += 1
        else:
            chunks.append(s)
            count = 1
    return chunks


def pause_cuts(ph: str, cum: np.ndarray, stop_max: float, comma_max: float, ellipsis: float | None = None
               ) -> list[tuple[float, float]]:
    """Time intervals (s) to remove so that no punctuation pause inside a chunk is longer than allowed.
    Phoneme j spans cum[j+1]..cum[j+2] (index 0 of the duration vector is the leading pad)."""
    cuts = []
    for j, c in enumerate(ph[:-1]):          # the final punctuation is handled by the end trim
        lim = stop_max if c in STOP_PUNCT else comma_max if c in PAUSE_PUNCT else None
        if ellipsis and c == "…":
            lim = ellipsis
        if lim is None or j + 2 >= len(cum):
            continue
        a, b = float(cum[j + 1]), float(cum[j + 2])
        if b - a > lim:
            mid = (a + b) / 2
            cuts.append((mid - (b - a - lim) / 2, mid + (b - a - lim) / 2))
    return cuts


def _shift(t: float, cuts: list[tuple[float, float]], inserts: list[tuple[float, float]] = ()) -> float:
    """Map a time in the uncut audio to the time after the cuts were removed and the silences in
    `inserts` ((time in the uncut audio, seconds)) were added."""
    d = 0.0
    for a, b in cuts:
        if t >= b:
            d += b - a
        elif t > a:
            d += t - a
    for ti, dur in inserts:
        if t > ti:
            d -= dur
    return t - d


ELLIPSIS = "…"


def pause_inserts(ph: str, cum: np.ndarray, stop_min: float, ellipsis_pause: float | None
                  ) -> list[tuple[float, float]]:
    """Continuous mode (VOICE_PROFILE.md): inside one model call Kokoro sometimes runs two sentences
    together (< 0.15 s, user feedback "aneinandergereiht").  Every sentence end inside a chunk gets at
    least `stop_min` seconds of pause, an ellipsis ("Not from the night...") exactly `ellipsis_pause`.
    Returns silences to add: (time in the uncut audio, seconds)."""
    out = []
    for j, c in enumerate(ph[:-1]):
        if c not in STOP_PUNCT or j + 2 >= len(cum):
            continue
        a, b = float(cum[j + 1]), float(cum[j + 2])
        want = ellipsis_pause if (c == ELLIPSIS and ellipsis_pause) else stop_min
        if want and b - a < want:
            out.append(((a + b) / 2, want - (b - a)))
    return out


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

    def synthesize(self, text: str, sentence_pause: float = 0.1, comma_pause: float = 0.0,
                   stop_pause_max: float = 0.32, comma_pause_max: float = 0.15,
                   max_chunk_chars: int = MAX_CHUNK_CHARS, segments: list[str] | None = None,
                   beat_pause: float | None = None, max_chunk_sentences: int = MAX_CHUNK_SENTENCES,
                   continuous: bool = False, stop_pause_min: float = 0.0,
                   ellipsis_pause: float | None = None, markup: str | None = None):
        """Return (audio float32 @24k, [Word]) for the full text.

        Several sentences are read in one model call (fluent prosody); `sentence_pause` is only
        inserted between such chunks. Pauses on punctuation inside a chunk are capped at
        `stop_pause_max` (. ! ?) and `comma_pause_max` (, ; :). `segments` (the story beats) are
        never merged across their borders, so a chunk is always one thought of the script.
        Between two beats `beat_pause` (default: `sentence_pause`) is inserted instead, a slightly
        longer breath like a narrator's paragraph break.

        continuous=True (Classic Viral AI profile, VOICE_PROFILE.md): the whole script is read in as
        few model calls as the model allows (one consistent intonation instead of sentence-by-sentence
        takes), beats are NOT chunk borders, and sentence ends inside a call are shaped to
        [stop_pause_min, stop_pause_max]; an ellipsis gets `ellipsis_pause`.

        markup: the same text with misaki stress/pronunciation markup (`[word](-2)`,
        `[word](/phonemes/)`, see tts/emphasis.py).  It is what the model reads; `text` stays the
        display text the words are aligned to.  Requires continuous mode or no segments."""
        if continuous or markup:
            segments = None
        segs = segments if segments else [markup or text]
        if markup:       # chunk limits are meant for spoken characters, markup inflates the length
            max_chunk_chars = int(max_chunk_chars * len(markup) / max(1, len(text)))
        chunks: list[str] = []
        beat_end: list[bool] = []
        for sg in segs:
            cs = chunk_sentences(split_sentences(sg), max_chunk_chars, max_chunk_sentences)
            chunks += cs
            beat_end += [False] * (len(cs) - 1) + [True]
        if beat_pause is None:
            beat_pause = sentence_pause
        audio_parts: list[np.ndarray] = []
        words: list[Word] = []
        t0 = 0.0
        for si, chunk in enumerate(chunks):
            ph, spans = self._phonemize(spoken_text(chunk))
            wav, dur = self._infer(ph)
            total_units = dur.sum()
            spu = len(wav) / total_units if total_units else 600.0   # samples per duration unit
            # cumulative start of every phoneme char (index+1 because of the leading pad)
            cum = np.concatenate([[0.0], np.cumsum(dur)]) * spu / SR
            lead = cum[1]                     # leading pad duration
            n = len(ph)
            # trim: keep a tiny bit of the lead-in, drop the trailing pad
            cut_start = max(0.0, lead - 0.03)
            cut_end = min(len(wav) / SR, cum[n + 1] + 0.06) if n + 1 < len(cum) else len(wav) / SR
            # cap the silence carried by final punctuation so pacing stays snappy
            if n >= 1 and ph[-1] in STOP_PUNCT and n + 1 < len(cum):
                cut_end = min(cut_end, cum[n] + 0.12)
            # remove over-long punctuation pauses inside the chunk
            ell = ellipsis_pause if continuous else None
            cuts = [(a, b) for a, b in pause_cuts(ph, cum, stop_pause_max, comma_pause_max, ell)
                    if a >= cut_start and b <= cut_end]
            ins = [(ti, d) for ti, d in pause_inserts(ph, cum, stop_pause_min, ell)
                   if cut_start < ti < cut_end] if (stop_pause_min or ell) else []
            keep = np.ones(len(wav), bool)
            for a, b in cuts:
                keep[int(a * SR):int(b * SR)] = False
            keep[:int(cut_start * SR)] = False
            keep[int(cut_end * SR):] = False
            raw = wav.copy()
            if ins:           # add silence at the sentence ends (positions in the uncut audio)
                pieces, last = [], 0
                kparts = []
                for ti, d in sorted(ins):
                    k = int(ti * SR)
                    pieces.append(raw[last:k]); kparts.append(keep[last:k])
                    pieces.append(np.zeros(int(d * SR), np.float32)); kparts.append(np.ones(int(d * SR), bool))
                    last = k
                pieces.append(raw[last:]); kparts.append(keep[last:])
                raw, keep = np.concatenate(pieces), np.concatenate(kparts)
            seg = _level(raw[keep].copy())
            # trim the quiet lead-in / tail the model leaves around every chunk (measured: ~0.5 s of
            # sub -40 dB audio per join), so that `sentence_pause` really is the pause between chunks
            head, seg = edge_trim(seg)
            # tiny fades to avoid clicks at chunk joins (and at every cut)
            fl = min(len(seg) // 4, int(0.006 * SR))
            if fl > 0:
                seg[:fl] *= np.linspace(0, 1, fl)
                seg[-fl:] *= np.linspace(1, 0, fl)
            ins_s = sorted(ins)
            # inserted silences shift the cut intervals too: map cuts into the padded timeline
            def sh(t):
                return _shift(t, cuts, ins_s)
            base = sh(cut_start) + head
            for a, b, txt in spans:
                if not re.search(r"[A-Za-z0-9]", txt):
                    continue
                ws = sh(cum[a + 1]) - base + t0
                we = (sh(cum[b + 1]) - base + t0) if b + 1 < len(cum) else ws + 0.2
                ws = max(t0, ws)
                we = min(t0 + len(seg) / SR, we)
                words.append(Word(txt, round(float(ws), 4), round(float(max(we, ws + 0.05)), 4),
                                  ph[a:b]))
            audio_parts.append(seg)
            t0 += len(seg) / SR
            gap = beat_pause if beat_end[si] else sentence_pause
            if si < len(chunks) - 1 and gap > 0:
                audio_parts.append(np.zeros(int(gap * SR), np.float32))
                t0 += int(gap * SR) / SR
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


def edge_trim(seg: np.ndarray, thresh_db: float = -40.0, margin: float = 0.03,
              win: float = 0.01) -> tuple[float, np.ndarray]:
    """Cut leading/trailing audio quieter than `thresh_db` (10 ms RMS windows), keeping `margin`
    seconds so consonant onsets and decays stay intact. Returns (seconds removed at the start, seg)."""
    n = int(win * SR)
    if len(seg) < 4 * n:
        return 0.0, seg
    frames = len(seg) // n
    rms = np.sqrt(np.mean(seg[:frames * n].reshape(frames, n) ** 2, axis=1))
    loud = np.nonzero(rms > 10 ** (thresh_db / 20))[0]
    if not len(loud):
        return 0.0, seg
    m = int(margin * SR)
    a = max(0, loud[0] * n - m)
    b = min(len(seg), (loud[-1] + 1) * n + m)
    return a / SR, seg[a:b]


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
