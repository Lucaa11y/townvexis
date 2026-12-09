# Black pixel artifacts (fixed 2026-12-09)

## Symptom
Many small black/dark dots in some scenes of the rendered videos (Battle Pass v1/v2), changing from frame
to frame: densest in interiors (nursery close-up, kitchen) and in shadowed street areas, almost none in
scenes without shadows.

## Cause (measured, not guessed)
EEVEE in Blender 5.3 computes soft shadows **stochastically per render sample** and relies on averaging
several TAA samples. The CPU build machine renders with `eevee_samples = 1` (`config/user.toml`), so no
averaging happens:
1. **Area lights** (fill light of every interior) trace their shadows with random rays over the lamp
   surface -> grain over the whole image (nursery close-up: 5,141 single-pixel specks per megapixel).
2. **Sun / point lights** with a size (sun angle 4 deg, point radius) plus the jittered shadow filter
   (`shadow_filter_radius` 1.0) and a half-resolution shadow map (`shadow_scale` 0.5) -> dithered,
   dotted penumbras under characters, trees, lamp posts (town shots: 300-750 specks/MP).

Ruled out by test renders of the same frames: Fast GI on/off (identical result), ray-traced reflections
(worse), more shadow rays (no change), materials/normals/procedural textures (low-frequency, no
pixel noise), z-fighting (the dots are not on coplanar faces and move with the shadows), **video
encoding** (the dots are already in the raw render JPEGs; the encoder only blurs them).
8 render samples also remove most dots, but double the render time and add motion-blur-like smearing.

## Fix (renderer, not a filter)
`inthistown/render/blender_scene.py`: `clean_shadow_mode()` + `deterministic_shadows()`; config
`[render] shadow_mode = "auto"` (auto = clean below 8 samples, "soft" = old behaviour, "clean" = force).
Clean mode: shadow filter radius 0, no shadow jitter, sun angle 0 and point radius 0 (hard, exact shadows),
area fill lights cast no shadows, shadow-map resolution >= 1.0, shadow pool 1 GB. Style, lighting,
resolution and 60 FPS unchanged; shadows get crisp edges (closer to the Roblox look); render time per
frame about the same.

## Verification (battle_pass_v2 timeline, 35 frames every 50 + 12 consecutive frames)
| Frames | before | after (specks/MP) |
|---|---|---|
| kitchen 148-151 | 6,962-7,649 | 0 |
| town street 838-841 | 653-679 | 162-185 (thin window-frame aliasing, checked by eye) |
| nursery 1598-1601 | 5,123-5,186 | 0-2 |
| whole timeline max / median | 11,476 / 183 | 166 / 3 |

Full-resolution crops (1080x1920, old final.mp4 vs new frame upscaled) checked by eye: grain on walls,
head and crib gone.

## Permanent QA
`qa.py speckle_scan()` checks ~40 raw render frames of every production (`/town` and `/world`):
"no black-pixel artifacts (speckle per MP)" fails above 600, warns above 300. Test: `tests/test_speckle.py`.
Videos rendered before the fix (battle_pass_v1/v2) still contain the artifacts until re-rendered.
