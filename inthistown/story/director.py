"""Auto-director: turns plain story sentences into stage directions.

Used for custom stories typed by the user and for stories written by a local
LLM.  Kit stories already carry hand-written directions; the director only
fills what is missing (it never overrides explicit directions).
"""
from __future__ import annotations

import re

LOC_WORDS = [
    (r"\b(class|classroom|lesson|test|exam|homework)\b", "classroom"),
    (r"\b(school|hallway|locker)\b", "school"),
    (r"\b(hospital|doctor|nurse|surgery|born)\b", "hospital"),
    (r"\b(store|supermarket|shop|cashier|milk|groceries)\b", "supermarket"),
    (r"\b(prison|jail|cell|arrested|inmate)\b", "prison"),
    (r"\b(police|cop|station|officer)\b", "police"),
    (r"\b(playground|swing|slide|recess)\b", "playground"),
    (r"\b(park|bench|fountain)\b", "park"),
    (r"\b(office|boss|work|job|mayor's)\b", "office"),
    (r"\b(lab|laboratory|scientist|experiment|potion)\b", "lab"),
    (r"\b(vault|bank)\b", "vault"), (r"\b(mansion|villa|rich|millionaire)\b", "mansion"),
    (r"\b(poor|slum|broke|homeless)\b", "poor_district"),
    (r"\b(hideout|secret room|hidden room|screens)\b", "hideout"),
    (r"\b(bunker|shelter|underground|siren)\b", "bunker"),
    (r"\b(bed|bedroom|woke|wake|sleep|asleep|night)\b", "bedroom"),
    (r"\b(home|house|dinner|sofa|tv|living room|kitchen)\b", "living_room"),
    (r"\b(neighbou?r|street i live|our street|front door)\b", "suburb"),
    (r"\b(town|city|street|outside|everyone|downtown)\b", "city"),
]

PEOPLE = [
    (r"\bmom|mother|mum\b", "mom"), (r"\bdad|father\b", "dad"), (r"\b(best )?friend\b", "friend"),
    (r"\bteacher\b", "teacher"), (r"\bbully\b", "bully"), (r"\bdoctor\b", "doctor"),
    (r"\b(cop|police|officer|guard)\b", "officer"), (r"\bmayor\b", "mayor"), (r"\bsister\b", "sister"),
    (r"\bgrand(pa|father|ma|mother)\b", "grandpa"), (r"\bscientist\b", "scientist"),
    (r"\b(stranger|man in|guy in|hoodie)\b", "stranger"), (r"\b(cashier|clerk)\b", "cashier"),
    (r"\b(rich man|millionaire|billionaire)\b", "rich"), (r"\b(girl)\b", "girl"),
]

ACTION_WORDS = [
    (r"\b(ran away|run away|fled|escaped)\b", "run_away"), (r"\b(ran|run|rushed|sprinted)\b", "run"),
    (r"\b(cried|crying|cry|tears|sobbed)\b", "cry"), (r"\b(laughed|laughing|laugh)\b", "laugh"),
    (r"\b(screamed|scream|yelled)\b", "scared"), (r"\b(pointed|point)\b", "point"),
    (r"\b(gave|handed|give|offered)\b", "give"), (r"\b(picked up|grabbed|took|found|pulled out)\b", "pick_up"),
    (r"\b(sat|sit|sitting)\b", "sit"), (r"\b(woke|wake)\b", "wake_up"), (r"\b(jumped|jump)\b", "jump"),
    (r"\b(hugged|hug)\b", "hug"), (r"\b(walked|went|followed|walk)\b", "walk"),
    (r"\b(shocked|couldn't believe|froze|stared|what\?)\b", "surprised"),
    (r"\b(angry|furious|mad|stormed)\b", "angry"), (r"\b(scared|afraid|terrified|panicked)\b", "afraid"),
    (r"\b(thought|realized|noticed|wondered|figured)\b", "think"), (r"\b(smiled|happy|excited)\b", "happy"),
    (r"\b(waved|wave|hi)\b", "wave"), (r"\b(argued|shouted at|told me to)\b", "argue"),
    (r"\b(fell|collapsed)\b", "fall"), (r"\b(danced|dance)\b", "dance"), (r"\b(won|win|cheered)\b", "cheer"),
    (r"\b(said|says|asked|told|whispered)\b", "talk"),
]

STRONG_WORDS = {"never", "nobody", "everyone", "only", "illegal", "negative", "worst", "dead", "secret",
                "forbidden", "fake", "real", "me", "zero", "million", "billion", "forever", "last", "first",
                "rich", "poor", "legendary", "mythic", "impossible", "everything", "nothing", "same", "wrong",
                "run", "behind", "always", "mine"}


def guess_location(text: str, default: str = "city") -> str:
    t = text.lower()
    for pat, loc in LOC_WORDS:
        if re.search(pat, t):
            return loc
    return default


def guess_people(text: str) -> list[str]:
    t = text.lower()
    out = []
    for pat, who in PEOPLE:
        if re.search(pat, t) and who not in out:
            out.append(who)
    return out


def guess_action(text: str) -> str | None:
    t = text.lower()
    for pat, act in ACTION_WORDS:
        if re.search(pat, t):
            return act
    return None


