"""Direction script: "In this town, people can upgrade their parents." (9 scenes, synced to the narration).

Uses the reusable director API (inthistown/direct): actors, object world state, camera shots,
anchored game UI (points HUD, stat panel, dialogs), particles, lighting moods and sound events.
All times come from narration words (D.find), so a new TTS take re-times the film automatically.

Framing rule (V6 single-word captions): the caption sits at the exact screen centre, so faces are
framed in the upper or lower part of the frame and full-screen UI uses the upper band (y < 0.45).
"""
from __future__ import annotations

import math

import numpy as np

from ...world import models_v5 as M
from ...world import models_v6 as M6
from ..actor import fwd_vec, yaw_to
from .battle_pass import wheels_const

GOLD = [255, 210, 63]
MINT = [64, 255, 170]
RED = [255, 70, 90]
CYAN = [54, 226, 255]

HOME, SCHOOL, BED = 1000.0, 1400.0, 2200.0
LOT = 15.0                      # house lot of the family (town)


def pop_in(st, t, dur=0.3, s1=1.0):
    st.set(t - 1e-3, "step", vis=1.0, sx=0.02, sy=0.02, sz=0.02)
    st.set(t + dur, "back", sx=s1, sy=s1, sz=s1)


def dissolve(D, oid, t0, dur=0.35, pos=None, rate=160, colors=("#3dd5ff", "#b14bff", "#ffffff")):
    """Object crumbles into pixels (deleted / replaced): squash + pixel burst, then hidden."""
    st = D.objects[oid]
    st.set(t0, "linear", sx=1.0, sy=1.0, sz=1.0)
    st.set(t0 + dur, "in", sx=0.6, sy=0.6, sz=0.02)
    st.set(t0 + dur + 0.01, "step", vis=0.0)
    p = pos if pos is not None else np.array(st.spec["pivot"]) + np.array([0, 0, 2.5])
    D.emit(t0, t0 + dur, "pixel", pos=tuple(float(v) for v in p), rate=rate, life=0.8, speed=6, spread=1.8,
           dir=(0, 0, 1), gravity=4, colors=list(colors), max=140)


def sit_z(a, seat_top):
    return seat_top - 2.0 * a.pr["legs"] * a.scale + 0.05


