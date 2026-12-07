"""Story-Engine V4: anti-generic filter, exchangeability test, world simulation, V4 ranking."""
import json
from pathlib import Path

from inthistown.story import ideas
from inthistown.story.stories import STORIES

ROOT = Path(__file__).resolve().parents[1]


def _story(sid):
    return next(s for s in STORIES if s["id"] == sid)


def _card(st):
    return dict(id=st["id"], story=st["id"], rule=st.get("rule", ""), categories=st.get("categories", []),
                mechanics=st.get("mechanics", []), premise=st.get("logline", ""), tags=st.get("tags", []),
                pattern=st.get("pattern"))


def test_generic_heist_story_is_rejected():
    # the V3 sneeze video turned a strange rule into robber + vault + chase + police: V4 must refuse that
    st = _story("sneeze_teleport")
    sc = ideas.score_idea(_card(st), [], {"keywords": []}, st)
    assert {"robbery", "police/arrest", "standard chase"} <= set(sc["generic"])
    assert ideas.reject_reason(_card(st), sc, set()).startswith("Standardplot")


def test_exchangeability_test_measures_rule_dependence():
    st = _story("sneeze_teleport")
    assert ideas.swap_share(st, st["rule"]) < ideas.MIN_SWAP_SHARE
    door = json.loads((ROOT / "data" / "stories" / "door_loading.json").read_text(encoding="utf-8"))
    assert ideas.swap_share(door, door["rule"]) >= 0.7


def test_world_simulation_required_for_full_worldbuilding():
    door = json.loads((ROOT / "data" / "stories" / "door_loading.json").read_text(encoding="utf-8"))
    card = _card(door)
    full = ideas.score_idea(card, [], {"keywords": []}, door)
    assert full["world_effects"] >= ideas.MIN_WORLD_EFFECTS and full["scores"]["worldbuilding"] >= 8
    thin = dict(door, world=door["world"][:3])
    assert ideas.score_idea(card, [], {"keywords": []}, thin)["scores"]["worldbuilding"] <= 4


def test_user_rule_does_not_override_generic_filter():
    # the user may give the RULE; a standard plot built on it is still rejected
    st = _story("sneeze_teleport")
    res = ideas.ideate([st], [], idea="sneeze teleport", develop=lambda s: [], critic_fn=None)
    row = next(i for i in res["report"]["ideas"] if i["id"] == "sneeze_teleport")
    assert row["rejected"] and row["rejected"].startswith("Standardplot")


def test_patterns_cover_all_seven_and_pitches_name_one():
    assert set(ideas.PATTERNS) == set("ABCDEFG")
    v4 = [c for c in ideas.IDEA_CARDS if c.get("pattern")]
    assert len(v4) >= 10 and all(c["pattern"] in ideas.PATTERNS for c in v4)
    assert len({c["pattern"] for c in v4}) >= 5
