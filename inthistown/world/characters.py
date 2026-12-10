"""Roblox-style character looks: recurring cast + seeded random extras.

A look is a plain dict; the same dict always produces the same avatar, so a
character stays identical for a whole story (and across stories for the
recurring cast).
"""
from __future__ import annotations

import hashlib
import random

SKIN = ["#f5d0b0", "#eac086", "#d7a27b", "#c68642", "#a0663d", "#8d5524", "#5c3a21", "#ffdbac",
        "#f1c27d", "#e0ac69", "#f6d6be"]
HAIR_COLORS = ["#1b1b1b", "#3b2414", "#5a3a1e", "#8a5a2b", "#d9b16a", "#f2d38a", "#b5452b", "#7d7d7d",
               "#e8e8e8", "#2a3a6b", "#d94f9b"]
SHIRT_COLORS = ["#e74c3c", "#3498db", "#2ecc71", "#f1c40f", "#9b59b6", "#1abc9c", "#e67e22", "#34495e",
                "#ecf0f1", "#ff6b81", "#2d3436", "#00b894", "#6c5ce7", "#fd79a8", "#0984e3"]
PANTS_COLORS = ["#2d3436", "#34495e", "#1e3799", "#6d4c41", "#636e72", "#2c3e50", "#4b6584", "#000000",
                "#b2bec3", "#3d3d3d"]

HAIR_STYLES = ["short", "spiky", "side_part", "long", "ponytail", "bun", "curly", "buzz", "mohawk",
               "bald", "fringe", "pigtails"]
SHIRT_STYLES = ["plain", "stripes", "hoodie", "suit", "police", "labcoat", "doctor", "prisoner",
                "dress", "jersey", "tank", "vest", "hospital", "shirt_tie", "jacket"]
HATS = [None, "cap", "beanie", "tophat", "police_hat", "crown", "headphones", "hardhat", "cowboy"]
ACCESSORIES = ["glasses", "sunglasses", "backpack", "chain", "scarf", "mustache", "beard", "bowtie"]

# Roles map to clothing presets for auto-generated side characters.
ROLE_PRESETS = {
    "police": dict(shirt_style="police", shirt="#1f3a68", pants="#1b2a44", hat="police_hat"),
    "doctor": dict(shirt_style="doctor", shirt="#f5f6fa", pants="#5fa8d3"),
    "nurse": dict(shirt_style="doctor", shirt="#7fd1c7", pants="#7fd1c7"),
    "scientist": dict(shirt_style="labcoat", shirt="#f5f6fa", pants="#2d3436", acc=["glasses"]),
    "prisoner": dict(shirt_style="prisoner", shirt="#ff7f2a", pants="#ff7f2a"),
    "teacher": dict(shirt_style="shirt_tie", shirt="#dfe6e9", pants="#4b4b4b", acc=["glasses"]),
    "rich": dict(shirt_style="suit", shirt="#1e1e1e", pants="#1e1e1e", hat="tophat", acc=["chain"]),
    "boss": dict(shirt_style="suit", shirt="#2c3e50", pants="#2c3e50"),
    "poor": dict(shirt_style="vest", shirt="#8d7b62", pants="#5d4e3a"),
    "cashier": dict(shirt_style="shirt_tie", shirt="#e74c3c", pants="#2d3436", hat="cap"),
    "worker": dict(shirt_style="vest", shirt="#f39c12", pants="#34495e", hat="hardhat"),
    "athlete": dict(shirt_style="jersey", shirt="#e74c3c", pants="#ecf0f1"),
    "king": dict(shirt_style="suit", shirt="#8e44ad", pants="#2c3e50", hat="crown"),
    "patient": dict(shirt_style="hospital", shirt="#a6d6f5", pants="#a6d6f5"),
    "stranger": dict(shirt_style="hoodie", shirt="#1e1e1e", pants="#1e1e1e", acc=["sunglasses"]),
}

