# Bekannte Einschränkungen (ehrlich, Stand V3)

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
