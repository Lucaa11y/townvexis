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
    "me": dict(name="Me", age="kid", gender="m", skin="#f1c27d", hair="spiky", hair_color="#3b2414",
               shirt_style="hoodie", shirt="#2f80ed", pants="#2d3436", hat=None, acc=[], face="classic",
               shoes="#ffffff"),
    "max": dict(name="Max", age="kid", gender="m", skin="#8d5524", hair="buzz", hair_color="#1b1b1b",
                shirt_style="jersey", shirt="#e74c3c", pants="#34495e", hat="cap", acc=[], face="grin",
                hat_color="#2d3436"),
    "lily": dict(name="Lily", age="kid", gender="f", skin="#ffdbac", hair="pigtails", hair_color="#d9b16a",
                 shirt_style="dress", shirt="#fd79a8", pants="#fd79a8", hat=None, acc=[], face="lashes"),
    "mom": dict(name="Mom", age="adult", gender="f", skin="#f1c27d", hair="long", hair_color="#5a3a1e",
                shirt_style="plain", shirt="#00b894", pants="#2c3e50", hat=None, acc=[], face="lashes"),
    "dad": dict(name="Dad", age="adult", gender="m", skin="#f1c27d", hair="side_part", hair_color="#3b2414",
                shirt_style="shirt_tie", shirt="#74b9ff", pants="#2d3436", hat=None, acc=["mustache"],
                face="classic"),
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

AGE_SCALE = {"kid": 0.86, "teen": 0.95, "adult": 1.0, "elder": 0.97}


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
