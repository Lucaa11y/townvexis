"""Character and scene library: listings + real Blender preview renders (cached)."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

from .config import ROOT, load_config, path
from .world.characters import CAST, ROLE_PRESETS, HAIR_STYLES, SHIRT_STYLES, HATS, ACCESSORIES, resolve_cast
from .world.locations import LOCATIONS, get_location, place

NCH = 19


def characters() -> list[dict]:
    return [{"id": k, "name": v.get("name", k), "age": v.get("age"), "gender": v.get("gender"),
             "hair": v.get("hair"), "outfit": v.get("shirt_style"), "hat": v.get("hat"), "acc": v.get("acc", []),
             "face": v.get("face")} for k, v in CAST.items()]


def catalogue() -> dict:
    return {"roles": sorted(ROLE_PRESETS), "hair": HAIR_STYLES, "outfits": SHIRT_STYLES,
            "hats": [h for h in HATS if h], "accessories": ACCESSORIES}


def locations() -> list[dict]:
    out = []
    for n in LOCATIONS:
        L = get_location(n)
        out.append({"id": n, "label": L.get("label", n), "interior": L.get("interior", False),
                    "marks": sorted(L["marks"])})
    return out


def _preview_dir() -> Path:
    d = path(load_config()["paths"]["cache_dir"]) / "previews"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _render(spec: dict, anim: dict, out_png: Path):
    """Render frame 0 of a one-frame scene in a separate Blender process."""
    from .world.faces import build_atlases, STYLES
    work = out_png.parent / ("_work_" + out_png.stem)
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    fdir = path(load_config()["paths"]["cache_dir"]) / "faces"
    for s in STYLES:
        build_atlases(s, fdir)
    spec["face_dir"] = str(fdir)
    (work / "scene.json").write_text(json.dumps(spec))
    np.savez(work / "anim.npz", **anim)
    py = load_config()["render"].get("blender_python") or sys.executable
    r = subprocess.run([py, "-m", "inthistown.render.blender_scene", str(work / "scene.json"),
                        str(work / "anim.npz"), str(work / "f"), "0", "0"], cwd=str(ROOT),
                       capture_output=True, text=True, timeout=600)
    img = work / "f" / "00000.jpg"
    if not img.exists():
        raise RuntimeError("preview render failed:\n" + r.stdout[-1500:] + r.stderr[-1500:])
    shutil.move(str(img), out_png)
    shutil.rmtree(work, ignore_errors=True)
    return out_png


def _base_spec(loc: dict, cast: list[dict]) -> dict:
    cfg = load_config()
    r, v = cfg["render"], cfg["video"]
    return {"render": {"width": v["width"], "height": v["height"], "fps": v["fps"], "scale": min(0.5, r["scale"]),
                       "engine": r["engine"], "eevee_samples": max(2, r["eevee_samples"]), "device": r["device"],
                       "frame_format": "JPEG", "jpeg_quality": 90, "raytrace": False,
                       "shadow_scale": r.get("shadow_scale", 1.0), "shadow_rays": r.get("shadow_rays", 4), "shadow_steps": r.get("shadow_steps", 16), "shadow_jitter": r.get("shadow_jitter", True), "shadow_filter": r.get("shadow_filter", 1.0), "eevee_overrides": r.get("eevee_overrides", {}), "exposure": r.get("exposure", 0.15)},
            "locations": [loc],
            "characters": [{"id": c["id"], "look": c["look"], "held_items": []} for c in cast], "fx": []}


def _anim(n_chars, positions, cam):
    from .world.faces import EYES, MOUTHS
    chars = np.zeros((n_chars, 1, NCH), np.float32)
    for i, (x, y, yaw) in enumerate(positions):
        chars[i, 0, 0:4] = (x, y, 0, yaw)
        chars[i, 0, 10] = 8          # arms slightly out (relaxed pose)
        chars[i, 0, 12] = 8
        chars[i, 0, 15] = list(EYES).index("happy")
        chars[i, 0, 16] = list(MOUTHS).index("smile")
    return {"chars": chars, "camera": np.array([cam], np.float32),
            "env": np.array([[1, 1, 1, 1, 0]], np.float32), "loc_index": np.zeros(1, np.int32)}


def preview_character(cid: str, force=False) -> Path:
    out = _preview_dir() / f"char_{cid}.jpg"
    if out.exists() and not force:
        return out
    cast = resolve_cast([{"id": cid}], 1)
    L = place(get_location("park"), 0.0)
    x, y = L["marks"]["center"][:2]
    s = cast[0]["look"].get("scale", 1.0)
    cam = [x + 1.5, y - 13.0 * s, 4.2 * s, x, y, 2.9 * s, 45, 0]
    return _render(_base_spec(L, cast), _anim(1, [(x, y, 8)], cam), out)


def preview_cast(force=False) -> Path:
    out = _preview_dir() / "cast_lineup.jpg"
    if out.exists() and not force:
        return out
    ids = ["me", "max", "lily", "mom", "dad", "grandpa", "teacher", "officer", "doctor"]
    cast = resolve_cast([{"id": i} for i in ids], 1)
    L = place(get_location("park"), 0.0)
    x, y = L["marks"]["center"][:2]
    pos = []
    for k in range(len(ids)):
        row, col = divmod(k, 3)
        pos.append((x - 3.0 + col * 3.0 + (1.5 if row == 1 else 0), y + row * 3.6, 0))
    cam = [x, y - 24, 8.5, x, y + 2.5, 3.0, 40, 0]
    return _render(_base_spec(L, cast), _anim(len(ids), pos, cam), out)


def preview_location(name: str, force=False) -> Path:
    out = _preview_dir() / f"loc_{name}.jpg"
    if out.exists() and not force:
        return out
    from .plan.camera import CameraSolver
    L = place(get_location(name, 0), 0.0)
    cast = resolve_cast([{"id": "me"}], 1)
    mx, my = L["marks"]["center"][:2]
    solver = CameraSolver(L)
    head = (mx, my, 4.4 * cast[0]["look"].get("scale", 1.0))
    p, target, lens, q = solver.solve("wide", head, 0.0, [head], 1, ())
    cam = [*p, *target, lens, 0]
    return _render(_base_spec(L, cast), _anim(1, [(mx, my, 0)], cam), out)
