"""Direction script: "In this world, the ocean is above the sky." (WorldVexis V5).

World mechanics (fixed before rendering):
* The ocean's underside hangs at SURF (150 studs) over every city.  Whales, sharks and fish swim in
  it; their bellies hang below the surface, so the city sees them.  Saltwater drips fall from the
  cloud deck; every roof has a funnel.  Sky boats rise from tower docks and drop their nets UP.
* The crack rips across the whole sky (+x); waterfalls grow down from the surface, the flood plane
  rises; cars, houses and bridges become rafts that float on the flood (z = flood level + bob).
* The whales come DOWN the waterfalls, gently, and carry people along the flooded avenue.
* Months later (floating_world set): floating islands, whale buses, shark couriers, kids swimming,
  an empty golden sky.
Composition rule (single-word captions at the frame centre): faces sit in the upper or lower third,
never in the centre band; wide shots put the horizon / action above or below the band.
"""
from __future__ import annotations

import math

import numpy as np

from ...world import ocean_sets as OS
from ...world.characters import random_look
from ..actor import yaw_to
from ..core import ease

SURF = OS.SURF
FX = OS.FLOAT_X
GOLD = [255, 210, 63]
CYAN = [76, 201, 240]
RED = [255, 70, 90]
MINT = [80, 255, 180]


# ------------------------------------------------------------------ reusable helpers (ocean / sea films)
def swim(D, oid, t0, t1, p0, p1, e="linear", beat=1.3, amp=14.0, bob=1.2):
    """Creature swims from p0 to p1 (heading follows the line), tail beats, body bobs."""
    st = D.objects[oid]
    p0, p1 = np.array(p0, float), np.array(p1, float)
    d = p1 - p0
    yaw = math.degrees(math.atan2(d[1], d[0]))
    pitch = -math.degrees(math.atan2(d[2], max(1e-6, math.hypot(d[0], d[1]))))

    def fn(t):
        u = (t - t0) / max(1e-6, t1 - t0)
        k = ease(e, u) if e != "linear" else u
        p = p0 + d * k
        return {"x": float(p[0]), "y": float(p[1]), "z": float(p[2] + bob * math.sin(t * 2.1)),
                "rz": yaw, "ry": pitch * 0.6 + 2.5 * math.sin(t * 2 * math.pi * beat * 0.5)}
    st.drive(t0, t1, fn)
    st.set(t0, "step", vis=1.0, **fn(t0))
    st.set(t1 + 1e-3, "step", **fn(t1))
    tail = D.objects.get(oid + "_tail")
    if tail is not None:
        tail.drive(t0, t1, lambda t: {"ry": amp * math.sin(t * 2 * math.pi * beat)})
    return fn


def hide(D, oid, t):
    D.objects[oid].set(t, "step", vis=0.0)


def show_at(D, oid, t, **ch):
    D.objects[oid].set(t, "step", vis=1.0, **ch)


def flood_level(t, t0, t1, z1=3.2):
    """Flood height over time (the plane rises from below the street to z1)."""
    if t <= t0:
        return -6.0
    return -6.0 + (z1 + 6.0) * ease("out", min(1.0, (t - t0) / (t1 - t0)))


def float_obj(D, oid, t0, t1, x0, y0, x1, y1, yaw0, yaw1, level, phase=0.0):
    """A raft that floats on the flood: drifts, bobs and rocks."""
    st = D.objects[oid]

    def fn(t):
        u = ease("inout", (t - t0) / max(1e-6, t1 - t0))
        return {"x": x0 + (x1 - x0) * u, "y": y0 + (y1 - y0) * u, "z": level(t) - 0.6 + 0.35 * math.sin(t * 2.4 + phase),
                "rz": yaw0 + (yaw1 - yaw0) * u, "rx": 2.0 * math.sin(t * 1.9 + phase), "ry": 1.5 * math.sin(t * 1.4 + phase)}
    st.drive(t0, t1, fn)
    st.set(t0, "step", vis=1.0, **fn(t0))
    st.set(t1 + 1e-3, "step", **fn(t1))
    return fn


def ride(D, cid, oid, t0, t1, local, yaw_off=0.0, sit=False):
    """Actor stands / sits on a moving object at a local offset."""
    a = D.actor(cid)

    def fn(t):
        p = D.obj_point(oid, t, local)
        return float(p[0]), float(p[1]), float(p[2]), D.objects[oid].at(t)["rz"] + yaw_off
    a.follow(t0, t1, fn)
    if sit:
        a.pose(t0, "sit", e="step")
    return a