# Recurring characters. "me" is the narrator avatar used in every video.
CAST = {
    # V5: modelled sneakers (red upper, white sole), controller print, jeans with cuffs
    "me": dict(name="Me", age="kid", gender="m", skin="#f1c27d", hair="spiky", hair_color="#3b2414",
               shirt_style="hoodie", shirt="#2f80ed", pants="#34495e", hat=None, acc=[], face="classic",
               shoes="#e8433a", print="controller", print_color="#ffd23f"),
    # the same boy as a baby: same skin, hair colour (tuft), blue and yellow, controller print -> recognisable
    "me_baby": dict(name="Baby Me", age="baby", gender="m", skin="#f1c27d", hair="tuft", hair_color="#3b2414",
                    shirt_style="onesie", shirt="#2f80ed", shirt2="#ffd23f", pants="#2f80ed", hat=None,
                    acc=["pacifier"], face="baby", shoes="#2f80ed", shoe_style="plain", pants_style="plain",
                    proportions=dict(torso=0.66, legs=0.45, arms=0.62, head=1.55, width=0.92)),
    "max": dict(name="Max", age="kid", gender="m", skin="#8d5524", hair="buzz", hair_color="#1b1b1b",
                shirt_style="jersey", shirt="#e74c3c", pants="#34495e", hat="cap", acc=[], face="grin",
                hat_color="#2d3436"),
    "lily": dict(name="Lily", age="kid", gender="f", skin="#ffdbac", hair="pigtails", hair_color="#d9b16a",
                 shirt_style="dress", shirt="#fd79a8", pants="#fd79a8", hat=None, acc=[], face="lashes"),
    "mom": dict(name="Mom", age="adult", gender="f", skin="#f1c27d", hair="long", hair_color="#5a3a1e",
                shirt_style="sweater", shirt="#00b894", pants="#2c3e50", hat=None, acc=[], face="lashes",
                shoes="#f5f6fa", print="heart", print_color="#ff8fab",
                # V5 alternative look (Premium reward "rich parents"): sweep + pop-in accessories
                alt=dict(shirt="#d4af37", pants="#f5f0e6", shoes="#1e1e1e",
                         acc=["pearls", "sunglasses_gold", "earrings", "sun_hat", "rings"], hat_color="#f4e3c1")),
    "dad": dict(name="Dad", age="adult", gender="m", skin="#f1c27d", hair="side_part", hair_color="#3b2414",
                shirt_style="polo", shirt="#e17055", pants="#6d4c41", hat=None, acc=["mustache"],
                face="classic", shoes="#3d3d3d",
                alt=dict(shirt="#1f1f2e", pants="#1f1f2e", shoes="#111111",
                         acc=["lapels", "gold_chain", "sunglasses_gold", "watch", "fedora"], hat_color="#1e1e1e")),
    "grandpa": dict(name="Grandpa Joe", age="elder", gender="m", skin="#e0ac69", hair="bald",
                    hair_color="#e8e8e8", shirt_style="vest", shirt="#a0522d", pants="#4b4b4b", hat=None,
                    acc=["glasses", "beard"], face="classic"),
    "teacher": dict(name="Mr. Grimm", age="adult", gender="m", skin="#eac086", hair="side_part",
                    hair_color="#7d7d7d", shirt_style="shirt_tie", shirt="#dfe6e9", pants="#4b4b4b",
                    hat=None, acc=["glasses"], face="stern"),
    "officer": dict(name="Officer Reyes", age="adult", gender="m", skin="#c68642", hair="buzz",
                    hair_color="#1b1b1b", shirt_style="police", shirt="#1f3a68", pants="#1b2a44",
                    hat="police_hat", acc=["sunglasses"], face="stern"),
    "doctor": dict(name="Dr. Patel", age="adult", gender="f", skin="#a0663d", hair="bun",
                   hair_color="#1b1b1b", shirt_style="doctor", shirt="#f5f6fa", pants="#5fa8d3",
                   hat=None, acc=["glasses"], face="lashes"),
    "bully": dict(name="Brad", age="teen", gender="m", skin="#ffdbac", hair="mohawk", hair_color="#b5452b",
                  shirt_style="jacket", shirt="#2d3436", pants="#1e3799", hat=None, acc=["chain"],
                  face="smug"),
    "rich": dict(name="Mr. Gold", age="adult", gender="m", skin="#f5d0b0", hair="side_part",
                 hair_color="#d9b16a", shirt_style="suit", shirt="#1e1e1e", pants="#1e1e1e", hat="tophat",
                 acc=["chain", "sunglasses"], face="smug"),
    "scientist": dict(name="Dr. Vex", age="adult", gender="m", skin="#eac086", hair="curly",
                      hair_color="#e8e8e8", shirt_style="labcoat", shirt="#f5f6fa", pants="#2d3436",
                      hat=None, acc=["glasses"], face="classic"),
    "stranger": dict(name="The Stranger", age="adult", gender="m", skin="#c68642", hair="buzz",
                     hair_color="#1b1b1b", shirt_style="hoodie", shirt="#1e1e1e", pants="#1e1e1e",
                     hat="beanie", acc=["sunglasses"], face="stern", hat_color="#1e1e1e"),
    "sister": dict(name="Emma", age="teen", gender="f", skin="#f1c27d", hair="ponytail", hair_color="#3b2414",
                   shirt_style="stripes", shirt="#6c5ce7", pants="#2d3436", hat=None, acc=[], face="lashes"),
    "mayor": dict(name="The Mayor", age="elder", gender="m", skin="#e0ac69", hair="side_part",
                  hair_color="#9e9e9e", shirt_style="suit", shirt="#7b241c", pants="#1e1e1e", hat=None,
                  acc=["bowtie"], face="stern"),
}

