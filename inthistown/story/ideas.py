"""Idea pipeline (V3): many ideas -> drop the boring ones -> develop the best three -> pick one.

Before every production:
  1. collect >= 10 idea cards (the user's idea first, then every unused card; trends from
     data/trends.json, which /town refreshes with a web search);
  2. score every idea on the 12 criteria;
  3. reject boring / predictable ideas (any of creativity, absurdity, hook, surprise below 6/10,
     or a total below the threshold) and ideas that repeat a used story;
  4. keep the three best ideas that have a developed story arc (stories.py, stories_v3.py,
     data/stories/*.json) and build all their drafts;
  5. the story critic checks every draft (logic, beat questions, timing);
  6. the 11 questions of the quality standard (QA_QUESTIONS) are answered for every finalist; a
     finalist that fails one is replaced by the next (story -> revised or replaced);
  7. the best draft by idea score AND critic score is chosen, then revised by the critic.

Scores: some criteria are MEASURED, the rest are EDITORIAL ratings written with the idea card (a
human or /town decides them; the code cannot judge humour). Every report says which is which:
  measured : feasibility (engine supports every mechanic / no unanimatable beat),
             logic (story critic), hook (critic hook score), originality (word overlap with used
             stories and with the published stories in docs/RESEARCH.md), trend (tags vs. trends.json)
  editorial: creativity, absurdity, humor, tension, action, surprise, ending
"""
from __future__ import annotations

import json
import re
from pathlib import Path

CRITERIA = ["creativity", "originality", "absurdity", "humor", "tension", "trend", "hook", "action",
            "feasibility", "logic", "surprise", "ending"]
MEASURED = {"feasibility", "logic", "hook", "originality", "trend"}
WEIGHTS = {"creativity": 1.2, "originality": 1.0, "absurdity": 1.1, "humor": 1.0, "tension": 0.8, "trend": 0.5,
           "hook": 1.2, "action": 0.9, "feasibility": 0.8, "logic": 1.2, "surprise": 1.0, "ending": 1.0}
BORING_GATES = ("creativity", "absurdity", "hook", "surprise")
MIN_GATE, MIN_TOTAL = 6.0, 6.5

# --------------------------------------------------------------------- Story-Engine V4
# Paradigm: rule -> absurd everyday life -> surprising consequences -> creative action -> ever crazier
# escalation -> exceptional punchline. The rule must shape the whole society, not be a tool inside a
# generic plot (robber, police, chase ...). See docs/STORY_ENGINE_V4.md.
PATTERNS = {
    "A": "Absurd World Comedy", "B": "Everybody Except Me", "C": "Infinite Escalation", "D": "Smart Loophole",
    "E": "Brainrot & Meme Comedy", "F": "Deadpan Comedy", "G": "Emotional & Unexpected",
}
# V4 quality score (internal heuristic, no virality guarantee): weights from the user's spec
V4_WEIGHTS = {"originality": 0.20, "absurdity": 0.15, "humor": 0.20, "worldbuilding": 0.15,
              "visual_gags": 0.10, "hook": 0.10, "ending": 0.10}
MIN_V4_TOTAL = 6.5
MIN_WORLD_EFFECTS = 10          # world simulation: at least 10 everyday consequences of the rule
MIN_SWAP_SHARE = 0.5            # exchangeability test: share of beats that depend on the rule
# Anti-generic filter: standard plots that a strange rule alone does not make interesting.
GENERIC_MARKERS = {
    "robbery": r"\brob(s|bed|ber|bers|bery)?\b|\bheist\b|\bbank vault\b|\bvault\b",
    "theft": r"\bthie(f|ves)\b|\bstole\b|\bsteal(s|ing)?\b",
    "police/arrest": r"\bpolice\b|\barrest(ed|s)?\b|\bcops?\b|\bjail\b|\bprison\b",
    "standard chase": r"\bchas(e|ed|es|ing)\b",
    "evil mayor": r"\bmayor\b",
    "secret organisation": r"\bsecret (agency|organi[sz]ation|government)\b|\bgovernment agents?\b",
    "evil scientist": r"\b(evil|mad) scientist\b",
    "conspiracy": r"\bconspiracy\b",
    "villain": r"\bvillain\b|\bevil\b",
    "save the world": r"\bsaves? (the|our) (world|town|city)\b",
    "random monster": r"\bmonsters?\b|\bcreature\b",
    "revenge": r"\brevenge\b",
}
GENERIC_LIMIT = 2               # two or more different standard-plot markers -> rejected
BANNED_ENDINGS = r"\b(arrested|everyone cheered|it was all a dream|thanked (me|the hero)|saved everyone)\b"


