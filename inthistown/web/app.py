"""Local web app (FastAPI). Start with  python -m inthistown web  -> http://127.0.0.1:8765

Everything runs on this computer; nothing is uploaded anywhere.  The app
never publishes videos: it only prepares files + metadata for manual upload.
"""
from __future__ import annotations

import io
import json
import logging
import shutil
import threading
import time
import uuid
import webbrowser
import zipfile
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile, File, Body
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse, HTMLResponse

from .. import db
from ..config import ROOT, load_config, path, save_user_overrides, setup_logging

log = logging.getLogger("web")
STATIC = Path(__file__).parent / "static"
app = FastAPI(title="In This Town Shorts Generator")
_queue = None
_lock = threading.Lock()


def queue():
    global _queue
    with _lock:
        if _queue is None:
            from ..pipeline import JobQueue
            _queue = JobQueue()
        return _queue


def _out_dir() -> Path:
    return path(load_config()["paths"]["output_dir"])


def _prod_dir(pid: str) -> Path:
    if not pid.replace("-", "").isalnum():
        raise HTTPException(400, "bad id")
    d = _out_dir() / pid
    if not d.exists():
        raise HTTPException(404, "production not found")
    return d


def _jread(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


# ------------------------------------------------------------------ pages
@app.get("/", response_class=HTMLResponse)
def index():
    return (STATIC / "index.html").read_text(encoding="utf-8")


@app.get("/static/{name}")
def static(name: str):
    f = STATIC / name
    if not f.exists() or f.parent != STATIC:
        raise HTTPException(404)
    return FileResponse(f)


# ------------------------------------------------------------------ status
@app.get("/api/status")
def status():
    cfg = load_config()
    from ..audio.mixer import music_file
    from ..story import llm
    mf, present = music_file(cfg)
    return {"music": {"file": str(mf), "user_file": present, "present": present,
                      "rights_confirmed": bool(cfg["audio"].get("music_rights_confirmed")),
                      "configured_path": cfg["audio"]["music_path"]},
            "ollama": llm.available(cfg["story"]["ollama_url"]),
            "voice": cfg["tts"]["voice"], "speed": cfg["tts"]["speed"],
            "render": {k: cfg["render"].get(k) for k in ("engine", "scale", "eevee_samples", "workers")},
            "stories_used": len(db.used_stories()),
            "video": {k: cfg["video"][k] for k in ("width", "height", "fps", "max_seconds")}}


# ------------------------------------------------------------------ stories
@app.post("/api/story/preview")
def story_preview(body: dict = Body(default={})):
    from ..story.generator import generate_story, StoryError
    try:
        st = generate_story(idea=body.get("idea") or None, theme=body.get("theme") or None,
                            script=body.get("script") or None)
    except StoryError as e:
        raise HTTPException(409, str(e))
    return st


@app.get("/api/story/themes")
def themes():
    from ..story.kits import KITS
    return sorted({k["theme"] for k in KITS})


@app.get("/api/stories")
def stories():
    with db._LOCK, db._conn() as c:
        rows = c.execute("SELECT id, created, source, title, score, used, text FROM stories ORDER BY created DESC "
                         "LIMIT 300").fetchall()
    return [dict(r) for r in rows]


# ------------------------------------------------------------------ jobs
@app.post("/api/jobs")
def submit(body: dict = Body(...)):
    kind = body.get("kind", "produce")
    count = max(1, min(50, int(body.get("count", 1))))
    jobs = []
    if kind == "produce":
        story = body.get("story")
        for i in range(count):
            jobs.append(queue().submit("produce", idea=body.get("idea") or None, theme=body.get("theme") or None,
                                       script=body.get("script") or None, story=story if i == 0 else None))
    elif kind in ("regenerate_shot", "resume"):
        _prod_dir(body["pid"])
        jobs.append(queue().submit(kind, pid=body["pid"], shot=body.get("shot")))
    else:
        raise HTTPException(400, "unknown job kind")
    return jobs


@app.get("/api/jobs")
def jobs():
    return queue().list()


@app.post("/api/jobs/{jid}/cancel")
def cancel(jid: str):
    return {"ok": queue().cancel(jid)}


# ------------------------------------------------------------------ productions
@app.get("/api/productions")
def productions():
    out = []
    for r in db.list_productions():
        d = _out_dir() / r["id"]
        out.append({**r, "has_video": (d / "final.mp4").exists(),
                    "title": (r.get("meta") or {}).get("title") if isinstance(r.get("meta"), dict) else None})
    return out


@app.get("/api/productions/{pid}")
def production(pid: str):
    d = _prod_dir(pid)
    plan = _jread(d / "plan.json") or {}
    return {"id": pid, "db": db.get_production(pid), "story": _jread(d / "story.json"),
            "qa": _jread(d / "qa.json"), "meta": _jread(d / "metadata.json"),
            "shots": plan.get("shots", []), "duration": plan.get("duration"), "issues": plan.get("issues", []),
            "files": sorted(p.name for p in d.iterdir() if p.is_file())}


@app.get("/api/productions/{pid}/file/{name}")
def prod_file(pid: str, name: str):
    d = _prod_dir(pid)
    f = d / name
    if f.parent != d or not f.exists():
        raise HTTPException(404)
    return FileResponse(f)


@app.get("/api/productions/{pid}/shot/{sid}.jpg")
def shot_thumb(pid: str, sid: int):
    d = _prod_dir(pid)
    plan = _jread(d / "plan.json")
    s = plan["shots"][sid]
    f = (s["f0"] + s["f1"]) // 2
    for ext in ("jpg", "png"):
        p = d / "frames" / f"{f:05d}.{ext}"
        if p.exists():
            return FileResponse(p)
    raise HTTPException(404, "frame not rendered")


@app.post("/api/productions/{pid}/edit")
def edit_story(pid: str, body: dict = Body(...)):
    """Start a new production from an edited copy of this story (texts per beat)."""
    d = _prod_dir(pid)
    story = _jread(d / "story.json")
    texts = body.get("texts", [])
    if len(texts) != len(story["beats"]):
        raise HTTPException(400, "number of sentences must stay the same (use 'own script' for a new layout)")
    from ..story import director
    from ..story.scorer import score_story
    for b, t in zip(story["beats"], texts):
        t = " ".join(t.split())
        if t and t != b["text"]:
            b["text"] = t
            for k in ("hl", "ui"):      # stale highlights/labels are re-derived from the new text
                b.pop(k, None)
    if not story["beats"][0]["text"].lower().startswith("in this town"):
        raise HTTPException(400, "the first sentence must start with 'In this town'")
    try:
        story["beats"], _ = director.direct(story["beats"])
    except Exception:
        pass
    story["id"] = uuid.uuid4().hex[:12]
    story["source"] = "edited"
    story["score"] = score_story(story, [u for u in db.used_stories() if u["id"] != story["id"]])
    db.save_story(story)
    return queue().submit("produce", story=story)


@app.get("/api/productions/{pid}/export")
def export(pid: str):
    d = _prod_dir(pid)
    if not (d / "final.mp4").exists():
        raise HTTPException(404, "video not finished")
    meta = _jread(d / "metadata.json") or {}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        z.write(d / "final.mp4", f"{pid}.mp4")
        txt = (f"TITLE:\n{meta.get('title', '')}\n\nDESCRIPTION:\n{meta.get('description', '')}\n\n"
               f"HASHTAGS:\n{' '.join(meta.get('hashtags', []))}\n\nASSESSMENT:\n"
               + "\n".join(f"- {k}: {v}" for k, v in (meta.get('assessment') or {}).items())
               + "\n\nPOLICY NOTES (read before uploading):\n"
               + "\n".join(f"- {n}" for n in meta.get("policy_notes", [])))
        z.writestr("youtube_metadata.txt", txt)
        for extra in ("qa.json", "contact_sheet.jpg", "story.json"):
            if (d / extra).exists():
                z.write(d / extra, extra)
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/zip",
                             headers={"Content-Disposition": f'attachment; filename="{pid}.zip"'})


