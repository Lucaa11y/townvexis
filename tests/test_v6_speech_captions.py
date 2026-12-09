"""Speech & caption update V6: adaptive micro-pauses, single-word centred captions, format lengths,
town retention windows (synthetic audio / fake word times - no TTS model needed)."""
import numpy as np

from inthistown.config import load_config, set_format
from inthistown.tts import pauses as P
from inthistown.tts import rapid as R
from inthistown.tts.kokoro_engine import Word

SR = 24000


def _burst(d, f=150.0):
    t = np.arange(int(d * SR)) / SR
    return (0.3 * np.sin(2 * np.pi * f * t)).astype(np.float32)


def _z(d):
    return np.zeros(int(d * SR), np.float32)


def test_classify_boundaries():
    ws = "In this town, people can upgrade their parents, so kids earn points. This boy won. But then".split()
    c = P.classify(ws, reveal_before={13})
    assert c[2] == "comma"                     # "town," -> people
    assert c[7] == "comma_transition"          # "parents," -> so
    assert c[11] == "sentence"                 # "points." -> This
    assert c[12] == "reveal"                   # before word 13 ("won.") by beat flag
    assert c[14] == "shift"                    # "won." -> But
    assert c[0] is None and c[1] is None


def test_reveal_starts_from_beats():
    beats = [{"text": "So he pressed reset,"}, {"text": "and his dad turned into a baby.", "reveal": True}]
    assert P.reveal_starts(beats) == {4}


def test_shape_sets_whole_audible_pause():
    # word bursts with: 0.40 s (sentence, must shrink), 0.02 s (comma, must grow), 0.15 s (no punct,
    # untouched), 0.60 s (shift, shrink), 0.05 s (reveal, grow)
    gaps = [0.40, 0.02, 0.15, 0.60, 0.05]
    parts, words, t = [], [], 0.0
    texts = ["one.", "two,", "three", "four.", "five", "six."]
    for i, txt in enumerate(texts):
        d = 0.5
        parts.append(_burst(d, 140 + 10 * i))
        words.append(Word(txt, t, t + d))
        t += d
        if i < len(gaps):
            parts.append(_z(gaps[i]))
            t += gaps[i]
    a = np.concatenate(parts)
    classes = ["sentence", "comma", None, "shift", "reveal"]
    out, rep = P.shape(a, SR, words, classes)
    tg = {"sentence": 0.17, "comma": 0.10, "shift": 0.22, "reveal": 0.28}
    for e in rep.boundaries:
        if e["cls"]:
            assert abs(e["after_s"] - tg[e["cls"]]) <= 0.03, e
    # unpunctuated 0.15 s gap (> min_pause 0.12) shortened to the phrase gap
    inner = [e - s for s, e in R.inner_pauses(out, SR, 0.02)]
    assert max(inner) <= 0.30
    # speech is never removed
    assert abs((np.abs(out) > 0.1).sum() - (np.abs(a) > 0.1).sum()) < 0.01 * SR
    # remapped word starts sit on the bursts
    for w in words[1:]:
        i = int(rep.remap(w.start) * SR)
        assert np.abs(out[i + int(0.01 * SR):i + int(0.04 * SR)]).max() > 0.1
    s = rep.summary()
    assert s["punctuated"] == 4 and s["within_40ms"] == 4


def _fake_words(text, gap=0.0):
    out, t = [], 0.0
    for w in text.split():
        d = 0.08 + 0.035 * len(w)
        out.append({"text": w, "start": round(t, 4), "end": round(t + d, 4)})
        t += d + (0.5 if w.endswith(".") else gap)
    return out


