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
| Pausen | **seit V6 adaptiv** (`pause_mode = "adaptive"`, `tts/pauses.py`, siehe unten); vorher `rapid.tighten` mit festen 0,11 s / 0,07 s |
| Ränder | Sprache ab 0 s, Ende 0,06 s nach dem letzten hörbaren Frame; Video-`tail` 0,3 s |
| Wortzeiten | jede Kürzung wird auf die Wortzeiten umgerechnet (`TightenReport.remap`) → Untertitel und Regie bleiben synchron |

**Gemessen auf Lucas PC (night_chase_v1, 80 Wörter):** 226,2 WPM, 21,2 s, Sprachanteil 0,938,
Pausen > 0,2 s: 0, längste Pause 0,12 s, Stille am Anfang/Ende 0,0 s, Tonhöhe 110,6 Hz, keine Übersteuerung.
Voice-Lab-Messung K4: WER 0,025 (faster-whisper), Satzend-Absenkung 1,8 Halbtöne.

## Adaptive Mikropausen (V6, verbindlich seit 2026-12-09)
Lucas Vorgabe: die K4-Stimme bleibt, nur der Rhythmus wird natürlicher. Jede Wortgrenze mit
Satzzeichen bekommt eine Zielpause; der Wert ist die **ganze hörbare Pause** (es wird nie etwas auf
eine vorhandene Pause aufgeschlagen, sondern auf den Zielwert gekürzt oder verlängert).

| Grenze | Ziel | Erkennung (`pauses.classify`) |
|---|---|---|
| Komma | 0,10 s | `,` `;` Gedankenstrich |
| Komma mit inhaltlichem Übergang | 0,15 s | Komma vor and/so/but/then/because/until/while/when/which/instead/including … ; `:` |
| Satzende | 0,17 s (Rahmen 0,15–0,20) | `.` `!` `?` |
| großer Gedankenwechsel | 0,22 s (Rahmen 0,20–0,25) | Satzende vor But/So/Then/When/Now/Suddenly/Instead/Until/Within/Finally … |
| Pointe / Enthüllung | 0,28 s, höchstens 0,30 s | Beat mit `"reveal": true` in der Story (Pause **vor** dem Beat) oder `…` |
| Szenenwechsel | keine Extra-Pause | Szenen schneiden auf Wörter, nicht auf Stille |

Ablauf (`pipeline._rapid_post`): Ränder trimmen → für jede Grenze die längste stille Strecke im
Kernbereich zwischen den Wörtern suchen (`_boundary_run`) → zu lang: Mitte herausschneiden (8 ms
Crossfade, Wortkanten bleiben) / zu kurz: Stille an der leisesten Stelle einfügen (4-ms-Rampen) →
Wortzeiten mit `PauseReport.remap` umrechnen → danach die echte Pause auf dem Ergebnis messen.
Tempo: `speech_wpm = 240` kalibriert die **Artikulationsrate ohne Pausen** (K4 gemessen 226 WPM ÷
0,94 Sprachanteil), damit die neuen Pausen das Video nicht verlangsamen. `words.json` enthält unter
`pauses` jede Grenze mit Klasse, Ziel und Messung; QA prüft: ≥ 90 % der Grenzen innerhalb ±40 ms,
längste Pause ≤ 0,33 s, Sprachanteil ≥ 0,85, Sprechbeginn bei 0 s.

Erste echte Messung (upgrade_parents_v1, Lucas PC): 23 von 24 Grenzen innerhalb ±40 ms, längste
Pause 0,29 s, 219 WPM über alles, Sprachanteil 0,879. Natürlichkeit kann Claude nicht hören.

## Zielwerte (Lucas Vorgabe bis V5, für Pausen durch V6 ersetzt)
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

**"I" never fully unstressed (2026-12-10):** the bare diphthong "I" (also I'm/I'll/I've/I'd) keeps misaki's own
stress (`emphasis.OWN_VOWEL`). Fully unstressed, Kokoro shortened it to ~55 ms and ASR lost 3 of 7 "I"s in
parents_spectate_v1; with the fix every "I" is 75-95 ms and ASR hears 7/7. Important for first-person scripts.

**Even flow (Luca 2026-12-10, v3 of parents_spectate):** "pauses after sentence ends are sometimes there and then he
starts talking very fast". Measured cause: `flow_punctuation` (periods read as commas) made Kokoro run 6 of 12
sentence ends together (native pause 0-0.09 s); the adaptive shaper then spliced silence into running speech,
so the next word started abruptly. Now `flow_punctuation = false` (only 2/12 ends need a small fill, all others
are natural pauses that get cut) and the classes are closer together: sentence 0.17, shift 0.20, reveal 0.22 s
(measured sentence-end pauses 0.165-0.235 s). Same K4 voice (am_michael:0.5+am_puck:0.5) and model speed.

**Binding standard since 2026-12-10 (Luca: "diese Stimme als Regel"):** the voice of `output/parents_spectate_v3`
(reference audio `output/parents_spectate_v3/voice.wav`) with the settings above is the default for every /town
and /world video. `tests/test_voice_standard.py` fails if any of these settings changes.