def story_text(card: dict, story: dict | None) -> str:
    parts = [card.get("rule", ""), card.get("premise", "")]
    if story:
        parts += [story.get("logline", ""), story.get("goal", "")]
        for b in (story.get("hooks") or [[]])[0] + story.get("beats", []):
            parts.append(b.get("text", ""))
    return " ".join(parts).lower()


def generic_hits(card: dict, story: dict | None = None) -> list[str]:
    """Which standard-plot markers appear in the idea / story (Anti-Generic-Filter)."""
    txt = story_text(card, story)
    hits = [k for k, rx in GENERIC_MARKERS.items() if re.search(rx, txt)]
    if story and re.search(BANNED_ENDINGS, " ".join(b.get("text", "") for b in story.get("beats", [])[-2:]).lower()):
        hits.append("banned ending")
    return hits


def _beat_words(b: dict) -> str:
    extra = []
    for o in (b.get("ui") or []) + (b.get("fx") or []):
        extra += [str(o.get(k, "")) for k in ("text", "label", "value")]
    return (b.get("text", "") + " " + " ".join(extra)).lower()


def swap_share(story: dict | None, rule: str) -> float | None:
    """Exchangeability test (measured part): share of beats that still need the rule. A beat needs it
    when its narration or its on-screen UI names a rule word (prefix match, 4 letters) or it shows one
    of the rule's mechanics. Remove the rule mentally: if most beats work without it, the plot is
    generic. Returns None for an undeveloped idea."""
    if not story:
        return None
    rw = {w[:4] for w in _stem(_tokens(rule)) if len(w) >= 3}
    beats = (story.get("hooks") or [[]])[0] + story.get("beats", [])
    mech = set(story.get("mechanics", []))
    hit = 0
    for b in beats:
        words = {w[:4] for w in re.findall(r"[a-z]+", _beat_words(b)) if len(w) >= 3}
        acts = set(re.findall(r":(\w+)", b.get("act", "") or ""))
        if words & rw or acts & mech:
            hit += 1
    return round(hit / max(1, len(beats)), 2)


def v4_story_ok(story: dict) -> bool:
    """Hard V4 gates for a developed story: no standard plot, passes the exchangeability test."""
    card = {"rule": story.get("rule", ""), "premise": story.get("logline", "")}
    if story.get("generic_ok"):
        gen_ok = True
    else:
        gen_ok = len(generic_hits(card, story)) < GENERIC_LIMIT
    sw = swap_share(story, story.get("rule", ""))
    return gen_ok and (sw is None or sw >= MIN_SWAP_SHARE)


def last_patterns(used: list[dict], n: int = 2) -> list[str]:
    """Narrative patterns of the last produced stories (to vary them)."""
    by_story = {c.get("story") or c["id"]: c.get("pattern") for c in IDEA_CARDS}
    return [by_story.get(u.get("kit")) for u in used[-n:] if by_story.get(u.get("kit"))]

# what the engine can show (planner + renderer + compositor)
SUPPORTED = {"shrink", "grow", "bighead", "float", "teleport", "label", "money", "meter", "countdown", "chase",
             "grab", "shove", "freeze", "hide", "land", "particles", "portal", "glow", "aura", "hologram", "lightning",
             "beam", "warning", "status", "stamp", "rarity", "jump", "fall", "collapse", "give", "pick_up",
             "hug", "door", "env"}

# rules of published stories (docs/RESEARCH.md, section A): a new idea must not be one of them
PUBLISHED = [
    "everybody goes out partying except me", "everyone is playing gta 6 except me",
    "one dollar every time someone says your name", "every ball sleeps except me",
    "showers cost one million dollars", "everything almost happens", "neck gets longer every time you say no",
    "every huss makes your head bigger", "only get three husses in your whole life",
    "losing a game means death", "everyone has to dance", "one resident is not human vote sacrifice",
    "fog takes anyone it touches lanterns", "memories sold like goods", "buildings shift every night",
    "people live in a huge elevator", "choose your next life when old", "time machine dont change anything",
    "bad luck is real broken mirrors", "hide one hour invisible forever", "stop moving turn to stone",
    "opening your mouth is forbidden", "saying goodbye never see again", "babies are giants shrink as they age",
    "letter from your future self on your birthday", "you shrink every time you lie",
    "every wrong answer turns into a frog", "every hiccup floats you higher", "pizza is money",
    "everyone sings instead of talking except me", "your shadow does your homework",
]

