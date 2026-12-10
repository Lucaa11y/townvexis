"""Meaning-based emphasis plan for narration (Voice Engine V2, Luca's section 4).

Before synthesis every sentence is analysed:
  * function words   - grammar only (articles, prepositions, auxiliaries, pronouns, conjunctions)
  * content words    - carry meaning
  * new information  - first mention of a content word in the script
  * surprise         - the clause after a turn marker (but, instead, until, not ... but ...)
  * contrast pair    - "not from the NIGHT ... but from the SUN"
  * groups           - words that belong together and are spoken as one unit
                       ("giant wheels", "moving wall of darkness", "same planet")
  * focus            - per clause ONE word gets the main stress: contrast > surprise/new key word >
                       last new content word.  Rotating the focus position avoids the same stress
                       pattern in every sentence.

The plan is rendered per engine:
  * Kokoro (misaki G2P): markup `[word](-1)` / `[word](-2)` lowers stress, `[word](+1)`/`(+2)` lifts
    a word that has no primary stress (misaki cannot lift a word that already has one, so focus on
    content words works by lowering the competing words of the same clause).
  * Instruction models (Qwen3-TTS): a style instruction naming the focus words.
  * Text-only models (Chatterbox): punctuation only (see `flow_punctuation`).

Pure heuristics (no model download), spaCy is NOT required.  Deterministic -> testable."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

FUNCTION = set("""
a an the this that these those some any each every no
of in on at by for from to into onto out over under with without about around through across
after before behind between up down off than as like
is are was were be been being am do does did have has had will would can could shall should may
might must 's
i you he she it we they me him her us them my your his its our their mine yours
who whom whose which what that there here
and or but so yet nor because if when while until although though since unless whether
not just even very also only then
""".split())

# pronoun words that are nothing but one stressed vowel; misaki's own stress is kept (first person!)
OWN_VOWEL = {"i", "i'm", "i'll", "i've", "i'd"}

# a turn in the story: the following clause carries the surprise
TURN = {"but", "instead", "until", "suddenly", "except", "actually", "turns", "although"}
# words that are always informative in this genre
ALWAYS_KEY = {"never", "nobody", "everyone", "forever", "entire", "thousands", "millions", "every",
              "both", "same", "too"}
# content words that rarely deserve stress (weak verbs / fillers)
WEAK = {"were", "was", "had", "been", "built", "thought", "got", "get", "make", "made", "living",
        "just", "really", "even", "also", "still", "people"}

# pronunciation aids for words Kokoro's G2P gets wrong; word -> misaki phonemes (IPA-like).
# Kept empty until the user reports a concrete wrong word (no guessing).
PRONOUNCE: dict[str, str] = {}

_WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9'’\-]*")


@dataclass
class Tok:
    text: str            # display text incl. trailing punctuation
    word: str            # lower-case bare word
    clause: int
    role: str = "content"        # function | content
    new: bool = False
    surprise: bool = False
    contrast: bool = False
    key: bool = False            # story keyword (beat highlight)
    always: bool = False         # genre key word (never, everyone, thousands ...)
    weak: bool = False
    focus: bool = False
    group: int = -1
    stress: int | None = None    # misaki stress override

    def to_dict(self):
        return {k: v for k, v in self.__dict__.items() if v not in (None, False, -1) or k in ("text", "role")}


@dataclass
class Plan:
    text: str
    toks: list[Tok] = field(default_factory=list)

    @property
    def focus_words(self) -> list[str]:
        return [t.word for t in self.toks if t.focus]

    def groups(self) -> list[str]:
        out: dict[int, list[str]] = {}
        for t in self.toks:
            if t.group >= 0:
                out.setdefault(t.group, []).append(t.word)
        return [" ".join(v) for _, v in sorted(out.items()) if len(v) > 1]


def _bare(w: str) -> str:
    return re.sub(r"[^a-z0-9'’\-]", "", w.lower()).replace("’", "'")


def analyze(text: str, keywords: list[str] | None = None) -> Plan:
    """Emphasis plan for `text`.  `keywords` (e.g. a beat's highlight words) are always key."""
    keys = {_bare(k) for k in (keywords or []) for k in k.split()}
    raw = text.split()
    toks: list[Tok] = []
    clause = 0
    seen: set[str] = set()
    after_turn = False
    for i, piece in enumerate(raw):
        m = _WORD.search(piece)
        if not m:
            continue
        w = _bare(m.group(0))
        stem = w[:-2] if w.endswith("'s") else w
        t = Tok(piece, w, clause)
        t.role = "function" if w in FUNCTION else "content"
        t.key = (stem in keys) or (w in keys)      # story keyword: also a function word keeps its stress
        if w in TURN:
            after_turn = True
        if t.role == "content":
            t.weak = w in WEAK
            t.new = stem not in seen and not t.weak
            seen.add(stem)
            t.key = (stem in keys) or (w in keys)
            t.always = w in ALWAYS_KEY
            t.surprise = after_turn and not t.weak
        toks.append(t)
        if re.search(r"[,;:.!?…]$|\.\.\.$|—$", piece):
            clause += 1
            if re.search(r"[.!?]$", piece):
                after_turn = False
    _contrast(toks)
    _groups(toks)
    _focus(toks)
    _stress(toks)
    return Plan(text, toks)


def _contrast(toks: list[Tok]):
    """'not (from) the X ... but (from) the Y' -> X and Y are a contrast pair."""
    words = [t.word for t in toks]
    for i, w in enumerate(words):
        if w != "not":
            continue
        x = next((j for j in range(i + 1, min(i + 6, len(toks))) if toks[j].role == "content"), None)
        b = next((j for j in range(i + 1, min(i + 10, len(toks))) if words[j] == "but"), None)
        if x is None or b is None:
            continue
        y = next((j for j in range(b + 1, min(b + 6, len(toks))) if toks[j].role == "content"), None)
        if y is not None:
            toks[x].contrast = toks[y].contrast = True


def _groups(toks: list[Tok]):
    """Adjacent content words (optionally joined by 'of') in one clause form a group."""
    gid = -1
    prev_content = False
    for i, t in enumerate(toks):
        link = (t.word == "of" and prev_content and i + 1 < len(toks)
                and toks[i + 1].role == "content" and toks[i + 1].clause == t.clause)
        if t.role == "content" and not t.weak:
            if not (prev_content and toks[i - 1].clause == t.clause):
                gid += 1
            t.group = gid
            prev_content = True
        elif link:
            t.group = gid
            prev_content = True     # keep the group open across "of"
        else:
            prev_content = False


def _focus(toks: list[Tok]):
    """One focus per clause; never the same relative position three clauses in a row."""
    by_clause: dict[int, list[Tok]] = {}
    for t in toks:
        by_clause.setdefault(t.clause, []).append(t)
    last_pos: list[str] = []
    for c in sorted(by_clause):
        cl = [t for t in by_clause[c] if t.role == "content" and not t.weak]
        if not cl:
            continue
        pick = (next((t for t in cl if t.contrast), None)
                or next((t for t in cl if t.key and t.new), None)
                or next((t for t in reversed(cl) if t.surprise and t.new), None)
                or next((t for t in cl if t.always), None)
                or next((t for t in reversed(cl) if t.new), None)
                or cl[-1])
        pos = "end" if pick is cl[-1] else "inner"
        if len(last_pos) >= 2 and last_pos[-1] == last_pos[-2] == pos == "end" and len(cl) > 1:
            alt = next((t for t in cl[:-1] if t.new or t.key), None)
            if alt is not None:
                pick, pos = alt, "inner"
        pick.focus = True
        last_pos.append(pos)


def _stress(toks: list[Tok]):
    """misaki overrides, deliberately conservative: function words fully unstressed (no random
    stress on 'this', 'were', 'into'), weak content words lowered one step.  Words of a group keep
    their own stress (lowering them made phrases sound swallowed); the focus itself cannot be lifted
    in misaki when it already has primary stress, so focus works by removing competing stress."""
    for t in toks:
        if t.word in PRONOUNCE:
            continue
        if t.word in OWN_VOWEL:      # "I" is one bare diphthong: fully unstressed, Kokoro swallows it
            continue
        if t.role == "function" and not t.contrast and not t.key:
            t.stress = -2
        elif t.weak and not t.focus:
            t.stress = -1


def kokoro_markup(plan: Plan) -> str:
    """Text with misaki markup.  Trailing punctuation stays outside the brackets so sentence
    splitting and pauses behave exactly as without markup."""
    out = []
    for t in plan.toks:
        m = re.match(r"^(\W*)(.*?)([^\w'’]*)$", t.text)
        pre, core, post = m.group(1), m.group(2), m.group(3)
        if t.word in PRONOUNCE:
            out.append(f"{pre}[{core}](/{PRONOUNCE[t.word]}/){post}")
        elif t.stress is not None and core:
            out.append(f"{pre}[{core}]({t.stress:+d}){post}")
        else:
            out.append(t.text)
    return " ".join(out)


def strip_markup(text: str) -> str:
    return re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)


