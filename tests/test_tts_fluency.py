"""Fluent narration: no sentence split after abbreviations, sentences read together, capped pauses.
Runs without the Kokoro model (the model call is replaced by a fake with known durations)."""
import numpy as np

from inthistown.tts import kokoro_engine as K


def test_no_split_after_abbreviations_and_spoken_form():
    s = K.split_sentences("Mr. Grimm gave me detention. Three days in a row. Dr. Patel laughed.")
    assert s == ["Mr. Grimm gave me detention.", "Three days in a row.", "Dr. Patel laughed."]
    assert K.spoken_text("Mr. Grimm, Mrs. Lee and Dr. Patel.") == "Mister Grimm, Missus Lee and Doctor Patel."
    # one spoken word per written word, so the subtitle words stay 1:1
    assert len(K.spoken_text("Mr. Grimm gave me detention.").split()) == 5


def test_sentences_are_grouped_into_short_natural_chunks():
    # v3: one or two short sentences per model call - fluent, but not one breathless block
    sents = ["In this town, every door has a loading screen."] + ["One percent per minute."] * 12
    chunks = K.chunk_sentences(sents)
    assert all(len(c) <= K.MAX_CHUNK_CHARS for c in chunks)
    assert 5 <= len(chunks) <= 9
    assert " ".join(chunks) == " ".join(sents)


def test_natural_pauses_are_kept_only_long_ones_trimmed():
    eng = _Fake()
    _, words = eng.synthesize("I waited. Then I ran.", 0.14)            # default caps (v3)
    gap = words[2].start - words[1].end
    assert 0.25 <= gap <= 0.32 + 0.06                                    # a real breath, not 0.6 s


class _Fake(K.KokoroTTS):
    """Kokoro stand-in: every phoneme lasts 0.05 s, '.' lasts 0.6 s and ',' 0.3 s (long model pauses)."""
    def __init__(self):
        self.calls = []

    def _phonemize(self, text):
        spans, pieces, pos = [], [], 0
        for w in text.split():
            core = w.rstrip(".,?!")
            for tok in [core] + ([w[len(core):]] if w[len(core):] else []):
                spans.append((pos, pos + len(tok), tok))
                pieces.append(tok)
                pos += len(tok)
            pieces.append(" ")
            pos += 1
        return "".join(pieces).rstrip(), spans

    def _infer(self, ph):
        self.calls.append(ph)
        d = np.array([0.05] + [0.6 if c == "." else 0.3 if c == "," else 0.05 for c in ph] + [0.05])
        n = int(d.sum() * K.SR)
        return (np.sin(np.arange(n) / 7.0) * 0.3).astype(np.float32), d / 0.05 * 1.0


def test_long_model_pauses_are_capped_and_words_stay_in_order():
    eng = _Fake()
    text = "Mr. Grimm gave me detention. Three days in a row. Then, I noticed something."
    audio, words = eng.synthesize(text, 0.1, stop_pause_max=0.16, comma_pause_max=0.07, max_chunk_chars=320)
    assert len(eng.calls) == 2                      # sentences read together (max two per call)
    assert [w.text for w in words][:2] == ["Mr.", "Grimm"]
    starts = [w.start for w in words]
    assert starts == sorted(starts)
    gaps = [b.start - a.end for a, b in zip(words, words[1:])]
    assert max(gaps) <= 0.30                        # capped inside chunks, one breath between chunks
    # uncapped this text would carry 2 x 0.6 s + 0.3 s of pauses; capped audio is clearly shorter
    raw = sum(0.6 if c == "." else 0.3 if c == "," else 0.05 for call in eng.calls for c in call)
    assert len(audio) / K.SR < raw - 0.9


def test_chunks_never_cross_beat_borders():
    eng = _Fake()
    beats = ["One click, and they're in.", "Our bathroom door takes forty minutes. Dad plans ahead."]
    eng.synthesize(" ".join(beats), 0.14, segments=beats)
    assert len(eng.calls) == 2 and eng.calls[0].startswith("One click")


def test_edge_trim_removes_quiet_edges_and_keeps_margin():
    import numpy as np
    from inthistown.tts.kokoro_engine import edge_trim, SR
    quiet = np.full(int(0.4 * SR), 0.001, np.float32)          # -60 dB "silence" the model leaves
    loud = (0.3 * np.sin(np.arange(int(0.5 * SR)) * 0.1)).astype(np.float32)
    head, seg = edge_trim(np.concatenate([quiet, loud, quiet]))
    assert abs(head - 0.37) < 0.02                              # 0.4 s quiet minus 30 ms margin
    assert abs(len(seg) / SR - 0.56) < 0.03                     # speech + 2 x 30 ms margin


def test_one_sentence_chunks_never_cross_beats():
    """With max_chunk_sentences=1 every sentence is its own chunk, and chunks stay inside their beat."""
    from inthistown.tts.kokoro_engine import chunk_sentences, split_sentences
    beats = ["Zero seconds. First in class.", "By Monday, the whole town jumped."]
    chunks = [chunk_sentences(split_sentences(b), 110, 1) for b in beats]
    assert chunks == [["Zero seconds.", "First in class."], ["By Monday, the whole town jumped."]]
