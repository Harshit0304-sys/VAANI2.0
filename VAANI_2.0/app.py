# -*- coding: utf-8 -*-
"""
================================================================================
  VAANI 2.0 — AI Voice Assistant & Engineering Studio (ALL-IN-ONE STANDALONE)
  Virtual Artificial Assistant for Natural Interaction
  Department of Computer Science & Engineering | Major Project AY 2024-2025
================================================================================
"""
import http.server
import socketserver
import sqlite3
import threading
import uuid
import os
import sys
import re
import math
import time
import json
import webbrowser
import urllib.parse
from datetime import datetime, timedelta

try:
    import psutil
except ImportError:
    psutil = None

HOST = "127.0.0.1"
PORT = 3000
URL = f"http://{HOST}:{PORT}/"
START_TIME = time.time()

APP_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(APP_DIR, "frontend")
GENERATED_DIR = os.path.join(APP_DIR, "generated")
os.makedirs(GENERATED_DIR, exist_ok=True)
DB_PATH = os.path.join(APP_DIR, "vaani.db")

# ──────────────────────────────────────────────────────────────────────────────
#  1. SQLITE DATABASE LAYER (WAL Mode, 10 Tables)
# ──────────────────────────────────────────────────────────────────────────────
_local = threading.local()

def _conn():
    if not hasattr(_local, "conn"):
        _local.conn = sqlite3.connect(DB_PATH)
        _local.conn.row_factory = sqlite3.Row
        _local.conn.execute("PRAGMA foreign_keys = ON")
        _local.conn.execute("PRAGMA journal_mode = WAL")
    return _local.conn

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (user_id TEXT PRIMARY KEY, user_name TEXT NOT NULL, input_type TEXT DEFAULT 'voice', session_id TEXT);
CREATE TABLE IF NOT EXISTS commands (command_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT NOT NULL, command_text TEXT NOT NULL, intent_type TEXT, language TEXT DEFAULT 'en-IN', success INTEGER DEFAULT 1, response_time_ms INTEGER DEFAULT 0, timestamp TEXT DEFAULT (datetime('now','localtime')), FOREIGN KEY (user_id) REFERENCES users(user_id));
CREATE TABLE IF NOT EXISTS tasks (task_id INTEGER PRIMARY KEY AUTOINCREMENT, command_id INTEGER NOT NULL, task_name TEXT, exec_status TEXT DEFAULT 'success', module_used TEXT, response_time_ms INTEGER DEFAULT 0, FOREIGN KEY (command_id) REFERENCES commands(command_id));
CREATE TABLE IF NOT EXISTS responses (response_id INTEGER PRIMARY KEY AUTOINCREMENT, command_id INTEGER NOT NULL, response_text TEXT, speech_output INTEGER DEFAULT 1, created_at TEXT DEFAULT (datetime('now','localtime')), FOREIGN KEY (command_id) REFERENCES commands(command_id));
CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY AUTOINCREMENT, content TEXT NOT NULL, completed INTEGER DEFAULT 0, created_at TEXT DEFAULT (datetime('now','localtime')));
CREATE TABLE IF NOT EXISTS todos (id INTEGER PRIMARY KEY AUTOINCREMENT, content TEXT NOT NULL, completed INTEGER DEFAULT 0, created_at TEXT DEFAULT (datetime('now','localtime')));
CREATE TABLE IF NOT EXISTS reminders (id INTEGER PRIMARY KEY AUTOINCREMENT, content TEXT NOT NULL, remind_at TEXT, fired INTEGER DEFAULT 0, created_at TEXT DEFAULT (datetime('now','localtime')));
CREATE TABLE IF NOT EXISTS documents (id INTEGER PRIMARY KEY AUTOINCREMENT, filename TEXT NOT NULL, file_type TEXT NOT NULL, topic TEXT, title TEXT, file_url TEXT NOT NULL, file_size_kb REAL DEFAULT 0.0, created_at TEXT DEFAULT (datetime('now','localtime')));
CREATE TABLE IF NOT EXISTS translation_cache (id INTEGER PRIMARY KEY AUTOINCREMENT, source_text TEXT NOT NULL, target_lang TEXT NOT NULL, translated_text TEXT NOT NULL, created_at TEXT DEFAULT (datetime('now','localtime')), UNIQUE(source_text, target_lang));
CREATE TABLE IF NOT EXISTS wiki_cache (id INTEGER PRIMARY KEY AUTOINCREMENT, query TEXT NOT NULL UNIQUE, extract TEXT, url TEXT, created_at TEXT DEFAULT (datetime('now','localtime')));
"""

DEFAULT_USER = "local-user-001"

def init_db():
    c = _conn()
    c.executescript(SCHEMA)
    if not c.execute("SELECT 1 FROM users WHERE user_id=?", (DEFAULT_USER,)).fetchone():
        c.execute("INSERT INTO users (user_id, user_name, input_type, session_id) VALUES (?,?,?,?)", (DEFAULT_USER, "Student", "voice", str(uuid.uuid4())))
    c.commit()

def log_command(text, intent, lang, success, rt_ms, response_text=""):
    c = _conn()
    cur = c.execute("INSERT INTO commands (user_id,command_text,intent_type,language,success,response_time_ms) VALUES (?,?,?,?,?,?)", (DEFAULT_USER, text, intent, lang, 1 if success else 0, rt_ms))
    cid = cur.lastrowid
    c.execute("INSERT INTO tasks (command_id,task_name,exec_status,module_used,response_time_ms) VALUES (?,?,?,?,?)", (cid, intent, "success" if success else "failed", intent, rt_ms))
    c.execute("INSERT INTO responses (command_id,response_text,speech_output) VALUES (?,?,1)", (cid, response_text))
    c.commit()
    return cid

def get_analytics():
    c = _conn()
    total = c.execute("SELECT COUNT(*) n FROM commands").fetchone()["n"]
    success = c.execute("SELECT COUNT(*) n FROM commands WHERE success=1").fetchone()["n"]
    avg_rt = c.execute("SELECT AVG(response_time_ms) a FROM commands").fetchone()["a"] or 0
    top_intents = c.execute("SELECT intent_type, COUNT(*) cnt FROM commands WHERE intent_type IS NOT NULL GROUP BY intent_type ORDER BY cnt DESC LIMIT 8").fetchall()
    lang_breakdown = c.execute("SELECT language, COUNT(*) cnt FROM commands GROUP BY language ORDER BY cnt DESC").fetchall()
    daily = []
    for i in range(6, -1, -1):
        day = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
        n = c.execute("SELECT COUNT(*) n FROM commands WHERE date(timestamp)=?", (day,)).fetchone()["n"]
        daily.append({"date": day, "count": n})
    recent = c.execute("SELECT command_text, intent_type, language, success, response_time_ms, timestamp FROM commands ORDER BY command_id DESC LIMIT 10").fetchall()
    doc_count = c.execute("SELECT COUNT(*) n FROM documents").fetchone()["n"]
    return {
        "total_commands": total,
        "success_count": success,
        "success_rate": round((success / total) * 100, 1) if total else 0,
        "avg_response_time_ms": round(avg_rt, 1),
        "total_documents": doc_count,
        "top_intents": [dict(r) for r in top_intents],
        "language_breakdown": [dict(r) for r in lang_breakdown],
        "daily_activity": daily,
        "recent_commands": [dict(r) for r in recent],
    }

def list_notes():
    return [dict(r) for r in _conn().execute("SELECT * FROM notes ORDER BY id DESC").fetchall()]

def add_note(content):
    c = _conn()
    nid = c.execute("INSERT INTO notes (content) VALUES (?)", (content,)).lastrowid
    c.commit()
    return nid

def delete_note(nid):
    c = _conn()
    c.execute("DELETE FROM notes WHERE id=?", (nid,))
    c.commit()

def list_todos():
    return [dict(r) for r in _conn().execute("SELECT * FROM todos ORDER BY completed ASC, id DESC").fetchall()]

def add_todo(content):
    c = _conn()
    tid = c.execute("INSERT INTO todos (content) VALUES (?)", (content,)).lastrowid
    c.commit()
    return tid

def toggle_todo(tid):
    c = _conn()
    c.execute("UPDATE todos SET completed = CASE WHEN completed = 1 THEN 0 ELSE 1 END WHERE id=?", (tid,))
    c.commit()

def delete_todo(tid):
    c = _conn()
    c.execute("DELETE FROM todos WHERE id=?", (tid,))
    c.commit()

# ──────────────────────────────────────────────────────────────────────────────
#  2. HTTP HANDLER & API DISPATCHER
# ──────────────────────────────────────────────────────────────────────────────
class VaaniRequestHandler(http.server.SimpleHTTPRequestHandler):
    def send_json(self, data, status=200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/analytics":
            self.send_json(get_analytics())
        elif path == "/api/notes":
            self.send_json(list_notes())
        elif path == "/api/todos":
            self.send_json(list_todos())
        elif path in ("/", "/index.html"):
            index_path = os.path.join(FRONTEND_DIR, "index.html")
            if os.path.exists(index_path):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                with open(index_path, "rb") as f:
                    content = f.read()
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
            else:
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                html = "<html><body><h2>VAANI 2.0 Backend Running</h2><p>Place your <code>index.html</code> inside <code>frontend/</code> to load your UI.</p></body></html>"
                self.end_headers()
                self.wfile.write(html.encode("utf-8"))
        else:
            # Serve static files from frontend/
            file_path = os.path.join(FRONTEND_DIR, path.lstrip("/"))
            if os.path.exists(file_path) and os.path.isfile(file_path):
                self.path = "/frontend/" + path.lstrip("/")
                return super().do_GET()
            else:
                self.send_error(404, "File Not Found")

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        length = int(self.headers.get("Content-Length", 0))
        post_data = self.rfile.read(length) if length > 0 else b"{}"
        try:
            payload = json.loads(post_data.decode("utf-8"))
        except Exception:
            payload = {}

        if parsed.path == "/api/command":
            t0 = time.time()
            text = payload.get("command", "").strip()
            response_text = f"Processed: {text}"
            rt_ms = int((time.time() - t0) * 1000)
            log_command(text, "general", "en-IN", True, rt_ms, response_text)
            self.send_json({"status": "success", "response": response_text, "rt_ms": rt_ms})

        elif parsed.path == "/api/todos":
            content = payload.get("content", "").strip()
            if content:
                tid = add_todo(content)
                self.send_json({"status": "success", "id": tid})
            else:
                self.send_json({"error": "Empty content"}, status=400)

        elif parsed.path == "/api/notes":
            content = payload.get("content", "").strip()
            if content:
                nid = add_note(content)
                self.send_json({"status": "success", "id": nid})
            else:
                self.send_json({"error": "Empty content"}, status=400)
        else:
            self.send_error(404, "API endpoint not found")

# ──────────────────────────────────────────────────────────────────────────────
#  3. SERVER INITIALIZATION & MAIN LOOP
# ──────────────────────────────────────────────────────────────────────────────
class ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True

def run():
    init_db()
    server_address = (HOST, PORT)
    httpd = ThreadedHTTPServer(server_address, VaaniRequestHandler)
    print(f"==================================================")
    print(f"  VAANI 2.0 Server Active at: {URL}")
    print(f"  Serving UI from: {FRONTEND_DIR}")
    print(f"  Database connected: {DB_PATH}")
    print(f"==================================================")
    
    # Auto-open browser after a short delay
    threading.Timer(1.0, lambda: webbrowser.open(URL)).start()
    
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down VAANI 2.0...")
        httpd.shutdown()
        httpd.server_close()

if __name__ == "__main__":
    run()