# Changelog



## 2026-12-09 - Rendering bugfix: black pixel artifacts
* Cause: EEVEE soft shadows are stochastic per sample (area-light shadow tracing, sun angle, shadow filter
  jitter, half-res shadow maps); with 1 sample on the CPU machine they became dot fields (up to 11,476
  single-pixel specks/MP). Fix in the renderer: `[render] shadow_mode = "auto"` -> deterministic shadows
  below 8 samples (`render/blender_scene.py deterministic_shadows`). After: max 166, median 3.
* New QA check "no black-pixel artifacts (speckle per MP)" for every /town and /world video, test
  `tests/test_speckle.py`, documentation `docs/RENDER_ARTIFACTS.md`.

## 2026-12-08 - Battle Pass V2 "Rapid-Fire" (voice & pacing rework)
* New standard voice (VOICE_PROFILE.md, `[tts.rapid]`): Kokoro K1 timbre (michael+puck) + K2 delivery
  (225 WPM by model speed, stress markup from the story's `"stress"` list), one take, pause tightening,
  forced alignment (`tts/align.py`). Qwen3-TTS (Aiden) path with per-sentence mode and polish filters kept.
* Subtitles: one word per spoken word (`max_words = 1`, size 108), no overlap even for very short words.
* Director script `battle_pass.py` re-timed to the V2 script (all scenes/UI/SFX word-synced).
* Result: `output/in_this_town_battle_pass_v2_rapid_fire.mp4` 28.93 s, QA passed (0 fails), WER 0.00,
  longest pause 0.16 s (v1: 0.43 s, 15 pauses / 5.4 s), Lamborghini on screen at 16.6 s.

## V5 – Battle-Pass-Video & visuelles Qualitäts-Update (2026-12-08)
* **Director V5** (`inthistown/direct/`): handgeführte Regie mit Wortsynchronisation, 25 Figurenkanälen,
  Weltzustand (Objekte erscheinen/verschwinden, Rasen wird gemäht, Räder drehen), Kameratypen
  static/dolly/zoom/orbit/track, projizierte UI, Partikel, Lichtstimmungen. Doku: `docs/DIRECTOR_V5.md`.
* **Game-UI** (`inthistown/ui_game.py`): 15 Widgets (Level-Badges, Lock-Tags, XP-Leiste, Level-Up,
  Battle-Pass-Panel, Kauf, Quests, Toast, Belohnung, Countdown, Season, Reset, Benachrichtigung);
  Untertitel weichen der UI aus.
* **Dichte Stadt** (`inthistown/world/citygen.py`, verbindlich, STYLE_GUIDE „Dichte Stadt“): beidseitige
  Straßenbebauung, Füllblöcke, Skyline, `keep_clear`/`low_zone`; auch alle älteren Außenorte nutzen sie.
  Tests `tests/test_city.py`.
* **Renderer:** statisches Batching pro Material und 120-Stud-Kachel (dichte Stadt ~5–7 s statt 1–4 min
  pro Vorschaubild).
* **Modelle/Sets V5:** Haus, Schule, Villa, Krankenhaus, Supercar, Rasenmäher, Krippe (Front abgesenkt),
  Werbetafeln, Hochhäuser mit LOD.
* **SFX:** 34 neue, selbst synthetisierte Klänge (UI, XP, Level-Up, Motor, Countdown, Glitch, Ambiente).
* `tools/director_preview.py` für Testbilder, Kontaktbögen und Animationsclips.
* Gerichtete Geschichten (`"direction"`) laufen nur über `produce --story` und stehen nicht in der
  Planner-Bibliothek.

## V4 – Story-Engine „Absurd World & Viral Comedy“ (2026-12-07)
### Story-Logik (einziger Schwerpunkt)
* Neues Paradigma: Weltregel → absurder Alltag → überraschende Konsequenzen → kreative Handlung →
  Eskalation → Pointe. Dokumentiert in `docs/STORY_ENGINE_V4.md`, verbindlich im Skill `/town`,
  in `CLAUDE.md`, `PROJECT_SPEC.md`, `QUALITY_STANDARD.md`.
* `story/ideas.py`: `PATTERNS` (A–G), `V4_WEIGHTS` (Originalität 20 %, Absurdität 15 %, Humor 20 %,
  Weltaufbau 15 %, Visuelle Gags 10 %, Hook 10 %, Ende 10 %), `generic_hits` (Anti-Generic-Filter
  inkl. verbotener Enden), `swap_share` (Austauschbarkeitstest), Weltsimulation (`world` ≥ 10),
  Musterwechsel, `v4_story_ok`; Ranking und Endauswahl nach V4-Score. Eine vom Nutzer vorgegebene
  Regel überstimmt nie Anti-Generic-Filter oder Austauschbarkeitstest.
* 2 neue Prüffragen (jetzt 13): Weltregel prägt die Gesellschaft, genug visuelle Gags.
* `check-story` prüft die V4-Gates zuerst; `ideas` zeigt V4-Score und Muster.
* `generator.py`: Rückfall auf alte Geschichten nur noch mit V4-tauglichen Geschichten.
* 13 neue V4-Ideenkarten, erste V4-Geschichte `data/stories/door_loading.json`.
* Recherche `docs/RESEARCH_V4.md`, 20 Konzepte `docs/story_concepts_v4.md`,
  Entwicklungsprotokoll `docs/story_dev/door_loading.md`.
* `SUPPORTED` um `land` ergänzt (war in der Engine schon vorhanden).
### Unverändert
Grafik, Figuren, Gesichter, Musik-Loop, Stimme, Untertitel, Kamera, Rendering, Exportformat.

## V3 – Qualitätsupdate (2026-12-07)
### Gesichter
* **Ursache der Linie im Gesicht** gefunden und zentral behoben (`render/blender_scene.py::head_bm`):
  Der frühere „Naht-Fix“ quetschte die gesamte Gesichtstextur in das Polygon neben der Gesichtsmitte.
  Jetzt wird u pro Fläche aus einem durchgehenden Winkel berechnet; die Naht liegt am Hinterkopf.
* Atlas-Zellen mit Rand (`CELL_INSET`), damit keine Nachbarzelle durchblutet.
* Brillen/Sonnenbrillen sitzen auf den gemalten Augen (±24°, Höhe aus Kopfmaß).
* Neues Werkzeug `tools/face_check.py`: Nahaufnahmen aller Figuren aus 5 Winkeln × 3 Ausdrücken.
* Tests: `tests/test_faces.py` (schlägt mit altem Code fehl).

### Musik
* `audio/music_loop.py`: nahtloser Loop nur aus dem instrumentalen Anfang (0–10 s, mit
  Gesangserkennung), Beat-Raster, Kandidatenwahl, 40-ms-Überblendung, Nahttest mit 4 Wiederholungen;
  zentral in `assets/music/` gespeichert und automatisch für jedes Video genutzt.

### Recherche
* `docs/RESEARCH.md`: 34 veröffentlichte Geschichten mit Quellen, 13 Muster.

### Engine
* Körper-Morphs `grow`, `shrink`, `bighead`, `float`, `land`, `normal` (Animationskanäle 19–21),
  `teleport(mark|away)` mit Puff-Effekten und SFX; Verfolger überholen Fliehende nicht mehr.
* `teleport(away)`: sichtbares Ausholen (Niesen) und Verschwinden kurz vor dem Schnitt – keine leere
  Einstellung mehr.
* Neues Widget „meter“; neue SFX grow/shrink/teleport.
* Neuer Ort **`vault`** (Banktresor: runde Tresortür, Gold, Geldregale); `bank` → `vault`.
* Rhythmusprüfung: großes Highlight ≤ 6 s und Ereignis in der ersten Sekunde (Planner + QA).
* **Verfolgungen füllen den Satz** (Fehler aus dem echten Testvideo: bei „I chased him around the
  gold“ standen beide 1,1 s still, der Räuber verdeckte eine Nahaufnahme): Flucht über mehrere
  Etappen um Hindernisse herum, auf die verfügbare Zeit gekürzt (kein Übersprint); der Verfolger
  läuft die Route nach oder schneidet den Weg ab, mit kurzer Reaktionszeit, ohne den Fliehenden zu
  kreuzen; keine Verfolgung über das Satzende hinaus.
* Schrittfrequenz und Gangart aus der echten Geschwindigkeit (keine rutschenden Füße).
* Zwei Figuren, die gleichzeitig gehen, laufen nicht mehr durcheinander (der zweite wartet kurz).
* Nahaufnahmen: niemand darf näher an der Kamera stehen als die gezeigte Figur.
* Render-Worker beenden sich selbst, wenn die Pipeline stirbt; alte Worker derselben Produktion werden
  beim nächsten Lauf beendet (vorher schrieben verwaiste Worker Bilder einer veralteten Szene).

### Geschichten und Ideen
* `story/stories_v3.py`: 6 absurde Geschichten (Suchverlauf über dem Kopf, Geld = Größe,
  Niesen = Teleport, Peinlichkeit = Schrumpfen, Auslachen = Geld, Lügen = Schweben).
* `story/ideas.py`: Ideenpipeline – 26 Ideenkarten, 12 Kriterien (gemessen/redaktionell getrennt),
  Ausschluss langweiliger/kopierter/produzierter Ideen, Top 3 entwickeln, 11 Prüffragen, Auswahl.
* `data/stories/*.json`: zusätzliche Geschichten ohne Codeänderung.
* CLI: `ideas`, `export-story`, `check-story`; Skill `/town [idee]`.

### Dokumentation
* Neu: CLAUDE.md, PROJECT_SPEC.md, STYLE_GUIDE.md, QUALITY_STANDARD.md, DEVELOPMENT_STATUS.md,
  KNOWN_ISSUES.md, CHANGELOG.md.

## V2 – Grundlegende Überarbeitung
Kausale Geschichten mit Story-QA, neue Stimme, Nutzer-Musik mit gemessenem Mix, synchrone SFX,
Action-Animation, Schnittrhythmus, Vorschaubogen. Details: `docs/REVISION.md`.

## V1
Erste Version: Story-Kits, Kokoro-TTS, Blender-Render, Mix, Untertitel, QA, Web-App.
