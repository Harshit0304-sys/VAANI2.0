"""
server.py  —  VAANI 2.0  |  REST API Backend
=============================================
A ThreadingHTTPServer that serves:
  • Static frontend files     (GET /, /css/*, /js/*)
  • Generated document files  (GET /generated/* — PPTX, XLSX, PDF)
  • 24 REST API endpoints     (JSON, CORS-enabled)

Autonomous Document Studio APIs:
  POST /api/generate/ppt      → Generate PowerPoint presentation (.pptx)
  POST /api/generate/excel    → Generate Excel spreadsheet (.xlsx)
  POST /api/generate/pdf      → Generate publication-quality PDF report (.pdf)
  GET  /api/documents         → List all generated documents & metadata
  DEL  /api/documents/<id>    → Delete document
  POST /api/notes/export      → Export notes and tasks to a styled PDF

CSE Code & System APIs:
  GET  /api/system/stats      → Real-time CPU, RAM, Disk, OS & Uptime stats
  POST /api/code/generate     → CSE Code Generator & Explainer
  POST /api/code/run          → Python Code Execution Sandbox (Subprocess)

Productivity & Intelligence APIs:
  GET  /api/notes, POST, PUT, DEL
  GET  /api/todos, POST, PUT, DEL
  GET  /api/reminders, POST, DEL, GET /due
  GET  /api/translate, /api/wiki, /api/ask, /api/analytics, /api/log
"""

import http.server
import socketserver
import json
import os
import re
import sys
import time
import platform
import threading
import subprocess
import webbrowser
import urllib.parse
import urllib.request
import urllib.error
from datetime import datetime

if sys.platform == "win32":
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# ── Path setup ────────────────────────────────────────────────────────────────
BACKEND_DIR   = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT  = os.path.dirname(BACKEND_DIR)
FRONTEND_DIR  = os.path.join(PROJECT_ROOT, "frontend")
GENERATED_DIR = os.path.join(BACKEND_DIR, "generated")
os.makedirs(GENERATED_DIR, exist_ok=True)

sys.path.insert(0, BACKEND_DIR)
import database as db
import knowledge_base as kb
import generator as gen

try:
    import psutil
except ImportError:
    psutil = None

HOST = "127.0.0.1"
PORT = 3000
URL  = f"http://{HOST}:{PORT}/"
START_TIME = time.time()

# ── Language name → BCP-47 / ISO-639 mapping for translation ─────────────────
LANG_NAME_TO_CODE = {
    "english":"en","hindi":"hi","gujarati":"gu","spanish":"es","french":"fr",
    "german":"de","japanese":"ja","chinese":"zh-CN","arabic":"ar","russian":"ru",
    "tamil":"ta","telugu":"te","marathi":"mr","bengali":"bn","kannada":"kn",
    "urdu":"ur","portuguese":"pt","italian":"it","korean":"ko",
}

# ── Helpers ───────────────────────────────────────────────────────────────────
def _jbytes(obj: object) -> bytes:
    return json.dumps(obj, ensure_ascii=False).encode("utf-8")

def _read_body(handler: http.server.BaseHTTPRequestHandler) -> dict:
    n = int(handler.headers.get("Content-Length", 0) or 0)
    if n == 0:
        return {}
    try:
        return json.loads(handler.rfile.read(n).decode("utf-8"))
    except Exception:
        return {}

# ── External free API proxies ─────────────────────────────────────────────────
def _translate(text: str, target: str) -> tuple[str | None, bool]:
    cached = db.cache_get_translation(text, target)
    if cached:
        return cached, True
    try:
        qs = urllib.parse.urlencode({"q": text, "langpair": f"en|{target}"})
        req = urllib.request.Request(
            f"https://api.mymemory.translated.net/get?{qs}",
            headers={"User-Agent": "VAANI-2.0/major-project"}
        )
        with urllib.request.urlopen(req, timeout=7) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        result = data.get("responseData", {}).get("translatedText")
        if result:
            db.cache_set_translation(text, target, result)
            return result, False
    except Exception as e:
        print(f"[translate] {e}")
    return None, False

