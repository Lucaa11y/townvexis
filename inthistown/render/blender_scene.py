"""Blender side of the renderer.

Run as:  python -m inthistown.render.blender_scene <scene.json> <anim.npz> <out_dir> [start end]

It builds the full scene described by scene.json (locations, characters,
effects), then renders frame by frame, applying the pre-computed animation
(characters, faces, camera, effects) from anim.npz.  Existing frames are
skipped, so a crashed render resumes where it stopped.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector, Euler, Matrix

ROOT = Path(__file__).resolve().parents[2]

# ============================================================== helpers


def hex2rgba(h, a=1.0):
    h = h.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    # sRGB -> linear
    f = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4  # noqa: E731
    return (f(r), f(g), f(b), a)


_MATS: dict = {}


def _node(nt, kind, loc=(0, 0)):
    n = nt.nodes.new(kind)
    n.location = loc
    return n


def material(color: str, kind: str = "plastic", glow: float = 1.0, alpha: float = 1.0):
    key = (color, kind, round(glow, 2), round(alpha, 2))
    if key in _MATS:
        return _MATS[key]
    m = bpy.data.materials.new(f"{kind}_{color}")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    out = nt.nodes.get("Material Output")
    col = hex2rgba(color)
    bsdf.inputs["Base Color"].default_value = col
    rough = {"plastic": 0.42, "wood": 0.62, "metal": 0.32, "glass": 0.05, "fabric": 0.92, "grass": 0.95,
             "concrete": 0.88, "brick": 0.85, "tile": 0.25, "water": 0.04, "gold": 0.22, "marble": 0.12,
             "asphalt": 0.95, "emit": 0.5, "neon": 0.4, "skin": 0.5}.get(kind, 0.5)
    bsdf.inputs["Roughness"].default_value = rough
    if kind in ("metal", "gold"):
        bsdf.inputs["Metallic"].default_value = 0.85 if kind == "metal" else 0.55
    if kind == "gold":
        # V5: readable gold also without a reflective environment (a fully metallic gold went olive)
        bsdf.inputs["Emission Color"].default_value = col
        bsdf.inputs["Emission Strength"].default_value = 0.18
    if kind in ("wood", "grass", "concrete", "asphalt", "marble", "fabric", "brick", "tile"):
        # subtle procedural variation so large surfaces don't look flat/sterile
        tc = _node(nt, "ShaderNodeTexCoord", (-900, 0))
        if kind == "brick":
            tex = _node(nt, "ShaderNodeTexBrick", (-700, 0))
            tex.inputs["Scale"].default_value = 0.35
            tex.inputs["Color1"].default_value = col
            tex.inputs["Color2"].default_value = tuple(c * 0.8 for c in col[:3]) + (1,)
            tex.inputs["Mortar"].default_value = tuple(min(1, c * 1.4 + 0.05) for c in col[:3]) + (1,)
            nt.links.new(tc.outputs["Object"], tex.inputs["Vector"])
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        elif kind == "tile":
            tex = _node(nt, "ShaderNodeTexChecker", (-700, 0))
            tex.inputs["Scale"].default_value = 0.25
            tex.inputs["Color1"].default_value = col
            tex.inputs["Color2"].default_value = tuple(c * 0.88 for c in col[:3]) + (1,)
            nt.links.new(tc.outputs["Generated"] if False else tc.outputs["Object"], tex.inputs["Vector"])
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        else:
            noise = _node(nt, "ShaderNodeTexNoise", (-700, 0))
            noise.inputs["Scale"].default_value = {"wood": 0.6, "grass": 0.12, "concrete": 0.3,
                                                   "asphalt": 0.9, "marble": 0.2, "fabric": 1.5}[kind]
            noise.inputs["Detail"].default_value = 3
            nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
            ramp = _node(nt, "ShaderNodeValToRGB", (-450, 0))
            ramp.color_ramp.elements[0].position = 0.3
            ramp.color_ramp.elements[1].position = 0.75
            dark = {"wood": 0.78, "grass": 0.82, "concrete": 0.86, "asphalt": 0.8, "marble": 0.93,
                    "fabric": 0.9}[kind]
            ramp.color_ramp.elements[0].color = tuple(c * dark for c in col[:3]) + (1,)
            ramp.color_ramp.elements[1].color = col
            nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
            nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    if kind in ("emit", "neon"):
        bsdf.inputs["Emission Color"].default_value = col
        bsdf.inputs["Emission Strength"].default_value = 2.5 * glow
    if kind == "water":
        bsdf.inputs["Emission Color"].default_value = col
        bsdf.inputs["Emission Strength"].default_value = 0.25
    if kind == "glass" or alpha < 1.0:
        a = 0.35 if kind == "glass" else alpha
        bsdf.inputs["Alpha"].default_value = a
        try:
            m.surface_render_method = "BLENDED"
        except Exception:
            m.blend_method = "BLEND"
        m.use_backface_culling = False
    _MATS[key] = m
    return m


def link(obj, coll=None):
    (coll or bpy.context.scene.collection).objects.link(obj)
    return obj


def mesh_obj(name, bm, mat=None, coll=None, smooth=False):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    if mat:
        ob.data.materials.append(mat)
    return link(ob, coll)


def bm_box(sx, sy, sz, bevel=0.06):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    b = min(bevel, sx * 0.3, sy * 0.3, sz * 0.3)
    if b > 0.005:
        bmesh.ops.bevel(bm, geom=bm.edges[:] + bm.verts[:], offset=b, segments=2, affect="EDGES",
                        profile=0.5)
    return bm


def bm_cyl(r, h, seg=24):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r, radius2=r, depth=h)
    return bm


def bm_sphere(r, u=18, v=12):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=r)
    return bm


def bm_hemi(r, seg=48):
    """Half sphere: the x >= 0 half of a UV sphere, closed with a flat cap at x = 0."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(12, seg // 2), radius=r)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0),
                           plane_no=(1, 0, 0), clear_inner=True)
    edges = [e for e in bm.edges if e.is_boundary]
    if edges:
        bmesh.ops.holes_fill(bm, edges=edges)
    for f in bm.faces:
        f.smooth = True
    return bm


