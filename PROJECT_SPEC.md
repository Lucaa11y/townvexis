# TownVexis – Projektspezifikation

## Ziel
Vollautomatische, lokale und kostenlose Produktion von YouTube Shorts im Stil „In This Town“
(Roblox-Optik, absurde Weltregel, Ich-Erzähler).

## Ausgabeformat (verbindlich)
* MP4 (H.264/AAC), 1080 × 1920, 60 FPS
* höchstens 40 s, ideal 30–38 s; Text wird nie abgeschnitten (zu lang → Geschichte überarbeiten)
* englische Erzählstimme (Kokoro, `am_michael:0.5+am_puck:0.5`, Tempo 1,15), synchrone Untertitel
* deutsche Oberfläche, deutsche Berichte an den Nutzer
* keine automatische Veröffentlichung, keine kostenpflichtigen APIs

## Inhalt jeder Produktion
1. **Recherche** (bei `/town`): aktuelle Trends → `data/trends.json`; Muster aus `docs/RESEARCH.md`.
2. **Ideen:** mindestens 10 Ideenkarten, je 12 Kriterien bewertet (Kreativität, Originalität,
   Skurrilität, Humor, Spannung, Trendbezug, Hook, Action, visuelle Umsetzbarkeit, Logik,
   Überraschung, Ende). Langweilige oder vorhersehbare Ideen werden verworfen, bereits produzierte
   werden ausgeschlossen.
3. **Top 3** werden vollständig entwickelt (alle Entwürfe), von der Story-QA geprüft, die beste
   gewählt (Ideenwert + Story-QA) und überarbeitet.
4. **Struktur (7 Schritte):** Hook mit Regel im ersten Satz → Regel-Beispiele → Held mit Ziel und
   Problem → Eskalation durch die Regel → aktive, kreative Lösung mit der Regel → Twist (gelegte Spur
   zahlt sich aus) → überraschendes Ende. Kausale Logik, die Regel bleibt bis zum Ende relevant.
5. **11 Prüffragen vor dem Rendern** (QUALITY_STANDARD.md); bei einem Nein wird überarbeitet
   oder ersetzt.
6. **Inszenierung:** jede erzählte Handlung ist sichtbar (Verwandlungen grow/shrink/bighead/float,
   Teleport, Verfolgung, Zugriff, Statusanzeigen, Geld, Countdown, Meter …).
7. **Kamera:** kleine Änderung alle 0,5–1,5 s, deutliche alle 2–3 s, großes Highlight alle 4–6 s,
   erste Sekunde mit Bewegung; kein übertriebenes Wackeln, keine Blitze.
8. **Musik:** nur der instrumentale Anfang (0,000–10,000 s, kürzer falls Gesang beginnt) der
   Nutzerdatei als nahtloser Loop; startet sofort, auf Videolänge geschnitten.
9. **Mix:** getrennte Spuren (Stimme, Musik, SFX, Atmo), Musik 15–22 dB unter der Stimme,
   −14 LUFS, True Peak ≤ −1 dBTP, Ducking, Handy-Lautsprecher-Test.
10. **SFX** nur synchron zu sichtbaren Ereignissen (Whoosh, Pop, Bass, Teleport, Verwandlung, Glitch …).
11. **QA nach dem Rendern:** Kontaktbögen, Gesichts-Nahaufnahmen, Animation, Kamera, Untertitel,
    Mix, Länge; Fehler werden behoben und neu gerendert.

## Nicht-Ziele
Webseite/Dashboard (außer der bestehenden lokalen App), Upload, Kopieren veröffentlichter Geschichten,
Änderungen am Projekt CurioVexis.
