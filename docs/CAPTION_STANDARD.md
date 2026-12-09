# Caption-Standard V5 – Single Word Centered Captions (/world und /town)

Verbindlich seit 2026-12-09 (Lucas Masterprompt V5). Code: `inthistown/compositor.py`
(`build_single_words`, `render_single_word`, `single_pop`, `single_word_color`, `caption_box`),
Konfiguration `config/default.toml [subtitles]`, QA `inthistown/qa.py caption_checks()`.

## Regeln
| Regel | Wert | Wo |
|---|---|---|
| Wörter gleichzeitig sichtbar | genau 1 | `build_single_words` (keine Überlappung) |
| jedes gesprochene Wort | wird gezeigt (Satzzeichen entfernt, GROSS) | `build_single_words` |
| Position | Mittelpunkt der Tinte exakt X = 540, Y = 960 | `composite()` + `render_single_word` (Leinwand um die Tinten-Box zentriert) |
| Schrift | weiß, fett, schwarze Kontur; wichtige Wörter gelb `#FFE13B` | `single_word_color` (Regelwörter, Zahlen, betonte Wörter) |
| Größe | 132 px, schrumpft, falls ein Wort breiter als 1080 − 2·70 px ist | `single_size`, `single_margin_x` |
| Animation | dezenter Pop 0,9 → 1,04 → 1,0 in 0,14 s, keine Drehung, keine Seitenbewegung | `single_pop` |
| Timing | Wort startet auf seinem Wortbeginn (± 1 Frame); bleibt bis zum nächsten Wort, wenn die Lücke ≤ 0,35 s ist, sonst bis Wortende + 0,22 s; mindestens 2 Frames | `build_single_words` |

## Komposition (die Kamera macht Platz, nicht die Caption)
* Caption-Band: X 540 ± 430, Y 960 ± 110 (`band_half_width`, `band_half_height`).
* Kein Gesicht länger als 0,8 s mit > 50 % der Zeit im Band (Director-Bake meldet es als Issue,
  QA-Check „no face under the centred caption“ aus `shot['face_in_caption_band']`).
* Kein UI-Widget im Band: `draw_ui(..., caption_band=)` schiebt verankerte Tags heraus
  (`_fit_offset`), QA zählt verbleibende Überlappungen (`ui_in_caption_band_t`).
* Regie-Faustregel: Gesichter ins obere oder untere Drittel, Horizont / Aktion über oder unter das Band;
  Nahaufnahmen zielen 2–3 Studs unter das Gesicht.

## QA (automatisch, `qa.json`)
genau ein Wort · zentriert ± 2 px · im Bild · ≥ 2 Frames pro Wort · Start auf eigenem Zeitstempel ·
kein UI im Band · kein Gesicht unter der Caption.

## Altmodus
`mode = "slots"` stellt die alte Mehrwort-Untertitelung wieder her (nur für alte Videos).