# --------------------------------------------------------------------- idea cards
# 'story' = id of a developed arc. Cards without one are pitches: /town develops them into
# data/stories/<id>.json (they cannot be produced automatically until then).
IDEA_CARDS: list[dict] = [
    # ---- developed (V3)
    dict(id="search_history", story="search_history", rule="your last search floats above your head",
         categories=["internet", "social", "absurd"], mechanics=["label", "chase", "grab", "countdown"],
         premise="photo day; he fixes his embarrassing search, reads the janitor's 'how to open the school safe', "
                 "uses 'how to call the police' to catch him", tags=["internet", "school", "phone"]),
    dict(id="money_height", story="money_height", rule="the more money you have, the taller you are",
         categories=["money", "transformation", "emotional"], mechanics=["grow", "shrink", "money", "warning", "give"],
         premise="tiny boy wins a lottery million to reach mom's medicine, gives the ticket to mom",
         tags=["money", "lottery", "family"]),
    dict(id="sneeze_teleport", story="sneeze_teleport", rule="every time you sneeze, you teleport",
         categories=["superpowers", "absurd", "action"], mechanics=["teleport", "chase", "grab", "particles"],
         premise="pepper robber teleports into the vault; allergic boy follows; both sneeze, robber lands in the "
                 "police station, hero alone in the vault with the money", tags=["heist", "allergy"]),
    dict(id="embarrassed_shrink", story="embarrassed_shrink", rule="every time you get embarrassed, you shrink",
         categories=["social", "transformation", "comedy"], mechanics=["shrink", "grow", "countdown", "hide"],
         premise="bully will read his notebook at lunch; it is the bully's own notebook; the bully shrinks",
         tags=["school", "bully", "crush"]),
    dict(id="laugh_money", story="laugh_money", rule="every time someone laughs at you, you get paid",
         categories=["money", "internet", "comedy"], mechanics=["money", "meter", "particles", "fall"],
         premise="needs rent by tonight; ripped pants pay 1,200; the bully posts it and the internet pays millions",
         tags=["viral", "internet", "money", "meme"]),
    dict(id="lie_float", story="lie_float", rule="every lie makes you float",
         categories=["superpowers", "absurd", "emotional"], mechanics=["float", "countdown"],
         premise="honest boy lies 'I love broccoli' to reach his sister's balloon, can only land with a truth",
         tags=["family", "birthday"]),
    # ---- developed (V2, more classic mystery / drama)
    dict(id="noon_bell", story="noon_bell", rule="the noon bell freezes everyone for ten seconds",
         categories=["mystery", "action"], mechanics=["freeze", "chase", "grab", "countdown"],
         premise="the mayor rings the bell to rob people", tags=["crime"]),
    dict(id="one_dollar", story="one_dollar", rule="whoever pays your price owns you",
         categories=["money", "creative loopholes"], mechanics=["label", "chase", "grab", "money"],
         premise="his price drops to one dollar, he buys himself", tags=["money"]),
    dict(id="only_listener", story="only_listener", rule="(see stories.py)", categories=["emotional", "mystery"],
         mechanics=["label"], premise="grandpa in prison", tags=["family"]),
    dict(id="health_hug", story="health_hug", rule="hugs take health", categories=["emotional", "superpowers"],
         mechanics=["meter", "hug"], premise="hugs take health", tags=["family"]),
    dict(id="four_oclock", story="four_oclock", rule="the school locks itself at four", categories=["mystery", "survival"],
         mechanics=["countdown", "door"], premise="the lock keeps something out", tags=["school"]),
    dict(id="the_mark", story="the_mark", rule="tag someone by midnight or everyone forgets you",
         categories=["mystery", "social"], mechanics=["label", "chase"], premise="Max forgotten", tags=["friends"]),
    dict(id="hand_in_hand", story="hand_in_hand", rule="(see stories.py)", categories=["mystery", "action"],
         mechanics=["grab", "chase"], premise="the girl is the robber", tags=["crime"]),
    # ---- V4 pitches (Story-Engine V4 test run 2026-12-07, docs/story_concepts_v4.md; pattern = A-G)
    dict(id="ice_cream_money", rule="ice cream is money", pattern="B", categories=["money", "absurd", "comedy"],
         mechanics=["money", "meter", "particles", "shrink"], tags=["money", "summer", "food"],
         premise="lactose-intolerant boy is the only one who can't eat his money; richest in winter; a heatwave "
                 "melts his fortune into a river the kids swim in"),
    dict(id="seen_muscles", rule="every time someone leaves you on seen, you gain a muscle", pattern="A",
         categories=["internet", "transformation", "comedy"], mechanics=["grow", "shrink", "label", "status"],
         tags=["phone", "chat", "crush", "internet"],
         premise="his crush never answers, he no longer fits through doors; she finally writes 'k', he deflates"),
    dict(id="yawn_sleep", rule="if you yawn, everyone within ten meters falls asleep", pattern="C",
         categories=["absurd", "chaos", "comedy"], mechanics=["collapse", "meter", "env"],
         tags=["school", "internet", "sleep"],
         premise="one yawn at the assembly, one at a concert, one on the school video call: the whole internet sleeps"),
    dict(id="sneeze_commute", rule="every time you sneeze, you teleport", pattern="F",
         categories=["absurd", "deadpan", "comedy"], mechanics=["teleport", "particles", "label"],
         tags=["allergy", "travel"],
         premise="pepper is a bus ticket, pollen season is travel season; the only boy who never sneezed finally "
                 "does - and lands exactly where he stood"),
    dict(id="lie_pixels", rule="every lie lowers your resolution", pattern="F",
         categories=["internet", "gaming", "transformation"], mechanics=["glow", "label", "stamp"],
         tags=["gaming", "pixel", "family"],
         premise="he lies about his report card until he is one pixel; he confesses; his parents are 144p"),
    dict(id="loudest_gravity", rule="gravity pulls toward the loudest person in the room", pattern="C",
         categories=["absurd", "chaos"], mechanics=["float", "fall", "land"], tags=["baby", "family"],
         premise="his baby brother learns to scream; the whole town orbits him until he falls asleep"),
    dict(id="sing_to_drive", rule="cars only move while someone inside is singing", pattern="A",
         categories=["absurd", "comedy", "family"], mechanics=["label", "meter"], tags=["car", "road trip", "music"],
         premise="eight-hour road trip, dad knows one song; on the way back grandma sings death metal"),
    dict(id="clap_doubles", rule="every clap doubles the size of a random object", pattern="C",
         categories=["absurd", "chaos"], mechanics=["grow", "particles"], tags=["birthday", "party"],
         premise="polite clapping at a birthday turns the cake into a mountain the town moves onto"),
    dict(id="no_cap_gravity", rule="every time someone says no cap, gravity flips for five seconds", pattern="E",
         categories=["meme", "brainrot", "absurd"], mechanics=["float", "fall", "countdown"],
         tags=["slang", "meme", "brainrot", "school"],
         premise="a class trip stays slang-free for thirty minutes - until grandma says 'no cap' for the first time"),
    dict(id="one_undo", rule="everyone gets one undo per day", pattern="D", categories=["gaming", "time", "comedy"],
         mechanics=["teleport", "label", "countdown"], tags=["gaming", "ctrl z"],
         premise="he wastes his undo on cereal at 7 am; grandpa's undo saved since 1974 makes grandpa 20 again"),
    dict(id="cat_landlords", rule="cats own every house", pattern="F", categories=["animals", "absurd", "deadpan"],
         mechanics=["money", "stamp", "label"], tags=["cats", "pets", "rent"],
         premise="rent is paid in tuna; the family gets evicted for dad's allergy; the hero's dog buys the street "
                 "with sticks"),
    dict(id="morning_boss", rule="you have to beat a boss fight before you can leave the house", pattern="E",
         categories=["gaming", "family", "comedy"], mechanics=["meter", "shove", "label"], tags=["gaming", "boss"],
         premise="he grinds against mom every morning, finally beats grandma; twenty years later he is the boss"),
    dict(id="eat_become", rule="you become whatever you eat for one hour", pattern="C",
         categories=["absurd", "transformation", "food"], mechanics=["grow", "shrink", "particles"],
         tags=["food", "school"], premise="fish-stick day turns the class into flopping fish; the teacher eats "
                                         "mystery meat and becomes the lunch lady"),
    # ---- pitches (not developed yet: /town turns them into data/stories/<id>.json)
    dict(id="punch_future", rule="every punch sends you one year into the future",
         categories=["action", "absurd", "time"], mechanics=["teleport", "label", "shove"],
         premise="a bully punches him into a future where the bully is his little brother's babysitter",
         tags=["bully", "time"]),
    dict(id="inventory_real", rule="video game inventories exist in real life, nine slots each",
         categories=["gaming", "absurd"], mechanics=["label", "pick_up", "particles"],
         premise="his inventory is full of 64 bread; he trades bread for the key to save his dog",
         tags=["gaming", "minecraft"]),
    dict(id="steal_luck", rule="shaking someone's hand steals their luck",
         categories=["superpowers", "social", "mystery"], mechanics=["meter", "grab", "glow"],
         premise="the new kid shakes everyone's hand; his luck bar is full; the hero refuses the handshake",
         tags=["school", "luck"]),
    dict(id="draw_ten_seconds", rule="everything you draw becomes real for ten seconds",
         categories=["superpowers", "creative loopholes", "action"], mechanics=["particles", "portal", "countdown"],
         premise="he draws a ladder, a door, and finally a cage around a thief, ten seconds at a time",
         tags=["art", "school"]),
    dict(id="buy_iq", rule="you can buy someone's IQ", categories=["money", "social", "absurd"],
         mechanics=["label", "money", "bighead"], premise="rich kid buys the class's IQ before the test; his head "
         "grows too big for the door", tags=["school", "money"]),
    dict(id="duplicate_touch", rule="everything you touch duplicates", categories=["glitch", "absurd", "chaos"],
         mechanics=["particles", "money"], premise="he touches one coin, then his alarm clock, then his sister",
         tags=["glitch"]),
    dict(id="volume_gravity", rule="the louder you talk, the lighter you get",
         categories=["absurd", "superpowers"], mechanics=["float", "countdown"],
         premise="library silence keeps everyone on the floor; a shouting contest floats the bully away",
         tags=["school"]),
    dict(id="followers_size", rule="your follower count is your size", categories=["internet", "transformation", "trend"],
         mechanics=["grow", "shrink", "money"], premise="an influencer becomes a giant; one unfollow wave shrinks him "
         "to a mouse", tags=["influencer", "social media", "viral"]),
    dict(id="npc_town", rule="everyone repeats the same three lines, except me",
         categories=["gaming", "glitch", "mystery"], mechanics=["label", "freeze"],
         premise="the hero realises he is the only player; the glitched shopkeeper starts a fourth line",
         tags=["gaming", "npc", "meme"]),
    dict(id="homework_pet", rule="unfinished homework turns into a pet that follows you",
         categories=["absurd", "school", "comedy"], mechanics=["chase", "grow"],
         premise="three weeks of math is now a dog the size of a bus", tags=["school"]),
    dict(id="compliment_grow", rule="every compliment makes you one inch taller",
         categories=["social", "transformation", "emotional"], mechanics=["grow", "label"],
         premise="the quiet girl nobody compliments; the hero starts a compliment chain", tags=["kindness"]),
    dict(id="rain_secrets", rule="when it rains, everyone's secrets drip out loud",
         categories=["mystery", "absurd"], mechanics=["label", "env"], premise="storm on the day of the class trip",
         tags=["weather"]),
    dict(id="rewind_mistakes", rule="you can rewind any mistake, but everyone else remembers",
         categories=["time", "social"], mechanics=["teleport", "label"], premise="the hero rewinds a confession 40 times",
         tags=["crush"]),
]


