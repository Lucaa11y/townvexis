# TownVexis – "In This Town" / "In This World" Shorts generator (notes for Claude)

Local, free pipeline: story → Kokoro TTS → 3D (Blender, EEVEE) → mix → subtitles → QA → MP4 1080×1920,
30 FPS (native, Luca 2026-12-10). Town 35–45 s (max 50 s), World ideal 25–32 s (max 60 s). German answers, English narration.

## Token efficiency (Luca, permanent since 2026-12-09; every /town, /world and new chat)
* Work directly; no intros, repetition or long explanations; short progress notes.
* Read only relevant files/sections; never re-read unchanged known files; reuse existing modules/assets.
* Edit only affected code sections, never rewrite whole files; no redundant tests, analyses, tool calls.
* Limit terminal output to relevant results and errors (`tail`, `grep`, `-q`).
* Keep decisions/state compact in project files; detailed requirements live in topic docs (below),
  loaded only when needed. Keep this file short.
* On context compaction: short summary of state, open tasks, binding requirements, file paths.
* Final report: compact summary of changes, test results, remaining issues, output files.
* Save tokens by working efficiently, never by dropping features, QA or quality (graphics, story,
  animation, voice, sound stay at full quality).

## Binding rules
* Working code only, no placeholders. **Never claim test/QA results that were not run**; never invent
  research or view counts. Claude cannot hear: Luca judges audio.
* No automatic upload/publishing, no paid APIs, no website/dashboard, no ZIP unless asked.
* Do not touch CurioVexis or the old install `C:\Users\User\Desktop\Content\TownVexis`.
* Document limitations honestly in `KNOWN_ISSUES.md`.
* **Standard voice = parents_spectate_v3 (Luca 2026-12-10, binding for every video):** K4 blend
  `am_michael:0.5+am_puck:0.5`, rapid profile, speech_wpm 240, emphasis on ("I" keeps its stress), real sentence
  ends (`flow_punctuation = false`), adaptive pauses comma 0.10 / transition 0.15 / sentence 0.17 / shift 0.20 /
  reveal 0.22 s. Never change these without Luca's OK (`tests/test_voice_standard.py` guards them).

## Topic docs (load on demand)
| Topic | File |
|---|---|
| Story engine V4 (binding for every story) | `docs/STORY_ENGINE_V4.md`, `story/ideas.py`, `check-story` |
| Voice K4 + adaptive micro-pauses | `docs/VOICE_PROFILE.md`, `tts/pauses.py` |
| Single-word centred captions | `docs/CAPTION_STANDARD.md` |
| Length & retention (Town/World) | `docs/RETENTION_STRATEGY.md`, `config/default.toml [formats.*]` |
| Quality / spec | `QUALITY_STANDARD.md`, `PROJECT_SPEC.md` |
| Workflow, git, review routine, render PC, cleanup rule ("hochgeladen") | `docs/WORKFLOW.md` |
| Skills | `.claude/skills/town/SKILL.md`, `.claude/skills/world/SKILL.md` |
| Director V5 scripts | `inthistown/direct/` (`scripts/<story>.py`), sets `world/sets_v5.py`, UI `ui_game.py` |

## Commands (project root, `.venv/Scripts/python.exe` on the PC)
```bash
python -m inthistown produce --story data/stories/<id>.json --pid <ID>   # full production
python -m inthistown ideas [--idea "..."] | check-story <json> | resume <ID> | regen <ID> <shots>
python tools/director_preview.py "E:/Claude/output/<ID>" --times ...     # absolute path!
python -m pytest -q tests
```
Git: push only to the thread's branch, report the SHA; commit author `Claude <noreply@anthropic.com>`.
