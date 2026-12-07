# Revision 2: fundamental quality revision

The user's verdict on the first video was: story boring and incoherent, voice shrill and
artificial, wrong music, static picture. This document records **what was wrong**, **which systems
were changed permanently** and **which tests were actually run**, with measured values. Every change
lives in the generator, not in a one-off fix for the test video.

## 1. Problems found (diagnosis)

| Area | Problem | Cause (measured / found in code) |
|---|---|---|
| Story | interchangeable, incoherent events | Kits = hook + one random "branch", **no causal check**: nothing ensured that a beat follows from the previous one, that the twist was set up, or that characters have a purpose. The scorer only counted keywords. |
| Story | little action | Kit beats were mostly talk/react; no chases, grabs, escapes, no action phase in the structure. |
| Voice | shrill, artificial | (a) chosen voice `am_fenrir` has the highest median pitch of the male voices (147–149 Hz); (b) raw Kokoro output **clipped** (peaks > 1.0), plus (c) a `tanh` saturator in the old mixer added harmonics in the 2.5–5 kHz range. **Speed was not the cause**: Kokoro's speed control scales phoneme durations inside the model; measured pitch change between speed 1.0 and 1.15 is -0.22 … +0.23 semitones (measurement noise). |
| Music | not the wanted track | A generated placeholder loop was used because no file was supplied. |
| Mix | music level not controlled | Fixed dB offsets, no measurement of the actual voice/music difference, saturation instead of limiting. |
| SFX | few, generic, not tied to the action | ~15 synthetic effects, set per beat, not linked to steps, hits or cuts. |
| Picture | static | Shots up to 3.4 s, no reaction shots, no zoom/shake layer, characters mostly standing and gesturing. |

## 2. Systems revised

### Story (new: `story/stories.py`, `story/critic.py`; changed: `generator.py`, `llm.py`, `director.py`)
* **7 new authored stories** (`stories.py`), each a full arc *hook → rule → conflict → action →
  twist → ending*, written for 31–37 s. Each beat carries its answers to the QA questions:
  `why` (cause), `link` (connection to the previous beat), `stakes` (why it matters to the hero),
  `adv` (how it advances the story), plus `plant`/`pay` for set-ups and pay-offs.
  The user's example (countdown, hospital, "future son") was used only as an orientation and is
  **not** one of the stories.
* **Multi-stage story QA** (`critic.py`):
  1. **drafts**: every unused story in every variant (2 hook versions × with/without optional beats),
     and up to 3 LLM drafts when a local Ollama runs;
  2. **critique**: 12 criteria (originality, clarity, logic, character development, motivation,
     tension, action, emotion, hook, twist, visual feasibility, ending), each with a minimum, plus the 6
     questions for **every beat** (why / link / matters / advances / clear / animatable);
  3. **select**: drafts that pass go first, then the highest weighted total;
  4. **revise**: automatic fixes (drop optional beats until it fits, restage beats the engine cannot
     animate); LLM stories get one rewrite round with the critic's findings as the prompt;
  5. **re-check**: the final report is stored with the story, shown in the web UI and repeated in the
     video QA.
  The checks catch, for example: a payoff without a set-up, a set-up that is never used, characters
  without a purpose, a location jump without a cause, unknown actions, no hero decision, no time
  pressure, a hook longer than 3.5 s, and missing phases or phases outside the time windows.
* **Narration length model**: fitted on 180 real syntheses of the production voice (letters, words,
  sentences, commas): mean error **0.12 s per beat**. The critic therefore knows the length before the
  TTS runs.
* The old kits stay in the code but are only used with `story.legacy_kits = true`: they have no
  causal annotations and would fail the critic.

