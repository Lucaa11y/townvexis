import pytest

from inthistown import db
from inthistown.story import director
from inthistown.story.generator import generate_story, story_from_script, _builtin_candidates
from inthistown.story.kits import KITS
from inthistown.story.scorer import score_story, similarity

PHASES = ["hook", "rule", "conflict", "twist", "ending"]


def test_every_kit_branch_is_valid_and_scores_well():
    import random
    cands = _builtin_candidates(None, None, [], random.Random(1))
    assert len(cands) >= 28
    for c in cands:
        assert c["beats"][0]["text"].startswith("In this town"), c["title"]
        phases = [b["phase"] for b in c["beats"]]
        # phases appear in order and all five are present
        assert [p for p in PHASES if p in phases] == PHASES, (c["title"], phases)
        assert phases == sorted(phases, key=PHASES.index)
        sc = score_story(c, [])
        assert sc["total"] >= 70, (c["title"], sc)
        assert sc["est_seconds"] <= 40, (c["title"], sc["est_seconds"])


def test_similarity_detects_reworded_copy():
    a = "In this town, everyone wakes up with money. I woke up with minus a million dollars and my mom cried."
    b = "In this town, everybody wakes up with money. I woke up with minus a million dollars, and my mom cried."
    c = "In this town, kids can freeze time for one hour. My sister froze the whole school."
    assert similarity(a, b) > 0.45
    assert similarity(a, c) < 0.2


def test_generate_never_repeats_used_story():
    s1 = generate_story(seed=3)
    db.mark_used(s1["id"])
    seen = {(s1.get("kit"), s1.get("branch"))}
    for seed in range(4, 9):
        s = generate_story(seed=seed)
        assert (s.get("kit"), s.get("branch")) not in seen
        db.mark_used(s["id"])
        seen.add((s.get("kit"), s.get("branch")))


def test_idea_matches_kit_keywords():
    s = generate_story(idea="lies counter above heads", seed=1, allow_reuse=True)
    assert "lie" in " ".join(b["text"] for b in s["beats"]).lower()


def test_script_and_director():
    txt = ("In this town, every dog can talk.\nMy dog Max only says one word: run.\n"
           "At school the teacher laughed at me.\nThen the police came to our house.\n"
           "Max was not warning me. He was warning them.")
    st = story_from_script(txt)
    assert len(st["beats"]) == 6        # one beat per sentence
    assert st["beats"][0]["phase"] == "hook" and st["beats"][-1]["phase"] in ("ending", "twist")
    locs = [b["loc"] for b in st["beats"]]
    assert "school" in locs or "classroom" in locs
    assert director.guess_location("the police station was empty") in ("police",)


def test_script_always_starts_with_in_this_town():
    st = story_from_script("Everyone has a dog that can talk. Mine only says one word.")
    assert st["beats"][0]["text"].startswith("In this town, everyone")


def test_director_phases_actor_and_location():
    st = story_from_script("In this town, every dog can talk.\nMy dog only says one word: run.\n"
                           "At school the teacher laughed at me.\nThen the police came to our house.\n"
                           "Nobody believed me.\nThe dog was warning them, not me.")
    ph = [b["phase"] for b in st["beats"]]
    assert ph[0] == "hook" and ph[1] == "rule" and ph[-2] == "twist" and ph[-1] == "ending"
    assert st["beats"][2]["act"].startswith("teacher:laugh")
    assert st["beats"][3]["loc"] != st["beats"][2]["loc"]
