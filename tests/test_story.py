import pytest

from inthistown import db
from inthistown.story import director
from inthistown.story.generator import generate_story, story_from_script, _builtin_candidates
from inthistown.story.kits import KITS
from inthistown.story.stories import STORIES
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
    # V4: only stories that pass the anti-generic filter and the exchangeability test are produced.
    # When they are used up, generation stops and asks for new /town stories instead of falling back
    # to an old standard plot.
    from inthistown.story import ideas
    from inthistown.story.generator import StoryError
    seen = set()
    for seed in range(3, 9):
        try:
            s = generate_story(seed=seed)
        except StoryError as e:
            assert "/town" in str(e)
            break
        assert (s.get("kit"), s.get("branch")) not in seen
        assert ideas.v4_story_ok(next(x for x in STORIES if x["id"] == s.get("kit")))
        db.mark_used(s["id"])
        seen.add((s.get("kit"), s.get("branch")))
    assert seen, "no V4 story could be generated"


def test_idea_matches_kit_keywords():
    s = generate_story(idea="a hug that takes your health", seed=1, allow_reuse=True)
    assert "hug" in " ".join(b["text"] for b in s["beats"]).lower()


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


def test_every_authored_story_passes_the_critic():
    """Each story (in its best variant) answers all 6 beat questions and reaches every criterion minimum."""
    from inthistown.story.stories import STORIES
    from inthistown.story import critic
    from inthistown.story.generator import build_from_story, _normalize_cast
    for st in STORIES:
        best = None
        for hi in range(len(st["hooks"])):
            d = build_from_story(st, hi, True, 1)
            _normalize_cast(d)
            r = critic.critique(d, [])
            best = r if best is None or r["total"] > best["total"] else best
        assert best["passed"], (st["id"], best["failed_criteria"], best["issues"])
        assert best["est_seconds"] <= 38.0


def test_critic_catches_broken_story():
    """Missing causes, an unplanted payoff, a purposeless character and an unknown action are found."""
    from inthistown.story import critic
    story = {"title": "x", "cast": [{"id": "me"}, {"id": "doctor"}], "beats": [
        {"text": "In this town, cats can talk.", "phase": "hook", "loc": "city", "act": "me:surprised"},
        {"text": "Then a spaceship landed and I won the lottery.", "phase": "conflict", "act": "me:fly"},
        {"text": "It was my cat all along.", "phase": "twist", "act": "me:shocked", "pay": "cat_secret"},
        {"text": "The end.", "phase": "ending", "act": "me:happy", "cast": ["me", "doctor@nowhere"]},
    ]}
    r = critic.critique(story, [])
    assert not r["passed"]
    assert any("never set up" in i for i in r["issues"])
    assert any("no purpose" in i for i in r["issues"])
    bad = {row["i"]: row for row in r["beats"]}
    assert not bad[1]["answers"]["why"] and not bad[1]["answers"]["animatable"]
    assert not bad[3]["answers"]["animatable"]


def test_revision_drops_optional_beats_when_too_long():
    import copy
    from inthistown.story import critic
    from inthistown.story.stories import STORIES
    from inthistown.story.generator import build_from_story, _normalize_cast
    st = copy.deepcopy(next(s for s in STORIES if s["id"] == "health_hug"))
    d = build_from_story(st, 0, True, 1)
    _normalize_cast(d)
    filler = dict(d["beats"][-3], text="I kept running and running down the very long hallway again.", opt=True,
                  plant=None, pay=None)
    d["beats"][5:5] = [dict(filler) for _ in range(4)]
    r0 = critic.critique(d, [])
    assert r0["est_seconds"] > critic.TARGET[1]
    out, changes, r1 = critic.revise(d, r0, [])
    assert r1["est_seconds"] <= critic.TARGET[1] and changes


def test_draft_selection_records_drafts_and_revisions():
    import random
    from inthistown.story.generator import _story_drafts, select_and_revise
    drafts = _story_drafts(None, None, [], random.Random(3))
    assert len(drafts) >= 4          # V4: only rule-driven stories (no standard plots) are drafted
    best = select_and_revise(drafts, [])
    assert best["critique"]["passed"] and best["drafts"] and "revision" in best
