# Changelog

## V7 – „Your Parents Can Spectate You“ & Ich-Erzählung (2026-12-10)
* **Ich-Erzählung als Standard** für In This Town: `docs/STORY_ENGINE_V4.md` §6, `/town`-Skill; Story-JSON
  `"narration": "first_person"` + `"protagonist"`; Critic prüft Protagonist und I/me/my-Anteil.
* **Spectator-Geister** (`Rig._ghostify`): eigene Materialkopien, Fresnel-Leuchtkante in der Spectator-Farbe,
  BLENDED mit Backface-Culling und ohne Transparenz-Überlappung (keine Alpha-Artefakte), keine Schatten.
  Cast `mom_spec`, `dad_spec`, `grandma_spec`; neue Figuren jake, teacher2, chief, cop2, boss_a/b, bouncer.
* **Neue Bausteine:** `world/models_v7.py` (Laptop mit klappbarem Deckel, Pizzakarton, Club-Eingang mit
  Schiebetür, Sofa, Sessel, Arcade, Billard, Bar, Sitzsäcke, TV-Wand, Notausgang); Sets `bedroom_night`,
  `night_city` (Straßenlaternen), `bunker` (Untergrund-Lounge); Licht pro Welt (`lights_by_world`).
* **UI-Widgets:** `bubble` (Sprechblase mit Sprecher-Chip), `toggle`, `map`, `banner`; Icons eye, pizza, pin,
  cash, grandma; Dialog-Stempel mit optionaler Hintergrundplatte (`fill`).
* **SFX V8:** loop_keyboard, mouse_click, laptop_slam, spectator_join, meme_boom, server_alert, crowd_panic,
  door_buzz, amb_lounge. Betonung: Funktionswörter in Highlights („even“) behalten ihre Betonung.

## V6.1 – Sprache, Untertitel & Story-Update für In This Town (2026-12-09)
Dauerhaft für jede `/town`-Produktion (nichts ist für ein Video fest eingebaut):
* **Länge:** Town 35–45 s, absolut max. 50 s (`[formats.town]`, `config.set_format`); World behält
  seine Grenzen (`[formats.world]`, seit 2026-12-09 max. 60 s auf Lucas Wunsch) und seine Untertitelgruppen. QA prüft je Format.
* **Adaptive Mikropausen** (`tts/pauses.py`, `pause_mode = "adaptive"`): Komma 0,10 s, Komma mit
  Übergang 0,15 s, Satzende 0,17 s, Gedankenwechsel 0,22 s, Pointe ≤ 0,30 s (Beat `"reveal": true`),
  Pausen werden auf den Zielwert gekürzt oder verlängert, Wortzeiten folgen; `speech_wpm` kalibriert
  die Artikulationsrate. K4-Stimme unverändert. Messung in `words.json["pauses"]`, QA-Prüfungen.
* **Single Word Centered Captions** (`docs/CAPTION_STANDARD.md`): ein Wort, Mitte exakt (540, 960),
  Weiß/Gelb mit dicker Kontur, dezenter Pop; QA misst Wortzahl, Mittelpunkt, Timing, UI-Überlappung.
  Regie meldet Shots, in denen das Gesicht des Subjekts unter dem Wort liegt (`caption_cover`);
  Planer-Kameras zielen tiefer, damit Gesichter über dem Wort stehen.
* **Retention Town:** Hook ≤ 3 s, erste Konsequenz ≤ 8 s, großer Moment 15–25 s, neue Frage ≤ 37 s,
  max. 8 s Lücke (`world_engine.retention_targets("town")`, `check-story`); Critic-Zielbereich 33–45 s.
* **Neue Bausteine:** UI-Widgets `points`, `stat_panel`, `dialog`; Set `bedroom` (Gaming-Zimmer, das zum
  Klassenzimmer und zur Babyecke werden kann); `world/models_v6.py` (Dinner normal/5 Sterne, Cloche,
  Pfanne + Steak, Kochmütze, Geschenke, Gaming-Setup, Spieleregal, Bargeld, Bücherstapel, Lernpult,
  Tafel, Wanduhr mit Zeigern, Poster, Bett, Krippe, Hochstuhl); Figuren `dad_v6` (Strenge-Outfit mit
  Brille und Krawatte), `dad_baby`, `kid_g`, `kid_h`; Requisite `bottle`; 9 SFX (Brutzeln, Pfannenwurf,
  Babyweinen, Babykichern, Strenge-Sting, Löschen, Kreide, rasende Uhr, Stempel); Objekte mit
  `start_hidden`; Stadt-Werbetafeln und Klassenzimmer-Tafel per Parameter.
* Regie `upgrade_parents` (9 Szenen) und Story `data/stories/upgrade_parents.json`.

## V6 – In This World + Rapid-Fire Voice Engine V2 (2026-12-08)
* **Neues Format „In This World“:** `story/world_engine.py` (Dossier, 17 Muster, 11 Kriterien,
  Anti-Generic, Retention-Zeitplan), `check-world`, Skill `/world`, Retention-DB nur mit echten Zahlen
  (`retention add|report`), Welt-Sets (`world/world_sets.py`), 13 Welt-SFX, Regie `night_chase`.
* **Voice Engine V2** (Lucas Auftrag „Rapid-Fire“): `tts/rapid.py` (Pausen kürzen mit Crossfade und
  Wortkanten-Schutz, tonhöhenerhaltendes Tempo, Messung), `tts/emphasis.py` (Betonungsplan, misaki-Markup,
  Fließ-Interpunktion), `tools/voice_lab/` (Kokoro, Qwen3-TTS, Chatterbox in eigenen venvs; Varianten +
  Tempoleiter). **Standardstimme K4** (Lucas Wahl): `am_michael+am_puck`, 225 WPM, Profil `rapid`.
  Doku `docs/VOICE_PROFILE.md`.
* Pipeline: Wortzeiten folgen jeder Pausenkürzung; zu lange Sätze werden an Kommas geteilt.
* `tools/world_package.py`: Ausgabeordner (Video vN, Skript, Titel, Beschreibung, Hashtags, Thumbnail,
  Szenen-/Retention-Plan, Qualitätsbericht mit LUFS/True Peak, Produktionsinfo).
* Rendern auf Lucas PC (GTX 1650, EEVEE über Vulkan, ~9 Bilder/min); Cloud-Threads können nicht rendern.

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
