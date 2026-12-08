"""Direction script: "In this world, nighttime is chasing humanity." (first In This World film).

World mechanics (masterplan section 48, fixed BEFORE rendering - see docs/story_dev/night_chase.md):
* Both world walls sweep around the planet in the SAME direction (+x in every set, counter-clockwise
  seen from the north pole in the planet view) at city speed.
* Day side: darkness wall (dusk line) behind the day city HAVEN, which drives +x just ahead of it.
* Night side: light wall (dawn line) behind the night city NOX, which drives +x just ahead of IT.
* The boy leaves HAVEN by the rear ramp, drives -x ("the wrong way"), crosses the darkness wall,
  crosses the night side and meets NOX head-on; NOX flees the light wall behind it.
* Final planet view: night half + both walls + both cities rotate together (+z): each city stays in
  its own half, forever chasing the other's tail.
Every city stands still in its set; the landscape scrolls -x under it at CITY_SPEED, wheels turn with
that distance, so motion, wheels and dust always agree.  Times come from the narration (D.find).
"""
from __future__ import annotations

import math

import numpy as np

from ...world import world_sets as WS
from ...world.characters import random_look
from ..actor import yaw_to
from ..core import ease

V = WS.CITY_SPEED
RED = [255, 70, 90]
GOLD = [255, 210, 63]
CYAN = [76, 201, 240]
NX = 5000.0                       # night sets origin
CLS = 1400.0                      # classroom origin
PL = 10000.0                      # planet origin


# ------------------------------------------------------------------ reusable helpers (World films)
def scroll_terrain(D, oid, x0, period, speed=V):
    """Landscape under a moving city: x(t) = x0 - (v t mod period) - seamless (content repeats)."""
    D.objects[oid].drive(0, 1e9, lambda t: {"x": x0 - (speed * t) % period})


def spin_city_wheels(D, prefix, speed=V):
    for oid, st in D.objects.items():
        if oid.startswith(prefix) and st.spec.get("kind") == "wheel":
            r = st.spec.get("radius", 10.0)
            st.drive(0, 1e9, lambda t, r=r: {"rx": math.degrees(speed * t / r)})


def path_len(pts):
    pts = np.asarray(pts, float)
    return np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])


def drive_path(D, oid, t0, t1, pts, e="inout", ground_speed=None):
    """Drive an object along a 3D polyline (x, y, z); heading follows the path, pitch follows slopes.
    ground_speed: wheels turn with this speed over the ground (studs/s) instead of the path speed -
    needed in a scrolling-landscape set (the ground moves too)."""
    pts = np.asarray(pts, float)
    cum = path_len(pts)
    st = D.objects[oid]
    prev = {"yaw": None}

    def at(s):
        s = float(np.clip(s, 0, cum[-1]))
        i = int(np.clip(np.searchsorted(cum, s) - 1, 0, len(pts) - 2))
        k = (s - cum[i]) / max(1e-9, cum[i + 1] - cum[i])
        return pts[i] + (pts[i + 1] - pts[i]) * k

    def fn(t):
        u = (t - t0) / max(1e-6, t1 - t0)
        k = ease(e, u) if e != "linear" else u
        s = k * cum[-1]
        p = at(s)
        a, b = at(s - 1.2), at(s + 1.2)
        d = b - a
        yaw = yaw_to(d[0], d[1])
        if prev["yaw"] is not None:
            yaw = prev["yaw"] + ((yaw - prev["yaw"] + 180) % 360 - 180)
        prev["yaw"] = yaw
        pitch = math.degrees(math.atan2(-d[2], max(1e-6, math.hypot(d[0], d[1]))))
        return {"x": float(p[0]), "y": float(p[1]), "z": float(p[2]), "rz": yaw, "rx": pitch}
    st.drive(t0, t1, fn)
    st.set(t1 + 1e-3, "step", **fn(t1))
    st.set(t0, "step", **fn(t0))
    # wheels
    ts = np.arange(t0, t1 + 1e-6, 1 / D.fps)
    if ground_speed is None:
        dist = np.array([ease(e, (t - t0) / (t1 - t0)) * cum[-1] for t in ts])
    else:
        dist = np.cumsum(np.full(len(ts), ground_speed / D.fps))
    for k in range(4):
        wid = f"{oid}_w{k}"
        if wid in D.objects:
            r = D.objects[wid].spec.get("radius", 1.6)
            D.objects[wid].drive(t0, t1, lambda t, r=r: {"rx": -math.degrees(float(np.interp(t, ts, dist)) / r)})
            D.objects[wid].set(t1 + 1e-3, "step", rx=-math.degrees(dist[-1] / r))
    return fn


