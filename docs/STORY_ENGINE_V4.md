# Story-Engine V4 – Absurd World & Viral Comedy

Gilt für jeden Aufruf von `/town` (nur TownVexis, nie CurioVexis). Ersetzt die bisherige Story-Logik. Grafik, Figuren, Musik, Stimme, Untertitel, Kamera, Rendering und Exportformat bleiben unverändert.

## 0. Grundsatz
Alt (verboten): Weltregel → gewöhnliches Problem → Bösewicht → Verfolgung → Auflösung.
Neu (Pflicht): **Weltregel → absurder Alltag → überraschende Konsequenzen → kreative Handlung → immer verrücktere Entwicklung → außergewöhnliche Pointe.**
Die Regel ist nicht Werkzeug im Plot, sie ist der Witz und prägt die ganze Gesellschaft. Die ganze Stadt hält das Absurde für völlig normal. Die Geschichte muss als reiner Text (ohne Musik, Ton, Animation) unterhaltsam sein.

## 1. Pflichtablauf vor jeder Produktion (in `docs/story_dev/<story-id>.md` dokumentieren)
1. **Trendcheck:** aktuelle Memes, Gaming, Brainrot, virale Videos per Websuche prüfen. Nur Belegtes notieren (Quelle + Datum), keine erfundenen Trends oder Zahlen. Trends nur nutzen, wenn daraus eine echte Geschichte entsteht.
2. **≥ 20 Weltregeln** brainstormen. Gibt der Nutzer eine Regel vor: diese Regel behalten und stattdessen ≥ 5 verschiedene Handlungsverläufe dazu entwickeln.
3. **Weltsimulation:** pro vielversprechender Regel ≥ 10 Alltagskonsequenzen über die Bereiche Schule, Familie, Freunde, Geld, Arbeit, Einkaufen, Sport, Gaming, Transport, Essen, Schlafen, Internet, Technik, Reich/Arm, Tiere, Öffentliche Einrichtungen.
4. Regeln mit wenig Konsequenzen aussortieren. **Top 5** behalten.
5. Pro Top-Regel **≥ 3 Handlungsverläufe** in unterschiedlichen Erzählmustern (Abschnitt 2).
6. **Anti-Generic-Filter** (Abschnitt 4) und **Austauschbarkeitstest** anwenden.
7. **Top 3** wählen, Humor, Eskalation und Pointe überarbeiten.
8. Bewerten (Abschnitt 5), bestes Skript wählen. **Nie automatisch die erste Idee.**
9. Logikcheck: Jede Szene folgt aus der Regel, keine Sprünge, Regel in einem Satz verständlich.
10. Erst dann Produktion.

## 2. Erzählmuster (selbst passend wählen, nicht zweimal hintereinander dasselbe)
- **A Absurd World Comedy:** Mehrere Alltagsszenen zeigen die verrückte Gesellschaft, eskaliert ins Absurde.
- **B Everybody Except Me:** Die ganze Stadt macht X, der Held ist die Ausnahme. (Achtung: nicht nur "alle faul, ich trainiere" kopieren.)
- **C Infinite Escalation:** kleine Alltagssituation → durch die Regel immer größer → stadtweit/weltweit.
- **D Smart Loophole:** Held findet ein Schlupfloch, das aus der Regel selbst folgt. Lösung clever und visuell.
- **E Brainrot & Meme Comedy:** belegte aktuelle Memes/Gaming-Trends + originelle Regel.
- **F Deadpan Comedy:** ernste, sachliche Erzählweise über völlig Verrücktes.
- **G Emotional & Unexpected:** gelegentlich, mit überraschender persönlicher Wendung.
Die zuletzt verwendeten Muster stehen in `DEVELOPMENT_STATUS.md` (Abschnitt "Story-Historie").

