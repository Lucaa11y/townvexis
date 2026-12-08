# Battle Pass – "In this town, everything has a Battle Pass." (V5, 2026-12-08)

The story was given by the user (binding script, `user_script: true`). Production is hand-directed by
`inthistown/direct/scripts/battle_pass.py` (see `docs/DIRECTOR_V5.md`).

## Script (binding, unchanged)
In this town, everything has a Battle Pass. You need level five to unlock breakfast and level ten to use
the bathroom. At school, kids complete daily quests instead of homework. But this boy bought the Premium
Battle Pass and unlocked rich parents. He started grinding XP by mowing thousands of lawns. At level
fifty, he unlocked a Lamborghini. At level one hundred, he received a golden mansion. He thought he had
finally completed life. But the next morning, a new season started, and his level reset to one. He woke
up as a baby with a notification above his head: Complete the tutorial.

## Scene plan (times from the plan, 33.6 s, 22 shots)
| # | Time (s) | Scene | Image / action | UI | SFX |
|---|---|---|---|---|---|
| 1 | 0.00–2.35 | Hook | Swoop over the dense town down to the plaza; passers-by with level badges, the hero walks over the crossing | XP bar LV 3, badges LV 12/21/37/64/88 | whoosh, XP pops, city + birds |
| 2 | 2.35–4.73 | Breakfast | Kitchen: the boy reaches for the fridge handle (hand on the handle), padlock zap | lock tag "LV 5 REQUIRED" | access denied, lock rattle |
| 3 | 4.73–6.82 | Bathroom | Handle of the WC door, lock, potty dance | "LV 10 REQUIRED" | door handle, error buzz, boing |
| 4 | 6.82–9.73 | School | Classroom, quest board instead of homework, kids tick quests off | quest board, +XP | quest complete |
| 5 | 9.73–12.90 | Premium | Purchase on the phone; parents transform (light band, gold outfit, hats, sunglasses), coin rain | purchase widget, "RICH PARENTS" | purchase, premium unlock, coins |
| 6 | 12.90–16.48 | Grinding | Mowing in real time (lawn is cut along the deck), then time-lapse day→evening, LV 4→49 | +25/+400/+900 XP, counter | mower loop, XP pops |
| 7 | 16.48–18.96 | LV 50 | Level-up, supercar drops, orbit, he gets in, wheels turn | LEVEL UP, LEVEL 50 REWARD | level up, impact, engine |
| 8 | 18.96–21.68 | LV 100 | Drive to the empty lot (sign LV 100), mansion rises, pull-back | LV counter to 100 | reward reveal, legendary |
| 9 | 21.68–24.00 | Life completed | Lounger at the pool, pass full | Battle Pass panel, "LIFE COMPLETED" | ui open, quest complete |
| 10 | 24.00–28.28 | Season 2 | Countdown, SEASON 2 glitch, LV 100→1, mansion and car dissolve, he falls onto the empty lot | countdown, season, level reset, "LV 1" | countdown, glitch, reset impact |
| 11 | 28.28–33.58 | Tutorial | Hospital, baby in the crib wakes up, notification above the head, crying | "LEVEL 1 / NEW QUEST / COMPLETE THE TUTORIAL" | notify, ui pop, sad trombone |

## YouTube
**Title:** In This Town, Everything Has A Battle Pass 🎮 #shorts

**Description:**
In this town, you need level 5 to eat breakfast… and level 10 to use the bathroom. 😳
One boy bought the Premium Battle Pass – and then the new season started. 💀
Would you buy the Premium Pass? 👇

#shorts #roblox #inthistown #battlepass #gaming #robloxanimation #funny #animation #levelup #story

**Hashtags:** #shorts #roblox #inthistown #battlepass #gaming #robloxanimation #funny #animation
#levelup #story

Note: the narration says "Lamborghini" (user script); the car in the image is our own generic
supercar model without a brand logo.

## V2 Rapid-Fire (2026-12-08)
Script = user's V2 script (105 words, `data/stories/battle_pass_v2.json`, with `"stress"` list). Voice K1+K2
(VOICE_PROFILE.md), one-word subtitles. 28.93 s, QA passed. Timeline: Lamborghini 16.62 s, mansion 18.42 s,
baby 25.74 s. Voice rounds: Qwen Q4 (reverb, wrong stress) -> Q4 dry/stress list (sounds AI) ->
per-sentence + filters -> K1 timbre + K2 delivery (chosen).
