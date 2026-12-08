# Voice profile (binding for /town AND /world)

## Standard voice (user decision 2026-12-08, Battle Pass V2)
"Klang von K1, Sprachstil (alle Betonungen usw.) von K2 als fertige Stimme" - "ja wir nehmen die stimme".

| Part | Setting (`config/default.toml [tts.rapid]`, `default = true`) |
|---|---|
| Engine | Kokoro (local, free), `inthistown/tts/rapid_take.py` |
| Timbre (K1) | `voice = "am_michael:0.5+am_puck:0.5"` - young male US voice, slightly synthetic |
| Delivery (K2) | `target_wpm = 225` reached by MODEL speed (no post speed-up), `emphasis = true` (misaki stress markup from `tts/emphasis.py`), one coherent take of the whole script |
| Stress | story JSON `"stress": [...]` = the words/phrases that get stress (user's list wins over the automatic plan) |
| Pauses | `rapid_chain`: only over-long pauses are cut (sentence gap ~0.11 s, phrase gap ~0.07 s, word edges protected); speech from 0.0 s, no pause > 0.2 s |
| Filter | none (`polish = ""`) |
| Alignment | `tts/align.py` (faster-whisper word times matched to the script) -> `words.json` |

Measured on the Battle Pass script: 28.0 s, 225 WPM, longest pause 0.115 s, speech coverage 94 %.

## Script style (K2)
Short clauses joined with commas / "so" / "but" / "until" instead of full stops; few full stops; the
punchline at the end. Number words are spelled out ("level fifty"). The whole narration 25-32 s.

## Subtitles (user 2026-12-08)
One word on screen per spoken word, fast one after another (`[subtitles] max_words = 1`, size 108).

## History (what the user rejected)
* Kokoro v1-v3 (sentence-wise, 0.28 s sentence pauses): too slow / choppy for rapid-fire.
* Qwen3-TTS 1.7B Aiden (Q4): best of round 1, but "hallt ein bisschen, Betonungen falsch"; with a
  dry-studio instruction the timbre changed and still "klingt nach KI"; per-sentence + 0.1 s pause and
  EQ filters (`POLISH` natural/warm) were tried, then K1+K2 was chosen. Qwen stays available
  (`engine = "qwen"`, own venv `.venv-qwen`, `tools/voice_lab/gen_qwen.py`).
* Claude cannot hear: always send the take (MP3) to the user before or while the full render runs.

## Tools
`tools/voice_lab/run.py --variants <json>` (A/B sets), `tools/voice_lab/rapid_sample.py <story> <dir>`
(production chain + filter variants), `tools/voice_pauses.py output/<ID>`.
