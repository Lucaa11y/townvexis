# Stilrichtlinie

## Geschichte (englischer Erzähltext)
* Erster Satz = Regel + Hook: „In this town, every time you sneeze, you teleport.“
* Die Regel ist **sichtbar** (Körper, Zahl, Etikett, Teleport) und **zählbar**; der Held **nutzt** sie.
* Pro Satz eine sichtbare Veränderung; kurze Sätze (≤ 16 Wörter), Alltagswörter (≤ 11 Buchstaben).
* Kein Bürgermeister, keine Verschwörung und kein Diebstahl als Kern (höchstens als Nebenfigur).
* Kein moralisches Schlusswort; das Ende dreht den Anfang um oder löst eine gelegte Spur ein.
* Nicht kopieren: veröffentlichte Regeln stehen in `ideas.PUBLISHED` und `docs/RESEARCH.md`.

## Bild
* Roblox-artige Blockfiguren, glatte Plastikmaterialien, helle Farben, weiches Innenlicht.
* Gesichter: aufgemalte Augen/Mund aus dem Atlas; Brillen sitzen auf den gemalten Augen.
* Orte sind dekoriert (keine leeren Kästen); der Ort muss zum Satz passen (Tresor = `vault`).
* Effekte: Funken/Puffs bei Verwandlung und Teleport (Teleport violett, Wachsen gelb,
  Schrumpfen hellblau), Geldregen, Warnungen, Meter, Countdown.

## Dichte Stadt (verbindlich für alle Außenszenen, seit 2026-12-08)
Die Stadt wirkt in jedem TownVexis-Video dicht bebaut, lebendig und zusammenhängend – wie eine echte
Roblox-Stadt, nicht wie einzelne Gebäude auf einer grünen Grundplatte. Umgesetzt im Umgebungsgenerator
`inthistown/world/citygen.py` (V5-Set `world/sets_v5.town`, alte Orte `world/locations.py`: city,
suburb, poor_district, park, playground über `citygen.surround`):
* Gebäude eng nebeneinander (Lücken 1,5–3 Studs), **jede Straße beidseitig bebaut**, mit Gehwegen,
  Bordsteinen und Straßenlaternen; Straßenraster aus Hauptstraße + Nebenstraßen.
* Mischung aus Einfamilienhäusern, Geschäften (Markisen, Schilder) und mehrstöckigen Blöcken
  (Dachaufbauten: Klimageräte, Wassertanks, Antennen); Billboards als Themen-Akzente.
* Boden ist Pflaster/Beton; Gras nur gezielt (Vorgärten, Rasen der Story, Parks).
* **Keine leeren Grundstücke**: alle freien Parzellen füllt `CityPlan.fill`; der Hintergrund wird mit
  Skyline-Reihen bebaut (`CityPlan.skyline`, vereinfachte LOD-Blöcke), die Stadt endet nie im Bild.
* Bäume, parkende Autos (Nebenstraßen, nicht auf Fahrspuren), Zäune, Hecken, Briefkästen, Hydranten.
* Leben: Passanten auf Gehwegen und Plätzen, fahrender Verkehr auf der Hauptstraße.
* Auch aus der Vogelperspektive keine großen Leerflächen: Messgröße `citygen.largest_gap` (größtes
  freies Bodenquadrat) ≤ 30 Studs in Stadtbereichen, Bebauungsdichte `citygen.density` ≥ 0,3 im
  Umfeld einer Straße; geprüft in `tests/test_city.py`.
* Übersichtlichkeit: Aktions- und Kamerazonen werden mit `CityPlan.keep_clear` freigehalten; die
  Story-Flächen (Rasen, Bauplatz, Platz) werden vor dem Auffüllen reserviert. Stil bleibt Roblox
  (abgerundete Blöcke, Plastikfarben), keine Fotorealistik.
* Kamerakorridore: Fliegt eine Kamera hoch über einen Block hinweg (z. B. Hook-Swoop), wird der Block
  mit `CityPlan.low_zone` markiert. Er bleibt bebaut, aber nur mit eingeschossigen Häusern, damit kein
  Hochhausdach die halbe Bildfläche füllt. Laternen stehen nicht auf dem Zebrastreifen bzw. der
  Heldenmarke.
* Story-bedingt leere Flächen (z. B. Bauplatz „LV 100 REQUIRED“) sind erlaubt, müssen aber von
  Bebauung umgeben sein.

## Bewegung und Kamera
* Kamerawechsel alle 1–2,5 s, ruhige Fahrten, Punch-ins auf betonte Wörter, kein Dauerwackeln.
* Kleine Änderung ≤ 1,5 s, deutliche ≤ 3 s, großes Highlight ≤ 6 s; in der ersten Sekunde passiert etwas.

## Ton
* Stimme natürlich, mittlere Lage; Musik nur instrumentaler Loop, 15–22 dB unter der Stimme.
* SFX nur, wenn im Bild etwas passiert (Teleport, Pop, Bass-Hit, Grab, Alarm …), nie zufällig.

## Untertitel (V5, seit 2026-12-09 für /town und /world)
* **Single Word Centered:** genau ein Wort, Mitte X 540 / Y 960, weiß, fett, schwarze Kontur, wichtige
  Wörter gelb, dezenter Pop ohne Drehung/Seitenbewegung, wortgenau. Details `docs/CAPTION_STANDARD.md`.
* Die Kamera lässt der Caption Platz: Gesichter nie im Band Y 850–1070.

## In This World (V5)
* Eigene Welt-Identität, keine großen leeren Flächen, Battle-Pass-Niveau: `docs/WORLD_VISUAL_STANDARD.md`.
