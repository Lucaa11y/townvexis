import numpy as np

from inthistown.config import load_config, path
from inthistown.plan.camera import CameraSolver
from inthistown.plan.planner import Planner
from inthistown.story.generator import build_from_kit, _normalize_cast
from inthistown.story.kits import KITS
from inthistown.world.faces import build_atlases, STYLES


def _fake_words(story, wps=3.0):
    t, out = 0.2, []
    for b in story["beats"]:
        for w in b["text"].split():
            d = max(0.15, len(w) / 14)
            out.append({"text": w, "start": t, "end": t + d, "phonemes": "a" * len(w)})
            t += d + 0.04
        t += 0.15
    return out, t + 0.3


def test_plan_three_different_kits(tmp_path):
    cfg = load_config()
    fdir = path("cache/faces")
    for s in STYLES:
        build_atlases(s, fdir)
    for kit in KITS[:3]:
        st = build_from_kit(kit, 0, kit["branches"][0], 5)
        _normalize_cast(st)
        words, dur = _fake_words(st)
        res = Planner(st, words, dur, cfg, fdir, seed=5).plan()
        F = res["frames"]
        fps = cfg["video"]["fps"]
        assert dur * fps <= F <= cfg["video"]["max_seconds"] * fps   # voice fits, ending hold, never > max
        anim = res["anim"]
        assert anim["camera"].shape == (F, 8) and anim["chars"].shape[1] == F
        assert not any("floating" in i for i in res["issues"]), res["issues"]
        # shots tile the timeline without gaps and every camera is outside geometry
        shots = res["shots"]
        assert shots[0]["f0"] == 0 and shots[-1]["f1"] == F
        for a, b in zip(shots, shots[1:]):
            assert a["f1"] == b["f0"]
        locs = {L["name"] if "name" in L else i: L for i, L in enumerate(res["scene"]["locations"])}
        solvers = [CameraSolver(L) for L in res["scene"]["locations"]]
        for f in range(0, F, 15):
            li = int(anim["loc_index"][f])
            assert not solvers[li].inside_object(anim["camera"][f, :3], pad=0.05), (kit["id"], f)
        assert np.mean([s["subject_visible"] for s in shots]) > 0.8


def test_camera_override_changes_only_that_shot():
    cfg = load_config()
    kit = KITS[0]
    st = build_from_kit(kit, 0, kit["branches"][0], 9)
    _normalize_cast(st)
    words, dur = _fake_words(st)
    fdir = path("cache/faces")
    a = Planner(st, words, dur, cfg, fdir, seed=9).plan()
    b = Planner(st, words, dur, cfg, fdir, seed=9, cam_overrides={2: {"kind": "wide", "side": -1}}).plan()
    assert b["shots"][2]["kind"] == "wide"
    s0 = a["shots"][0]
    assert np.allclose(a["anim"]["camera"][s0["f0"]:s0["f1"]], b["anim"]["camera"][s0["f0"]:s0["f1"]])


def test_countdown_follows_story_clock():
    from inthistown.plan.planner import countdown_value
    ov = {"t0": 2.0, "keys": [(2.0, 10), (8.0, 3), (12.0, 0)]}
    assert countdown_value(ov, 2.0) == 10
    assert abs(countdown_value(ov, 8.0) - 3) < 1e-6
    assert countdown_value(ov, 12.5) == 0
    assert countdown_value({"t0": 0.0, "seconds": 5}, 2.0) == 3


def test_new_actions_are_known_and_posed():
    from inthistown.plan import anim as A
    for k in ("chase", "grab", "shove", "pull", "reach", "hide", "bang", "collapse", "freeze", "stagger"):
        assert k in A.KNOWN_ACTIONS
    for k in ("grab", "shove", "reach", "hide", "bang", "collapse", "freeze", "stagger"):
        assert A.gesture_pose(k, 0.4, 1.0), k


def test_all_authored_stories_plan_clean():
    """Every new story: no collisions / floating / path failures, cuts and rhythm within the targets,
    footsteps and impacts emitted from the actual animation."""
    from inthistown.story.stories import STORIES
    from inthistown.story.generator import build_from_story
    cfg = load_config()
    fdir = path("cache/faces")
    for st in STORIES:
        d = build_from_story(st, 0, True, 7)
        _normalize_cast(d)
        words, dur = _fake_words(d)
        res = Planner(d, words, dur, cfg, fdir, seed=7).plan()
        assert not res["issues"], (st["id"], res["issues"])
        dyn = res["dynamics"]
        assert dyn["max_gap_small_s"] <= 1.5 and dyn["max_gap_notable_s"] <= 3.0, (st["id"], dyn)
        names = [e["name"] for e in res["sfx"]]
        # physical action: running steps, or (V3) a body morph / teleport / impact synced from the animation
        assert any(n.startswith("step_run") or n in ("grow", "shrink", "teleport", "impact", "magic") for n in names), st["id"]
        assert any(n.startswith("amb_") for n in names), st["id"]
        assert "riser" in names, st["id"]


