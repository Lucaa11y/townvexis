"""Luca 2026-12-10: the voice of parents_spectate_v3 is the binding standard. Change only with his OK."""
from inthistown.config import load_config


def test_voice_standard_v3_locked():
    t = load_config()["tts"]
    assert t["voice"] == "am_michael:0.5+am_puck:0.5"
    assert t["profile"] == "rapid" and t["emphasis"] is True
    assert t["flow_punctuation"] is False
    assert t["pause_mode"] == "adaptive" and t["speech_wpm"] == 240
    assert t["pauses"] == {"comma": 0.10, "comma_transition": 0.15, "sentence": 0.17, "shift": 0.20, "reveal": 0.22}
