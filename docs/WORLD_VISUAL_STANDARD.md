# World Visual Standard V5 (/world)

Maßstab: `TownVexis\assets\vorlagen\in_this_town_battle_pass_v2_rapid_fire.mp4`
(Kontaktbogen: `docs/reference/battle_pass_v2/contact_sheet.jpg`). Stilisierte Roblox-Optik, keine
Fotorealistik, klassische Roblox-Gesichter, 1080 × 1920, native 30 FPS.

## 1. Keine großen leeren Flächen (höchste Priorität)
* Jede Welt hat eine eigene Identität (Architektur, Farben, Requisiten, Himmel), nicht nur eine
  umgefärbte Stadt. Beispiele: rollende Stadt (Räder, Motorturm), Nachtstadt (Laternen, Neon),
  Ozean-Himmel (Trichter auf jedem Dach, Docks, Netze, Wale im Himmel), schwimmende Welt (Inseln auf
  Fässern, Brücken, halb versunkene Türme).
* Städte immer mit `CityPlan` (street_front + fill + skyline) – nie einzelne Häuser auf einer Platte.
* Himmel ist Bildinhalt: Wolkendecken, Lebewesen, Risse, Wände, Licht.
* Messung: `tools/emptiness_check.py` (größte flache Fläche im unteren 70 %-Bereich, Warnung ab 25 %,
  Fehler ab 40 %) – QA-Status „human“: Testbilder werden trotzdem angesehen.

## 2. Battle-Pass-Niveau
Dichte, Sättigung, Requisiten im Vordergrund, sichtbare Bewegung in jeder Einstellung (Lebewesen,
Fahrzeuge, Partikel, Wasser), Game-UI-Tags an Objekten verankert, Kamerafahrten mit Punch-ins auf
Schlüsselwörtern.

## 3. Saubere Bilder
* Keine schwarzen Pixel: weiche Sonnenschatten mit 4 Strahlen / 16 Schritten + Jitter
  (`[render] shadow_rays/shadow_steps/shadow_jitter`, Ursache und Messung in `docs/RENDER_ARTIFACTS.md`).
* Riesige Himmelsflächen (Ozean, Wolkendecken) mit `noshadow` bauen, sonst liegt die Stadt im Schatten.
* QA: `tools/speckle_check.py` (Rauschanteil auf flachen Flächen, jedes 10. Bild; Warnung 0,4 %,
  Fehler 0,8 %).

## 4. Komposition mit zentrierter Caption
Siehe `docs/CAPTION_STANDARD.md`: Gesichter nie im Band Y 850–1070.

## 5. Bibliothek
* `world/world_sets.py` – rollende Stadt, Nachtstadt, Weltwände, Planet, rollendes Klassenzimmer.
* `world/ocean_sets.py` – `sky_city`, `floating_world`; Modelle: whale (Schwanz-Kindobjekt),
  shark (auch als Kurier), fish, fish_school, sky_ocean, cloud_deck, funnel_roof, water_tower,
  sky_tower (+ Dock), rope_net, sky_boat (Rotoren + Netz als Kindobjekte), steel_umbrella,
  crack_segment, waterfall, splash_ring, flood_plane, car_raft, house_raft, pontoon_road,
  floating_island.
* Teile können `alpha`, `glow`, `noshadow` tragen; Objekte sind Teile relativ zum Pivot mit
  Kanälen x y z rx ry rz sx sy sz vis aux und Eltern-Objekten.

## 6. Prüfung vor dem finalen Render
Ein Testbild pro Shot (`tools/director_preview.py output/<ID> --times …`), Kontaktbogen ansehen:
Story lesbar? leere Flächen? Battle-Pass-Niveau? Gesicht im Caption-Band? schwarze Punkte?
Erst dann der volle Render.
