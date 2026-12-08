"""Direction script: "In this town, everything has a Battle Pass." (11 scenes, synced to the narration).

Everything here uses the reusable director API (inthistown/direct): actors, object world state,
camera shots, anchored game UI, particles, lighting moods, sound events.  Times come from the
narration words (D.find), so a new TTS take re-times the whole film automatically.
"""
from __future__ import annotations

import math

import numpy as np

from ...world import models_v5 as M
from ...world import sets_v5 as S
from ..actor import yaw_to
from ..core import ease

GOLD = [255, 210, 63]
MINT = [64, 255, 170]
RED = [255, 70, 90]

HOME = 1000.0           # set origins (sets_v5 defaults)
SCHOOL = 1400.0
HOSP = 1800.0


# ------------------------------------------------------------------ small reusable helpers
def path_len(pts):
    pts = np.asarray(pts, float)
    return np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])


def along(pts, cum, s):
    """Point and heading (yaw, front = -y) at arc length s of a polyline; heading is smoothed over
    +-0.9 studs so a vehicle turns softly at corners."""
    pts = np.asarray(pts, float)
    s = float(np.clip(s, 0, cum[-1]))

    def at(u):
        u = float(np.clip(u, 0, cum[-1]))
        i = int(np.clip(np.searchsorted(cum, u) - 1, 0, len(pts) - 2))
        k = (u - cum[i]) / max(1e-9, cum[i + 1] - cum[i])
        return pts[i] + (pts[i + 1] - pts[i]) * k
    p = at(s)
    a, b = at(s - 0.9), at(s + 0.9)
    d = b - a
    return p, yaw_to(d[0], d[1])


