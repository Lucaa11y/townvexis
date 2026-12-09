# In This Town – YouTube Shorts Generator

Erzeugt vollautomatisch YouTube Shorts im „In This Town“-Roblox-Story-Format:
Geschichte → englische KI-Stimme mit Wort-Zeitstempeln → 3D-Szenen mit Roblox-artigen Figuren →
Animation & Kamera → Musik/Effekte → Untertitel → Qualitätskontrolle → YouTube-Titel/Beschreibung.

* **Format:** MP4 (H.264/AAC), 1080 × 1920 (9:16), 60 FPS; In This Town 35–45 s (nie länger als 50 s), In This World ideal 25–32 s (nie länger als 60 s)
* **Alles lokal & kostenlos:** Blender (bpy), Kokoro-TTS, faster-whisper, FFmpeg – keine Cloud-API, keine laufenden Kosten
* **Keine automatische Veröffentlichung.** Das Programm bereitet Video + Metadaten vor; hochladen tust du selbst.

---

## 1. Installation (Windows 10/11)

1. **Python 3.13 (64-bit)** installieren: <https://www.python.org/downloads/> – beim Installer **„Add python.exe to PATH“** ankreuzen.
2. Diesen Ordner an einen Ort ohne Sonderzeichen kopieren, z. B. `C:\InThisTown`.
3. **`install_windows.bat`** doppelklicken. Das Skript
   * erstellt eine eigene Python-Umgebung (`.venv`) – andere Programme werden nicht verändert,
   * installiert alle Pakete (u. a. Blender als Python-Modul, ca. 400 MB),
   * lädt die freien Modelle (Kokoro-Stimme ~330 MB, Sprachmodell) herunter,
   * erzeugt die Soundeffekte und führt die automatischen Tests aus.

   Dauer: ca. 5–15 Minuten (abhängig von der Internetverbindung).

## 2. Benutzung

**`run_app.bat`** doppelklicken → der Browser öffnet <http://127.0.0.1:8765>.

| Tab | Funktion |
|---|---|
| **Erstellen** | Zufällige Geschichte, eigene Idee (Stichwort), Thema oder eigenes Skript wählen → „Geschichte ansehen“ zeigt Text + Bewertung → Anzahl wählen (1 / 3 / 5 / 10 / eigene) → **Erzeugen** |
| **Fortschritt** | Warteschlange, Fortschrittsbalken je Schritt, Restzeit, Fehlermeldungen, Abbrechen |
| **Verlauf & Export** | Video ansehen, QA-Bericht, Titel/Beschreibung/Hashtags, **Export als ZIP**, einzelne Einstellung (Shot) neu erzeugen, Geschichte bearbeiten und neu erzeugen, abgestürzte Produktionen fortsetzen |
| **Stimme & Musik** | Stimmen anhören und auswählen, **eigene Musikdatei hochladen**, 12-Sekunden-Mixtest |
| **Figuren & Orte** | Figurenbibliothek, 18 Orte mit gerenderter Vorschau, alle Bausteine (Frisuren, Kleidung, Hüte, Accessoires, Rollen) |

Ohne Oberfläche (Kommandozeile, im Ordner nach `.venv\Scripts\activate`):

```bat
python -m inthistown produce -n 3
python -m inthistown produce --idea "people can sell their memories"
python -m inthistown produce --script meine_geschichte.txt
python -m inthistown story          REM nur Geschichte schreiben + bewerten
python -m inthistown resume <ID>    REM abgebrochene Produktion fortsetzen
python -m inthistown regen <ID> 3   REM Shot 3 mit neuer Kamera
python -m inthistown list
```

Fertige Videos liegen in `output\<ID>\final.mp4`, daneben `metadata.json` (Titel, Beschreibung,
Hashtags, Bewertungen), `qa.json` (Prüfbericht) und `contact_sheet.jpg` (Übersichtsbild).

### Eigenes Skript – Format
Englisch, ein Satz pro Zeile (oder normaler Fließtext). Der erste Satz beginnt mit „In this town“
(wird sonst automatisch ergänzt). Ca. 75–110 Wörter = 30–40 Sekunden. Ist der Text zu lang, wird
er **nicht abgeschnitten** – das Programm meldet „zu lang“ und du kürzt ihn.
Orte, Figuren, Aktionen und Hervorhebungen werden automatisch aus dem Text abgeleitet
(z. B. „At school the teacher laughed“ → Schule, Lehrer lacht).

## 3. Musik – wichtig

Für alle Videos wird **genau eine Datei** verwendet: `assets\music\background.mp3`
(derzeit der vom Nutzer bereitgestellte Titel „TEMPOREX – Numbers“). Es gibt **keine Ersatz- oder
Platzhaltermusik** mehr: Fehlt die Datei, bricht die Produktion mit einer klaren Meldung ab.

* Die Musik beginnt sofort (stille Vorlaufzeit am Dateianfang wird entfernt), wird auf die
  Videolänge geschnitten und am Ende kurz ausgeblendet. Tonhöhe, Tempo und Melodie bleiben unverändert.
* Während gesprochen wird, liegt sie **15–22 dB unter der Stimme** (Ziel 18 dB, auf den getrennten
  Spuren gemessen und automatisch nachgeregelt), in Sprechpausen 9 dB darunter.
* Die Nutzungsrechte kann das Programm nicht prüfen. Unter **Stimme & Musik** gibt es das Kästchen
  „Ich habe die Nutzungsrechte …“. Solange es nicht angekreuzt ist, meldet der QA-Bericht die Musik
  als „manuell prüfen“.
* Eine andere Datei kannst du unter **Stimme & Musik → Hochladen** hinterlegen.

## 4. Qualität & Geschwindigkeit

