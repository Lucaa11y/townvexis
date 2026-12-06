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
        assert dur * 60 <= F <= cfg["video"]["max_seconds"] * 60   # voice fits, ending hold, never > 40 s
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