def lawn_lanes(x0, y0, w, d, start_right=False, lane=3.0):
    """Boustrophedon path over a lawn (lanes along y)."""
    xs = [x0 + 1.5 + k * lane for k in range(int((w - 1.0) // lane) + 1)]
    if start_right:
        xs = xs[::-1]
    pts = []
    for k, x in enumerate(xs):
        ya, yb = (y0 + 0.6, y0 + d - 0.6) if k % 2 == 0 else (y0 + d - 0.6, y0 + 0.6)
        pts += [(x, ya), (x, yb)]
    return pts


def unwrap(yaws):
    out = [yaws[0]]
    for y in yaws[1:]:
        out.append(out[-1] + ((y - out[-1] + 180) % 360 - 180))
    return out


def vehicle_path(D, oid, t0, t1, pts, e="inout", z=0.0):
    """Drive a dynamic object along a polyline from t0 to t1 (eased speed profile)."""
    cum = path_len(pts)
    st = D.objects[oid]
    prev = [None]

    def fn(t):
        k = ease(e, (t - t0) / max(1e-6, t1 - t0)) if e != "linear" else (t - t0) / max(1e-6, t1 - t0)
        p, yaw = along(pts, cum, k * cum[-1])
        if prev[0] is not None:
            yaw = prev[0] + ((yaw - prev[0] + 180) % 360 - 180)
        return {"x": float(p[0]), "y": float(p[1]), "z": z, "rz": yaw}
    st.drive(t0, t1, fn)
    end = fn(t1)
    st.set(t1 + 1e-3, "step", **end)
    start = fn(t0)
    st.set(t0, "step", **start)
    return fn


def wheels_const(D, parent, speed, x_of_t):
    for k in range(4):
        wid = f"{parent}_w{k}"
        if wid in D.objects:
            r = D.objects[wid].spec.get("radius", 1.15)
            D.objects[wid].drive(0, 1e9, lambda t, r=r: {"rx": math.degrees(x_of_t(t) / r)})


def badge(D, a, t0, t1, levels, premium=False, lift=1.1, **kw):
    return D.ui("level_badge", t0, t1, anchor=lambda t, a=a: a.head(t) + np.array([0, 0, lift]),
                levels=levels, premium=premium, **kw)


# ------------------------------------------------------------------ the film
def direct(D):
    W = D.find
    T_END = D.duration
    # ---- word marks (narration sync; V2 rapid-fire script, one continuous take)
    # "In this town, everything has a Battle Pass, so you need level five just to unlock breakfast and level
    #  ten to use the bathroom. Even at school, kids complete daily quests instead of homework, but this boy
    #  bought the Premium Battle Pass and instantly unlocked rich parents. He started grinding XP by mowing
    #  thousands of lawns until he unlocked a Lamborghini at level fifty and a golden mansion at level one
    #  hundred. He thought he'd finally completed life, but the next morning, a new season started, his level
    #  reset to one, and he woke up as a baby with one new quest: complete the tutorial."
    t_battle = W("battle")
    t_so = W("so")
    t_need, t_five, t_breakfast = W("need"), W("five"), W("breakfast")
    t_and_ten = W("and", after=t_breakfast)
    t_ten, t_bathroom = W("ten"), W("bathroom")
    t_even = W("even")
    t_school, t_daily, t_quests, t_homework = W("school"), W("daily"), W("quests"), W("homework")
    t_but1, t_premium, t_unlocked1, t_rich = W("but"), W("premium"), W("unlocked"), W("rich")
    t_he1 = W("he", after=t_rich)
    t_started, t_xp, t_mowing, t_thousands, t_lawns = W("started"), W("xp"), W("mowing"), W("thousands"), W("lawns")
    t_until = W("until")
    t_unlocked2 = W("unlocked", after=t_until)          # level-up 50 lands here
    t_lambo, t_lambo_end = W("lamborghini"), W("lamborghini", end=True)
    t_fifty = W("fifty")
    t_and_m = W("and", after=t_fifty)
    t_golden, t_mansion = W("golden"), W("mansion")
    t_hundred = W("hundred")
    t_he2 = W("he", after=t_hundred)
    t_thought, t_completed, t_life = W("thought"), W("completed"), W("life")
    t_but2 = W("but", after=t_life)
    t_morning, t_new, t_season, t_started2 = W("morning"), W("new"), W("season"), W("started", after=t_life)
    t_reset_lv, t_reset, t_one = W("level", after=t_started2), W("reset"), W("one", after=t_started2)
    t_and_woke = W("and", after=t_one)
    t_woke = W("woke")
    t_baby = W("baby")
    t_notif = W("one", after=t_baby)                    # "with one new quest:"
    t_head = W("quest", after=t_baby)
    t_complete, t_tutorial_end = W("complete", after=t_head), W("tutorial", end=True)
    # v1 names kept for the scene code below
    t_received = t_golden - 0.12
    t_fifty_at, t_hundred_at = t_until, t_and_m

    # scene boundaries: the narration has (almost) no pauses, so cuts land right before the first word of
    # the clause they illustrate
    S1, S2, S3, S4 = 0.0, t_so - 0.03, t_and_ten - 0.03, t_even - 0.03
    S5, S6, S7, S8 = t_but1 - 0.03, t_he1 - 0.03, t_until - 0.03, t_and_m - 0.03
    S9, S10, S11 = t_he2 - 0.03, t_but2 - 0.03, t_and_woke - 0.03

    # ---- locations / lighting moods
    D.location("town_day", "town", "day")
    D.location("town_golden", "town", "golden")
    D.location("kitchen", "home", "kitchen")
    D.location("classroom", "classroom", "classroom")
    D.location("hospital", "hospital", "hospital")
    D.loc(S1, "town_day")
    D.loc(S2, "kitchen")
    D.loc(S4, "classroom")
    D.loc(S5, "kitchen")
    D.loc(S6, "town_day")
    D.loc(S6 + 1.4, "town_day", blend_to="town_golden", b0=S6 + 1.4, b1=S7)      # time-lapse: day -> evening
    D.loc(S7, "town_golden")
    D.loc(S10, "town_day")
    D.loc(S11, "hospital")

    # ---- cast
    cast = D.setup_cast(["me", "mom", "dad", "teacher", "kid_a", "kid_b", "kid_c", "kid_d", "kid_e",
                         "town_a", "town_b", "town_c", "town_d", "town_e", "kid_f",
                         {"id": "me_baby"}, {"id": "nurse", "held_items": ["clipboard"]},
                         {"id": "doctor_v5", "held_items": ["clipboard"]}])
    me = D.actor("me")
    for c in D.cast:
        if c["id"] == "me":
            c["held_items"] = ["phone", "pencil"]

    # ---- dynamic objects added by this film
    for o in M.supercar("car", 116.0, 4.2, 90, roof=False):
        D.add_object(o)
    for o in M.mower("mower", 1.5, 17.0, 180):
        D.add_object(o)
    bg_cars = []
    for k, (y, yaw, col, x0, v) in enumerate(((-4.0, 90, "#3498db", -120.0, 17.0), (4.0, -90, "#e67e22", 240.0, 14.0),
                                              (-4.0, 90, "#ecf0f1", 60.0, 15.0))):
        for o in M.car_dynamic(f"bgcar{k}", x0, y, yaw, col):
            D.add_object(o)
        bg_cars.append((f"bgcar{k}", y, yaw, x0, v))
    car_st = D.objects["car"]
    car_st.set(0, "step", vis=0.0)
    D.objects["mower"].set(0, "step", vis=0.0)

    # background traffic: constant loops along the main road (wheels turn with the distance)
    for (oid, y, yaw, x0, v) in bg_cars:
        sgn = 1 if yaw == 90 else -1

        def xf(t, x0=x0, v=v, sgn=sgn):
            return -140.0 + ((x0 + 140.0) + sgn * v * t) % 420.0
        D.objects[oid].drive(0, 1e9, lambda t, xf=xf: {"x": xf(t)})
        wheels_const(D, oid, v, lambda t, v=v: v * t)

    # spinning baby mobile (background motion in the nursery)
    D.objects["mobile"].drive(0, 1e9, lambda t: {"rz": t * 40.0})
    # chandelier: hidden until the parents become rich
    D.objects["chandelier"].set(0, "step", vis=0.0)

    # =========================================================== persistent HUD: battle pass bar
    t_lv100 = t_hundred - 0.3          # "...at level ONE hundred": the bar hits 100 with the number
    lv_keys = [(0.0, 3, 0.35), (t_quests - 0.2, 3, 0.35), (t_homework + 0.05, 4, 0.25), (S6 + 0.1, 4, 0.25),
               (t_mowing, 12, 0.4), (t_thousands + 0.1, 23, 0.3), (t_lawns, 37, 0.5),
               (S7 - 0.02, 49, 0.9), (t_unlocked2, 50, 0.05), (t_lambo_end, 50, 0.4), (t_lv100 - 0.15, 99, 0.6),
               (t_lv100, 100, 1.0)]
    levelups = [t_homework + 0.05, t_mowing, t_thousands + 0.1, t_lawns, t_unlocked2, t_lv100]
    D.ui("xp_bar", 0.25, t_reset_lv - 0.1, keys=lv_keys, levelups=levelups, premium_t=t_premium + 0.12,
         title="BATTLE PASS")
    D.sfx(0.25, "ui_whoosh")

    # =========================================================== S1 hook: town with level badges
    me.set(0, "step", vis=1.0)
    me.place(0, -74, 12.5, 0, 90)
    me.move(0.0, [(-74, 12.5), (-58, 12.5)], t1=S2 - 0.05)
    me.expr(0, "happy")
    walkers = [("town_a", [(-40, -12), (-104, -12)], True, 37), ("town_b", [(-95, 30), (-70, 40)], False, 12),
               ("town_c", [(-62, 46), (-88, 26)], False, 88), ("town_d", [(-50, 13), (-36, 13)], False, 64),
               ("kid_f", [(-88, 13), (-80, 13)], False, 5), ("town_e", [(-70, 24), (-66, 31)], False, 21)]
    for k, (cid, pts, run, lv) in enumerate(walkers):
        a = D.show(cid, 0, S2, *pts[0], 0, yaw_to(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]))
        a.move(0.0, pts, t1=S2 + 0.5, run=run)
        a.expr(0, ["happy", "smile", "smug", "determined", "grin", "smile"][k])
        badge(D, a, 0.35 + 0.12 * k, S2, [(0, lv)], premium=lv > 60, ref_pps=26)
        D.sfx(0.35 + 0.12 * k, f"xp_pop_{k % 4}", -6, min_gap=0.05)
    badge(D, me, 1.05, S2, [(0, 3)], color=MINT, ref_pps=26)
    D.sfx(1.05, "ui_pop")
    D.sfx(0.0, "amb_city", dur=S2 + 0.2)
    D.sfx(0.0, "amb_birds", dur=S2 + 0.2, gain_db=-4)
    D.shot(S1, S2, "dolly", "hook_swoop", "me", pos=(-30, -66, 58), pos1=(-52, -4, 8.2),
           tgt=(-82, 34, 2), tgt1=(-62, 12.5, 4.6), lens=22, lens1=30, ease="inout")

    # =========================================================== S2 kitchen: breakfast needs level 5
    fr_handle = np.array(D.use_set("home")["marks"]["fridge_handle"])
    lock_pt = np.array(D.objects["fridge_lock"].spec["pivot"])
    me.reset(S2)
    me.place(S2, HOME - 8.0, 1.5, 0, yaw_to(-1, 1))
    stand = me.reach_spot(fr_handle, 180.0, "r")
    me.move(S2 + 0.05, [(HOME - 8.0, 1.5), (HOME - 13.0, 4.5), stand], t1=t_five - 0.05)
    me.set(t_five - 0.05, "step", yaw=180.0)
    me.expr(S2, "happy")
    t_touch = t_five + 0.42
    me.reach(t_five + 0.05, t_touch, fr_handle + np.array([0, -0.15, 0]), "r", hold=0.5, release=0.25,
             label="fridge_handle")
    me.shake(t_touch, t_touch + 0.45, 5, 10)
    D.objects["fridge_lock"].drive(t_touch, t_touch + 0.5, lambda t: {"rz": 14 * math.sin((t - t_touch) * 50) *
                                                                       (1 - (t - t_touch) / 0.5)})
    D.objects["fridge_door"].drive(t_touch, t_touch + 0.45, lambda t: {"rz": -1.5 * abs(math.sin((t - t_touch) * 25))})
    D.sfx(t_touch, "lock_rattle")
    D.ui("lock_tag", t_need + 0.1, S3, anchor=lock_pt + np.array([0, 0, 1.6]), text="LV 5 REQUIRED",
         deny=[t_touch + 0.08], deny_text="ACCESS DENIED", scale=0.95)
    D.sfx(t_need + 0.1, "ui_pop")
    D.sfx(t_touch + 0.08, "access_denied")
    # the lock zaps back: sparks, jolt, comedy boing
    t_zap = t_touch + 0.5
    D.emit(t_zap, t_zap + 0.12, "spark", pos=fr_handle + np.array([0, -0.4, 0]), rate=200, life=0.35, speed=7,
           spread=1.4, gravity=12, colors=["#fff59d", "#4dd0ff"], burst=True)
    D.sfx(t_zap, "error_buzz", -2)
    D.sfx(t_zap + 0.06, "comedy_boing", -1)
    me.hop(t_zap, 0.7, 0.32)
    me.pose(t_zap + 0.12, "shocked", e="out")
    me.expr(t_zap, "shocked")
    me.turn(t_zap + 0.3, yaw_to(8.0, -3.5), 0.25)
    me.pose(S3 - 0.1, "disappointed", dur=0.3)
    me.expr(t_zap + 0.55, "sad")
    D.ui("tag", t_breakfast - 0.05, S3, anchor=np.array([HOME - 13.6, 12.0, 9.4]), text="BREAKFAST", icon="lock",
         color=RED, scale=0.8)
    D.sfx(t_breakfast - 0.05, "ui_pop", -3)
    D.sfx(S2, "amb_room", dur=S4 - S2 + 0.2)
    D.shot(S2, t_five + 0.25, "dolly", "kitchen_wide", "me", pos=(HOME - 1.0, -9.0, 8.5), pos1=(HOME - 3.0, -6.5, 8.0),
           tgt=(HOME - 13.0, 7.5, 4.5), tgt1=(HOME - 16.0, 8.5, 4.6), lens=24, lens1=26)
    D.shot(t_five + 0.25, S3, "dolly", "fridge_close", "me", pos=(HOME - 8.0, 0.0, 6.8), pos1=(HOME - 8.8, 0.8, 6.5),
           tgt=(HOME - 17.0, 8.6, 5.0), lens=26, lens1=28, punches=[(t_touch + 0.08, 0.08), (t_zap, 0.12)],
           shakes=[(t_zap, 1.0)])

    # =========================================================== S3 bathroom: level 10
    bh = np.array(D.use_set("home")["marks"]["bath_handle"])
    block = np.array(D.objects["bath_lock"].spec["pivot"])
    me.reset(S3)
    me.place(S3, HOME + 7.0, -2.0, 0, yaw_to(1, 1))
    spot = me.reach_spot(bh, 180.0, "r")
    t_arrive = S3 + 0.55
    me.move(S3, [(HOME + 7.0, -2.0), (HOME + 12.5, 4.0), spot], t1=t_arrive, run=True)
    me.set(t_arrive, "step", yaw=180.0)
    me.pose(t_arrive, "stand", dur=0.1)
    me.expr(S3, "desperate")
    t_grab = t_arrive + 0.22
    me.reach(t_arrive, t_grab, bh + np.array([0, -0.2, 0]), "r", hold=0.55, release=0.2, label="bath_handle")
    me.shake(t_grab, t_grab + 0.5, 7, 11)
    D.objects["bath_handle"].drive(t_grab, t_grab + 0.55, lambda t: {"ry": -28 * abs(math.sin((t - t_grab) * 22))})
    D.objects["bath_lock"].drive(t_grab, t_grab + 0.55, lambda t: {"rz": 12 * math.sin((t - t_grab) * 48)})
    D.sfx(t_grab, "door_handle")
    D.ui("lock_tag", S3 + 0.05, S4, anchor=block + np.array([0, 0, 2.2]), text="LV 10 REQUIRED",
         deny=[t_grab + 0.15], deny_text="LEVEL TOO LOW", scale=0.95)
    D.sfx(S3 + 0.05, "ui_pop")
    D.sfx(t_grab + 0.15, "access_denied", -1)
    t_turn = t_grab + 0.75
    me.turn(t_turn, yaw_to(0.3, -1), 0.3)
    me.potty_dance(t_turn, S4 + 0.1)
    me.pose(t_turn + 0.15, "pray", e="out")
    me.expr(t_turn, "scared")
    D.sfx(t_turn + 0.05, "comedy_slide", -4)
    D.shot(S3, t_turn - 0.05, "dolly", "bath_side", "me", pos=(HOME + 21.2, 3.0, 7.2), pos1=(HOME + 20.8, 4.0, 6.8),
           tgt=(HOME + 16.8, 13.0, 4.6), lens=24)
    D.shot(t_turn - 0.05, S4, "dolly", "bath_front", "me", pos=(HOME + 18.0, 2.5, 4.3), pos1=(HOME + 18.0, 3.6, 4.3),
           tgt=(HOME + 17.4, 12.0, 5.3), lens=26, punches=[(t_turn, 0.06)])

    # =========================================================== S4 classroom: daily quests
    room = D.use_set("classroom")
    seats = room["marks"]["desks"]
    kids = ["kid_a", "kid_b", "kid_c", "kid_d", "me", "kid_e"]
    t_s4_end = S5
    me.reset(S4)
    for cid, (sx, sy, _) in zip(kids, seats):
        a = D.actor(cid)
        if cid != "me":
            D.show(cid, S4, S5)
        a.place(S4, sx, sy - 0.2, 2.45 - 2.0 * a.pr["legs"] * a.scale, 180.0)
        a.pose(S4, "write", e="step", llf=88, lrf=88)
        a.expr(S4, "determined")
        a.osc(S4, S5, "arf", 6, 3.0 + 0.3 * len(cid), fade=0.1)              # scribbling
    me.set(S4, "step", held=2)
    me.set(S5, "step", held=0)
    teacher = D.show("teacher", S4, S5, SCHOOL + 7.0, 13.0, 0, yaw_to(-0.6, -1))
    teacher.pose(S4, "point_fwd", e="step")
    teacher.turn(S4 + 0.45, yaw_to(-1, 0.6), 0.3)
    teacher.pose(S4 + 0.35, "point_fwd", arf=120)
    teacher.expr(S4, "smile")
    board = np.array(room["marks"]["board"])
    q_done = [t_quests + 0.02, t_quests + 0.42, t_homework + 0.05]
    D.ui("quest_board", S4 + 0.35, S5, anchor=board + np.array([0, -0.6, -0.6]), ref_pps=46, scale=0.95,
         quests=[{"text": "Answer 3 questions", "icon": "book", "done_t": q_done[0], "xp": 50},
                 {"text": "Run 5 laps", "icon": "run", "done_t": q_done[1], "xp": 80},
                 {"text": "Complete 1 test", "icon": "test", "done_t": q_done[2], "xp": 120}])
    D.sfx(S4 + 0.35, "ui_open")
    # quest 1: kid_a raises a hand; quest 2: kid_d jogs on the spot; quest 3: me finishes the test
    ka, kd = D.actor("kid_a"), D.actor("kid_d")
    ka.pose(q_done[0] - 0.25, "raise_hand", llf=88, lrf=88, e="back")
    ka.expr(q_done[0] - 0.25, "happy")
    ka.pose(S5 - 0.05, "cheer", llf=88, lrf=88)
    kd.place(q_done[1] - 0.45, seats[3][0] + 6.0, seats[3][1] + 0.5, 0.0, 180.0)     # steps into the aisle
    kd.pose(q_done[1] - 0.45, "stand", e="step")
    for k_ in (("llf", 0.0), ("lrf", math.pi)):
        kd.osc(q_done[1] - 0.4, S5, k_[0], 45, 3.6, k_[1])
    kd.osc(q_done[1] - 0.4, S5, "alf", 40, 3.6, math.pi)
    kd.osc(q_done[1] - 0.4, S5, "arf", 40, 3.6, 0.0)
    kd.osc(q_done[1] - 0.4, S5, "z", 0.25, 7.2)
    kd.expr(q_done[1] - 0.4, "grin")
    me.expr(q_done[2], "happy")
    me.pose(q_done[2] + 0.1, "fist_pump", llf=88, lrf=88, e="back")
    xp_txt = ["+50 XP", "+80 XP", "+120 XP"]
    for k, (t, a) in enumerate(zip(q_done, (ka, kd, me))):
        D.ui("xp_pop", t, t + 0.9, anchor=lambda tt, a=a: a.head(tt) + np.array([0, 0, 1.4]), text=xp_txt[k],
             color=MINT)
        D.sfx(t, "quest_complete" if k == 2 else f"xp_pop_{k}", -2 if k == 2 else 0)
        D.emit(t, t + 0.25, "gem", track=lambda tt, a=a: a.head(tt) + np.array([0, 0, 0.6]), rate=40, life=0.8,
               speed=5, spread=0.8, dir=(0, 0, 1), colors=["#40ffaa", "#3dd5ff"])
    D.sfx(t_homework + 0.15, "level_up", -5)
    D.sfx(S4, "amb_classroom", dur=S5 - S4 + 0.2)
    D.shot(S4, t_quests - 0.3, "dolly", "class_wide", lambda t: board, pos=(SCHOOL + 1.0, -16.8, 12.8),
           pos1=(SCHOOL + 0.5, -14.0, 11.8), tgt=(SCHOOL, 10.0, 6.2), tgt1=(SCHOOL, 12.0, 6.8), lens=22, lens1=23)
    D.shot(t_quests - 0.3, S5, "dolly", "class_front", "kid_d", pos=(SCHOOL + 17.0, 9.0, 8.5),
           pos1=(SCHOOL + 16.0, 8.0, 8.2), tgt=(SCHOOL + 1.0, -8.5, 3.8), tgt1=(SCHOOL + 1.5, -8.0, 3.8), lens=24,
           lens1=26, punches=[(q_done[2], 0.07)])

    # =========================================================== S5 premium pass -> rich parents
    me.reset(S5)
    me.place(S5, HOME + 7.5, -8.0, 0, -10.0)
    me.pose(S5, "phone", e="step")
    me.set(S5, "step", held=1)
    me.expr(S5, "think")
    t_press = t_premium + 0.1
    me.osc(t_press - 0.12, t_press + 0.1, "arf", 8, 4.5)
    me.expr(t_press + 0.1, "surprised")
    t_cheer = t_press + 0.55
    me.pose(t_cheer, "fist_pump", e="back")
    me.set(t_cheer, "step", held=0)
    me.expr(t_cheer, "grin")
    D.ui("purchase", S5 + 0.12, t_unlocked1 - 0.25, press_t=t_press, price="BUY  950", done_text="PREMIUM!",
         subtitle="BATTLE PASS", y=0.36)
    D.sfx(S5 + 0.12, "ui_open")
    D.sfx(t_press, "ui_click")
    D.sfx(t_press + 0.02, "purchase")
    D.sfx(t_press + 0.1, "premium_unlock", -1)
    D.emit(t_press + 0.05, t_press + 0.6, "sparkle", track=lambda t: me.chest(t) + np.array([0.6, -1.6, 0.6]), rate=60,
           life=0.7, speed=4, spread=1.2, colors=["#ffd23f", "#fff3b0"])
    D.shot(S5, t_unlocked1 - 0.22, "dolly", "phone_buy", "me", pos=(HOME + 7.0, -19.5, 7.6),
           pos1=(HOME + 7.2, -17.0, 7.2), tgt=(HOME + 7.5, -8.0, 6.4), lens=32, lens1=34,
           punches=[(t_press, 0.1)])
    # parents transform: a glowing band sweeps up their bodies (outfit -> gold), accessories pop in
    mom = D.show("mom", S5, S6, HOME - 7.5, -7.5, 0, 6.0)
    dad = D.show("dad", S5, S6, HOME + 0.5, -7.5, 0, -6.0)
    me.set(t_unlocked1 - 0.22, "step", yaw=-60.0)
    me.place(t_unlocked1 - 0.22, HOME + 6.5, -10.5, 0, -55.0)
    me.pose(t_unlocked1 - 0.22, "cheer", e="step")
    me.expr(t_unlocked1 - 0.22, "money")
    for a, dt in ((mom, 0.0), (dad, 0.12)):
        a.pose(S5, "stand", e="step")
        a.expr(S5, "neutral")
        tb = t_unlocked1 + 0.05 + dt
        a.set(tb, "linear", sweep=0.0)
        a.set(tb + 0.75, "inout", sweep=1.0)
        a.set(t_rich + 0.12 + dt, "linear", reveal=0.0)
        a.set(t_rich + 0.75 + dt, "out", reveal=1.3)
        a.expr(tb, "surprised")
        a.pose(tb + 0.1, "surprised", dur=0.25)
        a.osc(tb, tb + 0.8, "hover", 0.0, 1.0, bias=0.35, fade=0.2)       # lifted a little by the magic
        a.expr(t_rich + 0.7 + dt, "money")
        D.emit(tb, tb + 0.8, "sparkle", track=lambda t, a=a: a.chest(t), rate=70, life=0.7, speed=3.5, spread=1.6,
               colors=["#ffd23f", "#fff3b0", "#ffe58a"])
    mom.pose(t_rich + 0.75, "hands_hips", e="back")
    dad.pose(t_rich + 0.8, "arms_crossed", e="back")
    dad.expr(t_rich + 0.9, "smug")
    D.sfx(t_unlocked1 + 0.05, "transform_whoosh")
    D.sfx(t_rich + 0.15, "coins")
    D.sfx(t_rich + 0.75, "success_short", -2)
    ch = D.objects["chandelier"]
    z_ch = ch.spec["pivot"][2]
    ch.set(t_rich + 0.25, "step", vis=1.0, z=z_ch + 7.0)
    ch.set(t_rich + 0.55, "bounce", z=z_ch)
    D.sfx(t_rich + 0.55, "ding", -6)
    D.emit(t_rich + 0.15, t_rich + 0.3, "coin", pos=(HOME - 3.5, -6.0, 11.0), rate=200, life=1.2, speed=6, spread=1.6,
           gravity=22, floor=0.15, colors=["#ffd23f"], burst=True)
    D.glow(t_unlocked1 + 0.1, S6, (1.0, 0.82, 0.45), 4500)
    D.ui("tag", t_rich + 0.45, S6, anchor=np.array([HOME - 3.5, -7.5, 9.7]), text="RICH PARENTS", icon="crown",
         color=GOLD, scale=0.9)
    D.sfx(t_rich + 0.45, "ui_pop")
    D.overlays.append({"type": "grade", "t0": t_rich, "t1": S6, "warmth": 0.06, "bloom": 0.3})
    D.shot(t_unlocked1 - 0.22, S6, "dolly", "parents_rich", "mom", pos=(HOME - 3.5, -29.0, 7.5),
           pos1=(HOME - 3.5, -24.0, 6.8), tgt=(HOME - 3.5, -6.0, 5.6), tgt1=(HOME - 3.5, -6.0, 5.8), lens=28,
           lens1=30, punches=[(t_rich + 0.15, 0.06)])
    D.sfx(S5, "amb_room", dur=S6 - S5 + 0.2)

    # =========================================================== S6 mowing lawns (time-lapse)
    lawn = {o["id"]: o for o in D.use_set("town")["objects"] if o["id"].startswith("lawn")}
    mw = D.objects["mower"]
    mw.set(S6, "step", vis=1.0)
    L1, L2, L3 = lawn["lawn1"], lawn["lawn2"], lawn["lawn3"]

    def lawn_box(o):
        xs = [p[0] for p in o["tiles"]]
        ys = [p[1] for p in o["tiles"]]
        t = o["tile"] / 2
        return min(xs) - t, min(ys) - t, max(xs) - min(xs) + 2 * t, max(ys) - min(ys) + 2 * t
    x1, y1, w1, d1 = lawn_box(L1)
    p1 = lawn_lanes(x1, y1, w1, d1)
    cum1 = path_len(p1)
    t_fast = t_mowing - 0.02                     # time-lapse starts on "mowing"
    s_slow = 7.5 * (t_fast - S6 - 0.175)         # real-time part: walking speed
    t_l1_end = t_thousands + 0.42
    v_fast = (cum1[-1] - s_slow) / (t_l1_end - t_fast)

    def mower_s(t):
        u = t - S6                                  # soft start (accelerates over 0.35 s), then steady
        if t <= t_fast:
            return 7.5 * u * u / 0.7 if u < 0.35 else 7.5 * (u - 0.175)
        return s_slow + v_fast * (t - t_fast)
    x3, y3, w3, d3 = lawn_box(L3)
    p3 = lawn_lanes(x3, y3, w3, d3, start_right=True)
    cum3 = path_len(p3)
    t_l3 = t_l1_end + 0.02
    v3 = cum3[-1] / (S7 - 0.05 - t_l3)
    prevyaw = [None]

    def mower_fn(t):
        if t < t_l3:
            p, yaw = along(p1, cum1, max(0.0, mower_s(t)))
        else:
            p, yaw = along(p3, cum3, v3 * (t - t_l3))
        return {"x": float(p[0]), "y": float(p[1]), "z": 0.0, "rz": yaw}
    mw.drive(S6, S7, mower_fn)
    mw.set(S7, "step", vis=0.0)
    D.mow("lawn1", "mower", S6, t_l3 - 0.01)
    D.mow("lawn3", "mower", t_l3, S7)
    # lawn2 (and lawn0) were mowed off-screen during the time jump between the two time-lapse shots
    for lid in ("lawn2", "lawn0"):
        spec = D.objects[lid].spec
        spec["cut_t"] = [round(t_l3 + 0.0005 * k, 4) for k in range(len(spec["cut_t"]))]
    # wheels of the mower turn with its travelled distance
    D.spin_wheels("mower", S6, S7)
    # the boy pushes: rigidly attached behind the grip, hands on the handle
    grip_off = 4.55

    def push(t):
        c = mower_fn(t)
        a = math.radians(c["rz"])
        dx, dy = -math.sin(a) * grip_off, math.cos(a) * grip_off      # local +y behind the mower
        return (c["x"] + dx, c["y"] + dy, 0.0, c["rz"])
    me.reset(S6)
    me.place(S6, *push(S6))
    me.follow(S6, S7 - 0.06, push)
    me.pose(S6, "mow", e="step", alf=100, alo=-7, arf=100, aro=-7, lean=8)
    me.hands_busy(S6, S7)
    me.expr(S6, "determined")
    me.osc(S6, t_fast, "llf", 30, 1.3)
    me.osc(S6, t_fast, "lrf", 30, 1.3, math.pi)
    me.osc(t_fast, S7 - 0.06, "llf", 38, 7.0)
    me.osc(t_fast, S7 - 0.06, "lrf", 38, 7.0, math.pi)
    me.expr(t_thousands + 0.2, "grin")
    deck = lambda t: np.array([mower_fn(t)["x"], mower_fn(t)["y"], 0.6])
    D.emit(S6 + 0.2, S7 - 0.1, "clip", track=deck, rate=55, life=0.7, speed=4, spread=1.4, gravity=18, floor=0.4,
           dir=(0, 0, 1), colors=["#6fd04f", "#4fbf4f", "#9be27a"], max=150)
    # XP gems from the mower fly into the battle pass bar (screen-anchored target per shot)
    for k, tt in enumerate((S6 + 0.45, S6 + 0.95, t_fast + 0.2, t_fast + 0.6, t_l3 + 0.15, t_l3 + 0.5)):
        tgt = D.screen_point(tt + 0.6, 300, 230, 22.0 if tt < t_fast else 40.0)
        D.emit(tt, tt + 0.18, "gem", track=lambda t: deck(t) + np.array([0, 0, 2.5]), rate=45, life=0.75, speed=5,
               spread=0.9, attract=[round(float(v), 3) for v in tgt], colors=["#40ffaa", "#3dd5ff"])
        D.sfx(tt, f"xp_pop_{k % 4}", -4, min_gap=0.1)
        D.ui("xp_pop", tt, tt + 0.7, anchor=lambda t: deck(t) + np.array([0, 0, 6.5]),
             text=["+25 XP", "+25 XP", "+400 XP", "+400 XP", "+900 XP", "+900 XP"][k], color=MINT,
             scale=0.9 if tt < t_fast else 0.75)
    for tt in levelups[1:4]:
        D.sfx(tt, "level_up", -8, min_gap=0.2)
    D.sfx(S6, "loop_mower", dur=S7 - S6, fade=0.08)
    D.sfx(S6, "amb_birds", dur=S7 - S6 + 0.2)
    D.ui("tag", t_thousands - 0.1, S7 - 0.05, anchor=lambda t: np.array([42.0, 30.0, 16.0]), text="LAWNS MOWED: 1,000",
         icon="mower", color=MINT, scale=0.75)
    D.sfx(t_thousands - 0.1, "ui_pop", -3)
    track = lambda t: np.array([mower_fn(t)["x"], mower_fn(t)["y"], 0.0])
    D.shot(S6, t_fast, "track", "mow_track", "me", fn=track, offset=(10.5, 3.0, 5.6), offset1=(9.5, 2.0, 5.2),
           look=(0, -2.6, 3.0), lens=26)
    D.shot(t_fast, t_l3, "dolly", "timelapse_1", "me", pos=(16.0, -14.0, 34.0), pos1=(19.0, -12.0, 36.0),
           tgt=(13.0, 27.0, 0.0), tgt1=(16.0, 27.0, 0.0), lens=22)
    D.shot(t_l3, S7, "dolly", "timelapse_2", "me", pos=(66.0, -12.0, 34.0), pos1=(69.0, -10.0, 35.0),
           tgt=(62.0, 27.0, 0.0), tgt1=(64.0, 27.0, 0.0), lens=22)
    D.overlays.append({"type": "grade", "t0": t_fast, "t1": S7, "sat": 1.22, "bloom": 0.26})

    # =========================================================== S7 level 50: supercar
    me.reset(S7)
    me.place(S7, 104.0, 12.5, 0, 90.0)
    me.pose(S7, "stand", e="step")
    me.expr(S7, "happy")
    # "until he UNLOCKED a LAMBORGHINI at level fifty": level-up on "unlocked", the car lands on "Lamborghini"
    me.pose(t_unlocked2 + 0.05, "cheer", e="back")
    me.expr(t_unlocked2, "laugh")
    me.hop(t_unlocked2 + 0.05, 1.0, 0.36)
    D.ui("level_up", t_unlocked2 - 0.05, t_lambo + 0.15, level=50, color=MINT, y=0.34)
    D.sfx(t_unlocked2 - 0.05, "level_up")
    D.emit(t_unlocked2, t_unlocked2 + 0.2, "confetti", track=lambda t: me.head(t) + np.array([0, 0, 2.0]), rate=160,
           life=1.1, speed=7, spread=1.5, gravity=14, colors=["#40ffaa", "#3dd5ff", "#ffd23f", "#ff5c8a"], burst=True)
    t_land = t_lambo + 0.02
    t_drop0 = t_land - 0.28
    car_st.set(t_drop0, "step", vis=1.0, z=34.0)
    car_st.set(t_land, "in", z=0.0)
    car_st.set(t_land, "step", sz=0.82, sx=1.06, sy=1.06)
    car_st.set(t_land + 0.22, "elastic", sz=1.0, sx=1.0, sy=1.0)
    D.sfx(t_drop0, "whoosh", -4)
    D.sfx(t_land, "reward_impact")
    D.sfx(t_land + 0.04, "legendary", -2)
    D.emit(t_land, t_land + 0.1, "sparkle", pos=(116.0, 4.2, 0.6), rate=400, life=0.9, speed=10, spread=1.8,
           gravity=6, colors=["#ffffff", "#ffd23f"], burst=True, dir=(0, 0, 0.4))
    D.emit(t_land, t_fifty + 0.4, "sparkle", pos=(116.0, 4.2, 3.0), rate=40, life=1.0, speed=3, spread=2.2,
           colors=["#ffd23f", "#fff3b0"])
    D.glow(t_land, S8, (1.0, 0.86, 0.5), 3500)
    D.ui("reward", t_land + 0.06, S8 + 0.25, title="LEVEL 50 REWARD", rarity="LEGENDARY",
         name="SUPERCAR", color=GOLD, y=0.27)
    # walk to the car while it lands, doors swing up, jump in, doors close, drive off on "fifty"
    door_side = (118.6, 9.6)
    me.move(t_unlocked2 + 0.4, [(104.0, 12.5), (112.0, 11.5), door_side], t1=t_lambo_end + 0.05, run=True)
    me.expr(t_land, "money")
    t_doors = t_land + 0.05
    t_jump = t_lambo_end + 0.08
    t_seat = t_jump + 0.3
    for side in ("L", "R"):
        st = D.objects[f"car_door{side}"]
        st.set(t_doors, "linear", rx=0.0)
        st.set(t_doors + 0.3, "back", rx=68.0)
        st.set(t_seat, "linear", rx=68.0)
        st.set(t_seat + 0.25, "out", rx=0.0)
    D.sfx(t_doors, "whoosh_short", -3)
    me.hop(t_jump, 1.6, 0.3)

    def seat(t):
        R, T = D.obj_matrix("car", t)
        p = R @ np.array([1.3, 0.9, 0.0]) + T
        return (float(p[0]), float(p[1]), float(p[2]) + 2.3 - 2.0 * me.pr["legs"] * me.scale + 0.45,
                D.objects["car"].at(t)["rz"])
    me.follow(t_seat, S9 - 0.02, seat)
    me.pose(t_seat, "drive", llf=80, lrf=80, e="out")
    me.expr(t_seat, "grin")
    t_go = t_seat + 0.2
    vehicle_path(D, "car", t_go, S8 + 0.85, [(116.0, 4.2), (147.0, 4.2)], e="inout")
    D.spin_wheels("car", t_go, S8 + 0.9)
    D.sfx(t_seat, "engine_start", -2)
    D.sfx(t_go + 0.05, "engine_rev")
    D.sfx(S7, "amb_city", dur=S9 - S7 + 0.2, gain_db=-2)
    D.shot(S7, t_go + 0.05, "orbit", "car_orbit", "car", center=(116.0, 4.2, 0.0), r=17.0, r1=15.0,
           a0=140.0, a1=68.0, h=8.5, h1=6.5, tz=2.6, lens=26, ease="smooth", shakes=[(t_land, 1.6)],
           punches=[(t_land, 0.08)])
    if S8 - (t_go + 0.05) >= 0.35:
        D.shot(t_go + 0.05, S8, "track", "car_drive", "car", fn=lambda t: D.obj_point("car", t),
               offset=(15.0, -8.5, 2.6), offset1=(17.0, -7.5, 2.2), look=(0, 0, 2.0), lens=27)

    # =========================================================== S8 level 100: golden mansion
    mansion = D.objects["mansion"]
    msign = D.objects["lot_sign"]
    mz = mansion.spec["pivot"][2]
    t_rise0, t_rise1 = t_received - 0.05, t_mansion + 0.05
    mansion.set(0, "step", z=mz - 46.0, vis=0.0)
    mansion.set(t_rise0, "step", vis=1.0)
    mansion.set(t_rise0, "linear", z=mz - 46.0)
    mansion.set(t_rise1, "out", z=mz + 0.0)
    mansion.drive(t_rise0, t_rise1 + 0.3, lambda t: {"x": S.MANSION[0] + 0.25 * math.sin(t * 70) *
                                                     max(0.0, 1 - (t - t_rise0) / (t_rise1 + 0.3 - t_rise0))})
    msign.set(t_rise0 - 0.2, "linear", sx=1.0, sy=1.0, sz=1.0)
    msign.set(t_rise0 + 0.05, "back", sx=1.2, sy=1.2, sz=1.2)
    msign.set(t_rise0 + 0.2, "in", sx=0.01, sy=0.01, sz=0.01)
    msign.set(t_rise0 + 0.21, "step", vis=0.0)
    D.emit(t_rise0 + 0.18, t_rise0 + 0.3, "pixel", pos=(150.0, 24.0, 6.6), rate=200, life=0.7, speed=5, spread=1.4,
           gravity=8, colors=["#ffd23f", "#2d3436", "#ffffff"], burst=True)
    D.sfx(t_rise0 + 0.18, "glitch_digital", -6)
    D.sfx(t_rise0, "reward_reveal", -1)
    D.sfx(t_rise1, "reward_impact")
    D.sfx(t_rise1 + 0.05, "legendary", -3)
    D.emit(t_rise0, t_rise1, "sparkle", pos=(S.MANSION[0], S.MANSION[1] - 20.0, 2.0), rate=90, life=1.2, speed=6,
           spread=3.0, dir=(0, 0, 1), colors=["#ffd23f", "#fff3b0"], max=160)
    D.emit(t_rise1, t_rise1 + 0.2, "coin", pos=(S.MANSION[0], S.MANSION[1] - 14.0, 26.0), rate=300, life=1.6,
           speed=9, spread=2.0, gravity=20, floor=0.4, colors=["#ffd23f"], burst=True)
    D.glow(t_rise0 + 0.2, S9, (1.0, 0.8, 0.45), 5000)
    # "and a GOLDEN MANSION at level one hundred": the mansion rises on the words, LV 100 on "one hundred"
    D.ui("reward", t_rise1 + 0.05, t_lv100, title="LEVEL 100 REWARD", rarity="MYTHIC", name="GOLDEN MANSION",
         color=GOLD, y=0.25, name_size=84)
    D.ui("level_up", t_lv100, S9 + 0.7, level=100, color=GOLD, y=0.34)
    D.sfx(t_lv100, "level_up")
    me.pose(t_rise0 + 0.1, "shocked", llf=80, lrf=80)
    me.expr(t_rise0 + 0.1, "shocked")
    me.expr(t_rise1 + 0.1, "money")
    me.pose(t_rise1 + 0.2, "cheer", llf=80, lrf=80, e="back")
    D.shot(S8, S9, "dolly", "mansion_reveal", "mansion", pos=(143.0, -7.5, 5.2),
           pos1=(149.0, -44.0, 30.0), tgt=(150.0, 22.0, 7.0), tgt1=(155.0, 50.0, 12.0), lens=24, lens1=24,
           ease="inout", shakes=[(t_rise1, 1.2)])
    D.overlays.append({"type": "grade", "t0": S7, "t1": S10, "warmth": 0.05, "sat": 1.2, "bloom": 0.28})

    # =========================================================== S9 relaxing at the pool, LV 100 full
    lounger = np.array(mansion.spec["pool_lounger"]) + np.array([S.MANSION[0], S.MANSION[1], 0])
    rest = (float(lounger[0]), float(lounger[1]) - 1.3, 0.95)
    me.reset(S9)
    me.place(S9, *rest, 0.0)
    me.pose(S9, "relax", e="step", llf=52, lrf=52, pitch=-38.0, hp=6.0)
    me.expr(S9, "smug")
    me.osc(S9, S10, "llf", 4, 0.8)
    rewards = [{"lv": 5, "icon": "food", "label": "BREAKFAST", "unlocked_t": 0},
               {"lv": 10, "icon": "toilet", "label": "BATHROOM", "unlocked_t": 0},
               {"lv": 25, "icon": "parents", "label": "RICH PARENTS", "premium": True, "unlocked_t": 0},
               {"lv": 50, "icon": "car", "label": "SUPERCAR", "premium": True, "unlocked_t": 0},
               {"lv": 100, "icon": "house", "label": "MANSION", "premium": True, "unlocked_t": 0}]
    D.ui("bp_panel", S9 + 0.1, S10 - 0.05, rewards=rewards, fit=True,
         premium_t=0.0, title="BATTLE PASS  LV 100", subtitle="ALL REWARDS CLAIMED", y=0.16)
    D.sfx(S9 + 0.1, "ui_open")
    D.ui("toast", t_completed - 0.05, S10 - 0.05, title="LIFE COMPLETED", text="100% - nothing left to do",
         icon="check", color=GOLD, y=0.86)
    D.sfx(t_completed - 0.05, "quest_complete", -2)
    D.emit(t_completed, t_completed + 0.2, "confetti", pos=(rest[0], rest[1], 6.0), rate=200, life=1.4, speed=8,
           spread=1.6, gravity=12, colors=["#ffd23f", "#ffffff", "#ff5c8a", "#3dd5ff"], burst=True)
    D.shot(S9, S10, "dolly", "pool_relax", "me", pos=(rest[0] - 4.0, rest[1] - 12.0, 8.5),
           pos1=(rest[0] - 3.0, rest[1] - 9.5, 7.6), tgt=(rest[0], rest[1] + 1.0, 6.0),
           tgt1=(rest[0], rest[1] + 1.0, 5.8), lens=30, lens1=32)
    D.sfx(S9, "amb_birds", dur=S11 - S9 + 0.2, gain_db=-2)

    # =========================================================== S10 new season: reset to level 1
    me.expr(S10, "asleep")
    me.pose(S10, "relax", e="step", llf=52, lrf=52, pitch=-38.0, hp=6.0)
    t_wake = t_morning + 0.15
    me.expr(t_wake, "surprised")
    me.pose(t_wake + 0.3, "surprised", llf=72, lrf=72, pitch=-15.0)
    me.look_at_point(t_wake + 0.3, (rest[0], rest[1] - 8, 14))
    D.ui("countdown", S10 + 0.05, t_season + 0.1, t_zero=t_season, title="SEASON 1 ENDS IN", y=0.3)
    D.sfx(S10 + 0.05, "ui_open", -3)
    for k in range(1, 3):
        if t_season - k > S10 + 0.05:
            D.sfx(t_season - k, "countdown_beep")
    D.sfx(t_season, "countdown_final")
    D.ui("season", t_season + 0.1, t_reset_lv - 0.15, small="NEW SEASON", text="SEASON 2", y=0.3)
    D.sfx(t_season + 0.1, "glitch_digital", -3)
    D.sfx(t_season + 0.12, "warning", -4)
    D.screen_fx("glitch", t_season + 0.1, t_season + 0.32)
    t_go_r, t_end_r = t_reset - 0.05, t_one + 0.05
    D.ui("reset", t_reset_lv - 0.1, S11, to=1, go_t=t_go_r, end_t=t_end_r, y=0.27, **{"from": 100})
    D.sfx(t_go_r, "rewind", -4)
    D.sfx(t_end_r, "reset_impact")
    D.screen_fx("glitch", t_end_r, t_end_r + 0.25)
    # rewards are taken away: mansion, lounger and car dissolve into pixels; the lot sign returns
    t_dis0, t_dis1 = t_reset + 0.1, t_end_r + 0.05
    for oid, base in (("mansion", (S.MANSION[0], S.MANSION[1] - 14.0, 10.0)), ("car", (147.0, 4.2, 2.0))):
        st = D.objects[oid]
        st.set(t_dis0, "linear", sz=1.0, sx=1.0, sy=1.0)
        st.set(t_dis1, "in", sz=0.02, sx=0.9 if oid == "mansion" else 0.3, sy=0.9 if oid == "mansion" else 0.3)
        st.set(t_dis1 + 0.01, "step", vis=0.0)
        D.emit(t_dis0, t_dis1, "pixel", pos=base, rate=260 if oid == "mansion" else 60, life=0.9, speed=7,
               spread=2.6 if oid == "mansion" else 1.2, dir=(0, 0, 1), colors=["#ffd23f", "#9b59ff", "#3dd5ff"],
               max=200)
    D.sfx(t_dis0, "glitch", -6)
    msign.set(t_end_r + 0.1, "step", vis=1.0)
    msign.set(t_end_r + 0.1, "step", sx=0.01, sy=0.01, sz=0.01)
    msign.set(t_end_r + 0.35, "back", sx=1.0, sy=1.0, sz=1.0)
    D.sfx(t_end_r + 0.12, "ui_pop")
    # the lounger is gone: he drops onto the dirt and sits there
    t_fall = t_dis1 - 0.05
    me.to(t_fall + 0.18, 0.18, "in", z=0.0, pitch=0.0)
    me.pose(t_fall + 0.18, "shocked", llf=86, lrf=86, e="out")
    me.expr(t_fall, "shocked")
    D.sfx(t_fall + 0.18, "impact", -4)
    D.ui("xp_bar", t_end_r + 0.2, S11, keys=[(0, 1, 0.0)], title="BATTLE PASS  SEASON 2")
    D.ui("tag", t_end_r + 0.3, S11, anchor=lambda t: me.head(t) + np.array([0, 0, 1.4]), text="LV 1", icon="lock",
         color=RED, scale=0.8)
    D.shot(S10, t_reset_lv - 0.12, "dolly", "morning_wide", "me", pos=(rest[0] - 18.0, rest[1] - 28.0, 13.0),
           pos1=(rest[0] - 15.0, rest[1] - 24.0, 11.0), tgt=(rest[0] - 6.0, rest[1] + 4.0, 7.0), lens=24)
    D.shot(t_reset_lv - 0.12, S11, "dolly", "reset_wide", "me", pos=(rest[0] - 4.0, rest[1] - 30.0, 9.0),
           pos1=(rest[0] - 2.0, rest[1] - 22.0, 6.5), tgt=(rest[0] - 10.0, rest[1] + 10.0, 9.0),
           tgt1=(rest[0], rest[1] + 2.0, 3.0), lens=24, lens1=28, shakes=[(t_end_r, 1.4)], punches=[(t_end_r, 0.1)])
    D.overlays.append({"type": "grade", "t0": t_season, "t1": S11, "sat": 1.05, "contrast": 1.1, "warmth": -0.05})

    # =========================================================== S11 hospital: baby + tutorial quest
    crib = np.array(D.use_set("hospital")["marks"]["crib"])
    baby = D.show("me_baby", S11, T_END + 1, crib[0] + 0.6, crib[1] - 0.2, 0, 0.0)
    baby.set(S11, "step", z=2.75 - 2.0 * baby.pr["legs"] * baby.scale + 0.5)
    baby.pose(S11, "baby_sit", e="step")
    baby.expr(S11, "asleep")
    nurse = D.show("nurse", S11, T_END + 1, HOSP + 8.5, -5.0, 0, yaw_to(-1, 0.4))
    nurse.move(S11, [(HOSP + 8.5, -5.0), (HOSP + 5.5, -3.0)], t1=S11 + 0.8)
    nurse.pose(S11 + 0.8, "write")
    nurse.set(S11 + 0.8, "step", held=1)
    nurse.expr(S11, "smile")
    doc = D.show("doctor_v5", S11, T_END + 1, HOSP - 7.5, -4.0, 0, yaw_to(1, 0.6))
    doc.pose(S11, "write", e="step")
    doc.set(S11, "step", held=1)
    doc.expr(S11, "think")
    nurse.expr(t_baby + 0.3, "surprised")
    doc.expr(t_baby + 0.3, "surprised")
    t_wk = t_baby + 0.05
    baby.expr(t_wk, "surprised")
    baby.baby_wiggle(t_wk + 0.05, t_notif - 0.1)
    D.sfx(t_wk, "comedy_boing", -3)
    baby.expr(t_notif + 0.5, "confused")
    baby.to(t_notif + 0.5, 0.35, hp=-22.0)
    D.ui("notify", t_notif, T_END, anchor=lambda t: baby.head(t) + np.array([0, 0, 0.9]),
         lines=["LEVEL 1", "NEW QUEST", "COMPLETE THE TUTORIAL"],
         reveal=[0.0, 0.45, t_complete - t_notif], lift=0.0, scale=0.92)
    D.sfx(t_notif, "notify")
    D.sfx(t_notif + 0.45, "ui_pop")
    D.sfx(t_complete, "ui_open")
    t_cry = t_tutorial_end + 0.08
    baby.expr(t_cry, "cry")
    baby.to(t_cry + 0.1, 0.2, hp=8.0)
    baby.shake(t_cry + 0.1, T_END, 4, 7)
    D.sfx(t_cry, "sad_trombone", -2)
    D.sfx(S11, "amb_hospital", dur=T_END - S11 + 0.1)
    D.shot(S11, t_baby - 0.05, "dolly", "nursery_wide", "me_baby", pos=(HOSP + 1.0, -26.0, 11.0),
           pos1=(HOSP + 1.0, -22.0, 10.0), tgt=(HOSP + 0.5, 1.0, 4.0), lens=26)
    D.shot(t_baby - 0.05, T_END + 0.1, "dolly", "baby_push", "me_baby", pos=(HOSP + 0.8, -9.5, 7.4),
           pos1=(HOSP + 0.7, -4.6, 6.4), tgt=(HOSP + 0.6, 1.8, 5.6), tgt1=(HOSP + 0.6, 1.8, 5.9), lens=30, lens1=36,
           ease="inout", punches=[(t_complete, 0.06), (t_cry, 0.05)])
