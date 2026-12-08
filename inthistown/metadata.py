"""YouTube metadata (title, description, hashtags) and editorial assessments."""
from __future__ import annotations

import re

THEME_TAGS = {
    "money": ["#money", "#rich"], "numbers above heads": ["#mystery"], "social ranks": ["#rarity"],
    "superpowers": ["#superpowers"], "strange laws": ["#weirdlaws"], "time": ["#timefreeze"],
    "secrets": ["#secrets"], "betrayal": ["#betrayal"], "magic items": ["#magic"], "survival": ["#survival"],
    "alternate realities": ["#paralleluniverse"], "forbidden actions": ["#mystery"],
    "special abilities": ["#powers"], "custom": [],
}

POLICY_NOTES = [
    "Upload is never automatic: review the video and click publish yourself.",
    "YouTube's 'altered or synthetic content' label is required for realistic content that viewers could "
    "mistake for real people/events. Clearly animated Roblox-style fiction normally does not need it; "
    "the narrator is an AI voice - if in doubt, tick the disclosure box.",
    "YouTube Partner Program 'inauthentic content' rules (formerly 'repetitious content') exclude "
    "mass-produced, near-identical videos from monetisation. Every story must be different; do not upload "
    "batches of near-duplicates and keep editing/curating by hand.",
    "Background music (assets/music/background.*) must be licensed for YouTube use - the program cannot "
    "verify this; confirm it in the app (Voice & Music) once you hold the rights.",
]


def _title_case(s):
    small = {"a", "an", "the", "of", "in", "on", "at", "to", "and", "but", "or", "for", "with", "my"}
    words = s.split()
    return " ".join(w if (i and w.lower() in small) else w[:1].upper() + w[1:] for i, w in enumerate(words))


def build(story: dict) -> dict:
    beats = story["beats"]
    hook = beats[0]["text"]
    second = beats[1]["text"] if len(beats) > 1 else ""
    title = story.get("title") or hook
    title = _title_case(title.rstrip("."))
    if len(title) > 70:
        title = title[:67].rsplit(" ", 1)[0] + "..."
    emoji = "😳" if story.get("theme") not in ("betrayal", "survival") else "😨"
    full_title = f"{title} {emoji}"
    world = story.get("format") == "world"
    place = "In this world" if world else "In this town"
    rule = re.sub(r"^In this (town|world), ", "", hook).rstrip(".")
    desc = (f"{place}, {rule[0].lower() + rule[1:]}. {second}\n"
            f"Watch until the end - the twist changes everything.\n\n"
            f"An original animated Roblox-style story. Narration: AI voice (Kokoro TTS).")
    tags = ["#shorts", "#roblox", "#robloxstory", "#inthisworld" if world else "#inthistown", "#storytime",
            "#animation"]
    tags += THEME_TAGS.get(story.get("theme", ""), [])
    sc = story.get("score", {})

    def grade(v):
        return "excellent" if v >= 90 else "good" if v >= 78 else "ok" if v >= 65 else "weak"
    assess = {
        "hook": f"{sc.get('hook', 0):.0f}/100 ({grade(sc.get('hook', 0))}) - first line: \"{hook}\"",
        "story_quality": f"{sc.get('total', 0):.0f}/100 ({grade(sc.get('total', 0))}) - structure "
                         f"{sc.get('structure', 0):.0f}, tension {sc.get('tension', 0):.0f}, clarity {sc.get('clarity', 0):.0f}",
        "originality": f"{sc.get('originality', 0):.0f}/100 ({grade(sc.get('originality', 0))}) - max overlap with "
                       f"earlier stories {sc.get('max_similarity', 0) * 100:.0f}%",
    }
    return {"title": full_title, "description": desc + "\n\n" + " ".join(tags), "hashtags": tags,
            "assessment": assess, "policy_notes": POLICY_NOTES, "publish": "manual only"}
