# Bekannte Einschränkungen (ehrlich, Stand V3)

## V6 / In This World + Stimme (Stand 2026-12-08)
* Die Referenzvideos aus dem Masterplan (ScreenRecording_12-08-2026 14-16-46_1.mp4,
  door_loading_v3_ansicht.mp4) lagen nicht vor; umgesetzt wurden die im Masterplan beschriebenen Befunde.
* Cloud-Threads: huggingface.co gesperrt (kein TTS), EEVEE nur in Software (400–900 s/Bild) → alle
  Stimmtests und Renders laufen auf Lucas PC per Remote Control.
* Push vom PC aus wird von den Claude-Code-Berechtigungen dort (Auto-Modus) blockiert; Vorschaubilder
  kommen als Beschreibung zurück, nicht als Datei.
* Lucas PC: Laufwerk C: fast voll; TTS-Engines liegen auf `E:\TownVexis-engines`.
* Qwen3-TTS/Chatterbox-Varianten wurden nicht fertig verglichen (Luca wählte vorher K4).
* Kokoro-Betonung: Fokuswörter mit Primärbetonung lassen sich nicht anheben, nur Konkurrenz absenken.
* night_chase mit Rapid-Stimme: 21,2 s Erzählung, unter dem Idealbereich 25–32 s (Lucas Skript, 80 Wörter).
* Planner/Regie sieht Requisiten-Verdeckung nicht automatisch: Vorschau fand Kamera in einem Hochhaus,
  Globus vor der Linse, Scheinwerferkegel bei Tag (behoben in 42d3696) – Sichtprüfung bleibt Pflicht.

## V5 / Battle Pass (Stand 2026-12-08)
* Die Original-Referenzvideos des Nutzers liegen nicht im Container; verglichen wurde nur mit unseren
  eigenen Videos in `docs/reference/`.
* Gerichtete Filme brauchen ein eigenes Regie-Skript; der automatische Planner nutzt den Director
  noch nicht.
* Level-Badges, die sich überdecken würden, stapeln sich nach oben; der Wechsel ist ein Sprung, keine
  weiche Bewegung.
* Die Prop-Verdeckung (Laterne/Baum vor der Figur) wird weiter nicht automatisch geprüft, sondern über
  `CAMERA_CLEAR`/`low_zone` und Sichtprüfung der Testbilder vermieden.
* Die Erzählung sagt „Lamborghini“ (Nutzer-Skript); das Modell ist ein eigener Supersportwagen ohne
  Marke.

## V4 / door_loading (Stand 2026-12-07)
* Keine Aktion „durch ein Fenster steigen/springen“: „jumped through windows“ zeigt nur Sprünge.
* Die Sichtbarkeitsprüfung des Planners erkennt Verdeckung durch Bäume/Büsche im Vordergrund nicht
  zuverlässig (0,91 sichtbar galt als ok, obwohl die halbe Einstellung grün war). Die Marke
  `far_right` in der Vorstadt liegt hinter einem Baum.
* Jede Änderung am Sprach-Timing verschiebt Figuren; dabei entstanden in v3 drei neue Verdeckungen
  (Baum, Laternenmast, Bildrand), die die QA nicht meldete. Zentrale Lösung (Requisiten-Verdeckung im
  Planner) steht noch aus.
* Gesten wie `think`/`point` können in Nahaufnahmen/Untersicht das Gesicht verdecken; die QA
  prüft das nicht. Kontaktbogen und Einzelbilder deshalb immer ansehen.

## Musik / Rechte
* Die Hintergrundmusik ist die vom Nutzer bereitgestellte Datei `assets/music/background.mp3`
  (laut Datei/Nutzer „TEMPOREX – Numbers“). **Die Nutzungsrechte kann das Programm nicht prüfen.**
  makeviral.ai nennt diesen Titel als meistgenutzten Song des Trends; er ist daher sehr
  wahrscheinlich bei YouTube **Content ID** registriert. Folge kann sein: Werbeeinnahmen gehen an
  den Rechteinhaber oder das Video wird in Ländern gesperrt. Vor dem Hochladen klären; erst dann in
  der App „Nutzungsrechte bestätigt“ setzen (`audio.music_rights_confirmed`).
* Verwendet wird nur der instrumentale Anfang (gemessen: erstes gesungenes Wort bei 20,1 s, Loop
  3,550–8,641 s = 8 Schläge bei 93,75 BPM). Ob der Loop **hörbar** nahtlos ist, hat Claude nicht
  gehört, sondern gemessen (Pegelsprung an der Naht 6,26 dB gegenüber 6,52 dB an einer natürlichen
  Taktgrenze; Probensprung 0,0063). Bitte einmal `assets/music/background_loop_test4x.wav` anhören.

