"""Locate FFmpeg: config / system PATH / bundled imageio-ffmpeg binary."""
from __future__ import annotations

import shutil
from functools import lru_cache


@lru_cache(maxsize=1)
def ffmpeg_exe() -> str:
    from .config import load_config
    p = load_config().get("paths", {}).get("ffmpeg", "")
    if p:
        return p
    sysff = shutil.which("ffmpeg")
    if sysff:
        return sysff
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as e:  # pragma: no cover
        raise RuntimeError("FFmpeg not found. Install it or `pip install imageio-ffmpeg`.") from e