# editorial ratings of the cards that have no `pitch` in their story data (order = CRITERIA order of
# the editorial ones: creativity, absurdity, humor, tension, action, surprise, ending, trend-fallback).
# The V2 stories are rated lower on absurdity: they are mystery / villain plots (mayor, thief).
_P = ("creativity", "absurdity", "humor", "tension", "action", "surprise", "ending", "trend")
_PITCH = {
    "noon_bell": (6, 5, 4, 8, 7, 7, 7, 4), "one_dollar": (7, 6, 5, 7, 6, 7, 8, 5),
    "only_listener": (6, 4, 3, 6, 3, 7, 7, 3), "health_hug": (6, 5, 4, 6, 4, 6, 7, 4),
    "four_oclock": (6, 5, 3, 8, 6, 7, 6, 4), "the_mark": (6, 5, 4, 7, 6, 6, 6, 4),
    "hand_in_hand": (6, 5, 4, 7, 6, 7, 6, 4),
    "punch_future": (9, 9, 8, 7, 8, 8, 8, 6), "inventory_real": (8, 8, 8, 6, 6, 6, 7, 8),
    "steal_luck": (7, 6, 5, 8, 6, 7, 7, 5), "draw_ten_seconds": (8, 7, 7, 8, 9, 7, 8, 5),
    "buy_iq": (8, 8, 9, 6, 5, 7, 8, 6), "duplicate_touch": (8, 9, 9, 6, 7, 8, 7, 5),
    "volume_gravity": (8, 9, 8, 6, 6, 7, 7, 4), "followers_size": (8, 8, 8, 6, 7, 7, 8, 9),
    "npc_town": (7, 7, 8, 6, 4, 7, 6, 8), "homework_pet": (7, 8, 8, 6, 7, 6, 6, 5),
    "compliment_grow": (6, 6, 5, 4, 4, 5, 7, 5), "rain_secrets": (6, 6, 6, 6, 3, 6, 5, 4),
    "rewind_mistakes": (7, 6, 7, 6, 4, 7, 7, 5),
    # V4 pitches (editorial, see docs/story_concepts_v4.md)
    "ice_cream_money": (8, 8, 8, 5, 6, 7, 8, 5), "seen_muscles": (8, 8, 8, 5, 6, 7, 8, 7),
    "yawn_sleep": (7, 8, 8, 6, 7, 7, 7, 5), "sneeze_commute": (7, 7, 8, 4, 6, 8, 9, 4),
    "lie_pixels": (8, 8, 7, 5, 5, 7, 8, 6), "loudest_gravity": (8, 9, 7, 6, 8, 7, 6, 4),
    "sing_to_drive": (8, 8, 8, 4, 5, 7, 8, 5), "clap_doubles": (7, 9, 7, 5, 7, 7, 7, 4),
    "no_cap_gravity": (7, 8, 7, 5, 7, 7, 7, 8), "one_undo": (7, 8, 7, 5, 5, 7, 8, 6),
    "cat_landlords": (7, 8, 7, 4, 5, 6, 6, 5), "morning_boss": (7, 7, 7, 6, 8, 7, 8, 7),
    "eat_become": (6, 9, 7, 5, 7, 7, 7, 5),
}
_V4_EXTRA = {   # V4 editorial: (worldbuilding, visual_gags) - pitches have no world list yet (capped at 4)
    "ice_cream_money": (9, 8), "seen_muscles": (7, 8), "yawn_sleep": (7, 9), "sneeze_commute": (9, 8),
    "lie_pixels": (7, 8), "loudest_gravity": (7, 9), "sing_to_drive": (7, 6), "clap_doubles": (6, 9),
    "no_cap_gravity": (6, 9), "one_undo": (7, 7), "cat_landlords": (8, 7), "morning_boss": (6, 8),
    "eat_become": (7, 9),
}
for _c in IDEA_CARDS:
    if _c["id"] in _PITCH and "pitch" not in _c:
        _c["pitch"] = dict(zip(_P, _PITCH[_c["id"]]), hook=7)
    if _c["id"] in _V4_EXTRA:
        _c["pitch"].update(worldbuilding=_V4_EXTRA[_c["id"]][0], visual_gags=_V4_EXTRA[_c["id"]][1])


