# TownVexis – Projektspezifikation

## Ziel
Vollautomatische, lokale und kostenlose Produktion von YouTube Shorts im Stil „In This Town“
(Roblox-Optik, absurde Weltregel, Ich-Erzähler).

## Ausgabeformat (verbindlich)
* MP4 (H.264/AAC), 1080 × 1920, 30 FPS (nativ, seit 2026-12-10)
* In This Town: **35–45 s, absolut höchstens 50 s** (seit V6, 2026-12-09); kürzer nur, wenn die
  Geschichte vollständig ist; kein Füllmaterial, keine Wiederholung, kein Intro/Outro, Ende direkt nach
  dem letzten Wort. In This World: eigene Grenzen (`[formats.world]`, ideal 25–32 s, max. 60 s)
* Text wird nie abgeschnitten (zu lang → Geschichte überarbeiten)
* englische Erzählstimme K4 (Kokoro, `am_michael:0.5+am_puck:0.5`, Rapid-Profil, adaptive Mikropausen,
  `docs/VOICE_PROFILE.md`)
* Untertitel Town: **Single Word Centered Captions** – ein Wort, Mitte exakt bei (540, 960)
  (`docs/CAPTION_STANDARD.md`)
* deutsche Oberfläche, deutsche Berichte an den Nutzer
* keine automatische Veröffentlichung, keine kostenpflichtigen APIs

## Inhalt jeder Produktion
1. **Recherche** (bei `/town`): aktuelle Trends → `data/trends.json`; Muster aus `docs/RESEARCH.md`.
2. **Story-Engine V4** (`docs/STORY_ENGINE_V4.md`): Weltregel → absurder Alltag → überraschende
   Konsequenzen → kreative Handlung → immer verrücktere Entwicklung → außergewöhnliche Pointe.
   Vor dem Drehbuch: ≥ 20 Weltregeln, Weltsimulation (≥ 10 Alltagsfolgen je Regel), Top 5, je ≥ 3
   Handlungsverläufe in verschiedenen Erzählmustern (A Absurd World, B Everybody Except Me,
   C Infinite Escalation, D Smart Loophole, E Brainrot & Meme, F Deadpan, G Emotional), Anti-Generic-
   Filter, Austauschbarkeitstest, Top 3, V4-Bewertung, Logikcheck. Gibt der Nutzer eine Regel vor,
   werden mehrere Handlungsverläufe zu dieser Regel entwickelt. Nie automatisch die erste Idee.
3. **Ideen:** mindestens 10 Ideenkarten, je 12 Kriterien bewertet (Kreativität, Originalität,
   Skurrilität, Humor, Spannung, Trendbezug, Hook, Action, visuelle Umsetzbarkeit, Logik,
   Überraschung, Ende). Langweilige oder vorhersehbare Ideen werden verworfen, bereits produzierte
   werden ausgeschlossen.
4. **Top 3** werden vollständig entwickelt (alle Entwürfe), von der Story-QA geprüft, die beste
   gewählt (Ideenwert + Story-QA) und überarbeitet.
5. **Struktur:** Hook mit Regel im ersten Satz → Regel-Beispiele → Held mit Ziel und
   Problem → Eskalation durch die Regel → aktive, kreative Lösung mit der Regel → Twist (gelegte Spur
   zahlt sich aus) → überraschendes Ende. Kausale Logik, die Regel bleibt bis zum Ende relevant.
   V4: Nicht jedes Video braucht einen dramatischen Twist; ein absurder visueller Höhepunkt oder eine
   starke Pointe zählt genauso. Kein Bösewicht/Polizei/Verfolgungs-Standardplot, keine Enden wie
   „Bösewicht verhaftet“, „alle jubeln“, „alles nur ein Traum“. Humor auch in der Animation
   (≥ 4 visuelle Gags), nicht nur im Text.
6. **13 Prüffragen vor dem Rendern** (QUALITY_STANDARD.md); bei einem Nein wird überarbeitet
   oder ersetzt.
7. **Inszenierung:** jede erzählte Handlung ist sichtbar (Verwandlungen grow/shrink/bighead/float,
   Teleport, Verfolgung, Zugriff, Statusanzeigen, Geld, Countdown, Meter …).
8. **Kamera:** kleine Änderung alle 0,5–1,5 s, deutliche alle 2–3 s, großes Highlight alle 4–6 s,
   erste Sekunde mit Bewegung; kein übertriebenes Wackeln, keine Blitze.
9. **Musik:** nur der instrumentale Anfang (0,000–10,000 s, kürzer falls Gesang beginnt) der
   Nutzerdatei als nahtloser Loop; startet sofort, auf Videolänge geschnitten.
10. **Mix:** getrennte Spuren (Stimme, Musik, SFX, Atmo), Musik 15–22 dB unter der Stimme,
   −14 LUFS, True Peak ≤ −1 dBTP, Ducking, Handy-Lautsprecher-Test.
11. **SFX** nur synchron zu sichtbaren Ereignissen (Whoosh, Pop, Bass, Teleport, Verwandlung, Glitch …).
12. **QA nach dem Rendern:** Kontaktbögen, Gesichts-Nahaufnahmen, Animation, Kamera, Untertitel,
    Mix, Länge; Fehler werden behoben und neu gerendert.

## Nicht-Ziele
Webseite/Dashboard (außer der bestehenden lokalen App), Upload, Kopieren veröffentlichter Geschichten,
Änderungen am Projekt CurioVexis.
