# Entwicklungsstand (2026-12-08, V5)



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
* Director V5, Game-UI, dichte Stadt (verbindlich), statisches Batching, 34 neue SFX – Details in
  CHANGELOG.md und `docs/DIRECTOR_V5.md`.
* Produktion `output/battle_pass_v1` (Nutzer-Skript, Muster C + A). Testbilder aller 22 Shots und
  Animationstests (Verwandlung, Mähen/XP, Auto-Unlock, Season-Reset) angesehen und korrigiert.
  Plan, Shots, UI, SFX: `docs/story_dev/battle_pass.md`.
* Fertiges Video: `output/in_this_town_battle_pass_v1.mp4` (33,58 s, 1080×1920, 60 fps, 77 MB; 720p-Kopie
  14 MB). QA (gemessen): bestanden, 0 Fehler; −14,0 LUFS, True Peak −1,4 dBTP, Musik 17,6 dB unter der
  Stimme, ASR-Wortfehler 0,03, 104/104 Untertitelwörter. Warnungen: längster Shot 4,73 s (Baby-Ende),
  „deutliche Änderung“ max. 3,89 s, Highlight max. 6,43 s, Untertitel-Versatz Median 0,15 s.
  Menschliche Prüfung offen: Ton anhören, Musikrechte.
* Gefunden und behoben beim Vollrender: Absturz beim Zusammensetzen (winziges Badge beim Aufpoppen) und
  eine falsche Musikmessung der QA (hat nur in der Schlussausblende gemessen).
* Vollrender in der Cloud: ~13 Bilder/min (2 Worker, CPU) → ~2,5 h für 2015 Bilder.

## V4 – Story-Engine „Absurd World & Viral Comedy“ (2026-12-07)
* Neuer Story-Prozess für jeden `/town`-Aufruf (`docs/STORY_ENGINE_V4.md`, Skill aktualisiert):
  Weltsimulation vor dem Drehbuch, 7 Erzählmuster, Anti-Generic-Filter, Austauschbarkeitstest,
  V4-Bewertung nach Lucas Gewichtung, 13 Prüffragen.
* Im Code erzwungen (`story/ideas.py`, `check-story`, Fallback in `generator.py`): Standardplots
  (Raub, Polizei, Verfolgung, Bürgermeister …) und Geschichten, die ohne ihre Regel funktionieren,
  werden verworfen. Die V3-Niesen-Geschichte (Räuber, Tresor, Polizei) fällt jetzt durch
  (Treffer: robbery, police/arrest, standard chase; nur 17 % der Sätze brauchen die Regel).
  Ebenso fallen die meisten älteren V2/V3-Geschichten durch; neue Geschichten entwickelt `/town`.
* Recherche: `docs/RESEARCH_V4.md` (44 Prämissen aus Zweitquellen; YouTube/TikTok-Transkripte
  waren nicht abrufbar). 20 Storykonzepte mit Bewertung: `docs/story_concepts_v4.md`.
* 13 neue Ideenkarten mit Erzählmuster (`IDEA_CARDS`, V4-Pitches), erste V4-Geschichte
  `data/stories/door_loading.json` („every door has a loading screen“, Muster D Smart Loophole):
  V4-Score 8,75, Weltfolgen 10/10, Austauschbarkeit 86 %, Story-QA 94,4.
* Tests: `tests/test_story_engine_v4.py` (5 neue Tests); `test_ideas.py`/`test_story.py` an V4
  angepasst (alte Standardplots werden absichtlich nicht mehr produziert).
* Grafik, Figuren, Musik, Stimme, Untertitel, Kamera, Rendering, Export: unverändert.

### Story-Historie (für Abwechslung bei Muster, Ende, Ort, Hauptfigur)
| Datum | Story | Regel | Muster | Ende | Hauptort | Hauptfigur |
|---|---|---|---|---|---|---|
| 2026-12-07 | sneeze_teleport (V3) | Niesen teleportiert | – (Standardplot) | Held allein im Tresor | Supermarkt/Tresor | Junge |
| 2026-12-07 | door_loading (V4) | Jede Tür hat einen Ladebildschirm | D Smart Loophole (+C) | Wortspiel/Umkehr („Windows-Update“) | Vorstadt/Haus | Junge, Familie |
| 2026-12-08 | battle_pass (V5, Nutzer-Skript) | Alles hat einen Battle Pass | C Infinite Escalation (+A) | Reset-Umkehr (Season 2 → Tutorial als Baby) | Stadt/Villa/Krankenhaus | Junge |

