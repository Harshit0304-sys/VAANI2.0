"""
database.py  —  VAANI 2.0  |  Database Layer
==============================================
Implements the ER diagram from the VAANI major project report:
  USER → COMMAND → TASK → RESPONSE (core tables)
  + notes, todos, reminders (Productivity Suite)
  + documents (VAANI Document Studio — PPTX, XLSX, PDF generation history)
  + translation_cache + wiki_cache

Uses ONLY Python standard library — no external database server needed.
Run from backend/ directory; database file is created automatically.
"""

import sqlite3
import threading
import uuid
import os
from datetime import datetime, timedelta

# ── Path ─────────────────────────────────────────────────────────────────────
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vaani.db")

# One SQLite connection per thread (ThreadingHTTPServer spawns one thread/request)
_local = threading.local()

def _conn():
    if not hasattr(_local, "conn"):
        _local.conn = sqlite3.connect(DB_PATH)
        _local.conn.row_factory = sqlite3.Row
        _local.conn.execute("PRAGMA foreign_keys = ON")
        _local.conn.execute("PRAGMA journal_mode = WAL")
    return _local.conn

# ── Schema ────────────────────────────────────────────────────────────────────
SCHEMA = """
-- ER Diagram: core tables
CREATE TABLE IF NOT EXISTS users (
    user_id    TEXT PRIMARY KEY,
    user_name  TEXT NOT NULL,
    input_type TEXT DEFAULT 'voice',
    session_id TEXT
);

CREATE TABLE IF NOT EXISTS commands (
    command_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id          TEXT    NOT NULL,
    command_text     TEXT    NOT NULL,
    intent_type      TEXT,
    language         TEXT    DEFAULT 'en-IN',
    success          INTEGER DEFAULT 1,
    response_time_ms INTEGER DEFAULT 0,
    timestamp        TEXT    DEFAULT (datetime('now','localtime')),
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS tasks (
    task_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    command_id       INTEGER NOT NULL,
    task_name        TEXT,
    exec_status      TEXT    DEFAULT 'success',
    module_used      TEXT,
    response_time_ms INTEGER DEFAULT 0,
    FOREIGN KEY (command_id) REFERENCES commands(command_id)
);

CREATE TABLE IF NOT EXISTS responses (
    response_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    command_id    INTEGER NOT NULL,
    response_text TEXT,
    speech_output INTEGER DEFAULT 1,
    created_at    TEXT    DEFAULT (datetime('now','localtime')),
    FOREIGN KEY (command_id) REFERENCES commands(command_id)
);

-- Productivity Suite
CREATE TABLE IF NOT EXISTS notes (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    content    TEXT    NOT NULL,
    completed  INTEGER DEFAULT 0,
    created_at TEXT    DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS todos (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    content    TEXT    NOT NULL,
    completed  INTEGER DEFAULT 0,
    created_at TEXT    DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS reminders (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    content    TEXT    NOT NULL,
    remind_at  TEXT,
    fired      INTEGER DEFAULT 0,
    created_at TEXT    DEFAULT (datetime('now','localtime'))
);

-- VAANI Autonomous Document Studio History
CREATE TABLE IF NOT EXISTS documents (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    filename      TEXT    NOT NULL,
    file_type     TEXT    NOT NULL,
    topic         TEXT,
    title         TEXT,
    file_url      TEXT    NOT NULL,
    file_size_kb  REAL    DEFAULT 0.0,
    created_at    TEXT    DEFAULT (datetime('now','localtime'))
);

-- API caches — avoid repeat network calls, results persist across restarts
CREATE TABLE IF NOT EXISTS translation_cache (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    source_text     TEXT NOT NULL,
    target_lang     TEXT NOT NULL,
    translated_text TEXT NOT NULL,
    created_at      TEXT DEFAULT (datetime('now','localtime')),
    UNIQUE(source_text, target_lang)
);

CREATE TABLE IF NOT EXISTS wiki_cache (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    query      TEXT NOT NULL UNIQUE,
    extract    TEXT,
    url        TEXT,
    created_at TEXT DEFAULT (datetime('now','localtime'))
);
"""