# V5 extras: classmates, townsfolk and hospital staff with individual faces, hair and clothes
CAST.update({
    "kid_a": dict(name="Zoe", age="kid", gender="f", skin="#8d5524", hair="afro", hair_color="#1b1b1b",
                  shirt_style="tshirt", shirt="#ffd23f", pants="#1e3799", acc=["hair_bow"], face="freckles",
                  shoes="#ff6fa8", print="star", print_color="#e84393", bow="#e84393"),
    "kid_b": dict(name="Leo", age="kid", gender="m", skin="#ffdbac", hair="swoop", hair_color="#d9b16a",
                  shirt_style="stripes", shirt="#00b894", pants="#636e72", acc=[], face="grin", shoes="#2d3436"),
    "kid_c": dict(name="Maya", age="kid", gender="f", skin="#eac086", hair="ponytail", hair_color="#b5452b",
                  shirt_style="jersey", shirt="#6c5ce7", pants="#2d3436", acc=[], face="lashes", number=23,
                  shoes="#f5f6fa"),
    "kid_d": dict(name="Sam", age="kid", gender="m", skin="#c68642", hair="fade", hair_color="#1b1b1b",
                  shirt_style="polo", shirt="#fd79a8", pants="#2c3e50", acc=["glasses"], face="classic",
                  shoes="#0984e3"),
    "kid_e": dict(name="Ava", age="kid", gender="f", skin="#f6d6be", hair="bob", hair_color="#3b2414",
                  shirt_style="sweater", shirt="#e17055", pants="#34495e", acc=[], face="chill", shoes="#2d3436",
                  print="smile", print_color="#ffeaa7"),
    "kid_f": dict(name="Noah", age="kid", gender="m", skin="#a0663d", hair="curly", hair_color="#1b1b1b",
                  shirt_style="hoodie", shirt="#e74c3c", pants="#2d3436", hat="cap", hat_color="#2d3436",
                  acc=[], face="grin", shoes="#f5f6fa", print="flame", print_color="#ffd23f"),
    "town_a": dict(name="Jogger", age="adult", gender="f", skin="#d7a27b", hair="ponytail", hair_color="#5a3a1e",
                   shirt_style="tank", shirt="#ff7675", pants="#2d3436", pants_style="shorts", acc=["headset"],
                   face="lashes", shoes="#00cec9"),
    "town_b": dict(name="Neighbour", age="adult", gender="m", skin="#eac086", hair="slick", hair_color="#1b1b1b",
                   shirt_style="jacket", shirt="#2d3436", pants="#636e72", acc=["glasses"], face="stern",
                   shoes="#6d4c41"),
    "town_c": dict(name="Grandma", age="elder", gender="f", skin="#f5d0b0", hair="bun", hair_color="#e8e8e8",
                   shirt_style="sweater", shirt="#a29bfe", pants="#636e72", acc=["glasses"], face="classic",
                   shoes="#6d4c41"),
    "town_d": dict(name="Delivery", age="adult", gender="m", skin="#5c3a21", hair="buzz", hair_color="#1b1b1b",
                   shirt_style="polo", shirt="#fdcb6e", pants="#6d4c41", hat="cap", hat_color="#d35400",
                   acc=["backpack"], face="grin", shoes="#2d3436"),
    "town_e": dict(name="Gamer Teen", age="teen", gender="m", skin="#ffdbac", hair="mohawk", hair_color="#00b894",
                   shirt_style="hoodie", shirt="#2d3436", pants="#1e3799", acc=["headset"], face="chill",
                   shoes="#f5f6fa", print="bolt", print_color="#55efc4"),
    "nurse": dict(name="Nurse Kim", age="adult", gender="f", skin="#eac086", hair="bun", hair_color="#1b1b1b",
                  shirt_style="scrubs", shirt="#55c2b4", pants="#55c2b4", acc=["lanyard"], face="lashes",
                  shoes="#f5f6fa"),
    "doctor_v5": dict(name="Dr. Lane", age="adult", gender="m", skin="#c68642", hair="fade", hair_color="#3b2414",
                      shirt_style="doctor", shirt="#f5f6fa", pants="#2c3e50", acc=["stethoscope", "glasses"],
                      face="classic", shoes="#2d3436"),
})
# V6 "upgrade your parents": the same dad, whose alternative outfit is the STRICTNESS 100 look (dark
# shirt + tie, glasses pop in during the upgrade sweep), and the factory-reset dad as a baby (dad's
# hair colour, mustache and polo colour -> recognisable).
CAST["dad_v6"] = dict(CAST["dad"], name="Dad",
                      alt=dict(shirt="#2b3440", pants="#1f2630", shoes="#111111", acc=["glasses_plain", "tie"],
                               tie="#b3202a"))