### Testvideo V4: „Every Door Has A Loading Screen“ (`output/20261207-185802-1d37`)
Referenz: `docs/reference/in_this_town_door_loading_v1.mp4` (39,9 MB), Kontaktbogen, `qa.json` und
Gesichtsprüfung unter `docs/reference/door_loading/`.

| Messung (qa.json, tatsächlich gerendert) | Wert |
|---|---|
| Dauer | 37,87 s (25 Einstellungen, Ø 1,51 s, längste 2,45 s) |
| Format | 1080×1920, 60 FPS, H.264/AAC |
| Lautheit / True Peak | −14,0 LUFS / −1,4 dBTP |
| Musik unter Stimme (Spuren) / SFX unter Stimme | 17,7 dB / −7,5 dB |
| Spracherkennung WER direkt / Handy | 0,029 / 0,029 |
| Untertitel-Versatz (Median) | 0,133 s, 106/106 Wörter |
| Rhythmus klein / deutlich / Highlight | 1,39 / 2,4 / 3,79 s |
| Ereignisse in der ersten Sekunde | 3 |
| Story-Score / Story-QA | 78,6 / 93,3 |
| Automatische Prüfungen | 38 Prüfungen: 35 bestanden, 0 Fehler, 3 „Mensch muss prüfen“ |

**Manuelle Durchsicht (Kontaktbogen, Einzelbilder, Gesichter aus 5 Winkeln):** Die automatische
QA war in allen Durchläufen grün, trotzdem fanden sich Bildfehler. Alle wurden zentral in
`data/stories/door_loading.json` behoben (Commits 93349fa, cf7de2a, a1c6034), danach neu gerendert:
* Ich zu klein/abgeschnitten, Laterne teilt das Bild (wide/door) → `me@center`, medium/track.
* „Our bathroom door…“: Dad an der Tür stand an der Wand, Kamera zu nah, Augen über dem Bildrand
  → `dad@center`.
* „Then I noticed something. Windows don't load.“: Erst verdeckte die Denkgeste (Hand am Kinn),
  dann die Zeigegeste (Fenster liegt hinter der Kamera) das Gesicht → `surprised` + `look_up`.
* „jumped through windows“: Ein Baum an der Marke `far_right` (Vorstadt) verdeckte Richs
  Nahaufnahme; die Sichtbarkeitsprüfung gab 0,91 und ließ es durch → `rich@right`
  (Mom vorher auf `far_left` verlegt).
* Gesichter ohne Linie, Brillen sitzen auf den Augen (face_check).

**Bekannte Schwächen dieses Videos:** „jumped through windows“ zeigt nur Springen, kein Durchqueren
eines Fensters (Engine hat keine Fenster-Aktion). Grandpa hat keine Funktion (Story-QA-Hinweis).
`check-story` meldet für die Geschichte jetzt „originality“, weil sie nach der Produktion in der
DB als benutzt gilt – erwartet. Nicht geprüft: Klang, Unterhaltungswert, Musikrechte.
Tests: 47 bestanden (`.venv/bin/python -m pytest -q tests`).

### Testvideo V4 v2: flüssige Stimme (`docs/reference/in_this_town_door_loading_v2.mp4`, 34,9 MB)
Lucas Rückmeldung zu v1: Stimme abgehackt, ca. 1 s Pause nach „Mr.“, fast überall Pausen.
Ursache und Fix in der Sprachsynthese: Commit daf3c5b (Satztrennung nicht nach Mr./Dr., mehrere Sätze
pro Kokoro-Aufruf, Satzzeichen-Pausen gedeckelt: `stop_pause_max` 0,16 s, `comma_pause_max` 0,07 s).
Gleiche Story, ab TTS neu produziert. QA-Dateien: `docs/reference/door_loading_v2/`.

**Stille in der Sprachspur** (gemessen mit ffmpeg silencedetect, −40 dB, Pausen ≥ 0,15 s; die
Lücken in `words.json` sind dafür ungeeignet, weil die Wortzeiten die Stille einschließen):

| Sprachspur | v1 | v2 |
|---|---|---|
| Länge `voice.wav` | 36,97 s | 32,65 s |
| Pausen ≥ 0,15 s / Summe | 22 / 11,5 s | 14 / 4,9 s |
| Pausen ≥ 0,4 s | 19 | 3 |
| längste Pause im Text | 0,67 s | 0,80 s (nach „You are late.“, Grenze zwischen zwei Synthese-Blöcken) |
| „Mr.“ Dauer / Lücke bis „Grimm“ | 0,55 s / 0,19 s | 0,26 s / 0,04 s |

`stop_pause_max`/`comma_pause_max` unverändert gelassen: Die einzige längere Restpause sitzt
dramaturgisch passend vor dem Lehrer. Klicks an Schnittstellen und „zu gehetzt“ kann Claude nicht
hören – bitte anhören.