DEFAULT_USER = "local-user-001"

def init_db():
    """Create schema and seed default user on first run."""
    c = _conn()
    c.executescript(SCHEMA)
    if not c.execute("SELECT 1 FROM users WHERE user_id=?", (DEFAULT_USER,)).fetchone():
        c.execute(
            "INSERT INTO users (user_id, user_name, input_type, session_id) VALUES (?,?,?,?)",
            (DEFAULT_USER, "Student", "voice", str(uuid.uuid4())),
        )
    c.commit()

# ── Command logging (feeds the Analytics Dashboard) ───────────────────────────
def log_command(text, intent, lang, success, rt_ms, response_text=""):
    c = _conn()
    cur = c.execute(
        "INSERT INTO commands (user_id,command_text,intent_type,language,success,response_time_ms)"
        " VALUES (?,?,?,?,?,?)",
        (DEFAULT_USER, text, intent, lang, 1 if success else 0, rt_ms),
    )
    cid = cur.lastrowid
    c.execute(
        "INSERT INTO tasks (command_id,task_name,exec_status,module_used,response_time_ms)"
        " VALUES (?,?,?,?,?)",
        (cid, intent, "success" if success else "failed", intent, rt_ms),
    )
    c.execute(
        "INSERT INTO responses (command_id,response_text,speech_output) VALUES (?,?,1)",
        (cid, response_text),
    )
    c.commit()
    return cid

# ── Analytics aggregation ─────────────────────────────────────────────────────
def get_analytics():
    c = _conn()
    total   = c.execute("SELECT COUNT(*) n FROM commands").fetchone()["n"]
    success = c.execute("SELECT COUNT(*) n FROM commands WHERE success=1").fetchone()["n"]
    avg_rt  = c.execute("SELECT AVG(response_time_ms) a FROM commands").fetchone()["a"] or 0

    top_intents = c.execute(
        "SELECT intent_type, COUNT(*) cnt FROM commands "
        "WHERE intent_type IS NOT NULL "
        "GROUP BY intent_type ORDER BY cnt DESC LIMIT 8"
    ).fetchall()

    lang_breakdown = c.execute(
        "SELECT language, COUNT(*) cnt FROM commands "
        "GROUP BY language ORDER BY cnt DESC"
    ).fetchall()

    daily = []
    for i in range(6, -1, -1):
        day = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
        n = c.execute(
            "SELECT COUNT(*) n FROM commands WHERE date(timestamp)=?", (day,)
        ).fetchone()["n"]
        daily.append({"date": day, "count": n})

    recent = c.execute(
        "SELECT command_text, intent_type, language, success, response_time_ms, timestamp "
        "FROM commands ORDER BY command_id DESC LIMIT 10"
    ).fetchall()

    doc_count = c.execute("SELECT COUNT(*) n FROM documents").fetchone()["n"]

    return {
        "total_commands":       total,
        "success_count":        success,
        "success_rate":         round((success / total) * 100, 1) if total else 0,
        "avg_response_time_ms": round(avg_rt, 1),
        "total_documents":      doc_count,
        "top_intents":          [dict(r) for r in top_intents],
        "language_breakdown":   [dict(r) for r in lang_breakdown],
        "daily_activity":       daily,
        "recent_commands":      [dict(r) for r in recent],
    }

# ── Documents CRUD ────────────────────────────────────────────────────────────
def log_document(filename, file_type, topic, title, file_url, size_kb):
    c = _conn()
    cur = c.execute(
        "INSERT INTO documents (filename, file_type, topic, title, file_url, file_size_kb)"
        " VALUES (?,?,?,?,?,?)",
        (filename, file_type, topic, title, file_url, size_kb),
    )
    c.commit()
    return cur.lastrowid

def list_documents():
    return [dict(r) for r in _conn().execute("SELECT * FROM documents ORDER BY id DESC").fetchall()]

