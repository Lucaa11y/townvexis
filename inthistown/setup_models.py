"""One-time setup: downloads the free local models (~0.4 GB) and creates built-in assets.

    python -m inthistown setup

* Kokoro-82M TTS (Apache-2.0), ONNX export with per-phoneme durations
  (onnx-community/Kokoro-82M-v1.0-ONNX-timestamped) + American male voices
* spaCy English model for the G2P (MIT)
* faster-whisper base.en for the speech-intelligibility QA (MIT) - downloaded on first QA run
* original sound effects (generated locally); the background music is the user's own file
"""
from __future__ import annotations

import os
import subprocess
import sys
import urllib.request
from pathlib import Path

from .config import ROOT, load_config, path

HF = "https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX-timestamped/resolve/main/"
FILES = {"onnx/model.onnx": "model.onnx", "tokenizer.json": "tokenizer.json", "config.json": "config.json"}
VOICES = ["am_fenrir", "am_michael", "am_puck", "am_echo", "am_eric", "am_liam", "am_adam", "am_onyx", "af_heart"]
SPACY_WHL = "https://huggingface.co/spacy/en_core_web_sm/resolve/main/en_core_web_sm-any-py3-none-any.whl"


def _get(url: str, dst: Path):
    if dst.exists() and dst.stat().st_size > 0:
        print(f"  ok   {dst.name}")
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(dst.suffix + ".part")
    print(f"  get  {url}")

    def hook(n, bs, total):
        if total > 0 and n % 200 == 0:
            print(f"\r       {min(100, n * bs * 100 // total)}%", end="", flush=True)
    urllib.request.urlretrieve(url, tmp, hook)
    print()
    os.replace(tmp, dst)


def main():
    cfg = load_config()
    md = path(cfg["tts"]["model_dir"])
    print("[1/4] Kokoro TTS model")
    for src, name in FILES.items():
        _get(HF + src, md / name)
    for v in VOICES:
        _get(HF + f"voices/{v}.bin", md / "voices" / f"{v}.bin")

    print("[2/4] spaCy English model")
    try:
        import en_core_web_sm  # noqa: F401
        print("  ok   en_core_web_sm")
    except ImportError:
        whl = path("cache") / "en_core_web_sm-3.7.1-py3-none-any.whl"   # pip needs a versioned file name
        _get(SPACY_WHL, whl)
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--no-deps", str(whl)])

    print("[3/4] sound effects")
    from .audio.synth import ensure_assets
    ensure_assets(ROOT)

    print("[4/4] face textures")
    from .world.faces import build_atlases, STYLES
    for s in STYLES:
        build_atlases(s, path(cfg["paths"]["cache_dir"]) / "faces")
    print("\nSetup complete. Start the app with  run_app.bat  (or: python -m inthistown web)")


if __name__ == "__main__":
    main()
