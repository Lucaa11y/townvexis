---
name: town
description: Produce one complete "In This Town" YouTube Short (1080x1920, 30 FPS, 35-45 s, max 50 s) with the TownVexis generator in this project - Story-Engine V4 (trend research, 20+ absurd world rules, world simulation, 7 narrative patterns, anti-generic filter, exchangeability test, V4 scoring), story QA, render, review and fixes. Use for "/town" (the generator picks the best idea) and "/town <own video idea>" (develop that idea). Never uploads anything.
---

# /town - full production of one In-This-Town Short

Arguments: optional free text = the user's own video idea (e.g. `/town everyone's height is their bank balance`).
Project root: the folder that contains `inthistown/` and `config/`. Python: `.venv/bin/python`
(Windows: `.venv\Scripts\python.exe`). All commands below run from the project root.

Binding rules (from CLAUDE.md / QUALITY_STANDARD.md):
* never invent research results, view counts or test results; report only what was really run or read;
* do not publish or upload anything; do not touch other projects (CurioVexis included);
* no paid APIs; English narration, German answers to the user;
* the finished video is 35-45 s (absolute maximum 50 s; shorter is allowed when the story is complete,
  never padding, filler, repetition, slow animations or long pauses), MP4 1080x1920 at native 30 FPS (Luca 2026-12-10; faster render, no frame doubling),
  no intro/outro, the video ends right after the last word;
* voice: K4 stays (`am_michael:0.5+am_puck:0.5`), adaptive micro-pauses (`docs/VOICE_PROFILE.md`):
  comma 0.10 s, comma + transition 0.15 s, sentence end 0.15-0.20 s, big thought change 0.20-0.25 s,
  punchline/reveal <= 0.30 s (mark the beat with `"reveal": true`), no extra pause at scene changes;
* captions: Single Word Centered Captions (`docs/CAPTION_STANDARD.md`): one word at a time, centre of
  the word exactly at (540, 960); frame faces, objects and game UI away from the centre (UI bands
  y < 0.45 and 0.62-0.80), the caption never moves;
* retention (`docs/RETENTION_STRATEGY.md`): hook <= 3 s, first consequence <= 8 s, big surprise
  between 15 and 25 s, no gap > 8 s between retention moments.

## 1. Trend research (5-10 min)
1. Run 2-4 web searches (standard mode), e.g. `"in this town" roblox story tiktok`, `viral shorts trend <month year>`,
   `roblox meme <month year>`. Read 1-3 result pages that actually list posts or trends.
2. Write `data/trends.json`:
   ```json
   {"date": "YYYY-MM-DD", "keywords": ["gaming", "npc", "..."],
    "sources": ["https://..."], "notes": "what was really found; 'no data' when a page was unreadable"}
   ```
   Keywords: 5-15 lowercase topic words that really appeared in the sources (tags of idea cards are matched
   against them; this is the measured "trend" criterion). If nothing could be read, write an empty
   keyword list and say so - never fill it with guesses.
3. Add genuinely new published stories you found to `docs/RESEARCH.md` (section A, with source); new
   rules also go into `PUBLISHED` in `inthistown/story/ideas.py` so they are never copied. Derive
   principles, never copy stories (V4 principles: `docs/RESEARCH_V4.md`).

## 2. Story-Engine V4: world first, then story (binding, see docs/STORY_ENGINE_V4.md)
Paradigm: **rule -> absurd everyday life -> surprising consequences -> creative action -> ever crazier
escalation -> exceptional punchline.** Forbidden: rule -> ordinary problem -> villain -> chase -> resolution.
The rule is not a tool inside a generic plot; the whole society treats the absurd rule as completely
normal, and the story must be funny as plain text (no music, no animation).

Write everything of this step into `docs/story_dev/<story id>.md` (never invent sources or numbers):
1. **Trend check** (from step 1): which real trends/memes/games fit? Use a trend only when it creates a
   real story.
2. **At least 20 world rules** (absurd comedy, gaming mechanics in real life, internet/brainrot, money,
   school, food, phones, AI, superpowers ...). With a user idea: keep the user's RULE and develop at
   least 5 different plots for it instead.
3. **World simulation:** for each promising rule at least 10 everyday consequences across school,
   family, friends, money, work, shopping, sport, gaming, transport, food, sleep, internet, tech,
   rich vs. poor, animals, public places. Drop rules with few creative consequences; keep the **top 5**.
4. **At least 3 plots per top rule** in different patterns: A Absurd World Comedy, B Everybody Except
   Me, C Infinite Escalation, D Smart Loophole, E Brainrot & Meme Comedy, F Deadpan, G Emotional &
   Unexpected. Do not use the pattern of the last production again (DEVELOPMENT_STATUS.md, story history).
5. **Anti-generic filter:** bank robbery, ordinary theft, standard chase, police catches villain, evil
   mayor, secret organisation, evil scientist, conspiracy, saving the world without a twist, random
   monsters, interchangeable villains, revenge -> drop (allowed only if truly exceptional; then set
   `generic_ok` with the reason). Banned endings: villain arrested, hero saves everyone, mayor thanks
   the hero, everyone cheers, it was a dream.
6. **Exchangeability test:** remove the rule mentally. If the plot still works almost the same, it is
   generic -> rewrite. (Measured too: share of sentences that need the rule >= 50 %.)
7. Pick the **top 3**, sharpen humour, escalation and punchline (>= 4 visual gags that work without
   sound: size changes, absurd use of objects, game UI in the real world, the whole town at once, a
   running gag resolved visually). Never pick the first idea automatically.
8. **V4 score** (internal heuristic, no virality guarantee): originality 20 %, absurdity 15 %, humour
   20 %, worldbuilding 15 %, visual gags 10 %, hook 10 %, ending 10 %. Gates (all must pass): logical,
   coherent, rule understandable, creative consequences, no standard plot, no repeat, animatable,
   exchangeability test.

## 3. Build the story file and check it
Write the chosen story as `data/stories/<id>.json`. Template: `.venv/bin/python -m inthistown
export-story door_loading` (fields: id, theme, categories, title, logline, goal, rule, **pattern**
(A-G), **world** (>= 10 everyday consequences), **swap_test** (one sentence), **visual_gags**,
**ending_type**, mechanics, tags, cast, pitch incl. **worldbuilding** and **visual_gags** ratings,
hooks[2], beats; each beat: text, phase, loc, cast, act, shot, hl, sfx/ui/fx, why, link, stakes, adv,
plant/pay, opt). Add a pitch card to `IDEA_CARDS` in `inthistown/story/ideas.py` for the other
top ideas (with `pattern`), so later runs can develop them.

Narration (binding default): **first person** from one concrete protagonist (name, age, quirk, e.g.
"Jake, 19, gamer") using I/me/my, natural American youth slang and memes (bro, lowkey, NPC, aura) in
moderation, personal escalation and a surprising punchline that lands on the narrator; set
`"narration": "first_person"` and `"protagonist"` in the story JSON. Never explicit: embarrassment comes
only from slang, notifications and reactions.
Script style: simple American English, starts with "In this town, ..." (or a fitting variant), short
fast sentences, dry humour, no explanations, no filler, no long dialogue; several absurd consequences
right after the hook; **35-45 s, max 50 s** (shorter is fine when it is punchier; ~2.4 words/s incl.
pauses, so 85-105 words). Give the story a `retention` list (kind, t, at_word, what) and mark punchline
beats with `"reveal": true` (they get the longest pause before them). Technical text limits: max
16 words per sentence, no word longer than 11 letters, max 2 commas. Every beat needs one visible
action in `act` (morphs grow/shrink/bighead/float/land/normal, teleport, jump, run, freeze, dance,
grab, give, pick_up, hug, collapse ...) and/or a UI widget (meter, status, warning, stamp, money,
countdown, rarity). Locations: `inthistown/world/locations.py`.

Check: `.venv/bin/python -m inthistown check-story data/stories/<id>.json` (V4 gates: pattern, world
effects >= 10, anti-generic filter, exchangeability share, V4 score; then critic 12 criteria +
per-beat questions + 13-question preflight). Fix every failure and check again. A story that cannot
pass after 3 rounds is replaced by the next of the top 3. Then `.venv/bin/python -m inthistown ideas`
must choose the intended story (it ranks by V4 score + critic). Critically improve the script once
more: Is the hook funny on its own? Does every sentence change something on screen? Is the ending a
real punchline?

## 4. Produce
`.venv/bin/python -m inthistown produce --idea "<keywords of the chosen story>"` (runs in the
background: start it with run_in_background; rendering takes ~1 h on CPU).
As soon as `output/<ID>/shots_preview.jpg` exists (about 2 min), LOOK at it: right location for every
sentence, no empty shot, nobody cut off, the action of the sentence visible. If wrong: stop the
process, fix the cause centrally (story JSON, planner, location), delete `shots_preview.jpg`, and
continue with `.venv/bin/python -m inthistown resume <ID>`.

### 4b. Hand-directed film (V5, when the story needs exact sync, game UI or world state)
For stories with many exact actions (UI on objects, unlocks, vehicles, transformations, world state that
must stay consistent) write a director script `inthistown/direct/scripts/<id>.py` with `def direct(D)`
and set `"direction": "<id>"` in the story JSON (see `docs/DIRECTOR_V5.md`, example `battle_pass.py`).
Sync every event to word times (`D.find`). Produce with `produce --story data/stories/<id>.json --pid <name>`.
Before the full render, check test frames and short animation clips with
`.venv/bin/python tools/director_preview.py output/<ID> --times ...` / `--range a b --every 4 --clip` and
LOOK at them: face visible, hands on target (`plan_issues.txt`), UI does not cover faces or overlap
other UI, no pole, tree or rooftop in front of the hero, no face under the centred caption
(`plan_issues.txt` lists shots whose subject's face sits under it; move the camera target, never the
caption). Reusable V6 widgets: `points` (HUD counter), `stat_panel` (upgrade screen with bars and a
button), `dialog` (title, timed lines, locked/pressed buttons, stamp); example `upgrade_parents.py`.

### Dense city (binding for every outdoor scene, STYLE_GUIDE.md "Dichte Stadt")
The town must look densely built from every camera: buildings on both sides of every street, sidewalks
and streetlights, a built-up background, no large empty grass areas (`citygen.largest_gap` <= 30
studs), trees, parked cars, fences, pedestrians and traffic. Use `inthistown/world/citygen.py`
(`CityPlan`) for new or changed outdoor locations. Keep action and camera zones free with
`keep_clear`, and use `low_zone` under high camera flights. The first frame of the hook must be busy
(many buildings, people, UI), never a quickly read empty picture.

## 5. Review the real video (never skip, never invent results)
1. `output/<ID>/qa.json`: every check; length 35-45 s (max 50 s); micro-pauses within +-40 ms;
   one caption word at a time, centred within 2 px, frame-exact; LUFS ~ -14; true peak <= -1 dBTP; music
   15-22 dB under the voice; WER; visual rhythm (small change <= 1.5 s, notable <= 3 s, highlight
   <= 6 s, first second).
2. Look at `output/<ID>/contact_sheet.jpg` and extract extra frames where needed
   (`ffmpeg -ss <t> -i final.mp4 -frames:v 1 x.jpg`).
3. Faces: `.venv/bin/python tools/face_check.py output/<ID>` -> `output/<ID>/face_check.jpg`
   (all characters, 5 angles, 3 expressions): no lines, eyes and glasses aligned.
4. Fix wrong shots: `.venv/bin/python -m inthistown regen <ID> <shot numbers>`, or fix the cause and
   `resume`. Check again after the re-render.
5. Copy the final file to `output/in_this_town_<story id>.mp4` and send it to the user.

## 6. Report (German)
Chosen idea + why (V4 scores, pattern), rejected ideas and why (generic / exchangeability), research
sources actually read, QA numbers measured, what was fixed, what still is a limitation
(KNOWN_ISSUES.md). Add the story to the **story history** in `DEVELOPMENT_STATUS.md` (rule, pattern,
ending type, main location, main character) so the next run varies them. Update `CHANGELOG.md` when
code changed. Commit if the project is a git repository.

## After upload ("hochgeladen")
When the user says the video is uploaded: commit/push anything still open, then run
`tools/cleanup_after_upload.py output/<ID> --package <package dir> --tests` (dry run, list MB), then
with `--delete`, and report what was freed. Never delete code, stories, the used-stories DB, models,
assets or the uploaded package.