@app.post("/api/productions/{pid}/approve")
def approve(pid: str):
    """Marks a video as reviewed by a human. Publishing itself is always done by the user on YouTube."""
    d = _prod_dir(pid)
    (d / "APPROVED_BY_USER.txt").write_text(time.strftime("%Y-%m-%d %H:%M:%S"), encoding="utf-8")
    return {"ok": True, "note": "Marked as reviewed. Upload it yourself in YouTube Studio."}


@app.get("/api/productions/{pid}/log")
def prod_log(pid: str):
    d = _prod_dir(pid)
    f = d / "render.log"
    tail = f.read_text(encoding="utf-8", errors="replace")[-4000:] if f.exists() else ""
    r = db.get_production(pid) or {}
    return {"error": r.get("error"), "render_log_tail": tail}


# ------------------------------------------------------------------ voice + music
VOICE_CACHE = {}


@app.get("/api/voices")
def voices():
    cfg = load_config()
    d = path(cfg["tts"]["model_dir"]) / "voices"
    out = sorted(p.stem for p in d.glob("*.bin"))
    # blends (style-vector mix inside the model, see tools/voice_test.py) - the tested favourites first
    blends = ["am_michael:0.5+am_puck:0.5", "am_michael:0.6+am_fenrir:0.4", "am_puck:0.6+am_liam:0.4"]
    cur = cfg["tts"]["voice"]
    return list(dict.fromkeys([cur] + blends + out))


