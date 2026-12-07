import random

from inthistown.story import critic, ideas, generator as g
from inthistown.story.stories import STORIES


def _run(used):
    rng = random.Random(3)
    return ideas.ideate(STORIES, used, trends={"keywords": []}, develop=lambda st: g._develop(st, rng),
                        critic_fn=lambda d: (g._normalize_cast(d), critic.critique(d, used))[1])


def test_at_least_ten_ideas_and_boring_ones_rejected():
    rep = _run([])["report"]
    assert rep["ideas_considered"] >= 10
    assert all(set(i["scores"]) == set(ideas.CRITERIA) for i in rep["ideas"])
    rejected = [i for i in rep["ideas"] if i["rejected"]]
    assert rejected, "nothing was rejected"
    # the classic villain plots must not win over the absurd ideas
    assert rep["chosen"] not in {"noon_bell", "hand_in_hand", "four_oclock", "the_mark"}
    assert len(rep["top3"]) == 3


def test_used_story_is_not_repeated_and_preflight_answers_eleven_questions():
    first = _run([])
    chosen = first["report"]["chosen"]
    used = [{"kit": chosen, "text": first["chosen"]["beats"][0]["text"]}]
    second = _run(used)["report"]
    assert second["chosen"] != chosen
    assert next(i for i in second["ideas"] if i["id"] == chosen)["rejected"] == "already produced"
    assert len(second["preflight"]["answers"]) == 11 and second["preflight"]["passed"]


def test_published_rule_is_not_original():
    card = dict(id="x", rule="you shrink every time you lie", categories=[], mechanics=["shrink"], tags=[])
    assert ideas.score_idea(card, [], {"keywords": []})["scores"]["originality"] < 5


def test_vault_location_and_bank_mapping():
    from inthistown.story import director
    from inthistown.world.locations import LOCATIONS, get_location
    assert "vault" in LOCATIONS
    loc = get_location("bank")
    assert loc["name"] == "vault" and "gold" in loc["marks"]
    assert any(p.get("tag") == "vault_door" for p in loc["parts"])
    assert director.guess_location("he teleported into the bank vault") == "vault"


def test_sneeze_story_uses_vault_not_mansion():
    st = next(s for s in __import__("inthistown.story.stories", fromlist=["STORIES"]).STORIES
              if s["id"] == "sneeze_teleport")
    locs = {b.get("loc") for b in st["beats"] if b.get("loc")}
    assert "vault" in locs and "mansion" not in locs
