# Entwicklungsstand (2026-12-07, V3)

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
