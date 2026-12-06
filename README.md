# In This Town – YouTube Shorts Generator

Erzeugt vollautomatisch YouTube Shorts im „In This Town“-Roblox-Story-Format:
Geschichte → englische KI-Stimme mit Wort-Zeitstempeln → 3D-Szenen mit Roblox-artigen Figuren →
Animation & Kamera → Musik/Effekte → Untertitel → Qualitätskontrolle → YouTube-Titel/Beschreibung.

* **Format:** MP4 (H.264/AAC), 1080 × 1920 (9:16), 60 FPS, 28–40 s (nie länger als 40 s)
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
   * erzeugt Soundeffekte/Platzhaltermusik und führt die automatischen Tests aus.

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

Die gewünschte Hintergrundmusik (`https://youtu.be/C87YnB58sKE`) konnte **nicht identifiziert**
werden (YouTube war von der Build-Umgebung aus nicht erreichbar, eine Websuche nach der Video-ID
lieferte keinen Treffer). Deshalb wird sie **nicht** heruntergeladen oder mitgeliefert:
Musik von YouTube herunterzuladen verstößt gegen die YouTube-Nutzungsbedingungen, und ohne
Kenntnis von Titel/Lizenz kann niemand garantieren, dass sie in monetarisierten Videos
verwendet werden darf.

So nutzt du sie trotzdem: Besorge die Datei aus einer legalen Quelle (z. B. YouTube Audio Library,
Kauf/Lizenz beim Künstler) und lade sie unter **Stimme & Musik → Hochladen** hoch
(oder lege sie als `assets\music\background.mp3` ab). Sie wird dann in jedem Video verwendet,
automatisch geloopt, unter der Stimme abgesenkt (Ducking) und auf −14 LUFS normalisiert.
Solange keine eigene Datei existiert, nutzt das Programm einen **selbst erzeugten,
rechtefreien Platzhalter-Loop** und markiert das im QA-Bericht als „manuell prüfen“.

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

* 14 eingebaute Story-Kits mit 28 ausgearbeiteten Verläufen (Hook, Regel, Konflikt, Twist, Ende).
* Jede verwendete Geschichte wird in einer SQLite-Datenbank (`data\inthistown.sqlite`) gespeichert;
  Wiederholungen und **umformulierte Kopien** (Wort-3-Gramm-Ähnlichkeit) werden abgelehnt.
* **Unbegrenzt neue Geschichten:** optional [Ollama](https://ollama.com) installieren und
  `ollama pull llama3.1:8b` ausführen. Das Programm erkennt Ollama automatisch und lässt die KI
  Geschichten schreiben, die dann genauso bewertet und gefiltert werden.
* Bewertungssystem (0–100): Hook, Struktur, Tempo, Klarheit, Spannung, Originalität;
  nur Geschichten ≥ 70 Punkte und ≤ 45 % Ähnlichkeit werden genommen.

## 6. Qualitätskontrolle (automatisch)

Nach jedem Video: Dauer, Auflösung, FPS, Codecs, schwarze/eingefrorene Bilder, Kamera in Objekten
(Bildanalyse), fehlende Texturen, Sichtbarkeit der Hauptfigur, Verdeckung, schwebende Figuren,
Kollisionen, Lautheit (−14 LUFS), Clipping (True Peak), Musik vorhanden, **Spracherkennung
(Whisper) prüft Verständlichkeit und Untertitel-Synchronität**, Untertitel im sicheren Bereich,
keine Überlappungen, Story-Wiederholung. Fehlerhafte Einstellungen werden automatisch mit neuer
Kamera neu gerendert (max. 2 Versuche). Was eine Maschine nicht beurteilen kann
(Unterhaltungswert, Schauspiel, Musiklizenz), wird als **„manuell prüfen“** markiert.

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
