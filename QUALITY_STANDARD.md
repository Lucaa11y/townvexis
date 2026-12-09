# Qualitätsstandard (V4)

Jede Zahl unten wird automatisch gemessen, außer sie ist als **redaktionell** oder **manuell**
markiert. Ergebnisse stehen pro Video in `output/<ID>/qa.json`.

## 1. Idee (`story/ideas.py`)
| Kriterium | Quelle |
|---|---|
| Kreativität, Skurrilität, Humor, Spannung, Action, Überraschung, Ende | redaktionell (Bewertung der Ideenkarte, 0–10) |
| Originalität | gemessen: Wortüberschneidung mit 31 veröffentlichten Regeln (RESEARCH.md) und mit bereits produzierten Geschichten |
| Trendbezug | gemessen: Tags gegen `data/trends.json` (ohne Datei: redaktionell) |
| Hook, Logik, Umsetzbarkeit | gemessen: Story-QA (`critic.py`) und Engine-Unterstützung jeder Mechanik |

Verworfen wird eine Idee bei: Kreativität, Skurrilität, Hook oder Überraschung < 6 · Originalität < 5 ·
Gesamt < 6,5 · bereits produziert · nicht darstellbare Mechanik. Eine **eigene Idee des Nutzers**
überstimmt nur die redaktionellen Schwellen.

## 1b. Story-Engine V4 (`story/ideas.py`, `check-story`)
| Prüfung | Quelle | Schwelle |
|---|---|---|
| V4-Score: Originalität 20 %, Absurdität 15 %, Humor 20 %, Weltaufbau 15 %, Visuelle Gags 10 %, Hook 10 %, Ende 10 % | redaktionell + Originalität gemessen | ≥ 6,5 |
| Weltsimulation | gemessen: Anzahl Einträge `world` | ≥ 10, sonst Weltaufbau max. 4 |
| Anti-Generic-Filter (Raub, Diebstahl, Polizei/Festnahme, Standard-Verfolgung, Bürgermeister, Geheimorganisation, böser Wissenschaftler, Verschwörung, Bösewicht, Welt retten, Monster, Rache, verbotene Enden) | gemessen: Schlüsselwörter in Regel, Logline, Sätzen | ≥ 2 Treffer → verworfen (Ausnahme nur mit begründetem `generic_ok`); jeder Treffer −0,75 V4-Punkte |
| Austauschbarkeitstest | gemessen: Anteil der Sätze, deren Text oder Bildschirm-UI die Regel braucht | ≥ 50 %, plus Satz `swap_test` (redaktionell) |
| Erzählmuster A–G | redaktionell (`pattern`) | gleiches Muster wie die letzte Produktion: Originalität −1 |
| Eigene Regel des Nutzers | – | überstimmt nur die redaktionellen Schwellen, nie Anti-Generic-Filter oder Austauschbarkeitstest |

Der V4-Score ist eine interne Heuristik, keine Garantie für Viralität.

## 2. Geschichte (`story/critic.py`)
12 Kriterien mit Mindestwerten (Hook, Verständlichkeit, Logik, Figur, Motivation, Spannung, Action,
Emotion, Twist, Umsetzbarkeit, Ende, Originalität), pro Satz 6 Fragen (Warum? Anschluss?
Bedeutung? Fortschritt? Verständlich? Animierbar?). Satz ≤ 16 Wörter, kein Wort > 11 Buchstaben,
≤ 2 Kommas. Twist zwischen 20 und 34 s, geschätzte Länge 30–37,5 s, hart ≤ 39 s.