def bm_wedge(sx, sy, sz):
    """Triangular prism: full height at +y side, sloping down to -y."""
    bm = bmesh.new()
    x, y, z = sx / 2, sy / 2, sz / 2
    v = [bm.verts.new(p) for p in ((-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z), (-x, y, z), (x, y, z))]
    for f in ((0, 1, 2, 3), (0, 3, 4), (1, 5, 2), (3, 2, 5, 4), (0, 4, 5, 1)):
        bm.faces.new([v[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


_FONT = None


def font():
    global _FONT
    if _FONT is None:
        _FONT = bpy.data.fonts.load(str(ROOT / "assets/fonts/Inter-Black.otf"))
    return _FONT


def text_obj(name, body, size, mat, coll=None, extrude=0.05, offset=0.0):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.font = font()
    cu.size = size
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.extrude = extrude
    cu.offset = offset
    ob = bpy.data.objects.new(name, cu)
    ob.data.materials.append(mat)
    return link(ob, coll)


def place_obj(ob, p, rot=None):
    ob.location = p
    if rot:
        ob.rotation_euler = Euler([math.radians(a) for a in rot], "XYZ")


# ============================================================== world build


def build_part(part, coll):
    t = part["t"]
    mat = material(part["c"], part.get("m", "plastic"), part.get("glow", 1.0), part.get("alpha", 1.0))
    name = part.get("tag", t)
    if t == "box":
        ob = mesh_obj(name, bm_box(*part["s"], bevel=part.get("bevel", 0.07)), mat, coll)
    elif t == "cyl":
        ob = mesh_obj(name, bm_cyl(part["r"], part["h"], 28 if part["r"] > 1.5 else 18), mat, coll, smooth=False)
    elif t == "sphere":
        ob = mesh_obj(name, bm_sphere(part["r"]), mat, coll, smooth=True)
    elif t == "wedge":
        ob = mesh_obj(name, bm_wedge(*part["s"]), mat, coll)
    elif t == "text":
        ob = text_obj(name, part["body"], part["size"], mat, coll, extrude=0.05)
    elif t == "plane":
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
        bmesh.ops.scale(bm, vec=(part["s"][0], part["s"][1], 1), verts=bm.verts)
        ob = mesh_obj(name, bm, mat, coll)
    else:
        return None
    place_obj(ob, part["p"], part.get("rot"))
    return ob


def _part_bm(part):
    """bmesh of one primitive in WORLD space (None for text / unknown)."""
    t = part["t"]
    if t == "box":
        bm = bm_box(*part["s"], bevel=part.get("bevel", 0.07))
    elif t == "cyl":
        bm = bm_cyl(part["r"], part["h"], part.get("seg") or (28 if part["r"] > 1.5 else 18))
    elif t == "sphere":
        sg = part.get("seg")
        bm = bm_sphere(part["r"], sg, max(8, sg // 2)) if sg else bm_sphere(part["r"])
        for f in bm.faces:
            f.smooth = True
    elif t == "wedge":
        bm = bm_wedge(*part["s"])
    elif t == "plane":
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
        bmesh.ops.scale(bm, vec=(part["s"][0], part["s"][1], 1), verts=bm.verts)
    elif t == "hemi":                     # V6: half sphere (x >= 0 half), planets / domes / day-night shells
        bm = bm_hemi(part["r"], part.get("seg", 48))
    else:
        return None
    if part.get("sc"):                    # V6: non-uniform scale (ellipsoids, flattened rocks, tapered towers)
        bmesh.ops.scale(bm, vec=tuple(part["sc"]), verts=bm.verts)
    M = Matrix.Translation(part["p"])
    if part.get("rot"):
        M = M @ Euler([math.radians(a) for a in part["rot"]], "XYZ").to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=M, verts=bm.verts)
    return bm


STATIC_TILE = 120.0


def build_static(parts, coll, tile=True):
    """V5 static batching: all static primitives of a location are merged into ONE mesh per material
    and 120-stud tile (dense cities have >10,000 parts; one object each made a frame ~15x slower).
    Text stays a separate curve object.  Looks identical: same primitives, same materials."""
    groups = {}
    objs = []
    for part in parts:
        if part["t"] == "text":
            ob = build_part(part, coll)
            if ob is not None:
                objs.append(ob)
            continue
        mat = material(part["c"], part.get("m", "plastic"), part.get("glow", 1.0), part.get("alpha", 1.0))
        key = (mat.name, int(part["p"][0] // STATIC_TILE), int(part["p"][1] // STATIC_TILE)) if tile else \
            (mat.name, 0, 0)
        groups.setdefault(key, (mat, []))[1].append(part)
    for (mname, tx, ty), (mat, plist) in groups.items():
        me = bpy.data.meshes.new(f"static_{mname}_{tx}_{ty}")
        acc = bmesh.new()
        for part in plist:
            bm = _part_bm(part)
            if bm is None:
                continue
            tmp = bpy.data.meshes.new("tmp")
            bm.to_mesh(tmp)
            bm.free()
            acc.from_mesh(tmp)
            bpy.data.meshes.remove(tmp)
        acc.to_mesh(me)
        acc.free()
        ob = bpy.data.objects.new(me.name, me)
        ob.data.materials.append(mat)
        link(ob, coll)
        objs.append(ob)
    return objs


def build_world(world):
    w = bpy.context.scene.world or bpy.data.worlds.new("World")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = _node(nt, "ShaderNodeOutputWorld", (400, 0))
    bg = _node(nt, "ShaderNodeBackground", (200, 0))
    tc = _node(nt, "ShaderNodeTexCoord", (-600, 0))
    sep = _node(nt, "ShaderNodeSeparateXYZ", (-400, 0))
    ramp = _node(nt, "ShaderNodeValToRGB", (-200, 0))
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = hex2rgba(world["horizon"])
    ramp.color_ramp.elements[1].position = 0.6
    ramp.color_ramp.elements[1].color = hex2rgba(world["top"])
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = world["strength"]
    nt.links.new(bg.outputs[0], out.inputs[0])
    return bg


def build_light(li, coll):
    kind = li["kind"].upper()
    ld = bpy.data.lights.new("L", kind)
    ld.color = hex2rgba(li["color"])[:3]
    ld.energy = li["energy"]
    if kind == "AREA":
        ld.size = li.get("size", 4)
    if kind == "POINT":
        ld.shadow_soft_size = li.get("radius", 0.5)
    ob = bpy.data.objects.new("L", ld)
    ob.location = li["p"]
    return link(ob, coll)


def build_sun(world, coll):
    s = world.get("sun")
    if not s:
        return None
    ld = bpy.data.lights.new("Sun", "SUN")
    ld.energy = s["energy"]
    ld.color = hex2rgba(s["color"])[:3]
    ld.angle = math.radians(3)
    ob = bpy.data.objects.new("Sun", ld)
    ob.rotation_euler = Euler([math.radians(a) for a in s["dir"]], "XYZ")
    return link(ob, coll)


# ============================================================== characters

HEAD_R, HEAD_H = 0.64, 1.25
FACE_SPAN = math.radians(150)
CELL_INSET = 0.02     # fraction of a 0.25 atlas cell kept free on each side


def head_bm(seg=40, rings=10):
    """Rounded cylinder head with a front-facing UV map for the face decal."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    verts = []
    zs = np.linspace(0, HEAD_H, rings + 1)
    for z in zs:
        # superellipse profile: rounded at top and bottom edges
        t = (z / HEAD_H) * 2 - 1
        rr = HEAD_R * (1 - abs(t) ** 6) ** (1 / 6) if abs(t) < 1 else HEAD_R * 0.55
        rr = max(rr, HEAD_R * 0.55)
        ring = []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            ring.append(bm.verts.new((math.sin(a) * rr, -math.cos(a) * rr, z)))
        verts.append(ring)
    top = bm.verts.new((0, 0, HEAD_H))
    bot = bm.verts.new((0, 0, 0))
    bm.verts.ensure_lookup_table()

    def ang(i):
        """angle of column i around the head, 0 = face centre, wrapped to (-pi, pi]"""
        a = 2 * math.pi * i / seg
        return a - 2 * math.pi if a > math.pi else a

    for k in range(rings):
        for i in range(seg):
            j = (i + 1) % seg
            f = bm.faces.new((verts[k][i], verts[k][j], verts[k + 1][j], verts[k + 1][i]))
            # u is computed per face from ONE continuous angle: the wrap (u jump) is at the back of
            # the head (a = pi), far outside the face decal. Before, the "seam fix" was applied to the
            # column next to the face centre and squeezed the whole face texture into one thin polygon:
            # the vertical line through every face.
            a0 = ang(i)
            a1 = a0 + 2 * math.pi / seg
            for loop, (aa, kk) in zip(f.loops, ((a0, k), (a1, k), (a1, k + 1), (a0, k + 1))):
                loop[uv].uv = (aa / FACE_SPAN + 0.5, zs[kk] / HEAD_H)
    for i in range(seg):
        j = (i + 1) % seg
        f = bm.faces.new((verts[-1][i], verts[-1][j], top))
        for loop in f.loops:
            loop[uv].uv = (-5, -5)
        f = bm.faces.new((verts[0][j], verts[0][i], bot))
        for loop in f.loops:
            loop[uv].uv = (-5, -5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def face_material(name, skin, eyes_png, mouth_png):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.5
    uvn = _node(nt, "ShaderNodeUVMap", (-1400, 0))
    sep = _node(nt, "ShaderNodeSeparateXYZ", (-1200, 300))
    nt.links.new(uvn.outputs["UV"], sep.inputs[0])
    # mask = inside [0,1]^2
    mask = None
    for comp, lo in (("X", True), ("X", False), ("Y", True), ("Y", False)):
        mn = _node(nt, "ShaderNodeMath", (-1000, 300))
        mn.operation = "GREATER_THAN" if lo else "LESS_THAN"
        mn.inputs[1].default_value = 0.0 if lo else 1.0
        nt.links.new(sep.outputs[comp], mn.inputs[0])
        if mask is None:
            mask = mn
        else:
            mul = _node(nt, "ShaderNodeMath", (-800, 300))
            mul.operation = "MULTIPLY"
            nt.links.new(mask.outputs[0], mul.inputs[0])
            nt.links.new(mn.outputs[0], mul.inputs[1])
            mask = mul
    color = _node(nt, "ShaderNodeRGB", (-600, 500))
    color.outputs[0].default_value = hex2rgba(skin)
    last = color.outputs[0]
    for i, (lbl, png) in enumerate((("Eyes", eyes_png), ("Mouth", mouth_png))):
        mp = _node(nt, "ShaderNodeMapping", (-1000, -300 * i))
        mp.name = "Map" + lbl
        # sample the cell with a small inset: linear filtering / mip maps must never pull in the
        # neighbouring expression of the 4x4 atlas (would show as stray lines at the face edge)
        mp.inputs["Scale"].default_value = (0.25 * (1 - 2 * CELL_INSET), 0.25 * (1 - 2 * CELL_INSET), 1)
        nt.links.new(uvn.outputs["UV"], mp.inputs["Vector"])
        tex = _node(nt, "ShaderNodeTexImage", (-800, -300 * i))
        tex.image = bpy.data.images.load(str(png), check_existing=True)
        tex.extension = "CLIP"
        tex.interpolation = "Linear"
        nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
        am = _node(nt, "ShaderNodeMath", (-500, -300 * i))
        am.operation = "MULTIPLY"
        nt.links.new(tex.outputs["Alpha"], am.inputs[0])
        nt.links.new(mask.outputs[0], am.inputs[1])
        mix = _node(nt, "ShaderNodeMix", (-300, -300 * i))
        mix.data_type = "RGBA"
        nt.links.new(am.outputs[0], mix.inputs["Factor"])
        nt.links.new(last, mix.inputs[6])
        nt.links.new(tex.outputs["Color"], mix.inputs[7])
        last = mix.outputs[2]
    nt.links.new(last, bsdf.inputs["Base Color"])
    return m


class Rig:
    """R6-style blocky character built from pivots (empties) and meshes."""

    def __init__(self, cid, look, coll, face_dir):
        self.id = cid
        self.look = look
        L = look
        # V5 proportions (baby / toddler bodies): torso, legs, arms and head are scaled separately
        pr = dict(torso=1.0, legs=1.0, arms=1.0, head=1.0, width=1.0)
        pr.update(L.get("proportions") or {})
        self.pr = pr
        lg, to, ar, wd = pr["legs"], pr["torso"], pr["arms"], pr["width"]
        self.root = self._empty(f"{cid}_root", None, (0, 0, 0))
        self.hip = self._empty(f"{cid}_hip", self.root, (0, 0, 2.0 * lg))
        self.neck = self._empty(f"{cid}_neck", self.hip, (0, 0, 2.0 * to))
        self.sh_l = self._empty(f"{cid}_shL", self.hip, (-1.5 * wd, 0, 1.8 * to))
        self.sh_r = self._empty(f"{cid}_shR", self.hip, (1.5 * wd, 0, 1.8 * to))
        self.leg_l = self._empty(f"{cid}_legL", self.root, (-0.5 * wd, 0, 2.0 * lg))
        self.leg_r = self._empty(f"{cid}_legR", self.root, (0.5 * wd, 0, 2.0 * lg))
        self.coll = coll
        self.meshes = []
        self._visible = True
        self.sweeps = []            # shader value nodes of the outfit transformation (world z threshold)
        self.reveal = []            # (object, order 0..1) parts of the alternative outfit that pop in
        alt = L.get("alt") or {}
        skin = material(L["skin"], "skin")
        cloth_kind = "fabric" if L["shirt_style"] in ("hoodie", "jacket", "sweater", "onesie") else "plastic"
        if alt:
            shirt = self._sweep_mat("shirt", L["shirt"], alt.get("shirt", L["shirt"]), cloth_kind)
            pants = self._sweep_mat("pants", L["pants"], alt.get("pants", L["pants"]), "plastic")
            shoes = self._sweep_mat("shoes", L.get("shoes", "#2d3436"), alt.get("shoes", L.get("shoes", "#2d3436")),
                                    "plastic")
        else:
            shirt = material(L["shirt"], cloth_kind)
            pants = material(L["pants"], "plastic")
            shoes = material(L.get("shoes", "#2d3436"), "plastic")
        self.shirt_mat, self.pants_mat = shirt, pants
        dark = material("#1d1d22")
        sole = material(L.get("sole", "#f5f6fa"))
        # torso (slightly tapered by a waist band so it does not read as a plain brick)
        self._m(bm_box(2.0 * wd, 1.0, 2.0 * to, 0.1), shirt, self.hip, (0, 0, 1.0 * to))
        # legs: pants, cuffs, sneakers with sole + toe cap
        shorts = L.get("pants_style") == "shorts"
        for leg in (self.leg_l, self.leg_r):
            lh = 1.65 * lg
            if shorts:
                self._m(bm_box(1.0, 1.02, lh * 0.45, 0.07), pants, leg, (0, 0, -lh * 0.22))
                self._m(bm_box(0.94, 0.94, lh * 0.56, 0.06), skin, leg, (0, 0, -lh * 0.7))
            else:
                self._m(bm_box(0.98, 1.0, lh, 0.07), pants, leg, (0, 0, -lh / 2))
                if L.get("pants_style") != "plain":
                    self._m(bm_box(1.0, 1.02, 0.12, 0.03), material(_shade(L["pants"], 0.78)), leg,
                            (0, 0, -lh + 0.1))
            zf = -2.0 * lg + 0.19
            if L.get("shoe_style", "sneaker") == "sneaker":
                self._m(bm_box(1.0, 1.1, 0.3, 0.09), shoes, leg, (0, -0.05, zf + 0.05))
                self._m(bm_box(1.04, 1.16, 0.12, 0.04), sole, leg, (0, -0.06, zf - 0.13))
                self._m(bm_box(0.7, 0.08, 0.06, 0.0), sole, leg, (0, -0.62, zf + 0.12))   # lace strip
            else:
                self._m(bm_box(1.0, 1.08, 0.38, 0.07), shoes, leg, (0, -0.04, zf))
        # arms: sleeve + cuff + hand (sizes scaled for small bodies)
        full_sleeve = L["shirt_style"] in ("hoodie", "suit", "police", "labcoat", "doctor", "jacket",
                                           "prisoner", "shirt_tie", "sweater", "onesie", "scrubs_long")
        no_sleeve = L["shirt_style"] in ("tank", "dress")
        self.hands = []
        for sh in (self.sh_l, self.sh_r):
            al = 2.0 * ar
            if no_sleeve:
                self._m(bm_box(0.98, 1.0, al, 0.08), skin, sh, (0, 0, -0.8 * ar))
            elif full_sleeve:
                self._m(bm_box(1.0, 1.0, 1.7 * ar, 0.08), shirt, sh, (0, 0, -0.65 * ar))
                self._m(bm_box(1.03, 1.03, 0.14, 0.04),
                        self._cmat("cuff", _shade(L["shirt"], 0.8), _shade(alt.get("shirt", L["shirt"]), 0.8)), sh,
                        (0, 0, -1.43 * ar))
                self.hands.append(self._m(bm_box(0.94, 0.94, 0.36 * ar, 0.08), skin, sh, (0, 0, -1.65 * ar)))
            else:
                self._m(bm_box(1.02, 1.02, 0.9 * ar, 0.08), shirt, sh, (0, 0, -0.15 * ar))
                self.hands.append(self._m(bm_box(0.96, 0.96, 1.16 * ar, 0.08), skin, sh, (0, 0, -1.2 * ar)))
        # belt with buckle
        if L["shirt_style"] not in ("dress", "onesie"):
            self._m(bm_box(2.04 * wd, 1.04, 0.18, 0.03), dark, self.hip, (0, 0, 0.08))
            self._m(bm_box(0.3, 0.06, 0.16, 0.02), material(L.get("buckle", "#c9ccd1"), "metal"), self.hip,
                    (0, -0.53, 0.08))
        # head
        from inthistown.world.faces import ATLAS_VERSION as _AV
        _fs = L.get("face", "classic")
        eyes, mouth = face_dir / f"face_{_fs}_{_AV}_eyes.png", face_dir / f"face_{_fs}_{_AV}_mouth.png"
        self.face_mat = face_material(f"{cid}_face", L["skin"], eyes, mouth)
        self.head = mesh_obj(f"{cid}_head", head_bm(), self.face_mat, coll, smooth=True)
        self.meshes.append(self.head)
        self.head.parent = self.neck
        self.head.location = (0, 0, 0.06)
        self._m(bm_cyl(0.42, 0.25, 16), skin, self.neck, (0, 0, 0.05))
        self._clothing_details(L, shirt)
        self._hair(L)
        self._hat(L)
        self._acc(L)
        if alt:
            self._alt_layer(L, alt)
        self.head_base = pr["head"]
        self.neck.scale = (self.head_base,) * 3
        s = L.get("scale", 1.0)
        self.root.scale = (s, s, s)
        self.held = {}
        self.map_eyes = self.face_mat.node_tree.nodes["MapEyes"]
        self.map_mouth = self.face_mat.node_tree.nodes["MapMouth"]
        if L.get("spectator"):
            self._ghostify(L["spectator"])

    # -- V7: spectator avatar (see-through body, glowing rim in the spectator colour, no shadow)
    def _ghostify(self, color, alpha=0.5):
        cache = {}
        col = hex2rgba(color)

        def ghost(m):
            if m.name in cache:
                return cache[m.name]
            g = m.copy()
            g.name = f"{self.id}_ghost_{m.name}"
            nt = g.node_tree
            bsdf = nt.nodes.get("Principled BSDF")
            # rim: facing ratio -> emission (silhouette edges glow, the body stays readable)
            lw = _node(nt, "ShaderNodeLayerWeight", (-700, -600))
            lw.inputs["Blend"].default_value = 0.42
            pw = _node(nt, "ShaderNodeMath", (-500, -600))
            pw.operation = "POWER"
            pw.inputs[1].default_value = 1.6
            nt.links.new(lw.outputs["Facing"], pw.inputs[0])
            sc = _node(nt, "ShaderNodeMath", (-350, -600))
            sc.operation = "MULTIPLY_ADD"
            sc.inputs[1].default_value = 4.5
            sc.inputs[2].default_value = 0.45
            nt.links.new(pw.outputs[0], sc.inputs[0])
            for ln in list(bsdf.inputs["Emission Strength"].links) + list(bsdf.inputs["Emission Color"].links):
                nt.links.remove(ln)
            bsdf.inputs["Emission Color"].default_value = col
            nt.links.new(sc.outputs[0], bsdf.inputs["Emission Strength"])
            # alpha: more opaque at the rim so the outline reads as a solid glowing contour
            al = _node(nt, "ShaderNodeMath", (-350, -800))
            al.operation = "MULTIPLY_ADD"
            al.inputs[1].default_value = 0.45
            al.inputs[2].default_value = alpha
            nt.links.new(pw.outputs[0], al.inputs[0])
            mn = _node(nt, "ShaderNodeMath", (-200, -800))
            mn.operation = "MINIMUM"
            mn.inputs[1].default_value = 0.95
            nt.links.new(al.outputs[0], mn.inputs[0])
            for ln in list(bsdf.inputs["Alpha"].links):
                nt.links.remove(ln)
            nt.links.new(mn.outputs[0], bsdf.inputs["Alpha"])
            try:
                g.surface_render_method = "BLENDED"
            except Exception:
                g.blend_method = "BLEND"
            g.use_backface_culling = True
            for attr in ("use_transparency_overlap", "show_transparent_back"):
                try:
                    setattr(g, attr, False)
                except Exception:
                    pass
            try:
                g.use_transparent_shadow = True
            except Exception:
                pass
            cache[m.name] = g
            return g

        for ob in self.meshes:
            for slot in ob.material_slots:
                if slot.material is not None:
                    slot.material = ghost(slot.material)
            try:
                ob.visible_shadow = False
            except Exception:
                pass
        self.face_mat = ghost(self.face_mat)
        self.head.material_slots[0].material = self.face_mat

    # -- V5: outfit transformation (a glowing band sweeps up the body and recolours the clothes)
    def _sweep_mat(self, part, col_a, col_b, kind):
        base_a = material(col_a, kind)
        m = base_a.copy()
        m.name = f"{self.id}_{part}_sweep"
        nt = m.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        geo = _node(nt, "ShaderNodeNewGeometry", (-1200, 400))
        sep = _node(nt, "ShaderNodeSeparateXYZ", (-1000, 400))
        nt.links.new(geo.outputs["Position"], sep.inputs[0])
        val = _node(nt, "ShaderNodeValue", (-1000, 200))
        val.name = "Sweep"
        val.outputs[0].default_value = -100.0
        lt = _node(nt, "ShaderNodeMath", (-800, 400))
        lt.operation = "LESS_THAN"
        nt.links.new(sep.outputs["Z"], lt.inputs[0])
        nt.links.new(val.outputs[0], lt.inputs[1])
        src = bsdf.inputs["Base Color"].links[0].from_socket if bsdf.inputs["Base Color"].is_linked else None
        mix = _node(nt, "ShaderNodeMix", (-300, 300))
        mix.data_type = "RGBA"
        nt.links.new(lt.outputs[0], mix.inputs["Factor"])
        if src is not None:
            nt.links.new(src, mix.inputs[6])
        else:
            mix.inputs[6].default_value = hex2rgba(col_a)
        mix.inputs[7].default_value = hex2rgba(col_b)
        nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        # glowing gold band around the threshold
        sub = _node(nt, "ShaderNodeMath", (-800, 100))
        sub.operation = "SUBTRACT"
        nt.links.new(sep.outputs["Z"], sub.inputs[0])
        nt.links.new(val.outputs[0], sub.inputs[1])
        ab = _node(nt, "ShaderNodeMath", (-650, 100))
        ab.operation = "ABSOLUTE"
        nt.links.new(sub.outputs[0], ab.inputs[0])
        band = _node(nt, "ShaderNodeMath", (-500, 100))
        band.operation = "LESS_THAN"
        band.inputs[1].default_value = 0.22
        nt.links.new(ab.outputs[0], band.inputs[0])
        em = _node(nt, "ShaderNodeMath", (-350, 100))
        em.operation = "MULTIPLY"
        em.inputs[1].default_value = 6.0
        nt.links.new(band.outputs[0], em.inputs[0])
        bsdf.inputs["Emission Color"].default_value = hex2rgba("#ffd34d")
        nt.links.new(em.outputs[0], bsdf.inputs["Emission Strength"])
        self.sweeps.append(val)
        return m

    def _cmat(self, part, col_a, col_b, kind="plastic"):
        """Plain material, or a sweep material when the character has an alternative outfit."""
        if self.look.get("alt") and col_b and col_b != col_a:
            return self._sweep_mat(part, col_a, col_b, kind)
        return material(col_a, kind)

    def _alt_layer(self, L, alt):
        """Parts of the alternative outfit (rich look): hidden at first, they pop in one after another."""
        N, H = self.neck, self.hip
        gold = material("#f5c542", "gold")
        items = alt.get("acc", [])
        n = max(1, len(items))
        for i, a in enumerate(items):
            before = len(self.meshes)
            if a == "lapels":
                lc = material(_shade(alt.get("shirt", L["shirt"]), 0.7))
                for sgn in (-1, 1):
                    self._m(bm_box(0.42, 0.08, 1.5, 0.04), lc, H, (sgn * 0.42, -0.54, 1.25), rot=(0, sgn * 14, 0))
                self._m(bm_box(0.5, 0.06, 1.2, 0.02), material("#f5f6fa"), H, (0, -0.52, 1.35))
                for z in (0.6, 1.0):
                    self._m(bm_cyl(0.08, 0.06, 10), gold, H, (0.22, -0.58, z), rot=(90, 0, 0))
                if L["shirt_style"] not in ("hoodie", "suit", "jacket", "sweater", "shirt_tie", "doctor"):
                    # short sleeves get long jacket sleeves (only the hand stays skin)
                    sc_ = material(alt.get("shirt", L["shirt"]))
                    for sh in (self.sh_l, self.sh_r):
                        self._m(bm_box(1.05, 1.05, 0.95 * self.pr["arms"], 0.07), sc_, sh,
                                (0, 0, -1.0 * self.pr["arms"]))
            elif a == "gold_chain":
                for k in range(9):
                    t = (k - 4) / 4
                    self._m(bm_box(0.2, 0.08, 0.2, 0.05), gold, H, (t * 0.62, -0.55, 1.86 - (1 - t * t) * 0.7))
                self._m(bm_cyl(0.22, 0.08, 16), gold, H, (0, -0.58, 1.06), rot=(90, 0, 0))
            elif a == "pearls":
                for k in range(11):
                    t = (k - 5) / 5
                    self._m(bm_sphere(0.09, 8, 6), material("#fbf7ee", "marble"), H,
                            (t * 0.6, -0.55, 1.9 - (1 - t * t) * 0.45), smooth=True)
            elif a in ("sunglasses_gold", "sunglasses"):
                self._glasses(gold_rim=a == "sunglasses_gold")
            elif a == "glasses_plain":                 # V6 strict dad: plain black reading glasses
                self._glasses(sun=False)
            elif a == "tie":                           # V6 strict dad: long necktie + white collar
                tc = material(alt.get("tie", "#b3202a"))
                self._m(bm_box(0.62, 0.08, 0.22, 0.03), material("#f5f6fa"), H, (0, -0.53, 1.93))
                self._m(bm_box(0.24, 0.07, 0.2, 0.03), tc, H, (0, -0.57, 1.8))
                self._m(bm_box(0.3, 0.06, 1.05, 0.05), tc, H, (0, -0.57, 1.18))
            elif a == "watch":
                self._m(bm_box(1.0, 1.0, 0.18, 0.04), gold, self.sh_l, (0, 0, -1.42 * self.pr["arms"]))
            elif a == "earrings":
                for x in (-0.66, 0.66):
                    self._m(bm_sphere(0.1, 8, 6), gold, N, (x, -0.05, 0.4), smooth=True)
            elif a == "rings":
                for sh in (self.sh_l, self.sh_r):
                    self._m(bm_box(0.98, 0.98, 0.08, 0.02), gold, sh, (0, 0, -1.75 * self.pr["arms"]))
            elif a == "sun_hat":
                hc = material(alt.get("hat_color", "#f4e3c1"))
                top = 0.06 + HEAD_H
                self._m(bm_cyl(1.25, 0.06, 32), hc, N, (0, 0, top + 0.02))
                self._m(bm_cyl(0.7, 0.5, 28), hc, N, (0, 0, top + 0.27))
                self._m(bm_cyl(0.72, 0.14, 28), material("#111111"), N, (0, 0, top + 0.1))
            elif a == "fedora":
                hc = material(alt.get("hat_color", "#1e1e1e"))
                top = 0.06 + HEAD_H
                self._m(bm_cyl(1.05, 0.07, 32), hc, N, (0, 0, top + 0.03))
                self._m(bm_cyl(0.66, 0.6, 28), hc, N, (0, 0, top + 0.33))
                self._m(bm_cyl(0.68, 0.14, 28), gold, N, (0, 0, top + 0.12))
            elif a == "fur_collar":
                for k in range(10):
                    ang = k / 10 * 2 * math.pi
                    self._m(bm_sphere(0.26, 8, 6), material("#f3efe7", "fabric"), H,
                            (math.sin(ang) * 0.85, math.cos(ang) * 0.42, 1.95), smooth=True)
            for ob in self.meshes[before:]:
                self.reveal.append((ob, i / n))
                ob.hide_render = True

    def set_morph(self, sweep, reveal, root_z):
        """sweep 0..1: band position from the feet to above the head; reveal 0..1: alt parts pop in."""
        top = 7.2 * self.root.scale[2]          # approx. height of the head top above the feet
        z = root_z - 0.6 + sweep * (top + 1.2)
        if sweep <= 0.0:
            z = -1e4
        elif sweep >= 1.0:
            z = 1e4
        for v in self.sweeps:
            v.outputs[0].default_value = z
        for ob, order in self.reveal:
            k = (reveal - order) * 4.0
            if k <= 0 or not self._visible:
                ob.hide_render = True
                continue
            ob.hide_render = False
            # pop with overshoot
            kk = min(1.0, k)
            sc = 1.0 + 0.35 * math.sin(math.pi * kk) if kk < 1 else 1.0
            sc *= min(1.0, k * 3)
            ob.scale = (sc, sc, sc)

    def set_visible(self, vis):
        if vis == self._visible:
            return
        self._visible = vis
        rev = {ob for ob, _ in self.reveal}
        for ob in self.meshes:
            if ob in rev:
                if not vis:
                    ob.hide_render = True
                continue
            ob.hide_render = not vis
        for ob in self.held.values():
            if not vis:
                ob.hide_render = True
                for c in ob.children:
                    c.hide_render = True

    def _glasses(self, sun=True, gold_rim=False):
        from inthistown.world.faces import EYE_DX, EYE_V
        N = self.neck
        ang = EYE_DX * math.degrees(FACE_SPAN)
        zc = 0.06 + HEAD_H * EYE_V
        R = HEAD_R + 0.045
        lens_w, lens_h = 0.4, 0.34
        rim = material("#f5c542", "gold") if gold_rim else material("#141418")
        for sgn in (-1, 1):
            t = math.radians(ang * sgn)
            pos = (math.sin(t) * R, -math.cos(t) * R, zc)
            if sun:
                self._m(bm_box(lens_w, 0.05, lens_h, 0.06), material("#101014", "plastic"), N,
                        pos, rot=(0, 0, ang * sgn))
                self._m(bm_box(lens_w + 0.08, 0.04, 0.06, 0.0), rim, N, (pos[0], pos[1] - 0.01, zc + lens_h / 2),
                        rot=(0, 0, ang * sgn))
            else:
                for (sx, sz, ox, oz) in ((lens_w, 0.05, 0, lens_h / 2), (lens_w, 0.05, 0, -lens_h / 2),
                                         (0.05, lens_h, -lens_w / 2, 0), (0.05, lens_h, lens_w / 2, 0)):
                    ob = self._m(bm_box(sx, 0.05, sz, 0.0), rim, N, pos, rot=(0, 0, ang * sgn))
                    ob.location = (pos[0] + ox * math.cos(t), pos[1] + ox * math.sin(t), zc + oz)
        self._m(bm_box(0.24, 0.05, 0.05, 0.0), rim, N, (0, -R - 0.005, zc + 0.06))

    # -- building helpers
    def _empty(self, name, parent, loc):
        e = bpy.data.objects.new(name, None)
        e.empty_display_size = 0.2
        link(e)
        e.parent = parent
        e.location = loc
        e.rotation_mode = "XYZ"
        return e

    def _m(self, bm, mat, parent, loc, rot=None, smooth=False, name=None):
        ob = mesh_obj(name or f"{self.id}_part", bm, mat, self.coll, smooth=smooth)
        self.meshes.append(ob)
        ob.parent = parent
        ob.location = loc
        if rot:
            ob.rotation_euler = Euler([math.radians(a) for a in rot], "XYZ")
        return ob

    def _clothing_details(self, L, shirt_mat):
        st = L["shirt_style"]
        H = self.hip
        white, black = material("#f5f6fa"), material("#1d1d22")
        to, wd = self.pr["torso"], self.pr["width"]
        trim = self._cmat("trim", L.get("trim", _shade(L["shirt"], 0.72)),
                          _shade((L.get("alt") or {}).get("shirt", L["shirt"]), 0.72))
        # V5 geometric collars (visible depth instead of painted lines)
        if st in ("plain", "tshirt", "stripes", "jersey", "sweater", "onesie"):
            self._m(bm_cyl(0.56, 0.16, 20), trim, H, (0, 0, 2.0 * to - 0.02))
        if st == "polo":
            for sgn in (-1, 1):
                self._m(bm_wedge(0.5, 0.1, 0.42), trim, H, (sgn * 0.3, -0.5, 2.0 * to - 0.18),
                        rot=(90, 0, sgn * 18 + 180))
            for z in (1.55, 1.75):
                self._m(bm_cyl(0.05, 0.05, 8), white, H, (0, -0.53, z * to), rot=(90, 0, 0))
        if st in ("sweater", "tshirt", "plain", "jersey", "polo"):
            self._m(bm_box(2.06 * wd, 1.06, 0.16, 0.04), trim, H, (0, 0, 0.3))          # hem band
        if st == "onesie":
            self._m(bm_box(1.1 * wd, 0.07, 0.9 * to, 0.1), material(L.get("shirt2", "#ffffff")), H,
                    (0, -0.5, 0.95 * to))                                                # tummy patch
            for z in (0.35, 0.65, 0.95):
                self._m(bm_cyl(0.06, 0.05, 8), white, H, (0, -0.55, z * to * 1.6), rot=(90, 0, 0))
        if st == "scrubs":
            self._m(bm_wedge(0.7, 0.06, 0.6), material(_shade(L["shirt"], 0.7)), H, (0, -0.51, 1.7 * to),
                    rot=(90, 0, 180))
            self._m(bm_box(0.5, 0.06, 0.45, 0.03), material(_shade(L["shirt"], 0.85)), H, (-0.5, -0.52, 1.2 * to))
        if L.get("shirt2"):                                                              # colour block
            if st not in ("onesie",):
                c2 = material(L["shirt2"])
                self._m(bm_box(2.03 * wd, 1.03, 0.55 * to, 0.08), c2, H, (0, 0, 1.73 * to))
        pr_ = L.get("print")
        if pr_:
            # with an alternative outfit the print is swept to the new shirt colour (it disappears)
            self._print(pr_, L.get("print_color", "#ffffff"), H, 1.0 * to,
                        (L.get("alt") or {}).get("shirt"))
        if st == "stripes":
            stripe = material("#ffffff" if L["shirt"] not in ("#ecf0f1", "#ffffff") else "#2d3436")
            for z in (0.55, 1.0, 1.45):
                self._m(bm_box(2.04, 1.04, 0.16, 0.02), stripe, H, (0, 0, z))
        elif st == "hoodie":
            dk = material(_shade(L["shirt"], 0.8))
            self._m(bm_box(1.8, 0.5, 0.9, 0.15), dk, H, (0, 0.55, 1.85))     # hood on the back
            self._m(bm_box(1.2, 0.08, 0.55, 0.05), dk, H, (0, -0.52, 0.45))  # pocket
            for x in (-0.25, 0.25):
                self._m(bm_box(0.06, 0.05, 0.55, 0.0), white, H, (x, -0.53, 1.6))
        elif st in ("suit", "shirt_tie"):
            if st == "suit":
                self._m(bm_wedge(0.8, 0.06, 1.0), white, H, (0, -0.52, 1.5), rot=(90, 0, 180))
            tie = material("#c0392b" if L["shirt"] != "#c0392b" else "#2c3e50")
            self._m(bm_box(0.22, 0.06, 1.15, 0.02), tie, H, (0, -0.54, 1.25))
            self._m(bm_box(0.36, 0.07, 0.2, 0.02), tie, H, (0, -0.55, 1.86))
        elif st == "police":
            self._m(bm_box(0.35, 0.06, 0.4, 0.04), material("#f5c542", "gold"), H, (-0.5, -0.53, 1.45))
            self._m(bm_box(2.06, 1.06, 0.26, 0.03), black, H, (0, 0, 0.2))
            self._m(bm_box(0.5, 0.08, 0.12, 0.02), material("#c0392b"), H, (0.55, -0.53, 1.6))
        elif st in ("labcoat", "doctor"):
            coat = material("#f5f6fa")
            self._m(bm_box(2.08, 1.08, 1.0, 0.06), coat, self.root, (0, 0, 1.55))
            self._m(bm_box(0.5, 0.06, 1.2, 0.02), material("#74b9ff"), H, (0, -0.53, 1.2))
            if st == "doctor":
                self._m(bm_box(0.08, 0.06, 0.9, 0.0), black, H, (-0.35, -0.55, 1.35), rot=(0, 20, 0))
                self._m(bm_box(0.08, 0.06, 0.9, 0.0), black, H, (0.35, -0.55, 1.35), rot=(0, -20, 0))
        elif st == "prisoner":
            self._m(bm_box(1.0, 0.06, 0.5, 0.02), white, H, (0.35, -0.53, 1.45))
            t = text_obj(f"{self.id}_num", str(1000 + _stable(self.id) % 9000), 0.28, black, self.coll, 0.01)
            self.meshes.append(t)
            t.parent = H
            t.location = (0.35, -0.57, 1.45)
            t.rotation_euler = (math.radians(90), 0, 0)
        elif st == "dress":
            sk = material(L["shirt"])
            self._m(bm_box(2.3, 1.3, 1.0, 0.12), sk, self.root, (0, 0, 1.55))
            self._m(bm_box(2.06, 1.06, 0.14, 0.02), white, H, (0, 0, 0.12))
        elif st == "jersey":
            t = text_obj(f"{self.id}_num", str(L.get("number", 7 + _stable(self.id) % 90)), 0.8, white,
                         self.coll, 0.02)
            self.meshes.append(t)
            t.parent = H
            t.location = (0, -0.53, 1.0)
            t.rotation_euler = (math.radians(90), 0, 0)
        elif st == "vest":
            v = material(_shade(L["shirt"], 0.65))
            for x in (-0.6, 0.6):
                self._m(bm_box(0.75, 1.06, 1.85, 0.04), v, H, (x, 0, 1.0))
        elif st == "jacket":
            inner = material("#ecf0f1" if L["shirt"] in ("#2d3436", "#1e1e1e", "#34495e") else "#2d3436")
            self._m(bm_box(0.6, 0.06, 1.9, 0.02), inner, H, (0, -0.52, 1.0))
            for x in (-0.33, 0.33):
                self._m(bm_box(0.06, 0.07, 1.9, 0.0), material(_shade(L["shirt"], 0.7)), H, (x, -0.53, 1.0))

    def _print(self, kind, col, H, zc, alt_col=None):
        """Shirt print: small extruded emblem on the chest (geometric, not a texture)."""
        m = self._cmat("print", col, alt_col) if alt_col else material(col)
        y = -0.53
        if kind == "bolt":
            for (x, z, r) in ((0.08, 0.25, -25), (-0.05, 0.0, -65), (-0.12, -0.25, -25)):
                self._m(bm_box(0.18, 0.06, 0.42, 0.02), m, H, (x, y, zc + z), rot=(0, r, 0))
        elif kind == "star":
            for k in range(5):
                a = k / 5 * 360
                self._m(bm_box(0.14, 0.06, 0.5, 0.02), m, H, (0, y, zc), rot=(0, a, 0))
        elif kind == "heart":
            for sgn in (-1, 1):
                self._m(bm_sphere(0.18, 10, 8), m, H, (sgn * 0.14, y, zc + 0.08), smooth=True)
            self._m(bm_box(0.3, 0.06, 0.3, 0.02), m, H, (0, y, zc - 0.1), rot=(0, 45, 0))
        elif kind == "controller":
            self._m(bm_box(0.8, 0.07, 0.36, 0.12), m, H, (0, y, zc))
            for x in (-0.25, 0.25):
                self._m(bm_box(0.16, 0.06, 0.16, 0.04), material("#222428"), H, (x, y - 0.03, zc))
        elif kind == "smile":
            self._m(bm_cyl(0.32, 0.06, 20), m, H, (0, y, zc), rot=(90, 0, 0))
            for x in (-0.1, 0.1):
                self._m(bm_box(0.06, 0.04, 0.1, 0.0), material("#222428"), H, (x, y - 0.04, zc + 0.08))
            self._m(bm_box(0.24, 0.04, 0.05, 0.0), material("#222428"), H, (0, y - 0.04, zc - 0.1))
        elif kind == "flame":
            for k, (x, h) in enumerate(((-0.22, 0.4), (0, 0.6), (0.22, 0.45))):
                bm = bmesh.new()
                bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=0.16, radius2=0.0, depth=h)
                self._m(bm, m, H, (x, y, zc - 0.2 + h / 2), rot=(0, 0, 45))
        elif kind == "number":
            t = text_obj(f"{self.id}_print", str(self.look.get("number", 1)), 0.7, m, self.coll, 0.02)
            self.meshes.append(t)
            t.parent = H
            t.location = (0, y - 0.01, zc)
            t.rotation_euler = (math.radians(90), 0, 0)
        elif kind == "stripe":
            self._m(bm_box(2.04, 1.04, 0.22, 0.02), m, H, (0, 0, zc + 0.1))

    def _hair(self, L):
        st = L["hair"]
        if st == "bald":
            if L.get("age") == "elder":
                hm = material(L["hair_color"], "fabric")
                for x in (-0.62, 0.62):
                    self._m(bm_box(0.12, 0.6, 0.35, 0.05), hm, self.neck, (x, 0.1, 0.65))
            return
        hm = material(L["hair_color"], "plastic")
        N = self.neck
        top = 0.06 + HEAD_H
        if L.get("hat") in ("tophat", "police_hat", "cowboy", "hardhat", "beanie") and st not in ("long", "ponytail", "pigtails"):
            # hats cover most hair: just side hair
            self._m(bm_box(1.36, 1.1, 0.35, 0.12), hm, N, (0, 0.12, top - 0.25))
            return
        thick = 0.08 if st in ("buzz", "fade", "tuft") else 0.16
        cap = bm_cyl(HEAD_R + thick * 0.45, 0.22 + thick, 32)
        self._m(cap, hm, N, (0, 0.03, top - 0.02 + thick * 0.5), smooth=True)
        if st != "tuft":
            self._m(bm_box(1.36, 0.62, 0.95, 0.2), hm, N, (0, 0.4, top - 0.42), smooth=False)  # back of head
        if st == "spiky":
            for i, (x, y, rx, ry) in enumerate(((-0.42, -0.3, -35, -20), (0, -0.38, -40, 0), (0.42, -0.3, -35, 20),
                                                 (-0.3, 0.2, 10, -25), (0.3, 0.2, 10, 25), (0, 0.05, -5, 0))):
                bm = bmesh.new()
                bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=0.34, radius2=0.02, depth=0.75)
                self._m(bm, hm, N, (x, y, top + 0.3), rot=(rx, ry, 45))
        elif st == "side_part":
            self._m(bm_box(1.0, 0.5, 0.3, 0.12), hm, N, (-0.18, -0.36, top + 0.05), rot=(0, -8, 0))
        elif st in ("long", "ponytail", "pigtails", "bun", "fringe"):
            self._m(bm_box(1.3, 0.3, 0.26, 0.1), hm, N, (0, -0.52, top - 0.08))  # bangs
        if st == "long":
            self._m(bm_box(1.5, 0.6, 2.0, 0.2), hm, N, (0, 0.45, top - 1.15))
            for x in (-0.7, 0.7):
                self._m(bm_box(0.25, 0.9, 1.5, 0.1), hm, N, (x, 0.05, top - 0.95))
        elif st == "ponytail":
            self._m(bm_box(0.45, 0.45, 1.4, 0.2), hm, N, (0, 0.85, top - 0.6), rot=(-20, 0, 0))
        elif st == "pigtails":
            for x in (-0.85, 0.85):
                self._m(bm_sphere(0.36), hm, N, (x, 0.2, top - 0.45), smooth=True)
        elif st == "bun":
            self._m(bm_sphere(0.42), hm, N, (0, 0.3, top + 0.25), smooth=True)
        elif st == "curly":
            for i in range(10):
                a = i / 10 * 2 * math.pi
                self._m(bm_sphere(0.32, 10, 8), hm, N, (math.cos(a) * 0.55, math.sin(a) * 0.5 + 0.08, top + 0.05),
                        smooth=True)
            self._m(bm_sphere(0.45, 12, 8), hm, N, (0, 0.05, top + 0.25), smooth=True)
        elif st == "mohawk":
            self._m(bm_box(0.3, 1.2, 0.7, 0.1), hm, N, (0, 0.05, top + 0.35))
        elif st == "swoop":            # V5: fringe swept to one side, volume on top
            self._m(bm_box(1.2, 0.9, 0.36, 0.16), hm, N, (0.05, -0.08, top + 0.14), rot=(0, -6, 0))
            self._m(bm_wedge(1.0, 0.5, 0.42), hm, N, (-0.12, -0.52, top - 0.08), rot=(0, 0, 180))
        elif st == "fade":             # V5: short sides, flat top block
            self._m(bm_box(1.06, 1.06, 0.32, 0.12), hm, N, (0, 0.02, top + 0.12))
        elif st == "afro":
            self._m(bm_sphere(1.0, 20, 12), hm, N, (0, 0.12, top + 0.05), smooth=True)
        elif st == "slick":            # V5: slicked back, shiny
            self._m(bm_box(1.26, 1.2, 0.26, 0.12), material(L["hair_color"], "tile"), N,
                    (0, 0.12, top + 0.06))
        elif st == "bob":
            self._m(bm_box(1.48, 1.3, 1.05, 0.25), hm, N, (0, 0.12, top - 0.42))
            self._m(bm_box(1.3, 0.3, 0.26, 0.1), hm, N, (0, -0.55, top - 0.08))
        elif st == "tuft":             # V5: baby curl on top of the head (keeps the hair colour of the grown-up)
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.22, radius2=0.02, depth=0.55)
            self._m(bm, hm, N, (0.05, -0.15, top + 0.25), rot=(-30, 15, 0))
            bm = bmesh.new()
            bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.16, radius2=0.02, depth=0.4)
            self._m(bm, hm, N, (-0.18, -0.05, top + 0.18), rot=(-20, -25, 0))

    def _hat(self, L):
        h = L.get("hat")
        if not h:
            return
        N = self.neck
        top = 0.06 + HEAD_H
        hc = material(L.get("hat_color", "#2d3436"))
        if h == "cap":
            self._m(bm_cyl(HEAD_R + 0.08, 0.4, 32), hc, N, (0, 0, top + 0.12), smooth=True)
            self._m(bm_box(1.1, 0.75, 0.08, 0.03), hc, N, (0, -0.9, top - 0.02))
        elif h == "beanie":
            self._m(bm_cyl(HEAD_R + 0.1, 0.65, 32), hc, N, (0, 0.03, top + 0.05), smooth=True)
            self._m(bm_cyl(HEAD_R + 0.13, 0.2, 32), material(_shade(L.get("hat_color", "#2d3436"), 0.75)), N,
                    (0, 0.03, top - 0.2))
        elif h == "tophat":
            m = material("#141414")
            self._m(bm_cyl(1.0, 0.08, 32), m, N, (0, 0, top + 0.02))
            self._m(bm_cyl(0.6, 1.2, 32), m, N, (0, 0, top + 0.62))
            self._m(bm_cyl(0.61, 0.18, 32), material("#8e1b1b"), N, (0, 0, top + 0.18))
        elif h == "police_hat":
            m = material("#1b2a44")
            self._m(bm_cyl(HEAD_R + 0.12, 0.42, 32), m, N, (0, 0, top + 0.08))
            self._m(bm_cyl(0.82, 0.12, 32), m, N, (0, 0, top + 0.32))
            self._m(bm_box(1.0, 0.5, 0.06, 0.02), material("#111111"), N, (0, -0.78, top - 0.05))
            self._m(bm_box(0.28, 0.05, 0.28, 0.02), material("#f5c542", "gold"), N, (0, -0.78, top + 0.2))
        elif h == "crown":
            g = material("#f5c542", "gold")
            self._m(bm_cyl(0.62, 0.32, 24), g, N, (0, 0, top + 0.12))
            for i in range(6):
                a = i / 6 * 2 * math.pi
                bm = bmesh.new()
                bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=0.15, radius2=0, depth=0.35)
                self._m(bm, g, N, (math.sin(a) * 0.55, -math.cos(a) * 0.55, top + 0.45))
            self._m(bm_sphere(0.1), material("#e74c3c", "emit", 0.6), N, (0, -0.63, top + 0.12))
        elif h == "headphones":
            self._m(bm_box(1.5, 0.22, 0.2, 0.08), hc, N, (0, 0.0, top + 0.12))
            for x in (-0.72, 0.72):
                self._m(bm_cyl(0.32, 0.25, 18), material("#1d1d22"), N, (x, 0, top - 0.55), rot=(0, 90, 0))
        elif h == "hardhat":
            y = material("#f1c40f")
            self._m(bm_sphere(0.72, 20, 10), y, N, (0, 0, top - 0.05), smooth=True)
            self._m(bm_cyl(0.92, 0.07, 28), y, N, (0, -0.05, top - 0.05))
        elif h == "cowboy":
            b = material("#8b5a2b")
            self._m(bm_cyl(1.25, 0.08, 32), b, N, (0, 0, top + 0.02))
            self._m(bm_cyl(0.6, 0.7, 24), b, N, (0, 0, top + 0.35))

    def _acc(self, L):
        N, H = self.neck, self.hip
        black = material("#141418")
        white_m = material("#f5f6fa")
        for a in L.get("acc", []):
            if a in ("glasses", "sunglasses", "sunglasses_gold"):
                self._glasses(sun=a != "glasses", gold_rim=a == "sunglasses_gold")
                continue
            if a == "backpack":
                self._m(bm_box(1.6, 0.6, 1.6, 0.15), material(L.get("hat_color", "#c0392b")), H, (0, 0.78, 1.0))
            elif a == "chain":
                g = material("#f5c542", "gold")
                for i in range(7):
                    t = (i - 3) / 3
                    self._m(bm_box(0.16, 0.06, 0.16, 0.03), g, H, (t * 0.55, -0.53, 1.85 - (1 - t * t) * 0.55))
            elif a == "scarf":
                self._m(bm_cyl(0.62, 0.3, 20), material("#c0392b", "fabric"), N, (0, 0, 0.0))
            elif a == "mustache":
                self._m(bm_box(0.5, 0.06, 0.1, 0.03), material(L["hair_color"]), N, (0, -HEAD_R - 0.02, 0.06 + HEAD_H * 0.38))
            elif a == "beard":
                self._m(bm_box(0.9, 0.3, 0.38, 0.12), material(L["hair_color"]), N, (0, -0.45, 0.16))
            elif a == "pacifier":
                zc = 0.06 + HEAD_H * 0.3
                self._m(bm_cyl(0.2, 0.06, 16), material("#7fd3ff"), N, (0, -HEAD_R - 0.05, zc), rot=(90, 0, 0))
                self._m(bm_cyl(0.11, 0.12, 12), material("#f5f6fa"), N, (0, -HEAD_R - 0.12, zc), rot=(90, 0, 0))
            elif a == "bib":
                self._m(bm_cyl(0.7, 0.06, 24), material(L.get("bib", "#ffffff")), H,
                        (0, -0.38, 2.0 * self.pr["torso"] - 0.35), rot=(80, 0, 0))
            elif a == "lanyard":
                self._m(bm_box(0.06, 0.06, 0.9, 0.0), material("#2d6cdf"), H, (-0.2, -0.53, 1.55), rot=(0, -12, 0))
                self._m(bm_box(0.06, 0.06, 0.9, 0.0), material("#2d6cdf"), H, (0.2, -0.53, 1.55), rot=(0, 12, 0))
                self._m(bm_box(0.36, 0.05, 0.48, 0.03), white_m, H, (0, -0.55, 1.0))
            elif a == "stethoscope":
                for sgn in (-1, 1):
                    self._m(bm_box(0.07, 0.07, 0.8, 0.0), material("#2d3436"), H, (sgn * 0.3, -0.55, 1.55),
                            rot=(0, sgn * 20, 0))
                self._m(bm_cyl(0.13, 0.06, 12), material("#c9ccd1", "metal"), H, (0.3, -0.58, 1.05), rot=(90, 0, 0))
            elif a == "hair_bow":
                c = material(L.get("bow", "#ff6fa8"))
                top = 0.06 + HEAD_H
                self._m(bm_wedge(0.3, 0.12, 0.26), c, N, (-0.2, 0.3, top + 0.05), rot=(90, 0, 90))
                self._m(bm_wedge(0.3, 0.12, 0.26), c, N, (0.2, 0.3, top + 0.05), rot=(90, 0, -90))
            elif a == "headset":
                self._m(bm_box(1.5, 0.2, 0.18, 0.08), material("#222428"), N, (0, 0.0, 0.06 + HEAD_H + 0.1))
                for x in (-0.7, 0.7):
                    self._m(bm_cyl(0.3, 0.22, 18), material("#3ce0ff", "emit", 0.6), N, (x, 0, 0.75), rot=(0, 90, 0))
            elif a == "bowtie":
                r = material("#c0392b")
                self._m(bm_wedge(0.25, 0.08, 0.22), r, H, (-0.15, -0.53, 1.9), rot=(90, 0, 90))
                self._m(bm_wedge(0.25, 0.08, 0.22), r, H, (0.15, -0.53, 1.9), rot=(90, 0, -90))

    def add_held(self, kind):
        """Props held in the right hand; toggled per frame."""
        if kind in self.held:
            return self.held[kind]
        P = self.sh_r
        loc = (0, -0.25, -2.0)
        if kind == "phone":
            ob = self._m(bm_box(0.5, 0.08, 0.9, 0.05), material("#111111"), P, loc)
            self._m(bm_box(0.44, 0.02, 0.8, 0.0), material("#4aa3ff", "emit", 1.0), ob, (0, -0.05, 0))
        elif kind == "money":
            ob = self._m(bm_box(0.9, 0.45, 0.35, 0.03), material("#2ecc71"), P, (0, -0.35, -2.05))
            self._m(bm_box(0.92, 0.47, 0.1, 0.0), material("#f5f6fa"), ob, (0, 0, 0))
        elif kind == "card":
            ob = self._m(bm_box(0.75, 0.04, 0.5, 0.03), material("#f5c542", "gold"), P, loc)
        elif kind == "potion":
            ob = self._m(bm_cyl(0.25, 0.5, 14), material("#ff3df2", "emit", 2.0), P, (0, -0.35, -2.1))
            self._m(bm_cyl(0.1, 0.25, 10), material("#dff9fb", "glass"), ob, (0, 0, 0.35))
        elif kind == "key":
            ob = self._m(bm_box(0.12, 0.08, 0.7, 0.02), material("#f5c542", "gold"), P, loc)
            self._m(bm_cyl(0.2, 0.08, 14), material("#f5c542", "gold"), ob, (0, 0, 0.4), rot=(90, 0, 0))
        elif kind == "letter":
            ob = self._m(bm_box(0.8, 0.04, 0.55, 0.02), material("#f5f6fa"), P, loc)
            self._m(bm_box(0.15, 0.05, 0.15, 0.02), material("#c0392b"), ob, (0, -0.02, 0))
        elif kind == "coin":
            ob = self._m(bm_cyl(0.35, 0.08, 20), material("#f5c542", "gold"), P, loc, rot=(90, 0, 0))
        elif kind == "gift":
            ob = self._m(bm_box(0.8, 0.8, 0.8, 0.05), material("#e74c3c"), P, (0, -0.5, -2.1))
            self._m(bm_box(0.84, 0.18, 0.84, 0.0), material("#f1c40f"), ob, (0, 0, 0))
        elif kind == "clipboard":
            ob = self._m(bm_box(0.9, 0.08, 1.2, 0.03), material("#8d6e63", "wood"), P, (0, -0.3, -2.1))
            self._m(bm_box(0.75, 0.02, 0.95, 0.0), material("#ffffff"), ob, (0, -0.05, -0.05))
            self._m(bm_box(0.35, 0.06, 0.12, 0.0), material("#c9ccd1", "metal"), ob, (0, -0.05, 0.58))
        elif kind == "pencil":
            ob = self._m(bm_cyl(0.07, 0.9, 6), material("#ffd23f"), P, (0, -0.25, -2.1), rot=(70, 0, 0))
        elif kind == "watch":
            ob = self._m(bm_cyl(0.3, 0.1, 18), material("#3dd5ff", "emit", 1.5), P, loc, rot=(90, 0, 0))
        elif kind == "controller":        # V7: gamepad held in front of the body
            ob = self._m(bm_box(1.1, 0.5, 0.35, 0.15), material("#2d3436"), P, (0, -0.4, -2.1))
            for sx in (-0.45, 0.45):
                self._m(bm_box(0.4, 0.5, 0.45, 0.15), material("#2d3436"), ob, (sx, 0.05, -0.15))
            self._m(bm_box(0.5, 0.06, 0.08, 0.0), material("#3dd5ff", "emit", 2.0), ob, (0, -0.27, 0.05))
        elif kind == "pizza":             # V7: pizza slice (triangle: cheese, crust, pepperoni), held upright
            ob = self._m(bm_cyl(0.85, 0.14, 3), material("#f6c453"), P, (0, -0.45, -2.35), rot=(90, 0, 90))
            self._m(bm_box(1.45, 0.24, 0.26, 0.1), material("#d08a3a"), ob, (0.0, 0.0, 0.0))
            ob.children[0].location = (-0.42, 0.0, 0.0)
            ob.children[0].rotation_euler = Euler((0, 0, math.radians(90)), "XYZ")
            for (px, py) in ((0.05, 0.25), (0.05, -0.25), (0.4, 0.0)):
                self._m(bm_cyl(0.14, 0.05, 12), material("#c0392b"), ob, (px, py, 0.09))
        elif kind == "bottle":            # V6: baby bottle (milk, teat, ring)
            ob = self._m(bm_cyl(0.22, 0.75, 16), material("#f8fbff", "glass"), P, (0, -0.35, -2.1))
            self._m(bm_cyl(0.19, 0.55, 14), material("#fffdf2"), ob, (0, 0, -0.08))
            self._m(bm_cyl(0.24, 0.12, 16), material("#7fd3ff"), ob, (0, 0, 0.42))
            self._m(bm_cyl(0.1, 0.2, 10), material("#f3c98b"), ob, (0, 0, 0.58))
        else:  # generic glowing orb
            ob = self._m(bm_sphere(0.3), material("#fff23d", "emit", 2.0), P, (0, -0.35, -2.1), smooth=True)
        self.held[kind] = ob
        return ob


def _stable(s: str) -> int:
    """Process-independent hash (Python's hash() differs between render workers)."""
    import zlib
    return zlib.crc32(s.encode())


def _shade(hexc, k):
    h = hexc.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "#%02x%02x%02x" % (int(r * k), int(g * k), int(b * k))


# ============================================================== effects


def keep_label_in_frame(ob, cam_loc, anim, half_w, margin=0.9):
    """Slide a name label sideways so it is never cut by the frame edge (a half label like 'OR'
    reads as an error). Same field of view as the planner: vertical 36 mm sensor, 9:16."""
    tgt, lens = anim.get("cam_tgt"), anim.get("lens")
    if tgt is None or not lens:
        return
    fwd = tgt - cam_loc
    if fwd.length < 1e-6:
        return
    fwd.normalize()
    right = fwd.cross(Vector((0, 0, 1)))
    if right.length < 1e-6:
        return
    right.normalize()
    v = ob.location - cam_loc
    z = v.dot(fwd)
    if z <= 0.5:
        return
    x = v.dot(right)
    tan_h = math.tan(math.atan(18.0 / lens)) * 9 / 16
    limit = tan_h * z * margin - half_w
    if limit <= 0:
        ob.location = ob.location - right * x          # wider than the view: centre it
    elif abs(x) > limit:
        ob.location = ob.location + right * (math.copysign(limit, x) - x)


class FX:
    """3D effects. Positions are driven per frame from character data."""

    def __init__(self, spec, coll, rigs):
        self.spec = spec
        self.kind = spec["type"]
        self.objs = []
        self.rigs = rigs
        c = spec.get("color", "#ffe14d")
        if self.kind == "label":
            body = spec["text"]
            front = text_obj("fx_label", body, spec.get("size", 1.1), material(c, "emit", 0.55), coll, 0.06)
            back = text_obj("fx_label_o", body, spec.get("size", 1.1), material("#000000"), coll, 0.03,
                            offset=0.07)
            back.parent = front
            back.location = (0, 0.02, 0)
            self.objs = [front, back]
            self.main = front
        elif self.kind == "aura":
            ob = mesh_obj("fx_aura", bm_cyl(1.9, 6.2, 32), material(c, "emit", 1.2, alpha=0.25), coll, smooth=True)
            self.main = ob
            self.objs = [ob]
        elif self.kind == "portal":
            bm = bmesh.new()
            bmesh.ops.create_circle(bm, cap_ends=True, segments=48, radius=3.2)
            disc = mesh_obj("fx_portal", bm, material(c, "emit", 2.2, alpha=0.8), coll)
            bm2 = bmesh.new()
            ring = bpy.data.meshes.new("ring")
            bpy_ring = bpy.data.objects.new("fx_portal_ring", ring)
            link(bpy_ring, coll)
            bm2 = bm_cyl(3.5, 0.4, 48)
            bm2.to_mesh(ring)
            bm2.free()
            bpy_ring.data.materials.append(material(_shade(c, 0.6), "emit", 3.0))
            bpy_ring.parent = disc
            bpy_ring.scale = (1, 1, 1)
            bpy_ring.location = (0, 0, -0.1)
            for i in range(12):
                sw = mesh_obj("fx_swirl", bm_box(0.25, 2.6, 0.05, 0.02), material("#ffffff", "emit", 3.0), coll)
                sw.parent = disc
                a = i / 12 * 2 * math.pi
                sw.location = (math.cos(a) * 1.8, math.sin(a) * 1.8, 0.05)
                sw.rotation_euler = (0, 0, a + 0.6)
            self.main = disc
            self.objs = [disc]
        elif self.kind == "hologram":
            bm = bmesh.new()
            bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
            bmesh.ops.scale(bm, vec=(7, 4.2, 1), verts=bm.verts)
            pl = mesh_obj("fx_holo", bm, material(c, "emit", 1.0, alpha=0.35), coll)
            t = text_obj("fx_holo_t", spec.get("text", ""), 0.9, material("#ffffff", "emit", 2.0), coll, 0.01)
            t.parent = pl
            t.location = (0, 0, 0.05)
            self.main = pl
            self.objs = [pl]
        elif self.kind == "glow":
            ob = mesh_obj("fx_glow", bm_sphere(spec.get("size", 0.6)), material(c, "emit", 3.0), coll, smooth=True)
            ld = bpy.data.lights.new("fxl", "POINT")
            ld.color = hex2rgba(c)[:3]
            ld.energy = 300
            lo = bpy.data.objects.new("fxl", ld)
            link(lo, coll)
            lo.parent = ob
            self.light = lo
            self.main = ob
            self.objs = [ob]
        elif self.kind == "particles":
            n = spec.get("count", 36)
            rng = np.random.default_rng(spec.get("seed", 1))
            self.p0 = rng.normal(0, 1, (n, 3))
            self.cols = spec.get("colors", [c])
            self.objs = []
            style = spec.get("style", "sparkle")
            for i in range(n):
                col = self.cols[i % len(self.cols)]
                if style == "money":
                    bm = bm_box(0.9, 0.45, 0.05, 0.01)
                    mat = material("#2ecc71")
                elif style == "confetti":
                    bm = bm_box(0.25, 0.12, 0.02, 0.0)
                    mat = material(col, "emit", 1.0)
                elif style == "smoke":
                    bm = bm_sphere(0.6, 8, 6)
                    mat = material("#9aa0a6", "plastic", alpha=0.5)
                else:
                    bm = bm_box(0.18, 0.18, 0.18, 0.02)
                    mat = material(col, "emit", 3.0)
                self.objs.append(mesh_obj("fx_p", bm, mat, coll))
            self.style = style
            self.main = None
        elif self.kind == "beam":
            ob = mesh_obj("fx_beam", bm_cyl(0.18, 1.0, 12), material(c, "emit", 4.0), coll)
            self.main = ob
            self.objs = [ob]
        elif self.kind == "lightning":
            self.objs = [mesh_obj("fx_bolt", bm_box(0.15, 0.15, 1.0, 0.0), material(c, "emit", 5.0), coll)
                         for _ in range(8)]
            self.main = None
        self.hide_all()

    def hide_all(self):
        for o in self.objs:
            o.hide_render = True
            o.hide_viewport = True
            for ch in o.children_recursive:
                ch.hide_render = True
        if hasattr(self, "light"):
            self.light.hide_render = True

    def show(self, objs=None):
        for o in (objs or self.objs):
            o.hide_render = False
            for ch in o.children_recursive:
                ch.hide_render = False
        if hasattr(self, "light"):
            self.light.hide_render = False

    def update(self, t, cam_loc, anim):
        s = self.spec
        if not (s["t0"] <= t <= s["t1"]):
            self.hide_all()
            return
        self.show()
        age = t - s["t0"]
        left = s["t1"] - t
        pop = min(1.0, age / 0.18)
        pop = 1 + 0.25 * math.sin(math.pi * pop) if pop < 1 else 1.0
        fade = min(1.0, left / 0.15, age / 0.12)
        anchor = Vector(s.get("pos", (0, 0, 0)))
        if s.get("who") is not None:
            ci = s["who_index"]
            f = anim["frame"]
            root = anim["chars"][ci][f]
            sc = anim["scales"][ci]
            bs = float(root[19]) if len(root) > 19 and root[19] > 0 else 1.0
            hs = float(root[20]) if len(root) > 20 and root[20] > 0 else 1.0
            anchor = Vector((root[0], root[1], root[2] + (6.3 + 1.5 * (hs - 1)) * sc * bs))
        if self.kind == "label":
            m = self.main
            m.location = anchor + Vector(s.get("offset", (0, 0, 0)))
            m.location.z += 0.08 * math.sin(t * 4)
            k = s.get("scale", 1.0) * pop * max(0.01, fade)
            keep_label_in_frame(m, cam_loc, anim, len(s["text"]) * 0.36 * s.get("size", 1.1) * k)
            d = cam_loc - m.location
            m.rotation_euler = (math.radians(90), 0, math.atan2(d.y, d.x) + math.pi / 2)
            m.scale = (k, k, k)
        elif self.kind == "aura":
            a = anchor.copy()
            a.z -= 6.6 * (anim["scales"][s["who_index"]] if s.get("who") is not None else 1) - 3.0
            self.main.location = a
            k = 1 + 0.06 * math.sin(t * 9)
            self.main.scale = (k * fade, k * fade, 1)
        elif self.kind == "portal":
            self.main.location = anchor
            self.main.rotation_euler = (math.radians(90), 0, math.radians(s.get("yaw", 0)))
            grow = min(1, age / 0.6)
            self.main.scale = (grow * fade, grow * fade, 1)
            self.main.rotation_euler.rotate_axis("Z", 0) if False else None
            for ch in self.main.children:
                if ch.name.startswith("fx_swirl"):
                    pass
            self.main.delta_rotation_euler = (0, t * 2.5, 0)
        elif self.kind == "hologram":
            m = self.main
            m.location = anchor + Vector(s.get("offset", (0, 0, 0)))
            d = cam_loc - m.location
            m.rotation_euler = (math.radians(90), 0, math.atan2(d.y, d.x) + math.pi / 2)
            flick = 0.85 + 0.15 * math.sin(t * 40)
            m.scale = (pop * flick * fade, pop * fade, 1)
        elif self.kind == "glow":
            self.main.location = anchor + Vector(s.get("offset", (0, 0, 0)))
            k = (1 + 0.15 * math.sin(t * 6)) * fade
            self.main.scale = (k, k, k)
            self.light.data.energy = 300 * fade
        elif self.kind == "particles":
            style = self.style
            for i, o in enumerate(self.objs):
                p0 = self.p0[i]
                if style == "money":
                    ph = (age * 0.6 + (i * 0.137) % 1) % 1
                    o.location = anchor + Vector((p0[0] * 5, p0[1] * 3, 10 - ph * 12))
                    o.rotation_euler = (t * 3 + i, t * 2 + i * 0.5, i)
                elif style == "confetti":
                    v = Vector((p0[0] * 6, p0[1] * 6, abs(p0[2]) * 9 + 5))
                    o.location = anchor + v * min(age, 1.5) * 0.7 + Vector((0, 0, -4.9 * max(0, age - 0.2) ** 2 * 0.6))
                    o.rotation_euler = (t * 7 + i, t * 5, i)
                elif style == "smoke":
                    o.location = anchor + Vector((p0[0] * 1.2 * (1 + age), p0[1] * 1.2 * (1 + age), age * 3 + abs(p0[2])))
                    k = (0.6 + age) * fade
                    o.scale = (k, k, k)
                else:  # sparkle swirl around anchor
                    a = t * 2.2 + i * 2.4
                    rad = 1.6 + 0.6 * math.sin(i)
                    o.location = anchor + Vector((math.cos(a) * rad, math.sin(a) * rad,
                                                  -5.5 + ((age * 1.5 + i * 0.29) % 1) * 7))
                    k = fade * (0.6 + 0.4 * math.sin(t * 10 + i))
                    o.scale = (k, k, k)
        elif self.kind == "beam":
            ci = s["who_index"]
            f = anim["frame"]
            root = anim["chars"][ci][f]
            yaw = math.radians(root[3])
            fwd = Vector((math.sin(yaw), -math.cos(yaw), 0))
            start = Vector((root[0], root[1], 3.6 * anim["scales"][ci])) + fwd * 1.0
            end = Vector(s["target_pos"]) if s.get("target_pos") else start + fwd * 25
            d = end - start
            self.main.location = (start + end) / 2
            self.main.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
            w = fade * (1 + 0.2 * math.sin(t * 50))
            self.main.scale = (w, w, d.length)
        elif self.kind == "lightning":
            rng = np.random.default_rng(int(t * 30))
            p = anchor + Vector((0, 0, 14))
            for o in self.objs:
                q = p + Vector((rng.uniform(-1.5, 1.5), rng.uniform(-1.5, 1.5), -2.2))
                d = q - p
                o.location = (p + q) / 2
                o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
                o.scale = (1, 1, d.length)
                p = q




# ============================================================== V5 dynamic objects (world state)


class DynObjects:
    """Objects of a directed scene: built under one pivot each, animated per frame from
    anim['objs'][O, F, 11] = x y z rx ry rz sx sy sz visible aux (degrees)."""

    def __init__(self, specs, coll):
        self.specs = specs
        self.pivots = []
        self.lawns = {}
        self.vis = []
        ids = {}
        for i, o in enumerate(specs):
            e = bpy.data.objects.new(f"obj_{o['id']}", None)
            link(e, coll)
            e.rotation_mode = "XYZ"
            if o.get("parent") in ids:
                e.parent = self.pivots[ids[o["parent"]]]
            e.location = o["pivot"]
            e.rotation_euler = Euler([math.radians(a) for a in o.get("rot", (0, 0, 0))], "XYZ")
            ids[o["id"]] = i
            self.pivots.append(e)
            self.vis.append(True)
            if o.get("kind") == "lawn":
                self.lawns[i] = self._build_lawn(o, coll, e)
                continue
            for ob in build_static(o["parts"], coll, tile=False):     # local coords, merged per material
                ob.parent = e

    def _build_lawn(self, o, coll, pivot):
        t = o["tile"]
        tall_m = material(o["tall"], "grass")
        cut_a = material(o["cut"], "grass")
        cut_b = material(_shade(o["cut"], 0.88), "grass")
        nx = o["nx"]
        # mowed layer: two striped meshes (always there, hidden under the tall grass until cut)
        for par, mat in ((0, cut_a), (1, cut_b)):
            bm = bmesh.new()
            for k, (x, y) in enumerate(o["tiles"]):
                if (k // nx) % 2 != par:
                    continue
                g = bm_box(t, t, 0.3, 0.0)
                bmesh.ops.translate(g, vec=(x, y, 0.32), verts=g.verts)
                me = bpy.data.meshes.new("tmp")
                g.to_mesh(me)
                g.free()
                bm.from_mesh(me)
                bpy.data.meshes.remove(me)
            mesh_obj(f"lawn_cut_{o['id']}_{par}", bm, mat, coll)
        rng = np.random.default_rng(o.get("seed", 0))
        tiles = []
        for k, (x, y) in enumerate(o["tiles"]):
            bm = bm_box(t * 1.02, t * 1.02, 0.6, 0.05)
            bmesh.ops.translate(bm, vec=(0, 0, 0.3), verts=bm.verts)
            for b in range(3):          # a few blades on top so long grass has texture
                c = bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=0.22, radius2=0.0, depth=0.7)
                bmesh.ops.translate(bm, vec=(rng.uniform(-t / 3, t / 3), rng.uniform(-t / 3, t / 3), 0.85),
                                    verts=c["verts"])
            ob = mesh_obj(f"lawn_{o['id']}_{k}", bm, tall_m, coll)
            ob.location = (x, y, 0.3)
            tiles.append(ob)
        return {"tiles": tiles, "cut_t": o["cut_t"], "state": [None] * len(tiles)}

    def update(self, anim, f, t):
        arr = anim.get("objs")
        for i, e in enumerate(self.pivots):
            if arr is not None and i < arr.shape[0]:
                a = arr[i][f]
                e.location = (float(a[0]), float(a[1]), float(a[2]))
                e.rotation_euler = (math.radians(a[3]), math.radians(a[4]), math.radians(a[5]))
                e.scale = (max(1e-4, float(a[6])), max(1e-4, float(a[7])), max(1e-4, float(a[8])))
                vis = a[9] > 0.5
                if vis != self.vis[i]:
                    self.vis[i] = vis
                    for ch in e.children_recursive:
                        ch.hide_render = not vis
            if i in self.lawns:
                L = self.lawns[i]
                for k, ob in enumerate(L["tiles"]):
                    dt = t - L["cut_t"][k]
                    st = 2 if dt >= 0.12 else (1 if dt >= 0 else 0)
                    if st == 1:                       # being cut: shrink within 0.12 s
                        ob.hide_render = False
                        ob.scale = (1, 1, max(0.05, 1 - dt / 0.12))
                        L["state"][k] = 1
                    elif st != L["state"][k]:
                        L["state"][k] = st
                        ob.hide_render = st == 2
                        ob.scale = (1, 1, 1)


class Emitter:
    """V5 particle emitter: XP gems, coins, gold sparkles, grass clippings, pixels, confetti.
    spec: {t0, t1, style, rate, life, speed, spread, gravity, colors, size, pos | track[[x,y,z]...],
           dir [x,y,z], seed}.  Deterministic: a particle's state depends only on (seed, index, t)."""

    STYLE = {"gem": (0.45, "emit"), "coin": (0.6, "gold"), "sparkle": (0.22, "emit"), "clip": (0.22, "grass"),
             "pixel": (0.55, "emit"), "confetti": (0.3, "emit"), "spark": (0.16, "emit"),
             # V6: soft puffs that grow while they rise and fade (dust behind giant wheels, darkness smoke,
             # glowing motes); spec "grow" = size factor at the end of life, "alpha" = puff opacity
             "dust": (1.0, "plastic"), "smoke": (1.4, "plastic"), "mote": (0.18, "emit")}

    def __init__(self, spec, coll):
        self.s = spec
        st = spec.get("style", "sparkle")
        size, kind = self.STYLE.get(st, (0.3, "emit"))
        size *= spec.get("size", 1.0)
        dur = spec["t1"] - spec["t0"]
        self.n = max(1, min(int(spec.get("rate", 30) * dur) + 1, spec.get("max", 160)))
        self.rng = np.random.default_rng(spec.get("seed", 1))
        self.birth = np.sort(self.rng.uniform(0, max(0.01, dur - spec.get("life", 0.8) * 0.3), self.n))
        if spec.get("burst"):
            self.birth = self.rng.uniform(0, 0.06, self.n)
        self.vel = self.rng.normal(0, 1, (self.n, 3))
        self.spin = self.rng.uniform(-8, 8, (self.n, 3))
        self.objs = []
        cols = spec.get("colors", ["#ffd23f"])
        for i in range(self.n):
            c = cols[i % len(cols)]
            if st == "coin":
                bm = bm_cyl(size, size * 0.25, 14)
            elif st == "gem":
                bm = bmesh.new()
                bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=size, radius2=0.0, depth=size * 1.2)
                b2 = bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=size, radius2=0.0,
                                           depth=size * 1.2)
                bmesh.ops.rotate(bm, verts=b2["verts"], cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi, 3, "X"))
            elif st == "sparkle" or st == "spark":
                bm = bm_box(size, size, size, 0.0)
            elif st in ("dust", "smoke", "mote"):
                bm = bm_sphere(size, 10, 7)
                for f in bm.faces:
                    f.smooth = True
            else:
                bm = bm_box(size, size * 0.5, size * 0.15 if st in ("confetti", "clip") else size, 0.0)
            glow = spec.get("glow", 2.5)
            alpha = spec.get("alpha", 0.55 if st in ("dust", "smoke") else 1.0)
            ob = mesh_obj("emit_p", bm, material(c, kind if kind != "emit" else "emit", glow, alpha), coll)
            ob.hide_render = True
            self.objs.append(ob)

    def update(self, t, frame):
        s = self.s
        if not (s["t0"] <= t <= s["t1"] + s.get("life", 0.8)):
            for o in self.objs:
                o.hide_render = True
            return
        life = s.get("life", 0.8)
        g = s.get("gravity", 0.0)
        sp = s.get("speed", 6.0)
        spread = s.get("spread", 1.0)
        d0 = Vector(s.get("dir", (0, 0, 1)))
        for i, o in enumerate(self.objs):
            tb = s["t0"] + self.birth[i]
            age = t - tb
            if age < 0 or age > life or (tb > s["t1"]):
                o.hide_render = True
                continue
            o.hide_render = False
            if s.get("track"):
                fb = min(len(s["track"]) - 1, max(0, int(round(tb * s.get("fps", 60))) - s["f0"]))
                base = Vector(s["track"][fb])
            else:
                base = Vector(s.get("pos", (0, 0, 0)))
            v = d0 * sp + Vector(self.vel[i]) * sp * spread * 0.5
            p = base + v * age + Vector((0, 0, -0.5 * g * age * age))
            if s.get("attract"):                     # XP flies into a target point (progress bar)
                tgt = Vector(s["attract"])
                k2 = min(1.0, max(0.0, (age - life * 0.35) / (life * 0.65)))
                k2 = k2 * k2 * (3 - 2 * k2)
                p = p.lerp(tgt, k2)
            if s.get("floor") is not None and p.z < s["floor"]:
                p.z = s["floor"]
            o.location = p
            o.rotation_euler = tuple(self.spin[i] * age)
            fade = min(1.0, (life - age) / 0.15, age / 0.05 + 0.2)
            k = max(0.05, fade)
            if s.get("grow"):                        # puffs expand over their life and shrink out at the end
                k = (1 + (s["grow"] - 1) * age / life) * min(1.0, (life - age) / (0.35 * life), age / 0.08 + 0.3)
                k = max(0.05, k)
            o.scale = (k, k, k)


# ============================================================== main


def setup_render(cfg):
    sc = bpy.context.scene
    r = sc.render
    scale = cfg.get("scale", 1.0)
    r.resolution_x = int(cfg["width"] * scale) // 2 * 2
    r.resolution_y = int(cfg["height"] * scale) // 2 * 2
    r.resolution_percentage = 100
    r.fps = cfg["fps"]
    eng = cfg.get("engine", "eevee").lower()
    r.engine = {"eevee": "BLENDER_EEVEE", "workbench": "BLENDER_WORKBENCH", "cycles": "CYCLES"}.get(eng, "BLENDER_EEVEE")
    if r.engine == "BLENDER_EEVEE":
        e = sc.eevee
        e.taa_render_samples = cfg.get("eevee_samples", 8)
        rt = cfg.get("raytrace", True)
        for attr, val in (("use_shadows", True), ("use_raytracing", rt), ("shadow_resolution_scale", cfg.get("shadow_scale", 1.0)), ("shadow_ray_count", 1),
                          ("shadow_step_count", 4), ("use_fast_gi", True), ("fast_gi_method", "GLOBAL_ILLUMINATION"),
                          ("horizon_quality", 0.5), ("use_gtao", True), ("gtao_distance", 1.5)):
            try:
                setattr(e, attr, val)
            except Exception:
                pass
        try:
            e.ray_tracing_options.resolution_scale = "4"
            e.ray_tracing_options.use_denoise = True
        except Exception:
            pass
    elif r.engine == "CYCLES":
        sc.cycles.samples = cfg.get("cycles_samples", 32)
        sc.cycles.use_denoising = True
        if cfg.get("device") != "cpu":
            try:
                prefs = bpy.context.preferences.addons["cycles"].preferences
                for dev in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
                    try:
                        prefs.compute_device_type = dev
                        prefs.get_devices()
                        if any(d.type == dev for d in prefs.devices):
                            for d in prefs.devices:
                                d.use = True
                            sc.cycles.device = "GPU"
                            break
                    except Exception:
                        continue
            except Exception:
                pass
    vs = sc.view_settings
    try:
        vs.view_transform = "AgX"
        vs.look = "AgX - Punchy"
    except Exception:
        try:
            vs.view_transform = "Standard"
        except Exception:
            pass
    vs.exposure = cfg.get("exposure", 0.15)
    fmt = cfg.get("frame_format", "JPEG")
    r.image_settings.file_format = fmt
    if fmt == "JPEG":
        r.image_settings.quality = cfg.get("jpeg_quality", 92)
    r.use_persistent_data = True


def build(scene_spec, face_dir):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    setup_render(scene_spec["render"])
    world_coll = bpy.data.collections.new("World")
    bpy.context.scene.collection.children.link(world_coll)
    loc_info = []
    for loc in scene_spec["locations"]:
        coll = bpy.data.collections.new(loc["name"])
        bpy.context.scene.collection.children.link(coll)
        build_static(loc["parts"], coll)
        lights = [build_light(li, coll) for li in loc["lights"]]
        loc_info.append({"name": loc["name"], "world": loc["world"], "lights": lights, "origin": loc["origin"]})
    rigs = []
    char_coll = bpy.data.collections.new("Characters")
    bpy.context.scene.collection.children.link(char_coll)
    for ch in scene_spec["characters"]:
        rig = Rig(ch["id"], ch["look"], char_coll, face_dir)
        for item in ch.get("held_items", []):
            rig.add_held(item)
        rigs.append(rig)
    fx_coll = bpy.data.collections.new("FX")
    bpy.context.scene.collection.children.link(fx_coll)
    fxs = [FX(s, fx_coll, rigs) for s in scene_spec["fx"]]
    obj_coll = bpy.data.collections.new("Objects")
    bpy.context.scene.collection.children.link(obj_coll)
    dyn = DynObjects(scene_spec.get("objects", []), obj_coll)
    emitters = [Emitter(e, fx_coll) for e in scene_spec.get("emitters", [])]
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.sensor_height = 36
    cam_data.clip_start = 0.3
    cam_data.clip_end = scene_spec.get("clip_end", 900)
    cam = bpy.data.objects.new("Cam", cam_data)
    link(cam)
    bpy.context.scene.camera = cam
    # one world + one sun reused; switched per location
    sun_ld = bpy.data.lights.new("Sun", "SUN")
    sun = bpy.data.objects.new("Sun", sun_ld)
    link(sun)
    sun_ld.angle = math.radians(4)
    bg = build_world(scene_spec["locations"][0]["world"])
    # accent light for environment effects (alarm, golden glow...)
    acc_ld = bpy.data.lights.new("Accent", "POINT")
    acc_ld.energy = 0
    acc = bpy.data.objects.new("Accent", acc_ld)
    link(acc)
    return dict(rigs=rigs, fxs=fxs, cam=cam, sun=sun, bg=bg, locs=loc_info, accent=acc, dyn=dyn,
                emitters=emitters)


def _lerp_world(wa, wb, k):
    """V5: blend two lighting moods (time-lapse day -> golden -> night)."""
    if wb is None or k <= 0:
        return wa
    if k >= 1:
        return wb
    mix = lambda a, b: tuple(x + (y - x) * k for x, y in zip(a, b))  # noqa: E731
    out = {"horizon_rgba": mix(hex2rgba(wa["horizon"]), hex2rgba(wb["horizon"])),
           "top_rgba": mix(hex2rgba(wa["top"]), hex2rgba(wb["top"])),
           "strength": wa["strength"] + (wb["strength"] - wa["strength"]) * k}
    sa, sb = wa.get("sun"), wb.get("sun")
    if sa and sb:
        out["sun"] = {"energy": sa["energy"] + (sb["energy"] - sa["energy"]) * k,
                      "color_rgb": mix(hex2rgba(sa["color"])[:3], hex2rgba(sb["color"])[:3]),
                      "dir": [x + (y - x) * k for x, y in zip(sa["dir"], sb["dir"])]}
    else:
        out["sun"] = sa if k < 0.5 else sb
    return out


def apply_world(ctx, li, env_tint, li2=None, mix=0.0):
    w = _lerp_world(ctx["locs"][li]["world"], ctx["locs"][li2]["world"] if li2 is not None and li2 >= 0 else None,
                    mix)
    nt = bpy.context.scene.world.node_tree
    ramp = [n for n in nt.nodes if n.type == "VALTORGB"][0]
    ramp.color_ramp.elements[0].color = w.get("horizon_rgba") or hex2rgba(w["horizon"])
    ramp.color_ramp.elements[1].color = w.get("top_rgba") or hex2rgba(w["top"])
    ctx["bg"].inputs["Strength"].default_value = w["strength"] * env_tint[3]
    s = w.get("sun")
    sun = ctx["sun"]
    if s:
        sun.hide_render = False
        sun.data.energy = s["energy"] * env_tint[3]
        sun.data.color = s.get("color_rgb") or hex2rgba(s["color"])[:3]
        sun.rotation_euler = Euler([math.radians(a) for a in s["dir"]], "XYZ")
    else:
        sun.hide_render = True
    lit = {li} if not (li2 is not None and li2 >= 0 and mix >= 0.5) else {li2}
    for j, L in enumerate(ctx["locs"]):
        for lo in L["lights"]:
            lo.hide_render = j not in lit


def apply_frame(ctx, anim, f, t, spec):
    chars = anim["chars"]          # [C, F, 3+1+N] : x y z yaw + joints
    for ci, rig in enumerate(ctx["rigs"]):
        a = chars[ci][f]
        rig.root.location = (a[0], a[1], a[2])
        # V3 body morphs (older anim files have 19 channels: no morph)
        bs = float(a[19]) if len(a) > 19 and a[19] > 0 else 1.0
        hs = float(a[20]) if len(a) > 20 and a[20] > 0 else 1.0
        base = spec["characters"][ci]["look"].get("scale", 1.0)
        rig.root.scale = (base * bs, base * bs, base * bs)
        hb = rig.head_base * hs
        rig.neck.scale = (hb, hb, hb)
        # V5 channels: 22 outfit sweep, 23 alt-outfit reveal, 24 visible (older anim files: absent)
        if len(a) > 24:
            rig.set_visible(a[24] > 0.5)
        if rig.sweeps or rig.reveal:
            rig.set_morph(float(a[22]) if len(a) > 22 else 0.0, float(a[23]) if len(a) > 23 else 0.0, float(a[2]))
        rig.root.rotation_euler = (math.radians(a[18]), 0, math.radians(a[3]))
        # a[4] torso lean, a[5] torso twist, a[6..8] head pitch/yaw/roll, a[9..10] armL fwd/out,
        # a[11..12] armR fwd/out, a[13] legL, a[14] legR, a[15] eyes, a[16] mouth, a[17] held id
        rig.hip.rotation_euler = (math.radians(-a[4]), 0, math.radians(a[5]))
        rig.neck.rotation_euler = (math.radians(a[6]), math.radians(a[8]), math.radians(a[7]))
        rig.sh_l.rotation_euler = (math.radians(-a[9]), math.radians(a[10]), 0)
        rig.sh_r.rotation_euler = (math.radians(-a[11]), math.radians(-a[12]), 0)
        rig.leg_l.rotation_euler = (math.radians(-a[13]), 0, 0)
        rig.leg_r.rotation_euler = (math.radians(-a[14]), 0, 0)
        from inthistown.world.faces import cell_offset
        ex, ey = cell_offset(int(a[15]))
        mx, my = cell_offset(int(a[16]))
        ins = 0.25 * CELL_INSET
        rig.map_eyes.inputs["Location"].default_value = (ex + ins, ey + ins, 0)
        rig.map_mouth.inputs["Location"].default_value = (mx + ins, my + ins, 0)
        held = int(a[17])
        items = spec["characters"][ci].get("held_items", [])
        for k, (name, ob) in enumerate(rig.held.items()):
            vis = held > 0 and items.index(name) == held - 1 and rig._visible
            ob.hide_render = not vis
            for c in ob.children:
                c.hide_render = not vis
    cam = anim["camera"][f]       # x y z tx ty tz lens roll
    ctx["cam"].location = cam[0:3]
    d = Vector(cam[3:6]) - Vector(cam[0:3])
    q = d.to_track_quat("-Z", "Y")
    e = q.to_euler()
    ctx["cam"].rotation_euler = e
    if cam[7]:
        ctx["cam"].rotation_euler.rotate_axis("Z", math.radians(cam[7]))
    ctx["cam"].data.lens = cam[6]
    li = int(anim["loc_index"][f])
    env = anim["env"][f]           # r g b intensity_mult accent_energy
    if "loc_index2" in anim:
        apply_world(ctx, li, env, int(anim["loc_index2"][f]), float(anim["loc_mix"][f]))
    else:
        apply_world(ctx, li, env)
    acc = ctx["accent"]
    acc.data.energy = float(env[4])
    acc.data.color = (float(env[0]), float(env[1]), float(env[2]))
    acc.location = Vector(cam[3:6]) + Vector((0, 0, 6))
    cam_loc = Vector(cam[0:3])
    anim_ctx = {"chars": chars, "frame": f, "scales": [c["look"]["scale"] for c in spec["characters"]],
                "cam_tgt": Vector(cam[3:6]), "lens": float(cam[6])}
    for fx in ctx["fxs"]:
        fx.update(t, cam_loc, anim_ctx)
    ctx["dyn"].update(anim, f, t)
    for em in ctx["emitters"]:
        em.update(t, f)


def _alive(pid: int) -> bool:
    if os.name == "nt":
        import ctypes
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
        ctypes.windll.kernel32.CloseHandle(h)
        return code.value == 259                                     # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return os.getppid() == pid


def main():
    args = sys.argv[1:]
    if "--" in args:
        args = args[args.index("--") + 1:]
    scene_path, anim_path, out_dir = Path(args[0]), Path(args[1]), Path(args[2])
    spec = json.loads(scene_path.read_text(encoding="utf-8"))
    anim = dict(np.load(anim_path))
    n = anim["camera"].shape[0]
    start = int(args[3]) if len(args) > 3 else 0
    end = int(args[4]) if len(args) > 4 else n - 1
    only = None
    if len(args) > 5 and args[5]:
        only = set(int(x) for x in args[5].split(","))
    out_dir.mkdir(parents=True, exist_ok=True)
    ext = "jpg" if spec["render"].get("frame_format", "JPEG") == "JPEG" else "png"
    todo = [f for f in range(start, end + 1)
            if (only is None or f in only) and not (out_dir / f"{f:05d}.{ext}").exists()]
    print(f"[render] {len(todo)} frames to render ({start}-{end})", flush=True)
    if not todo:
        return
    t_build = time.time()
    sys.path.insert(0, str(ROOT))
    ctx = build(spec, Path(spec["face_dir"]))
    print(f"[render] scene built in {time.time() - t_build:.1f}s", flush=True)
    fps = spec["render"]["fps"]
    sc = bpy.context.scene
    t0 = time.time()
    parent = int(os.environ.get("ITT_PARENT_PID", "0") or 0)
    for k, f in enumerate(todo):
        if parent and not _alive(parent):
            # the pipeline that started this worker is gone (cancelled / killed): stop, so an orphan never
            # writes frames of an outdated scene into a production that is being re-planned
            print(f"[render] parent {parent} gone, stopping", flush=True)
            return
        apply_frame(ctx, anim, f, f / fps, spec)
        target = out_dir / f"{f:05d}.{ext}"
        tmp = out_dir / f"_tmp_{f:05d}.{ext}"
        sc.render.filepath = str(tmp)
        bpy.ops.render.render(write_still=True)
        os.replace(tmp, target)                # atomic: never leaves half-written frames
        if k % 10 == 0 or k == len(todo) - 1:
            el = time.time() - t0
            print(f"[render] frame {f} ({k + 1}/{len(todo)}) {el / (k + 1):.2f}s/frame", flush=True)


if __name__ == "__main__":
    main()