# ------------------------------------------------------------------ the film
def direct(D):
    W = D.find
    T_END = D.duration
    # ---- narration marks
    t_upgrade, t_parents = W("upgrade"), W("parents")
    t_so1 = W("so")
    t_points1, t_grades, t_and1, t_chores = W("points"), W("grades"), W("and", after=W("grades")), W("chores")
    t_this, t_upg1, t_cooking, t_skills = W("this", after=t_chores), W("upgraded"), W("cooking"), W("skills")
    t_suddenly, t_dinner, t_five, t_restaurant = W("suddenly"), W("dinner"), W("fivestar"), W("restaurant")
    t_then, t_maxed, t_income = W("then"), W("maxed"), W("income")
    t_buying, t_everything, t_wanted1 = W("buying"), W("everything"), W("wanted")
    t_but, t_perfect1, t_father1 = W("but"), W("perfect"), W("father")
    t_so2 = W("so", after=t_father1)
    t_upg2, t_every2, t_remaining, t_stat = W("upgraded", after=t_so2), W("every", after=t_so2), W("remaining"), W("stat")
    t_including, t_strict = W("including"), W("strictness")
    t_within, t_deleted, t_games = W("within"), W("deleted"), W("games")
    t_replaced, t_bedroom, t_classroom = W("replaced"), W("bedroom"), W("classroom")
    t_made, t_study, t_24, t_day = W("made"), W("study"), W("twentyfour"), W("day")
    t_when, t_downgrade, t_cost = W("when"), W("downgrade"), W("cost")
    t_one, t_million = W("one", after=t_cost), W("million")
    t_at, t_rate, t_fifty, t_years = W("at", after=t_million), W("rate"), W("fifty"), W("years")
    t_so3 = W("so", after=t_years)
    t_pressed, t_free, t_factory, t_reset = W("pressed"), W("free"), W("factory"), W("reset")
    t_and9 = W("and", after=t_reset)
    t_instantly, t_turned, t_baby = W("instantly"), W("turned"), W("baby")
    t_now, t_instead, t_perfect2 = W("now"), W("instead"), W("perfect", after=t_baby)
    t_raise, t_himself = W("raise"), W("himself")

    # scene boundaries (cuts on the first word of a sentence, a little ahead)
    S1, S2, S2b, S3 = 0.0, t_so1 - 0.06, t_and1 - 0.05, t_this - 0.06
    S3b, S4, S5 = t_suddenly - 0.12, t_then - 0.06, t_but - 0.05
    S5b, S6, S6b, S6c = t_including - 0.08, t_within - 0.06, t_replaced - 0.06, t_made - 0.06
    S7, S8, S8b, S9 = t_when - 0.06, t_so3 - 0.06, t_and9 - 0.06, t_now - 0.06

    # ---- sets / locations / moods
    D.use_set("town", billboards=(("UPGRADE YOUR PARENTS", "NEW: DAD 2.0 - MAX ALL STATS"),
                                  ("DOUBLE POINTS", "CHORES + GRADES = UPGRADES"),
                                  ("PARENT SHOP", "COOKING  INCOME  FUN  STRICTNESS")))
    D.use_set("classroom", board="GRADES = POINTS")
    D.location("town_day", "town", "day")
    D.location("classroom", "classroom", "classroom")
    D.location("kitchen", "home", "kitchen")
    D.location("bedroom", "bedroom", "bedroom")
    D.loc(S1, "town_day")
    D.loc(S2, "classroom")
    D.loc(S2b, "town_day")
    D.loc(S3, "kitchen")
    D.loc(S4, "town_day")
    D.loc(S5, "bedroom")

    # hide reward objects of other films that live in the shared sets
    for oid in ("mansion", "lot_sign", "fridge_lock", "bath_lock", "breakfast_dome", "chandelier"):
        if oid in D.objects:
            D.objects[oid].set(0, "step", vis=0.0)

    # ---- cast
    D.setup_cast([{"id": "me", "held_items": ["phone", "pencil", "bottle"]}, {"id": "dad_v6", "held_items": ["money"]},
                  {"id": "dad_baby"}, "kid_g", "kid_h", "kid_a", "kid_b", "kid_c", "town_a", "town_b", "teacher"])
    me, dad, baby = D.actor("me"), D.actor("dad_v6"), D.actor("dad_baby")
    PHONE, PENCIL, BOTTLE = 1, 2, 3

    # ---- objects added by this film
    for o in M.supercar("car", LOT - 7.0, 4.2, 90, roof=False):
        D.add_object(o)
    D.objects["car"].set(0, "step", vis=0.0)
    for o in M.mower("mower", LOT - 11.5, 18.0, 180):
        D.add_object(o)
    D.objects["mower"].set(0, "step", vis=0.0)
    bg = []
    for k, (x0, col, v) in enumerate(((-150.0, "#3498db", 15.0), (40.0, "#ecf0f1", 15.0))):
        for o in M.car_dynamic(f"bgcar{k}", x0, -4.0, 90, col):
            D.add_object(o)
        bg.append((f"bgcar{k}", x0, v))
    for (oid, x0, v) in bg:                      # constant background traffic on the far lane
        D.objects[oid].drive(0, 1e9, lambda t, x0=x0, v=v: {"x": -160.0 + ((x0 + 160.0) + v * t) % 440.0})
        wheels_const(D, oid, v, lambda t, v=v: v * t)
    D.add_object(M6.frying_pan("pan", 0, 0, 0))
    D.add_object(M6.pan_food("steak", "pan"))
    D.add_object(M6.chef_hat("chef", 0, 0, 0))
    for oid in ("pan", "steak", "chef"):
        D.objects[oid].set(0, "step", vis=0.0)
    dish = (HOME - 6.6, -1.0, 4.16)
    D.add_object(M6.dinner_plain("dinner0", *dish))
    D.add_object(M6.dinner_luxury("dinner1", *dish))
    D.add_object(M6.cloche("cloche", *dish))
    D.objects["dinner1"].set(0, "step", vis=0.0)
    D.objects["cloche"].set(0, "step", vis=0.0)
    gifts = []
    gift_spots = [(-5.0, 8.0, "#e74c3c", "#ffd23f", 1.0), (5.5, 7.5, "#3498db", "#ffffff", 0.8),
                  (-8.5, 4.5, "#9b59b6", "#ffd23f", 0.7), (8.0, 3.8, "#2ecc71", "#e74c3c", 1.1),
                  (-2.0, 3.2, "#ff9f43", "#ffffff", 0.6), (2.6, 9.6, "#e84393", "#ffd23f", 0.9)]
    for k, (gx, gy, c, rb, s) in enumerate(gift_spots):
        oid = f"gift{k}"
        D.add_object(M6.gift_box(oid, LOT + gx, gy, 0.0, s, c, rb, yaw=k * 23))
        D.objects[oid].set(0, "step", vis=0.0)
        gifts.append(oid)
    for k, (cx_, cy_) in enumerate(((LOT + 6.0, 12.0), (LOT + 7.6, 11.4))):
        D.add_object(M6.cash_stack(f"cash{k}", cx_, cy_, 0.0, n=6 + 3 * k, yaw=10 + 25 * k))
        D.objects[f"cash{k}"].set(0, "step", vis=0.0)
    # bedroom world state
    room = D.use_set("bedroom")
    D.objects["clock_m"].drive(0, 1e9, lambda t: {"ry": (t * 6.0) % 360})
    D.objects["clock_h"].drive(0, 1e9, lambda t: {"ry": 50 + (t * 0.5) % 360})

    # =========================================================== persistent HUD: points
    pts_keys = [(S2, 0), (t_grades + 0.05, 0), (t_grades + 0.5, 5000), (t_chores, 5000), (t_chores + 0.45, 9500),
                (t_upg1 + 0.15, 9500), (t_upg1 + 0.55, 4500), (t_maxed + 0.1, 4500), (t_maxed + 0.5, 500),
                (t_every2 + 0.1, 500), (t_every2 + 0.5, 0)]
    D.ui("points", S2 + 0.05, S5b, keys=pts_keys, title="UPGRADE POINTS", icon="star", color=MINT, y=0.055,
         gains=[(t_grades + 0.05, "+5,000"), (t_chores, "+4,500")])
    D.sfx(S2 + 0.05, "ui_whoosh", -3)

    # =========================================================== S1 hook: parents get upgraded on the street
    D.sfx(0.0, "amb_city", dur=S2 + 0.2)
    D.sfx(0.0, "amb_birds", dur=S2 + 0.2, gain_db=-5)
    fam = [("me", "dad_v6", LOT - 1.5, LOT + 2.2), ("kid_g", "town_a", LOT - 17.5, LOT - 13.6),
           ("kid_h", "town_b", LOT + 15.5, LOT + 19.2)]
    for k, (kid, par, kx, px) in enumerate(fam):
        a_k = D.show(kid, 0, S2, kx, 13.0, 0, -8.0) if kid != "me" else me
        a_p = D.show(par, 0, S2, px, 13.4, 0, 8.0) if par != "dad_v6" else dad
        if kid == "me":
            me.set(0, "step", vis=1.0)
            me.place(0, kx, 13.0, 0, -10.0)
            dad.set(0, "step", vis=1.0)
            dad.place(0, px, 13.4, 0, 10.0)
        a_k.pose(0, "phone", e="step")
        a_k.set(0, "step", held=PHONE if kid == "me" else 0)
        a_k.expr(0, "happy")
        a_p.pose(0, "stand", e="step")
        a_p.expr(0, "neutral")
        tu = t_upgrade + 0.08 + 0.14 * k
        a_k.osc(tu - 0.12, tu + 0.08, "arf", 8, 4.5)
        D.ui("level_badge", 0.3 + 0.1 * k, S2, anchor=lambda t, a=a_p: a.head(t) + np.array([0, 0, 1.1]),
             levels=[(0, 1), (tu, 1), (tu + 0.35, [7, 12, 5][k])], color=CYAN, ref_pps=24)
        D.emit(tu, tu + 0.3, "sparkle", track=lambda t, a=a_p: a.chest(t), rate=70, life=0.6, speed=3.5,
               spread=1.4, colors=["#40ffaa", "#3dd5ff", "#ffffff"])
        a_p.hop(tu + 0.05, 0.7, 0.35)
        a_p.pose(tu + 0.2, "fist_pump" if k != 1 else "cheer", e="back")
        a_p.expr(tu + 0.1, "grin")
        D.sfx(tu, f"xp_pop_{k}", -2)
    D.ui("tag", t_parents - 0.05, S2, anchor=lambda t: dad.head(t) + np.array([0, 0, 3.4]), text="PARENT UPGRADED",
         icon="parents", color=MINT, scale=0.85)
    D.sfx(t_upgrade + 0.25, "level_up", -6)
    D.sfx(t_parents, "ui_pop", -2)
    D.shot(S1, S2, "dolly", "hook_street", "dad_v6", pos=(LOT - 8.0, -30.0, 26.0), pos1=(LOT - 3.0, -9.0, 7.0),
           tgt=(LOT, 20.0, 3.0), tgt1=(LOT + 0.3, 13.0, 7.6), lens=24, lens1=28, ease="out",
           punches=[(t_upgrade + 0.1, 0.06)])

    # =========================================================== S2 points: grades (classroom) + chores (lawn)
    croom = D.use_set("classroom")
    seats = croom["marks"]["desks"]
    kids2 = [("kid_a", 0), ("me", 1), ("kid_b", 2), ("kid_c", 4)]
    me.reset(S2)
    dad.set(S2, "step", vis=0.0)
    for cid, si in kids2:
        a = D.actor(cid)
        if cid != "me":
            D.show(cid, S2, S2b)
        sx, sy, _ = seats[si]
        a.place(S2, sx, sy - 0.2, 2.45 - 2.0 * a.pr["legs"] * a.scale, 180.0)
        a.pose(S2, "write", e="step", llf=88, lrf=88)
        a.expr(S2, "determined")
        a.osc(S2, S2b, "arf", 6, 3.0 + 0.3 * len(cid), fade=0.1)
    me.set(S2, "step", held=PENCIL)
    teacher = D.show("teacher", S2, S2b, SCHOOL + 5.0, 6.0, 0, yaw_to(-0.5, -1))
    teacher.pose(S2, "stand", e="step")
    teacher.expr(S2, "smile")
    teacher.pose(t_grades - 0.1, "point_fwd")
    me.pose(t_grades + 0.12, "cheer", llf=88, lrf=88, e="back")
    me.set(t_grades + 0.12, "step", held=0)
    me.expr(t_grades + 0.05, "laugh")
    D.ui("tag", t_grades - 0.02, S2b, anchor=lambda t: me.head(t) + np.array([0, 0, 1.5]), text="A+", icon="star",
         color=GOLD, scale=1.0)
    D.ui("xp_pop", t_grades + 0.05, S2b, anchor=lambda t: me.head(t) + np.array([2.6, 0, 0.6]), text="+5,000",
         color=MINT)
    D.emit(t_grades + 0.05, t_grades + 0.3, "gem", track=lambda t: me.head(t) + np.array([0, 0, 0.6]), rate=50,
           life=0.8, speed=5, spread=0.9, dir=(0, 0, 1), colors=["#40ffaa", "#3dd5ff"])
    D.sfx(t_grades, "quest_complete", -2)
    D.sfx(t_grades + 0.1, "coins", -6)
    D.sfx(S2, "amb_classroom", dur=S2b - S2 + 0.2)
    me_seat = np.array([seats[1][0], seats[1][1], 0.0])
    D.shot(S2, S2b, "dolly", "class_front", "me", pos=(SCHOOL + 6.0, 9.0, 8.4), pos1=(SCHOOL + 4.5, 7.0, 7.6),
           tgt=(me_seat[0] - 0.5, me_seat[1], 8.4), tgt1=(me_seat[0] - 0.3, me_seat[1], 7.4), lens=26, lens1=28,
           punches=[(t_grades + 0.05, 0.07)])

    # chores: the boy mows the family lawn (lawn1 = lot 15), 1 s of real mowing
    me.reset(S2b)
    mw = D.objects["mower"]
    mw.set(S2b, "step", vis=1.0)
    lane_x = LOT - 11.5
    y0m, y1m = 30.5, 21.0

    def mower_fn(t):
        u = min(1.0, max(0.0, (t - S2b) / (S3 - S2b)))
        return {"x": lane_x, "y": y0m + (y1m - y0m) * u, "z": 0.0, "rz": 0.0}
    mw.drive(S2b, S3, mower_fn)
    mw.set(S3, "step", vis=0.0)
    D.mow("lawn1", "mower", S2b, S3)
    D.spin_wheels("mower", S2b, S3)

    def push(t):
        c = mower_fn(t)
        return (c["x"], c["y"] + 4.55, 0.0, 0.0)
    me.place(S2b, *push(S2b))
    me.follow(S2b, S3 - 0.01, push)
    me.pose(S2b, "mow", e="step", alf=100, alo=-7, arf=100, aro=-7, lean=8)
    me.hands_busy(S2b, S3)
    me.expr(S2b, "determined")
    me.osc(S2b, S3, "llf", 34, 2.4)
    me.osc(S2b, S3, "lrf", 34, 2.4, math.pi)
    deck = lambda t: np.array([mower_fn(t)["x"], mower_fn(t)["y"], 0.6])
    D.emit(S2b + 0.05, S3, "clip", track=deck, rate=60, life=0.7, speed=4, spread=1.4, gravity=18, floor=0.4,
           dir=(0, 0, 1), colors=["#6fd04f", "#4fbf4f", "#9be27a"], max=120)
    D.ui("xp_pop", t_chores, S3, anchor=lambda t: me.head(t) + np.array([0, 0, 1.6]), text="+4,500", color=MINT)
    D.ui("tag", t_chores - 0.15, S3, anchor=np.array([LOT - 8.0, 36.0, 9.5]), text="CHORES", icon="mower",
         color=MINT, scale=0.85)
    D.sfx(t_chores, "xp_pop_2")
    D.sfx(t_chores + 0.05, "coins", -6)
    D.sfx(S2b, "loop_mower", dur=S3 - S2b, fade=0.06, gain_db=-4)
    D.shot(S2b, S3, "dolly", "mow_front", "me", pos=(lane_x + 6.0, 4.0, 7.5), pos1=(lane_x + 5.0, 6.5, 7.2),
           tgt=(lane_x, 30.0, 8.2), tgt1=(lane_x, 28.0, 8.0), lens=28, lens1=30)

    # =========================================================== S3 cooking: chef dad + five-star dinner
    me.reset(S3)
    me.place(S3, HOME - 10.0, 3.0, 0, yaw_to(1, 0.6))
    me.pose(S3, "phone", e="step")
    me.set(S3, "step", held=PHONE)
    me.expr(S3, "smug")
    dad.reset(S3)
    dad.set(S3, "step", vis=1.0)
    dad.place(S3, HOME - 4.4, 7.6, 0, yaw_to(1.0, -0.35))      # in front of the stove, facing the camera
    dad.pose(S3, "point_fwd", e="step", arf=62, aro=-8, alf=10)
    dad.expr(S3, "neutral")
    t_press = t_upg1 + 0.12
    me.osc(t_press - 0.12, t_press + 0.1, "arf", 8, 4.5)
    D.ui("stat_panel", S3 + 0.05, S3b - 0.05, title="DAD UPGRADES", subtitle="COST: 5,000 POINTS", y=0.13,
         scale=0.86, rows=[{"label": "COOKING", "icon": "food", "keys": [(0, 8), (t_press + 0.05, 8),
                                                                         (t_cooking + 0.3, 100)]}],
         button={"text": "UPGRADE", "press_t": t_press, "done_text": "UPGRADED!", "color": MINT})
    D.sfx(S3 + 0.05, "ui_open", -2)
    D.sfx(t_press, "ui_click")
    D.sfx(t_press + 0.05, "purchase", -2)
    D.sfx(t_cooking + 0.3, "level_up", -4)
    # chef hat pops onto the dad's head; the pan follows his right hand
    chef, pan, steak = D.objects["chef"], D.objects["pan"], D.objects["steak"]
    t_hat = t_cooking + 0.05
    chef.drive(S3, S4, lambda t: dict(zip(("x", "y", "z"), dad.head(t) + np.array([0, 0.15, 0.55]))) |
               {"rz": dad.yaw_at(t)})
    chef.set(t_hat, "step", vis=1.0, sx=0.02, sy=0.02, sz=0.02)
    chef.set(t_hat + 0.3, "back", sx=1.0, sy=1.0, sz=1.0)
    chef.set(S4, "step", vis=0.0)
    D.emit(t_hat, t_hat + 0.25, "sparkle", track=lambda t: dad.head(t) + np.array([0, 0, 1.2]), rate=90, life=0.6,
           speed=3.5, spread=1.4, colors=["#ffffff", "#ffd23f"])
    D.sfx(t_hat, "magic", -4)

    def pan_at(t):
        c = dad.channels_at(t)
        h = dad.hand_world(c, "r")
        f = fwd_vec(c["yaw"])
        p = h + f * 1.1 + np.array([0, 0, -0.35])
        return {"x": float(p[0]), "y": float(p[1]), "z": float(p[2]), "rz": c["yaw"]}
    pan.drive(S3, S3b, pan_at)
    pan.set(S3, "step", vis=1.0)
    pan.set(S3b, "step", vis=0.0)
    steak.set(S3, "step", vis=1.0)
    t_flip = t_skills - 0.05
    steak.drive(t_flip, t_flip + 0.5, lambda t: {"z": 0.75 + 3.4 * ((t - t_flip) / 0.5) * (1 - (t - t_flip) / 0.5),
                                                  "rx": 360 * (t - t_flip) / 0.5})
    dad.osc(t_flip - 0.08, t_flip + 0.12, "arf", 18, 5.0)
    dad.expr(t_hat + 0.15, "smug")
    dad.expr(t_flip + 0.45, "grin")
    me.expr(t_flip + 0.4, "money")
    D.sfx(S3, "loop_sizzle", -4, dur=S3b - S3, fade=0.1)
    D.sfx(t_flip, "pan_flip", -2)
    D.emit(t_flip, t_flip + 0.6, "spark", track=lambda t: np.array([pan_at(t)["x"], pan_at(t)["y"], pan_at(t)["z"] + 0.6]),
           rate=70, life=0.4, speed=4, spread=1.2, gravity=6, dir=(0, 0, 1), colors=["#ffb347", "#ff6b3d", "#fff3b0"])
    D.ui("tag", t_skills + 0.05, S3b, anchor=lambda t: dad.head(t) + np.array([0, 0, 2.9]), text="COOKING  MAX",
         icon="food", color=GOLD, scale=0.85)
    D.sfx(t_skills + 0.05, "ui_pop", -2)
    D.sfx(S3, "amb_room", dur=S4 - S3 + 0.2)
    D.shot(S3, S3b, "dolly", "kitchen_cook", "dad_v6", pos=(HOME + 9.0, 1.5, 6.6), pos1=(HOME + 7.0, 2.5, 6.4),
           tgt=(HOME - 3.0, 7.0, 8.6), tgt1=(HOME - 3.0, 7.0, 8.4), lens=24, lens1=26,
           punches=[(t_press, 0.05), (t_flip + 0.25, 0.07)])

    # dinner: the boy at the table, the cloche lifts on "five-star"
    me.reset(S3b)
    me.place(S3b, HOME - 9.8, -1.0, sit_z(me, 2.6), 90.0)
    me.pose(S3b, "sit", e="step", alf=20, arf=20)
    me.set(S3b, "step", held=0)
    me.expr(S3b, "sad")
    dad.reset(S3b)
    dad.place(S3b, HOME - 2.0, 4.6, 0, yaw_to(-1, -1))
    dad.pose(S3b, "point_fwd", e="step", arf=70)
    dad.expr(S3b, "smug")
    dn0, dn1, cl = D.objects["dinner0"], D.objects["dinner1"], D.objects["cloche"]
    t_cl0 = t_dinner - 0.05
    cl.set(t_cl0, "step", vis=1.0, z=dish[2] + 9.0)
    cl.set(t_cl0 + 0.25, "in", z=dish[2])
    D.sfx(t_cl0 + 0.25, "ding", -3)
    dn0.set(t_cl0 + 0.25, "step", vis=0.0)
    dn1.set(t_cl0 + 0.25, "step", vis=1.0)
    t_lift = t_five - 0.02
    cl.set(t_lift, "linear", z=dish[2])
    cl.set(t_lift + 0.4, "out", z=dish[2] + 7.0, rx=-35.0)
    cl.set(t_lift + 0.41, "step", vis=0.0)
    D.sfx(t_lift, "reward_reveal", -2)
    D.sfx(t_lift + 0.12, "legendary", -3)
    D.emit(t_lift + 0.05, t_lift + 0.25, "sparkle", pos=(dish[0], dish[1], dish[2] + 1.5), rate=260, life=0.9,
           speed=6, spread=1.8, gravity=3, colors=["#ffd23f", "#ffffff"], burst=True, dir=(0, 0, 0.6))
    D.glow(t_lift, S4, (1.0, 0.85, 0.5), 3500)
    D.ui("tag", t_five + 0.15, S4, anchor=np.array([dish[0], dish[1], dish[2] + 5.4]), text="5-STAR DINNER",
         icon="star", color=GOLD, scale=0.95)
    D.sfx(t_five + 0.15, "ui_pop")
    me.expr(t_lift + 0.12, "shocked")
    me.pose(t_lift + 0.25, "surprised", e="back", llf=88, lrf=88)
    me.expr(t_restaurant + 0.1, "happy")
    me.pose(t_restaurant + 0.25, "fist_pump", e="back", llf=88, lrf=88)
    dad.pose(t_lift + 0.2, "hands_hips", e="back")
    D.overlays.append({"type": "grade", "t0": t_lift, "t1": S4, "warmth": 0.06, "bloom": 0.3})
    D.shot(S3b, S4, "dolly", "dinner_front", "me", pos=(HOME - 0.5, -11.5, 9.6), pos1=(HOME - 1.5, -9.5, 9.0),
           tgt=(HOME - 7.6, 0.0, 3.4), tgt1=(HOME - 7.6, 0.0, 3.4), lens=28, lens1=31,
           punches=[(t_lift + 0.05, 0.08)])

    # =========================================================== S4 income: money, supercar, gifts
    me.reset(S4)
    me.place(S4, LOT - 2.5, 12.5, 0, 8.0)
    me.pose(S4, "phone", e="step")
    me.set(S4, "step", held=PHONE)
    me.expr(S4, "smug")
    dad.reset(S4)
    dad.place(S4, LOT + 3.2, 13.0, 0, -12.0)
    dad.pose(S4, "stand", e="step")
    dad.expr(S4, "neutral")
    t_inc = t_maxed + 0.1
    me.osc(t_inc - 0.12, t_inc + 0.1, "arf", 8, 4.5)
    D.ui("stat_panel", S4 + 0.05, t_buying - 0.1, title="DAD UPGRADES", subtitle="COST: 4,000 POINTS", y=0.13,
         scale=0.86, rows=[{"label": "INCOME", "icon": "coin", "color": GOLD,
                            "keys": [(0, 12), (t_inc, 12), (t_income + 0.25, 100)]}],
         button={"text": "MAX OUT", "press_t": t_inc, "done_text": "MAXED!", "color": GOLD})
    D.sfx(S4 + 0.05, "ui_open", -3)
    D.sfx(t_inc, "ui_click")
    D.sfx(t_inc + 0.05, "cash", -2)
    D.emit(t_income, t_income + 0.6, "coin", pos=(LOT + 3.2, 13.0, 12.0), rate=120, life=1.2, speed=4, spread=2.2,
           gravity=22, floor=0.15, colors=["#ffd23f"])
    D.sfx(t_income + 0.05, "coins")
    for k in range(2):
        pop_in(D.objects[f"cash{k}"], t_income + 0.15 + 0.1 * k)
    dad.set(t_income + 0.1, "step", held=1)
    dad.pose(t_income + 0.2, "point_fwd", e="back", arf=95)
    dad.expr(t_income + 0.15, "money")
    me.expr(t_income + 0.2, "money")
    # the car drops onto the road, gifts rain around the boy
    car = D.objects["car"]
    t_drop0, t_land = t_buying - 0.25, t_buying + 0.08
    car.set(t_drop0, "step", vis=1.0, z=30.0)
    car.set(t_land, "in", z=0.0)
    car.set(t_land, "step", sz=0.82, sx=1.06, sy=1.06)
    car.set(t_land + 0.22, "elastic", sz=1.0, sx=1.0, sy=1.0)
    D.sfx(t_drop0, "whoosh", -4)
    D.sfx(t_land, "reward_impact", -1)
    D.emit(t_land, t_land + 0.1, "sparkle", pos=(LOT - 7.0, 4.2, 0.6), rate=300, life=0.8, speed=9, spread=1.8,
           gravity=6, colors=["#ffffff", "#ffd23f"], burst=True, dir=(0, 0, 0.4))
    for k, oid in enumerate(gifts):
        st = D.objects[oid]
        z0 = 0.0
        tg = t_everything - 0.1 + 0.11 * k
        st.set(tg, "step", vis=1.0, z=z0 + 22.0)
        st.set(tg + 0.28, "in", z=z0)
        st.set(tg + 0.28, "step", sz=0.75, sx=1.12, sy=1.12)
        st.set(tg + 0.5, "elastic", sz=1.0, sx=1.0, sy=1.0)
        D.sfx(tg + 0.28, "pop" if k % 2 else "ui_pop", -4, min_gap=0.06)
    D.ui("tag", t_everything + 0.2, S5, anchor=lambda t: me.head(t) + np.array([0, 0, 1.6]), text="EVERYTHING",
         icon="star", color=GOLD, scale=0.85)
    D.ui("reward", t_land + 0.05, S5 - 0.05, title="DAD BOUGHT YOU", rarity="LEGENDARY", name="EVERYTHING",
         color=GOLD, y=0.2, name_size=88)
    D.sfx(t_everything + 0.2, "success_short", -3)
    me.pose(t_everything + 0.1, "cheer", e="back")
    me.set(t_everything + 0.1, "step", held=0)
    me.expr(t_everything + 0.1, "laugh")
    me.hop(t_everything + 0.15, 0.9, 0.4)
    dad.pose(t_everything + 0.1, "hands_hips", e="back")
    dad.expr(t_everything + 0.1, "grin")
    D.glow(t_land, S5, (1.0, 0.85, 0.5), 3000)
    D.overlays.append({"type": "grade", "t0": t_income, "t1": S5, "warmth": 0.05, "sat": 1.2, "bloom": 0.28})
    D.sfx(S4, "amb_city", dur=S5 - S4 + 0.2, gain_db=-2)
    D.shot(S4, t_buying - 0.2, "dolly", "income_front", "dad_v6", pos=(LOT + 1.0, -6.0, 6.5),
           pos1=(LOT + 1.0, -3.5, 6.0), tgt=(LOT + 0.5, 14.0, 7.6), tgt1=(LOT + 0.5, 14.0, 7.4), lens=26, lens1=28,
           punches=[(t_inc, 0.05), (t_income + 0.1, 0.06)])
    D.shot(t_buying - 0.2, S5, "dolly", "income_gifts", "me", pos=(LOT + 18.0, -14.0, 10.0),
           pos1=(LOT + 13.0, -11.0, 8.5), tgt=(LOT + 6.0, 10.0, 8.2), tgt1=(LOT + 3.0, 10.0, 8.0), lens=22,
           lens1=24, shakes=[(t_land, 1.2)])

    # =========================================================== S5 bedroom: MAX ALL ... including strictness
    me.reset(S5)
    me.place(S5, BED - 3.0, -3.0, 0, 8.0)
    me.pose(S5, "phone", e="step")
    me.set(S5, "step", held=PHONE)
    me.expr(S5, "think")
    dad.reset(S5)
    dad.set(S5, "step", held=0)
    dad.place(S5, BED + 6.0, -1.0, 0, -15.0)
    dad.pose(S5, "hands_hips", e="step")
    dad.expr(S5, "smile")
    t_max = t_every2 + 0.05
    me.osc(t_max - 0.12, t_max + 0.1, "arf", 8, 4.5)
    me.expr(t_upg2, "grin")
    rows = [{"label": "COOKING", "icon": "food", "keys": [(0, 100)]},
            {"label": "INCOME", "icon": "coin", "color": GOLD, "keys": [(0, 100)]},
            {"label": "FUN", "icon": "star", "keys": [(0, 35), (t_max, 35), (t_remaining + 0.2, 100)]},
            {"label": "PATIENCE", "icon": "parents", "keys": [(0, 20), (t_max + 0.1, 20), (t_stat + 0.1, 100)]},
            {"label": "STRICTNESS", "icon": "excl", "danger": True,
             "keys": [(0, 5), (t_strict - 0.05, 5), (t_strict + 0.35, 100)]}]
    D.ui("stat_panel", S5 + 0.05, t_strict + 0.75, title="DAD UPGRADES", subtitle="PERFECT FATHER MODE", y=0.125,
         scale=0.84, rows=rows, button={"text": "MAX ALL", "press_t": t_max, "done_text": "MAXED!", "color": GOLD})
    D.sfx(S5 + 0.05, "ui_open", -2)
    D.sfx(t_max, "ui_click")
    D.sfx(t_max + 0.05, "premium_unlock", -2)
    for k, tt in enumerate((t_remaining + 0.2, t_stat + 0.1)):
        D.sfx(tt, f"xp_pop_{k + 1}", -3)
    D.sfx(t_strict + 0.1, "warning", -4)
    D.sfx(S5, "amb_room", dur=S6 - S5 + 0.2)
    D.shot(S5, S5b, "dolly", "max_all", "me", pos=(BED - 1.0, -15.5, 6.0), pos1=(BED - 1.5, -13.5, 6.0),
           tgt=(BED - 1.0, 6.0, 11.0), tgt1=(BED - 1.5, 6.0, 10.8), lens=24, lens1=25, punches=[(t_max, 0.06)])
    # the dad transforms: strict outfit sweeps up, glasses + tie, angry face, red alarm light
    t_sw = t_including + 0.05
    dad.set(t_sw, "linear", sweep=0.0)
    dad.set(t_strict + 0.25, "inout", sweep=1.0)
    dad.set(t_strict + 0.05, "linear", reveal=0.0)
    dad.set(t_strict + 0.5, "out", reveal=1.3)
    dad.expr(t_sw, "surprised")
    dad.pose(t_sw + 0.1, "surprised", dur=0.2)
    dad.osc(t_sw, t_strict + 0.3, "hover", 0.0, 1.0, bias=0.3, fade=0.15)
    dad.expr(t_strict + 0.2, "angry")
    dad.pose(t_strict + 0.35, "arms_crossed", e="back")
    D.emit(t_sw, t_strict + 0.3, "spark", track=lambda t: dad.chest(t), rate=80, life=0.5, speed=4, spread=1.6,
           colors=["#ff3b5c", "#ffffff"])
    D.sfx(t_sw, "transform_whoosh", -2)
    D.sfx(t_strict, "strict_sting")
    D.screen_fx("flash", t_strict, t_strict + 0.2)
    D.glow(t_strict, S6c, (1.0, 0.25, 0.25), 4200)
    D.overlays.append({"type": "grade", "t0": t_strict, "t1": S7, "sat": 1.05, "contrast": 1.12, "warmth": -0.04})
    D.ui("tag", t_strict + 0.3, S6, anchor=lambda t: dad.head(t) + np.array([0, 0, 1.5]), text="STRICTNESS 100",
         icon="excl", color=RED, scale=0.9)
    me.expr(t_strict + 0.15, "scared")
    D.shot(S5b, S6, "dolly", "strict_reveal", "dad_v6", pos=(BED + 4.0, -9.0, 3.0), pos1=(BED + 4.6, -6.5, 2.6),
           tgt=(BED + 6.0, -1.0, 6.8), tgt1=(BED + 6.0, -1.0, 7.0), lens=26, lens1=30,
           punches=[(t_strict, 0.12)], shakes=[(t_strict, 1.5)])

    # =========================================================== S6 strict dad: games deleted, classroom, study 24/7
    me.reset(S6)
    me.place(S6, BED - 3.0, -3.0, 0, 30.0)
    me.pose(S6, "stand", e="step")
    me.set(S6, "step", held=0)
    me.expr(S6, "scared")
    dad.reset(S6)
    dad.place(S6, BED + 6.0, -1.0, 0, -15.0)
    dad.pose(S6, "arms_crossed", e="step")
    dad.expr(S6, "angry")
    t_del = t_deleted + 0.05
    dad.turn(t_deleted - 0.05, yaw_to(1.0, 1.0), 0.2)
    dad.pose(t_deleted, "point_fwd", arf=96)
    for k, oid in enumerate(("games", "gaming", "gchair")):
        dissolve(D, oid, t_del + 0.12 * k)
        D.sfx(t_del + 0.12 * k, "delete", -3, min_gap=0.08)
    for k, (oid, z) in enumerate((("games", 10.5), ("gaming", 8.0))):
        p = np.array(D.objects[oid].spec["pivot"]) + np.array([0, 0, z])
        D.ui("tag", t_del + 0.1 + 0.12 * k, S6b, anchor=p, text="DELETED", icon="excl", color=RED, scale=0.8)
    me.pose(t_del + 0.15, "shocked", e="out")
    me.expr(t_del + 0.1, "shocked")
    me.expr(t_games + 0.2, "cry")
    D.sfx(t_games + 0.1, "sad_trombone", -8)
    D.sfx(S6, "amb_room", dur=S7 - S6 + 0.2)
    D.shot(S6, S6b, "dolly", "delete_games", "dad_v6", pos=(BED - 6.0, -18.0, 9.0), pos1=(BED - 4.0, -16.0, 8.5),
           tgt=(BED + 7.0, 4.0, 6.5), tgt1=(BED + 7.0, 4.0, 6.3), lens=22, lens1=23,
           punches=[(t_del, 0.06)])
    # bedroom -> classroom: bed, posters and toys out, board, desk and books in
    t_rb = t_bedroom - 0.02
    for k, oid in enumerate(("bed", "poster0", "poster1")):
        dissolve(D, oid, t_rb + 0.08 * k, colors=("#3b6fd8", "#ffffff", "#e84393"))
    D.sfx(t_rb, "glitch_digital", -6)
    t_cl = t_classroom - 0.02
    for k, oid in enumerate(("board", "sdesk")):
        pop_in(D.objects[oid], t_cl + 0.1 * k)
        D.emit(t_cl + 0.1 * k, t_cl + 0.1 * k + 0.15, "sparkle",
               pos=tuple(float(v) for v in np.array(D.objects[oid].spec["pivot"]) + np.array([0, -1.0, 1.0])),
               rate=200, life=0.6, speed=5, spread=1.6, colors=["#ffffff", "#ffd23f"], burst=True)
    for k in range(6):
        st = D.objects[f"books{k}"]
        st.set(t_cl + 0.15 + 0.06 * k - 1e-3, "step", vis=1.0, sz=0.02)
        st.set(t_cl + 0.45 + 0.06 * k, "back", sz=0.45)
    D.sfx(t_cl, "reward_impact", -6)
    D.sfx(t_cl + 0.15, "chalk", -4)
    D.ui("tag", t_cl + 0.2, S6c, anchor=np.array([BED + 0.5, 14.0, 13.6]), text="CLASSROOM", icon="book",
         color=CYAN, scale=0.85)
    me.expr(t_cl + 0.1, "shocked")
    D.shot(S6b, S6c, "dolly", "room_swap", "me", pos=(BED + 1.0, -20.0, 12.0), pos1=(BED + 0.5, -18.0, 11.0),
           tgt=(BED + 0.5, 8.0, 7.0), tgt1=(BED + 0.5, 8.0, 7.2), lens=20, lens1=21, shakes=[(t_cl, 0.8)])
    # study 24/7: the boy writes at the desk, books grow, the clock races
    seat = room["marks"]["desk_seat"]
    me.reset(S6c)
    me.place(S6c, seat[0], seat[1], sit_z(me, 2.45), 0.0)
    me.pose(S6c, "write", e="step", llf=88, lrf=88)
    me.set(S6c, "step", held=PENCIL)
    me.expr(S6c, "dizzy")
    me.osc(S6c, S7, "arf", 9, 5.5, fade=0.05)
    me.osc(S6c, S7, "hr", 5, 1.3)
    dad.reset(S6c)
    dad.place(S6c, BED + 7.0, 7.5, 0, yaw_to(-0.8, -1))
    dad.pose(S6c, "arms_crossed", e="step")
    dad.expr(S6c, "angry")
    dad.pose(t_study + 0.05, "point_fwd", arf=80)
    D.objects["clock_m"].drive(S6c, S7, lambda t: {"ry": (t * 6.0 + 720 * max(0.0, t - t_24)) % 360})
    D.objects["clock_h"].drive(S6c, S7, lambda t: {"ry": (50 + 60 * max(0.0, t - t_24)) % 360})
    for k in range(6):
        st = D.objects[f"books{k}"]
        st.set(t_24 + 0.05 * k, "linear", sz=0.45)
        st.set(t_day + 0.4, "out", sz=1.0)
    D.sfx(t_24, "clock_fast", -3)
    D.emit(t_24, t_24 + 0.2, "sparkle", pos=(BED + 12.5, 14.0, 11.2), rate=200, life=0.6, speed=5, spread=1.6,
           colors=["#ff3b5c", "#ffffff"], burst=True)
    D.sfx(S6c + 0.05, "chalk", -8)
    D.ui("tag", t_24 + 0.1, S7, anchor=np.array([BED + 12.5, 14.6, 14.2]), text="24/7", icon="book", color=RED,
         scale=1.0)
    D.ui("xp_pop", t_day, S7, anchor=lambda t: me.head(t) + np.array([0, 0, 1.4]), text="SLEEP: 0", color=RED,
         scale=0.9)
    D.sfx(t_24 + 0.1, "ui_pop", -3)
    D.shot(S6c, S7, "dolly", "study_desk", "me", pos=(BED + 1.0, -9.5, 7.6), pos1=(BED + 1.0, -7.0, 7.4),
           tgt=(BED + 1.0, 6.0, 8.8), tgt1=(BED + 1.0, 6.0, 8.8), lens=24, lens1=27, punches=[(t_24 + 0.05, 0.07)])

    # =========================================================== S7 downgrade: 1,000,000 points / 50 years
    me.reset(S7)
    me.place(S7, seat[0], seat[1], sit_z(me, 2.45), 0.0)
    me.pose(S7, "phone", e="step", llf=88, lrf=88)
    me.set(S7, "step", held=PHONE)
    me.expr(S7, "determined")
    dad.reset(S7)
    dad.place(S7, BED + 7.0, 7.5, 0, yaw_to(-0.8, -1))
    dad.pose(S7, "arms_crossed", e="step")
    dad.expr(S7, "angry")
    t_dg = t_downgrade + 0.05
    me.osc(t_dg - 0.1, t_dg + 0.1, "arf", 8, 4.5)
    D.ui("dialog", S7 + 0.1, S8 - 0.02, title="DOWNGRADE DAD", icon="excl", y=0.1, scale=0.9,
         edge=[RED, [163, 91, 255]],
         lines=[{"text": "COST:", "t": t_cost - 0.05, "color": [200, 210, 255], "size": 36},
                {"text": "1,000,000 POINTS", "t": t_one, "color": GOLD, "size": 64, "big": True},
                {"text": "YOU HAVE: 55 POINTS", "t": t_at, "color": [255, 255, 255], "size": 38},
                {"text": "ESTIMATED TIME: 50 YEARS", "t": t_fifty, "color": RED, "size": 48, "big": True}],
         shake=[t_million + 0.05, t_fifty + 0.05])
    D.sfx(S7 + 0.1, "ui_open", -2)
    D.sfx(t_dg, "ui_click")
    D.sfx(t_one, "ui_pop", -2)
    D.sfx(t_million + 0.05, "error_buzz", -2)
    D.sfx(t_at, "ui_pop", -4)
    D.sfx(t_fifty + 0.05, "access_denied")
    me.expr(t_million + 0.1, "shocked")
    me.pose(t_million + 0.2, "shocked", e="out", llf=88, lrf=88)
    me.expr(t_fifty + 0.1, "cry")
    me.pose(t_years + 0.1, "disappointed", llf=88, lrf=88)
    me.shake(t_years + 0.1, S8, 3, 6)
    dad.expr(t_million + 0.2, "smug")
    D.sfx(t_years + 0.15, "sad_trombone", -6)
    phone_pt = lambda t: me.chest(t) + fwd_vec(0.0) * 1.4 + np.array([0, 0, 0.6])
    D.emit(t_million + 0.05, t_million + 0.2, "spark", track=phone_pt, rate=220, life=0.45, speed=6, spread=1.4,
           gravity=10, colors=["#ff3b5c", "#fff59d"], burst=True)
    D.emit(t_fifty + 0.05, t_fifty + 0.25, "pixel", track=phone_pt, rate=160, life=0.7, speed=5, spread=1.6,
           dir=(0, 0, 1), colors=["#ff3b5c", "#2d3436", "#ffffff"], burst=True)
    D.shot(S7, t_at - 0.05, "dolly", "downgrade", "me", pos=(BED + 1.0, -7.5, 7.4), pos1=(BED + 1.0, -6.3, 7.2),
           tgt=(BED + 1.5, 6.0, 8.4), tgt1=(BED + 1.5, 6.0, 8.4), lens=26, lens1=28,
           punches=[(t_million + 0.05, 0.06)])
    D.shot(t_at - 0.05, S8, "dolly", "fifty_years", "me", pos=(BED - 5.0, -6.5, 7.6), pos1=(BED - 4.4, -5.2, 7.4),
           tgt=(BED + 2.0, 6.0, 8.4), tgt1=(BED + 2.0, 6.0, 8.4), lens=28, lens1=31,
           punches=[(t_fifty + 0.05, 0.09)])

    # =========================================================== S8 factory reset -> baby dad
    t_fr = t_reset - 0.05
    D.ui("dialog", S8 + 0.02, S8b, title="OPTIONS", icon="excl", y=0.1, scale=0.9, edge=[CYAN, [163, 91, 255]],
         buttons=[{"text": "DOWNGRADE  1,000,000", "t": S8 + 0.05, "locked": True},
                  {"text": "FACTORY RESET - FREE", "t": t_free - 0.05, "press_t": t_fr, "color": MINT}],
         shake=[])
    D.sfx(S8 + 0.02, "ui_open", -3)
    D.sfx(t_free - 0.05, "ui_pop")
    D.sfx(t_fr, "ui_click")
    D.sfx(t_fr + 0.05, "glitch_digital", -3)
    D.emit(t_fr + 0.05, t_fr + 0.2, "sparkle", track=lambda t: me.chest(t) + fwd_vec(0.0) * 1.4 + np.array([0, 0, 0.6]),
           rate=220, life=0.6, speed=5, spread=1.6, colors=["#40ffaa", "#3dd5ff", "#ffffff"], burst=True)
    me.expr(S8, "think")
    me.expr(t_free, "smug")
    me.osc(t_fr - 0.12, t_fr + 0.1, "arf", 8, 4.5)
    D.shot(S8, S8b, "dolly", "reset_press", "me", pos=(BED + 1.0, -6.0, 7.2), pos1=(BED + 1.0, -5.2, 7.0),
           tgt=(BED + 1.5, 6.0, 8.4), lens=28, lens1=30, punches=[(t_fr, 0.08)])
    # the dad glitches, shrinks and pops back as a baby (exactly on "baby")
    dad_pos = (BED - 4.0, 1.0)
    me.reset(S8b)
    me.place(S8b, BED + 3.5, -2.0, 0, yaw_to(-1, 0.4))
    me.pose(S8b, "phone", e="step")
    me.set(S8b, "step", held=PHONE)
    me.expr(S8b, "surprised")
    dad.reset(S8b)
    dad.place(S8b, *dad_pos, 0, yaw_to(0.4, -1))
    dad.pose(S8b, "arms_crossed", e="step")
    dad.expr(S8b, "angry")
    dad.osc(t_instantly, t_baby, "twist", 12, 9)
    dad.expr(t_instantly + 0.1, "dizzy")
    t_sh0, t_sh1 = t_turned - 0.05, t_baby - 0.04
    dad.set(t_sh0, "linear", body=1.0, head=1.0)
    dad.set(t_sh1, "in", body=0.25, head=0.25)
    dad.set(t_sh1 + 0.01, "step", vis=0.0)
    D.emit(t_instantly, t_sh1, "pixel", track=lambda t: dad.chest(t), rate=120, life=0.6, speed=4, spread=1.6,
           colors=["#3dd5ff", "#b14bff", "#ffffff"], max=120)
    D.sfx(t_instantly, "glitch", -5)
    D.sfx(t_sh0, "shrink", -2)
    D.screen_fx("glitch", t_instantly, t_instantly + 0.3)
    baby.set(0, "step", vis=0.0)
    t_b = t_baby - 0.02
    baby.set(t_b, "step", vis=1.0)
    baby.place(t_b, *dad_pos, 0, yaw_to(0.4, -1))
    baby.pose(t_b, "baby_sit", e="step")
    baby.set(t_b, "step", body=0.2, head=0.2)
    baby.set(t_b + 0.3, "back", body=1.0, head=1.0)
    baby.expr(t_b, "surprised")
    baby.baby_wiggle(t_b + 0.2, S9)
    D.screen_fx("flash", t_b, t_b + 0.2)
    D.emit(t_b, t_b + 0.12, "sparkle", pos=(dad_pos[0], dad_pos[1], 2.0), rate=300, life=0.8, speed=7, spread=1.8,
           colors=["#ffffff", "#ffd23f", "#7fd3ff"], burst=True)
    D.sfx(t_b, "teleport", -3)
    D.sfx(t_b + 0.12, "baby_giggle", -2)
    D.ui("tag", t_b + 0.15, S9, anchor=lambda t: baby.head(t) + np.array([0, 0, 1.6]), text="FACTORY SETTINGS",
         icon="baby", color=CYAN, scale=0.85)
    me.expr(t_b + 0.1, "shocked")
    me.pose(t_b + 0.15, "shocked", e="out")
    D.shot(S8b, S9, "dolly", "baby_reveal", "dad_v6", pos=(BED - 1.5, -14.0, 5.0), pos1=(BED - 2.5, -10.5, 4.2),
           tgt=(BED - 3.0, 2.0, 8.4), tgt1=(BED - 3.5, 2.0, 3.8), lens=26, lens1=30,
           punches=[(t_b, 0.1)], shakes=[(t_b, 1.0)])

    # =========================================================== S9 ending: he has to raise his dad
    crib = np.array(room["marks"]["crib"])
    D.objects["crib"].set(S9, "step", vis=1.0)
    baby.reset(S9)
    baby.place(S9, crib[0] + 0.6, crib[1] - 0.2, 0, 0.0)
    baby.set(S9, "step", z=2.75 - 2.0 * baby.pr["legs"] * baby.scale + 0.9)
    baby.pose(S9, "baby_sit", e="step")
    baby.expr(S9, "cry")
    baby.shake(S9, T_END, 4, 7)
    baby.osc(S9, T_END, "hp", 6, 1.6)
    me.reset(S9)
    me.place(S9, crib[0] + 4.9, crib[1] - 0.6, 0, yaw_to(-1, -0.8))
    me.pose(S9, "point_fwd", e="step", arf=70, aro=-6)
    me.set(S9, "step", held=BOTTLE)
    me.expr(S9, "sleepy")
    me.osc(S9, T_END, "arf", 5, 2.2)
    me.expr(t_raise + 0.05, "sad")
    baby.expr(t_raise + 0.15, "laugh")
    baby.expr(t_himself + 0.2, "cry")
    D.sfx(S9, "baby_cry", -2)
    D.sfx(t_raise + 0.5, "baby_cry", -4)
    D.ui("notify", t_raise - 0.1, T_END, anchor=lambda t: baby.head(t) + np.array([0, 0, 1.2]),
         lines=["NEW QUEST", "RAISE YOUR DAD", "TIME LEFT: 18 YEARS"], reveal=[0.0, 0.25, t_himself - t_raise + 0.1],
         lift=0.0, scale=0.85)
    D.sfx(t_raise - 0.1, "notify")
    D.sfx(t_himself, "ui_pop", -3)
    D.sfx(S9, "amb_room", dur=T_END - S9 + 0.1)
    D.shot(S9, T_END + 0.1, "dolly", "raise_dad", "dad_baby", pos=(crib[0] + 4.2, crib[1] - 13.0, 8.6),
           pos1=(crib[0] + 3.8, crib[1] - 10.5, 8.0), tgt=(crib[0] + 2.6, crib[1] + 1.0, 7.4),
           tgt1=(crib[0] + 2.6, crib[1] + 1.0, 7.2), lens=26, lens1=30, punches=[(t_raise, 0.05)])
