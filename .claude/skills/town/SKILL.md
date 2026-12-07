---
name: town
description: Produce one complete "In This Town" YouTube Short (1080x1920, 60 FPS, max 40 s) with the TownVexis generator in this project - trend research, at least 10 ideas, scoring on 12 criteria, top-3 development, story QA, render, review and fixes. Use for "/town" (the generator picks the best idea) and "/town <own video idea>" (develop that idea). Never uploads anything.
---

# /town - full production of one In-This-Town Short

Arguments: optional free text = the user's own video idea (e.g. `/town everyone's height is their bank balance`).
Project root: the folder that contains `inthistown/` and `config/`. Python: `.venv/bin/python`
(Windows: `.venv\Scripts\python.exe`). All commands below run from the project root.

Binding rules (from CLAUDE.md / QUALITY_STANDARD.md):
* never invent research results, view counts or test results; report only what was really run or read;
* do not publish or upload anything; do not touch other projects (CurioVexis included);
* no paid APIs; English narration, German answers to the user;
* the finished video is at most 40 s (ideal 30-38 s), MP4 1080x1920 at 60 FPS.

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
   rules also go into `PUBLISHED` in `inthistown/story/ideas.py` so they are never copied.

## 2. Ideas (at least 10)
1. `.venv/bin/python -m inthistown ideas` (with `--idea "<user idea>"` if one was given) prints every
   idea card, its 12-criteria score, the rejected ones with the reason, the top 3 and the
   11-question preflight. Already produced stories are rejected automatically (`data/inthistown.db`).
2. Write at least 3 NEW idea cards of your own (more if fewer than 10 unused ideas remain), from the
   trend keywords and the patterns in `docs/RESEARCH.md` section C. Categories to mix: absurd comedy,
   superpowers, gaming, money, social rules, transformations, glitches, mystery, action, survival,
   creative loopholes, emotional, internet trends, memes. Not again: mayor, thief/robbery, conspiracy
   as the core idea.
   A rule is good when it is **visible** (body change, number, label, teleport) and **countable**,
   and when the hero can **use it** for a loophole. Add them to `IDEA_CARDS` in
   `inthistown/story/ideas.py` (with editorial ratings in `_PITCH`; be honest: unrated = 5).
   Only engine mechanics from `ideas.SUPPORTED` can be shown.
3. Re-run `ideas`. Boring ideas (creativity / absurdity / hook / surprise < 6, or total < 6.5) are
   rejected - do not pick a boring idea because it is easier to animate.
4. With a user idea: the user's idea wins over the editorial gates, but it still must pass the
   critic and the preflight (step 3). If it matches no card, develop it yourself (step 3).

## 3. Develop the top 3 and choose
For each of the 3 best ideas WITHOUT a developed story (`dev` column = `idea`), write a full story
`data/stories/<id>.json`. Template: `.venv/bin/python -m inthistown export-story sneeze_teleport`
(fields: id, theme, categories, title, logline, goal, rule, cast, pitch, hooks[2], beats; each beat:
text, phase, loc, cast, act, shot, hl, sfx/ui/fx, why, link, stakes, adv, plant/pay, opt).

Required structure (7 steps, 10-13 sentences, about 80-100 words):
1. hook = the rule, first sentence ("In this town, ..."), something visible happens in second 1;
2. 1-2 roll-call/rule examples (the rule shown, getting sillier);
3. the hero + a concrete goal and a problem with stakes;
4. escalation: first attempt fails BECAUSE of the rule;
5. the hero acts - a creative use of the rule (no luck, no rescue from outside);
6. twist: a planted detail pays off (plant -> pay);
7. ending flips the start or gives a funny consequence; no moral, no "we all learned".
Every beat: one visible action in `act` (morphs grow/shrink/bighead/float/land/normal, teleport,
chase, grab, shove, give, pick_up, hug, collapse, ...), causal `why` + `link`. Text rules: max 16
words per sentence, no word longer than 11 letters, max 2 commas. Locations: `inthistown/world/locations.py`
(LOCATIONS; `bank`/`bank_vault` -> `vault`).

Check each file: `.venv/bin/python -m inthistown check-story data/stories/<id>.json`
(critic 12 criteria + per-beat questions + 11-question preflight). Fix every failure and check again.
A story that cannot pass after 3 rounds is replaced by the next idea. Then
`.venv/bin/python -m inthistown ideas` must choose the intended story (it ranks by idea score +
critic score). Critically improve the chosen script once more: Is the hook funny on its own? Does
every sentence change something on screen? Is the ending a surprise?

## 4. Produce
`.venv/bin/python -m inthistown produce --idea "<keywords of the chosen story>"` (runs in the
background: start it with run_in_background; rendering takes ~1 h on CPU).
As soon as `output/<ID>/shots_preview.jpg` exists (about 2 min), LOOK at it: right location for every
sentence, no empty shot, nobody cut off, the action of the sentence visible. If wrong: stop the
process, fix the cause centrally (story JSON, planner, location), delete `shots_preview.jpg`, and
continue with `.venv/bin/python -m inthistown resume <ID>`.

## 5. Review the real video (never skip, never invent results)
1. `output/<ID>/qa.json`: every check; length <= 40 s; LUFS ~ -14; true peak <= -1 dBTP; music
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
Chosen idea + why (scores), rejected ideas, research sources actually read, QA numbers measured,
what was fixed, what still is a limitation (KNOWN_ISSUES.md). Update `DEVELOPMENT_STATUS.md`
and `CHANGELOG.md` when code changed. Commit locally if the project is a git repository.