@app.post("/api/voice/test")
def voice_test(body: dict = Body(default={})):
    from ..tts.kokoro_engine import KokoroTTS, write_wav
    cfg = load_config()
    voice = body.get("voice") or cfg["tts"]["voice"]
    speed = float(body.get("speed") or cfg["tts"]["speed"])
    text = (body.get("text") or "In this town, every kid gets a number above their head. Mine just said zero.")[:400]
    key = (voice,)
    eng = VOICE_CACHE.get(key) or KokoroTTS(path(cfg["tts"]["model_dir"]), voice, speed)
    VOICE_CACHE[key] = eng
    eng.speed = speed
    audio, words = eng.synthesize(text, cfg["tts"]["sentence_pause"],
                                  stop_pause_max=cfg["tts"].get("stop_pause_max", 0.32),
                                  comma_pause_max=cfg["tts"].get("comma_pause_max", 0.15),
                                  max_chunk_chars=cfg["tts"].get("max_chunk_chars", 110),
                                  max_chunk_sentences=cfg["tts"].get("max_chunk_sentences", 2))
    out = path(cfg["paths"]["cache_dir"]) / "voice_test.wav"
    write_wav(out, audio)
    return {"url": f"/api/cache/voice_test.wav?t={time.time()}", "seconds": round(len(audio) / 24000, 2),
            "words": [w.to_dict() for w in words]}


@app.post("/api/voice/save")
def voice_save(body: dict = Body(...)):
    save_user_overrides({"tts": {"voice": body["voice"], "speed": float(body["speed"])}})
    load_config(reload=True)
    return {"ok": True}


@app.post("/api/music/rights")
def music_rights(body: dict = Body(...)):
    """The user confirms (or withdraws) that they hold the YouTube usage rights for the music file."""
    save_user_overrides({"audio": {"music_rights_confirmed": bool(body.get("confirmed"))}})
    load_config(reload=True)
    return {"ok": True}


@app.post("/api/music/upload")
async def music_upload(file: UploadFile = File(...)):
    ext = Path(file.filename or "x.mp3").suffix.lower()
    if ext not in (".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac"):
        raise HTTPException(400, "unsupported audio format")
    dst = path("assets/music") / f"background{ext}"
    dst.parent.mkdir(parents=True, exist_ok=True)
    with open(dst, "wb") as f:
        shutil.copyfileobj(file.file, f)
    save_user_overrides({"audio": {"music_path": f"assets/music/background{ext}"}})
    load_config(reload=True)
    return {"ok": True, "path": str(dst)}


@app.post("/api/music/test")
def music_test():
    """12 s mix test: narrator + music + ducking + one effect, through the real mixer."""
    from ..tts.kokoro_engine import get_engine, write_wav
    from ..audio.mixer import mix
    cfg = load_config()
    eng = get_engine(cfg)
    audio, _ = eng.synthesize("In this town, the music gets quieter whenever I talk. Listen. Now it is back.",
                              cfg["tts"]["sentence_pause"])
    cache = path(cfg["paths"]["cache_dir"])
    write_wav(cache / "music_test_voice.wav", audio)
    stats = mix(cache / "music_test_voice.wav", 12.0, [{"t": 0.2, "name": "whoosh"}, {"t": 6.0, "name": "ding"}],
                cache / "music_test.wav")
    return {"url": f"/api/cache/music_test.wav?t={time.time()}", **stats}


@app.get("/api/cache/{name}")
def cache_file(name: str):
    d = path(load_config()["paths"]["cache_dir"])
    f = d / name
    if f.parent != d or not f.exists():
        raise HTTPException(404)
    return FileResponse(f)


# ------------------------------------------------------------------ library
@app.get("/api/library")
def library():
    from .. import library as L
    pd = L._preview_dir()
    chars = [{**c, "cached": (pd / f"char_{c['id']}.jpg").exists()} for c in L.characters()]
    locs = [{**l, "cached": (pd / f"loc_{l['id']}.jpg").exists()} for l in L.locations()]
    return {"characters": chars, "locations": locs, "catalogue": L.catalogue()}


_prev_lock = threading.Lock()


@app.get("/api/library/preview/{kind}/{name}.jpg")
def library_preview(kind: str, name: str, force: int = 0):
    from .. import library as L
    with _prev_lock:          # one Blender preview at a time
        try:
            if kind == "char":
                p = L.preview_character(name, bool(force))
            elif kind == "loc":
                p = L.preview_location(name, bool(force))
            elif kind == "cast":
                p = L.preview_cast(bool(force))
            else:
                raise HTTPException(404)
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(500, str(e)[-800:])
    return FileResponse(p)


@app.exception_handler(Exception)
def on_error(request, exc):
    log.exception("API error")
    return JSONResponse({"detail": f"{type(exc).__name__}: {exc}"}, status_code=500)


def serve(host="127.0.0.1", port=8765, open_browser=True):
    import uvicorn
    setup_logging()
    if open_browser:
        threading.Timer(1.5, lambda: webbrowser.open(f"http://{host}:{port}")).start()
    print(f"In This Town generator running at http://{host}:{port}  (Ctrl+C to stop)")
    uvicorn.run(app, host=host, port=port, log_level="warning")