## 3. Die 13 Fragen vor dem Rendern (`ideas.QA_QUESTIONS`)
| Frage | Ja, wenn |
|---|---|
| Ist die Grundidee wirklich außergewöhnlich? | Kreativität und Skurrilität ≥ 7, Originalität ≥ 6 (teils redaktionell) |
| Würde der erste Satz sofort neugierig machen? | Hook-Score ≥ 70 |
| Ist die Weltregel verständlich? | Verständlichkeit ≥ 80 |
| Hat der Hauptcharakter ein nachvollziehbares Ziel? | Motivation ≥ 80 |
| Hängen die Ereignisse logisch zusammen? | Logik ≥ 85 |
| Ist die Geschichte unterhaltsam? | Humor ≥ 7 oder Action ≥ 8 (redaktionell) |
| Gibt es kreative oder überraschende Konsequenzen? | Twist ≥ 80 und Überraschung ≥ 7 |
| Gibt es genügend sichtbare Handlung? | Action ≥ 80 |
| Wird die Geschichte kontinuierlich interessanter? | Spannung ≥ 70 |
| Ist das Ende logisch und überraschend? | Ende ≥ 80 und redaktionell ≥ 7 |
| In 40 Sekunden verständlich? | geschätzte Länge ≤ 39 s und Verständlichkeit ≥ 80 |
| Prägt die Weltregel die ganze Gesellschaft? | Weltaufbau ≥ 6 (≥ 10 Alltagsfolgen dokumentiert) |
| Genug visuelle Gags? | Visuelle Gags ≥ 7 (redaktionell) |

Ein Nein bedeutet: Der nächste Finalist wird gewählt (ersetzen). Bei `/town` wird die Geschichte
überarbeitet und mit `check-story` erneut geprüft.

## 4. Vorschau vor dem vollen Render
`shots_preview.jpg`: ein Bild pro Einstellung. Prüfen: richtiger Ort, keine leere Einstellung,
Figur nicht abgeschnitten, Handlung des Satzes sichtbar.

## 5. Video (`qa.py`)
* Dauer je Format (`[formats.*]`): /town 28–40 s, /world 45–55 s (max. 60 s); 1080×1920, 30 FPS, H.264/AAC
* Captions (V5): genau ein Wort, zentriert ± 2 px, ≥ 2 Frames, eigener Zeitstempel, kein UI und kein
  Gesicht im Caption-Band (`caption_checks`, `docs/CAPTION_STANDARD.md`)
* keine schwarzen Pixel-Punkte: `tools/speckle_check.py` (jedes 10. Bild, Warnung > 0,4 %, Fehler > 0,8 %)
* keine großen leeren Flächen: `tools/emptiness_check.py` (Status human: Testbilder ansehen)
* Mikropausen: Soll/Ist je Grenze in `words.json["pause_report"]` (VOICE_PROFILE.md)
* keine schwarzen oder eingefrorenen Bilder; Kamera nicht in Objekten
* Hauptfigur sichtbar und unverdeckt (gemessen über die ganze Einstellung); Vordergrund-Requisiten
* keine schwebenden oder kollidierenden Figuren (außer gewolltem `float`)
* Bildrhythmus: kleine Änderung ≤ 1,5 s, deutliche ≤ 3 s, **großes Highlight ≤ 6 s**,
  **Ereignis in der ersten Sekunde**; keine Einstellung > 4,5 s
* Stimme (VOICE_PROFILE.md, Rapid-Fire): Sprechbeginn bei 0 s, keine unbeabsichtigte Pause > 0,2 s,
  Satzübergänge 50–150 ms, Sprachanteil ≈ 95 %, ~225 WPM über die Modellgeschwindigkeit, Video endet
  ≤ 0,3 s nach dem letzten Wort; gemessen in `words.json["voice_measure"]`, angehört von Luca
* Lautheit −14 LUFS (±1), True Peak ≤ −1 dBTP, Musik 15–22 dB unter der Stimme (auf den Spuren
  gemessen), SFX nie lauter als die Stimme
* Spracherkennung (WER) direkt und über simulierten Handylautsprecher, Untertitel-Versatz
* Musikloop: nur aus dem instrumentalen Fenster, Nahttest mit 4 Wiederholungen bestanden
* Gesichter: `tools/face_check.py` (5 Winkel × 3 Ausdrücke): keine Linien, Brillen auf den Augen
  (**manuell** ansehen)
* Unterhaltungswert, Schauspiel, Musikrechte: **manuell**