### Animation and camera (`plan/anim.py`, `plan/planner.py`, `compositor.py`)
* **New physical actions**, all with reactions from the other character:
  * `chase>x`: x flees, and the escape route always points away from the chaser and never onto
    another person;
  * `grab>x`: run in, lunge; x startles;
  * `shove>x`: x is pushed back and staggers;
  * `pull(mark)>x`: grab and run off together;
  * `reach`, `hide`, `bang` (banging on a door), `collapse`;
  * `freeze`: held pose, no blinking or looking around; poses over several beats are merged.
* **Fixed along the way:**
  * gestures no longer bend the legs of seated or lying characters;
  * a path out of a seat or bed starts from the nearest free cell (before, characters slid
    through desks).
* **Shot rhythm**:
  * maximum shot length per phase: action 1.35 s, hook 1.8 s, twist 2.0 s, the rest 2.4–2.6 s;
  * cuts land between words;
  * extra shots alternate between the acting character and the reacting one;
  * runners are tracked.
* **Camera layer in the compositor**:
  * punch-in zooms on highlighted words and bass hits;
  * decaying shake on every impact (shove, door, bang, bass hit);
  * if more than 1.4 s passes without a visual change, a small zoom pulse is added on the nearest
    word.
* **Camera checks over the whole shot** (found in the per-shot preview of the test video):
  * visibility is checked on about 10 frames per shot, against props and against the *moving*
    characters (face and chest);
  * the camera may not sit inside a character;
  * a character much nearer than the subject may not fill the foreground (allowed only in
    over-the-shoulder shots);
  * group shots frame only the people near the subject.
  * The planner tries up to 6 variants (angle side, shot type), and then other subjects, and keeps
    the clearest one.
* **Per-shot preview before the render** (`pipeline.step_preview`): one key frame per shot is
  rendered first and saved as `shots_preview.jpg`. Errors are visible after about 2 minutes instead
  of after an hour. The frames are reused in the full render.
* **Cache keys include the code**: plan, mix and composite results are invalidated when
  planner, mixer or compositor code changes. Before, a production resumed after an update could
  silently reuse an outdated plan; this was found because the preview showed the old error again.
* **Measured rhythm** (`plan["dynamics"]`, QA checks): maximum gap between small changes ≤ 1.5 s,
  between notable changes (cut, effect, overlay, impact) ≤ 3 s.
* **Countdowns follow the story clock**: anchored to beats, for example showing exactly 3 when the
  narrator says "three seconds left".

### Voice (`tts/kokoro_engine.py`, `tools/voice_test.py`)
* `tools/voice_test.py` tests **12 voices / blends × 2 speeds = 24 real samples** with these
  measurements:
  * median pitch and pitch variation;
  * harshness (2.5–5 kHz vs 200–2500 Hz) and sibilance;
  * words/s and clipping;
  * ASR word error rate, clean and through a phone-speaker simulation;
  * pitch shift between speed 1.0 and 1.15.
* **Chosen: `am_michael:0.5 + am_puck:0.5` at speed 1.15** (style-vector blend inside the model).
  Measured:
  * 120.6 Hz, which is young and medium (before: 148 Hz);
  * pitch variation 2.9 semitones (lively, not monotone);
  * harshness -15.8 dB;
  * 3.13 words/s;
  * 0 clipped samples;
  * word error rate 0 clean and 0 on the phone simulation;
  * pitch shift caused by speed -0.09 semitones.
* Why not the automatic score's rank 1–3:
  * `am_onyx` is 90 Hz, deep and adult, the opposite of "young, medium";
  * in Kokoro's official voice list (hexgrad/Kokoro-82M, VOICES.md), `am_adam` is graded F+ (target
    quality) and `am_onyx` and `am_liam` are graded D, while `am_michael` and `am_puck` are graded
    C+ with the most training data ("H hours");
  * the blend therefore combines the two best-rated male voices, sits in the target register
    and has a steadier delivery than `am_puck+am_liam` (variation 2.9 vs 3.6 semitones).
  * The listening judgement is mine from the measurements; **I cannot listen myself**. The samples
    are in `output/voice_test/` for a human check.
* Per-sentence levelling without saturation; WAV writing scales instead of clipping.