def _wiki(query: str) -> tuple[str | None, str | None, bool]:
    cached = db.cache_get_wiki(query)
    if cached:
        return cached["extract"], cached["url"], True
    try:
        title = urllib.parse.quote(query.strip().replace(" ", "_"))
        req = urllib.request.Request(
            f"https://en.wikipedia.org/api/rest_v1/page/summary/{title}",
            headers={"User-Agent": "VAANI-2.0/major-project"}
        )
        with urllib.request.urlopen(req, timeout=7) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        extract  = data.get("extract")
        page_url = data.get("content_urls", {}).get("desktop", {}).get("page", "")
        if extract:
            db.cache_set_wiki(query, extract, page_url)
            return extract, page_url, False
    except Exception as e:
        print(f"[wiki] {e}")
    return None, None, False

# ── System Diagnostics ───────────────────────────────────────────────────────
def _get_system_stats() -> dict:
    cpu_percent = 0.0
    ram_percent = 0.0
    ram_used_gb = 0.0
    ram_total_gb = 0.0
    disk_percent = 0.0
    disk_free_gb = 0.0
    battery_info = None

    if psutil:
        try:
            cpu_percent = psutil.cpu_percent(interval=None)
            mem = psutil.virtual_memory()
            ram_percent = mem.percent
            ram_used_gb = round(mem.used / (1024**3), 2)
            ram_total_gb = round(mem.total / (1024**3), 2)
            disk = psutil.disk_usage(os.path.abspath(os.sep))
            disk_percent = disk.percent
            disk_free_gb = round(disk.free / (1024**3), 2)

            if hasattr(psutil, "sensors_battery"):
                bat = psutil.sensors_battery()
                if bat:
                    battery_info = {
                        "percent": bat.percent,
                        "power_plugged": bat.power_plugged
                    }
        except Exception:
            pass

    uptime_sec = int(time.time() - START_TIME)
    uptime_str = f"{uptime_sec // 3600:02d}h {(uptime_sec % 3600) // 60:02d}m {uptime_sec % 60:02d}s"

    return {
        "status": "online",
        "cpu_percent": cpu_percent,
        "ram_percent": ram_percent,
        "ram_used_gb": ram_used_gb,
        "ram_total_gb": ram_total_gb,
        "disk_percent": disk_percent,
        "disk_free_gb": disk_free_gb,
        "battery": battery_info,
        "os_name": f"{platform.system()} {platform.release()}",
        "architecture": platform.machine(),
        "python_version": platform.python_version(),
        "uptime": uptime_str,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

# ── Python Code Execution Sandbox ────────────────────────────────────────────
def _execute_code(code_str: str) -> dict:
    if not code_str or not code_str.strip():
        return {"success": False, "error": "No code provided", "output": ""}

    t0 = time.time()
    try:
        res = subprocess.run(
            [sys.executable, "-c", code_str],
            capture_output=True,
            text=True,
            timeout=4.0
        )
        runtime_ms = round((time.time() - t0) * 1000, 2)
        if res.returncode == 0:
            return {
                "success": True,
                "output": res.stdout or "[Program executed cleanly with no output]",
                "runtime_ms": runtime_ms,
                "exit_code": 0
            }
        else:
            return {
                "success": False,
                "error": res.stderr.strip() or "Runtime error occurred",
                "output": res.stdout,
                "runtime_ms": runtime_ms,
                "exit_code": res.returncode
            }
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "error": "Execution timed out (4.0s limit exceeded). Possible infinite loop.",
            "runtime_ms": 4000.0,
            "exit_code": -1
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "runtime_ms": 0,
            "exit_code": -1
        }

