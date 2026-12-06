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
Rules:
- First sentence MUST start with "In this town," and state a strange world rule.
- Second sentence: the shocking personal problem of the narrator ("I").
- Then: explain the rule (1 sentence), conflict and escalation (3-4 sentences),
  a surprising but logical twist (2-3 sentences), a punchy ending line that leaves a strong feeling.
- 85 to 100 words total. Short sentences (max 16 words). Simple spoken American English.
- No violence beyond PG, no real people or brands, no cliffhanger like "part 2".
- Do not reuse these previous premises: {avoid}
Return ONLY JSON: {{"title": "...", "beats": [{{"text": "...", "phase": "hook|rule|conflict|twist|ending",
"location": "one of: {locations}", "characters": ["me", "mom", "dad", "friend", "teacher", "bully",
"doctor", "officer", "mayor", "sister", "grandpa", "scientist", "stranger", "cashier", "rich"]}}]}}
"""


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
    beats = []
    for b in out.get("beats", []):
        t = str(b.get("text", "")).strip()
        if not t:
            continue
        nb = {"text": t, "phase": b.get("phase") if b.get("phase") in
              ("hook", "rule", "conflict", "twist", "ending") else None}
        if b.get("location") in (locations or []):
            nb["loc"] = b["location"]
        chars = [c for c in b.get("characters", []) if isinstance(c, str) and re.fullmatch(r"[a-z_]+", c)]
        if chars:
            nb["cast"] = list(dict.fromkeys(["me"] + chars))[:4]
        nb = {k: v for k, v in nb.items() if v}
        beats.append(nb)
    if len(beats) < 6 or not beats[0]["text"].lower().startswith("in this town"):
        return None
    return {"title": out.get("title", "In This Town"), "beats": beats}
