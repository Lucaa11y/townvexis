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
