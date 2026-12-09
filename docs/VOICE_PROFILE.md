# Voice Profile 2 – Rapid-Fire Viral AI (verbindlich seit 2026-12-08)

Gilt für **In This Town** und **In This World**. Konfiguration: `config/default.toml [tts]`,
`profile = "rapid"`.

## Entscheidung
* Luca hat die 8 Kokoro-Mischungen A–G (Profil 1 „Classic Viral AI“, `tools/voice_compare.py`) angehört:
  keine passte (unnatürlicher Fluss, falsche Betonung, zu viele Pausen, abgehackte Übergänge, zu starke
  Satzend-Absenkung, zu langsam).
* Voice Engine V2 (`tools/voice_lab/`) hat danach drei Architekturen verglichen: Kokoro-82M (Apache-2.0),
  Qwen3-TTS 0.6B/1.7B CustomVoice (Apache-2.0, Sprecher Aiden/Ryan, Stilanweisungen) und Chatterbox
  (MIT, Stimmklon einer Modellstimme, nie einer echten Person).
* Luca nach dem Anhören: **„die Stimme von K1 und den Sprachstil von K2“** → Variante **K4**, danach
  „mach dann einfach das Video“ → K4 ist Standard. Die Qwen-/Chatterbox-Läufe wurden abgebrochen, bevor er
  sie hörte; sie bleiben als Werkzeug im Repo.

## K4 = Standard
| Einstellung | Wert |
|---|---|
| Modell | Kokoro-82M (ONNX, misaki G2P), lokal |
| Stimme | `am_michael:0.5+am_puck:0.5` (Stilvektor-Mischung, keine Tonhöhenverschiebung) |
| Tempo | Ziel **225 WPM** über die Modellgeschwindigkeit (Kalibrierung: 1 Probelauf, dann skaliert); keine nachträgliche Beschleunigung |
| Satzbau | innere Satzenden werden zu Kommas gelesen (`emphasis.flow_punctuation`): kein Absenken an jedem Punkt |
| Betonung | `emphasis.analyze` → misaki-Markup: Funktionswörter `(-2)`, schwache Inhaltswörter `(-1)`; Fokus pro Satzteil (Kontrast > Story-Schlüsselwort > Überraschung > neue Info) |
| Pausen | nach der Synthese gekürzt (`rapid.tighten`): Satz-/Teilsatzgrenzen 0,11 s, Phrasen 0,07 s; nur die Mitte einer Pause wird entfernt (30 ms Schutz an Wortkanten, 8 ms Crossfade); Pausen < 0,12 s bleiben unangetastet |
| Ränder | Sprache ab 0 s, Ende 0,06 s nach dem letzten hörbaren Frame; Video-`tail` 0,3 s |
| Wortzeiten | jede Kürzung wird auf die Wortzeiten umgerechnet (`TightenReport.remap`) → Untertitel und Regie bleiben synchron |

**Gemessen auf Lucas PC (night_chase_v1, 80 Wörter):** 226,2 WPM, 21,2 s, Sprachanteil 0,938,
Pausen > 0,2 s: 0, längste Pause 0,12 s, Stille am Anfang/Ende 0,0 s, Tonhöhe 110,6 Hz, keine Übersteuerung.
Voice-Lab-Messung K4: WER 0,025 (faster-whisper), Satzend-Absenkung 1,8 Halbtöne.

## Zielwerte (Lucas Vorgabe)
* Satzübergänge 50–150 ms, Pausen zwischen Satzteilen < 100 ms, keine unbeabsichtigte Pause > 200 ms
* Sprachanteil ≈ 95 %, Sprechbeginn bei 0 s, Videoende direkt nach dem letzten Wort
* Keine langen dramatischen Pausen vor Enthüllungen, keine Stille zwischen Szenen
* Drehbuch für gesprochene Sprache: zusammenhängende Sätze mit natürlichen Verbindungswörtern
  (so, and, but, until, because), keine Schachtelsätze, keine Füllwörter

## Grenzen
* Claude kann nicht hören. Zahlen messen Tempo und Pausen, nicht Natürlichkeit; das Urteil ist Lucas.
* misaki kann ein Wort mit Primärbetonung nicht zusätzlich anheben: Fokus wirkt nur, indem konkurrierende
  Wörter abgesenkt werden.
* Kokoro liest maximal ~510 Phonem-Token pro Aufruf; längere Sätze werden an Kommas geteilt.
* Bei 225 WPM braucht ein 25–32-s-Video etwa 95–120 Wörter (`world_engine.WORDS_PER_SECOND = 3.75`).

## Werkzeuge
* `tools/voice_lab/run.py` (+ `variants.json`, `setup_engines.bat`, `gen_qwen.py`, `gen_chatterbox.py`):
  Varianten als WAV + Bericht (Modell, Stimme, Einstellungen, WPM, Dauer, Pausen, längste Pause,
  Betonungssteuerung) und Tempoleiter 180–240 WPM.
* `tools/voice_pauses.py`, `tools/voice_compare.py` (Profil 1, historisch).

## Mikropausen V5 (2026-12-09, gleiche Stimme K4 – nur Pausen)
Lucas Zielwerte für die **gesamte hörbare Pause** an jeder Grenze (`tts/rapid.py PAUSE_TARGETS`,
`[tts] adaptive_pauses = true`, `pause_targets` in `config/default.toml`):

| Grenze | Ziel | Erkennung (`classify_boundaries`) |
|---|---|---|
| Komma | ~100 ms | „,“ |
| Komma vor stärkerem Übergang | ~150 ms | „,“ + Verbindungswort (so, but, because, until, and then …) |
| Satzende | 150–200 ms (175) | „.“ innerhalb derselben Phase |
| neuer Gedanke | 200–250 ms (225) | „.“ und der nächste Beat hat eine andere Phase |
| Enthüllung | max. ~300 ms (280) | „…“, „:“, Gedankenstrich |
| Szenenwechsel | keine Extra-Pause | – |

`adapt_pauses` misst die echte Stille im WAV: zu lange Pausen werden in der Mitte gekürzt
(Crossfade), zu kurze werden mit Stille aufgefüllt – aber nur, wenn die TTS nicht schon genug pausiert
(Toleranz 20 ms). Wortkanten werden auf die echte Pause gelegt (Kokoros Wortzeiten lagen bis 0,2 s
daneben), damit Captions exakt starten. Ein Beat kann `pause_before` setzen. Bericht:
`words.json["pause_report"]` (Soll/Ist je Grenze). Ozean-Video: alle Grenzen im Ziel.
