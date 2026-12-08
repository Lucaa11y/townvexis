"""Qwen3-TTS generator (runs in its OWN venv, see setup_engines.bat).  Apache-2.0 model, local GPU/CPU.

    <venv-qwen>/python gen_qwen.py job.json

job.json: {"model": "Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice", "speaker": "Aiden", "language": "English",
           "text": "...", "instruct": "...", "out": "raw/Q1.wav", "dtype": "auto", "seed": 7}
Writes the WAV and <out>.json with what really ran (dtype, device, instruct used or refused, seconds)."""
import json
import sys
import time

import numpy as np
import soundfile as sf
import torch


def _local(repo):
    """Use the downloaded snapshot (no Hub API call: shared IPs get rate-limited, offline mode works)."""
    try:
        from huggingface_hub import snapshot_download
        return snapshot_download(repo, local_files_only=True)
    except Exception:
        return repo


def main():
    job = json.load(open(sys.argv[1], encoding="utf-8"))
    from qwen_tts import Qwen3TTSModel
    dev = "cuda:0" if torch.cuda.is_available() else "cpu"
    want = job.get("dtype", "auto")
    if want == "auto":
        # GTX 16xx (Turing) has no bfloat16; float16 is fast but can overflow -> try fp16, fall back fp32
        order = (["bfloat16"] if dev != "cpu" and torch.cuda.is_bf16_supported() else []) + \
                (["float16", "float32"] if dev != "cpu" else ["float32"])
    else:
        order = [want]
    info = {"model": job["model"], "speaker": job["speaker"], "device": dev, "attempts": []}
    torch.manual_seed(job.get("seed", 7))
    for dt in order:
        try:
            t = time.time()
            m = Qwen3TTSModel.from_pretrained(_local(job["model"]), device_map=dev, dtype=getattr(torch, dt),
                                              attn_implementation="sdpa")
            texts = job.get("texts") or [job["text"]]      # "texts": one model call per sentence
            used_instruct = None
            segs = []
            for i, txt in enumerate(texts):
                torch.manual_seed(job.get("seed", 7) + i)
                kw = dict(text=txt, language=job.get("language", "English"), speaker=job["speaker"])
                if job.get("instruct") and "instruct_refused" not in info:
                    try:
                        wavs, sr = m.generate_custom_voice(instruct=job["instruct"], **kw)
                        used_instruct = job["instruct"]
                    except Exception as e:      # some sizes do not take instructions
                        info["instruct_refused"] = repr(e)[:300]
                        wavs, sr = m.generate_custom_voice(**kw)
                else:
                    wavs, sr = m.generate_custom_voice(**kw)
                seg = np.asarray(wavs[0], dtype=np.float32).reshape(-1)
                if not np.isfinite(seg).all() or np.abs(seg).max() < 1e-4:
                    raise RuntimeError("silent or NaN output")
                if job.get("texts"):
                    sf.write(f'{job["out"]}.{i}.wav', seg, sr, subtype="PCM_16")
                segs.append(seg)
            a = np.concatenate(segs)
            info["segments"] = len(segs)
            sf.write(job["out"], a, sr, subtype="PCM_16")
            info.update(dtype=dt, sr=sr, instruct_used=used_instruct, synth_s=round(time.time() - t, 1),
                        seconds=round(len(a) / sr, 2))
            json.dump(info, open(job["out"] + ".json", "w"), indent=2)
            print(json.dumps(info))
            return 0
        except Exception as e:
            info["attempts"].append({"dtype": dt, "error": repr(e)[:400]})
            torch.cuda.empty_cache() if dev != "cpu" else None
    json.dump(info, open(job["out"] + ".json", "w"), indent=2)
    print(json.dumps(info))
    return 1


if __name__ == "__main__":
    sys.exit(main())
