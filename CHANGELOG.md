# Changelog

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