def instruct_hint(plan: Plan, base: str) -> str:
    fw = ", ".join(dict.fromkeys(plan.focus_words))
    return f"{base} Stress only the key words: {fw}." if fw else base


def flow_punctuation(text: str, keep_last: bool = True) -> str:
    """Sentence ends inside the script -> commas, so the model keeps a continuation tone instead of
    falling at every period (Luca: 'zu starke Betonung von Satzenden').  Only the last period stays."""
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    if len(parts) < 2:
        return text
    out = parts[0]
    for nxt in parts[1:]:
        out = re.sub(r"(\.\.\.|[.!?])+$", "", out.rstrip())
        keep_cap = re.match(r"(I\b|I'|[A-Z]{2,}|[A-Z][a-z]+ [A-Z])", nxt)
        out += ", " + (nxt if keep_cap else nxt[0].lower() + nxt[1:])
    if not keep_last:
        out = re.sub(r"[.!?]+$", "", out)
    return out


def report_md(plan: Plan) -> str:
    rows = ["| word | role | new | surprise | contrast | focus | stress |", "|---|---|---|---|---|---|---|"]
    for t in plan.toks:
        rows.append(f"| {t.text} | {t.role}{' (weak)' if t.weak else ''} | {'x' if t.new else ''} | "
                    f"{'x' if t.surprise else ''} | {'x' if t.contrast else ''} | {'**x**' if t.focus else ''} | "
                    f"{'' if t.stress is None else t.stress} |")
    g = plan.groups()
    return ("Focus words: " + ", ".join(plan.focus_words) + "\n\nGroups: " + "; ".join(g) + "\n\n"
            + "\n".join(rows) + "\n")
