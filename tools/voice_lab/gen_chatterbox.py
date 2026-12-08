"""Chatterbox generator (Resemble AI, MIT licence; runs in its OWN venv, see setup_engines.bat).

    <venv-chatterbox>/python gen_chatterbox.py job.json

job.json: {"variant": "standard"|"turbo", "text": "...", "ref": "ref.wav" or null,
           "exaggeration": 0.5, "cfg_weight": 0.3, "temperature": 0.8, "out": "raw/C1.wav", "seed": 7}
The reference clip is a take of another free local model (Kokoro / Qwen3-TTS), never a real person.
Writes the WAV and <out>.json with what really ran."""
import inspect
import json
import sys
import time

import numpy as np
import soundfile as sf
import torch


def main():
    job = json.load(open(sys.argv[1], encoding="utf-8"))
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    torch.manual_seed(job.get("seed", 7))
    info = {"variant": job.get("variant", "standard"), "device": dev, "ref": job.get("ref")}
    t = time.time()
    try:
        if info["variant"] == "turbo":
            from chatterbox.tts_turbo import ChatterboxTurboTTS as M
        else:
            from chatterbox.tts import ChatterboxTTS as M
        m = M.from_pretrained(device=dev)
        params = inspect.signature(m.generate).parameters
        kw = {}
        for k in ("exaggeration", "cfg_weight", "temperature"):
            if k in job and k in params:
                kw[k] = job[k]
        if job.get("ref"):
            kw["audio_prompt_path"] = job["ref"]
        info["params_used"] = {k: v for k, v in kw.items()}
        info["params_ignored"] = [k for k in ("exaggeration", "cfg_weight", "temperature")
                                  if k in job and k not in params]
        wav = m.generate(job["text"], **kw)
        a = wav.detach().cpu().numpy().reshape(-1).astype(np.float32)
        sf.write(job["out"], a, m.sr, subtype="PCM_16")
        info.update(sr=m.sr, synth_s=round(time.time() - t, 1), seconds=round(len(a) / m.sr, 2))
        rc = 0
    except Exception as e:
        info["error"] = repr(e)[:600]
        rc = 1
    json.dump(info, open(job["out"] + ".json", "w"), indent=2)
    print(json.dumps(info))
    return rc


if __name__ == "__main__":
    sys.exit(main())
