# Technical decisions, measurements and known limitations

## Architecture (19 pipeline steps → modules)

| # | Step | Module | Output |
|---|---|---|---|
| 1 | Idea / theme / script input | `web/app.py`, `__main__.py` | params |
| 2 | Story candidates (kits or local LLM) | `story/generator.py`, `story/kits.py`, `story/llm.py` | story dict |
| 3 | Scoring (hook, structure, pacing, clarity, tension, originality) | `story/scorer.py` | `story.score` |
| 4 | Duplicate / paraphrase rejection (SQLite, word-3-gram similarity) | `db.py`, `scorer.similarity` | |
| 5 | Stage directions for free text | `story/director.py` | beats with loc/cast/act/fx |
| 6 | TTS + exact word timestamps | `tts/kokoro_engine.py` | `voice.wav`, `words.json` |
| 7 | Speech-driven beat timing (≤ 40 s, never cut) | `plan/planner.beat_timing` | timing |
| 8 | Cast resolution (recurring + seeded extras) | `world/characters.py` | looks |
| 9 | Locations (18) + navigation grid | `world/locations.py`, `world/props.py`, `plan/nav.py` | |
| 10 | Blocking, A* paths, collision avoidance | `plan/planner.py`, `plan/nav.py` | |
| 11 | Animation (≈35 gestures, locomotion, sit/lie/wake, look-at, blink, lip-sync) | `plan/anim.py` | `anim.npz` |
| 12 | Camera (10 shot types, occlusion + inside-object tests) | `plan/camera.py` | camera track |
| 13 | FX in 3D (labels, auras, portals, holograms, particles, beams) and env changes | planner + `render/blender_scene.FX` | |
| 14 | 3D render (Blender EEVEE, frame-exact, resumable, parallel workers) | `render/blender_scene.py`, `pipeline.render_frames` | `frames/*.jpg` |
| 15 | Audio mix (voice, music ducking, SFX, loudnorm) | `audio/mixer.py`, `audio/synth.py` | `audio_mix.wav` |
| 16 | Subtitles + 2D widgets + screen FX + transitions | `compositor.py` | |
| 17 | Encoding (H.264 High, yuv420p, 30 fps (since 2026-12-10, before 60), AAC 192k, faststart) | `compositor.composite` | `final.mp4` |
| 18 | QA + automatic fixes (shot re-render) | `qa.py`, `qa_asr.py`, `pipeline.auto_fix` | `qa.json` |
| 19 | YouTube metadata + policy notes | `metadata.py` | `metadata.json` |

Every step stores a hash of its inputs in `output/<id>/state.json`; unchanged steps are skipped,
a crashed render resumes at the first missing frame (frames are written atomically).

## Why these tools
* **Blender as a Python module (bpy)** instead of a game engine: deterministic offline rendering,
  pip-installable on Windows, no GUI, scriptable lighting/materials. All layout, animation and camera
  logic is plain Python (numpy) and unit-testable; Blender only draws a `scene.json` + `anim.npz`.
* **EEVEE** (raster) instead of Cycles: 10–50× faster for the flat, plastic Roblox look.
* **Kokoro-82M (Apache-2.0) via ONNX Runtime**: best quality/size of the free local TTS models,
  runs on CPU in real time, and the "timestamped" ONNX export returns per-phoneme durations, so
  word timestamps are *exact* (not guessed or forced-aligned). PyTorch was not needed.
* **faster-whisper base.en** only for QA: transcribes the final narration to measure word error rate
  and subtitle offset.

## Voice selection
Revision 2 replaced the first choice (am_fenrir @ 1.1, judged "too shrill" by the user).
Current: **am_michael:0.5+am_puck:0.5 @ 1.15** (style-vector blend inside Kokoro, no pitch shifting).
Measurements, the 24-sample table and the reasoning: **docs/REVISION.md**.

## Music
Revision 2 (user request): exactly one track for every video - the user-supplied file
`assets/music/background.mp3` ("TEMPOREX - Numbers"). The generated placeholder loop was removed;
there is no fallback (`mixer.MusicMissing`). The user said to use it "provided the rights exist";
the program cannot verify that, so `audio.music_rights_confirmed` (UI checkbox) drives a
human-review QA item. A web search did not identify the track or its licence. See docs/REVISION.md.

## Render performance (measured on the build machine: 4 CPU cores, no GPU, Mesa llvmpipe)
| setting | s/frame |
|---|---|
| scale 0.5, 2 samples | 4.8 |
| scale 0.5, 1 sample | 3.6 |
| scale 0.5, 1 sample, shadow 0.5 | 2.4 |
| scale 0.67, 1 sample, shadow 0.5 | 2.5 |
| scale 1.0, 1 sample, shadow 0.5 | 3.2 |
| scale 0.67, 1 sample, shadow 0.5, **2 parallel workers** | **≈ 2.0 effective** |

Per-frame cost is dominated by scene sync and shadow maps, not pixels. The shipped `default.toml`
uses full quality (scale 1.0, 8 samples) for GPU machines; `config/user.toml` on the build
machine lowers it. Every frame is still rendered at the true configured frame rate (30 fps since 2026-12-10).

## Known limitations (honest list)
* **Story supply:** 28 hand-written story paths are built in. After they are used, new stories need
  a local LLM (Ollama) or user scripts. LLM stories are scored/filtered but are less polished.
* **Director heuristics:** for free text, location/actor/action are inferred with keyword rules; unusual
  sentences can get generic acting (talk/think/surprised). Editing in the UI fixes the text, not the
  blocking.
* **Animation** is procedural (no motion capture): stylised Roblox-like movement, no hand/finger
  animation, no physics; lip-sync is viseme-based on the TTS phonemes.
* **Music** reference not identified (see above).
* **Render speed** on CPU-only PCs is ~1 h per video; a GPU is strongly recommended.
* **Quality judgement:** entertainment value, acting and music licence cannot be verified
  automatically and are always flagged for human review.
* The program never uploads. Publishing is manual by design.
