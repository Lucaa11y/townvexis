"""Retention learning system (masterplan V2.0, section 50) - local, extensible, REAL data only.

Store:  data/retention/<video_id>.json  - one file per published video, written only from statistics
        the user provides (YouTube Studio numbers).  Nothing is estimated or filled in.

    .venv/bin/python -m inthistown retention add stats.json      # validate + store user-provided stats
    .venv/bin/python -m inthistown retention report               # drops linked to the scene plans

A stats file looks like this (unknown values are simply left out - never invented):
{
  "video_id": "abc123", "format": "town" | "world", "topic": "...", "length_s": 33.0,
  "published": "2026-12-08", "production": "output/<ID>",              # links the scene plan
  "avg_view_duration_s": 17.2, "avg_percent_viewed": 52.1, "stayed_to_watch": 61.0,
  "swiped_away": 39.0, "curve": {"3": 88, "5": 80, "10": 66, "15": 57, "20": 50, "25": 44, "end": 38},
  "hook_type": "...", "rehooks": ["..."], "structure": "...", "voice": "...", "notes": "..."
}
`report` finds the largest drops between curve points and lists what the scene plan / narration
showed in that window (beat text, shot kinds, pauses), so improvements are derived from real losses.
"""
from __future__ import annotations

import json
from pathlib import Path

from .config import ROOT

STORE = ROOT / "data" / "retention"
FIELDS = {"video_id", "format", "topic", "length_s", "published", "production", "avg_view_duration_s",
          "avg_percent_viewed", "stayed_to_watch", "swiped_away", "curve", "hook_type", "rehooks",
          "structure", "scene_plan", "voice", "cutting", "highlights", "notes", "views"}
CURVE_KEYS = ["0", "3", "5", "10", "15", "20", "25", "30", "35", "40", "45", "50", "end"]   # V6: town up to 50 s


def validate(d: dict) -> list[str]:
    errs = []
    if not d.get("video_id"):
        errs.append("video_id fehlt")
    if d.get("format") not in ("town", "world"):
        errs.append("format muss 'town' oder 'world' sein")
    unknown = set(d) - FIELDS
    if unknown:
        errs.append("unbekannte Felder: " + ", ".join(sorted(unknown)))
    for k, v in (d.get("curve") or {}).items():
        if k not in CURVE_KEYS:
            errs.append(f"Kurvenpunkt '{k}' unbekannt ({', '.join(CURVE_KEYS)})")
        elif not isinstance(v, (int, float)) or not 0 <= v <= 100:
            errs.append(f"Kurvenwert {k}={v} muss 0-100 (%) sein")
    return errs


def add(path: str | Path) -> Path:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    errs = validate(d)
    if errs:
        raise ValueError("; ".join(errs))
    STORE.mkdir(parents=True, exist_ok=True)
    out = STORE / f"{d['video_id']}.json"
    out.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
    return out


def load_all() -> list[dict]:
    if not STORE.exists():
        return []
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(STORE.glob("*.json"))]


def _scene_at(prod: Path, t0: float, t1: float) -> list[str]:
    """What the production showed between t0 and t1 (beats, shots, retention moments)."""
    out = []
    for name in ("scene_plan.json", "plan.json"):
        f = prod / name
        if not f.exists():
            continue
        p = json.loads(f.read_text(encoding="utf-8"))
        for b in p.get("timing", []) or p.get("scenes", []):
            a, b1 = b.get("t0", 0), b.get("t1", 0)
            if a < t1 and b1 > t0:
                out.append(f"beat {a:.1f}-{b1:.1f}s: {b.get('text', '')}")
        fps = p.get("fps") or (p["frames"] / p["duration"] if p.get("frames") and p.get("duration") else 60)
        for s in p.get("shots", []):
            a, b1 = s.get("f0", 0) / fps, s.get("f1", 0) / fps
            if a < t1 and b1 > t0:
                out.append(f"shot {a:.1f}-{b1:.1f}s {s.get('kind')} {s.get('name', '')}")
        break
    return out


def report() -> str:
    rows = load_all()
    if not rows:
        return ("Keine Zuschauerdaten gespeichert. Statistiken aus YouTube Studio mit "
                "`python -m inthistown retention add <datei.json>` eintragen - es werden keine Ersatzwerte erzeugt.")
    lines = []
    for d in rows:
        c = d.get("curve") or {}
        pts = [(k, c[k]) for k in CURVE_KEYS if k in c]
        lines.append(f"## {d['video_id']} ({d['format']}, {d.get('topic', '')}, {d.get('length_s', '?')} s)")
        lines.append("Kurve: " + ", ".join(f"{k}s {v}%" for k, v in pts))
        drops = []
        for (k0, v0), (k1, v1) in zip(pts, pts[1:]):
            t0 = 0.0 if k0 == "0" else float(k0) if k0 != "end" else d.get("length_s", 0)
            t1 = float(k1) if k1 != "end" else float(d.get("length_s", t0 + 5))
            drops.append(((v0 - v1) / max(0.5, t1 - t0), t0, t1, v0 - v1))
        drops.sort(reverse=True)
        prod = Path(d["production"]) if d.get("production") else None
        for rate, t0, t1, tot in drops[:3]:
            lines.append(f"- Verlust {tot:.0f} Punkte zwischen {t0:.0f} und {t1:.0f} s ({rate:.1f} %/s)")
            if prod and prod.exists():
                for s in _scene_at(prod, t0, t1):
                    lines.append(f"    {s}")
        lines.append("")
    by_fmt = {}
    for d in rows:
        v = (d.get("curve") or {}).get("20")
        if v is not None:
            by_fmt.setdefault(d["format"], []).append(v)
    for f, vs in by_fmt.items():
        lines.append(f"Mittel nach 20 s ({f}, {len(vs)} Videos): {sum(vs) / len(vs):.1f} % (Ziel 65 %, langfristig 75 %)")
    return "\n".join(lines)