## Recherche
* TikTok, YouTube und Instagram konnten aus der Arbeitsumgebung nicht direkt gelesen werden
  (YouTube lieferte nur eine leere Seitenhülle). Aufrufzahlen in `docs/RESEARCH.md` stammen von
  Drittseiten und sind **nicht selbst geprüft**.
* Trendbezug: Ohne `data/trends.json` (wird von `/town` aus einer Websuche geschrieben) ist der
  Trendwert eine redaktionelle Schätzung.

## Geschichten
* Humor, Kreativität, Skurrilität, Überraschung und Ende werden **redaktionell** bewertet (Werte auf
  der Ideenkarte); die Software kann Witz nicht messen. Gemessen werden Originalität, Trend, Hook,
  Logik und Umsetzbarkeit.
* Automatisch produzierbar sind nur ausgearbeitete Geschichten (13 eingebaut + `data/stories/*.json`).
  Ideenkarten ohne Geschichte (z. B. `punch_future`, `followers_size`) entwickelt `/town` mit Claude;
  das Programm allein erfindet keine neuen Geschichten.
* Der optionale Ollama-Weg (lokales LLM) ist **ungetestet** (kein Ollama in der Arbeitsumgebung).

## Bild / Animation
* Figuren tragen keine echten Gegenstände: „Blumen“ oder „Pfefferglas“ werden als generisches
  Item (Geschenk/Trank) in der Hand dargestellt.
* Verwandlungen sind Skalierungen (Körper, Kopf, Schwebehöhe) mit Funkeneffekt, keine Formänderung.
* Verfolgungen: Der Verfolger rennt erst los, wenn der Fliehende an ihm vorbei ist; in engen Räumen
  schneidet er den Weg ab, statt hinterherzulaufen (gewollt, damit sich niemand durchdringt).
* Vereinzelt verdeckt bei Nahaufnahmen eine zweite Figur einen Teil des Bildes (die
  Sichtbarkeitsprüfung warnt, verhindert es aber nicht immer).

## Technik
* Rendern auf der Entwicklungsmaschine nur per CPU: ca. 1 h pro 35-s-Video (2 Worker).
* Git ist nur lokal (kein Remote). Speichern auf dem PC des Nutzers per Remote Control war nicht
  möglich (kein Ordner sichtbar); alles liegt im Container unter `/home/user/inthistown`.
* Claude kann nicht hören: Stimme, Mix und SFX sind nur gemessen (LUFS, Abstand, ASR), nicht gehört.

## V6.1 (2026-12-09, upgrade_parents_v1)
* Blender/Vulkan on the GTX 1650 crashes now and then (VK_ERROR_DEVICE_LOST, exit 3221225477) and can leave
  black frames; the pipeline resumes, but black frames must be found by eye or with a brightness scan,
  deleted, and re-rendered (drop `steps.render` from `state.json`, then `resume`).
* A render dies when the Claude session on the PC goes offline (token limit); `resume` continues.
* ASR subtitle-sync check warns at a 0.15 s median offset (Kokoro word-end lag); captions are frame-exact
  to the TTS word times.
* `caption_cover` in the planner only checks the shot subject; other faces are checked by QA afterwards.
* Game UI is pushed out of the caption band automatically (`ui_game.CAPTION_KEEPOUT`), which can move it
  over a face: give big object-anchored boxes a `lift` so they sit above the band.
* Leftover empty folder `C:\output\upgrade_parents_v1\preview\frames` (relative-path preview bug, fixed);
  delete it by hand.

## parents_spectate_v1 (2026-12-10)
* Hook shot: Jake's face sits under the centred caption word for ~54 % of the shot (QA warn).
* One big-highlight gap of 8.86 s (night scene → paid entry); small/notable changes stay ≤ 2.23 s.
* Laptop lid_shut hand contact misses by 0.35 studs (preview tool limit 0.35).
* check-story does not know the V7 widgets (notify, toast, dialog, map, banner, spectator) and still reports
  them as "engine cannot show"; planner-vocabulary critic items do not apply to directed stories.

## 30 FPS switch (2026-12-10, Luca)
* `config [video] fps = 30`; director, UI anchor tracks, planner camera drift, retention, QA and shot preview read
  the configured rate. Old 60 fps productions stay as they are.
* Legacy planner (not the V5 director): authored story `four_oclock` now plans one shot with the teacher visible in
  only 54 % (limit 70 %) at 30 fps, so `tests/test_planner.py::test_all_authored_stories_plan_clean` fails. Directed
  films (`direction` in the story) are not affected. Open: make the planner's camera choice frame-rate independent.