# ── CSE Code Synthesis Helper ────────────────────────────────────────────────
def _generate_code(prompt: str, lang: str = "python") -> dict:
    p_lower = prompt.lower()
    if "binary search" in p_lower:
        code = "def binary_search(arr, target):\n    left, right = 0, len(arr) - 1\n    while left <= right:\n        mid = (left + right) // 2\n        if arr[mid] == target:\n            return mid\n        elif arr[mid] < target:\n            left = mid + 1\n        else:\n            right = mid - 1\n    return -1\n\nnumbers = [10, 23, 35, 48, 59, 70, 88]\ntarget_val = 48\nidx = binary_search(numbers, target_val)\nprint(f'Array: {numbers}')\nprint(f'Target: {target_val} -> Found at index: {idx}')"
        return {
            "title": f"Binary Search ({lang.capitalize()})",
            "code": code,
            "language": lang,
            "complexity": "Time: O(log N) | Space: O(1)",
            "explanation": "Iteratively divides the search space in half. Optimal algorithm for sorted arrays.",
        }
    elif "quicksort" in p_lower or "quick sort" in p_lower:
        code = "def quicksort(arr):\n    if len(arr) <= 1:\n        return arr\n    pivot = arr[len(arr) // 2]\n    left = [x for x in arr if x < pivot]\n    middle = [x for x in arr if x == pivot]\n    right = [x for x in arr if x > pivot]\n    return quicksort(left) + middle + quicksort(right)\n\ndata = [64, 34, 25, 12, 22, 11, 90]\nprint('Original:', data)\nprint('Sorted:  ', quicksort(data))"
        return {
            "title": f"QuickSort Algorithm ({lang.capitalize()})",
            "code": code,
            "language": lang,
            "complexity": "Time: O(N log N) average | Space: O(log N)",
            "explanation": "Divide-and-conquer algorithm partitioning elements around a chosen pivot element.",
        }
    elif "merge sort" in p_lower or "mergesort" in p_lower:
        code = "def merge_sort(arr):\n    if len(arr) <= 1: return arr\n    mid = len(arr) // 2\n    left = merge_sort(arr[:mid])\n    right = merge_sort(arr[mid:])\n    res = []\n    i = j = 0\n    while i < len(left) and j < len(right):\n        if left[i] < right[j]:\n            res.append(left[i]); i += 1\n        else:\n            res.append(right[j]); j += 1\n    res.extend(left[i:]); res.extend(right[j:])\n    return res\n\nprint('Sorted:', merge_sort([38, 27, 43, 3, 9, 82, 10]))"
        return {
            "title": f"Merge Sort Algorithm ({lang.capitalize()})",
            "code": code,
            "language": lang,
            "complexity": "Time: O(N log N) | Space: O(N)",
            "explanation": "Guaranteed O(N log N) stable divide-and-conquer sorting algorithm based on merging.",
        }
    elif "dijkstra" in p_lower or "shortest path" in p_lower:
        code = "import heapq\n\ndef dijkstra(graph, start):\n    distances = {node: float('inf') for node in graph}\n    distances[start] = 0\n    pq = [(0, start)]\n    while pq:\n        curr_dist, curr_node = heapq.heappop(pq)\n        if curr_dist > distances[curr_node]: continue\n        for neighbor, weight in graph[curr_node].items():\n            d = curr_dist + weight\n            if d < distances[neighbor]:\n                distances[neighbor] = d\n                heapq.heappush(pq, (d, neighbor))\n    return distances\n\ng = {'A': {'B': 4, 'C': 2}, 'B': {'A': 4, 'C': 1, 'D': 5}, 'C': {'A': 2, 'B': 1, 'D': 8}, 'D': {'B': 5, 'C': 8}}\nprint('Shortest distances from node A:', dijkstra(g, 'A'))"
        return {
            "title": f"Dijkstra Shortest Path ({lang.capitalize()})",
            "code": code,
            "language": lang,
            "complexity": "Time: O((V + E) log V) | Space: O(V)",
            "explanation": "Finds single-source shortest path in weighted graphs with non-negative edges using a min-heap.",
        }
    elif "fibonacci" in p_lower:
        code = "def fibonacci_dp(n):\n    if n <= 0: return 0\n    if n == 1: return 1\n    a, b = 0, 1\n    for _ in range(2, n + 1):\n        a, b = b, a + b\n    return b\n\nprint([fibonacci_dp(i) for i in range(12)])"
        return {
            "title": f"Fibonacci Dynamic Programming ({lang.capitalize()})",
            "code": code,
            "language": lang,
            "complexity": "Time: O(N) | Space: O(1)",
            "explanation": "Computes the nth Fibonacci number in linear time with constant memory using iterative state transition.",
        }
    elif "linked list" in p_lower:
        code = "class Node:\n    def __init__(self, val):\n        self.val = val\n        self.next = None\n\ndef reverse_list(head):\n    prev = None\n    curr = head\n    while curr:\n        nxt = curr.next\n        curr.next = prev\n        prev = curr\n        curr = nxt\n    return prev\n\nhead = Node(1); head.next = Node(2); head.next.next = Node(3)\nrev = reverse_list(head)\nvals = []\nwhile rev: vals.append(rev.val); rev = rev.next\nprint('Reversed List:', vals)"
        return {
            "title": f"Linked List Reversal ({lang.capitalize()})",
            "code": code,
            "language": lang,
            "complexity": "Time: O(N) | Space: O(1)",
            "explanation": "Reverses a singly linked list in-place in linear time with constant extra pointer space.",
        }
    else:
        code = f"# Autonomous Code Generated by VAANI 2.0 Engine\n# Task: {prompt}\n\ndef solution():\n    print('Executing automated routine for: {prompt}')\n    items = [10, 20, 30, 40, 50]\n    return {{'count': len(items), 'sum': sum(items), 'status': 'success'}}\n\nif __name__ == '__main__':\n    print(solution())"
        return {
            "title": f"Code Solution: {prompt.title()}",
            "code": code,
            "language": lang,
            "complexity": "Time: O(N) | Space: O(1)",
            "explanation": f"Generated structured algorithm for '{prompt}'.",
        }

