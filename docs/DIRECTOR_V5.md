# Director V5 – hand-directed TownVexis films

Since the Battle Pass video (2026-12-08), a story can be *directed* by a script instead of the automatic
planner. The script writes a precise timeline: actor channels, world state, cameras, UI, VFX and SFX,
all synced to the real word times of the narration. The automatic planner (`plan/planner.py`) stays
in place for all stories without `"direction"`.

## Activating it
`data/stories/<id>.json` gets `"direction": "<script>"` → `inthistown/direct/scripts/<script>.py` with
`def direct(D)`. `pipeline.step_plan` calls `plan_directed(...)` instead of the planner. The code hash
contains `direct/*`, the script, `world/sets_v5.py`, `models_v5.py` and `props.py`, so `resume` replans
and re-renders only what changed.

```bash
.venv/bin/python -m inthistown produce --story data/stories/battle_pass.json --pid battle_pass_v1
.venv/bin/python -m inthistown resume battle_pass_v1
```

## Building blocks (`inthistown/direct/`)
| Module | Contents |
|---|---|
| `core.py` | `Curve` (keys + easing; **before the first key the default holds**, `"step"` = hard cut), `Track` |
| `actor.py` | `Actor` with 25 channels (x y z yaw lean twist head pitch/yaw/roll arms legs expression held pitch body head hover sweep reveal vis). `set/to/turn/pose/reset/expr/place/move/follow/osc/hop/shake`, interactions `reach_spot` + `reach` (hand on target, error measured) |
| `camera.py` | Shot kinds `static`, `dolly`, `zoom`, `orbit`, `track` with easing, shakes and punch-ins |
| `director.py` | `D.find(word, after=)` word times; `use_set`, `location/loc` (lighting moods, cross-fade), `show`, `shot`, `ui` (projection-anchored widgets), `sfx`, `emit` (particles), `glow`, `screen_point`, `obj_point`, `mow` (lawn cut by the mower deck), `spin_wheels` (wheels turn with distance), `bake` |

Important rules:
* Use `actor.reset(t)` at every scene start: pose and expression channels from the previous scene do
  not carry over.
* `pose(..., e="step")` for a hard cut, otherwise it blends over `dur`.
* For interactions, place the character with `reach_spot` (arm length) and then call `reach`; `bake()`
  measures the distance between hand and target (`plan_issues.txt`, Battle Pass: fridge 0.12, door
  handle 0.17 studs).
* World state lives in objects (`ObjState`): reveal, dissolve, wheels, mowed lawn, sign. It is
  consistent across shots because there is only ONE timeline.

## Game UI (`inthistown/ui_game.py`)
Widgets: `level_badge` (stacks automatically when it would overlap another badge), `lock_tag`, `xp_pop`,
`xp_bar`, `level_up`, `bp_panel` (`fit=True`: the whole track without scrolling), `purchase`,
`quest_board`, `toast`, `reward`, `countdown`, `season`, `reset`, `notify`, `tag`. Anchored widgets
follow a 3D point (`anchor=lambda t: actor.head(t)`). Subtitles move automatically when they would
collide with the UI.

## Preview tool
```bash
.venv/bin/python tools/director_preview.py output/<ID> --scale 0.35 --times 0.05 4.2 ...
.venv/bin/python tools/director_preview.py output/<ID> --scale 0.3 --range 13 16.5 --every 4 --clip --out x.mp4
```
It writes `preview/ui_XXXXX.jpg`, `sheet.jpg` and `plan_issues.txt` (interactions, shots with
visibility, rhythm). One frame takes about 5–7 s at scale 0.35, thanks to static batching in the
renderer.

## Dense city (binding)
See STYLE_GUIDE.md, "Dichte Stadt". Generator: `inthistown/world/citygen.py` (`CityPlan.street_front /
fill / skyline / keep_clear / low_zone`, `surround()` for the older locations, metrics `density` and
`largest_gap`, tests in `tests/test_city.py`).

## Render speed
`render/blender_scene.build_static` merges static parts per material and 120-stud tile. Before that,
the dense town needed 1–4 min per frame (one Blender object per part); now it takes about 5–7 s
(scale 0.35).
