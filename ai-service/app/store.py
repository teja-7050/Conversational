"""SQLite storage for conversation turns (memory + evaluation log) and the document list."""
import json
import sqlite3
import threading
import time

from . import config

_lock = threading.Lock()
_db = sqlite3.connect(config.DB_PATH, check_same_thread=False)
_db.row_factory = sqlite3.Row
_db.executescript("""
CREATE TABLE IF NOT EXISTS turns (
    id TEXT PRIMARY KEY, session_id TEXT NOT NULL, created_at REAL NOT NULL,
    question TEXT NOT NULL, rewritten_query TEXT, answer TEXT NOT NULL, outcome TEXT NOT NULL,
    citations TEXT NOT NULL, verdicts TEXT NOT NULL, retries INTEGER NOT NULL, timings TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS turns_by_session ON turns (session_id, created_at);
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, sha256 TEXT NOT NULL UNIQUE,
    pages INTEGER NOT NULL, chunks INTEGER NOT NULL, added_at REAL NOT NULL
);
""")
_JSON_FIELDS = ("citations", "verdicts", "timings")


def _write(sql: str, args: tuple = ()) -> None:
    with _lock, _db:
        _db.execute(sql, args)


def _read(sql: str, args: tuple = ()) -> list[dict]:
    with _lock:
        rows = [dict(r) for r in _db.execute(sql, args)]
    for row in rows:
        for field in _JSON_FIELDS:
            if field in row:
                row[field] = json.loads(row[field])
    return rows


def save_turn(turn: dict) -> None:
    _write("INSERT INTO turns VALUES (?,?,?,?,?,?,?,?,?,?,?)", (
        turn["id"], turn["session_id"], time.time(), turn["question"], turn["rewritten_query"],
        turn["answer"], turn["outcome"], json.dumps(turn["citations"], ensure_ascii=False),
        json.dumps(turn["verdicts"], ensure_ascii=False), turn["retries"], json.dumps(turn["timings"])))


def update_timings(turn_id: str, timings: dict) -> None:
    _write("UPDATE turns SET timings=? WHERE id=?", (json.dumps(timings), turn_id))


def recent_turns(session_id: str, limit: int) -> list[dict]:
    rows = _read("SELECT * FROM turns WHERE session_id=? ORDER BY created_at DESC LIMIT ?", (session_id, limit))
    return rows[::-1]


def all_turns(limit: int = 100) -> list[dict]:
    return _read("SELECT * FROM turns ORDER BY created_at DESC LIMIT ?", (limit,))


def delete_session(session_id: str) -> None:
    _write("DELETE FROM turns WHERE session_id=?", (session_id,))


def add_document(doc: dict) -> None:
    _write("INSERT OR REPLACE INTO documents VALUES (?,?,?,?,?,?)",
           (doc["id"], doc["name"], doc["sha256"], doc["pages"], doc["chunks"], time.time()))


def documents() -> list[dict]:
    return _read("SELECT * FROM documents ORDER BY added_at DESC")


def find_document(**by) -> dict | None:
    (field, value), = by.items()
    assert field in ("id", "sha256")
    return next(iter(_read(f"SELECT * FROM documents WHERE {field}=?", (value,))), None)


def delete_document(doc_id: str) -> None:
    _write("DELETE FROM documents WHERE id=?", (doc_id,))