### Music and mix (`audio/mixer.py`, `audio/synth.py`, `config/default.toml`)
* Exactly one music file for all videos: `assets/music/background.mp3`, the user's TEMPOREX
  "Numbers" track.
  * The placeholder loop and its generator are removed.
  * There is no fallback: without the file, production stops with a clear message.
* The music starts immediately: 0.07 s of leading silence is trimmed. It is cut to the video length,
  with a 10 ms fade-in and a 1.4 s fade-out. Pitch, tempo and melody are untouched.
* **Three separate stems** (voice, music, SFX) are saved with every video.
* **Measured ducking**:
  * short-term loudness of the voice and music stems is measured during speech, and the music gain
    is corrected iteratively (up to 3 rounds) to the 18 dB target, window 15–22 dB;
  * during speech pauses the music sits 9 dB under the voice;
  * SFX step back 4 dB while the narrator talks.
* **Voice chain**: high-pass 90 Hz → de-esser → gentle compressor (2.5:1) → RMS levelling →
  look-ahead limiter. Master: limiter → two-pass loudnorm to -14 LUFS, true peak -1.5 dBTP.
* **SFX v2**: 37 original effects, including:
  * footsteps (run / walk, 4 variants each);
  * door slam and door creak, impact, grab, bass hit, riser, beep, short whoosh, gasp hit;
  * 4 ambience beds.
* **Synchronised by the planner, not per beat:**
  * footsteps are computed from the same gait cycle that moves the legs;
  * a grab, shove, bang or collapse triggers its sound on the frame of contact;
  * a whoosh plays on every action cut;
  * a riser ends exactly on the twist;
  * the countdown ticks, with beeps on the last 3 seconds;
  * a door creak plays on scene entrances through a door;
  * ambience is chosen per location.
* The music rights cannot be verified by software. There is a UI checkbox, and until it is ticked
  the QA marks the music as "manual check". A web search did not identify the track or its licence.

## 3. Tests actually run

| Test | Result |
|---|---|
| `tools/voice_test.py` (24 real syntheses + ASR) | table in `output/voice_test/report.md`; chosen voice: WER 0 / phone WER 0, 0 clipped samples |
| Mix test (real voice + music + SFX through `mixer.mix`) | voice/music 17.4 dB during speech, -14.2 LUFS, true peak -1.5 dBFS, WER 0 clean and on phone |
| Narration length model vs. 180 real syntheses | mean abs. error 0.12 s per beat |
| Critic on all 7 stories × variants (22 drafts) | best variant of every story passes; failing drafts found (too long, hook > 3.5 s, no time pressure) and the stories were tightened |
| Planner dry run of all 7 stories with real TTS timing | 0 issues (collisions, floating, path failures) after the fixes in section 2; 22–25 shots, avg. 1.5 s; max gap small change ≤ 1.4 s, notable ≤ 2.6 s |
| `pytest` (32 tests, incl. new: critic catches a broken story, revision shortens, all stories pass the critic, all stories plan clean, countdown clock, new actions, frame-exact scene switch) | 32 passed (run 2026-12-07 after the last fixes) |
| New full test video | see section 4 |

## 4. New test video

Production `output/20261206-220907-62d9`, a completely new story (`noon_bell`: the noon bell freezes
the town, only the narrator can move, the mayor uses the freeze to rob people, the hero catches him,
and when the freeze ends the mayor shouts "Arrest that boy!"). Everything was produced again: script,
new voice, new mix with the user's track, new animation and new render. No old video got a new
audio track.

### Story QA result
Critic: passed, weighted score 99.0, all 12 criteria above their minimum, 13 beats with all 6
questions answered. Estimated length before TTS: ~35 s; real: 35.05 s.