def highlight_words(text: str, limit: int = 3) -> list[str]:
    words = re.findall(r"[$\-]?[\w',]+", text)
    out = []
    for w in words:
        core = w.strip(",.'").lower()
        if re.search(r"\d", w) or core in STRONG_WORDS or (w[:1].isupper() and w.isupper() and len(w) > 1):
            out.append(w.strip(",."))
    return out[:limit]


def _actor(low: str, act: str | None) -> str | None:
    """Who performs the action: the person named right before the verb ("the teacher laughed")."""
    if not act:
        return None
    pat = next((p for p, a in ACTION_WORDS if a == act), None)
    m = re.search(pat, low) if pat else None
    if not m:
        return None
    before = low[:m.start()]
    best, best_pos = None, -1
    for ppat, who in PEOPLE:
        for pm in re.finditer(ppat, before):
            if pm.end() > best_pos:
                best, best_pos = who, pm.end()
    gap = before[best_pos:] if best else ""
    if best and len(gap) < 25 and not re.search(r"\b(i|me|we)\b", gap):
        return best
    return None


def direct(beats: list[dict], allow_new_cast: bool = True) -> tuple[list[dict], list[dict]]:
    """Fill missing directions in-place. Returns (beats, cast)."""
    cast_ids = ["me"]
    prev_loc = None
    prev_cast = ["me"]
    n = len(beats)
    for i, b in enumerate(beats):
        text = b["text"]
        frac = i / max(1, n - 1)
        if i == 0:
            ph = "hook"
        elif i == n - 1:
            ph = "ending"
        elif i == n - 2 and n >= 4:
            ph = "twist"
        elif i == 1 or frac < 0.3:
            ph = "rule"
        else:
            ph = "conflict" if frac < 0.75 else "twist"
        b.setdefault("phase", ph)
        if not b.get("loc"):
            b["loc"] = guess_location(text, prev_loc or ("bedroom" if i == 0 and "woke" in text.lower() else "city"))
            if prev_loc and b["loc"] != prev_loc and not re.search(
                    r"\b(went|walked|ran|at|in the|inside|arrived|got to|back|came to|to our|to my|home|later|next day|that night|next morning)\b", text.lower()):
                b["loc"] = prev_loc   # don't jump locations on a mere keyword
        people = guess_people(text)
        if not b.get("cast"):
            if b["loc"] != prev_loc:
                b["cast"] = ["me"] + [p for p in people if p != "me"]
            else:
                b["cast"] = list(dict.fromkeys(prev_cast + [p for p in people if p not in prev_cast]))[:4]
        for c in b["cast"]:
            cid = c.split("@")[0]
            if cid not in cast_ids:
                cast_ids.append(cid)
        if not b.get("act"):
            a = guess_action(text)
            subj = "me"
            low = text.lower()
            subj = _actor(low, a) or subj
            if a in ("give", "point", "talk", "argue", "hug", "wave") and len(b["cast"]) > 1:
                other = [c.split("@")[0] for c in b["cast"] if c.split("@")[0] != subj]
                tgt = other[0] if other else "me"
                b["act"] = f"{subj}:{a}>{tgt}"
            elif a == "run":
                b["act"] = f"{subj}:run_away"
            elif a == "walk":
                b["act"] = f"{subj}:walk_to(center)"
            elif a:
                b["act"] = f"{subj}:{a}"
            else:
                b["act"] = "me:" + {"hook": "surprised", "rule": "think", "conflict": "talk", "action": "run_to(front)",
                                    "twist": "surprised", "ending": "afraid"}.get(b["phase"], "think")
        b.setdefault("hl", highlight_words(text))
        if "sfx" not in b:
            b["sfx"] = {"hook": "pop", "twist": "sting", "ending": "boom"}.get(b["phase"])
        if "shot" not in b:
            b["shot"] = {"hook": "push", "rule": "wide", "conflict": "medium", "action": "track", "twist": "close",
                         "ending": "low"}.get(b["phase"], "medium")
        if '"' in text and "speaker" not in b and len(b["cast"]) > 1:
            m = re.search(r"(\w+) said|said (\w+)|(\w+) whispered|(\w+) asked", text.lower())
            who = None
            if m:
                g = [x for x in m.groups() if x]
                if g and g[0] in ("he", "she", "they"):
                    who = [c.split("@")[0] for c in b["cast"] if c.split("@")[0] != "me"][0]
                elif g and g[0] in ("i",):
                    who = "me"
            b["speaker"] = who or [c.split("@")[0] for c in b["cast"] if c.split("@")[0] != "me"][0]
        # numbers about heads become labels
        if "fx" not in b and re.search(r"above (their|my|his|her) head|over (their|my|his|her) head", text.lower()):
            num = re.search(r"[-$]*\d[\d,]*", text)
            if num:
                b["fx"] = [{"type": "label", "who": "me", "text": num.group(0),
                            "color": "#ff3b3b" if "-" in num.group(0) or "negative" in text.lower() else "#4cff6a"}]
        prev_loc = b["loc"]
        prev_cast = [c.split("@")[0] for c in b["cast"]]
    cast = [{"id": c} for c in cast_ids]
    return beats, cast