| Messung (qa.json v2) | Wert |
|---|---|
| Dauer | 33,55 s (22 Einstellungen, Ø 1,52 s, längste 2,72 s) |
| Lautheit / True Peak | −14,0 LUFS / −1,3 dBTP |
| Musik unter Stimme / SFX unter Stimme | 17,5 dB / −8,4 dB |
| WER direkt / Handy | 0,029 / 0,029 |
| Untertitel-Versatz (Median) | **0,182 s – Warnung** (Grenze 0,15 s), 106/106 Wörter |
| Rhythmus klein / deutlich / Highlight | 1,21 / 2,66 / 3,3 s |
| Automatische Prüfungen | 38: 34 bestanden, 1 Warnung, 0 Fehler, 3 „Mensch muss prüfen“ |

Zur Warnung: Gegen Whisper gemessen liegen unsere Wortanfänge im Median 0,19 s später (v1:
0,13 s). Whisper setzt Wortanfänge grundsätzlich früh, der Unterschied zu v1 sind also ca. 60 ms,
gleichmäßig über das Video (kein aufsummierter Fehler aus den Pausenschnitten). Nicht nachgebessert.
Kontaktbogen und Einzelbilder durchgesehen: keine Verdeckungen; der „SSD DOOR“-Stempel blendet in den
ersten ca. 0,2 s der Dad-Einstellung halbtransparent aus. Tests: 50 bestanden.

### Testvideo V4 v3: natürliche Atempausen (`docs/reference/in_this_town_door_loading_v3.mp4`, 35,0 MB)
Lucas Rückmeldung zu v2 (08.12.): „nicht mehr menschlich, an Stellen zu schnell, an anderen nur
aneinandergereiht“. Der Fix der anderen Sitzung (f2961b5) lag gemessen außerhalb des Zielkorridors
(Satzpausen-Median 0,65 s, 12 Pausen > 0,6 s – länger als v1). Ursachen und Fix (ddd8802):
* Jeder Synthese-Block trug ~0,5 s Ein-/Ausschwingen unter −40 dB zusätzlich zu `sentence_pause`
  → `edge_trim` schneidet Blockränder am Pegel (30 ms Rand), Wortzeiten werden mitverschoben.
* In Zwei-Satz-Blöcken pausiert das Modell zwischen den Sätzen < 0,15 s (das „aneinandergereiht“)
  → `max_chunk_sentences = 1`; definierte Pausen: `sentence_pause` 0,28 s im Beat,
  `beat_pause` 0,38 s zwischen Beats. Mr.-Fix, Stimme und Tempo (1,15) unverändert.
* Sprechtempo: `speed` war in v1 und v2 gleich (1,15, Pipeline hat nicht beschleunigt); die
  Sprechrate ohne Pausen war in v2 sogar niedriger (3,82 statt 4,16 Wörter/s). „Zu schnell“ kam
  von den fehlenden Atempausen.

| Sprachspur (silencedetect −40 dB, ≥ 0,15 s) | v1 | v2 | f2961b5 | **v3** |
|---|---|---|---|---|
| Länge | 36,97 s | 32,65 s | 35,82 s | **32,05 s** |
| Pausen / Summe | 21 / 11,1 s | 13 / 4,3 s | 19 / 9,5 s | **20 / 7,05 s** |
| Pausen ≥ 0,4 s / > 0,6 s | 18 / 4 | 2 / 1 | 12 / 12 | **6 / 0** |
| Satzpausen-Median / längste | 0,57 / 0,67 s | 0,30 / 0,80 s | 0,65 / 0,70 s | **0,39 / 0,41 s** |
| Sprechrate ohne Pausen | 4,16 W/s | 3,82 W/s | 4,09 W/s | **4,24 W/s** |

Gesamtlänge liegt knapp unter v2 (nicht „zwischen v1 und v2“), weil der Randbeschnitt leises
Ein-/Ausschwingen entfernt; die Pausen selbst sind länger und gleichmäßiger als in v2.

| Messung (qa.json v3) | Wert |
|---|---|
| Dauer | 32,95 s (22 Einstellungen, Ø 1,5 s, längste 2,45 s) |
| Lautheit / True Peak | −14,0 LUFS / −1,3 dBTP |
| Musik unter Stimme / Musikpegel leiseste Stellen | 17,3 dB / −32,3 dB |
| WER direkt / Handy | 0,029 / 0,038 |
| Untertitel-Versatz (Median) | 0,135 s |
| Rhythmus klein / deutlich / Highlight | 1,26 / 2,41 / 3,32 s |
| Automatische Prüfungen | 38: 35 bestanden, 0 Warnungen, 0 Fehler, 3 „Mensch muss prüfen“ |