### Review rounds and fixes (all fixed in the generator, not only in this video)
| Round | Found by | Problem | Permanent fix |
|---|---|---|---|
| Preview 1 | per-shot preview | aura covered the hero during the whole scene | effect limited to its beat |
| Preview 1 | per-shot preview | hook opened on mom instead of the hero | the hook stays on the hero |
| Preview 2 | per-shot preview | resumed production reused an outdated plan | code hash in the plan cache key |
| Preview 2-3 | per-shot preview | camera behind a character / character filling the foreground, characters tiny in group shots | whole-shot visibility, angular foreground test, alternatives, group shots frame nearby people only |
| Full video 1 | contact sheet + single frames | red car roof filled the lower third at 4.2 s; a bench and lamp post in front of the camera at 16.6 s | `foreground_clutter`: props within 3.5 units in the frame count as an error, checked over the whole shot |
| Full video 1 | single frames | "MAYOR" label cut to "OR" at the frame edge | labels slide inward to stay fully in frame |
| Full video 1 | single frames | "THIEF" stamp covered the countdown | stamps/warnings stack below an active countdown |
| Tests after the fixes | `pytest` (dry-run of all 7 stories) | at every location change the characters entered 1-3 frames after the cut; the camera aimed at their old position (quality 0 in `four_oclock`); in `one_dollar` a run from the old scene pulled the hero back for 3 frames | the scene switch is aligned to the frame grid; old movements end with the scene; new regression test |
| Pipeline | code review | a change to the Blender scene code never reached cached frames | render-code hash: frames are invalidated |

After the fixes, the plan was rebuilt; only the changed frames were rendered again (frame-preserving
re-plan), plus the frames with the corrected labels.

### Measured result of the final version
Automatic QA of `final.mp4` (all values measured, run 2026-12-07 12:04):

| Check | Value |
|---|---|
| Length | 35.05 s (limit 40 s) |
| Format | 1080x1920, 60 fps, H.264/AAC |
| Loudness / true peak | -14.1 LUFS / -1.4 dBTP |
| Voice vs. music during speech | 17.5 dB (target 15-22) |
| SFX vs. voice (peak) | -8.4 dB |
| Speech recognition, clean / phone simulation | WER 0.01 / 0.01 |
| Subtitle sync (median) | 0.14 s, 103/103 words |
| Shots | 23, avg 1.52 s, longest 2.48 s |
| Visual rhythm | small change every <= 1.4 s, notable every <= 2.48 s |
| Black frames, freezes, camera in geometry, collisions, floating | 0 |
| Result | **passed**, 0 failures; 1 warning: shot 10 (15.6-16.8 s, tracking run) hero visible in 73 % of the frames, the bench back passes through the foreground |
| Manual checks open | music rights, story entertainment value, acting |

Still visible in the final frames (found by me, not fixed in this render):
* 15.6-16.8 s: the bench back crosses the lower foreground during the tracking run (QA warning above).
* about 25 s: the floating "MAYOR" label sits next to the countdown at the top, and the "THIEF"
  stamp lies over the hero's head; the mayor's back fills the right half of the frame.

### Remaining limitations (honest)
* **I cannot listen.** Voice, music level and SFX are judged by measurements (pitch, loudness, speech
  recognition through a phone simulation), not by ear. A human listening check is still needed.
* **Music rights:** the software cannot check them. The QA shows "manual check" until you tick the box
  in the web UI. If the track is registered in Content ID, YouTube can claim the video.
* **Ollama path untested:** no local LLM was available here. New stories currently come from the 7
  authored stories (each can be used once per hook variant); the LLM path is implemented with the
  same critic, but was not run.
* **Visual quality is "good Roblox-style animation", not hand-animated:** shot #19 (28-30 s) shows the
  hero from behind; the shot at 24.7 s shows the mayor large in the foreground (the hero is holding
  his arm). Both were judged acceptable but not ideal.
* **Story judgement:** the critic is a rule system. Whether a story is really entertaining has to be
  decided by a person watching the video.
* Render time on this CPU-only container: about 1 hour per 35 s video (2 workers, ~33 frames/min).
  A Windows PC with a GPU is much faster.
