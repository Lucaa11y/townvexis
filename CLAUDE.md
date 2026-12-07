# TownVexis – "In This Town" Shorts generator (notes for Claude)

Local, free pipeline: story → Kokoro TTS → 3D (Blender bpy, EEVEE) → mix → subtitles → QA → MP4
(1080×1920, 60 FPS, ≤ 40 s). German UI and German answers to the user; English narration.

## Binding rules (from the user)
* Deliver working code, no concept-only answers, no non-functional placeholders.
* **Never simulate or claim test/QA results that were not actually run.** Never invent research
  results or view counts.
* Do not change other projects (the separate **CurioVexis** project is off-limits).
* **No automatic publishing/upload.** No paid APIs. No website and no extra dashboard.
* Do not create or send a ZIP unless the user asks.
* Document remaining limitations honestly (KNOWN_ISSUES.md).

## Story-Engine V4 (binding for every story, since 2026-12-07)
Rule -> absurd everyday life -> surprising consequences -> creative action -> ever crazier escalation ->
exceptional punchline. Never: rule -> ordinary problem -> villain -> chase -> arrest. World simulation
(>= 10 everyday consequences) before the script, 7 narrative patterns (A-G, vary them), anti-generic
filter, exchangeability test, V4 score (originality 20, absurdity 15, humour 20, worldbuilding 15,
visual gags 10, hook 10, ending 10). Details: `docs/STORY_ENGINE_V4.md`; enforced in
`story/ideas.py` (`generic_hits`, `swap_share`, `v4_story_ok`, `V4_WEIGHTS`) and `check-story`.
Graphics, characters, music, voice, subtitles, camera, rendering and export stay unchanged unless a
new story really needs something.

## Commands (from the project root, venv python)
```bash
.venv/bin/python -m inthistown produce [--idea "..."]   # full production (story → final.mp4)
.venv/bin/python -m inthistown ideas [--idea "..."]     # idea pipeline only: 12 criteria, rejections, top 3
.venv/bin/python -m inthistown check-story data/stories/<id>.json
.venv/bin/python -m inthistown export-story <id>        # JSON template of a developed story
.venv/bin/python -m inthistown resume <ID> | regen <ID> <shots> | list | story | web
.venv/bin/python tools/face_check.py output/<ID>        # character close-ups, 5 angles x 3 expressions
.venv/bin/python -m pytest -q tests                     # ~40 s
```
`/town [idee]` (skill in `.claude/skills/town/SKILL.md`) runs research → ideas → top 3 → story QA →
production → review.

## Where things are
| Area | Files |
|---|---|
| Ideas (V4) | `inthistown/story/ideas.py` (IDEA_CARDS with patterns, 12 criteria + V4 score, anti-generic filter, exchangeability test, top 3, 13-question preflight) |
| Stories | `story/stories.py` (V2), `story/stories_v3.py` (absurd V3), `data/stories/*.json` (added by /town) |
| Story QA | `story/critic.py` (12 criteria + 6 questions per beat), `story/generator.py` |
| Research | `docs/RESEARCH.md` (34 published stories), `docs/RESEARCH_V4.md` (44 premises, V4 principles), `docs/story_concepts_v4.md` (20 concepts), `docs/story_dev/` (per story), `data/trends.json` |
| Planner | `plan/planner.py` (blocking, actions incl. grow/shrink/bighead/float/teleport, camera, rhythm), `plan/anim.py` (22 channels: 19 body scale, 20 head scale, 21 hover) |
| Render | `render/blender_scene.py` (heads/faces `head_bm`, `CELL_INSET`, glasses), `world/locations.py` (19 locations incl. `vault`), `world/props.py` |
| Audio | `audio/music_loop.py` (instrumental loop from 0–10 s), `audio/mixer.py`, `audio/synth.py` (SFX) |
| QA | `qa.py`, `qa_asr.py`; per production `output/<ID>/qa.json`, `contact_sheet.jpg`, `shots_preview.jpg` |

## Working habits that proved necessary
* Look at `shots_preview.jpg` (~2 min after start) before letting a 1-hour render run; fix causes
  centrally (planner, location, story), not by hand in one video.
* Code-hash cache keys: changing `plan/*`, `render/blender_scene.py`, audio or compositor code
  re-runs the affected step automatically on `resume`.
* Render workers stop themselves when their pipeline dies (ITT_PARENT_PID); stale workers listed in
  `render.pids` are killed on the next run.
* The music file can't be listened to by Claude: loop quality is verified by measurement only.
