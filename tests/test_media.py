"""Audio / subtitle / QA / pipeline-unit tests (real TTS model, real FFmpeg)."""
import json
import subprocess

import numpy as np
import pytest
import soundfile as sf
from PIL import Image

from inthistown.config import load_config, path
from inthistown.ffmpeg import ffmpeg_exe

MODEL = path("models/kokoro/model.onnx")


@pytest.fixture(scope="module")
def tts():
    if not MODEL.exists():
        pytest.skip("Kokoro model not downloaded (python -m inthistown setup)")
    from inthistown.tts.kokoro_engine import get_engine
    return get_engine(load_config())


def test_tts_word_timestamps(tts):
    text = "In this town, everyone has a price tag. Mine said zero dollars."
    audio, words = tts.synthesize(text, 0.1)
    assert [w.text for w in words] == text.split()
    dur = len(audio) / 24000
    assert 2.0 < dur < 8.0
    for a, b in zip(words, words[1:]):
        assert a.start < a.end <= b.start + 1e-6
    assert words[-1].end <= dur + 0.05


def test_tts_intelligible_via_asr(tts, tmp_path):
    from inthistown.qa_asr import transcribe, wer
    from inthistown.tts.kokoro_engine import write_wav
    text = "In this town, nobody is allowed to be sad. My brother cried once."
    audio, _ = tts.synthesize(text, 0.1)
    write_wav(tmp_path / "v.wav", audio)
    hyp = transcribe(tmp_path / "v.wav")
    assert wer(text, hyp) < 0.2, hyp


def test_wer_normalisation():
    from inthistown.qa_asr import wer
    assert wer("I had $5 and 3 cats.", "i had five dollars and three cats") < 0.2
    assert wer("hello there", "goodbye") == 1.0


def test_mixer_loudness_and_no_clipping(tmp_path):
    from inthistown.audio.mixer import mix
    sr = 24000
    t = np.arange(int(sr * 6)) / sr
    voice = (0.3 * np.sin(2 * np.pi * 180 * t) * (np.sin(2 * np.pi * 2 * t) > 0)).astype(np.float32)
    sf.write(tmp_path / "v.wav", voice, sr)
    stats = mix(tmp_path / "v.wav", 6.0, [{"t": 1.0, "name": "boom"}, {"t": 1.1, "name": "boom"}],
                tmp_path / "m.wav")
    assert [e["name"] for e in stats["sfx"]] == ["boom"]    # duplicate within 0.35 s removed
    assert stats["music_present"]                             # the user's track, no generated fallback
    assert 15.0 <= stats["voice_music_ratio_db"] <= 22.0      # measured on the stems while speaking
    out = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", str(tmp_path / "m.wav"), "-af",
                          "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    summ = out[out.rfind("Summary"):]
    I = float(summ.split("I:")[1].split("LUFS")[0])
    peak = float(summ.split("Peak:")[1].split("dBFS")[0])
    assert abs(I - load_config()["audio"]["target_lufs"]) < 1.5
    assert peak <= -1.0


def _words(texts, t=0.0, d=0.3):
    out = []
    for w in texts.split():
        out.append({"text": w, "start": t, "end": t + d})
        t += d + 0.05
    return out


def test_subtitle_chunks_and_highlight():
    from inthistown.compositor import build_chunks, word_color, render_chunk
    cfg = load_config()
    ws = _words("In this town, everyone gets $1,000,000 on their birthday. I got -5.")
    timing = [{"t0": 0, "t1": ws[-1]["end"], "hl": ["$1,000,000", "-5"]}]
    ch = build_chunks(timing, [ws], cfg)
    assert sum(len(c["words"]) for c in ch) == len(ws)
    for c in ch:
        assert len(c["words"]) <= cfg["subtitles"]["max_words"]
    for a, b in zip(ch, ch[1:]):
        assert a["t1"] <= b["t0"] + 1e-6                 # never two subtitles at once
    assert word_color("town,", ch[0]["hl"], cfg["subtitles"]["highlight_colors"]) == (255, 255, 255, 255)
    assert word_color("-5.", ch[-1]["hl"], cfg["subtitles"]["highlight_colors"]) != (255, 255, 255, 255)
    im = render_chunk(ch[0], cfg, 1080)
    assert im.width <= 1080 - 2 * cfg["subtitles"]["safe_margin_x"] + 60