# ── Request Handler ───────────────────────────────────────────────────────────
class VANIHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=FRONTEND_DIR, **kwargs)

    def log_message(self, fmt, *args):
        if "/api/" in (args[0] if args else "") or "/generated/" in (args[0] if args else ""):
            print(f"  [{self.log_date_time_string()}] {args[0]} {args[1]}")

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin",  "*")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,PUT,DELETE,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _json(self, obj: object, status: int = 200):
        body = _jbytes(obj)
        self.send_response(status)
        self.send_header("Content-Type",   "application/json")
        self.send_header("Content-Length", str(len(body)))
        self._cors()
        self.end_headers()
        self.wfile.write(body)

    def _serve_generated_file(self, filename: str):
        safe_name = os.path.basename(filename)
        filepath = os.path.join(GENERATED_DIR, safe_name)
        if not os.path.exists(filepath):
            return self._json({"error": "File not found"}, 404)
        ext = safe_name.split(".")[-1].lower()
        mime_types = {
            "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "pdf":  "application/pdf",
        }
        content_type = mime_types.get(ext, "application/octet-stream")
        try:
            with open(filepath, "rb") as f:
                content = f.read()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Content-Disposition", f'inline; filename="{safe_name}"')
            self._cors()
            self.end_headers()
            self.wfile.write(content)
        except Exception as e:
            self._json({"error": str(e)}, 500)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path   = parsed.path
        qs     = urllib.parse.parse_qs(parsed.query)
        def q(key, default=""):
            return (qs.get(key) or [default])[0]

        if path.startswith("/generated/"):
            filename = path.replace("/generated/", "")
            return self._serve_generated_file(filename)

        if path == "/api/health":
            return self._json({"status": "ok", "version": "2.0", "engine": "VAANI-Core"})

        if path == "/api/system/stats":
            return self._json(_get_system_stats())

        if path == "/api/documents":
            db_docs = db.list_documents()
            disk_docs = gen.list_generated_documents()
            if not db_docs and disk_docs:
                for d in disk_docs:
                    db.log_document(d["filename"], d["type"], d["filename"], d["filename"], d["file_url"], d["size_kb"])
                db_docs = db.list_documents()
            return self._json(db_docs)

        if path == "/api/analytics":
            return self._json(db.get_analytics())

        if path == "/api/notes":
            return self._json(db.list_notes())

        if path == "/api/todos":
            return self._json(db.list_todos())

        if path == "/api/reminders/due":
            return self._json(db.due_reminders())
        if path == "/api/reminders":
            return self._json(db.list_reminders())

        if path == "/api/translate":
            text   = q("text")
            target = LANG_NAME_TO_CODE.get(q("target").lower(), q("target").lower())
            if not text:
                return self._json({"error": "missing ?text="}, 400)
            result, cached = _translate(text, target)
            if result is None:
                return self._json({"error": "translation service unavailable"}, 502)
            return self._json({"translated": result, "target": target, "cached": cached})

        if path == "/api/wiki":
            query = q("query")
            if not query:
                return self._json({"error": "missing ?query="}, 400)
            extract, url, cached = _wiki(query)
            if extract is None:
                return self._json({"found": False})
            return self._json({"found": True, "extract": extract, "url": url, "cached": cached})

        if path == "/api/ask":
            query = q("query")
            answer, confidence = kb.best_match(query)
            return self._json({"found": answer is not None, "answer": answer,
                               "confidence": confidence})

        if path.startswith("/api/"):
            return self._json({"error": "not found"}, 404)

        return super().do_GET()

    def do_POST(self):
        path = urllib.parse.urlparse(self.path).path
        body = _read_body(self)

        if path == "/api/generate/ppt":
            topic = body.get("topic", "Artificial Intelligence").strip()
            custom_slides = body.get("slides")
            num_slides = int(body.get("num_slides", 4))
            theme = body.get("theme", "dark")
            try:
                res = gen.generate_pptx(topic, custom_slides, num_slides, theme)
                db.log_document(res["filename"], "pptx", topic, res["title"], res["file_url"], res["file_size_kb"])
                return self._json(res, 201)
            except Exception as e:
                return self._json({"error": str(e), "success": False}, 500)

        if path == "/api/generate/excel":
            topic = body.get("topic", "Project Budget").strip()
            title = body.get("title")
            headers = body.get("headers")
            rows = body.get("rows")
            theme = body.get("theme", "cyan")
            try:
                res = gen.generate_xlsx(topic, title, headers, rows, theme)
                db.log_document(res["filename"], "xlsx", topic, res["title"], res["file_url"], res["file_size_kb"])
                return self._json(res, 201)
            except Exception as e:
                return self._json({"error": str(e), "success": False}, 500)

        if path == "/api/generate/pdf":
            topic = body.get("topic", "Technical Architecture").strip()
            title = body.get("title")
            sections = body.get("sections")
            table_data = body.get("table")
            theme = body.get("theme", "modern")
            try:
                res = gen.generate_pdf(topic, title, sections, table_data, theme)
                db.log_document(res["filename"], "pdf", topic, res["title"], res["file_url"], res["file_size_kb"])
                return self._json(res, 201)
            except Exception as e:
                return self._json({"error": str(e), "success": False}, 500)

        if path == "/api/notes/export":
            notes = db.list_notes()
            todos = db.list_todos()
            try:
                res = gen.export_notes_pdf(notes, todos)
                db.log_document(res["filename"], "pdf", "Productivity Export", res["title"], res["file_url"], res["file_size_kb"])
                return self._json(res, 201)
            except Exception as e:
                return self._json({"error": str(e), "success": False}, 500)

        if path == "/api/code/generate":
            prompt = body.get("prompt", "binary search").strip()
            lang = body.get("language", "python").strip()
            res = _generate_code(prompt, lang)
            return self._json(res)

        if path == "/api/code/run":
            code_str = body.get("code", "")
            res = _execute_code(code_str)
            return self._json(res)

        if path == "/api/log":
            cid = db.log_command(
                body.get("command_text", ""),
                body.get("intent_type",  "unknown"),
                body.get("language",     "en-IN"),
                body.get("success",      True),
                int(body.get("response_time_ms", 0)),
                body.get("response_text", ""),
            )
            return self._json({"command_id": cid})

        if path == "/api/notes":
            content = (body.get("content") or "").strip()
            if not content:
                return self._json({"error": "content required"}, 400)
            return self._json({"id": db.add_note(content)}, 201)

        if path == "/api/todos":
            content = (body.get("content") or "").strip()
            if not content:
                return self._json({"error": "content required"}, 400)
            return self._json({"id": db.add_todo(content)}, 201)

        if path == "/api/reminders":
            content   = (body.get("content")   or "").strip()
            remind_at = (body.get("remind_at") or "")
            if not content:
                return self._json({"error": "content required"}, 400)
            return self._json({"id": db.add_reminder(content, remind_at)}, 201)

        return self._json({"error": "not found"}, 404)

    def do_PUT(self):
        path = urllib.parse.urlparse(self.path).path
        body = _read_body(self)
        m = re.match(r"^/api/(notes|todos)/(\d+)$", path)
        if m:
            kind, item_id = m.group(1), int(m.group(2))
            completed = bool(body.get("completed", True))
            (db.update_note if kind == "notes" else db.update_todo)(item_id, completed)
            return self._json({"ok": True})
        return self._json({"error": "not found"}, 404)

    def do_DELETE(self):
        path = urllib.parse.urlparse(self.path).path
        m = re.match(r"^/api/(notes|todos|reminders|documents)/(\d+)$", path)
        if m:
            kind, item_id = m.group(1), int(m.group(2))
            if kind == "documents":
                db.delete_document(item_id)
            else:
                {"notes": db.delete_note, "todos": db.delete_todo,
                 "reminders": db.delete_reminder}[kind](item_id)
            return self._json({"ok": True})
        return self._json({"error": "not found"}, 404)

class VANIServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

def _open_browser():
    time.sleep(1.0)
    for b in ("chrome", "google-chrome", "chromium", "msedge"):
        try:
            webbrowser.get(b).open(URL)
            return
        except Exception:
            pass
    webbrowser.open(URL)

if __name__ == "__main__":
    db.init_db()
    server = VANIServer((HOST, PORT), VANIHandler)
    threading.Thread(target=_open_browser, daemon=True).start()

    print("""
  ██╗   ██╗ █████╗  █████╗ ███╗   ██╗██╗    ██████╗    ██████╗ 
  ██║   ██║██╔══██╗██╔══██╗████╗  ██║██║    ╚════██╗  ██╔═══██╗
  ██║   ██║███████║███████║██╔██╗ ██║██║     █████╔╝  ██║   ██║
  ╚██╗ ██╔╝██╔══██║██╔══██║██║╚██╗██║██║    ██╔═══╝   ██║   ██║
   ╚████╔╝ ██║  ██║██║  ██║██║ ╚████║██║    ███████╗  ╚██████╔╝
    ╚═══╝  ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═══╝╚═╝    ╚══════╝   ╚═════╝ 
""")
    print(f"  VAANI 2.0  |  AI Voice Assistant  |  CSE Major Project")
    print(f"  {'─'*56}")
    print(f"  URL        → {URL}")
    print(f"  Database   → {os.path.join('backend', 'vaani.db')}")
    print(f"  Doc Studio → Autonomous PPTX, XLSX & PDF Generation Online")
    print(f"  Code Engine→ Live Python Execution & Algorithm Synthesizer")
    print(f"  Browser    → Chrome / Edge (Recommended)")
    print(f"  Stop       → Ctrl+C")
    print(f"  {'─'*56}\n")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  VAANI 2.0 stopped. Goodbye!")
        server.shutdown()
