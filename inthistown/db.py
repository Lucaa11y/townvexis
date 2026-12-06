"""SQLite storage: stories (for de-duplication) and production history."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path

from .config import load_config, path

_LOCK = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS stories (
    id TEXT PRIMARY KEY,
    created REAL,
    kit TEXT,
    branch TEXT,
    source TEXT,
    title TEXT,
    text TEXT,
    score REAL,
    data TEXT,
    used INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS productions (
    id TEXT PRIMARY KEY,
    story_id TEXT,
    created REAL,
    updated REAL,
    status TEXT,
    step TEXT,
    progress REAL,
    video TEXT,
    qa TEXT,
    meta TEXT,
    error TEXT
);
"""


def _conn() -> sqlite3.Connection:
    db = path(load_config()["paths"]["database"])
    db.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(db, timeout=30)
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    return c


def save_story(story: dict, used: bool = False):
    with _LOCK, _conn() as c:
        c.execute("INSERT OR REPLACE INTO stories VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (story["id"], time.time(), story.get("kit"), story.get("branch"), story.get("source"),
                   story.get("title"), story_text(story), story.get("score", {}).get("total", 0),
                   json.dumps(story), int(used)))


def mark_used(story_id: str):
    with _LOCK, _conn() as c:
        c.execute("UPDATE stories SET used=1 WHERE id=?", (story_id,))


def release(story_id: str):
    with _LOCK, _conn() as c:
        c.execute("UPDATE stories SET used=0 WHERE id=?", (story_id,))


def used_stories() -> list[dict]:
    with _LOCK, _conn() as c:
        rows = c.execute("SELECT id, kit, branch, text FROM stories WHERE used=1").fetchall()
    return [dict(r) for r in rows]


def get_story(story_id: str) -> dict | None:
    with _LOCK, _conn() as c:
        r = c.execute("SELECT data FROM stories WHERE id=?", (story_id,)).fetchone()
    return json.loads(r["data"]) if r else None


def upsert_production(pid: str, **fields):
    fields["updated"] = time.time()
    with _LOCK, _conn() as c:
        exists = c.execute("SELECT 1 FROM productions WHERE id=?", (pid,)).fetchone()
        for k in ("qa", "meta"):
            if k in fields and not isinstance(fields[k], str):
                fields[k] = json.dumps(fields[k])
        if not exists:
            fields.setdefault("created", time.time())
            cols = ["id"] + list(fields)
            c.execute(f"INSERT INTO productions ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                      [pid] + list(fields.values()))
        else:
            sets = ",".join(f"{k}=?" for k in fields)
            c.execute(f"UPDATE productions SET {sets} WHERE id=?", list(fields.values()) + [pid])


def list_productions(limit: int = 200) -> list[dict]:
    with _LOCK, _conn() as c:
        rows = c.execute("SELECT * FROM productions ORDER BY created DESC LIMIT ?", (limit,)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        for k in ("qa", "meta"):
            try:
                d[k] = json.loads(d[k]) if d[k] else None
            except Exception:
                pass
        out.append(d)
    return out


def get_production(pid: str) -> dict | None:
    for p in list_productions(10000):
        if p["id"] == pid:
            return p
    return None


def story_text(story: dict) -> str:
    return " ".join(b["text"] for b in story["beats"])