CAST["dad_baby"] = dict(name="Baby Dad", age="baby", gender="m", skin="#f1c27d", hair="tuft", hair_color="#3b2414",
                        shirt_style="onesie", shirt="#e17055", shirt2="#ffd23f", pants="#e17055", hat=None,
                        acc=["mustache", "bib"], face="baby", shoes="#e17055", shoe_style="plain", pants_style="plain",
                        bib="#ffffff", proportions=dict(torso=0.66, legs=0.45, arms=0.62, head=1.55, width=0.92))
# kids who earn points in scene 2 / the street (individual looks)
CAST.update({
    "kid_g": dict(name="Mia", age="kid", gender="f", skin="#f1c27d", hair="ponytail", hair_color="#b5452b",
                  shirt_style="tshirt", shirt="#55efc4", pants="#2d3436", acc=[], face="freckles", shoes="#ffffff",
                  print="star", print_color="#ffffff"),
    "kid_h": dict(name="Sam", age="kid", gender="m", skin="#8d5524", hair="buzz", hair_color="#1b1b1b",
                  shirt_style="stripes", shirt="#fdcb6e", pants="#1e3799", hat="cap", hat_color="#d63031", acc=[],
                  face="grin", shoes="#2d3436"),
})
CAST["teacher"].update(shirt_style="sweater", shirt="#6c8ebf", trim="#ffffff", acc=["glasses", "mustache"],
                       pants="#5d5d5d", shoes="#6d4c41", print="stripe", print_color="#f5f6fa")

AGE_SCALE = {"baby": 0.6, "kid": 0.86, "teen": 0.95, "adult": 1.0, "elder": 0.97}


def _seed(*parts) -> int:
    return int(hashlib.sha1("|".join(map(str, parts)).encode()).hexdigest()[:8], 16)


def random_look(seed, role: str | None = None, age: str | None = None, gender: str | None = None) -> dict:
    r = random.Random(seed)
    gender = gender or r.choice("mf")
    age = age or r.choice(["kid", "kid", "teen", "adult", "adult"])
    hair_pool = (["short", "spiky", "side_part", "buzz", "curly", "mohawk", "fringe"] if gender == "m"
                 else ["long", "ponytail", "bun", "curly", "pigtails", "fringe"])
    if age == "elder":
        hair_pool = ["bald", "side_part", "bun"] if gender == "m" else ["bun", "short", "curly"]
    look = dict(name="", age=age, gender=gender, skin=r.choice(SKIN), hair=r.choice(hair_pool),
                hair_color=r.choice(HAIR_COLORS[:7] if age != "elder" else ["#e8e8e8", "#bdbdbd"]),
                shirt_style=r.choice(["plain", "stripes", "hoodie", "jersey", "tank", "jacket", "plain"]
                                     + (["dress"] if gender == "f" else [])),
                shirt=r.choice(SHIRT_COLORS), pants=r.choice(PANTS_COLORS),
                hat=r.choice([None, None, None, "cap", "beanie", "headphones"]),
                acc=r.sample(["glasses", "backpack", "chain", "scarf"], k=r.choice([0, 0, 1])),
                face=r.choice(["classic", "classic", "grin", "lashes" if gender == "f" else "classic", "stern"]),
                hat_color=r.choice(SHIRT_COLORS))
    if gender == "m" and age in ("adult", "elder") and r.random() < 0.3:
        look["acc"].append(r.choice(["mustache", "beard"]))
    if role and role in ROLE_PRESETS:
        pr = dict(ROLE_PRESETS[role])
        look["acc"] = list(set(look["acc"]) | set(pr.pop("acc", [])))
        look.update(pr)
        if role in ("police", "doctor", "scientist", "teacher", "rich", "boss", "cashier", "worker"):
            look["age"] = "adult" if look["age"] == "kid" else look["age"]
    return look


