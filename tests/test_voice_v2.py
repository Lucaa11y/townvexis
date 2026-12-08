"""Voice Engine V2: pause tightening, tempo, measurement and the emphasis plan (synthetic audio)."""
import numpy as np

from inthistown.tts import emphasis as E
from inthistown.tts import rapid as R

SR = 24000


def _burst(d, f=140.0):
    t = np.arange(int(d * SR)) / SR
    return (0.3 * np.sin(2 * np.pi * f * t)).astype(np.float32)


def _z(d):
    return np.zeros(int(d * SR), np.float32)


def _take():
    return np.concatenate([_z(0.3), _burst(0.8), _z(0.45), _burst(0.6), _z(0.09), _burst(0.5),
                           _z(0.25), _burst(0.7, 180), _z(0.5)])


def test_tighten_shortens_long_pauses_only():
    a = R.trim_edges(_take(), SR)
    out, rep = R.tighten(a, SR, sentence_gap=0.11, phrase_gap=0.07)
    p = R.inner_pauses(out, SR, 0.02)
    assert rep.changed == 2                      # 0.45 and 0.25 s; the 0.09 s gap is untouched
    assert max(e - s for s, e in p) <= 0.13
    assert any(0.07 <= e - s <= 0.11 for s, e in p)       # short gap kept
    # no speech removed: loud samples are preserved
    assert abs((np.abs(out) > 0.1).sum() - (np.abs(a) > 0.1).sum()) < 0.01 * SR


def test_trim_edges_starts_at_zero():
    a = R.trim_edges(_take(), SR, tail=0.06)
    m = R.measure(a, SR, "one two three four")
    assert m["lead_silence"] <= 0.02 and m["tail_silence"] <= 0.08


def test_stretch_keeps_pitch():
    a = _burst(2.0, 150)
    b, method = R.stretch(a, SR, 1.2)
    assert method in ("rubberband", "atempo")
    assert abs(len(b) / SR - 2.0 / 1.2) < 0.05
    ts, f0 = R.f0_contour(b, SR)
    assert abs(np.nanmedian(f0) - 150) < 6


def test_rapid_chain_reaches_target_wpm():
    text = " ".join(["word"] * 10)
    out, info = R.rapid_chain(_take(), SR, text, target_wpm=210)
    m = R.measure(out, SR, text)
    assert m["pauses_over_02"] == 0
    assert info["tempo"] <= 1.25
    assert abs(m["wpm"] - 210) < 12 or info["tempo_clamped"]


def test_emphasis_plan():
    t = ("And they were running too, not from the night, but from the sun, because both civilizations "
         "had been racing around the same planet.")
    p = E.analyze(t, ["planet"])
    roles = {x.word: x for x in p.toks}
    assert roles["night"].contrast and roles["sun"].contrast
    assert roles["night"].focus and roles["sun"].focus
    assert roles["the"].role == "function" and roles["the"].stress == -2
    assert "same planet" in p.groups()
    mk = E.kokoro_markup(p)
    assert "[the](-2)" in mk and E.strip_markup(mk) == t


def test_flow_punctuation_keeps_only_last_period():
    s = "In this world, night is chasing us. Entire cities drive. Not from the night... but from the sun."
    f = E.flow_punctuation(s)
    assert f.count(".") == 1 and f.endswith("sun.")
    assert ", entire cities drive, not from the night" in f