def delete_document(doc_id):
    c = _conn()
    r = c.execute("SELECT filename FROM documents WHERE id=?", (doc_id,)).fetchone()
    if r:
        fpath = os.path.join(os.path.dirname(os.path.abspath(__file__)), "generated", r["filename"])
        if os.path.exists(fpath):
            try:
                os.remove(fpath)
            except Exception:
                pass
    c.execute("DELETE FROM documents WHERE id=?", (doc_id,))
    c.commit()

# ── Notes CRUD ────────────────────────────────────────────────────────────────
def list_notes():
    return [dict(r) for r in _conn().execute("SELECT * FROM notes ORDER BY id DESC").fetchall()]

def add_note(content):
    c = _conn()
    nid = c.execute("INSERT INTO notes (content) VALUES (?)", (content,)).lastrowid
    c.commit()
    return nid

def update_note(nid, completed):
    c = _conn()
    c.execute("UPDATE notes SET completed=? WHERE id=?", (1 if completed else 0, nid))
    c.commit()

def delete_note(nid):
    c = _conn()
    c.execute("DELETE FROM notes WHERE id=?", (nid,))
    c.commit()

# ── Todos CRUD ────────────────────────────────────────────────────────────────
def list_todos():
    return [dict(r) for r in _conn().execute(
        "SELECT * FROM todos ORDER BY completed ASC, id DESC"
    ).fetchall()]

def add_todo(content):
    c = _conn()
    tid = c.execute("INSERT INTO todos (content) VALUES (?)", (content,)).lastrowid
    c.commit()
    return tid

def update_todo(tid, completed):
    c = _conn()
    c.execute("UPDATE todos SET completed=? WHERE id=?", (1 if completed else 0, tid))
    c.commit()

def delete_todo(tid):
    c = _conn()
    c.execute("DELETE FROM todos WHERE id=?", (tid,))
    c.commit()

# ── Reminders CRUD ────────────────────────────────────────────────────────────
def list_reminders():
    return [dict(r) for r in _conn().execute(
        "SELECT * FROM reminders ORDER BY fired ASC, remind_at ASC"
    ).fetchall()]

def add_reminder(content, remind_at):
    c = _conn()
    rid = c.execute(
        "INSERT INTO reminders (content,remind_at) VALUES (?,?)", (content, remind_at)
    ).lastrowid
    c.commit()
    return rid

def delete_reminder(rid):
    c = _conn()
    c.execute("DELETE FROM reminders WHERE id=?", (rid,))
    c.commit()

def due_reminders():
    """Return reminders whose time has passed and haven't fired yet, then mark them fired."""
    c = _conn()
    now = datetime.now().strftime("%Y-%m-%dT%H:%M")
    rows = c.execute(
        "SELECT * FROM reminders WHERE fired=0 AND remind_at<=? ORDER BY remind_at ASC",
        (now,),
    ).fetchall()
    if rows:
        ids = [(r["id"],) for r in rows]
        c.executemany("UPDATE reminders SET fired=1 WHERE id=?", ids)
        c.commit()
    return [dict(r) for r in rows]

# ── Translation cache ─────────────────────────────────────────────────────────
def cache_get_translation(text, lang):
    r = _conn().execute(
        "SELECT translated_text FROM translation_cache WHERE source_text=? AND target_lang=?",
        (text, lang),
    ).fetchone()
    return r["translated_text"] if r else None

def cache_set_translation(text, lang, translated):
    c = _conn()
    c.execute(
        "INSERT OR REPLACE INTO translation_cache (source_text,target_lang,translated_text)"
        " VALUES (?,?,?)",
        (text, lang, translated),
    )
    c.commit()

# ── Wikipedia cache ───────────────────────────────────────────────────────────
def cache_get_wiki(query):
    r = _conn().execute(
        "SELECT extract, url FROM wiki_cache WHERE query=?", (query.lower(),)
    ).fetchone()
    return dict(r) if r else None

def cache_set_wiki(query, extract, url):
    c = _conn()
    c.execute(
        "INSERT OR REPLACE INTO wiki_cache (query,extract,url) VALUES (?,?,?)",
        (query.lower(), extract, url),
    )
    c.commit()
