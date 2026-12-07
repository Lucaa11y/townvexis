"""Regression tests for the face of the character generator (V3: vertical line through every face)."""
import math


def test_head_uv_has_no_squeezed_face_polygon():
    """No polygon of the head may stretch over a large part of the face decal: the old seam handling
    squeezed the whole face texture into the strip next to the face centre (the vertical line)."""
    import bpy  # noqa: F401  (bpy must be importable)
    from inthistown.render import blender_scene as B
    bm = B.head_bm()
    uv = bm.loops.layers.uv.active
    for f in bm.faces:
        us = [l[uv].uv[0] for l in f.loops]
        if all(u < -1 for u in us):
            continue                      # caps (outside the decal)
        if max(us) < 0 or min(us) > 1:
            continue                      # back of the head, outside the decal
        assert max(us) - min(us) < 0.1, us


def test_glasses_sit_on_the_painted_eyes():
    from inthistown.render import blender_scene as B
    ang = (0.66 - 0.5) * math.degrees(B.FACE_SPAN)
    # painted eye centre angle from the atlas layout
    assert abs(ang - 24) < 1.0