def seat_fn(D, actor, oid, local=(0.0, 1.4, 0.0), seat_h=3.75):
    def seat(t):
        R, T = D.obj_matrix(oid, t)
        p = R @ np.array(local) + T
        return (float(p[0]), float(p[1]), float(p[2]) + seat_h - 2.0 * actor.pr["legs"] * actor.scale + 0.45,
                D.objects[oid].at(t)["rz"])
    return seat


# ------------------------------------------------------------------ the film
def direct(D):
    W = D.find
    END = D.duration
    # ---- word marks
    t_entire, t_wheels, t_escape, t_darkness = W("entire"), W("wheels"), W("escape"), W("darkness")
    t_even, t_never, t_driving = W("even"), W("never"), W("driving")
    t_but, t_boy, t_acc, t_drove, t_straight, t_night1 = W("but"), W("boy"), W("accidentally"), W("drove"), \
        W("straight"), W("night")
    t_everyone, t_gone, t_forever = W("everyone"), W("gone"), W("forever")
    t_instead, t_disc, t_thousands, t_living = W("instead"), W("discovered"), W("thousands"), W("living")
    t_dark2 = W("darkness", after=t_instead)
    t_and, t_running, t_too = W("and", after=t_dark2), W("running"), W("too")
    t_not, t_night2 = W("not"), W("night", after=t_too)
    t_but2, t_sun = W("but", after=t_night2), W("sun")
    t_both, t_planet, t_terrified = W("both"), W("planet"), W("terrified")

    S1, S2, S3, S4 = 0.0, t_entire - 0.06, t_even - 0.06, t_but - 0.06
    S5, S6, S7, S8, S9 = t_everyone - 0.06, t_instead - 0.06, t_and - 0.06, t_but2 - 0.06, t_both - 0.06

    # ---- sets + lighting moods
    D.location("day_city", "rolling_city", "plain_day")
    D.location("day_ground", "day_plain", "plain_day")
    D.location("classroom", "rolling_classroom", "rolling_class")
    D.location("night_city", "night_city", "deep_night")
    D.location("night_ground", "night_plain", "deep_night")
    D.location("dawn", "night_city", "dawn_glare")
    D.location("space", "planet", "space")
    city = D.use_set("rolling_city")
    cm = city["marks"]
    deck = cm["deck"]
    x_rear = -cm["size"][0] / 2
    D.loc(S1, "day_city")
    D.loc(S3, "classroom")
    D.loc(S4, "day_city")
    D.loc(S6, "night_city")
    D.loc(S8, "night_city", blend_to="dawn", b0=S8 + 0.05, b1=S8 + 0.7)
    D.loc(S9, "space")

    # ---- world state: moving landscapes, wheels, walls
    scroll_terrain(D, "day_terrain", 400.0, 600.0)            # content spans x0-1500 .. x0+900
    scroll_terrain(D, "night_terrain", NX + 400.0, 600.0)
    scroll_terrain(D, "class_terrain", CLS, 600.0)
    spin_city_wheels(D, "cw")
    spin_city_wheels(D, "nw")
    dark_wall = D.objects["dark_wall"]
    wx0 = dark_wall.spec["pivot"][0]
    dark_wall.drive(0, 1e9, lambda t: {"x": wx0 + 0.6 * t})          # creeping closer: it IS chasing
    light_wall = D.objects["light_wall"]
    lw_x = light_wall.spec["pivot"][0]
    light_wall.set(0, "step", z=-470.0)                               # below the horizon until dawn
    t_rise = t_sun - 0.32
    light_wall.set(t_rise, "linear", z=-470.0)
    light_wall.set(t_sun + 0.35, "out", z=0.0)
    light_wall.drive(t_sun + 0.35, 1e9, lambda t: {"x": lw_x + 0.6 * (t - t_sun - 0.35)})

    # ---- cast: the boy, his parents, the class, townsfolk, the night people
    day_extras = [f"d{k}" for k in range(8)]
    night_people = [f"n{k}" for k in range(10)]
    D.setup_cast(["me", "mom", "dad", "teacher", "kid_a", "kid_b", "kid_c", "kid_d", "kid_e", "town_a",
                  "town_c", "town_d", *day_extras, *night_people])
    night_cols = ["#3d405b", "#22223b", "#4a4e69", "#2b2d42", "#5e548e", "#1b4965", "#3c096c", "#6d597a"]
    trims = ["#4cc9f0", "#f72585", "#80ffdb", "#ffd166"]
    for k, c in enumerate(D.cast):
        if c["id"].startswith("n") and c["id"][1:].isdigit():
            lk = c["look"]
            lk.update(random_look(900 + k, None, "adult" if k % 3 else "teen"))
            lk.update(shirt=night_cols[k % len(night_cols)], pants="#15161c",
                      shirt_style=["hoodie", "jacket", "hoodie", "vest", "jacket"][k % 5],
                      acc=list({*lk.get("acc", []), "sunglasses"}), hat=[None, "beanie", None, "headphones"][k % 4],
                      hat_color="#1b1b2b", print=["bolt", "star", None, "flame"][k % 4], print_color=trims[k % 4],
                      shoes=trims[(k + 1) % 4], scale=lk.get("scale", 1.0))
        if c["id"].startswith("d") and c["id"][1:].isdigit():
            c["look"].update(random_look(500 + k))
            c["look"].setdefault("hat_color", "#2d3436")
            c["look"].setdefault("shoes", "#2d3436")
            c["look"]["scale"] = {"kid": 0.86, "teen": 0.95}.get(c["look"]["age"], 1.0)
    me, mom, dad = D.actor("me"), D.actor("mom"), D.actor("dad")

    # ---- dynamic objects of this film
    for o in WS.rover("rover", 0.0, 0.0, -90.0):
        D.add_object(o)
    rv = D.objects["rover"]
    rv.set(0, "step", vis=0.0)

    # ================================================================ S1 HOOK: darkness chases a city
    # first frame: the whole city on wheels in front of a towering wall of darkness (no character close-up)
    walkers = [("town_a", [(-40, 11.5), (20, 11.5)], True), ("town_c", [(10, -11.5), (-20, -11.5)], False),
               ("d0", [(-90, -11.5), (-60, -11.5)], False), ("d1", [(60, 11.5), (90, 11.5)], False),
               ("d2", [(-5, 11.5), (-35, 11.5)], False), ("town_d", [(30, -11.5), (70, -11.5)], True)]
    for cid, pts, run in walkers:
        a = D.show(cid, S1, S3, pts[0][0], pts[0][1], deck, yaw_to(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]))
        a.move(S1, pts, t1=S3, run=run, z=deck)
    D.sfx(0.0, "deep_impact", 2)
    D.sfx(0.0, "loop_city_rumble", dur=S3 + 0.1, gain_db=2)
    D.sfx(0.0, "amb_darkness", dur=S3 + 0.1, gain_db=4)
    D.sfx(0.0, "amb_wind", dur=S3 + 0.1, gain_db=-2)
    for k, wxx in enumerate(cm["wheels_x"]):          # dust behind every wheel on the camera side
        D.emit(0.0, S3, "dust", pos=(wxx - 12.0, -cm["wheel_y"] - 2, 2.0), rate=7, life=2.2, speed=7, spread=0.7,
               dir=(-1, -0.25, 0.45), gravity=-0.6, colors=["#e2c08d", "#d2a86a", "#c9a46c"], grow=4.0, alpha=0.5,
               size=2.2, max=40)
    for k, p in enumerate(cm["stacks"][:3]):
        D.emit(0.0, S5, "smoke", pos=p, rate=4, life=3.2, speed=6, spread=0.5, dir=(-0.8, 0, 1), gravity=-0.5,
               colors=["#5b5e66", "#6c6f78", "#4a4d55"], grow=3.5, alpha=0.55, size=1.6, max=24)
    D.shot(S1, S2, "dolly", "hook_city_vs_night", None, pos=(235.0, -215.0, 16.0), pos1=(205.0, -190.0, 24.0),
           tgt=(-160.0, 20.0, 95.0), tgt1=(-170.0, 10.0, 92.0), lens=18, lens1=19, ease="out",
           shakes=[(0.02, 0.8)])

    # ================================================================ S2 giant wheels -> moving wall
    t_cut2 = t_escape - 0.22
    wxx = cm["wheels_x"][1]
    D.shot(S2, t_cut2, "dolly", "giant_wheel", None, pos=(wxx + 34.0, -cm["wheel_y"] - 30.0, 4.0),
           pos1=(wxx + 24.0, -cm["wheel_y"] - 27.0, 5.5), tgt=(wxx - 2.0, -cm["wheel_y"], 15.0),
           tgt1=(wxx - 6.0, -cm["wheel_y"], 18.0), lens=17, lens1=18, punches=[(t_wheels, 0.06)])
    for cid, x_ in (("d3", wxx - 8), ("d4", wxx + 4), ("kid_b", wxx + 14)):   # people at the deck edge (scale)
        a = D.show(cid, S2, t_cut2, x_, -cm["size"][1] / 2 + 3.0, deck, 180)
        a.move(S2, [(x_, -cm["size"][1] / 2 + 3.0), (x_ - 10, -cm["size"][1] / 2 + 3.0)], t1=t_cut2, z=deck)
    D.sfx(t_wheels - 0.1, "tread_clank", -2)
    D.shot(t_cut2, S3, "dolly", "crane_to_darkness", None, pos=(70.0, -112.0, 118.0), pos1=(-30.0, -100.0, 104.0),
           tgt=(-210.0, 8.0, 70.0), tgt1=(-330.0, 0.0, 95.0), lens=20, lens1=22, ease="inout")
    D.sfx(t_darkness - 0.15, "whoosh", -6)

    # ================================================================ S3 the school never stops driving
    room = D.use_set("rolling_classroom")
    seats = room["marks"]["desks"]
    kids = ["kid_a", "kid_c", "kid_d", "kid_e", "d5", "d6"]
    t_bump = t_never + 0.05
    for k, (cid, (sx, sy, _)) in enumerate(zip(kids, seats)):
        a = D.show(cid, S3, S4)
        a.reset(S3)
        a.place(S3, sx, sy - 0.2, 2.45 - 2.0 * a.pr["legs"] * a.scale, 180.0)
        a.pose(S3, "write", e="step", llf=88, lrf=88)
        a.osc(S3, S4, "arf", 6, 3.0 + k * 0.4, phase=k)             # scribbling - nobody looks up
        a.expr(S3, ["neutral", "smile", "think", "neutral", "smile", "neutral"][k])
        a.hop(t_bump + 0.02 * k, 0.35, 0.22)                         # the whole class bounces ...
        a.expr(t_bump + 0.3, ["neutral", "smile", "neutral", "sleepy", "smile", "neutral"][k])   # ... and shrugs it off
    tch = D.show("teacher", S3, S4, CLS + 6.0, 12.5, 0.0, yaw_to(-0.6, -1))
    tch.reset(S3)
    tch.pose(S3, "point_fwd", e="step")
    tch.turn(S3 + 0.5, yaw_to(-1, 0.6), 0.3)
    tch.hop(t_bump, 0.3, 0.22)
    tch.expr(S3, "neutral")
    # world state: the bump moves loose objects (cups, books, globe, lamps)
    for k in range(3):
        st = D.objects[f"cup{k}"]
        z0 = st.spec["pivot"][2]
        st.drive(t_bump, t_bump + 0.6, lambda t, z0=z0, k=k: {
            "z": z0 + max(0.0, 1.4 * math.sin(min(math.pi, (t - t_bump) * 6.5 + k * 0.2))),
            "rx": 25 * math.sin((t - t_bump) * 14) * max(0.0, 1 - (t - t_bump) / 0.6)})
    for k in range(2):
        st = D.objects[f"books{k}"]
        z0 = st.spec["pivot"][2]
        st.drive(t_bump, t_bump + 0.5, lambda t, z0=z0: {"z": z0 + max(0.0, 0.9 * math.sin(min(math.pi, (t - t_bump) * 7)))})
    D.objects["globe"].drive(t_bump, t_bump + 1.2, lambda t: {"ry": 14 * math.sin((t - t_bump) * 11) *
                                                              max(0.0, 1 - (t - t_bump) / 1.2)})
    D.objects["globe"].drive(S3, S4, lambda t: {"rz": 30 * t})
    for k in range(2):
        D.objects[f"lamp{k}"].drive(S3, S4, lambda t, k=k: {
            "ry": 3 * math.sin(t * 2.2 + k) + (16 * math.sin((t - t_bump) * 6) * math.exp(-(t - t_bump) * 1.6)
                                               if t > t_bump else 0.0)})
    D.sfx(S3, "amb_classroom", dur=S4 - S3 + 0.2, gain_db=-2)
    D.sfx(S3, "loop_city_rumble", dur=S4 - S3 + 0.2, gain_db=-6)
    D.sfx(t_bump, "bump_rattle", 1)
    D.shot(S3, S4, "dolly", "class_windows", None, pos=(CLS + 16.0, 12.5, 10.5), pos1=(CLS + 14.5, 10.0, 10.0),
           tgt=(CLS - 6.0, -13.0, 6.5), tgt1=(CLS - 7.0, -14.0, 6.0), lens=19, lens1=20,
           shakes=[(t_bump, 1.6)], punches=[(t_bump, 0.05)])

    # ================================================================ S4 the boy drives the wrong way
    gar = cm["garage"]
    ramp_top = (x_rear - 1.0, 0.0, deck + 0.1)
    ramp_bot = (x_rear - 62.0, 0.0, 0.0)
    wall_front = wx0 + 0.6 * (S5 + 1.4)
    t_rv0, t_ramp, t_ground = S4 - 0.3, S4 + 0.9, S4 + 1.55
    # reaches the darkness during S5; with the rapid voice S5 is only ~1.4 s long, and the hide key must
    # come BEFORE the reappear key at S6 (else rover and boy stay invisible for the rest of the film)
    t_wall = max(t_ground + 0.3, min(S5 + 1.05, S6 - 0.55))
    pts_a = [(gar[0] + 6.0, 0.0, deck + 0.1), (gar[0] - 10.0, 0.0, deck + 0.1), ramp_top]
    rv.set(t_rv0, "step", vis=1.0)
    drive_path(D, "rover", t_rv0, t_ramp, pts_a, e="in")
    drive_path(D, "rover", t_ramp, t_ground, [ramp_top, ramp_bot], e="linear")
    far = [ramp_bot, (ramp_bot[0] - 40.0, -4.0, 0.0), (wall_front + 6.0, -10.0, 0.0), (wall_front - 30.0, -12.0, 0.0)]
    drive_path(D, "rover", t_ground, t_wall + 0.4, far, e="linear", ground_speed=40.0)
    rv.set(t_wall + 0.45, "step", vis=0.0)
    me.reset(S4)
    me.set(S4 - 0.3, "step", vis=1.0)
    me.follow(t_rv0, t_wall + 0.4, seat_fn(D, me, "rover"))
    me.pose(S4 - 0.3, "drive", e="step", llf=80, lrf=80)
    me.expr(S4 - 0.3, "happy")
    me.osc(t_ground, t_wall, "twist", 4, 1.5)                        # steering wiggle
    me.set(t_wall + 0.45, "step", vis=0.0)
    D.ui("tag", t_acc + 0.05, t_straight + 0.55, anchor=lambda t: D.obj_point("rover", t, (0, -1.0, 9.6)),
         text="WRONG WAY", icon="excl", color=RED, scale=0.85)
    D.sfx(t_acc + 0.05, "warning", -4)
    D.sfx(S4 - 0.25, "engine_start", -3)
    D.sfx(S4 + 0.2, "loop_rover", dur=t_wall - S4 + 0.3, gain_db=1)
    D.sfx(S4, "loop_city_rumble", dur=S6 - S4, gain_db=-1)
    D.sfx(S4, "amb_darkness", dur=S6 - S4, gain_db=2)
    D.sfx(t_ramp, "whoosh_short", -4)
    D.sfx(t_ground - 0.04, "impact", -6)
    D.emit(t_ground, t_wall, "dust", track=lambda t: D.obj_point("rover", t, (0, 5.0, 0.8)), rate=16, life=1.4,
           speed=3, spread=0.8, dir=(0.4, 0, 0.6), gravity=-0.4, colors=["#e2c08d", "#d2a86a"], grow=3.0, alpha=0.5,
           size=0.9, max=60)
    t_c4 = t_drove - 0.05
    D.shot(S4, t_c4, "track", "rover_exit", "rover", fn=lambda t: D.obj_point("rover", t),
           offset=(-13.0, -11.0, 5.0), offset1=(-15.0, -10.0, 6.5), look=(0, 0, 3.5), lens=24)
    D.shot(t_c4, S5, "track", "wrong_way_wide", "rover",
           fn=lambda t: D.obj_point("rover", t),
           offset=(16.0, -36.0, 9.0), offset1=(18.0, -28.0, 9.0), look=(-12.0, 0.0, 4.0), lens=19,
           # from the side: right after the ramp the city's ramp would cross the frame from behind
           punches=[(t_night1, 0.05)])

    # ================================================================ S5 everyone thought he was gone
    rail_x = x_rear + 3.2
    crowd = [("mom", -4.0), ("dad", 4.0), ("d6", -11.0), ("town_c", 12.0), ("d7", -18.0), ("kid_b", 18.5),
             ("town_a", 25.0)]
    for k, (cid, yy) in enumerate(crowd):
        a = D.show(cid, S5 - 0.02, S6, rail_x, yy, deck, -90.0)
        a.reset(S5 - 0.02)
        a.expr(S5, ["sad", "sad", "shocked", "sad", "surprised", "cry", "sad"][k])
    mom.pose(t_gone - 0.1, "shocked", dur=0.25)
    dad.pose(t_gone, "disappointed", dur=0.35)
    D.actor("kid_b").pose(t_gone + 0.1, "surprised", dur=0.2)
    D.actor("d7").pose(t_forever, "pray", dur=0.3)
    t_c5 = t_forever - 0.12
    faces_only = S6 - t_c5 < 0.9 or t_c5 - S5 < 0.9     # rapid voice: no 0.4 s shots, one readable shot
    if faces_only:
        t_c5 = S5
    else:
        D.shot(S5, t_c5, "dolly", "rail_watch", None, pos=(rail_x + 16.0, 0.0, deck + 11.0),
               pos1=(rail_x + 8.0, 6.0, deck + 8.0), tgt=(wall_front - 10.0, -8.0, 22.0), lens=24, lens1=30)
    D.sfx(t_wall - 0.25, "wall_cross", -3)
    D.sfx(t_gone, "gasp_crowd", -4)
    D.shot(t_c5, S6, "dolly", "rail_faces", None, pos=(rail_x - 24.0, 0.0, deck + 7.5),
           pos1=(rail_x - 19.0, 0.0, deck + 6.8), tgt=(rail_x, 0.0, deck + 4.4), lens=22, lens1=24)

    # ================================================================ S6 into the night -> second civilisation
    nc = D.use_set("night_city")
    nm = nc["marks"]
    n_front = nm["front"][0]
    t_c6 = t_disc - 0.12
    inside = t_c6 - S6 >= 1.0          # a drive-through-the-dark shot only when the narration leaves time
    if not inside:                     # (rapid voice: "Instead, he" is ~0.5 s -> cut straight to the reveal)
        t_c6 = S6
    # in the night set the rover comes from +x (the darkness behind him) and meets NOX head-on
    p_in = [(NX + 640.0, 8.0, 0.0), (NX + 470.0, 2.0, 0.0), (NX + 300.0, -18.0, 0.0), (n_front + 90.0, -70.0, 0.0),
            (n_front + 20.0, -98.0, 0.0)]
    t_arrive = S7 + 0.25
    rv.set(S6 - 0.02, "step", vis=1.0)
    drive_path(D, "rover", S6 - 0.02, t_arrive, p_in, e="out", ground_speed=40.0)
    me.set(S6 - 0.02, "step", vis=1.0)
    me.reset(S6 - 0.02)
    me.follow(S6 - 0.02, t_arrive, seat_fn(D, me, "rover"))
    me.pose(S6 - 0.02, "drive", e="step", llf=80, lrf=80)
    me.expr(S6, "scared")
    me.expr(t_thousands, "shocked")
    me.look_at_point(t_thousands, (NX + 40.0, 0.0, 60.0))
    D.emit(S6, t_c6 + 0.4, "mote", track=lambda t: D.obj_point("rover", t, (0, -6.0, 4.0)), rate=40, life=1.0,
           speed=6, spread=2.0, dir=(0, 0, 0.3), colors=["#9d4edd", "#7b2cff", "#c77dff"], glow=3.0, max=50)
    if inside:
        D.shot(S6, t_c6, "track", "inside_darkness", "rover", fn=lambda t: D.obj_point("rover", t),
               offset=(12.0, -12.0, 4.5), offset1=(13.0, -9.0, 4.0), look=(-6.0, 0.0, 3.0), lens=22)
    D.sfx(S6, "amb_darkness", dur=t_c6 - S6 + 0.3, gain_db=-2)
    D.sfx(S6, "loop_rover", dur=t_arrive - S6, gain_db=-2)
    D.sfx(t_c6 - 0.05, "reveal_swell", 1)
    D.sfx(t_c6, "amb_night_city", dur=S9 - t_c6, gain_db=2)
    D.shot(t_c6, S7, "dolly", "night_city_reveal", None, pos=(n_front + 120.0, -100.0, 14.0),
           pos1=(n_front + 165.0, -125.0, 46.0), tgt=(n_front + 20.0, -40.0, 18.0), tgt1=(NX - 20.0, 0.0, 50.0),
           lens=20, lens1=19, ease="inout")
    # life on the night city: people on the deck streets and at the front
    walkers_n = [("n0", (NX + 120, -22), (NX + 70, -22), False), ("n1", (NX + 40, -22), (NX + 90, -22), True),
                 ("n2", (NX + 100, 22), (NX + 40, 22), False), ("n3", (NX - 20, 22), (NX + 30, 22), False),
                 ("n4", (NX + 130, 4), (NX + 130, -14), False), ("n5", (NX + 60, -22), (NX + 10, -22), True)]
    for cid, a0, a1, run in walkers_n:
        a = D.show(cid, t_c6, S8 + 0.02, a0[0], a0[1], nm["deck"], yaw_to(a1[0] - a0[0], a1[1] - a0[1]))
        a.move(t_c6, [a0, a1], t1=S8, run=run, z=nm["deck"])

    # ================================================================ S7 they were running too ...
    t_c7 = t_not - 0.08
    # NOX keeps rolling (+x): the boy turns around and rides alongside, watching the treads
    side_y = -nm["size"][1] / 2 - 26.0
    rv_side = (n_front - 120.0, side_y, 0.0)
    rv.set(t_c7 - 0.02, "step", x=rv_side[0], y=rv_side[1], z=0.0, rz=yaw_to(1, 0), rx=0.0)
    for k in range(4):
        D.objects[f"rover_w{k}"].drive(t_c7, 1e9, lambda t, k=k: {"rx": -math.degrees(V * (t - t_c7) / 1.6)})
    me.follow(t_arrive + 0.01, t_c7 - 0.03, seat_fn(D, me, "rover"))
    me.follow(t_c7 - 0.02, S9, seat_fn(D, me, "rover"))
    me.expr(t_c7, "confused")
    me.set(t_c7, "step", hy=0.0)
    me.to(t_not + 0.35, 0.35, hy=-60.0, hp=-6.0)                     # looks back over his shoulder (-x)
    D.shot(S7, t_c7, "dolly", "treads_people", None, pos=(NX + 48.0, -108.0, nm["deck"] + 2.0),
           pos1=(NX + 34.0, -104.0, nm["deck"] + 4.0), tgt=(NX + 8.0, -nm["size"][1] / 2, nm["deck"] + 3.0),
           tgt1=(NX - 4.0, -nm["size"][1] / 2, nm["deck"] + 3.5), lens=20, lens1=21)   # people at the deck edge
    for k, cid in enumerate(("n6", "n7", "n8", "n9")):                # people at the deck edge look back nervously
        a = D.show(cid, S7, S9, NX + 25.0 - k * 9.0, -nm["size"][1] / 2 + 3.0, nm["deck"], 90.0)
        a.reset(S7)
        a.expr(S7, ["scared", "think", "scared", "surprised"][k])
        a.to(S7 + 0.4 + 0.1 * k, 0.3, hy=-55.0)
    D.sfx(S7 + 0.05, "tread_clank", 0)
    D.sfx(t_running, "loop_city_rumble", dur=S9 - t_running, gain_db=-3)
    D.shot(t_c7, S8, "track", "boy_looks_back", "me", fn=lambda t: me.head(t), offset=(5.0, -5.0, 2.6),
           offset1=(5.5, -3.0, 2.8), look=(-3.0, 2.0, -0.6), lens=24)
    D.sfx(t_night2 - 0.1, "riser", -5)

    # ================================================================ S8 ... but from the sun
    for k, cid in enumerate(("n6", "n7", "n8", "n9")):
        D.actor(cid).pose(t_sun + 0.05 + 0.05 * k, "shocked", dur=0.2)
        D.actor(cid).expr(t_sun, "scared")
    me.pose(t_sun + 0.1, "surprised", llf=80, lrf=80, dur=0.2)
    me.expr(t_sun, "shocked")
    D.sfx(t_sun - 0.05, "sun_flare", 2)
    D.sfx(t_sun, "bass_hit", -2)
    D.screen_fx("flash", t_sun + 0.25, t_sun + 0.5)
    D.overlays.append({"type": "grade", "t0": t_sun, "t1": S9, "warmth": 0.08, "bloom": 0.34, "sat": 1.2})
    D.shot(S8, S9, "dolly", "sun_rises", None, pos=(NX + 150.0, -165.0, 22.0), pos1=(NX + 170.0, -185.0, 30.0),
           tgt=(NX - 120.0, -20.0, 60.0), tgt1=(NX - 160.0, -10.0, 110.0), lens=18, lens1=17,
           shakes=[(t_sun + 0.3, 1.2)], punches=[(t_sun + 0.3, 0.06)])

    # ================================================================ S9 the planet: both run forever
    shell = D.objects["planet_shell"]
    shell.drive(S9, 1e9, lambda t: {"rz": 8.0 + 9.0 * (t - S9)})       # walls + cities circle together
    pc = np.array(D.use_set("planet")["marks"]["center"], float)
    R = D.use_set("planet")["marks"]["R"]
    D.shot(S9, END + 0.5, "dolly", "planet_pullout", None, pos=tuple(pc + np.array([40.0, -95.0, 40.0])),
           pos1=tuple(pc + np.array([10.0, -235.0, 150.0])), tgt=tuple(pc + np.array([-10.0, 40.0, 0.0])),
           tgt1=tuple(pc + np.array([0.0, 0.0, -5.0])), lens=30, lens1=32, ease="out")

    def city_pt(ang):
        a = math.radians(ang)
        return lambda t: D.obj_point("planet_shell", t, (math.cos(a) * (R + 9), math.sin(a) * (R + 9), 0.0))
    D.ui("tag", t_both + 0.25, END, anchor=city_pt(106.0), text="DAY CITY", icon="star", color=GOLD, scale=0.7)
    D.ui("tag", t_both + 0.55, END, anchor=city_pt(-74.0), text="NIGHT CITY", icon="star", color=CYAN, scale=0.7)
    D.sfx(S9 - 0.1, "planet_whoosh", -1)
    D.sfx(t_planet, "reveal_swell", -6)
    D.sfx(t_terrified, "deep_impact", -8)
