# Retention-Strategie (In This World / In This Town)

## Zeitplan (Masterplan V2.0)
| Moment | spätestens | Code |
|---|---|---|
| Hook (Weltregel + Bild) | 2 s | `RETENTION_TARGETS["hook"]` |
| erste Konsequenz | 8 s | `first_consequence` |
| Entwicklung | 14 s | `development` |
| großer Moment | 19,5 s | `big_moment` |
| neue Frage | 23,5 s | `new_question` |
| Auflösung | bis Videoende (25–32 s ideal, max. 40 s) | `resolution` |

Jede Story trägt `retention` (Liste mit `kind`, geplanter Zeit `t`, `at_word`, `what`).
`world_engine.retention_check` setzt die Momente nach der TTS auf die echten Wortzeiten
(`at_word`) und prüft die Grenzen; `check-world` blockiert vor dem Rendern.

## Rapid-Fire-Stimme und Retention
* Die Stimme liefert ohne Lücke neue Information (VOICE_PROFILE.md). Jede Information braucht ein
  sichtbares Bild: Regie-Skripte synchronisieren Schnitte, Aktionen, UI und SFX auf Wörter (`D.find`).
* Schneller Wechsel aus neuer Information → visueller Konsequenz → Überraschung → neuer Handlung →
  Eskalation → visuellem Höhepunkt. Keine Einstellung kürzer als ~1 s, wenn sie etwas erzählen soll
  (night_chase: eine 0,5-s-Fahrt durch die Dunkelheit wurde gestrichen).
* Keine künstliche Stille zwischen Szenen, keine Füllwörter, kein künstlich verlängertes Skript.

## Echte Statistiken
`python -m inthistown retention add <datei.json>` / `retention report`: speichert nur Zahlen, die Luca aus
YouTube Studio liefert (`data/retention/<video_id>.json`), und verknüpft die größten Abbrüche mit Shots
und Wörtern des Plans. Es werden nie Aufrufe oder Kurven erfunden.
