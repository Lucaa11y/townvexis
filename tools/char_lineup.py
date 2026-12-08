"""Render a line-up of characters (V5 character QA): front view and a 3/4 close-up of each.

  .venv/bin/python tools/char_lineup.py out.jpg me me_baby mom dad [--morph 0.5] [--close]

--morph k: outfit transformation state (0 = normal, 1 = rich look fully revealed).
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import bpy  # noqa: E402
from mathutils import Vector, Euler  # noqa: E402

from inthistown.render import blender_scene as B  # noqa: E402
from inthistown.world.characters import resolve_cast  # noqa: E402
from inthistown.world.faces import build_atlases, STYLES, cell_offset, EYES, MOUTHS  # noqa: E402


def main():
    args = sys.argv[1:]
    out = Path(args.pop(0))
    morph = 0.0
    close = "--close" in args
    if "--morph" in args:
        i = args.index("--morph")
        morph = float(args[i + 1])
        del args[i:i + 2]
    ids = [a for a in args if not a.startswith("--")]
    fdir = ROOT / "cache" / "faces"
    for s in STYLES:
        build_atlases(s, fdir)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    B.setup_render(dict(width=1080, height=1920, fps=60, scale=0.5, engine="eevee", eevee_samples=8,
                        raytrace=False, shadow_scale=1.0, exposure=0.1))
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = (1600, 900) if not close else (1600, 900)
    coll = bpy.data.collections.new("C")
    sc.collection.children.link(coll)
    B.build_part({"t": "box", "s": [400, 400, 1], "p": [0, 0, -0.5], "c": "#7cc56b", "m": "grass"}, coll)
    B.build_part({"t": "box", "s": [400, 2, 60], "p": [0, 30, 20], "c": "#bfe3ff"}, coll)
    cast = resolve_cast([{"id": i} for i in ids], 1)
    n = len(cast)
    sp = 5.2
    for k, c in enumerate(cast):
        r = B.Rig(c["id"], c["look"], coll, fdir)
        x = (k - (n - 1) / 2) * sp
        r.root.location = (x, 0, 0)
        r.root.rotation_euler = (0, 0, math.radians(-18 if close else 0))
        ex, ey = cell_offset(EYES["neutral"])
        mx, my = cell_offset(MOUTHS["smile"])
        ins = 0.25 * B.CELL_INSET
        r.map_eyes.inputs["Location"].default_value = (ex + ins, ey + ins, 0)
        r.map_mouth.inputs["Location"].default_value = (mx + ins, my + ins, 0)
        r.set_morph(morph, morph, 0.0)
    w = bpy.data.worlds.new("W")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = B.hex2rgba("#9fd3ff")
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.9
    ld = bpy.data.lights.new("S", "SUN")
    ld.energy = 4.0
    ld.color = B.hex2rgba("#fff1d6")[:3]
    so = bpy.data.objects.new("S", ld)
    so.rotation_euler = Euler((math.radians(50), 0, math.radians(-30)))
    B.link(so)
    cd = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cd)
    B.link(cam)
    sc.camera = cam
    width = n * sp
    if close:
        cd.lens = 50
        dist = width * 1.25 + 4
        cam.location = (0, -dist, 5.6)
        tgt = Vector((0, 0, 5.2))
    else:
        cd.lens = 40
        dist = width * 0.95 + 6
        cam.location = (0, -dist, 5.0)
        tgt = Vector((0, 0, 3.4))
    cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
