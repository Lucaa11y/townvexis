# Render-Artefakte: schwarze Punkte (behoben 2026-12-09)

## Symptom (Luca)
Viele kleine schwarze Punkte, nur in manchen Frames/Szenen.

## Untersuchung (tatsächlich gemessen)
* `night_chase_v1` (fertiges Video) mit `tools/speckle_check.py` gescannt (jeder 30. Frame, volle Auflösung):
  Körnung bis **1,66 %** des Bildes, 7 von 43 Frames über der Warnschwelle 0,4 %. Die Punkte sitzen
  **in Schattenflächen** (Schatten unter der Garage, Baumschatten, Eigenschatten auf Autolack), nicht an Kanten.
* Dieselben Frames neu als **PNG** gerendert: Punkte identisch → **nicht** die Videokodierung / JPEG.
* Varianten an Frame 300 (`docs/render_artifacts/variants_frame300.png`, gleiche Szene):
  | Variante | Körnung | Ergebnis |
  |---|---|---|
  | aktuell (1 Schattenstrahl, 4 Schritte, 8 TAA-Samples) | 1,42 % | Punkte |
  | Raytracing aus | 1,43 % | Punkte → nicht Screen-Space-Raytracing |
  | Fast GI / AO aus | 1,44 % | Punkte → nicht Ambient Occlusion / GI |
  | 32 TAA-Samples | 0,16 % | weniger, aber Rauschen im Halbschatten bleibt, 4× teurer |
  | 4 Strahlen / 16 Schritte | 0,13 % | Standbild sauber, in Bewegung Reste im Halbschatten |
  | + **jittered soft shadows** | 0,14 % | **sauber in Folgeframes 301–303** (`shadow_dots_before_after.png`, untere Reihe) |
* Z-Fighting, Normalen und Transparenz geprüft: die Punkte folgen den Schattenumrissen, nicht Flächen-
  überlappungen; ohne Schatten (Licht von vorn) treten sie nicht auf.

## Ursache
EEVEE (Blender 5) berechnet weiche Sonnenschatten (Sonnenwinkel 4°) per Shadow-Map-Tracing. Mit nur
**1 Strahl / 4 Schritten** und ohne Jitter ist der Halbschatten pro Pixel ein Zufallsmuster, das in 8 TAA-
Samples nicht konvergiert → dunkle Salz-und-Pfeffer-Punkte in allen Schattenflächen, am stärksten auf
dunklen/blauen Flächen, auf Autolack und wenn die Kamera nah an großen Schatten ist.

## Fix (dauerhaft, `config/default.toml [render]`, `render/blender_scene.py`)
`shadow_rays = 4`, `shadow_steps = 16`, `shadow_jitter = true` (Sonne), `shadow_filter = 1.0`.
Kein Weichzeichner, kein Nachfilter; Stil, Licht, Auflösung, 60 FPS unverändert. Renderzeit pro Frame
etwa gleich (Messung: 3 Frames inkl. Laden 80 s mit Fix vs. 82 s ohne).

## Dauerhafte Kontrolle
* QA-Check „no black-dot / speckle render artefacts“ (`qa.py`): jeder 10. Frame in voller Auflösung,
  Warnung ab 0,4 %, Fehler ab 0,8 % (`tools/speckle_check.py grain`).
* Manuell: `python tools/speckle_check.py output/<ID>/final.mp4 --every 5 --json report.json`.
