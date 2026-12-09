---
name: world
description: Produce one complete "In This World" YouTube Short (1080x1920, 60 FPS, 45-55 s, hard max 60 s) with the TownVexis generator - surreal worlds, alternative civilisations, apocalypses, zombies, fictional wars, giant creatures; world dossier, 20+ world concepts, 17 patterns, retention plan, directed film, render, review. Use for "/world" (Claude picks the best world) and "/world <own idea>" (develop that idea). Never uploads anything.
---

# /world - full production of one In-This-World Short

Arguments: optional free text = the user's own idea (e.g. `/world zombies are afraid of humans`).
Project root: the folder with `inthistown/` and `config/`. Python: `.venv/bin/python`
(Windows: `.venv\Scripts\python.exe`). Read `WORLD_STORY_ENGINE.md`, `RETENTION_STRATEGY.md`,
`VOICE_PROFILE.md`, `STYLE_GUIDE.md`, `docs/WORLD_VISUAL_STANDARD.md` and `docs/CAPTION_STANDARD.md` first (they hold the binding rules; this file is the procedure).

Binding rules (CLAUDE.md, QUALITY_STANDARD.md):
* never invent research results, trends, view counts or test results - report only what was really run;
* never upload or publish; no paid APIs; do not touch CurioVexis; no website, no dashboard;
* American English narration (voice K4, never changed - only the micro-pauses), German answers to the user;
* MP4 1080x1920, native 60 FPS, 45-55 s, hard max 60 s; no intro, no outro, no watermark;
* single-word centered captions (one word, X 540 / Y 960); the camera keeps faces out of the centre band;
* no large empty areas, own world identity, battle-pass visual level
  (benchmark `TownVexis/assets/vorlagen/in_this_town_battle_pass_v2_rapid_fire.mp4`).

## Town vs. World (do not mix them up)
* **In This Town** (`/town`): absurd town rules, gaming, memes, everyday comedy, funny escalation.
* **In This World** (`/world`): a complete surreal WORLD with its own internal logic - civilisations,
  apocalypses, zombies, fictional wars, nature catastrophes, giant creatures, planet-wide changes,
  gaming mechanics on a world scale. Bigger, more spectacular, may be darker; still a short Roblox
  STORY with a clear plot and a real ending - never a what-if explainer, never a list of facts.
  Not "a town rule applied to the whole earth".
Both share one production pipeline (characters, sets, camera, UI, SFX, music, TTS, subtitles, QA).

## 1. Research (5-10 min, only with an empty argument or to sharpen a given idea)
2-4 web searches (standard mode): surreal/apocalyptic shorts, gaming trends, memes, popular games of the
month. Read 1-3 pages that really list content. Note what was really found in
`docs/story_dev/<id>.md` (sources!). Write `data/trends.json` only with keywords that really appeared.

## 2. World first (with a user idea: keep the idea, develop it - no new topic selection)
Without an idea:
1. **>= 20 world concepts** (one line each) across W1-W17 (`inthistown/story/world_engine.py`
   `WORLD_PATTERNS`): Surreal Civilization, Apocalyptic Survival, Alternative Reality, Extreme World
   Rules, Zombie Civilization, Fictional War, Infinite Escalation, Civilization vs. Nature / Monsters /
   Time, Gaming World, Dark Comedy, Unexpected Discovery, Absurd Social Evolution, Planetary
   Transformation, Emotional Story, Surreal Mystery. Do not reuse the last production's pattern
   (DEVELOPMENT_STATUS.md, story history) and never copy the masterplan's examples.
2. **Consequences**: >= 5 creative consequences per concept; drop boring / generic / repeated ones.
3. Score every concept 0-10 on the 11 criteria of `WORLD_WEIGHTS` (originality, surreality,
   worldbuilding, hook, visual, tension, humor, surprise, escalation, ending, retention) and let
   `pick_top()` rank them (write the concepts as JSON to `docs/story_dev/<id>_concepts.json`).
   Keep the **top 5 worlds**.
4. **World dossier** for each top world: answer all 10 `WORLD_QUESTIONS` concretely (how the world
   works, people, cities, society, technology, everyday life, dangers, solutions, absurd consequences,
   what happens when the balance changes).
5. **Several plots** per top world; check visual feasibility with the existing sets
   (`world/world_sets.py`, `world/sets_v5.py`) - new assets only where the story needs them.
6. **Top 3** stories; sharpen escalation and ending; pick the best; write the final script.

