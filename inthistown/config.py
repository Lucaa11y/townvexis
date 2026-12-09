"""Configuration loading (TOML defaults + optional user overrides)."""
from __future__ import annotations

import copy
import logging
import logging.handlers
import os
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_CACHE: dict | None = None


def _merge(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config(reload: bool = False) -> dict:
    global _CACHE
    if _CACHE is not None and not reload:
        return _CACHE
    with open(ROOT / "config" / "default.toml", "rb") as f:
        cfg = tomllib.load(f)
    user = ROOT / "config" / "user.toml"
    if user.exists():
        with open(user, "rb") as f:
            cfg = _merge(cfg, tomllib.load(f))
    extra = os.environ.get("INTHISTOWN_CONFIG")      # optional extra overlay (tests, smoke runs)
    if extra and Path(extra).exists():
        with open(extra, "rb") as f:
            cfg = _merge(cfg, tomllib.load(f))
    _CACHE = cfg
    return cfg


def for_story(cfg: dict, story: dict | None) -> dict:
    """Format-specific limits (WorldVexis vs. TownVexis): a COPY of cfg whose [video] min/target/max come
    from [formats.<format>] (config/default.toml).  /world: 45-55 s target, 60 s hard maximum;
    /town keeps the shorter [video] defaults."""
    fmt = (story or {}).get("format", "town")
    over = cfg.get("formats", {}).get(fmt) or {}
    fps = (story or {}).get("fps") or over.get("fps")       # per story / per format frame rate (e.g. 30)
    if not over and not fps:
        return cfg
    out = copy.deepcopy(cfg)
    out["video"].update({k: v for k, v in over.items() if k in ("min_seconds", "max_seconds", "target_seconds",
                                                                "target_range")})
    if fps:
        out["video"]["fps"] = int(fps)
    out["format"] = fmt
    return out


def save_user_overrides(over: dict) -> None:
    """Write a flat {section: {key: value}} dict to config/user.toml."""
    path = ROOT / "config" / "user.toml"
    existing = {}
    if path.exists():
        with open(path, "rb") as f:
            existing = tomllib.load(f)
    merged = _merge(existing, over)
    lines = ["# User overrides (written by the app)."]
    for sec, vals in merged.items():
        lines.append(f"\n[{sec}]")
        for k, v in vals.items():
            lines.append(f"{k} = {_toml_value(v)}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    load_config(reload=True)


def _toml_value(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, list):
        return "[" + ", ".join(_toml_value(x) for x in v) + "]"
    s = str(v).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{s}"'


def path(rel: str | os.PathLike) -> Path:
    p = Path(rel)
    return p if p.is_absolute() else ROOT / p


def setup_logging(level: int = logging.INFO) -> None:
    cfg = load_config()
    log_dir = path(cfg["paths"]["log_dir"])
    log_dir.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    if getattr(root, "_itt_configured", False):
        return
    root.setLevel(level)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    fh = logging.handlers.RotatingFileHandler(log_dir / "inthistown.log", maxBytes=5_000_000,
                                              backupCount=3, encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    root.addHandler(fh)
    root.addHandler(sh)
    root._itt_configured = True
