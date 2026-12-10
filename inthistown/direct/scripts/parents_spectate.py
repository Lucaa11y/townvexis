"""Direction script: "In this town, your parents can spectate you." (first person: Jake, 19).

13 scenes synced to the narration words (D.find): gaming room (day), kitchen pizza, gaming + server
join, night town, gooning at night with both parents joining, laptop slam, ACCESS DENIED, secret map,
run through the night town with the ghost parents chasing, $500 entrance, bunker full of hiding
adults, privacy, notification, GRANDMA HAS JOINED THE SERVER, everybody runs.

Spectators are actors whose look has "spectator" (see-through ghost with a glowing rim, no shadow);
they float (hover) and spawn / despawn with a pop + particles so they never read as physical people.
Framing rule (V6 single-word captions): faces sit in the upper or lower part of the frame, full-width
UI in the upper band.  The gooning gag is pure slang + notifications + reactions: nothing explicit,
the laptop screen faces away from the camera and only shows a purple glow.
"""
from __future__ import annotations

import math

import numpy as np

from ...world import models_v7 as M7
from ...world.models_v5 import obj
from ...world.props import Prop
from ..actor import fwd_vec, yaw_to

GOLD = [255, 210, 63]
MINT = [64, 255, 170]
RED = [255, 59, 92]
CYAN = [61, 213, 255]
PINK = [255, 61, 242]
VIOLET = [163, 91, 255]

BED, HOME, BNK = 2200.0, 1000.0, 2600.0
KX, KY = 109.0, 20.5                     # club entrance (town), door at (KX, KY - 3.4)


def sit_z(a, seat_top):
    return seat_top - 2.0 * a.pr["legs"] * a.scale + 0.05


def spawn(D, a, t, x, y, hover, yaw, pose="arms_crossed", expr="annoyed", color=("#3dd5ff", "#ffffff"), sfx=True,
          gain=-3):
    """Spectator joins: pops in (scale 0.15 -> 1 with overshoot), sparkle burst, chime."""
    a.set(t - 1e-3, "step", vis=1.0)
    a.place(t - 1e-3, x, y, hover, yaw)
    a.pose(t - 1e-3, pose, e="step")
    a.expr(t - 1e-3, expr)
    a.set(t - 1e-3, "step", body=0.15, head=0.15)
    a.set(t + 0.32, "back", body=1.0, head=1.0)
    D.emit(t, t + 0.14, "sparkle", pos=(x, y, hover + 4.0 * a.scale), rate=260, life=0.7, speed=6, spread=1.8,
           colors=list(color), burst=True)
    if sfx:
        D.sfx(t, "spectator_join", gain)


def despawn(D, a, t, dur=0.3, color=("#3dd5ff", "#b14bff", "#ffffff")):
    """Spectator signal lost: shrinks into pixels."""
    a.set(t, "linear", body=1.0, head=1.0)
    a.set(t + dur, "in", body=0.1, head=0.1)
    a.set(t + dur + 0.01, "step", vis=0.0)
    D.emit(t, t + dur, "pixel", track=lambda tt, a=a: a.chest(tt), rate=150, life=0.7, speed=4, spread=1.6,
           colors=list(color), max=120)


def hover(a, t0, t1, amp=0.25, freq=0.7, phase=0.0):
    a.osc(t0, t1, "z", amp, freq, phase, fade=0.05)


def ghost_tag(D, a, t0, t1, text, color=CYAN, lift=1.5, scale=0.7):
    D.ui("tag", t0, t1, anchor=lambda t, a=a: a.head(t) + np.array([0, 0, lift * a.scale]), text=text, icon="eye",
         color=color, scale=scale)