# --------------------------------------------------------------------- scoring
def _tokens(t: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", t.lower())) - {"the", "a", "in", "this", "town", "you", "your", "every",
                                                       "time", "is", "of", "to", "and", "it", "s", "get", "when"}


def _stem(ts: set[str]) -> set[str]:
    return {t[:-1] if len(t) > 3 and t.endswith("s") else t for t in ts}


def _overlap(a: str, b: str) -> float:
    """Shared content words / words of the longer text (one shared word like 'money' in two short rules
    must not count as the same idea)."""
    ta, tb = _stem(_tokens(a)), _stem(_tokens(b))
    return len(ta & tb) / max(1, len(ta), len(tb))


def load_trends(root: Path | None = None) -> dict:
    p = (root or Path(__file__).resolve().parents[2]) / "data" / "trends.json"
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"date": None, "keywords": []}


def score_idea(card: dict, used: list[dict], trends: dict, story: dict | None = None,
               critique: dict | None = None) -> dict:
    """0-10 per criterion + weighted total + which values are measured."""
    pitch = (story or {}).get("pitch") or card.get("pitch") or {}
    s = {}
    for k in CRITERIA:
        if k not in MEASURED:
            s[k] = float(pitch.get(k, 5))          # editorial; unrated = average
    # originality (measured): overlap with published rules and with used stories
    pub = max((_overlap(card["rule"], p) for p in PUBLISHED), default=0)
    used_ov = max((_overlap(card["rule"], re.split(r"[.!?]", u.get("text", ""))[0]) for u in used), default=0)
    s["originality"] = round(max(0.0, 10 - 8 * pub - 6 * used_ov), 1)
    # trend (measured): tags vs. the trend keywords of the last research
    kw = {k.lower() for k in trends.get("keywords", [])}
    tags = {t.lower() for t in card.get("tags", []) + card.get("categories", [])}
    hits = len(kw & tags) + sum(1 for k in kw if k in card["rule"].lower())
    s["trend"] = float(min(10, 4 + 3 * hits)) if kw else float(pitch.get("trend", 5))
    # feasibility (measured): every mechanic is supported by the engine
    unsupported = [m for m in card.get("mechanics", []) if m not in SUPPORTED]
    s["feasibility"] = 10.0 - 4 * len(unsupported)
    if critique:
        s["feasibility"] = min(s["feasibility"], critique["scores"]["feasibility"] / 10)
        s["logic"] = round(critique["scores"]["logic"] / 10, 1)
        s["hook"] = round(min(float(pitch.get("hook", 7)), critique["scores"]["hook"] / 10 + 1.5), 1)
    else:
        s["logic"] = 5.0           # an undeveloped pitch has no checked logic yet
        s["hook"] = float(pitch.get("hook", 6))
    total = sum(s[k] * WEIGHTS[k] for k in CRITERIA) / sum(WEIGHTS.values())
    # ---- V4: world simulation, visual gags, anti-generic filter, exchangeability test, pattern variety
    world = (story or {}).get("world") or card.get("world") or []
    s["worldbuilding"] = float(pitch.get("worldbuilding", 5))
    if len(world) < MIN_WORLD_EFFECTS:      # no documented world simulation -> weak worldbuilding
        s["worldbuilding"] = min(s["worldbuilding"], 4.0)
    s["visual_gags"] = float(pitch.get("visual_gags", 5))
    pattern = (story or {}).get("pattern") or card.get("pattern")
    if pattern and pattern in last_patterns(used):
        s["originality"] = round(max(0.0, s["originality"] - 1.0), 1)     # same pattern as just produced
    v4 = sum(s[k] * w for k, w in V4_WEIGHTS.items())
    gen = generic_hits(card, story)
    if gen and not ((story or {}).get("generic_ok") or card.get("generic_ok")):
        v4 -= 0.75 * len(gen)                                              # standard plots are devalued
    swap = swap_share(story, card.get("rule", ""))
    return {"scores": {k: round(v, 1) for k, v in s.items()}, "total": round(total, 2),
            "v4_total": round(v4, 2), "pattern": pattern, "world_effects": len(world),
            "generic": gen, "swap_share": swap,
            "measured": sorted(MEASURED), "unsupported": unsupported}


