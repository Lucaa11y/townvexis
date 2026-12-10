from inthistown.tts import emphasis as E


def test_first_person_i_keeps_its_stress():
    """'I' is one bare vowel: fully unstressed, Kokoro swallowed it (parents_spectate_v1)."""
    m = E.kokoro_markup(E.analyze("But one night, I decided to start. I'm done, I said."))
    assert "[I](-2)" not in m and "[I'm](-2)" not in m
    assert "[But](-2)" in m