def test_frame_checks_detect_bad_frames(tmp_path):
    from inthistown.qa import frame_checks
    rng = np.random.default_rng(0)
    for f in range(12):
        if f < 6:
            a = (rng.random((160, 90, 3)) * 255).astype(np.uint8)     # textured = good
        else:
            a = np.full((160, 90, 3), 128, np.uint8)                  # flat grey = camera in a wall
        Image.fromarray(a).save(tmp_path / f"{f:05d}.jpg")
    shots = [{"f0": 0, "f1": 6}, {"f0": 6, "f1": 12}]
    r = frame_checks(tmp_path, shots, step=1)
    assert r["bad_shots"] == [1]


def test_metadata_policy():
    from inthistown.metadata import build
    st = {"title": "I Was Born Common", "theme": "social ranks", "score": {"total": 90, "hook": 95},
          "beats": [{"text": "In this town, everyone is born with a rarity."}, {"text": "Mine was common."}]}
    m = build(st)
    assert m["publish"] == "manual only"
    assert "#shorts" in m["hashtags"] and len(m["title"]) <= 100
    assert any("synthetic" in n for n in m["policy_notes"])


def test_web_api_basics():
    from fastapi.testclient import TestClient
    from inthistown.web.app import app
    c = TestClient(app)
    assert c.get("/").status_code == 200
    s = c.get("/api/status").json()
    assert s["video"]["fps"] == 30          # Luca 2026-12-10: native 30 FPS
    st = c.post("/api/story/preview", json={"theme": "money"}).json()
    assert st["beats"][0]["text"].startswith("In this town")
    lib = c.get("/api/library").json()
    assert len(lib["locations"]) >= 18 and len(lib["characters"]) >= 10
    assert c.get("/api/productions/../../etc/file").status_code in (400, 404)


def test_music_loop_instrumental_and_seamless():
    """V3: only the first 10 s of the user's track are used, as a loop with clean seams (4 repeats
    measured), and the loop never contains sung words."""
    import json
    from inthistown.audio import music_loop
    from inthistown.audio.mixer import music_file
    mf, ok = music_file()
    if not ok:
        import pytest
        pytest.skip("no music file")
    intro, body, meta = music_loop.ensure(mf, 10.0)
    assert meta["loop_end_s"] <= 10.0 and meta["loop_start_s"] >= 0.0
    assert meta["first_vocal_s"] is None or meta["first_vocal_s"] >= meta["loop_end_s"]
    assert meta["seam_test"]["passed"] and meta["seam_test"]["repeats"] >= 4
    import soundfile as sf
    import numpy as np
    b, sr = sf.read(str(body), always_2d=True)
    assert abs(len(b) / sr - meta["loop_len_s"]) < 0.01
    tr = music_loop.loop_track(sf.read(str(intro), always_2d=True)[0], b, int(40 * sr))
    assert len(tr) == int(40 * sr) and np.abs(tr).max() < 1.0


def test_music_loop_fallback_only_uses_loops_cut_from_the_same_track(tmp_path):
    """Without the (gitignored) track, only loop files cut from exactly that file are used; never a substitute."""
    import json
    import numpy as np
    import soundfile as sf
    import pytest
    from inthistown.audio import music_loop
    src = tmp_path / "background.mp3"
    assert music_loop.cached_loop_meta(src) is None
    with pytest.raises(FileNotFoundError):
        music_loop.ensure(src, 10.0)
    for name in ("background_intro.wav", "background_loop.wav"):
        sf.write(str(tmp_path / name), np.zeros(4800, np.float32), 48000)
    meta = {"source": "other.mp3", "window_s": [0.0, 10.0]}
    (tmp_path / "background_loop.json").write_text(json.dumps(meta))
    assert music_loop.cached_loop_meta(src) is None          # cut from a different track
    meta["source"] = "background.mp3"
    (tmp_path / "background_loop.json").write_text(json.dumps(meta))
    assert music_loop.cached_loop_meta(src, 12.0) is None    # different window
    intro, body, m = music_loop.ensure(src, 10.0)
    assert m["from_cached_loop"] and intro.name == "background_intro.wav" and body.name == "background_loop.wav"