def reject_reason(card: dict, sc: dict, used_ids: set[str]) -> str | None:
    if card.get("story") and card["story"] in used_ids:
        return "already produced"
    low = [k for k in BORING_GATES if sc["scores"][k] < MIN_GATE]
    if low:
        return "boring / predictable: " + ", ".join(f"{k} {sc['scores'][k]}" for k in low)
    if len(sc.get("generic", [])) >= GENERIC_LIMIT and not card.get("generic_ok"):
        return "Standardplot (Anti-Generic-Filter): " + ", ".join(sc["generic"])
    if sc.get("swap_share") is not None and sc["swap_share"] < MIN_SWAP_SHARE:
        return f"Austauschbarkeitstest nicht bestanden (nur {sc['swap_share']:.0%} der Saetze brauchen die Regel)"
    if sc.get("v4_total", 10) < MIN_V4_TOTAL:
        return f"V4-Score {sc['v4_total']} < {MIN_V4_TOTAL}"
    if sc["scores"]["originality"] < 5:
        return f"too close to a published or used story (originality {sc['scores']['originality']})"
    if sc["total"] < MIN_TOTAL:
        return f"total {sc['total']} < {MIN_TOTAL}"
    if sc["unsupported"]:
        return "engine cannot show: " + ", ".join(sc["unsupported"])
    return None