def resolve_cast(cast: list[dict], story_seed: int) -> list[dict]:
    """Attach a full look to every cast entry ({id, ref?, role?, name?})."""
    out = []
    for c in cast:
        ref = c.get("ref") or (c["id"] if c["id"] in CAST else None)
        if ref and ref in CAST:
            look = dict(CAST[ref])
        else:
            look = random_look(_seed(story_seed, c["id"]), c.get("role"), c.get("age"), c.get("gender"))
        if c.get("name"):
            look["name"] = c["name"]
        look.setdefault("hat_color", "#2d3436")
        look.setdefault("shoes", "#2d3436")
        look["scale"] = AGE_SCALE.get(look.get("age", "adult"), 1.0) * c.get("scale", 1.0)
        out.append({**c, "look": look})
    return out

# V7 "parents can spectate you": Jake (19, first-person narrator) and the spectator avatars.
# "spectator": the renderer draws the character as a see-through ghost with a glowing rim in this colour
# (blender_scene.Rig._ghostify); spectators keep their own clothes and faces so they stay recognisable.
CAST.update({
    "jake": dict(name="Jake", age="adult", gender="m", skin="#f1c27d", hair="swoop", hair_color="#5a3a1e",
                 shirt_style="hoodie", shirt="#d63031", pants="#2d3436", acc=["headset"], face="classic",
                 shoes="#f5f6fa", print="controller", print_color="#ffd23f"),
    "mom_spec": dict(CAST["mom"], name="Mom (spectating)", spectator="#3dd5ff", alt=None),
    "dad_spec": dict(CAST["dad"], name="Dad (spectating)", spectator="#3dd5ff", alt=None),
    "grandma_spec": dict(CAST["town_c"], name="Grandma (spectating)", spectator="#ff3b5c",
                         face="stern", shirt="#8e44ad"),
    "teacher2": dict(name="Ms. Park", age="adult", gender="f", skin="#eac086", hair="bun", hair_color="#1b1b1b",
                     shirt_style="sweater", shirt="#e17055", pants="#34495e", acc=["glasses"], face="lashes",
                     shoes="#6d4c41", print="stripe", print_color="#ffeaa7"),
    "chief": dict(name="Police Chief", age="adult", gender="m", skin="#a0663d", hair="buzz", hair_color="#1b1b1b",
                  shirt_style="police", shirt="#1f3a68", pants="#1b2a44", hat="police_hat", acc=["mustache"],
                  face="stern", shoes="#111111"),
    "cop2": dict(name="Officer Lee", age="adult", gender="f", skin="#f5d0b0", hair="ponytail", hair_color="#3b2414",
                 shirt_style="police", shirt="#1f3a68", pants="#1b2a44", hat="police_hat", acc=[], face="lashes",
                 shoes="#111111"),
    "boss_a": dict(name="Banker", age="adult", gender="m", skin="#eac086", hair="slick", hair_color="#3b2414",
                   shirt_style="suit", shirt="#2c3e50", pants="#2c3e50", acc=["glasses"], face="smug",
                   shoes="#111111"),
    "boss_b": dict(name="Lawyer", age="adult", gender="f", skin="#8d5524", hair="bob", hair_color="#1b1b1b",
                   shirt_style="suit", shirt="#6c5ce7", pants="#2d3436", acc=[], face="lashes", shoes="#111111"),
    "bouncer": dict(name="Bouncer", age="adult", gender="m", skin="#5c3a21", hair="bald", hair_color="#1b1b1b",
                    shirt_style="tshirt", shirt="#111114", pants="#1e1e1e", acc=["sunglasses", "chain"], face="stern",
                    shoes="#111111", proportions=dict(width=1.15)),
})
CAST["mayor"].update(shoes="#111111", acc=["bowtie", "glasses"])
