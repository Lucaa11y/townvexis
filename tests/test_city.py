"""Dense-city rule (STYLE_GUIDE "Dichte Stadt"): every outdoor town scene is densely built."""
from inthistown.world import citygen as C
from inthistown.world import locations as L
from inthistown.world import sets_v5 as S


def test_v5_town_is_dense():
    T = S.town()
    # the hook area (plaza + main road) and the whole street core seen in high shots
    for reg in ((-140, -40, -10, 90), (-200, -60, 300, 130)):
        assert C.density(T["parts"], reg) >= 0.15          # regions include three streets and the plaza
        assert C.largest_gap(T["parts"], reg) <= 30


def test_old_outdoor_locations_are_surrounded_by_city():
    for name, max_gap in (("city", 30), ("suburb", 30), ("poor_district", 30), ("park", 40), ("playground", 40)):
        loc = L.get_location(name, 1)
        cx0, cy0, cx1, cy1 = loc["cam"][:4]
        reg = (cx0 - 40, cy0 - 10, cx1 + 40, cy1 + 80)
        assert C.density(loc["parts"], reg) >= 0.2, name
        assert C.largest_gap(loc["parts"], reg) <= max_gap, name


def test_cityplan_never_builds_in_clear_zones():
    plan = C.CityPlan(4)
    plan.keep_clear(-20, -20, 20, 20)
    plan.fill(-100, -100, 100, 100)
    clear = [p for p in plan.parts if p.get("tag") in C.BUILDING_TAGS and abs(p["p"][0]) < 19 and abs(p["p"][1]) < 19]
    assert not clear
    assert C.density(plan.parts, (-100, -100, 100, 100)) > 0.3