# The 11 questions of the quality standard, answered before anything is rendered.
# m = measured (critic / timing), e = editorial rating of the idea card.
QA_QUESTIONS = [
    ("Ist die Grundidee wirklich aussergewoehnlich?", "e", lambda sc, cr: min(sc["creativity"], sc["absurdity"]) >= 7
     and sc["originality"] >= 6),
    ("Wuerde der erste Satz sofort neugierig machen?", "m", lambda sc, cr: cr["scores"]["hook"] >= 70),
    ("Ist die Weltregel verstaendlich?", "m", lambda sc, cr: cr["scores"]["clarity"] >= 80),
    ("Hat der Hauptcharakter ein nachvollziehbares Ziel?", "m", lambda sc, cr: cr["scores"]["motivation"] >= 80),
    ("Haengen die Ereignisse logisch zusammen?", "m", lambda sc, cr: cr["scores"]["logic"] >= 85),
    ("Ist die Geschichte unterhaltsam?", "e", lambda sc, cr: sc["humor"] >= 7 or sc["action"] >= 8),
    ("Gibt es kreative oder ueberraschende Konsequenzen?", "m", lambda sc, cr: cr["scores"]["twist"] >= 80
     and sc["surprise"] >= 7),
    ("Gibt es genuegend sichtbare Handlung?", "m", lambda sc, cr: cr["scores"]["action"] >= 80),
    ("Wird die Geschichte kontinuierlich interessanter?", "m", lambda sc, cr: cr["scores"]["tension"] >= 70),
    ("Ist das Ende logisch und ueberraschend?", "m", lambda sc, cr: cr["scores"]["ending"] >= 80 and sc["ending"] >= 7),
    ("Kann die Geschichte innerhalb von 40 Sekunden verstanden werden?", "m",
     lambda sc, cr: cr["est_seconds"] <= 39 and cr["scores"]["clarity"] >= 80),
    # V4
    ("Praegt die Weltregel die ganze Gesellschaft (>= 10 Alltagsfolgen)?", "e",
     lambda sc, cr: sc.get("worldbuilding", 0) >= 6),
    ("Gibt es genug visuelle Gags (Humor nicht nur im Text)?", "e", lambda sc, cr: sc.get("visual_gags", 0) >= 7),
]


def preflight(scores: dict, critique: dict) -> dict:
    ans = [{"q": q, "kind": "measured" if k == "m" else "editorial", "yes": bool(f(scores, critique))}
           for q, k, f in QA_QUESTIONS]
    return {"passed": all(a["yes"] for a in ans), "answers": ans}


