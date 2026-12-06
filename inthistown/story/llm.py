"""Optional local LLM backend (Ollama, free, runs on the user's machine).

If an Ollama server is reachable, it writes brand-new stories; the built-in
kit engine is used otherwise.  Output is validated and passed through the
auto-director, so the LLM only has to write good sentences.
"""
from __future__ import annotations

import json
import logging
import re
import urllib.request

log = logging.getLogger(__name__)

THEMES = ["money", "superpowers", "survival", "secrets", "strange laws", "school", "time", "friendship",
          "betrayal", "rich vs poor", "magic items", "social ranks", "numbers above heads",
          "special abilities", "forbidden actions", "alternate realities"]

PROMPT = """You write viral YouTube Shorts scripts in the "In This Town" Roblox story format.
Write ONE brand-new, original story about the theme: {theme}.{idea}
Structure (about 100 words, 30-37 seconds spoken):
- hook (0-3 s): first sentence MUST start with "In this town," and state an unusual but simple world rule
  in at most 10 words; then the narrator's ("I") shocking personal problem.
- rule (3-8 s): explain the rule so a child understands it. Plant one detail the twist will pay off later.
- conflict (8-15 s): a concrete problem with a clear goal for the narrator and a reason it matters.
- action (15-28 s): 4-5 short sentences of PHYSICAL action caused by the conflict: running, chasing,
  grabbing, hiding, escaping, confronting, time pressure. Every event is caused by the previous one.
- twist (28-36 s): unexpected but logical, it MUST pay off the detail planted in the rule.
- ending (by 40 s): a short consequence line with a strong feeling.
Every sentence: max 14 words, simple spoken American English, cause -> effect, no random events,
no characters without a purpose. PG only, no real people or brands, no "part 2".
Do not reuse these previous premises: {avoid}
Return ONLY JSON: {{"title": "...", "goal": "what the narrator wants", "rule": "the town rule",
"beats": [{{"text": "...", "phase": "hook|rule|conflict|action|twist|ending",
"why": "what causes this sentence", "stakes": "why it matters to the narrator",
"location": "one of: {locations}", "characters": ["me", "mom", "dad", "friend", "teacher", "bully",
"doctor", "officer", "mayor", "sister", "grandpa", "scientist", "stranger", "cashier", "rich"]}}]}}
"""

REVISE = """You are a strict story editor. Rewrite this "In This Town" Shorts story so it fixes every problem
listed, keeps what works, and keeps the same JSON format and the same structure rules
(hook / rule / conflict / action / twist / ending, about 100 words, max 14 words per sentence).
Problems found by the story QA:
{feedback}
Story JSON:
{story}
Return ONLY the corrected JSON."""


def available(url: str, timeout: float = 1.5) -> bool:
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/api/tags", timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def generate(url: str, model: str, theme: str, idea: str = "", avoid: list[str] | None = None,
             locations: list[str] | None = None, timeout: float = 180) -> dict | None:
    prompt = PROMPT.format(theme=theme, idea=f"\nThe user's idea: {idea}" if idea else "",
                           avoid="; ".join((avoid or [])[:25]) or "none",
                           locations=", ".join(locations or []))
    body = json.dumps({"model": model, "prompt": prompt, "stream": False, "format": "json",
                       "options": {"temperature": 0.95, "top_p": 0.95}}).encode()
    req = urllib.request.Request(url.rstrip("/") + "/api/generate", data=body,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read())
        out = json.loads(data.get("response", "{}"))
    except Exception as e:
        log.warning("ollama generation failed: %s", e)
        return None
    return _parse(out, locations)


def _parse(out: dict, locations: list[str] | None) -> dict | None:
    beats = []
    for b in out.get("beats", []):
        t = str(b.get("text", "")).strip()
        if not t:
            continue
        nb = {"text": t, "phase": b.get("phase") if b.get("phase") in
              ("hook", "rule", "conflict", "action", "twist", "ending") else None}
        for k in ("why", "stakes"):
            if isinstance(b.get(k), str) and b[k].strip():
                nb[k] = b[k].strip()[:120]
        if nb.get("why"):
            nb["link"] = nb["why"]
        if b.get("location") in (locations or []):
            nb["loc"] = b["location"]
        chars = [c for c in b.get("characters", []) if isinstance(c, str) and re.fullmatch(r"[a-z_]+", c)]
        if chars:
            nb["cast"] = list(dict.fromkeys(["me"] + chars))[:4]
        nb = {k: v for k, v in nb.items() if v}
        beats.append(nb)
    if len(beats) < 6 or not beats[0]["text"].lower().startswith("in this town"):
        return None
    return {"title": out.get("title", "In This Town"), "beats": beats, "goal": out.get("goal"),
            "rule": out.get("rule"), "_raw": out}


def revise(url: str, model: str, story: dict, feedback: str, locations: list[str] | None = None,
           timeout: float = 180) -> dict | None:
    """One rewrite round driven by the critic's findings (see critic.py)."""
    body = json.dumps({"model": model, "prompt": REVISE.format(feedback=feedback, story=json.dumps(
        story.get("_raw", story))[:6000]), "stream": False, "format": "json",
        "options": {"temperature": 0.6}}).encode()
    req = urllib.request.Request(url.rstrip("/") + "/api/generate", data=body,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read())
        out = json.loads(data.get("response", "{}"))
    except Exception as e:
        log.warning("ollama revision failed: %s", e)
        return None
    return _parse(out, locations)