## 3. Story file + gates
`data/stories/<id>.json` with `"format": "world"`, `pattern` (W1-W17), `world_dossier` (10 keys),
`world` (consequences), `swap_test`, `visual_gags`, `rule_words`, `beats` (text, phase in hook / demo /
consequence / event / twist / escalation / resolution, hl), `retention` (moments with kind, t, at_word,
what), `direction` (script name). Example: `data/stories/night_chase.json`.
Script rules (VOICE_PROFILE.md, section "Scripts"): flowing narration with natural transitions (But
then / That's when / Instead / Until one day / What nobody knew was ...) only where they fit; every
sentence adds new information, an action, a surprise or a consequence; no filler, no long explanation.
Check: `.venv/bin/python -m inthistown check-world data/stories/<id>.json` (dossier, pattern, generic
filter, exchangeability, structure, length, retention plan). Fix and re-check until it passes.

## 4. Retention plan (RETENTION_STRATEGY.md, binding)
V5 structure: 0-3 s hook (spectacular world image + voice from frame 0), 3-12 worldbuilding, 12-18 everyday
life, 18-25 trigger, 25-35 escalation, 35-45 twist, 45-55 new shared world (end <= 60 s).
Rhythm: a visible change every 2-3 s, new information every 4-7 s, a stronger peak every 8-12 s
(rehook gap <= 12 s is a hard gate in `check-world`). Mark peak UI / screen fx with `big=True`.
Per scene answer: why keep watching now? what is new? predictable? can it be cut? visually strong?
new question? answered question? Rework weak parts BEFORE rendering.

## 5. World mechanics + direction script
Write down (in the script docstring and `docs/story_dev/<id>.md`) every direction of motion, the
position of every world phenomenon, the hero's route and the place of each discovery; the final view
must not contradict earlier shots. Then write `inthistown/direct/scripts/<id>.py` (`def direct(D)`,
see `docs/DIRECTOR_V5.md` and `night_chase.py`): word-synced (`D.find`), world state in objects,
moving cities = static set + scrolling terrain + spinning wheels, camera with a visual purpose for every
move (show the object the narrator names; huge wide shots for world scale), sound events planned with
the scene (never added randomly afterwards), UI anchored to objects (not over heads).

## 6. Voice + timing
TTS runs where the Kokoro model is (the user's PC or a session with the model; cloud project threads
cannot download it). Voice = K4 rapid profile from `config/default.toml [tts]`; adaptive micro-pauses (comma 100,
transition 150, sentence 175, new thought 225, reveal <= 300 ms) are applied automatically - check
`words.json["pause_report"]`; `pause_before` on a beat overrides a boundary. Never speed up the audio to fit - shorten the script instead. Before the TTS take exists,
`tools/estimate_words.py` gives planning-only timings for test frames.

## 7. Test frames, animation tests, render
1. `.venv/bin/python tools/estimate_words.py data/stories/<id>.json output/<id>_preview` (or the real TTS),
   then `.venv/bin/python tools/director_preview.py output/<id>_preview --times ...` for every shot and
   LOOK at them (masterplan list: city, density, elevated overview, hero, clothes, interiors, vehicle,
   world phenomena, group shot, object close-up, lighting moods). Then short clips
   `--range a b --every 2 --clip` for every moving element.
2. Fix causes centrally (set / model / director API), re-check.
3. `.venv/bin/python -m inthistown produce --story data/stories/<id>.json --pid <id>_v1`.

## 8. Review the real video (never skip, never invent)
`qa.json` (incl. caption checks, speckle check, emptiness check), `contact_sheet.jpg`, single frames of every shot,
`tools/voice_pauses.py`, face check. Black dots: `tools/speckle_check.py <mp4>`; see docs/RENDER_ARTIFACTS.md.
Checklist: QUALITY_STANDARD.md "World". Fix, re-render changed shots, check again (max 3 rounds,
document what is left in KNOWN_ISSUES.md).

## 9. Output folder
`output/<id>_v1/` + a copy `output/in_this_world_<id>_v1.mp4`; never overwrite older versions.
Write `script.txt`, `title.txt`, `description.txt`, `hashtags.txt`, `thumbnail.jpg`,
`scene_plan.json`, `retention_plan.json`, `quality_report.json`, `production_info.json`
(`tools/world_package.py output/<id>_v1`).

## 10. Report (German)
Chosen world + why, rejected concepts, sources really read, measured QA numbers, what was fixed, what
is still limited. Add the story to the story history in DEVELOPMENT_STATUS.md (format, pattern, ending
type, main set, main character). Update CHANGELOG.md. Commit.

## After upload ("hochgeladen")
When the user says the video is uploaded: commit/push anything still open, then run
`tools/cleanup_after_upload.py output/<ID> --package <package dir> --tests` (dry run, list MB), then
with `--delete`, and report what was freed. Never delete code, stories, the used-stories DB, models,
assets or the uploaded package.
