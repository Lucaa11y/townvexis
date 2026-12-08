"""Forced alignment of the script to a take (tts/align.py): matching, numbers, interpolation, order."""
from inthistown.tts import align as A


def _run(monkeypatch, script, asr_words):
    import inthistown.qa_asr as Q
    monkeypatch.setattr(Q, "transcribe", lambda *a, **k: (" ".join(w for w, _, _ in asr_words), asr_words))
    return A.align(script, "unused.wav")


def test_numbers_and_missing_words(monkeypatch):
    script = "He unlocked a Lamborghini at level fifty and a mansion at level one hundred."
    asr = [("He", 0.0, 0.1), ("unlocked", 0.1, 0.4), ("a", 0.4, 0.45), ("Lamborghini", 0.45, 1.0),
           ("at", 1.0, 1.1), ("level", 1.1, 1.3), ("50", 1.3, 1.6), ("and", 1.6, 1.7),
           ("mansion", 1.8, 2.2), ("at", 2.2, 2.3), ("level", 2.3, 2.5), ("100.", 2.5, 3.0)]
    words, info = _run(monkeypatch, script, asr)
    assert [w.text for w in words] == script.split()
    t = {w.text.strip("."): w for w in words}
    assert abs(t["Lamborghini"].start - 0.45) < 1e-6
    assert abs(t["fifty"].start - 1.3) < 1e-6
    # "a" before mansion was not recognised: interpolated between "and" and "mansion"
    a2 = words[8]
    assert a2.text == "a" and 1.7 - 1e-6 <= a2.start <= 1.8 + 1e-6
    # "one hundred" -> one ASR token "100": split, both inside the token's time
    assert 2.5 - 1e-6 <= t["one"].start < t["hundred"].start <= 3.0
    starts = [w.start for w in words]
    assert starts == sorted(starts)
    assert info["match_share"] > 0.8