## 3. Humor-Werkzeugkasten
Absurd Comedy, Brainrot, Übertreibung, Situationskomik, visuelle Gags, unerwartete Konsequenzen, Ironie, Running Gags, Deadpan, Gaming-Humor (UI-Elemente, Ladebalken, Lebensbalken, Updates, Respawn), Internet-Humor, überraschende Größenverhältnisse, Figurenreaktionen, ironische Enden, nüchterne Zahlen als Pointe ("Fourteen years. Zero meters.").
Bewährte Muster aus der Recherche: drei Beispiele direkt nach dem Hook, das dritte am verrücktesten · ganze Stadt reagiert gleichzeitig · letzte Zeile spiegelt oder kippt die erste · Wortspiel mit der Regel.
Humor nicht nur im Text: **jede Geschichte braucht ≥ 4 visuelle Gags**, die ohne Ton funktionieren (Größenwechsel, Alltagsobjekt absurd benutzt, Spiel-UI in der echten Welt, ganze Stadt gleichzeitig, Ort verwandelt sich, Running Gag visuell aufgelöst). Keine überwiegend statischen Dialogszenen.

## 4. Anti-Generic-Filter
Stark abwerten (nur bei wirklich außergewöhnlicher, unvorhersehbarer Umsetzung erlaubt): Banküberfall, gewöhnlicher Diebstahl, Standard-Verfolgung, Polizei fasst Bösewicht, böser Bürgermeister, Geheimorganisation, böser Wissenschaftler, generische Verschwörung, Held rettet die Welt ohne Twist, zufällige Monster, austauschbare Bösewichte, vorhersehbare Rache.
Verbotene Standardenden: Bösewicht verhaftet · Held rettet alle · Bürgermeister dankt · alle jubeln · alles nur ein Traum.
Erlaubte Enden (abwechseln): Pointe, ironische Konsequenz, absurdes Endergebnis, visueller Gag, cleveres Schlupfloch, Rückbezug, Umkehrung, totale Übertreibung.

**Austauschbarkeitstest (Pflicht):** Regel gedanklich entfernen. Funktioniert die Geschichte dann noch fast gleich → zu generisch → neu schreiben.

## 5. Bewertung (interne Heuristik, keine Viralitätsgarantie)
Originalität 20 % · Absurdität 15 % · Humor 20 % · Weltaufbau 15 % · Visuelle Gags 10 % · Hook 10 % · Ende 10 %. Je 1–10.
**Pflicht-Gates (alle bestehen, sonst nicht produzieren):** keine unlogischen Ereignisse · zusammenhängende Handlung · verständliche Regel · kreative Konsequenzen vorhanden · kein Standardplot · keine Wiederholung früherer Geschichten (Story-Historie prüfen) · visuell umsetzbar mit der Pipeline · Austauschbarkeitstest bestanden.

## 6. Skript-Stil
- Einfaches amerikanisches Englisch. Start: "In this town, …" (oder passende Variante wie "In this world, …").
- Kurze Sätze, schnell, trocken, natürlich. Keine Erklärungen, keine Füllsätze, keine langen Dialoge.
- Nach dem Hook sofort mehrere absurde Konsequenzen zeigen.
- **Max. 40 Sekunden**, kürzer ist erlaubt, wenn es prägnanter ist (ca. 3,5–4 Wörter/s → ≤ 150 Wörter).
- Jede Zeile muss lachen lassen oder die Lage eskalieren. Sonst streichen.
- **Ich-Erzählung (Standard für In This Town, Luca 2026-12-10):** ein konkreter Protagonist mit Name,
  Alter und Eigenart (z. B. Jake, 19, Gamer), erzählt in I/me/my. Amerikanischer Jugend-Slang und
  Memes sparsam und passend ("bro", "lowkey", "NPC", "aura"), jede Szene eskaliert persönlich, die
  Pointe trifft den Erzähler selbst oder überrascht ihn. Im Story-JSON: `"narration": "first_person"`
  und `"protagonist": {"name", "age", "trait"}`. Keine expliziten Inhalte; Peinlichkeit nur über
  Slang, Benachrichtigungen und Reaktionen.

## 7. Dokumentation pro Lauf
`docs/story_dev/<story-id>.md`: Trendcheck mit Quellen, Regelliste, Weltsimulation, Handlungsvarianten, Filter- und Testergebnis, Bewertungstabelle, Begründung der Wahl, Logikcheck. Danach Story-Historie in `DEVELOPMENT_STATUS.md` ergänzen (Regel, Muster, Ende-Typ, Schauplatz, Hauptfigur).

## Recherchebasis
`docs/RESEARCH_V4.md` (44 Prämissen aus Zweitquellen; Originaltranskripte waren nicht abrufbar).
