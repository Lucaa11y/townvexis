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


_FORMAT = "town"
FORMATS = ("town", "world")


def set_format(fmt: str | None) -> str:
    """Select the video format of the running production ("town" | "world").  Its [formats.<fmt>]
    block overrides [video] (lengths) in every later load_config()."""
    global _FORMAT, _CACHE
    fmt = fmt if fmt in FORMATS else "town"
    if fmt != _FORMAT:
        _FORMAT = fmt
        _CACHE = None
    return fmt


def get_format() -> str:
    return _FORMAT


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
    fmt = (cfg.get("formats") or {}).get(_FORMAT)
    if fmt:
        fmt = dict(fmt)
        sub = fmt.pop("subtitles", None)          # per-format caption style ([formats.<fmt>.subtitles])
        if sub:
            cfg["subtitles"] = {**cfg.get("subtitles", {}), **sub}
        cfg["video"] = {**cfg["video"], **fmt, "format": _FORMAT}
    _CACHE = cfg
    return cfg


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
