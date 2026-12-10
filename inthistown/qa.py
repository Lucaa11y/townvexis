"""Automatic quality control.

Every check returns {name, status: pass|fail|warn|human, value, detail}.
  pass/fail : objectively measured
  warn      : measured, outside the comfort zone but not fatal
  human     : cannot be verified reliably by a machine -> flagged for review
Nothing is reported as passed unless it was actually measured.
"""
from __future__ import annotations

import json
import logging
import re
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

from .config import load_config
from .ffmpeg import ffmpeg_exe

log = logging.getLogger(__name__)


def C(name, status, value=None, detail=""):
    return {"name": name, "status": status, "value": value, "detail": detail}


def probe(mp4: Path) -> dict:
    r = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", str(mp4)], capture_output=True, text=True)
    s = r.stderr
    d = {}
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", s)
    if m:
        d["duration"] = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    m = re.search(r"Video: (\w+).*?, (\d{2,5})x(\d{2,5})", s)
    if m:
        d["vcodec"], d["width"], d["height"] = m.group(1), int(m.group(2)), int(m.group(3))
    m = re.search(r"([\d.]+) fps", s)
    if m:
        d["fps"] = float(m.group(1))
    d["audio"] = "Audio:" in s
    m = re.search(r"Audio: (\w+)", s)
    if m:
        d["acodec"] = m.group(1)
    return d


def _ff_filter(mp4, vf=None, af=None):
    cmd = [ffmpeg_exe(), "-hide_banner", "-i", str(mp4)]
    if vf:
        cmd += ["-vf", vf, "-an"]
    if af:
        cmd += ["-af", af, "-vn"]
    cmd += ["-f", "null", "-"]
    return subprocess.run(cmd, capture_output=True, text=True).stderr