def test_scene_switch_is_frame_exact():
    """On the first frame of a new location every character of that scene already stands there
    (regression: characters appeared one frame late and the camera aimed at the old position)."""
    from inthistown.story.stories import STORIES
    from inthistown.story.generator import build_from_story
    cfg = load_config()
    fdir = path("cache/faces")
    for st in STORIES:
        d = build_from_story(st, 0, True, 7)
        _normalize_cast(d)
        words, dur = _fake_words(d)
        res = Planner(d, words, dur, cfg, fdir, seed=7).plan()
        li, ch = res["anim"]["loc_index"], res["anim"]["chars"]
        for f in np.nonzero(np.diff(li))[0] + 1:
            later = min(len(li) - 1, f + 4)
            for i in range(ch.shape[0]):
                if ch[i, later, 2] > -100:
                    assert ch[i, f, 2] > -100 and abs(ch[i, f, 0] - ch[i, later, 0]) < 3.0, (st["id"], f, i)


def test_v3_stories_no_empty_shot_and_highlight_rhythm():
    """V3: no shot without a visible subject (regression: teleport(away) emptied the shot), a big
    highlight at least every 6 s and something happening in the first second."""
    from inthistown.story.stories import STORIES
    from inthistown.story.generator import build_from_story
    cfg = load_config()
    fdir = path("cache/faces")
    bad = []
    for st in STORIES:
        if "pitch" not in st:
            continue
        d = build_from_story(st, 0, True, 7)
        _normalize_cast(d)
        words, dur = _fake_words(d)
        res = Planner(d, words, dur, cfg, fdir, seed=7).plan()
        empty = [i for i, s in enumerate(res["shots"]) if not s.get("subject")]
        dyn = res["dynamics"]
        if empty or dyn["max_gap_highlight_s"] > 6.0 or dyn["first_second_events"] < 1:
            bad.append((st["id"], empty, dyn["max_gap_highlight_s"], dyn["first_second_events"]))
    assert not bad, bad


def test_chase_fills_the_sentence():
    """Regression (V3 test video): "He ran. I chased him around the gold." - the flight ended after
    1.2 s at a wall and both stood still for the rest of the sentence. Runner and chaser must move
    for most of the beat, at a plausible speed, without touching."""
    from inthistown.story.stories import STORIES
    from inthistown.story.generator import build_from_story
    from inthistown.plan import anim as A
    cfg = load_config()
    st = next(s for s in STORIES if s["id"] == "sneeze_teleport")
    d = build_from_story(st, 0, True, 7)
    _normalize_cast(d)
    words, dur = _fake_words(d)
    P = Planner(d, words, dur, cfg, path("cache/faces"), seed=7)
    res = P.plan()
    assert not res["issues"], res["issues"]
    bi = next(i for i, b in enumerate(d["beats"]) if "chased" in b["text"])
    t0, t1 = res["timing"][bi]["t0"], res["timing"][bi]["t1"]
    ids = [c["id"] for c in d["cast"]]
    ch = res["anim"]["chars"]
    fps = cfg["video"]["fps"]
    f0, f1 = int(t0 * fps), int((t1 - 0.4) * fps)
    speed = {}
    for who in ("me", "robber"):
        i = ids.index(who)
        speed[who] = np.hypot(np.diff(ch[i, f0:f1, 0]), np.diff(ch[i, f0:f1, 1])) * fps
        assert speed[who].max() <= A.RUN_SPEED * 1.6, (who, float(speed[who].max()))   # no teleport-sprint
    # the chaser really runs (not a stroll), and no half second of the sentence is without movement
    assert speed["me"].max() >= 0.6 * A.RUN_SPEED, float(speed["me"].max())
    anyone = (speed["me"] > 2.0) | (speed["robber"] > 2.0)
    win = int(0.5 * fps)
    still = [k for k in range(0, len(anyone) - win) if not anyone[k:k + win].any()]
    assert not still, f"nobody moves for 0.5 s at beat frame {still[0]}"