**Weitere Funde in v3 (behoben, Commit 91d2a8c):**
* QA meldete „background music present“ als Fehler (−99 dB), obwohl die Musikspur bei −34,7 dB RMS
  lag: Der Mixer maß nur in völlig sprechfreien Stellen, die es mit kurzen Atempausen nicht mehr
  gibt. Fallback auf die leisesten 10 % der Sprachaktivität.
* Das neue Timing schob Figuren hinter Requisiten (Baum an `far_right`, Laternenmast bei `left`,
  Mom angeschnitten) → Story-Positionen angepasst, nur 698 Frames neu gerendert.
* **Grundproblem bleibt:** Die Sichtbarkeitsprüfung des Planners erkennt Verdeckung durch
  Requisiten nicht zuverlässig; jede Timing-Änderung kann neue Verdeckungen erzeugen. Bisher nur
  per Kontaktbogen gefunden und per Hand in der Story korrigiert (siehe KNOWN_ISSUES.md).

Nicht geprüft: ob die Stimme jetzt menschlich klingt (Claude kann nicht hören), Musikrechte.
Tests: 54 bestanden.

# Stand V3 (vorher)

## Fertig und getestet
* Ideenpipeline (26 Ideenkarten, 12 Kriterien, Ausschluss, Top 3, 11 Prüffragen), Skill `/town`.
* Gesichter ohne Linie (Ursache behoben, `tests/test_faces.py`, `tools/face_check.py`).
* Instrumentaler Musik-Loop aus den ersten 10 s (gemessen, nicht gehört).
* Neue Aktionen: grow/shrink/bighead/float/teleport, Ort `vault`, Highlight-Rhythmus ≤ 6 s.
* Verfolgungen füllen den ganzen Satz, ohne dass sich Figuren durchdringen (seit Commit c3e8dda).
* Automatische Tests: **42 bestanden** (`.venv/bin/python -m pytest -q tests`).

## Testvideo V3: „Every Time You Sneeze, You Teleport“ (`output/20261207-143816-574a`)
Ausgewählt von der Ideenpipeline (26 Ideen, 10 verworfen, Top 3: sneeze_teleport, search_history,
embarrassed_shrink).

| Messung (qa.json, tatsächlich gerendert) | V1 | V2 (final) |
|---|---|---|
| Dauer | 30,68 s | 30,68 s |
| Format | 1080×1920, 60 FPS, H.264/AAC | gleich |
| Lautheit / True Peak | −14,1 LUFS / −1,4 dBTP | gleich |
| Musik unter Stimme (Spuren) | 17,6 dB | 17,6 dB |
| Spracherkennung WER direkt / Handy | 0,078 / 0,056 | 0,056 / 0,056 |
| Rhythmus klein / deutlich / Highlight | 1,38 / 2,6 / 5,7 s | 1,38 / 2,6 / 5,11 s |
| Ereignisse in der ersten Sekunde | 3 | 3 |
| Automatische Prüfungen | alle bestanden | 38 Prüfungen, 0 Fehler |

**Manuelle Durchsicht (Kontaktbogen, Einzelbilder, Gesichts-Nahaufnahmen):**
* V1: Bei „I chased him around the gold“ (17,5–19 s) standen beide Figuren 1,1 s still, und der
  Räuber verdeckte eine Nahaufnahme. Die automatische QA hat das **nicht** erkannt.
  Ursache: Die Flucht endete nach 1,2 s an einer Wand; die Vordergrundprüfung war für Nahaufnahmen
  zu nachsichtig. Zentral im Planner behoben, Regressionstest `test_chase_fills_the_sentence`.
* V2: Der Räuber rennt, ich sprinte hinterher; keine Verdeckung. Gesichter aus 5 Winkeln ohne
  Linie, Sonnenbrillen auf den Augen.
* Weiterhin: „Blumen“ erscheinen als generisches Item; in der Verfolgungseinstellung ist das Gold
  kaum im Bild.

**Nicht geprüft:** Klang (Claude kann nicht hören), Unterhaltungswert (Bewertung durch einen
Menschen), Musikrechte (Content ID, siehe KNOWN_ISSUES.md).

## Offen / nächste Schritte
* Pitch-Ideen ohne Geschichte (z. B. `punch_future`, `followers_size`) mit `/town` entwickeln.
* Musikrechte klären, bevor ein Video hochgeladen wird.
* Echte Requisiten (Blumen, Pfefferglas) statt generischem Item.
* GitHub: Das Anlegen des Repos ist aus dieser Umgebung nicht möglich (HTTP 403); Git ist lokal.
