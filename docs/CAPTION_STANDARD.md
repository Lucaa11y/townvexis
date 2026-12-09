# Untertitel-Standard: Single Word Centered Captions (verbindlich seit 2026-12-09, V6)

Gilt für **In This Town**. Konfiguration `config/default.toml [subtitles] mode = "single_word"`,
Code `inthistown/compositor.py` (`build_single_words`, `render_caption`, `caption_pop`, `place_caption`),
Prüfung `inthistown/qa.py` (Abschnitt „Untertitel“).

## Regeln (Lucas Vorgabe)
| Regel | Umsetzung |
|---|---|
| Höchstens **ein** gesprochenes Wort sichtbar, auch kurze Wörter; keine Gruppen, nichts überspringen | ein Untertitel pro Wort aus `words.json`; ein Wort beginnt frühestens ein Bild nach dem vorherigen |
| Mitte des sichtbaren Worts exakt bei **(540, 960)** | gemessen wird die Mitte der gezeichneten Glyphen (ohne Kontur-Halo), nicht die Text-Box |
| Großes, fettes Weiß, dicke schwarze Kontur, Gelb für Schlüsselwörter | `word_size = 124`, `word_outline = 11`, `highlight_color = "#FFE13B"` (die `hl`-Wörter der Beats) |
| Einheitliche Größe, sehr lange Wörter dürfen leicht schrumpfen | Schrift wird nur kleiner, wenn das Wort breiter als `max_width = 900` px wäre (Untergrenze `min_size = 84`) |
| Dezenter Pop, keine Drehung, kein Gleiten, keine Überblendung | Skalierung 0,88 → 1,04 → 1,0 in 120 ms, Mittelpunkt bleibt fest |
| Wort erscheint genau beim Sprechen, kein neues Wort in Pausen | Start = Wortbeginn (Bild gerundet), Ende = nächstes Wort oder Wortende + `hold` 0,25 s |
| Kamera hält Gesichter, Objekte und Game-UI von der Mitte fern; der Untertitel bewegt sich nie | Regie: Gesichter oberes/unteres Drittel, UI-Bänder y < 0,45 und 0,62–0,80; Planer prüft `caption_cover` pro Shot |

## Automatische Prüfungen (qa.json)
* genau ein Wort pro Untertitel; in keinem Bild mehr als ein Wort
* jedes gesprochene Wort wird gezeigt
* Mittelpunktfehler ≤ 2 px (gemessen pro Wort)
* Timing bildgenau: nie vor dem Wort, höchstens 2,5 Bilder später
* innerhalb des 40-px-Rands
* Überlappung mit Game-UI ≤ 5 % der Untertitelbilder (Warnung)
* Gesicht des Shot-Subjekts unter dem Untertitel in > 50 % eines Shots (Warnung, aus dem Plan)

## Grenzen
* Kokoros Wortende kann bis ~0,24 s hinter dem echten Pausenbeginn liegen; die Synchronität hängt
  deshalb am **Wortbeginn**. Das Wortende bestimmt nur, wann ein Wort vor einer Pause ausgeblendet wird.
* Ob ein Gesicht tatsächlich verdeckt wird, misst der Plan nur für das Shot-Subjekt; Nebenfiguren
  prüft die Sichtkontrolle der echten Bilder.
* In This World behält vorerst seinen bisherigen Untertitel-Stil (`mode` ist pro Format konfigurierbar).
