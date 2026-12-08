import numpy as np

from inthistown.plan.camera import CameraSolver
from inthistown.plan.nav import NavGrid, ray_hits_box
from inthistown.world.characters import CAST, resolve_cast, random_look
from inthistown.world.faces import EYES, MOUTHS, build_atlases, cell_offset
from inthistown.world.locations import LOCATIONS, get_location, place, obstacles

REQUIRED = ["city", "suburb", "school", "classroom", "bedroom", "living_room", "hospital", "supermarket", "prison",
            "police", "park", "playground", "office", "lab", "mansion", "poor_district", "hideout", "bunker"]


def test_all_required_locations_exist_and_have_marks():
    for n in REQUIRED:
        assert n in LOCATIONS, n
        L = get_location(n)
        for m in ("center", "left", "right"):
            assert m in L["marks"], (n, m)
        assert len(L["parts"]) > 5


def test_marks_are_walkable():
    for n in REQUIRED:
        L = place(get_location(n), 600.0)
        g = NavGrid(L)
        for m in ("center", "left", "right", "front"):
            if m not in L["marks"]:
                continue
            x, y = L["marks"][m][:2]
            fx, fy = g.nearest_free(x, y)
            assert abs(fx - x) + abs(fy - y) < 6, (n, m)


def test_pathfinding_avoids_obstacles():
    L = get_location("supermarket")
    g = NavGrid(L)
    a, b = L["marks"]["left"][:2], L["marks"]["right"][:2]
    p = g.path(tuple(g.nearest_free(*a)), tuple(g.nearest_free(*b)))
    assert p and len(p) >= 2
    boxes = obstacles(L)
    for (x0, y0), (x1, y1) in zip(p, p[1:]):
        for t in np.linspace(0, 1, 12):
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            for bx0, by0, bx1, by1, *_ in boxes:
                assert not (bx0 + 0.2 < x < bx1 - 0.2 and by0 + 0.2 < y < by1 - 0.2)


def test_ray_box():
    box = (0, 0, 0, 1, 1, 1)
    assert ray_hits_box((-1, 0.5, 0.5), (1, 0, 0), box, 5) is not None
    assert ray_hits_box((-1, 2.5, 0.5), (1, 0, 0), box, 5) is None


def test_camera_never_inside_objects_and_sees_subject():
    for n in REQUIRED:
        L = get_location(n)
        S = CameraSolver(L)
        x, y = L["marks"]["center"][:2]
        head = (x, y, 4.4)
        for kind in ("close", "medium", "wide", "low", "high"):
            p, tgt, lens, q = S.solve(kind, head, 0.0, [head], 1, ())
            assert not S.inside_object(p, pad=0.2), (n, kind, p)
            assert q > 0.3, (n, kind, q)


def test_character_consistency():
    a = resolve_cast([{"id": "me"}, {"id": "extra_1", "role": "police"}], 42)
    b = resolve_cast([{"id": "me"}, {"id": "extra_1", "role": "police"}], 42)
    assert a == b
    assert a[0]["look"]["hair"] == CAST["me"]["hair"]
    looks = {str(random_look(s)) for s in range(40)}
    assert len(looks) > 35


def test_face_atlas(tmp_path):
    build_atlases("classic", tmp_path)
    assert (tmp_path / "face_classic_v5_eyes.png").exists()
    assert len(EYES) <= 16 and len(MOUTHS) <= 16
    assert cell_offset(0) == (0.0, 0.75) and cell_offset(5) == (0.25, 0.5)