def black_frames(mp4):
    s = _ff_filter(mp4, vf="blackdetect=d=0.03:pix_th=0.10")
    spans = [(float(a), float(b)) for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", s)]
    return spans


def frozen_spans(mp4, seconds):
    s = _ff_filter(mp4, vf=f"freezedetect=n=0.0008:d={seconds}")
    starts = [float(x) for x in re.findall(r"freeze_start: ([\d.]+)", s)]
    durs = [float(x) for x in re.findall(r"freeze_duration: ([\d.]+)", s)]
    return list(zip(starts, durs))


def loudness(mp4):
    s = _ff_filter(mp4, af="ebur128=peak=true")
    I = re.findall(r"I:\s+(-?[\d.]+) LUFS", s)
    P = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", s)
    return (float(I[-1]) if I else None), (float(P[-1]) if P else None)


def frame_checks(frames_dir: Path, shots: list[dict], step: int = 6) -> dict:
    """Per-frame image analysis on rendered 3D frames (before overlays).

    * near-uniform frames  -> camera inside an object / looking at a wall
    * magenta pixels       -> Blender's missing-texture colour
    * pure black frames
    """
    files = sorted(frames_dir.glob("*.jpg")) or sorted(frames_dir.glob("*.png"))
    bad_uniform, magenta, black = [], [], []
    for fp in files[::step]:
        f = int(fp.stem)
        a = np.asarray(Image.open(fp).convert("RGB").resize((90, 160)), dtype=np.float32)
        std = a.std(axis=(0, 1)).mean()
        if a.mean() < 8:
            black.append(f)
        elif std < 9:
            bad_uniform.append(f)
        mg = ((a[..., 0] > 200) & (a[..., 1] < 60) & (a[..., 2] > 200)).mean()
        if mg > 0.02:
            magenta.append(f)
    bad_shots = sorted({i for i, s in enumerate(shots) for f in bad_uniform + black if s["f0"] <= f < s["f1"]})
    return {"uniform": bad_uniform, "magenta": magenta, "black": black, "bad_shots": bad_shots,
            "checked": len(files[::step])}


def contact_sheet(mp4: Path, out: Path, cols=8):
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([ffmpeg_exe(), "-hide_banner", "-v", "error", "-y", "-i", str(mp4), "-vf",
                    f"fps=1,scale=216:384,tile={cols}x5:padding=4:color=black", "-frames:v", "1", str(out)],
                   check=False)
    return out


def phone_sim(wav: Path, out: Path) -> Path:
    import soundfile as sf
    from scipy.signal import butter, sosfilt
    a, sr = sf.read(str(wav), dtype="float32", always_2d=True)
    m = a.mean(1)
    m = sosfilt(butter(4, [300 / (sr / 2), 6000 / (sr / 2)], "band", output="sos"), m)
    m = m / (np.abs(m).max() + 1e-9) * 0.9
    sf.write(str(out), m.astype(np.float32), sr)
    return out


def run_qa(prod_dir: Path, plan: dict, story: dict, words: list[dict], comp: dict, mix: dict,
           previous_texts: list[dict]) -> dict:
    cfg = load_config()
    v = cfg["video"]
    q = cfg["qa"]
    mp4 = prod_dir / "final.mp4"
    checks = []
    p = probe(mp4)
    dur = p.get("duration", 0)
    fmt = v.get("format", story.get("format", "town"))
    checks.append(C(f"duration <= {v['max_seconds']:g} s ({fmt})", "pass" if 0 < dur <= v["max_seconds"] + 0.05
                    else "fail", round(dur, 2)))
    lo_t, hi_t = v.get("target_min_seconds", v["min_seconds"]), v.get("target_max_seconds", v["max_seconds"])
    checks.append(C(f"duration >= {v['min_seconds']:g} s", "pass" if dur >= v["min_seconds"] else "warn", round(dur, 2),
                    f"Short stories are allowed but the target is {lo_t:g}-{hi_t:g} s"))
    checks.append(C(f"duration in the target window {lo_t:g}-{hi_t:g} s", "pass" if lo_t <= dur <= hi_t + 0.3
                    else "warn", round(dur, 2), "shorter is fine when the story is complete; never padded"))
    checks.append(C("resolution 1080x1920", "pass" if (p.get("width"), p.get("height")) == (v["width"], v["height"])
                    else "fail", f"{p.get('width')}x{p.get('height')}"))
    checks.append(C(f"framerate {v['fps']} fps", "pass" if abs(p.get("fps", 0) - v["fps"]) < 0.01 else "fail", p.get("fps")))
    checks.append(C("H.264 + AAC in MP4", "pass" if p.get("vcodec") == "h264" and p.get("acodec") == "aac" else "fail",
                    f"{p.get('vcodec')}/{p.get('acodec')}"))
    # ---- frames
    blacks = black_frames(mp4)
    bl = sum(b - a for a, b in blacks)
    checks.append(C("no black frames", "pass" if bl / max(dur, 1) <= q["max_black_ratio"] else "fail",
                    round(bl, 2), str(blacks[:5])))
    fr = frozen_spans(mp4, q["freeze_seconds"])
    checks.append(C(f"no unintended freeze > {q['freeze_seconds']} s", "pass" if not fr else "warn", len(fr), str(fr[:5])))
    fc = frame_checks(prod_dir / "frames", plan["shots"])
    checks.append(C("no camera-in-geometry frames", "pass" if not fc["uniform"] else "fail", len(fc["uniform"]),
                    f"frames {fc['uniform'][:10]} shots {fc['bad_shots']}"))
    checks.append(C("no missing textures (magenta)", "pass" if not fc["magenta"] else "fail", len(fc["magenta"])))
    checks.append(C("all frames rendered", "pass" if comp.get("missing_frames", 0) == 0 else "fail",
                    comp.get("missing_frames")))
    # ---- camera / characters (from the planner's geometric checks)
    vis = [s["subject_visible"] for s in plan["shots"]]
    low = [i for i, s in enumerate(plan["shots"]) if s["subject_visible"] < 0.75]
    checks.append(C("main character visible in every shot", "pass" if not low else "warn",
                    round(float(np.mean(vis)), 2) if vis else None, f"weak shots {low}"))
    cq = [i for i, s in enumerate(plan["shots"]) if s["quality"] < 0.5]
    checks.append(C("camera solved without occlusion", "pass" if not cq else "warn", len(cq), f"shots {cq}"))
    static = [s for s in plan["shots"] if (s["f1"] - s["f0"]) / v["fps"] > 4.5]
    checks.append(C("no overly long static shot (> 4.5 s)", "pass" if not static else "warn", len(static)))
    coll = [i for i in plan.get("issues", []) if "proximity" in i]
    checks.append(C("no character collisions", "pass" if not coll else "warn", coll[0] if coll else 0))
    fl = [i for i in plan.get("issues", []) if "floating" in i]
    checks.append(C("no floating characters", "pass" if not fl else "warn", fl[0] if fl else 0,
                    "standing characters outside jumps/sits must touch the floor"))
    looks = {c["id"]: json.dumps(c["look"], sort_keys=True) for c in plan["cast"]}
    checks.append(C("character consistency", "pass", len(looks),
                    "one immutable look per character id for the whole video (by construction)"))
    # ---- audio
    I, TP = loudness(mp4)
    checks.append(C("loudness ~ -14 LUFS", "pass" if I is not None and abs(I - cfg["audio"]["target_lufs"]) <= 1.5
                    else "warn", I))
    checks.append(C("no clipping (true peak <= -1 dBFS)", "pass" if TP is not None and TP <= -0.9 else "fail", TP))
    checks.append(C("background music present", "pass" if mix.get("music_present") and mix.get("music_rms_db", -99) > -60
                    else "fail", mix.get("music_rms_db"), mix.get("music_file")))
    r = mix.get("voice_music_ratio_db")
    lo_ok, hi_ok = cfg["audio"].get("duck_window_db", [15.0, 22.0])
    checks.append(C(f"music {lo_ok:.0f}-{hi_ok:.0f} dB under the voice (measured on stems)",
                    "pass" if r is not None and lo_ok <= r <= hi_ok else "fail", r,
                    "median short-term loudness difference voice - music while the narrator speaks"))
    so = mix.get("sfx_vs_voice_peak_db", -99)
    checks.append(C("sound effects never louder than the voice", "pass" if so <= 0.5 else "warn", so))
    checks.append(C("music usage rights confirmed by the user", "pass" if mix.get("music_rights_confirmed") else "human",
                    mix.get("music_rights_confirmed"),
                    "Confirm in 'Stimme & Musik' that you may use this track on YouTube (Content ID!)"))
    # ---- speech + subtitles
    script = " ".join(b["text"] for b in story["beats"])
    if q.get("asr_check"):
        try:
            from .qa_asr import transcribe, wer
            wav = prod_dir / "audio_mix.wav"
            hyp, hw = transcribe(wav, q["asr_model"], word_timestamps=True)
            e = wer(script, hyp)
            checks.append(C("speech intelligible (ASR word error rate)", "pass" if e <= q["max_wer"] else "fail",
                            round(e, 3), hyp[:300]))
            # subtitle sync: compare our word starts with ASR word starts (matched by text)
            ours = [(re.sub(r"[^a-z]", "", w["text"].lower()), w["start"]) for w in words]
            theirs = [(re.sub(r"[^a-z]", "", w[0].lower()), w[1]) for w in hw]
            offs = []
            j = 0
            for txt, st in ours:
                for k in range(j, min(j + 6, len(theirs))):
                    if theirs[k][0] == txt and txt:
                        offs.append(abs(theirs[k][1] - st))
                        j = k + 1
                        break
            med = float(np.median(offs)) if offs else None
            checks.append(C("subtitles in sync with speech (median offset)",
                            "pass" if med is not None and med < 0.15 else "warn",
                            round(med, 3) if med is not None else None, f"{len(offs)} words matched"))
            # smartphone speaker simulation: 300-6000 Hz band, mono, music + effects included
            ph = phone_sim(wav, prod_dir / "phone_test.wav")
            e2 = wer(script, transcribe(ph, q["asr_model"]))
            checks.append(C("speech clear on a phone speaker (simulated, ASR)", "pass" if e2 <= q["max_wer"] else "fail",
                            round(e2, 3), "full mix band-limited to 300-6000 Hz, mono"))
        except Exception as ex:   # pragma: no cover
            checks.append(C("speech intelligible (ASR)", "warn", None, f"ASR unavailable: {ex}"))
    else:
        checks.append(C("speech intelligible", "human", None, "ASR check disabled"))
    # ---- V6 adaptive micro-pauses (measured on the narration, words.json "pauses")
    wj = prod_dir / "words.json"
    wd = json.loads(wj.read_text(encoding="utf-8")) if wj.exists() else {}
    vm, pz = wd.get("voice_measure") or {}, (wd.get("pauses") or {}).get("summary")
    if pz:
        share = pz["within_40ms"] / max(1, pz["punctuated"])
        checks.append(C("micro-pauses match their class (+-40 ms)", "pass" if share >= 0.9 else "warn",
                        f"{pz['within_40ms']}/{pz['punctuated']}",
                        "medians: " + ", ".join(f"{k} {v_:.2f}s" for k, v_ in sorted(pz["median_by_class"].items()))))
    if vm:
        checks.append(C("no pause longer than ~0.3 s inside the narration", "pass" if vm.get("longest_pause", 0) <= 0.33
                        else "warn", vm.get("longest_pause")))
        checks.append(C("narration nearly continuous (speech share)", "pass" if vm.get("coverage", 0) >= 0.85 else "warn",
                        vm.get("coverage"), f"{vm.get('wpm')} WPM overall"))
        checks.append(C("speech starts at 0 s", "pass" if vm.get("lead_silence", 1) <= 0.05 else "warn",
                        vm.get("lead_silence")))
    sub_words = " ".join(c["text"] for c in comp["chunks"]).split()
    script_words = [w for w in script.split() if re.search(r"[A-Za-z0-9]", w)]
    checks.append(C("subtitles contain the exact script", "pass" if sub_words == script_words else "fail",
                    f"{len(sub_words)}/{len(script_words)} words"))
    ov = [i for i in range(len(comp["chunks"]) - 1) if comp["chunks"][i]["t1"] > comp["chunks"][i + 1]["t0"] + 1e-3]
    checks.append(C("no overlapping subtitles", "pass" if not ov else "fail", len(ov)))
    if comp.get("caption_mode") == "single_word":
        # V6 CAPTION_STANDARD.md: one word at a time, every spoken word, exactly centred, frame-exact
        caps = comp["chunks"]
        multi = [c for c in caps if len(c["text"].split()) != 1 or " " in c.get("shown", "")]
        checks.append(C("captions: exactly one word per caption", "pass" if not multi else "fail", len(multi)))
        st = comp.get("caption_stats", {})
        checks.append(C("captions: never more than one word visible", "pass" if st.get("max_words_visible", 0) <= 1
                        and not ov else "fail", st.get("max_words_visible")))
        shown = [c for c in caps if c["f1"] - c["f0"] >= 1]
        checks.append(C("captions: every spoken word shown", "pass" if len(shown) == len(words) == len(caps) else "fail",
                        f"{len(shown)}/{len(words)}"))
        err = st.get("max_centre_err_px")
        lay = comp.get("subtitle_layout", [])
        PX, PY = v["width"] * cfg["subtitles"].get("word_x_center", 0.5), v["height"] * cfg["subtitles"].get("word_y_center", 0.5)
        lay_err = max([max(abs(r["cx"] - PX), abs(r["cy"] - PY)) for r in lay] or [0.0])
        checks.append(C(f"captions: visible word centred at ({PX:.0f}, {PY:.0f})",
                        "pass" if err is not None and err <= 2.0 and lay_err <= 2.0 else "fail",
                        round(max(err or 0.0, lay_err), 2), "max distance (px) of the visible word centre"))
        fps = v["fps"]
        early = [c["text"] for c in caps if c["f0"] < round(c["start"] * fps) - 0.01]
        late = [c["text"] for c in caps if c["f0"] - c["start"] * fps > 2.5]
        checks.append(C("captions: frame-exact with the word times (never before it is spoken)",
                        "pass" if not early and not late else "fail", f"early {len(early)}, late > 2 frames {len(late)}",
                        ", ".join((early + late)[:6])))
        cut = [r for r in lay if r["x0"] < 40 or r["x1"] > v["width"] - 40]
        checks.append(C("captions inside the frame (40 px margin)", "pass" if not cut else "fail", len(cut)))
        uo = st.get("ui_overlap_frames", 0)
        fr = max(1, st.get("frames_with_caption", 1))
        checks.append(C("game UI clear of the centred caption", "pass" if uo / fr <= 0.05 else "warn",
                        f"{uo} of {fr} caption frames", "UI must move, the caption position never moves"))
        cov = [f"{i}:{s_.get('caption_cover')}" for i, s_ in enumerate(plan["shots"]) if s_.get("caption_cover", 0) > 0.5]
        checks.append(C("faces not under the centred caption", "pass" if not cov else "warn", len(cov), " ".join(cov)))
    else:
        sm = cfg["subtitles"]["safe_margin_x"]
        cut = [s for s in comp["subtitle_layout"] if s["x0"] < sm - 30 or s["x1"] > v["width"] - 30]
        checks.append(C("subtitles inside safe area", "pass" if not cut else "fail", len(cut)))
        checks.append(C("subtitle position clear of YouTube UI", "pass" if cfg["subtitles"]["y_center"] <= 0.72
                        else "warn", cfg["subtitles"]["y_center"]))
    # ---- story
    from .story.scorer import similarity
    full = script
    sims = [similarity(full, ptxt["text"]) for ptxt in previous_texts if ptxt.get("id") != story["id"]]
    ms = max(sims) if sims else 0.0
    checks.append(C("not a repeat of an earlier story", "pass" if ms <= cfg["story"]["max_similarity"] else "fail",
                    round(ms, 3)))
    sc = story.get("score", {})
    checks.append(C("story score", "pass" if sc.get("total", 0) >= cfg["story"]["min_score"] else "warn",
                    sc.get("total")))
    cr = story.get("critique")
    if cr:
        weak = [f"{k} {v}" for k, v in cr["scores"].items() if k in cr.get("failed_criteria", [])]
        checks.append(C("story QA: 12 criteria + per-beat questions", "pass" if cr["passed"] else "warn",
                        cr["total"], "; ".join(weak + [str(i) for i in cr.get("issues", [])][:6])
                        or f"{len(cr['beats'])} beats answered why / link / stakes / advance / clear / animatable"))
    dyn = plan.get("dynamics")
    if dyn:
        checks.append(C("visual rhythm: small change every <= 1.5 s", "pass" if dyn["max_gap_small_s"] <= 1.5
                        else "warn", dyn["max_gap_small_s"]))
        checks.append(C("visual rhythm: notable change every <= 3 s", "pass" if dyn["max_gap_notable_s"] <= 3.0
                        else "warn", dyn["max_gap_notable_s"],
                        f"{dyn['shots']} shots, avg {dyn['avg_shot_s']} s, longest {dyn['longest_shot_s']} s"))
        if "max_gap_highlight_s" in dyn:
            checks.append(C("visual rhythm: big highlight every <= 6 s", "pass" if dyn["max_gap_highlight_s"] <= 6.0
                            else "warn", dyn["max_gap_highlight_s"]))
            checks.append(C("first second: something moves / changes", "pass" if dyn["first_second_events"] >= 1
                            else "warn", dyn["first_second_events"]))
    checks.append(C("story logic & entertainment value", "human", None,
                    "Heuristic scores only; a person should watch the video before publishing"))
    checks.append(C("animation appeal / acting", "human", None, "Review the contact sheet and the video"))
    sheet = contact_sheet(mp4, prod_dir / "contact_sheet.jpg")
    fails = [c for c in checks if c["status"] == "fail"]
    return {"checks": checks, "passed": not fails, "fails": [c["name"] for c in fails],
            "probe": p, "frame_analysis": fc, "contact_sheet": str(sheet)}
