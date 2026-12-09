# Retention-Strategie (In This World / In This Town)

## Zeitplan /world (Masterplan V5, 2026-12-09)
| Moment | spätestens | Code |
|---|---|---|
| Hook (Weltregel + Bild ab Sekunde 0) | 2 s | `RETENTION_TARGETS["hook"]` |
| erste Konsequenz | 8 s | `first_consequence` |
| Entwicklung | 14 s | `development` |
| großer Moment (Auslöser) | 25 s | `big_moment` |
| neue Frage | 30 s | `new_question` |
| Wendung | 45 s | `twist` |
| Auflösung | 58 s | `resolution` |

Länge /world: 45–55 s ideal, mindestens 40 s, hart maximal 60 s (`IDEAL_SECONDS`, `MIN_SECONDS`,
`MAX_SECONDS`, Konfig `[formats.world]`). /town bleibt 28–40 s (`[formats.town]`).
Zwischen zwei starken Momenten höchstens 12 s (`REHOOK_MAX_GAP`); `retention_check` meldet
`max_gap` und Durchhänger (`slumps`), `check-world` blockiert.

## Rhythmus V5 (verbindlich)
* alle 2–3 s eine sichtbare Veränderung (Schnitt, Aktion, Lebewesen, UI, Partikel)
* alle 4–7 s eine neue Information
* alle 8–12 s ein stärkerer Höhepunkt
* Story-Struktur /world: 0–3 Hook · 3–12 Weltaufbau · 12–18 Alltag · 18–25 Auslöser ·
  25–35 Eskalation · 35–45 Wendung · 45–55 neue gemeinsame Welt
* Gemessen in `plan_issues.txt` / Director-Dynamics: `max_gap_small_s`, `max_gap_notable_s`,
  `max_gap_highlight_s`, `avg_shot_s`.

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