def test_single_word_captions_one_at_a_time():
    from inthistown.compositor import build_single_words
    cfg = load_config()
    text = "In this town, people can upgrade their parents. A dad is upgraded to level 100."
    ws = _fake_words(text)
    ws[3]["start"] = ws[2]["start"] + 0.001          # two words in the same frame -> still both shown
    timing = [{"t0": 0, "t1": 9, "text": text, "hl": ["upgrade", "parents"]}]
    caps = build_single_words(ws, timing, cfg, 60, 600)
    assert len(caps) == len(ws)                       # no spoken word skipped
    for a, b in zip(caps, caps[1:]):
        assert a["f1"] <= b["f0"]                    # never two words at once
    for c in caps:
        assert c["f1"] - c["f0"] >= 1
        assert c["f0"] >= int(round(c["word"]["start"] * 60))     # never before it is spoken
        assert " " not in c["shown"]
    assert [c["shown"] for c in caps[:3]] == ["IN", "THIS", "TOWN"]
    assert next(c for c in caps if c["shown"] == "PARENTS")["key"]
    assert not next(c for c in caps if c["shown"] == "DAD")["key"]
    # after "parents." a pause follows: the word disappears after `hold`, the next appears when spoken
    k = next(i for i, c in enumerate(caps) if c["shown"] == "PARENTS")
    assert caps[k]["f1"] < caps[k + 1]["f0"]


def test_caption_is_centred_for_every_length():
    from inthistown.compositor import caption_pop, caption_text, place_caption, render_caption
    cfg = load_config()
    for w in ["a", "IN", "PARENTS", "STRICTNESS", "TWENTY-FOUR", "1,000,000", "EXTRAORDINARILY"]:
        img, centre, bbox, size = render_caption(w, False, cfg, 1080)
        assert bbox[2] - bbox[0] <= cfg["subtitles"]["max_width"] + 2
        for age in (0.0, 0.03, 0.07, 0.2):
            sim, x, y, (cx, cy) = place_caption(img, centre, caption_pop(age), 1080, 1920, cfg)
            # the visible text centre lands on (540, 960) within rounding
            assert abs(x + cx - 540) <= 1.0 and abs(y + cy - 960) <= 1.0
    sizes = {render_caption(w, False, cfg, 1080)[3] for w in ["IN", "THE", "PARENTS", "DAD"]}
    assert len(sizes) == 1                            # uniform size for normal words
    assert caption_text("parents,") == "PARENTS" and caption_text("dad's") == "DAD'S"
    assert caption_text("twenty-four") == "TWENTY-FOUR" and caption_text("“Hi!”") == "HI"


def test_format_lengths():
    try:
        set_format("town")
        v = load_config()["video"]
        assert v["max_seconds"] == 50.0 and v["target_min_seconds"] == 35.0 and v["target_max_seconds"] == 45.0
        set_format("world")
        assert load_config()["video"]["max_seconds"] == 60.0
    finally:
        set_format("town")


def test_town_retention_windows():
    from inthistown.story import world_engine as WE
    st = {"format": "town", "retention": [
        {"kind": "hook", "t": 1.0}, {"kind": "first_consequence", "t": 6.0}, {"kind": "development", "t": 12.0},
        {"kind": "big_moment", "t": 19.0}, {"kind": "escalation", "t": 26.0}, {"kind": "new_question", "t": 33.0},
        {"kind": "resolution", "t": 40.0}]}
    assert WE.retention_check(st, fmt="town")["ok"]
    st["retention"][3]["t"] = 27.0                    # the big surprise must land between 15 and 25 s
    assert not WE.retention_check(st, fmt="town")["ok"]


def test_ui_pushed_out_of_caption_band():
    from PIL import Image
    from inthistown import ui_game
    ov = {"type": "ui_tag", "t0": 0.0, "t1": 2.0, "text": "COOKING MAX", "f0": 0,
          "track": [(540.0, 960.0, 120.0, True)] * 200}
    ui_game.CAPTION_KEEPOUT = (850, 1070)
    try:
        boxes = ui_game.draw_ui(Image.new("RGBA", (1080, 1920)), [ov], 1.0)
    finally:
        ui_game.CAPTION_KEEPOUT = None
    assert boxes and all(b[3] <= 850 or b[1] >= 1070 for b in boxes)