Die Renderzeit hängt von der Hardware ab. Einstellungen in `config\user.toml`:

```toml
[render]
scale = 1.0          # 1.0 = native 1080x1920; 0.67 = schneller (wird hochskaliert)
eevee_samples = 8    # Kantenglättung/Qualität; 1-2 auf schwachen PCs
workers = 1          # parallele Blender-Prozesse (2 hilft bei vielen CPU-Kernen)
raytrace = true
```

Gemessen auf der Entwicklungsmaschine (4 CPU-Kerne, **keine GPU**): ca. 2 s pro Bild mit
`scale 0.67, samples 1, workers 2` → ca. 60–70 min pro 35-s-Video. Mit einer aktuellen
Grafikkarte (NVIDIA/AMD) rendert EEVEE ein Vielfaches schneller – dann `scale = 1.0`
und `eevee_samples = 8` verwenden.

## 5. Geschichten

* **7 ausgearbeitete Geschichten** (`inthistown\story\stories.py`), jede mit Hook → Regel →
  Konflikt → Action → Twist → Ende. Zu jedem Satz ist festgehalten, *warum* er passiert, *wie* er an
  den vorigen anschließt und *warum er für die Hauptfigur zählt*. Twists zahlen eine vorher gelegte
  Spur aus (z. B. „der Bürgermeister läutet die Glocke selbst“).
* **Mehrstufige Story-QA** (`story\critic.py`): Es werden mehrere Entwürfe gebaut (verschiedene
  Hooks, mit/ohne optionale Sätze, bei laufendem Ollama zusätzlich KI-Entwürfe). Jeder wird nach
  **12 Kriterien** bewertet: Originalität, Verständlichkeit, Logik, Figurenentwicklung, Motivation,
  Spannung, Action, Emotion, Hook, Twist, Umsetzbarkeit und Ende. Jeder Satz muss zudem **6 Fragen**
  bestehen: Warum? Anschluss? Bedeutung? Fortschritt? Verständlich? Animierbar?
  Der beste Entwurf wird automatisch überarbeitet (zu lang → optionale Sätze raus, nicht animierbar →
  neu inszeniert) und erneut geprüft. Das Ergebnis siehst du in der App bei der Story-Vorschau.
* Die Länge wird vor der Sprachausgabe mit einem an der echten Stimme gemessenen Modell geschätzt
  (±0,12 s pro Satz). 40 Sekunden sind die harte Grenze.
* Jede verwendete Geschichte wird in `data\inthistown.sqlite` gespeichert und nicht wiederholt.
* **Unbegrenzt neue Geschichten:** optional [Ollama](https://ollama.com) installieren und
  `ollama pull llama3.1:8b` ausführen. KI-Geschichten durchlaufen dieselbe Story-QA; fällt ein Entwurf
  durch, bekommt die KI die gefundenen Probleme und schreibt ihn einmal um.
  *Hinweis:* Dieser Weg konnte hier nicht getestet werden (kein Ollama in der Build-Umgebung).
* Die alten Story-Kits sind nur noch mit `story.legacy_kits = true` aktiv (sie bestehen die neue
  Story-QA nicht).

## 6. Qualitätskontrolle (automatisch)

* **Vor dem Rendern:** ein Bild pro Einstellung wird zuerst gerendert und als `shots_preview.jpg`
  (Kontaktbogen) gespeichert. So sind Fehler nach ca. 2 Minuten statt nach einer Stunde sichtbar.
* **Nach jedem Video werden geprüft:**
  * Dauer, Auflösung, FPS und Codecs;
  * schwarze oder eingefrorene Bilder, Kamera in Objekten, fehlende Texturen;
  * Sichtbarkeit und Verdeckung der Hauptfigur (über die ganze Einstellung), schwebende Figuren,
    Kollisionen;
  * **Bildrhythmus**: kleine Veränderung spätestens alle 1,5 s, deutliche spätestens alle 3 s;
  * Lautheit (−14 LUFS), True Peak, Musik vorhanden, **Musik 15–22 dB unter der Stimme**
    (gemessen), Effekte nie lauter als die Stimme;
  * **Spracherkennung**: Verständlichkeit, auch über einen simulierten Handy-Lautsprecher, und
    Untertitel-Synchronität;
  * Untertitel, Story-Wiederholung und das Ergebnis der Story-QA.
* Fehlerhafte Einstellungen werden automatisch mit neuer Kamera neu gerendert (max. 2 Versuche).
* Was eine Maschine nicht beurteilen kann (Unterhaltungswert, Schauspiel, Musikrechte), wird als
  **„manuell prüfen“** markiert.
* Alle Änderungen der Überarbeitung mit Messwerten: **`docs\REVISION.md`**.

## 7. YouTube-Hinweise
* Video vor dem Hochladen ansehen. „Geprüft“-Knopf markiert es nur lokal.
* Monetarisierung: YouTube schließt massenhaft produzierte, fast identische Videos aus
  („inauthentic content“). Lade keine Serien gleichförmiger Videos hoch, wähle aus und bearbeite.
* Die Stimme ist KI-generiert; bei realistisch wirkenden Inhalten ist die Kennzeichnung
  „Veränderte oder synthetische Inhalte“ Pflicht – im Zweifel ankreuzen.

## 8. Fehlerbehebung
* **„Server nicht erreichbar“** – Fenster von `run_app.bat` offen lassen.
* **Absturz/Strom weg** – Verlauf → „Fortsetzen“: bereits gerenderte Bilder bleiben erhalten.
* Logs: `logs\inthistown.log`, pro Video `output\<ID>\render.log`.
* Tests: `python -m pytest -q tests`

Technische Details und Entscheidungen: [`docs/DECISIONS.md`](docs/DECISIONS.md).
