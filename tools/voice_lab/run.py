"""Voice Engine V2 lab: >= 8 rapid-fire narration variants of the same script, as WAVs + measured report.

    .venv/bin/python tools/voice_lab/run.py [--only K1,Q1] [--no-ladder] [--copy-to DIR]
        [--qwen-python .venv-qwen/Scripts/python.exe] [--chatterbox-python .venv-chatterbox/Scripts/python.exe]

Engines: Kokoro (main venv), Qwen3-TTS and Chatterbox (own venvs, tools/voice_lab/setup_engines.bat).
Every variant: generate one coherent take of the WHOLE script -> trim -> tighten pauses (crossfaded,
word edges protected) -> pitch-preserving tempo to the target WPM (factor reported) -> level.
Measured per variant: WPM, duration, pauses > 0.2 s, longest pause, coverage, pitch fall at sentence
ends, WER (faster-whisper).  Numbers only - which voice sounds right is decided by Luca listening.
A variant whose engine is missing is reported as skipped with the reason; nothing is invented.
Output: output/voice_lab_v2/<timestamp>/ (never overwritten)."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from inthistown.tts import emphasis as E  # noqa: E402
from inthistown.tts import rapid as R  # noqa: E402

HERE = Path(__file__).resolve().parent
SCRIPTS = ROOT / "data" / "voice_lab" / "scripts"
SR_OUT = 24000

KOKORO_RAPID = dict(continuous=True, sentence_pause=0.08, stop_pause_min=0.0, stop_pause_max=0.12,
                    comma_pause_max=0.06, ellipsis_pause=None, max_chunk_chars=380, max_chunk_sentences=12)


SCRIPT_PREFIX = "night"      # variants.json "script_prefix": data/voice_lab/scripts/<prefix>_<name>.txt


def script_text(name: str) -> str:
    if name == "original_commas":
        return E.flow_punctuation((SCRIPTS / f"{SCRIPT_PREFIX}_original.txt").read_text(encoding="utf-8").strip())
    return (SCRIPTS / f"{SCRIPT_PREFIX}_{name}.txt").read_text(encoding="utf-8").strip()


def venv_python(arg: str | None, name: str) -> Path | None:
    cands = [arg] if arg else [ROOT / f".venv-{name}" / "Scripts" / "python.exe", ROOT / f".venv-{name}" / "bin" / "python"]
    for c in cands:
        if c and Path(c).exists():
            return Path(c)
    return None


# ------------------------------------------------------------------ engines
_KOKORO = None


def kokoro():
    global _KOKORO
    if _KOKORO is None:
        from inthistown.config import load_config, path
        from inthistown.tts.kokoro_engine import KokoroTTS
        cfg = load_config()
        _KOKORO = KokoroTTS(path(cfg["tts"]["model_dir"]), "am_puck", 1.15)
    return _KOKORO


def kokoro_take(v, text, markup, speed):
    tts = kokoro()
    tts.set_voice(v["voice"])
    tts.speed = speed
    kw = dict(KOKORO_RAPID)
    sp = kw.pop("sentence_pause")
    a, _ = tts.synthesize(text, sp, markup=markup, **kw)
    return a


def gen_kokoro(v, text, plan, target_wpm, raw_path):
    """The model's own speed parameter reaches the target (no post speed-up): one calibration take,
    then speed scaled by target/measured."""
    markup = E.kokoro_markup(plan) if v.get("emphasis") else None
    s0 = v.get("speed", 1.15)
    a0 = kokoro_take(v, text, markup, s0)
    p0, _ = R.rapid_chain(a0, SR_OUT, text, None)
    w0 = R.wpm(text, len(p0) / SR_OUT)
    s1 = float(np.clip(s0 * target_wpm / w0, 0.8, 1.8)) if target_wpm else s0
    a = kokoro_take(v, text, markup, s1)
    sf.write(raw_path, a, SR_OUT, subtype="PCM_16")
    return a, SR_OUT, {"model": "Kokoro-82M (ONNX, misaki G2P)", "voice": v["voice"], "speed": round(s1, 3),
                       "calibration": {"speed": s0, "wpm": round(w0, 1)},
                       "emphasis_control": "misaki stress markup (function words -2, weak words -1)" if markup else "none",
                       "settings": KOKORO_RAPID}


def run_external(py: Path, script: str, job: dict, out_dir: Path) -> dict:
    jf = out_dir / f"job_{Path(job['out']).stem}.json"
    jf.write_text(json.dumps(job, indent=2), encoding="utf-8")
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    r = subprocess.run([str(py), str(HERE / script), str(jf)], capture_output=True, text=True, env=env,
                       timeout=3600)
    meta_f = Path(job["out"] + ".json")
    meta = json.loads(meta_f.read_text()) if meta_f.exists() else {}
    if r.returncode != 0 or not Path(job["out"]).exists():
        meta["error"] = meta.get("error") or (r.stderr or r.stdout)[-800:]
    return meta


def gen_qwen(v, text, plan, cfg, raw_path, args, out_dir):
    py = venv_python(args.qwen_python, "qwen")
    if py is None:
        return None, None, {"skipped": "Qwen3-TTS venv not found (tools/voice_lab/setup_engines.bat)"}
    instr = cfg["qwen_instruct"]
    if v.get("instruct") == "emphasis":
        instr = E.instruct_hint(plan, instr)
    elif v.get("instruct") == "focus_list":       # explicit focus phrases from variants.json (user's list)
        instr = instr + " " + cfg.get("focus_instruct", "")
    elif v.get("instruct") and v["instruct"] != "base":
        instr = v["instruct"]
    elif not v.get("instruct"):
        instr = None
    job = {"model": v["model"], "speaker": v["speaker"], "language": "English", "text": text,
           "instruct": instr, "out": str(raw_path), "dtype": v.get("dtype", "auto"), "seed": v.get("seed", 7)}
    meta = run_external(py, "gen_qwen.py", job, out_dir)
    if "error" in meta or not raw_path.exists():
        return None, None, {"skipped": f"Qwen3-TTS failed: {meta.get('error') or meta.get('attempts')}"}
    a, sr = sf.read(str(raw_path), dtype="float32")
    return a, sr, {"model": v["model"].split("/")[-1], "voice": v["speaker"], "dtype": meta.get("dtype"),
                   "device": meta.get("device"),
                   "emphasis_control": ("instruction naming focus words" if v.get("instruct") == "emphasis"
                                        else "style instruction" if instr else "none"),
                   "instruct": meta.get("instruct_used"), "instruct_refused": meta.get("instruct_refused"),
                   "synth_s": meta.get("synth_s")}


def gen_chatterbox(v, text, raw_path, args, out_dir, done):
    py = venv_python(args.chatterbox_python, "chatterbox")
    if py is None:
        return None, None, {"skipped": "Chatterbox venv not found (tools/voice_lab/setup_engines.bat)"}
    ref = None
    if v.get("ref_from"):
        src = done.get(v["ref_from"])
        if src is None:
            return None, None, {"skipped": f"reference take {v['ref_from']} missing"}
        a, sr = src
        ref = out_dir / "raw" / f"ref_{v['id']}.wav"
        sf.write(ref, a[: int(10 * sr)], sr, subtype="PCM_16")      # ~10 s clip of the processed take
    job = {"variant": v.get("variant", "standard"), "text": text, "ref": str(ref) if ref else None,
           "out": str(raw_path), "seed": v.get("seed", 7)}
    for k in ("exaggeration", "cfg_weight", "temperature"):
        if k in v:
            job[k] = v[k]
    meta = run_external(py, "gen_chatterbox.py", job, out_dir)
    if "error" in meta or not raw_path.exists():
        return None, None, {"skipped": f"Chatterbox failed: {meta.get('error')}"}
    a, sr = sf.read(str(raw_path), dtype="float32")
    return a, sr, {"model": f"Chatterbox {job['variant']}", "voice": f"clone of {v.get('ref_from') or 'default'}",
                   "emphasis_control": "none (text and punctuation only)",
                   "params": meta.get("params_used"), "params_ignored": meta.get("params_ignored"),
                   "synth_s": meta.get("synth_s")}


# ------------------------------------------------------------------ analysis
def asr(path: Path, text: str):
    try:
        from inthistown.qa_asr import transcribe, wer
        hyp, words = transcribe(path, word_timestamps=True)
        ends = [e for w, s, e in words if re.search(r"[.!?]$", w)]
        return round(wer(text, hyp), 3), ends, hyp
    except Exception as e:      # ASR is optional for the WAVs themselves
        return None, [], f"ASR unavailable: {e!r}"[:200]


def process(a, sr, text, target_wpm, max_tempo=1.25, min_tempo=0.85):
    a = R.resample(np.asarray(a, np.float32).reshape(-1), sr, SR_OUT)
    out, info = R.rapid_chain(a, SR_OUT, text, target_wpm, max_tempo=max_tempo, min_tempo=min_tempo)
    return out, info


def row_md(r):
    m = r.get("measure", {})
    if "skipped" in r:
        return f"| {r['id']} | {r.get('engine')} | - | {r.get('script')} | - | - | - | - | - | - | - | - | übersprungen: {r['skipped'][:120]} |"
    tempo = r["post"].get("tempo", 1.0)
    return (f"| {r['id']} | {r['gen'].get('model')} | {r['gen'].get('voice')} | {r['script']} | "
            f"{r['gen'].get('emphasis_control')} | {m['wpm']} | {m['seconds']} s | {m['pauses_over_02']} | "
            f"{m['longest_pause']} s | {m['coverage']} | {m.get('end_drop_st', '-')} | {'-' if r.get('wer') is None else r['wer']} | "
            f"Tempo x{tempo}{' (begrenzt)' if r['post'].get('tempo_clamped') else ''} |")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only")
    ap.add_argument("--no-ladder", action="store_true")
    ap.add_argument("--copy-to")
    ap.add_argument("--qwen-python")
    ap.add_argument("--chatterbox-python")
    ap.add_argument("--variants", default=str(HERE / "variants.json"))
    args = ap.parse_args()
    cfg = json.loads(Path(args.variants).read_text(encoding="utf-8"))
    global SCRIPT_PREFIX
    SCRIPT_PREFIX = cfg.get("script_prefix", "night")
    out = ROOT / "output" / "voice_lab_v2" / time.strftime("%Y%m%d-%H%M%S")
    (out / "raw").mkdir(parents=True, exist_ok=True)
    only = set(args.only.split(",")) if args.only else None
    rows, done, plans = [], {}, {}
    for v in cfg["variants"]:
        if only and v["id"] not in only and v["id"] not in {x.get("ref_from") for x in cfg["variants"]
                                                            if x["id"] in only}:
            continue
        text = script_text(v["script"])
        plan = E.analyze(text, cfg.get("keywords"))
        plans[v["script"]] = plan
        raw = out / "raw" / f"{v['id']}.wav"
        t = time.time()
        print(f"[{v['id']}] {v['engine']} ...", flush=True)
        try:
            if v["engine"] == "kokoro":
                a, sr, gen = gen_kokoro(v, text, plan, v.get("target_wpm"), raw)
            elif v["engine"] == "qwen":
                a, sr, gen = gen_qwen(v, text, plan, cfg, raw, args, out)
            elif v["engine"] == "chatterbox":
                a, sr, gen = gen_chatterbox(v, text, raw, args, out, done)
            else:
                a, sr, gen = None, None, {"skipped": f"unknown engine {v['engine']}"}
        except Exception as e:
            a, sr, gen = None, None, {"skipped": f"{type(e).__name__}: {e}"[:400]}
        r = {"id": v["id"], "engine": v["engine"], "script": v["script"], "target_wpm": v.get("target_wpm")}
        if a is None:
            r["skipped"] = gen["skipped"]
            rows.append(r)
            print(json.dumps(r), flush=True)
            continue
        natural = R.measure(R.trim_edges(R.resample(np.asarray(a, np.float32).reshape(-1), sr, SR_OUT), SR_OUT),
                            SR_OUT, text)
        p, post = process(a, sr, text, v.get("target_wpm"), max_tempo=v.get("max_tempo", 1.25))
        f = out / f"{v['id']}.wav"
        sf.write(f, p, SR_OUT, subtype="PCM_16")
        done[v["id"]] = (p, SR_OUT)
        w, ends, hyp = asr(f, text)
        r.update(gen=gen, post=post, raw_measure=natural, measure=R.measure(p, SR_OUT, text, ends), wer=w,
                 asr_text=hyp, file=f.name, gen_seconds=round(time.time() - t, 1), text=text)
        rows.append(r)
        print(json.dumps({k: r[k] for k in ("id", "measure", "wer", "post")}), flush=True)

    ladder_rows = []
    if not args.no_ladder:
        (out / "ladder").mkdir(exist_ok=True)
        for vid in cfg["ladder"]["variants"]:
            if only and vid not in only:
                continue
            v = next(x for x in cfg["variants"] if x["id"] == vid)
            r0 = next((r for r in rows if r["id"] == vid and "skipped" not in r), None)
            if r0 is None:
                continue
            text = r0["text"]
            for target in cfg["ladder"]["wpm"]:
                if v["engine"] == "kokoro":      # model speed, no post speed-up
                    s = r0["gen"]["speed"] * target / max(1.0, r0["measure"]["wpm"])
                    plan = plans[v["script"]]
                    a = kokoro_take(v, text, E.kokoro_markup(plan) if v.get("emphasis") else None, s)
                    p, post = process(a, SR_OUT, text, None)
                    post["model_speed"] = round(s, 3)
                else:                            # natural take, pitch-preserving tempo (factor reported)
                    a, sr = sf.read(str(out / "raw" / f"{vid}.wav"), dtype="float32")
                    p, post = process(a, sr, text, target, max_tempo=1.6, min_tempo=0.7)
                f = out / "ladder" / f"{vid}_{target}wpm.wav"
                sf.write(f, p, SR_OUT, subtype="PCM_16")
                m = R.measure(p, SR_OUT, text)
                ladder_rows.append({"id": vid, "target_wpm": target, "file": f"ladder/{f.name}", "measure": m,
                                    "post": post})
                print(json.dumps(ladder_rows[-1]), flush=True)

    report = {"created": time.strftime("%Y-%m-%d %H:%M"), "variants": rows, "ladder": ladder_rows,
              "scripts": {k: script_text(k) for k in sorted({r["script"] for r in rows})},
              "emphasis": {k: {"focus": p.focus_words, "groups": p.groups(), "kokoro_markup": E.kokoro_markup(p)}
                           for k, p in plans.items()},
              "note": "Measured only. Listening and the final choice are Luca's."}
    (out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    md = ["# Stimmtest V2 (Rapid-Fire) - gemessen, nicht angehört", "",
          f"Alle Varianten lesen dasselbe Skript ({SCRIPT_PREFIX}). Claude kann nicht hören: "
          "die Zahlen zeigen nur Tempo und Pausen, ob es gut klingt entscheidet Luca.", "",
          "| Variante | Modell | Stimme | Skript | Betonungssteuerung | WPM | Dauer | Pausen >0,2 s | längste Pause | "
          "Sprachanteil | Absenkung Satzende (Halbtöne) | WER | Nachbearbeitung |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    md += [row_md(r) for r in rows]
    if ladder_rows:
        md += ["", "## Tempoleiter (180-240 WPM)", "",
               "| Variante | Ziel | erreicht WPM | Dauer | längste Pause | Methode |", "|---|---|---|---|---|---|"]
        for lr in ladder_rows:
            p = lr["post"]
            how = (f"Modellgeschwindigkeit {p['model_speed']}" if "model_speed" in p
                   else f"Tempo x{p.get('tempo')}{' (starke Nachbeschleunigung)' if p.get('tempo', 1) > 1.15 else ''}")
            md.append(f"| {lr['id']} | {lr['target_wpm']} | {lr['measure']['wpm']} | {lr['measure']['seconds']} s | "
                      f"{lr['measure']['longest_pause']} s | {how} |")
    md += ["", "## Einstellungen je Variante", ""]
    for r in rows:
        if "skipped" not in r:
            md.append(f"- **{r['id']}**: {json.dumps(r['gen'], ensure_ascii=False)}; Nachbearbeitung "
                      f"{json.dumps(r['post'], ensure_ascii=False)}; Rohaufnahme {r['raw_measure']['wpm']} WPM, "
                      f"längste Pause {r['raw_measure']['longest_pause']} s")
    md += ["", "## Skripte", ""] + [f"- **{k}**: {t}" for k, t in report["scripts"].items()]
    md += ["", "## Betonungsplan", ""]
    for k, p in plans.items():
        md += [f"### {k}", "", E.report_md(p)]
    (out / "report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"\nreport: {out / 'report.md'}")
    if args.copy_to:
        dst = Path(args.copy_to)
        dst.mkdir(parents=True, exist_ok=True)
        for f in list(out.glob("*.wav")) + [out / "report.md", out / "report.json"]:
            shutil.copy2(f, dst / f.name)
        if (out / "ladder").exists():
            shutil.copytree(out / "ladder", dst / "tempoleiter", dirs_exist_ok=True)
        print(f"copied to {dst}")


if __name__ == "__main__":
    main()
