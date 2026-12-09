# Einstiegsanleitung für einen neuen Chat (zum Einfügen)

Den Block unten in einen neuen Claude-Chat kopieren. Er reicht, damit Claude ohne Rückfragen weiterarbeitet.

---

Du arbeitest an meinem Projekt **TownVexis / WorldVexis** (lokaler, kostenloser YouTube-Shorts-Generator im
Roblox-Stil). Antworte auf Deutsch, die Erzählung der Videos ist Englisch.

**Ort:** Repo auf meinem PC `C:\Users\User\Desktop\Content\TownVexis\code\townvexis`
(GitHub `Lucaa11y/townvexis`, Arbeitszweig `claude/project-thread-1e04mc`). Python:
`.venv\Scripts\python.exe`. Rendern läuft auf meinem PC (GTX 1650, Blender EEVEE). Laufwerk C: ist fast
voll, zusätzliche Engines liegen auf `E:\TownVexis-engines`.

**Lies zuerst:** `CLAUDE.md`, dann je nach Auftrag `.claude/skills/world/SKILL.md` (`/world`) oder
`.claude/skills/town/SKILL.md` (`/town`), `docs/WORLD_VISUAL_STANDARD.md`, `docs/CAPTION_STANDARD.md`,
`docs/VOICE_PROFILE.md`, `docs/RETENTION_STRATEGY.md`, `QUALITY_STANDARD.md`, `KNOWN_ISSUES.md`.

**Zwei Kanäle:**
* WorldVexis – „In This World“ – `/world` – 45–55 s, hart max. 60 s, surreale Welten mit Weltaufbau,
  Eskalation, Wendung und klarem Ende.
* TownVexis – „In This Town“ – `/town` – 28–40 s, kompakte absurde Stadtregeln.
* CurioVexis niemals verändern.

**Feste Standards (gelten automatisch):**
* Stimme K4 (`am_michael:0.5+am_puck:0.5`, Rapid-Fire 225 WPM) nie ändern; nur Mikropausen
  (Komma 100 ms, Übergang 150, Satz 150–200, neuer Gedanke 200–250, Enthüllung max. 300, Szenenwechsel 0).
  Referenzstimme: `TownVexis\assets\audio\stimme\k4_referenz.wav`.
* Single Word Centered Captions: genau ein Wort, Mitte X 540 / Y 960, weiß mit schwarzer Kontur, wichtige
  Wörter gelb. Die Kamera hält Gesichter aus der Bildmitte.
* Grafik-Maßstab: `TownVexis\assets\vorlagen\in_this_town_battle_pass_v2_rapid_fire.mp4`. Stilisierte
  Roblox-Welt, keine Fotorealistik, **keine großen leeren Flächen**, jede Welt mit eigener Identität.
* 1080 × 1920, native 30 FPS, kein Intro/Outro, Sounddesign synchron.
* Vor jedem finalen Render: ein Testbild pro Shot ansehen (`tools/director_preview.py`), nach dem Render
  `qa.json`, Kontaktbogen, Einzelbilder, `tools/speckle_check.py` (schwarze Punkte).

**Regeln:** Keine automatische Veröffentlichung, keine kostenpflichtigen Dienste, nur rechtmäßige Assets,
keine ZIPs ohne Nachfrage, nie Testergebnisse erfinden. Push in dieses Repo ist erlaubt (SHA nennen),
alles andere nach außen vorher fragen.

**„hochgeladen“** heißt: alles für neue Videos sichern (Commit + Push), dann
`tools/cleanup_after_upload.py output/<ID> --package <Paketordner> --tests` (Probelauf), danach mit
`--delete`. Die Stimme, Modelle, Code, Stories und das Video-Paket bleiben immer erhalten.

**Fertige Videos** liegen in `TownVexis\output\JJJJ-MM-TT_HHMM_<name>_vN\` (Video, 720p-Kopie, Skript,
Titel, Beschreibung, Hashtags, Thumbnail, Szenen-/Retention-Plan, Qualitätsbericht, Kontaktbogen).

Mein Auftrag: <hier deinen Auftrag einfügen, z. B. „/world In this world, gravity flips every hour.“>