def ideate(stories: list[dict], used: list[dict], idea: str | None = None, trends: dict | None = None,
           develop=None, critic_fn=None, top_n: int = 3) -> dict:
    """Run steps 1-6. `develop(story) -> drafts` and `critic_fn(draft) -> critique` are injected by the
    generator. Returns {'chosen': draft, 'report': {...}}."""
    trends = trends if trends is not None else load_trends()
    by_id = {s["id"]: s for s in stories}
    used_ids = {u.get("kit") for u in used}
    cards = [dict(c) for c in IDEA_CARDS]
    # stories from data/stories without a card (added by /town) get a card from their own data
    for c in cards:                       # V2 cards point at stories.py for the rule text
        st = by_id.get(c.get("story"))
        if st and c["rule"].startswith("("):
            c["rule"] = st.get("rule", c["rule"])
    known = {c.get("story") for c in cards}
    for st in stories:
        if st["id"] not in known:
            cards.append(dict(id=st["id"], story=st["id"], rule=st.get("rule", ""), categories=st.get("categories", []),
                              mechanics=st.get("mechanics", []), premise=st.get("logline", ""), tags=st.get("tags", [])))
    if idea:
        words = _tokens(idea)
        for c in cards:
            c["_match"] = len(words & _tokens(c["rule"] + " " + c.get("premise", "") + " " + " ".join(c.get("tags", []))))
        best = max(c["_match"] for c in cards)
        if best:
            cards = [c for c in cards if c["_match"] >= max(1, best - 1)] + [c for c in cards if c["_match"] < max(1, best - 1)]
    best_match = max((c.get("_match", 0) for c in cards), default=0)
    rows = []
    for c in cards:
        st = by_id.get(c.get("story"))
        sc = score_idea(c, used, trends, st)
        rej = reject_reason(c, sc, used_ids)
        # the user's own idea wins over the editorial "boring" gate (the user decided the RULE), but a used
        # story, an unshowable mechanic, a standard plot or a failed exchangeability test is still rejected
        # (V4: the user gives the rule, the plot must still be built from the rule)
        if rej and idea and c.get("_match") and c["_match"] == best_match and not rej.startswith(
                ("already", "engine", "Standardplot", "Austauschbarkeit")):
            rej = None
        rows.append({"card": c, "score": sc, "reject": rej, "developed": bool(st), "match": c.get("_match", 0)})
    considered = rows
    keep = [r for r in considered if not r["reject"]]
    keep.sort(key=lambda r: (r["match"], r["score"]["v4_total"]), reverse=True)
    top = [r for r in keep if r["developed"]][:top_n]
    pitches = [r for r in keep if not r["developed"]][:5]
    # develop the top three: every draft, critic, re-score with the measured critic values
    finalists = []
    for r in top:
        st = by_id[r["card"]["story"]]
        drafts = develop(st) if develop else []
        for d in drafts:
            d["critique"] = critic_fn(d) if critic_fn else None
        drafts.sort(key=lambda d: (d["critique"]["passed"], d["critique"]["total"]) if d["critique"] else (0, 0),
                    reverse=True)
        if not drafts:
            continue
        best = drafts[0]
        rs = score_idea(r["card"], used, trends, st, best["critique"])
        combined = round(0.6 * rs["v4_total"] * 10 + 0.4 * best["critique"]["total"], 1)
        pf = preflight(rs["scores"], best["critique"])
        finalists.append({"row": r, "draft": best, "drafts": drafts, "rescore": rs, "combined": combined,
                          "preflight": pf, "passed": best["critique"]["passed"] and pf["passed"]})
    finalists.sort(key=lambda f: (f["row"]["match"], f["passed"], f["combined"]), reverse=True)
    report = {
        "ideas_considered": len(considered),
        "trends": trends,
        "ideas": [{"id": r["card"]["id"], "rule": r["card"]["rule"], "categories": r["card"].get("categories", []),
                   "developed": r["developed"], "total": r["score"]["total"], "v4_total": r["score"]["v4_total"],
                   "pattern": r["score"]["pattern"], "generic": r["score"]["generic"],
                   "swap_share": r["score"]["swap_share"], "scores": r["score"]["scores"],
                   "rejected": r["reject"]} for r in sorted(rows, key=lambda r: -r["score"]["v4_total"])],
        "top3": [{"id": f["row"]["card"]["id"], "idea_score": f["rescore"]["v4_total"],
                  "critic": f["draft"]["critique"]["total"], "passed": f["passed"], "combined": f["combined"],
                  "drafts": len(f["drafts"]),
                  "preflight_failed": [a["q"] for a in f["preflight"]["answers"] if not a["yes"]]} for f in finalists],
        "best_pitches_to_develop": [r["card"]["id"] for r in pitches],
        "measured_criteria": sorted(MEASURED),
    }
    chosen = finalists[0]["draft"] if finalists else None
    if chosen is not None:
        report["chosen"] = finalists[0]["row"]["card"]["id"]
        report["preflight"] = finalists[0]["preflight"]
    return {"chosen": chosen, "finalists": finalists, "report": report}