# ------------------------------------------------------------------ the film
def direct(D):
    W = D.find
    END = D.duration
    # ---- word marks
    t_whales, t_city = W("whales"), W("city")
    t_instead, t_salt, t_every, t_funnel = W("instead"), W("saltwater"), W("every", after=4.5), W("funnel")
    t_sky, t_boats, t_surface, t_nets, t_waves = W("sky", after=8.0), W("boats"), W("surface"), W("nets"), W("waves")
    t_some, t_fish, t_kids, t_umb, t_steel = W("sometimes"), W("fish"), W("kids"), W("umbrellas"), W("steel")
    t_and1, t_nobody, t_whale1, t_tues = W("and", after=t_steel), W("nobody"), W("whale", after=t_steel), W("tuesday")
    t_but, t_crack, t_entire, t_sky2 = W("but"), W("crack"), W("entire"), W("sky", after=22.0)
    t_and2, t_ocean2, t_falling = W("and", after=t_sky2), W("ocean", after=t_sky2), W("falling")
    t_wf, t_scrapers, t_crashed, t_minutes = W("waterfalls"), W("skyscrapers"), W("crashed"), W("minutes")
    t_people, t_cars, t_rafts, t_houses, t_barrels, t_bridges, t_floating, t_roads = (
        W("people", after=29.0), W("cars"), W("rafts"), W("houses"), W("barrels"), W("bridges"),
        W("floating", after=33.0), W("roads"))
    t_then, t_stranger = W("then"), W("stranger")
    t_the, t_whales2, t_attack = W("the", after=t_stranger), W("whales", after=t_stranger), W("attack")
    t_they, t_flooded, t_carry, t_buses = W("they"), W("flooded"), W("carrying"), W("buses")
    t_within, t_float2, t_sharks, t_delivery, t_kids2, t_swim = (W("within"), W("floating", after=t_buses),
                                                                 W("sharks", after=t_buses), W("delivery"), W("kids", after=t_buses),
                                                                 W("swim", after=t_buses))
    t_for, t_humans, t_sea, t_same, t_home = W("for", after=t_swim), W("humans"), W("sea"), W("same"), W("home")

    S1, S2, S3, S4 = 0.0, t_instead - 0.06, t_sky - 0.06, t_some - 0.06
    S5, S6, S7, S8 = t_and1 - 0.06, t_but - 0.06, t_and2 - 0.06, t_wf - 0.06
    S9, S10, S11, S12 = t_people - 0.06, t_then - 0.06, t_the - 0.06, t_they - 0.06
    S13, S14 = t_within - 0.06, t_for - 0.06

    # ---- sets + moods
    D.location("city", "sky_city", "ocean_day")
    D.location("city_crack", "sky_city", "ocean_crack")
    D.location("float", "floating_world", "floating_gold")
    city = D.use_set("sky_city")
    cm = city["marks"]
    D.use_set("floating_world")
    D.loc(S1, "city")
    D.loc(S6, "city", blend_to="city_crack", b0=S6, b1=t_crack + 0.3)
    D.loc(S8, "city_crack")
    D.loc(S13, "float")

    # ---- extra objects of this film
    for o in OS.whale("whale_bus", 0.0, 0.0, -2.0, 0.0, 1.15, seed=2, riders_deck=True):
        D.add_object(o)
    hide(D, "whale_bus", 0.0)
    for oid in ("fish_fall", "flood", "raft_a", "raft_b", "hraft_a", "hraft_b", "pontoon"):
        hide(D, oid, 0.0)
    for k in range(len(cm["falls"])):
        D.objects[f"fall{k}"].set(0.0, "step", vis=0.0, sz=0.01)
        D.objects[f"splash{k}"].set(0.0, "step", vis=0.0, sx=0.01, sy=0.01, sz=0.01)
    ncr = len(cm["crack_pts"]) - 1
    for k in range(ncr):
        D.objects[f"crack{k:02d}"].set(0.0, "step", vis=0.0, sx=0.01)

    # ---- always-on world life: boats hover at their docks with spinning rotors, sharks/whales cruise
    for b in ("boat_a", "boat_b", "boat_c"):
        st = D.objects[b]
        z0 = st.spec["pivot"][2]
        st.drive(0, 1e9, lambda t, z0=z0, b=b: {"z": z0 + 0.8 * math.sin(t * 1.7 + len(b))})
        for k in range(2):
            D.objects[f"{b}_r{k}"].drive(0, 1e9, lambda t, k=k: {"rz": (t * 900 + k * 45) % 360})
        D.objects[f"{b}_net"].set(0, "step", sz=0.05)
    swim(D, "whale_c", 0.0, S6, (220, -140, SURF + 6), (-60, -40, SURF + 6), beat=1.0)
    swim(D, "shark_b", 0.0, S6, (160, 90, SURF + 3), (-140, 30, SURF + 3), beat=1.8, amp=18)
    swim(D, "shark_a", 0.0, S6, (-80, -60, SURF + 2), (160, 40, SURF + 2), beat=1.8, amp=18)

    # ---- cast
    extras = [f"p{k}" for k in range(12)]
    kids = ["kid_a", "kid_b", "kid_c", "kid_d", "kid_e"]
    D.setup_cast(["max", "lily", "mom", "dad", "worker", *kids, *extras])
    for k, c in enumerate(D.cast):
        if c["id"].startswith("p") and c["id"][1:].isdigit():
            c["look"].update(random_look(700 + k))
            c["look"]["scale"] = {"kid": 0.86, "teen": 0.95}.get(c["look"]["age"], 1.0)
        if c["id"] in kids:
            c["look"].update(random_look(800 + k, None, "kid"))
            c["look"]["scale"] = 0.86
            c["look"]["shirt"] = ["#3498db", "#e74c3c", "#f1c40f", "#2ecc71", "#9b59b6"][kids.index(c["id"])]
    mx, li = D.actor("max"), D.actor("lily")

    # ================================================================ S1 HOOK 0-4.5: the sea hangs over the city
    # low on the avenue: towers converge into the ocean overhead, a whale glides straight over the lens
    swim(D, "whale_a", 0.0, S2, (-40, 4, SURF + 3), (120, 16, SURF + 3), beat=0.9)
    walkers = [("p0", [(-20, -11.5), (30, -11.5)]), ("p1", [(10, 11.5), (-30, 11.5)]),
               ("p2", [(-60, -11.5), (-20, -11.5)]), ("p3", [(40, 11.5), (0, 11.5)]),
               ("p4", [(-5, -12.5), (35, -12.5)]), ("p5", [(70, -11.5), (30, -11.5)])]
    for cid, pts in walkers:
        a = D.show(cid, S1, S3, pts[0][0], pts[0][1], 0.0, yaw_to(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]))
        a.move(S1, pts, t1=S3)
    t_c1 = t_whales - 0.05
    D.shot(S1, t_c1, "dolly", "hook_ocean_overhead", None, pos=(-70.0, -6.0, 3.0), pos1=(-58.0, -5.0, 4.0),
           tgt=(10.0, 8.0, 120.0), tgt1=(20.0, 9.0, 132.0), lens=14, lens1=15, ease="out")
    D.shot(t_c1, S2, "dolly", "whale_over_roofs", None, pos=(-10.0, -30.0, 70.0), pos1=(10.0, -34.0, 76.0),
           tgt=(40.0, 14.0, 140.0), tgt1=(70.0, 16.0, 146.0), lens=16, lens1=17, punches=[(t_whales, 0.05)])
    D.ui("tag", t_whales + 0.15, S2 - 0.1, anchor=lambda t: D.obj_point("whale_a", t, (0, 0, -16)),
         text="WHALE AHEAD", icon="star", color=CYAN, scale=0.7, big=True)
    D.sfx(0.0, "deep_impact", 1)
    D.sfx(0.0, "amb_sky_ocean", dur=S6 + 0.1, gain_db=2)
    D.sfx(0.0, "amb_city", dur=S6 + 0.1, gain_db=-6)
    D.sfx(0.35, "whale_call", -2)
    D.sfx(t_whales - 0.1, "whoosh", -6)

    # ================================================================ S2 4.5-9.2: salt rain + rooftop funnels
    t_c2 = t_every - 0.1
    hx, hy = 25.0, 48.0                                         # hero tower 2 roof (h 104)
    fun = (hx - 24 * 0.18, hy, 105.4)
    for k in range(3):
        D.emit(S2, S3, "mote", pos=(fun[0] + (k - 1) * 3, fun[1] + (k - 1) * 2, 128.0), rate=10, life=1.6, speed=4,
               spread=0.15, dir=(0, 0, -1), gravity=14, colors=["#7fd8ff", "#bdf0ff"], size=1.5, glow=1.2, max=40)
    D.emit(S2, S3, "mote", pos=(fun[0], fun[1], 112.0), rate=14, life=0.5, speed=6, spread=1.0, dir=(0, 0, 1),
           gravity=12, colors=["#e9fbff"], size=1.6, glow=1.4, max=30)            # splashes in the funnel
    D.shot(S2, t_c2, "dolly", "drip_into_funnel", None, pos=(fun[0] + 16, fun[1] - 22, 112.0),
           pos1=(fun[0] + 13, fun[1] - 18, 110.0), tgt=(fun[0], fun[1], 117.0), tgt1=(fun[0], fun[1], 113.0),
           lens=22, lens1=24, ease="out", punches=[(t_salt, 0.05)])
    D.ui("tag", t_salt + 0.1, t_c2 - 0.05, anchor=(fun[0], fun[1], 127.0), text="SALT RAIN", icon="star",
         color=CYAN, scale=0.7)
    for tt in (S2 + 0.15, S2 + 0.75, S2 + 1.4, t_salt + 0.3):
        D.sfx(tt, "drip", -3)
    D.emit(t_c2, S3, "mote", pos=(-10.0, 30.0, 135.0), rate=40, life=1.8, speed=3, spread=3.0, dir=(0, 0, -1),
           gravity=14, colors=["#7fd8ff", "#bdf0ff"], size=2.0, glow=1.0, max=80)
    D.shot(t_c2, S3, "dolly", "rooftops_of_funnels", None, pos=(-60.0, -40.0, 128.0), pos1=(-20.0, -44.0, 124.0),
           tgt=(10.0, 40.0, 70.0), tgt1=(40.0, 42.0, 66.0), lens=18, lens1=19, punches=[(t_funnel, 0.06)])
    D.ui("tag", t_funnel + 0.05, S3 - 0.05, anchor=(-4.0, 52.0, 116.0), text="EVERY ROOF", icon="check",
         color=GOLD, scale=0.7)
    D.sfx(t_funnel - 0.05, "splash", -6)

    # ================================================================ S3 9.2-13.4: sky fishermen
    ba = D.objects["boat_a"]
    bz0 = ba.spec["pivot"][2]
    t_up0, t_up1 = S3 + 0.2, t_surface + 0.35
    ba.drive(S3, 1e9, lambda t: {"z": bz0 + (124.0 - bz0) * ease("inout", (t - t_up0) / (t_up1 - t_up0))
                                 + 0.8 * math.sin(t * 1.7)})
    net = D.objects["boat_a_net"]
    net.set(t_nets - 0.15, "step", sz=0.05, sx=1.8, sy=1.8)
    net.set(t_waves + 0.15, "out", sz=1.0, sx=1.8, sy=1.8)
    ride(D, "worker", "boat_a", S3, S4, (-5.0, -1.0, 1.9), yaw_off=-90)
    D.actor("worker").pose(S3, "point_fwd", e="step").expr(S3, "grin")
    D.actor("worker").pose(t_nets, "cheer", dur=0.3).expr(t_waves, "happy")
    D.show("worker", S3, S4)
    t_c3 = t_surface - 0.25
    D.shot(S3, t_c3, "track", "boat_rises", None, fn=lambda t: D.obj_point("boat_a", t, (0, 0, 0)),
           offset=(34.0, -42.0, -14.0), offset1=(30.0, -36.0, -18.0), look=(0, 0, 9.0), lens=22, lens1=21)
    D.ui("tag", t_boats + 0.1, t_c3 - 0.05, anchor=lambda t: D.obj_point("boat_a", t, (0, 0, -6)), text="SKY BOAT",
         icon="star", color=GOLD, scale=0.7)
    D.shot(t_c3, S4, "dolly", "net_into_the_sky", None, pos=(66.0, -6.0, 118.0), pos1=(62.0, -2.0, 120.0),
           tgt=(28.0, 20.0, 136.0), tgt1=(29.0, 21.0, 140.0), lens=22, lens1=24, punches=[(t_nets, 0.06)])
    D.emit(t_waves - 0.05, S4, "mote", pos=(31.0, 24.4, SURF - 1.0), rate=45, life=0.9, speed=10, spread=1.2,
           dir=(0, 0, -1), gravity=10, colors=["#ffffff", "#bdf0ff"], size=2.4, glow=1.2, max=60, burst=True)
    D.ui("xp_pop", t_waves + 0.1, S4, anchor=(31.0, 24.0, 136.0), text="+12 FISH", color=MINT, big=True)
    D.sfx(S3, "loop_sky_boat", dur=S4 - S3, gain_db=-2)
    D.sfx(t_nets - 0.1, "net_crank", -1)
    D.sfx(t_waves, "splash", 0)

    # ================================================================ S4 13.4-17.3: fish fall + steel umbrellas
    px, py = cm["plaza"][0], cm["plaza"][1]
    route = [(px + 26, py + 14), (px - 30, py + 14)]
    umb_kids = ["kid_a", "kid_b", "kid_c"]
    for k, cid in enumerate(umb_kids):
        off = k * 4.2
        a = D.show(cid, S4, S5, route[0][0] + off, route[0][1] - k * 1.6, 0.0, 180)
        a.move(S4, [(route[0][0] + off, route[0][1] - k * 1.6), (route[1][0] + off, route[1][1] - k * 1.6)], t1=S5 + 0.4)
        a.pose(S4, "point_fwd", e="step", arf=110, aro=8)
        a.expr(S4, "neutral")
        uid = f"umb{k}"
        D.objects[uid].drive(S4, S5, lambda t, a=a: (lambda h: {"x": h[0], "y": h[1], "z": h[2] - 1.2})(a.head(t)))
        show_at(D, uid, S4)
        hide(D, uid, S5)
    hit_kid = D.actor("kid_a")
    t_hit = t_umb + 0.05
    fsh = D.objects["fish_fall"]
    hx0 = np.array(hit_kid.head(t_hit))
    top = hx0 + np.array([0, 0, 5.0])
    f0 = np.array([px + 8.0, py + 10.0, SURF - 2.0])

    def fish_fn(t):
        if t < t_hit:
            u = ease("in", (t - S4) / (t_hit - S4))
            p = f0 + (top - f0) * u
            return {"x": float(p[0]), "y": float(p[1]), "z": float(p[2]), "rx": t * 400 % 360, "ry": 30.0}
        u = min(1.0, (t - t_hit) / 0.7)
        p = top + np.array([-9.0 * u, -6.0 * u, 3.0 * math.sin(math.pi * u) * 1.6 - (top[2] - 0.8) * u ** 2])
        return {"x": float(p[0]), "y": float(p[1]), "z": float(max(0.8, p[2])), "rx": 90.0, "ry": t * 600 % 360}
    fsh.drive(S4, S5, fish_fn)
    show_at(D, "fish_fall", S4)
    hide(D, "fish_fall", S5)
    hit_kid.expr(t_hit + 0.05, "grin")
    D.actor("kid_b").expr(t_hit + 0.1, "laugh")
    t_c4 = t_kids - 0.1
    D.shot(S4, t_c4, "track", "fish_falls", None, fn=lambda t: D.obj_point("fish_fall", t),
           offset=(10.0, -14.0, 8.0), offset1=(9.0, -14.0, 3.0), look=(0, 0, -2.0), lens=20, lens1=22)
    D.shot(t_c4, S5, "track", "steel_umbrellas", None, fn=lambda t: hit_kid.pos(t),
           offset=(-7.0, -9.0, 4.2), offset1=(-6.0, -8.0, 4.4), look=(0.0, 0.0, 1.6), lens=20, lens1=21,
           punches=[(t_hit, 0.08), (t_steel, 0.05)], shakes=[(t_hit, 0.5)])
    D.ui("tag", t_steel + 0.02, S5 - 0.05, anchor=lambda t: np.array(D.actor("kid_c").head(t)) + np.array([0, 0, 7.0]),
         text="100% STEEL", icon="check", color=GOLD, scale=0.65, big=True)
    D.sfx(S4, "whoosh_short", -4)
    D.sfx(t_hit, "bump_rattle", 2)
    D.sfx(t_hit + 0.02, "comedy_boing", -4)
    D.sfx(t_kids - 0.05, "amb_crowd", dur=S5 - t_kids, gain_db=-12)

    # ================================================================ S5 17.3-21.6: nobody looks up
    swim(D, "whale_b", S5, S6, (-200.0, -70.0, SURF + 4), (40.0, 30.0, SURF + 4), beat=0.8)
    normal = [("dad", (-28, -12.5), 90, "phone"), ("mom", (-22, -13.5), 90, "tap_watch"), ("p6", (-36, -11.5), 90, None),
              ("p7", (-14, 12.0), -90, "phone"), ("p8", (-40, 12.0), -90, None), ("p9", (-8, -12.0), 90, None)]
    for cid, (x, y), yaw, pose in normal:
        a = D.show(cid, S5, S6, x, y, 0.0, yaw)
        if pose:
            a.pose(S5, pose, e="step")
        a.expr(S5, "neutral")
        if pose is None:
            a.move(S5, [(x, y), (x + (12 if yaw == 90 else -12), y)], t1=S6)
    D.actor("dad").expr(t_tues, "sleepy")
    t_c5 = t_whale1 - 0.1
    D.shot(S5, t_c5, "dolly", "nobody_looks_up", None, pos=(-56.0, -24.0, 3.4), pos1=(-52.0, -23.0, 3.6),
           tgt=(-20.0, -6.0, -2.0), tgt1=(-18.0, -6.0, -1.6), lens=22, lens1=23, ease="out")
    D.ui("tag", t_nobody + 0.1, t_c5 - 0.05, anchor=lambda t: np.array(D.actor("dad").head(t)) + np.array([0, 0, 5.0]),
         text="LOOKS UP: 0", icon="x", color=RED, scale=0.6)
    D.shot(t_c5, S6, "dolly", "whale_over_house", None, pos=(-36.0, -40.0, 30.0), pos1=(-24.0, -40.0, 34.0),
           tgt=(-30.0, 10.0, 120.0), tgt1=(0.0, 20.0, 128.0), lens=17, lens1=18)
    D.ui("tag", t_tues - 0.35, S6 - 0.05, anchor=lambda t: D.obj_point("whale_b", t, (0, 0, -15)),
         text="NORMAL TUESDAY", icon="star", color=GOLD, scale=0.75, big=True)
    D.sfx(t_whale1 - 0.2, "whale_call", -3)

    # ================================================================ S6 21.6-24.2: the crack
    cr_t0, cr_t1 = t_crack - 0.1, t_sky2 + 0.25
    for k in range(ncr):
        st = D.objects[f"crack{k:02d}"]
        tk = cr_t0 + (cr_t1 - cr_t0) * k / ncr
        st.set(tk, "step", vis=1.0, sx=0.05)
        st.set(tk + (cr_t1 - cr_t0) / ncr + 0.02, "linear", sx=1.0)
    look_up = [("max", (-20, -15.5), 30), ("lily", (-17, -15), 40), ("p10", (-24, -14.5), 20), ("p11", (-13, -16), 50),
               ("mom", (-27, -16.5), 25)]
    for cid, (x, y), yaw in look_up:
        a = D.show(cid, S6, S8, x, y, 0.0, yaw)
        a.reset(S6)
        a.set(S6, "step", hp=-30)
        a.expr(S6, "neutral")
        a.expr(t_crack + 0.1, "shocked")
        a.pose(t_crack + 0.25, "shocked")
    t_c6 = t_crack - 0.1
    D.shot(S6, t_c6, "dolly", "quiet_morning", None, pos=(-150.0, -30.0, 8.0), pos1=(-140.0, -28.0, 10.0),
           tgt=(0.0, 30.0, 120.0), tgt1=(10.0, 30.0, 128.0), lens=15, lens1=15)
    D.shot(t_c6, S7, "dolly", "crack_rips", None, pos=(-70.0, -4.0, 3.0), pos1=(-76.0, -4.0, 3.5),
           tgt=(0.0, 36.0, 150.0), tgt1=(30.0, 40.0, 150.0), lens=14, lens1=14.5, punches=[(t_crack, 0.1)],
           shakes=[(t_crack, 1.0), (t_entire, 0.6), (t_sky2, 0.8)])
    D.screen_fx("flash", t_crack, t_crack + 0.25, big=True)
    D.sfx(S6, "amb_wind", dur=S8 - S6, gain_db=-4)
    D.sfx(t_crack - 0.05, "sky_crack", 3)
    D.sfx(t_crack, "deep_impact", 0)
    D.sfx(t_crack + 0.2, "gasp_crowd", -5)

    # ================================================================ S7 24.2-25.6: the ocean starts falling
    falls = cm["falls"]
    t_f0 = t_ocean2 - 0.1
    order = [0, 1, 2, 3, 4, 5]
    t_hits = {}
    for n, k in enumerate(order):
        tk = t_f0 if n == 0 else t_wf - 0.2 + (n - 1) * 0.45
        dur = 1.2 if n == 0 else 0.9
        D.objects[f"fall{k}"].set(tk, "step", vis=1.0, sz=0.02)
        D.objects[f"fall{k}"].set(tk + dur, "in", sz=1.0)
        sp = D.objects[f"splash{k}"]
        sp.set(tk + dur - 0.02, "step", vis=1.0, sx=0.2, sy=0.2, sz=0.2)
        sp.set(tk + dur + 0.35, "out", sx=1.0, sy=1.0, sz=1.0)
        sp.drive(tk + dur + 0.35, 1e9, lambda t: {"sz": 1.0 + 0.15 * math.sin(t * 9.0)})
        t_hits[k] = tk + dur
    f0x, f0y = falls[0]
    D.shot(S7, S8, "dolly", "ocean_falls", None, pos=(f0x + 62.0, f0y - 9.0, 6.0), pos1=(f0x + 56.0, f0y - 8.0, 5.0),
           tgt=(f0x, f0y, 120.0), tgt1=(f0x, f0y, 70.0), lens=17, lens1=16, ease="inout",
           shakes=[(t_hits[0], 1.0)], punches=[(t_falling, 0.06)])
    for cid, (x, y), yaw in look_up[:3]:
        D.actor(cid).look_at_point(t_ocean2, (f0x, f0y, 90.0))
    D.sfx(t_f0, "loop_waterfall", dur=S13 - t_f0, gain_db=0)
    D.sfx(t_hits[0] - 0.05, "splash", 3)
    D.sfx(t_hits[0], "boom", -2)

    # ================================================================ S8 25.6-30.0: waterfalls + flood, minutes left
    t_flood0, t_flood1 = t_hits[0], t_people + 0.4

    def lvl(t):
        return flood_level(t, t_flood0, t_flood1, 3.2)
    D.objects["flood"].drive(t_flood0, 1e9, lambda t: {"z": lvl(t)})
    show_at(D, "flood", t_flood0)
    t_c8 = t_crashed - 0.1
    D.shot(S8, t_c8, "dolly", "waterfalls_over_city", None, pos=(-250.0, -230.0, 150.0), pos1=(-230.0, -215.0, 140.0),
           tgt=(10.0, 20.0, 60.0), tgt1=(20.0, 20.0, 55.0), lens=16, lens1=17, punches=[(t_scrapers, 0.05)],
           shakes=[(t_hits[1], 0.6), (t_hits[2], 0.6)])
    D.ui("tag", t_scrapers - 0.1, t_c8 - 0.05, anchor=(falls[1][0], falls[1][1], 118.0), text="TALLER THAN TOWERS",
         icon="star", color=CYAN, scale=0.65)
    runners = [("p0", (-90, -11.5), (-20, -11.5)), ("p1", (-96, 11.5), (-30, 11.5)), ("p2", (-84, -13), (-14, -13)),
               ("p3", (-100, -12), (-40, -12)), ("dad", (-92, 12.5), (-28, 12.5)), ("mom", (-88, 13.5), (-26, 13.5))]
    for cid, p0, p1 in runners:
        a = D.show(cid, t_c8, S9, p0[0], p0[1], 0.0, 0)
        a.reset(t_c8)
        a.move(t_c8, [p0, p1], t1=S9 + 0.3, run=True)
        a.expr(t_c8, "scared")
    D.shot(t_c8, S9, "dolly", "street_floods", None, pos=(-8.0, -6.0, 7.0), pos1=(-12.0, -5.0, 8.0),
           tgt=(-80.0, 4.0, 10.0), tgt1=(-90.0, 3.0, 14.0), lens=18, lens1=19, shakes=[(t_crashed, 0.7)])
    D.emit(t_c8, S9, "mote", pos=(-60.0, 0.0, 1.5), rate=60, life=0.8, speed=8, spread=1.5, dir=(1, 0, 0.6),
           gravity=10, colors=["#ffffff", "#bdf0ff"], size=3.0, glow=1.0, max=80)
    D.ui("countdown", t_minutes - 0.15, S9 - 0.05, t_zero=t_minutes + 8.6, title="MINUTES TO REACT", y=0.24, big=True)
    D.sfx(t_crashed - 0.05, "impact", 0)
    D.sfx(t_minutes - 0.1, "alarm", -8, dur=S9 - t_minutes)
    for k in range(1, 6):
        D.sfx(t_hits[k], "splash", -4)

    # ================================================================ S9 30.0-35.0: rafts, house boats, floating roads
    float_obj(D, "raft_a", S9, S10, -30.0, -2.0, -10.0, -1.0, 90.0, 96.0, lvl, 0.0)
    float_obj(D, "raft_b", S9, S10, 100.0, 2.0, 112.0, 3.0, 70.0, 64.0, lvl, 1.3)
    float_obj(D, "hraft_a", S9, S13, 25.0, -2.0, 32.0, -1.0, 10.0, 16.0, lvl, 2.1)
    float_obj(D, "hraft_b", S9, S12, -150.0, 1.0, -136.0, 0.0, -15.0, -8.0, lvl, 0.7)
    float_obj(D, "pontoon", S9, S13, 60.0, 0.0, 60.0, 0.0, 90.0, 90.0, lvl, 0.4)
    for oid in ("raft_a", "raft_b"):
        hide(D, oid, S12)
    hide(D, "hraft_b", S12)
    for cid, loc, yaw, pose in (("max", (0.0, 3.0, 2.65), 0, "point_fwd"), ("p4", (0.5, -3.5, 2.65), 0, "cheer"),
                                ("p5", (-10.3, -5.0, 2.65), 0, "hands_hips")):
        a = D.show(cid, S9, t_houses - 0.06)
        a.reset(S9)
        ride(D, cid, "raft_a", S9, t_houses - 0.06, loc, yaw_off=yaw)
        a.pose(S9, pose, e="step")
        a.expr(S9, "determined")
    t_c9a, t_c9b = t_houses - 0.06, t_bridges - 0.06
    D.shot(S9, t_c9a, "dolly", "car_raft", None, pos=(-14.0, -30.0, 9.0), pos1=(-10.0, -28.0, 8.0),
           tgt=(-22.0, -1.0, 4.0), tgt1=(-16.0, -1.0, 4.5), lens=20, lens1=22, punches=[(t_rafts, 0.06)])
    D.ui("tag", t_cars + 0.1, t_c9a - 0.05, anchor=lambda t: D.obj_point("raft_a", t, (0, 0, -4.0)),
         text="CAR RAFT", icon="check", color=GOLD, scale=0.7)
    for cid, loc in (("lily", (7.0, -9.2, 2.7)), ("p6", (-7.0, -9.2, 2.7))):
        a = D.show(cid, t_c9a, t_c9b)
        a.reset(t_c9a)
        ride(D, cid, "hraft_a", t_c9a, t_c9b, loc, yaw_off=-90)
        a.pose(t_c9a, "cheer", e="step")
        a.expr(t_c9a, "happy")
    D.shot(t_c9a, t_c9b, "dolly", "house_on_barrels", None, pos=(52.0, -11.0, 9.0), pos1=(49.0, -10.0, 9.5),
           tgt=(28.0, -1.0, 6.0), tgt1=(30.0, -1.0, 6.5), lens=20, lens1=21, punches=[(t_barrels, 0.05)])
    D.ui("tag", t_houses + 0.1, t_c9b - 0.05, anchor=lambda t: D.obj_point("hraft_a", t, (0, 0, 16.0)),
         text="HOUSE BOAT", icon="star", color=GOLD, scale=0.7, big=True)
    cars_on = [("p7", -30.0), ("p8", -10.0), ("p9", 20.0)]
    for cid, lx in cars_on:
        a = D.show(cid, t_c9b, S10)
        a.reset(t_c9b)
        ride(D, cid, "pontoon", t_c9b, S10, (lx, -4.0, 3.0), yaw_off=0)
    D.shot(t_c9b, S10, "dolly", "floating_road", None, pos=(110.0, -8.0, 34.0), pos1=(100.0, -6.0, 28.0),
           tgt=(60.0, -20.0, 2.0), tgt1=(60.0, 0.0, 2.0), lens=18, lens1=20, punches=[(t_floating, 0.06)])
    D.sfx(t_cars, "grab", -4)
    D.sfx(t_rafts, "splash", -5)
    D.sfx(t_barrels, "bump_rattle", -4)
    D.sfx(t_roads - 0.1, "success_short", -6)

    # ================================================================ S10 35.0-36.5: something stranger
    show_at(D, "whale_a", S10)
    wf = falls[0]
    swim(D, "whale_a", S10, S11, (wf[0] - 40, wf[1], 120.0), (wf[0] - 15, wf[1], 10.0), e="out", beat=1.1)
    swim(D, "whale_a", S11, S12, (wf[0] - 15, wf[1], 10.0), (wf[0] - 7, wf[1] - 1, 9.0), e="out", beat=0.6)
    D.shot(S10, S11, "dolly", "whale_comes_down", None, pos=(wf[0] + 60.0, wf[1] - 8.0, 5.0),
           pos1=(wf[0] + 56.0, wf[1] - 7.0, 5.0), tgt=(wf[0], wf[1], 90.0), tgt1=(wf[0] + 10, wf[1], 40.0),
           lens=17, lens1=19, punches=[(t_stranger, 0.07)])
    D.sfx(S10, "soft_reveal", 0)
    D.sfx(t_stranger, "reveal_swell", -4)
    D.screen_fx("dark", S10, S11 - 0.2)

    # ================================================================ S11 36.5-38.0: the whales did not attack
    kx, ky = wf[0] + 36.0, wf[1] - 11.0
    a = D.show("kid_d", S11, S12, kx, ky, 3.4, yaw_to(-0.6, 1.0))
    a.reset(S11)
    a.pose(S11, "surprised", e="step")
    a.expr(S11, "scared")
    a.look_at_point(S11, (wf[0] + 20, wf[1], 14))
    a.expr(t_attack + 0.15, "happy")
    a.pose(t_attack + 0.3, "cheer")
    D.shot(S11, S12, "dolly", "gentle_whale", None, pos=(kx + 1.0, ky + 24.0, 9.0), pos1=(kx + 0.5, ky + 22.0, 9.2),
           tgt=(kx - 6.0, ky + 4.0, 6.0), tgt1=(kx - 6.0, ky + 4.0, 6.2), lens=22, lens1=24,
           punches=[(t_attack, 0.05)])
    D.ui("tag", t_attack + 0.1, S12 - 0.05, anchor=lambda t: D.obj_point("whale_a", t, (14, 0, 16)), text="FRIENDLY", big=True,
         icon="check", color=MINT, scale=0.7)
    D.sfx(t_whales2, "whale_call", 0)

    # ================================================================ S12 38.0-41.3: whale buses on the flooded avenue
    show_at(D, "whale_bus", S12)
    hide(D, "whale_a", S12)                     # the avenue belongs to the bus whale now
    swim(D, "whale_bus", S12, S13, (-75.0, 0.0, 1.0), (-10.0, 0.0, 1.0), beat=1.0, bob=0.4)
    riders = [("p10", (-6.0, -2.0, 10.8), 0), ("p11", (-1.0, 2.0, 10.8), 0), ("lily", (4.0, -2.0, 10.8), 0),
              ("max", (8.0, 1.5, 10.8), 0), ("p8", (-10.0, 2.0, 10.8), 0)]
    for cid, loc, yaw in riders:
        a = D.show(cid, S12, S13)
        a.reset(S12)
        ride(D, cid, "whale_bus", S12, S13, loc, yaw_off=0, sit=True)
        a.expr(S12, "happy")
        if cid in ("lily", "max"):
            a.pose(t_carry, "cheer", llf=88, lrf=88)
    t_c12 = t_carry - 0.08
    D.shot(S12, t_c12, "track", "whale_bus_side", None, fn=lambda t: D.obj_point("whale_bus", t),
           offset=(-26.0, 13.0, 21.0), offset1=(-20.0, 12.0, 19.0), look=(10.0, 0, 9.0), lens=20, lens1=21)
    D.shot(t_c12, S13, "track", "whale_bus_front", None, fn=lambda t: D.obj_point("whale_bus", t),
           offset=(40.0, -10.0, 4.0), offset1=(34.0, -8.0, 5.0), look=(0, 0, 8.0), lens=20, lens1=22,
           punches=[(t_buses, 0.06)])
    D.ui("tag", t_carry + 0.05, S13 - 0.05, anchor=lambda t: D.obj_point("whale_bus", t, (0, 0, 22.0)),
         text="WHALE BUS 7", icon="star", color=GOLD, scale=0.75, big=True)
    D.sfx(S12, "splash", -4)
    D.sfx(t_buses - 0.05, "ding", -4)

    # ================================================================ S13 41.3-46.7: the floating world
    D.sfx(S13, "reveal_swell", -2)
    D.sfx(S13, "amb_sky_ocean", dur=END - S13, gain_db=-6)
    D.sfx(S13, "amb_birds", dur=END - S13, gain_db=-8)
    t_c13a, t_c13b = t_sharks - 0.08, t_kids2 - 0.08
    swim(D, "fwhale_a", S13, END, (FX - 60.0, -60.0, -2.0), (FX + 140.0, -10.0, -2.0), beat=0.8, bob=0.3)
    swim(D, "fwhale_b", S13, END, (FX - 220.0, -90.0, -2.5), (FX - 40.0, -40.0, -2.5), beat=0.8, bob=0.3)
    D.shot(S13, t_c13a, "dolly", "floating_cities", None, pos=(FX - 200.0, -260.0, 120.0),
           pos1=(FX - 170.0, -230.0, 96.0), tgt=(FX + 20.0, 60.0, 10.0), tgt1=(FX + 20.0, 60.0, 4.0), lens=17, lens1=18,
           punches=[(t_float2, 0.05)])
    D.ui("season", t_float2 - 0.1, t_c13a - 0.05, text="NEW WORLD", big=True)
    for k, (cid, loc) in enumerate((("p0", (-6.0, -2.0, 10.8)), ("p1", (0.0, 2.0, 10.8)), ("p2", (6.0, -2.0, 10.8)))):
        a = D.show(cid, S13, END)
        a.reset(S13)
        ride(D, cid, "fwhale_a", S13, END, loc, sit=True)
        a.expr(S13, "happy")
    # shark courier delivers a parcel to an island edge
    ix, iy, ir = D.use_set("floating_world")["marks"]["islands"][0]
    sh = D.objects["fshark"]
    dest = (ix + 8.0, iy - ir - 6.0, -0.8)
    sh.drive(t_c13a, t_c13b, lambda t: {"x": dest[0] + 60 * (1 - ease("out", (t - t_c13a) / (t_c13b - t_c13a))),
                                        "y": dest[1] - 4.0, "z": 1.6 + 0.3 * math.sin(t * 3), "rz": 180.0})
    a = D.show("dad", t_c13a, t_c13b, dest[0] - 2.0, iy - ir + 2.5, 3.9, 0)
    a.reset(t_c13a)
    a.pose(t_c13a, "stand", e="step")
    a.expr(t_c13a, "happy")
    a.pose(t_delivery + 0.2, "cheer")
    D.shot(t_c13a, t_c13b, "dolly", "shark_courier", None, pos=(dest[0] + 34.0, dest[1] - 38.0, 9.0),
           pos1=(dest[0] + 26.0, dest[1] - 32.0, 9.0), tgt=(dest[0] + 2.0, dest[1] + 2.0, 3.0),
           tgt1=(dest[0], dest[1] + 2.0, 3.5), lens=22, lens1=24, punches=[(t_delivery, 0.06)])
    D.ui("tag", t_delivery + 0.05, t_c13b - 0.05, anchor=lambda t: D.obj_point("fshark", t, (0, 0, 12.0)),
         text="DELIVERED", icon="check", color=MINT, scale=0.7)
    D.sfx(t_delivery + 0.2, "notify", -4)
    # kids swimming with fish
    sw = D.use_set("floating_world")["marks"]["swim"]
    for k, cid in enumerate(("kid_a", "kid_b", "kid_c", "kid_e")):
        x0, y0 = sw[0] + k * 5.0, sw[1] + (k % 2) * 4.0
        a = D.show(cid, t_c13b, S14, x0, y0, -2.6, 0)
        a.reset(t_c13b)
        a.pose(t_c13b, "cheer", e="step")
        a.expr(t_c13b, "laugh")
        a.osc(t_c13b, S14, "alf", 25, 1.6, phase=k)
        a.osc(t_c13b, S14, "arf", 25, 1.6, phase=k + 1.5)
        a.move(t_c13b, [(x0, y0), (x0 + 6.0, y0)], t1=S14, z=-2.6)
    D.emit(t_c13b, S14, "mote", pos=(sw[0] + 8, sw[1] + 2, 0.4), rate=30, life=0.6, speed=5, spread=1.5,
           dir=(0, 0, 1), gravity=10, colors=["#ffffff", "#e9fbff"], size=1.6, glow=1.2, max=40)
    D.shot(t_c13b, S14, "dolly", "kids_swim", None, pos=(sw[0] + 9.0, sw[1] - 20.0, 3.0),
           pos1=(sw[0] + 10.0, sw[1] - 17.0, 3.4), tgt=(sw[0] + 8.0, sw[1] + 2.0, 3.6), tgt1=(sw[0] + 9.0, sw[1] + 2.0, 3.8),
           lens=22, lens1=24, punches=[(t_swim, 0.05)])
    D.ui("tag", t_swim + 0.05, S14 - 0.05, anchor=(sw[0] + 8.0, sw[1] + 2.0, 8.5), text="SWIM CLASS", icon="star", big=True,
         color=CYAN, scale=0.7)
    D.sfx(t_kids2, "splash", -4)

    # ================================================================ S14 46.7-end: one shared home
    D.shot(S14, END, "dolly", "shared_home", None, pos=(FX + 60.0, -170.0, 14.0), pos1=(FX + 40.0, -220.0, 70.0),
           tgt=(FX + 20.0, 20.0, 10.0), tgt1=(FX + 10.0, 60.0, 4.0), lens=18, lens1=17, ease="inout")
    D.overlays.append({"type": "grade", "t0": S14, "t1": END, "warmth": 0.08, "bloom": 0.3, "sat": 1.15})
    D.ui("tag", t_same + 0.05, END, anchor=(FX + 10.0, 60.0, 40.0), text="ONE HOME", icon="star", color=GOLD,
         scale=0.75)
    D.sfx(S14, "calm_ending", 0)
    D.sfx(t_sea, "whale_call", -6)
    for oid in ("fshark_b",):
        swim(D, oid, S13, END, (FX - 40, 140, -0.8), (FX + 60, 120, -0.8), beat=1.6, amp=16, bob=0.2)
