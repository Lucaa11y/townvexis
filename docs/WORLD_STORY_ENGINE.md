# In This World – Story-Engine (Masterplan V2.0)

Eigenes kreatives Format neben „In This Town“, gleiche technische Pipeline. Ablauf: Skill `/world`
(`.claude/skills/world/SKILL.md`), Code `inthistown/story/world_engine.py`.

1. **Welt-Dossier** – 10 Fragen (`WORLD_QUESTIONS`: Mechanik, Menschen, Städte, Gesellschaft, Technik,
   Alltag, Gefahren, Lösungen, Absurdes, Ungleichgewicht), mindestens 9 beantwortet (`MIN_DOSSIER`).
2. **≥ 20 Konzepte** über 17 Muster (`WORLD_PATTERNS` W1–W17, zwischen Produktionen wechseln) →
   langweilige/generische raus → Top 5 Welten → Top 3 Geschichten → beste (`pick_top`).
3. **11 Kriterien** (`WORLD_WEIGHTS`): Originalität, Surrealität, Weltaufbau, Hook, Visuelles, Spannung,
   Humor, Überraschung, Eskalation, Ende, Retention. Redaktionelle Werte 0–10, Code misst nur Messbares.
4. **Anti-Generic-Filter** (`WORLD_GENERIC`: gewöhnlicher Krieg, Erklärvideo, austauschbarer Bösewicht,
   „rettet die Welt“, Cliffhanger, Traum-Ende) und **Austauschbarkeitstest** (`swap_share`).
5. **Struktur** (`REQUIRED_PHASES`): hook → event → twist → resolution; Retention-Plan siehe
   RETENTION_STRATEGY.md.
6. `python -m inthistown check-world data/stories/<id>.json` – harte Tore vor dem Rendern.
7. Regie: `inthistown/direct/scripts/<direction>.py`, Sets `inthistown/world/world_sets.py`
   (rollende Stadt, Nachtstadt, Wand aus Dunkelheit/Licht, Rover, Planet, rollendes Klassenzimmer).
8. Ausgabe: `tools/world_package.py output/<ID> --name <name> --dest <ordner>`.

Erste Geschichte: `data/stories/night_chase.json` („In this world, nighttime is chasing humanity“,
Muster W13, Dossier 10/10, Austauschbarkeit 0,89).

## V5 (2026-12-09, Masterprompt „WorldVexis Final Global V5“)
* Länge 45–55 s, hart max. 60 s (`[formats.world]`, `config.for_story`), /town unverändert 28–40 s.
* Pflicht-Struktur: 0–3 Hook · 3–12 Weltaufbau · 12–18 Alltag · 18–25 Auslöser · 25–35 Eskalation ·
  35–45 Wendung · 45–55 neue gemeinsame Welt. Retention-Momente und Tore: RETENTION_STRATEGY.md.
* Bilder: `docs/WORLD_VISUAL_STANDARD.md` (keine leeren Flächen, eigene Welt-Identität,
  Battle-Pass-Niveau). Captions: `docs/CAPTION_STANDARD.md`.
* Zweite Geschichte: `data/stories/ocean_sky.json` („In this world, the ocean is above the sky“,
  Muster W13, Dossier 10/10, Austauschbarkeit 0,79), Regie `direct/scripts/ocean_sky.py`,
  Sets `world/ocean_sets.py`.