# ------------------------------------------------------------------ the film
def direct(D):
    W = D.find
    T_END = D.duration
    # ---- narration marks
    t_parents, t_spectate, t_any = W("parents"), W("spectate"), W("any")
    t_i1 = W("i")
    t_order, t_pizza, t_mom, t_judging, t_food, t_choices = (W("order"), W("pizza"), W("mom"), W("judging"),
                                                              W("food"), W("choices"))
    t_every, t_gaming, t_she, t_joined1, t_server1 = W("every"), W("gaming"), W("she"), W("joined"), W("server")
    t_told, t_job = W("told"), W("job")
    t_but, t_night, t_decided, t_gooning = W("but"), W("night"), W("decided"), W("gooning")
    t_not, t_three, t_seconds, t_later = W("not"), W("three"), W("seconds"), W("later")
    t_both, t_parents2 = W("both"), W("parents", after=W("both"))
    t_joined2, t_spectator = W("joined", after=t_both), W("spectator")
    t_i_sl = W("i", after=t_spectator)
    t_slammed, t_laptop, t_shut = W("slammed"), W("laptop"), W("shut")
    t_immediately, t_looking, t_disable = W("immediately"), W("looking"), W("disable")
    t_thats, t_discovered, t_secret, t_underground, t_zone = (W("thats"), W("discovered"), W("secret"),
                                                              W("underground"), W("zone"))
    t_spectate2 = W("spectate", after=t_zone)
    t_i_paid, t_paid, t_five, t_hundred, t_dollars = (W("i", after=t_spectate2), W("paid"), W("five"), W("hundred"),
                                                      W("dollars"))
    t_get, t_inside = W("get", after=t_dollars), W("inside")
    t_and_s, t_somehow = W("and", after=t_inside), W("somehow")
    t_my_old, t_teachers = W("my", after=t_somehow), W("teachers")
    t_the_p, t_police, t_chief = W("the", after=t_teachers), W("police"), W("chief")
    t_and_m, t_even1, t_mayor1, t_hiding = W("and", after=t_chief), W("even"), W("mayor"), W("hiding")
    t_i_fin, t_finally, t_privacy = W("i", after=t_hiding), W("finally"), W("privacy")
    t_until, t_notification, t_appeared = W("until"), W("notification"), W("appeared")
    t_grandma, t_server2 = W("grandma"), W("server", after=t_appeared)
    t_bro, t_even2, t_mayor2, t_running = W("bro"), W("even", after=W("bro")), W("mayor", after=W("bro")), W("running")

    # scene cuts (on the first word of a sentence, a little ahead)
    S1, S2, S2b = 0.0, t_i1 - 0.06, t_mom - 0.08
    S3, S3b = t_every - 0.06, t_she - 0.08
    S4, S4b = t_but - 0.06, t_night + 0.26
    S5, S5b = t_not - 0.06, t_both - 0.1
    S6, S6b, S6c = t_i_sl - 0.06, t_laptop - 0.04, t_immediately - 0.06
    S7, S7b = t_thats - 0.06, t_zone - 0.2
    S7c = S7b + (t_i_paid - 0.06 - S7b) * 0.5
    S8, S8b = t_i_paid - 0.06, t_get - 0.1
    S9, S9b, S9c, S9d = t_and_s - 0.06, t_my_old - 0.06, t_the_p - 0.05, t_and_m - 0.05
    S10, S11, S12, S13 = t_i_fin - 0.06, t_until - 0.06, t_grandma - 0.05, t_bro - 0.06

    # ---- sets / locations / moods
    D.use_set("town", billboards=(("SPECTATOR MODE", "WATCH YOUR KIDS LIVE 24/7"),
                                  ("PARENT CAM", "NEVER MISS A MOMENT"),
                                  ("PRIVACY?", "NOT IN THIS TOWN")))
    room = D.use_set("bedroom")
    D.use_set("home")
    bnk = D.use_set("bunker")
    D.location("room_day", "bedroom", "bedroom")
    D.location("kitchen", "home", "kitchen")
    D.location("town_night", "town", "night_city")
    D.location("room_night", "bedroom", "bedroom_night")
    D.location("bunker", "bunker", "bunker")
    D.loc(S1, "room_day")
    D.loc(S2, "kitchen")
    D.loc(S3, "room_day")
    D.loc(S4, "town_night")
    D.loc(S4b, "room_night")
    D.loc(S7b, "town_night")
    D.loc(S9, "bunker")

    # objects of other films that live in the shared sets
    for oid in ("lot_sign", "fridge_lock", "bath_lock", "breakfast_dome", "chandelier"):
        if oid in D.objects:
            D.objects[oid].set(0, "step", vis=0.0)

    # ---- cast
    D.setup_cast([{"id": "jake", "held_items": ["phone", "pizza", "money"]}, "mom_spec", "dad_spec",
                  {"id": "grandma_spec", "scale": 2.1}, {"id": "teacher", "held_items": ["controller"]},
                  {"id": "teacher2", "held_items": ["controller"]}, {"id": "chief", "held_items": ["pizza"]},
                  "cop2", "mayor", "boss_a", {"id": "boss_b", "held_items": ["phone"]},
                  {"id": "bouncer", "held_items": ["money"], "scale": 1.15}, "town_a", "town_b", "town_d", "town_e"])
    jake, mom, dad, gma = D.actor("jake"), D.actor("mom_spec"), D.actor("dad_spec"), D.actor("grandma_spec")
    PHONE, PIZZA, MONEY = 1, 2, 3

    # ---- objects added by this film
    gm, gc = D.objects["gaming"], D.objects["gchair"]
    GY = 13.1                                            # gaming desk pulled to the wall (room for the chair)
    gm.set(0, "step", y=GY)
    CHY = 10.8
    gc.set(0, "step", x=BED + 4.2, y=CHY)
    ms = Prop(0, 0, 0)
    ms.box((0.6, 1.0, 0.3), (0, 0, 0.15), "#1e1e24", bevel=0.12)
    ms.box((0.1, 0.5, 0.05), (0, -0.2, 0.31), "#b14bff", "emit", glow=2.0, solid=False)
    ms.box((2.6, 2.2, 0.06), (0.3, 0.1, 0.0), "#2a2a30", solid=False, bevel=0.0)              # mouse pad
    D.add_object(obj("mouse", (BED + 2.6, GY - 0.9, 3.72), ms.parts))
    # pizza box on the kitchen table (delivered between the two kitchen shots)
    D.add_object(M7.pizza_box("pizzabox", HOME - 5.2, -1.0, 4.15, yaw=-90))
    D.objects["pizzabox"].set(0, "step", vis=0.0)
    # laptop on Jake's lap at night (screen faces him, away from the camera)
    for o in M7.laptop("laptop", 0, 0, 0, yaw=180, text="INCOGNITO"):
        D.add_object(o)
    lap, lid = D.objects["laptop"], D.objects["laptop_lid"]
    lap.set(0, "step", vis=0.0)
    lid.set(0, "step", vis=0.0)
    # club entrance in the town (sliding steel door)
    kparts, kobjs, k_handle, k_in = M7.club_entrance("club", KX, KY, 0)
    D.add_object(obj("club_body", (0, 0, 0), kparts))
    for o in kobjs:
        D.add_object(o)
    door = D.objects["club_door"]
    D.sets["town"]["lights_by_world"]["night_city"] = D.sets["town"]["lights_by_world"]["night_city"] + [
        {"kind": "point", "p": [KX - 1.0, KY - 9.0, 9.0], "energy": 2600, "color": "#ffc6f0", "radius": 1.0}]
    door_x0 = door.spec["pivot"][0]

    # ================================================================= S1 hook: mom spectates the gamer
    seat_top = 2.8
    JX = BED + 4.2                                       # rig: sh_r is on world -x when facing +y
    kb_l = np.array([BED + 5.4, GY - 1.0, 3.95])
    mouse_p = np.array([BED + 2.6, GY - 0.9, 3.95])

    def gaming_pose(t0, t1, intense=True):
        jake.reset(t0)
        jake.set(t0, "step", vis=1.0, held=0)
        jake.place(t0, JX, CHY, sit_z(jake, seat_top), 180.0)
        jake.pose(t0, "sit", e="step", lean=12)
        jake.reach(t0, t0 + 0.01, kb_l, side="l", hold=t1 - t0, release=0, label="keyboard", lean=12)
        jake.reach(t0, t0 + 0.01, mouse_p, side="r", hold=t1 - t0, release=0, label="mouse", lean=12)
        if intense:
            jake.osc(t0, t1, "alf", 2.5, 7.0)                  # typing
            jake.osc(t0, t1, "aro", 1.5, 4.0)                  # mouse flicks
            jake.osc(t0, t1, "twist", 2.0, 1.3)

    gaming_pose(S1, S2)
    jake.expr(S1, "determined")
    D.sfx(0.0, "amb_room", dur=S2 + 0.1)
    D.sfx(0.0, "loop_keyboard", -6, dur=S2, fade=0.05)
    for k in range(5):
        D.sfx(0.15 + k * 0.42, "mouse_click", -8, min_gap=0.05)
    t_sp = t_parents + 0.02
    spawn(D, mom, t_sp, BED + 0.6, 6.4, 1.1, yaw_to(1.0, 0.6), expr="annoyed")
    hover(mom, t_sp, S2)
    mom.set(S2, "step", vis=0.0)
    ghost_tag(D, mom, t_sp + 0.3, S2, "MOM", CYAN)
    D.ui("toast", t_spectate - 0.05, S2, title="PARENT SPECTATOR MODE", text="STATUS: ACTIVE", icon="eye",
         color=CYAN, y=0.12)
    D.sfx(t_spectate - 0.05, "notify", -2)
    jake.set(t_any - 0.1, "inout", hy=-55)                     # glance over the shoulder
    jake.expr(t_any, "annoyed")
    D.shot(S1, S2, "dolly", "hook_room", "jake", pos=(BED + 12.8, 14.2, 9.0), pos1=(BED + 11.4, 13.8, 8.4),
           tgt=(BED + 2.4, 8.6, 3.6), tgt1=(BED + 2.6, 8.6, 3.4), lens=20, lens1=23, punches=[(t_sp + 0.05, 0.06)])

    # ================================================================= S2 kitchen: pizza order (phone)
    jake.reset(S2)
    jx, jy = HOME - 9.8, -1.0
    jake.place(S2, jx, jy, sit_z(jake, 2.6), 90.0)
    jake.pose(S2, "phone", e="step", llf=88, lrf=88)
    jake.set(S2, "step", held=PHONE)
    jake.expr(S2, "smug")
    t_press = t_pizza + 0.12
    jake.osc(t_press - 0.12, t_press + 0.1, "arf", 8, 4.5)
    D.ui("dialog", S2 + 0.04, S2b, title="PIZZA ORDER", icon="excl", y=0.08, scale=0.86, edge=[GOLD, [255, 138, 0]],
         lines=[{"text": "PINEAPPLE PIZZA  x2", "t": S2 + 0.1, "color": [255, 255, 255], "size": 46},
                {"text": "+ 6 ENERGY DRINKS", "t": t_order, "color": MINT, "size": 42}],
         buttons=[{"text": "ORDER NOW  $38", "t": S2 + 0.15, "press_t": t_press, "color": GOLD}])
    D.sfx(S2 + 0.04, "ui_open", -2)
    D.sfx(t_press, "ui_click")
    D.sfx(t_press + 0.05, "purchase", -2)
    D.sfx(S2, "amb_room", dur=S3 - S2 + 0.1)
    D.shot(S2, S2b, "dolly", "pizza_order", "jake", pos=(HOME - 1.0, -7.0, 10.0), pos1=(HOME - 2.6, -5.6, 9.6),
           tgt=(HOME - 9.2, -0.6, 7.6), tgt1=(HOME - 9.2, -0.6, 7.5), lens=26, lens1=29, punches=[(t_press, 0.05)])

    # pizza delivered: Jake eats a slice, mom spawns and judges
    jake.reset(S2b)
    jake.place(S2b, jx, jy, sit_z(jake, 2.6), 90.0)
    jake.pose(S2b, "sit", e="step", arf=118, aro=-18)          # slice at the mouth
    jake.set(S2b, "step", held=PIZZA)
    jake.expr(S2b, "happy")
    jake.osc(S2b, t_judging, "arf", 6, 2.4)                    # bites
    D.objects["pizzabox"].set(S2b, "step", vis=1.0)
    t_m = t_mom + 0.02
    spawn(D, mom, t_m, HOME - 3.2, 3.2, 1.0, yaw_to(-1.0, -0.9), pose="stand", expr="annoyed")
    hover(mom, t_m, S3)
    mom.pose(t_judging - 0.05, "point_fwd", arf=70, lean=10)
    mom.expr(t_judging, "angry")
    mom.set(S3, "step", vis=0.0)
    ghost_tag(D, mom, t_m + 0.3, t_judging - 0.05, "MOM", CYAN)
    D.ui("bubble", t_judging - 0.05, S3, anchor=lambda t: mom.head(t), text="PINEAPPLE?! EW.", speaker="MOM",
         speaker_color=CYAN, color=RED, size=60, side=-1, lift=1.4, shake=[t_food])
    D.ui("tag", t_food, S3, anchor=np.array([HOME - 5.2, -1.0, 7.2]), text="FOOD CHOICES: 1/10", icon="pizza",
         color=RED, scale=0.85)
    D.sfx(t_judging - 0.05, "ui_pop", -2)
    D.sfx(t_food, "error_buzz", -6)
    jake.pose(t_food + 0.1, "sit", arf=40, aro=0)
    jake.expr(t_food + 0.05, "annoyed")
    D.shot(S2b, S3, "dolly", "pizza_judge", "mom_spec", pos=(HOME - 4.6, -15.5, 9.4), pos1=(HOME - 5.0, -13.5, 9.0),
           tgt=(HOME - 6.0, 1.5, 4.4), tgt1=(HOME - 6.0, 1.5, 4.2), lens=24, lens1=26, punches=[(t_m + 0.05, 0.05)])

    # ================================================================= S3 gaming: she joins the server
    gaming_pose(S3, S4)
    jake.expr(S3, "determined")
    D.sfx(S3, "amb_room", dur=S4 - S3 + 0.1)
    D.sfx(S3, "loop_keyboard", -5, dur=t_job - S3, fade=0.05)
    for k in range(6):
        D.sfx(S3 + 0.2 + k * 0.33, "mouse_click", -7, min_gap=0.05)
    D.ui("xp_pop", t_gaming, S3b, anchor=lambda t: jake.head(t) + np.array([0, 0, 1.6]), text="WIN STREAK 7",
         color=GOLD, scale=0.9)
    D.sfx(t_gaming, "xp_pop_1", -4)
    D.shot(S3, S3b, "dolly", "gamer_face", "jake", pos=(BED + 10.8, 14.3, 7.0), pos1=(BED + 9.8, 14.1, 6.8),
           tgt=(JX, CHY + 0.4, 3.6), tgt1=(JX, CHY + 0.4, 3.6), lens=26, lens1=30)
    t_j = t_joined1 + 0.02
    D.ui("toast", t_joined1 - 0.04, S4, title="MOM JOINED THE SERVER", text="SPECTATOR  -  PARENT", icon="eye",
         color=CYAN, y=0.1, **{"from": "left"})
    D.sfx(t_joined1 - 0.04, "notify", -2)
    spawn(D, mom, t_j, BED + 1.2, 6.2, 1.0, yaw_to(1.0, 1.0), pose="arms_crossed", expr="annoyed")
    hover(mom, t_j, S4)
    mom.set(S4, "step", vis=0.0)
    mom.pose(t_told, "point_fwd", arf=80)
    mom.expr(t_told, "angry")
    D.ui("bubble", t_told - 0.02, S4, anchor=lambda t: mom.head(t), text="GET A JOB!", speaker="MOM",
         speaker_color=CYAN, color=RED, size=84, side=-1, lift=1.5, shake=[t_job])
    D.sfx(t_told, "ui_pop", -1)
    D.sfx(t_job, "sting", -8)
    jake.set(t_told + 0.1, "inout", hy=40)
    jake.expr(t_told + 0.1, "annoyed")
    jake.pose(t_job + 0.12, "disappointed", llf=88, lrf=88, dur=0.3)
    jake.expr(t_job + 0.1, "sad")
    D.shot(S3b, S4, "dolly", "server_join", "jake", pos=(BED + 12.6, 14.2, 8.8), pos1=(BED + 11.6, 13.8, 8.2),
           tgt=(BED + 3.0, 8.4, 3.6), tgt1=(BED + 3.0, 8.4, 3.4), lens=19, lens1=21,
           punches=[(t_j + 0.05, 0.05), (t_job, 0.06)])

    # ================================================================= S4 night town -> night room
    D.sfx(S4, "amb_night_city", -2, dur=S4b - S4 + 0.2)
    D.shot(S4, S4b, "dolly", "night_house", None, pos=(15.0, -26.0, 16.0), pos1=(15.0, -19.0, 13.0),
           tgt=(15.0, 40.0, 14.0), tgt1=(15.0, 40.0, 12.0), lens=24, lens1=26)
    D.sfx(S4b, "amb_night", -4, dur=S7b - S4b + 0.2)
    # Jake on the bed, laptop on his lap
    bx, by = BED - 12.5, 7.5
    JBX, JBY = bx, by + 2.6
    bed_top = 3.18
    jz = sit_z(jake, bed_top)
    LAPY = JBY - 1.6
    LAPZ = bed_top + 0.55                                    # on his thighs
    lap.set(S4b, "step", vis=1.0, x=JBX, y=LAPY, z=LAPZ, rz=180.0, sx=0.8, sy=0.8, sz=0.8)
    lid.set(S4b, "step", vis=1.0, rx=-15.0)
    jake.reset(S4b)
    jake.set(S4b, "step", vis=1.0, held=0)
    jake.place(S4b, JBX, JBY, jz, 0.0)
    jake.pose(S4b, "sit", e="step", alf=45, arf=45, hp=18)
    jake.expr(S4b, "think")
    jake.set(t_night + 0.35, "inout", hy=55)                  # look left ...
    jake.set(t_night + 0.7, "inout", hy=-55)                  # ... right
    jake.set(t_decided + 0.35, "inout", hy=0)
    jake.expr(t_decided + 0.3, "smug")
    key_p = np.array([JBX + 0.6, LAPY + 0.4, LAPZ + 0.25])
    jake.reach(t_gooning - 0.2, t_gooning + 0.02, key_p, side="r", hold=0.1, release=0.25, label="toggle")
    D.ui("toggle", S4b + 0.35, S5 + 0.4, label="GOONING MODE", press_t=t_gooning + 0.03, color=PINK, y=0.14)
    D.sfx(S4b + 0.35, "ui_open", -4)
    D.sfx(t_gooning + 0.03, "ui_click")
    D.sfx(t_gooning + 0.08, "magic", -6)
    D.glow(S4b, S7b, (0.72, 0.45, 1.0), 4200)                 # purple laptop light on his face
    D.shot(S4b, S5, "dolly", "night_look", "jake", pos=(BED - 4.0, 0.0, 9.2), pos1=(BED - 5.6, 1.4, 8.8),
           tgt=(JBX, JBY - 0.5, 7.6), tgt1=(JBX, JBY - 0.5, 7.5), lens=26, lens1=30, punches=[(t_gooning, 0.06)])

    # ================================================================= S5 three seconds later: BOTH parents
    jake.reset(S5)
    jake.place(S5, JBX, JBY, jz, 0.0)
    jake.pose(S5, "sit", e="step", alf=45, arf=45, hp=18)
    jake.expr(S5, "smug")
    for k, (tt, txt) in enumerate(((S5 + 0.02, "0:01"), (t_three, "0:02"), (t_later, "0:03"))):
        D.ui("tag", tt, (t_three, t_later, S5b)[k], anchor=np.array([JBX + 3.4, JBY - 1.0, 9.6]), text=txt,
             icon="excl", color=GOLD, scale=0.8, fade=False)
        D.sfx(tt, "tick", -4)
    D.shot(S5, S5b, "dolly", "night_close", "jake", pos=(BED - 7.5, 1.2, 7.8), pos1=(BED - 8.2, 2.2, 7.6),
           tgt=(JBX, JBY, 6.6), tgt1=(JBX, JBY, 6.5), lens=30, lens1=33)
    tb = t_both - 0.01
    spawn(D, mom, tb, BED - 18.2, 8.6, 1.1, yaw_to(1.0, 0.15), pose="arms_crossed", expr="angry", gain=-2)
    spawn(D, dad, tb + 0.06, BED - 6.4, 9.0, 1.1, yaw_to(-1.0, 0.15), pose="hands_hips", expr="shocked", sfx=False)
    for a in (mom, dad):
        hover(a, tb, S7b, phase=1.0 if a is dad else 0.0)
    dad.expr(t_joined2, "angry")
    D.ui("toast", tb, S6 + 0.3, title="MOM IS SPECTATING", text="PARENT JOINED", icon="eye", color=CYAN, y=0.07)
    D.ui("toast", tb + 0.14, S6 + 0.3, title="DAD IS SPECTATING", text="PARENT JOINED", icon="eye", color=CYAN,
         y=0.155, **{"from": "left"})
    ghost_tag(D, mom, tb + 0.35, S6, "MOM")
    ghost_tag(D, dad, tb + 0.4, S6, "DAD")
    D.sfx(tb, "meme_boom")
    D.sfx(tb + 0.02, "notify", -3)
    D.sfx(tb + 0.14, "notify", -5)
    D.screen_fx("flash", tb, tb + 0.18)
    jake.expr(tb + 0.08, "shocked")
    jake.pose(tb + 0.2, "surprised", llf=88, lrf=88, dur=0.15)
    jake.shake(tb + 0.2, S6, 3, 9)
    D.overlays.append({"type": "grade", "t0": tb, "t1": S6, "sat": 1.1, "contrast": 1.12})
    D.shot(S5b, S6, "dolly", "both_parents", "jake", pos=(BED - 12.5, -9.5, 11.2), pos1=(BED - 12.5, -6.0, 10.4),
           tgt=(BED - 12.5, 8.8, 7.8), tgt1=(BED - 12.5, 8.8, 7.6), lens=21, lens1=24,
           punches=[(tb + 0.02, 0.16)], shakes=[(tb + 0.02, 1.4)])

    # ================================================================= S6 slam the laptop, ACCESS DENIED
    jake.reset(S6)
    jake.place(S6, JBX, JBY, jz, 0.0)
    jake.pose(S6, "sit", e="step", alf=45, arf=45, hp=18)
    jake.expr(S6, "scared")
    t_c = t_slammed + 0.06                                    # hands meet the lid half-way down
    hinge = np.array([JBX, LAPY - 0.98, LAPZ + 0.15])
    lid.set(t_c - 0.14, "linear", rx=-15.0)
    lid.set(t_c, "in", rx=35.0)
    lid.set(t_c + 0.09, "in", rx=90.0)
    top_c = hinge + np.array([0, 1.92 * math.cos(math.radians(55)), 1.92 * math.sin(math.radians(55))])
    top_s = hinge + np.array([0, 1.35, 0.3])                 # hands push the lid down at its middle
    for side, dx in (("l", -0.9), ("r", 0.9)):
        jake.reach(t_c - 0.14, t_c, top_c + np.array([dx, 0, 0]), side=side, hold=0.0, release=0, label="lid")
        jake.reach(t_c, t_c + 0.09, top_s + np.array([dx, 0, 0.1]), side=side, hold=0.35, release=0.25,
                   label="lid_shut")
    D.sfx(t_c + 0.09, "laptop_slam")
    D.emit(t_c + 0.09, t_c + 0.2, "dust", pos=tuple(top_s + np.array([0, -1.0, 0.2])), rate=120, life=0.5, speed=3,
           spread=1.4, colors=["#d6c7ff", "#ffffff"], burst=True)
    D.shot(S6, S6b, "dolly", "laptop_slam", "laptop", pos=(BED - 8.6, 4.4, 6.4), pos1=(BED - 9.0, 5.0, 6.2),
           tgt=(JBX, LAPY + 0.3, 4.6), tgt1=(JBX, LAPY + 0.3, 4.4), lens=30, lens1=32,
           punches=[(t_c + 0.09, 0.1)], shakes=[(t_c + 0.09, 1.0)])
    # he spins round: both ghosts right behind him, waving
    jake.set(S6b + 0.05, "inout", twist=-25, hy=-50)
    jake.expr(S6b, "scared")
    jake.set(S6c - 0.3, "inout", twist=20, hy=45)
    mom.pose(S6b, "stand", dur=0.1)
    mom.osc(S6b + 0.05, S6c, "arf", 18, 3.5, bias=140)
    mom.expr(S6b, "smile")
    dad.pose(S6b, "stand", dur=0.1)
    dad.osc(S6b + 0.1, S6c, "alf", 18, 3.5, bias=140)
    dad.expr(S6b, "smug")
    D.sfx(S6b + 0.05, "comedy_slide", -6)
    D.shot(S6b, S6c, "dolly", "ghosts_wave", "jake", pos=(BED - 12.5, -4.5, 12.0), pos1=(BED - 12.5, -3.5, 11.4),
           tgt=(BED - 12.5, 9.0, 8.6), tgt1=(BED - 12.5, 9.0, 8.4), lens=22, lens1=24)
    # phone: disable spectator mode -> ACCESS DENIED
    jake.reset(S6c)
    jake.place(S6c, JBX, JBY, jz, 0.0)
    jake.pose(S6c, "phone", e="step", llf=88, lrf=88)
    jake.set(S6c, "step", held=PHONE)
    jake.expr(S6c, "desperate")
    t_dis = t_disable + 0.06
    jake.osc(t_dis - 0.12, t_dis + 0.1, "arf", 8, 4.5)
    D.ui("dialog", S6c + 0.04, S7, title="SPECTATOR SETTINGS", icon="eye", y=0.075, scale=0.86, edge=[CYAN, VIOLET],
         lines=[{"text": "PARENTS WATCHING: 2", "t": S6c + 0.1, "color": [255, 255, 255], "size": 42}],
         buttons=[{"text": "DISABLE SPECTATOR MODE", "t": t_looking - 0.1, "press_t": t_dis, "color": RED,
                   "color2": [255, 138, 0]}],
         stamp={"text": "ACCESS DENIED", "t": t_dis + 0.22, "color": RED, "size": 80, "at": 0.5, "angle": 6, "fill": (20, 12, 30)},
         shake=[t_dis + 0.22])
    D.sfx(S6c + 0.04, "ui_open", -3)
    D.sfx(t_dis, "ui_click")
    D.sfx(t_dis + 0.22, "access_denied")
    D.sfx(t_dis + 0.24, "stamp", -4)
    jake.expr(t_dis + 0.25, "cry")
    jake.shake(t_dis + 0.25, S7, 3, 7)
    for a in (mom, dad):
        a.reset(S6c)
        a.pose(S6c, "arms_crossed", e="step")
        a.expr(S6c, "smug")
        a.osc(t_dis + 0.2, S7, "hy", 22, 2.6)                 # head shake: no
    D.shot(S6c, S7, "dolly", "access_denied", "jake", pos=(BED - 12.5, -2.5, 10.0), pos1=(BED - 12.5, -0.6, 9.6),
           tgt=(BED - 12.5, 9.0, 9.4), tgt1=(BED - 12.5, 9.0, 9.2), lens=22, lens1=24, punches=[(t_dis + 0.22, 0.07)])

    # ================================================================= S7 secret map -> run through town
    jake.reset(S7)
    jake.place(S7, JBX, JBY, jz, 0.0)
    jake.pose(S7, "phone", e="step", llf=88, lrf=88)
    jake.set(S7, "step", held=PHONE)
    jake.expr(S7, "sad")
    jake.expr(t_secret, "surprised")
    jake.expr(t_underground + 0.15, "grin")
    D.ui("map", S7 + 0.03, S7b, title="SECRET MAP", y=0.21, scale=0.92, keys=[(t_discovered, 0.0), (t_secret, 1.0)],
         pin_t=t_secret - 0.05, label="NO SPECTATOR ZONE", color=PINK)
    D.sfx(S7 + 0.03, "ui_open", -2)
    D.sfx(t_secret - 0.05, "reveal_swell", -4)
    D.sfx(t_underground, "ui_pop", -2)
    D.shot(S7, S7b, "dolly", "map_face", "jake", pos=(BED - 7.6, 1.6, 6.6), pos1=(BED - 8.4, 2.4, 6.5),
           tgt=(JBX, JBY, 7.6), tgt1=(JBX, JBY, 7.6), lens=28, lens1=32, punches=[(t_secret, 0.05)])
    lap.set(S7b, "step", vis=0.0)
    lid.set(S7b, "step", vis=0.0)
    # out of the front door, down the path ...
    jake.reset(S7b)
    jake.set(S7b, "step", held=0)
    jake.expr(S7b, "determined")
    t_r1 = jake.move(S7b, [(15.0, 36.5), (15.0, 15.0), (24.0, 11.0)], t1=S7c + 0.05, run=True)
    for a, dx, dz, ph in ((mom, -2.6, 1.6, 0.0), (dad, 2.6, 1.9, 1.0)):
        a.reset(S7b)
        a.set(S7b, "step", vis=1.0, body=1.0, head=1.0)
        a.pose(S7b, "point_fwd", e="step", arf=80, lean=18)
        a.expr(S7b, "angry")
        a.follow(S7b, S7c, lambda t, dx=dx, dz=dz: (jake.pos(max(S7b, t - 0.45))[0] + dx,
                                                    jake.pos(max(S7b, t - 0.45))[1] + 2.0,
                                                    dz + 0.25 * math.sin(t * 4.0), jake.yaw_at(t)))
    D.sfx(S7b, "door_slam", -4)
    for k in range(int((S7c - S7b) / 0.17)):
        D.sfx(S7b + 0.05 + k * 0.17, f"step_run_{k % 4}", -6, min_gap=0.05)
    D.shot(S7b, S7c, "dolly", "run_out", "jake", pos=(26.0, 9.0, 5.0), pos1=(24.5, 8.0, 5.2),
           tgt=(15.0, 26.0, 7.5), tgt1=(17.0, 16.0, 6.0), lens=22, lens1=24)
    # ... along the night street, the ghost parents chasing
    jake.move(S7c, [(55.0, 10.5), (92.0, 10.5)], t1=S8 - 0.01, run=True)
    for a, dy, dz, lag in ((mom, 1.6, 1.4, 0.38), (dad, -1.4, 1.9, 0.55)):
        a.follow(S7c, S8, lambda t, dy=dy, dz=dz, lag=lag: (jake.pos(t)[0] - 7.0 - 3.0 * lag, jake.pos(t)[1] + dy,
                                                            dz + 0.3 * math.sin(t * 4.5 + lag * 5), 90.0))
    for k in range(int((S8 - S7c) / 0.16)):
        D.sfx(S7c + 0.03 + k * 0.16, f"step_run_{k % 4}", -6, min_gap=0.05)
    D.sfx(S7b, "whoosh", -6)
    walkers = [("town_a", (95.0, 9.0), (70.0, 9.0)), ("town_e", (72.0, 12.6), (72.5, 12.6))]
    for cid, p0, p1 in walkers:
        a = D.show(cid, S7c, S8, *p0, 0, yaw_to(p1[0] - p0[0], p1[1] - p0[1] + 1e-3))
        if p0 != p1:
            a.move(S7c, [p0, p1], t1=S8, run=True)
        else:
            a.pose(S7c, "phone", e="step")
            a.expr(S7c, "neutral")
            a.set(S7c + 0.5, "inout", hy=-60)
            a.expr(S7c + 0.5, "shocked")
    D.shot(S7c, S8, "track", "run_street", "jake", fn=lambda t: jake.pos(t), offset=(-3.0, -13.0, 6.5),
           offset1=(2.0, -12.0, 6.0), look=(2.0, 0.0, 1.2), lens=22, lens1=22)

    # ================================================================= S8 $500 entry
    bouncer = D.actor("bouncer")
    P = np.array([KX - 1.2, KY - 7.4, 4.6])                    # hand-over point
    jx8, jy8 = jake.reach_spot(P, yaw_to(-1, 0), side="r")
    bx8, by8 = bouncer.reach_spot(P, yaw_to(1, 0), side="r")
    jake.reset(S8)
    jake.move(S8, [(jx8 - 6.0, jy8 - 1.5), (jx8, jy8)], t1=t_paid + 0.05, run=True)
    jake.set(S8, "step", held=MONEY)
    jake.hands_busy(S8, t_paid + 0.05)
    jake.expr(S8, "determined")
    jake.turn(t_paid + 0.15, yaw_to(-1, 0), 0.15)
    t_hand = t_hundred + 0.05
    jake.reach(t_paid + 0.1, t_hand, P, side="r", hold=0.12, release=0.3, label="pay")
    jake.set(t_hand + 0.06, "step", held=0)
    D.show("bouncer", S8, S9, bx8, by8, 0, yaw_to(1, 0))
    bouncer.pose(S8, "arms_crossed", e="step")
    bouncer.expr(S8, "annoyed")
    bouncer.pose(t_five - 0.2, "stand", dur=0.2)
    bouncer.reach(t_five - 0.05, t_hand, P, side="r", hold=0.12, release=0.35, label="take")
    bouncer.set(t_hand + 0.06, "step", held=1)
    bouncer.expr(t_hand + 0.1, "smug")
    D.ui("tag", t_five - 0.05, S8b, anchor=lambda t: jake.head(t) + np.array([0, 0, 1.7]), text="$500",
         icon="cash", color=MINT, scale=0.85)
    D.ui("xp_pop", t_dollars, S8b + 0.2, anchor=lambda t: jake.head(t) + np.array([0, 0, 1.2]), text="-$500",
         color=RED, scale=1.0)
    D.ui("tag", t_dollars + 0.15, S9, anchor=lambda t: bouncer.head(t) + np.array([0, 0, 1.6]), text="PAID",
         icon="check", color=MINT, scale=0.8)
    D.sfx(t_hand, "cash")
    D.sfx(t_hand + 0.08, "coins", -6)
    D.sfx(t_dollars + 0.15, "ui_pop", -3)
    D.sfx(S8, "amb_night_city", -4, dur=S9 - S8 + 0.1)
    for a, xo, yo in ((mom, -7.5, -1.0), (dad, -9.5, 1.8)):
        a.reset(S8)
        a.place(S8, jx8 + xo, jy8 + yo, 1.2, 90.0)
        a.pose(S8, "arms_crossed", e="step")
        a.expr(S8, "annoyed")
        hover(a, S8, S9)
    D.shot(S8, S8b, "dolly", "pay_bouncer", "jake", pos=(KX - 2.0, -3.5, 7.0), pos1=(KX - 2.0, -1.5, 6.8),
           tgt=(KX - 1.5, KY - 4.0, 8.0), tgt1=(KX - 1.5, KY - 4.0, 7.8), lens=22, lens1=24,
           punches=[(t_hand, 0.06)])
    # the door slides open, Jake walks in, the spectators lose the signal
    t_op = t_get - 0.05
    door.set(t_op, "linear", x=door_x0)
    door.set(t_op + 0.4, "out", x=door_x0 + 4.9)
    D.sfx(t_op - 0.1, "door_buzz", -2)
    D.sfx(t_op + 0.05, "whoosh_short", -6)
    D.emit(t_op + 0.1, t_op + 0.6, "sparkle", pos=(KX, KY - 3.6, 4.5), rate=60, life=0.8, speed=2.5, spread=2.4,
           colors=["#ff3df2", "#b14bff", "#ffffff"])
    jake.move(t_inside - 0.1, [(jx8, jy8), (KX, KY - 5.0), (KX, KY - 2.6)], t1=S9, run=False)
    for k, a in enumerate((mom, dad)):
        despawn(D, a, t_inside + 0.08 * k)
    D.ui("tag", t_inside, S9, anchor=np.array([jx8 - 8.5, jy8, 9.0]), text="SIGNAL LOST", icon="eye", color=RED,
         scale=0.85)
    D.sfx(t_inside, "glitch_digital", -3)
    D.shot(S8b, S9, "dolly", "door_open", "jake", pos=(KX + 5.5, KY - 17.0, 7.8), pos1=(KX + 4.0, KY - 14.0, 7.2),
           tgt=(KX - 0.5, KY - 3.0, 6.2), tgt1=(KX - 0.5, KY - 3.0, 6.0), lens=22, lens1=24)

    # ================================================================= S9 the bunker: everybody is hiding here
    for a in (mom, dad):
        a.set(S9, "step", vis=0.0)
    m = bnk["marks"]
    D.sfx(S9, "amb_lounge", -3, dur=S11 + 0.2 - S9, fade=0.2)
    D.sfx(S9, "amb_crowd", -10, dur=S11 + 0.2 - S9)
    # residents: each does his own thing (S9 .. end)
    sofa_t = (("teacher", BNK - 17.2, -4.5), ("teacher2", BNK - 17.2, 0.5))
    for cid, x, y in sofa_t:
        a = D.show(cid, S9, T_END + 0.1, x, y, sit_z(D.actor(cid), 2.65), -90.0)
        a.pose(S9, "sit", e="step", alf=55, alo=-12, arf=55, aro=-12, lean=-4)
        a.set(S9, "step", held=1)
        a.expr(S9, "determined" if cid == "teacher" else "laugh")
        a.osc(S9, S12, "twist", 6, 0.9 + 0.3 * (cid == "teacher2"))
        a.osc(S9, S12, "arf", 5, 5.5)
    chief = D.show("chief", S9, T_END + 0.1, BNK + 12.8, 10.0, sit_z(D.actor("chief"), 3.17), 0.0)
    chief.pose(S9, "sit", e="step", arf=110, aro=-20)
    chief.set(S9, "step", held=1)
    chief.expr(S9, "happy")
    chief.osc(S9, S12, "arf", 8, 1.6)
    cop2 = D.show("cop2", S9, T_END + 0.1, BNK + 25.0, -12.0, 0, 90.0)
    cop2.pose(S9, "drive", e="step")
    cop2.expr(S9, "determined")
    cop2.osc(S9, S12, "arf", 6, 6.0)
    cop2.osc(S9, S12, "twist", 5, 1.1)
    td = D.show("town_d", S9, T_END + 0.1, BNK + 25.0, -7.6, 0, 90.0)
    td.pose(S9, "drive", e="step")
    td.expr(S9, "laugh")
    td.osc(S9, S12, "alf", 6, 5.0)
    mayor = D.show("mayor", S9, T_END + 0.1, BNK + 0.5, 9.4, sit_z(D.actor("mayor"), 2.65), 0.0)
    mayor.pose(S9, "sit", e="step", llf=88, lrf=88)
    mayor.expr(S9, "smug")
    ba = D.show("boss_a", S9, T_END + 0.1, BNK + 6.2, -6.6, 0, yaw_to(1, 0.6))
    ba.pose(S9, "point_fwd", e="step", arf=70, alf=60, lean=24)
    ba.expr(S9, "determined")
    ba.osc(S9 + 0.6, S12, "arf", 10, 1.2)
    bb = D.show("boss_b", S9, T_END + 0.1, BNK + 15.5, -7.4, 0, yaw_to(-0.6, 1))
    bb.pose(S9, "phone", e="step")
    bb.set(S9, "step", held=1)
    bb.expr(S9, "laugh")
    tb_ = D.show("town_b", S9, T_END + 0.1, BNK + 19.0, 9.8, 0, 0.0)
    tb_.pose(S9, "point_fwd", e="step", arf=60)
    tb_.expr(S9, "happy")
    ta = D.show("town_a", S9, T_END + 0.1, BNK - 22.5, 10.2, sit_z(D.actor("town_a"), 2.65), 0.0)
    ta.pose(S9, "relax", e="step", llf=88, lrf=88)
    ta.expr(S9, "sleepy")
    # Jake walks in (OTS reveal)
    jake.reset(S9)
    jake.set(S9, "step", held=0)
    jake.move(S9, [(BNK - 4.0, -21.0), (BNK - 3.5, -15.0)], t1=S9b + 0.2)
    jake.expr(S9, "surprised")
    D.shot(S9, S9b, "dolly", "bunker_reveal", "jake", pos=(BNK - 8.0, -34.0, 12.5), pos1=(BNK - 6.5, -29.0, 11.0),
           tgt=(BNK + 1.0, 4.0, 6.0), tgt1=(BNK + 1.0, 4.0, 5.6), lens=18, lens1=20)
    D.sfx(S9, "reveal_swell", -6)
    # my old teachers (sofa, gaming)
    for cid, lbl in (("teacher", "MR. GRIMM - MATH"), ("teacher2", "MS. PARK - HISTORY")):
        a = D.actor(cid)
        D.ui("tag", t_teachers - 0.05 + (0.12 if cid == "teacher2" else 0), S9c,
             anchor=lambda t, a=a: a.head(t) + np.array([0, 0, 1.5]), text=lbl, icon="book", color=CYAN, scale=0.72)
    D.sfx(t_teachers - 0.05, "ui_pop", -3)
    D.sfx(S9b, "loop_keyboard", -14, dur=S9c - S9b)
    D.shot(S9b, S9c, "dolly", "teachers", "teacher", pos=(BNK - 7.0, -10.5, 8.6), pos1=(BNK - 8.0, -8.5, 8.2),
           tgt=(BNK - 18.0, -1.8, 6.6), tgt1=(BNK - 18.0, -1.8, 6.4), lens=24, lens1=27)
    # the police chief (bar, eating pizza)
    D.ui("tag", t_chief - 0.05, S9d, anchor=lambda t: chief.head(t) + np.array([0, 0, 1.8]), text="POLICE CHIEF",
         icon="excl", color=GOLD, scale=0.8)
    D.sfx(t_chief - 0.05, "ui_pop", -3)
    chief.expr(t_chief, "money")
    D.shot(S9c, S9d, "dolly", "chief", "chief", pos=(BNK + 8.0, -2.0, 8.4), pos1=(BNK + 9.0, 0.0, 8.0),
           tgt=(BNK + 13.5, 10.0, 4.4), tgt1=(BNK + 13.5, 10.0, 4.2), lens=26, lens1=30)
    # and even the mayor
    D.ui("tag", t_mayor1 - 0.03, S10, anchor=lambda t: mayor.head(t) + np.array([0, 0, 1.8]), text="THE MAYOR",
         icon="crown", color=GOLD, scale=0.9)
    D.sfx(t_mayor1 - 0.03, "legendary", -6)
    mayor.expr(t_mayor1 + 0.1, "smug")
    D.shot(S9d, S10, "dolly", "mayor", "mayor", pos=(BNK + 2.0, -5.0, 6.4), pos1=(BNK + 1.6, -2.0, 6.2),
           tgt=(BNK + 0.5, 9.4, 3.0), tgt1=(BNK + 0.5, 9.4, 2.8), lens=24, lens1=30, punches=[(t_mayor1, 0.06)])

    # ================================================================= S10 privacy (beanbag)
    bean = m["beanbag"]
    jake.reset(S10)
    jake.place(S10, bean[0], bean[1] - 0.6, 2.4, 0.0)
    jake.set(S10, "step", z=4.2)
    jake.set(S10 + 0.25, "in", z=sit_z(jake, 2.4))
    jake.pose(S10, "sit", e="step")
    jake.pose(S10 + 0.35, "relax", llf=70, lrf=70)
    jake.expr(S10, "happy")
    jake.expr(t_privacy, "smug")
    D.sfx(S10 + 0.25, "bump_rattle", -8)
    D.ui("tag", t_privacy - 0.05, S11 + 0.4, anchor=lambda t: jake.head(t) + np.array([0, 0, 1.7]),
         text="SPECTATORS: 0", icon="eye", color=MINT, scale=0.9)
    D.sfx(t_privacy - 0.05, "success_short", -4)
    D.shot(S10, S11, "dolly", "privacy", "jake", pos=(BNK - 2.5, -24.5, 7.0), pos1=(BNK - 2.5, -22.5, 6.6),
           tgt=(BNK - 1.0, -8.0, 7.6), tgt1=(BNK - 1.0, -8.0, 7.4), lens=24, lens1=28)

    # ================================================================= S11 a notification ...
    jake.expr(t_notification, "surprised")
    jake.pose(t_notification + 0.1, "sit", llf=70, lrf=70, dur=0.2)
    D.ui("toast", t_notification - 0.05, S12 + 0.2, title="NEW NOTIFICATION", text="SERVER ALERT", icon="excl",
         color=RED, y=0.12)
    D.sfx(t_notification - 0.05, "notify")
    D.sfx(t_appeared, "riser", -6)
    D.glow(t_appeared, T_END, (1.0, 0.18, 0.22), 3600)
    D.overlays.append({"type": "grade", "t0": t_appeared, "t1": T_END + 0.2, "sat": 1.08, "contrast": 1.12,
                       "warmth": 0.05})
    for cid in ("teacher", "teacher2", "chief", "mayor", "boss_a", "boss_b", "town_b", "cop2", "town_d"):
        a = D.actor(cid)
        a.set(t_notification + 0.05 * (sum(map(ord, cid)) % 4), "inout", hp=-25)
        a.expr(t_notification + 0.1, "surprised")
    D.shot(S11, S12, "dolly", "notification", "jake", pos=(BNK - 6.0, -26.0, 9.5), pos1=(BNK - 6.0, -25.0, 10.5),
           tgt=(BNK + 0.5, 2.0, 9.0), tgt1=(BNK + 0.5, 6.0, 10.0), lens=22, lens1=24)

    # ================================================================= S12 GRANDMA HAS JOINED THE SERVER
    tg = t_grandma - 0.02
    D.objects["bigscreen_a"].set(tg, "step", vis=0.0)
    D.objects["bigscreen_b"].set(tg, "step", vis=1.0)
    spawn(D, gma, tg + 0.05, BNK + 0.5, 15.0, 0.4, 0.0, pose="arms_crossed", expr="angry",
          color=("#ff3b5c", "#ffffff"), sfx=False)
    hover(gma, tg, T_END + 0.1, 0.35, 0.5)
    gma.pose(t_server2, "point_fwd", arf=95)
    D.ui("banner", tg, S13 + 0.55, line1="GRANDMA", line2="HAS JOINED THE SERVER", icon="grandma", color=RED, y=0.14,
         size1=150, shake=[tg, t_server2])
    D.sfx(tg, "server_alert", 0)
    D.sfx(tg + 0.02, "meme_boom", -2)
    D.sfx(t_server2 + 0.15, "gasp_crowd", -4)
    D.screen_fx("flash", tg, tg + 0.2)
    D.screen_fx("glitch", tg, tg + 0.3)
    for cid in ("teacher", "teacher2", "chief", "mayor", "boss_a", "boss_b", "town_b", "cop2", "town_d", "town_a"):
        a = D.actor(cid)
        a.expr(tg + 0.15, "scared")
        a.pose(tg + 0.3, "shocked", dur=0.15, **({"llf": 88, "lrf": 88} if cid in ("teacher", "teacher2", "chief",
                                                                                   "mayor", "town_a") else {}))
    jake.expr(tg + 0.1, "scared")
    jake.pose(tg + 0.25, "shocked", llf=70, lrf=70, dur=0.15)
    D.shot(S12, S13, "dolly", "grandma_joins", "grandma_spec", pos=(BNK - 2.0, 0.0, 6.0), pos1=(BNK - 1.5, 2.5, 5.6),
           tgt=(BNK + 0.5, 15.0, 7.2), tgt1=(BNK + 0.5, 15.0, 7.4), lens=20, lens1=22,
           punches=[(tg + 0.05, 0.14)], shakes=[(tg + 0.05, 1.6), (t_server2, 0.8)])

    # ================================================================= S13 bro, even the mayor started running
    D.sfx(S13, "crowd_panic", -2)
    D.sfx(S13, "alarm", -12, dur=T_END - S13 + 0.1)
    exit_r, exit_l = (BNK + 28.5, 6.0), (BNK - 28.5, 12.0)
    runs = {"mayor": [(BNK + 0.5, 7.0), (BNK + 8.0, 5.5), exit_r],
            "chief": [(BNK + 12.8, 7.6), (BNK + 20.0, 6.5), exit_r],
            "teacher": [(BNK - 19.6, -4.5), (BNK - 19.6, 5.5), exit_l],
            "teacher2": [(BNK - 19.6, 0.5), (BNK - 19.0, 6.5), exit_l],
            "boss_a": [(BNK + 6.2, -6.6), (BNK + 20.0, 4.0), exit_r],
            "boss_b": [(BNK + 15.5, -7.4), (BNK + 22.0, 3.0), exit_r],
            "town_b": [(BNK + 19.0, 9.8), exit_r],
            "cop2": [(BNK + 23.0, -12.0), (BNK + 23.0, 4.0), exit_r],
            "town_d": [(BNK + 23.0, -7.6), (BNK + 22.0, 4.5), exit_r],
            "town_a": [(BNK - 22.5, 8.0), exit_l]}
    t_go = {"mayor": t_even2 + 0.05, "chief": S13 + 0.05, "teacher": S13 + 0.1, "teacher2": S13 + 0.2,
            "boss_a": S13, "boss_b": S13 + 0.15, "town_b": S13 + 0.05, "cop2": S13 + 0.1, "town_d": S13,
            "town_a": S13 + 0.25}
    for cid, path in runs.items():
        a = D.actor(cid)
        t0 = t_go[cid]
        a.reset(t0)
        a.set(t0, "step", z=0.0, held=0)
        a.expr(t0, "scared")
        a.pose(t0, "shocked", e="step")
        if cid == "mayor":
            a.hop(t0, 1.6, 0.4)
        a.move(t0 + 0.05, path, speed=17.0, run=True)
        a.hands_busy(t0, t0)
    jake.reset(S13 + 0.3)
    jake.expr(S13 + 0.3, "scared")
    jake.set(S13 + 0.3, "step", z=0.0)
    jake.move(S13 + 0.35, [(bean[0], bean[1] - 1.5), (bean[0] - 2.0, bean[1] - 12.0)], speed=15.0, run=True)
    gma.expr(t_mayor2, "angry")
    D.sfx(t_even2 + 0.05, "comedy_boing", -6)
    D.sfx(t_mayor2 + 0.1, "whoosh", -5)
    D.shot(S13, T_END + 0.1, "track", "mayor_runs", "mayor", fn=lambda t: mayor.pos(min(max(t, t_even2), t_even2 + 0.9)),
           offset=(10.0, -7.0, 6.5), offset1=(9.0, -6.0, 6.0), look=(0.0, 0.0, 1.0), lens=22, lens1=24,
           shakes=[(t_even2 + 0.1, 0.6)])
