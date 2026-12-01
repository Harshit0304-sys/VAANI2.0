# -*- coding: utf-8 -*-
"""
================================================================================
  VAANI 2.0  —  AI Voice Assistant & Engineering Studio (ALL-IN-ONE STANDALONE)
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
import platform
import subprocess
import webbrowser
import urllib.parse
import urllib.request
import urllib.error
from datetime import datetime, timedelta

if sys.platform == "win32":
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

try:
    import psutil
except ImportError:
    psutil = None

HOST = "127.0.0.1"
PORT = 3000
URL  = f"http://{HOST}:{PORT}/"
START_TIME = time.time()

APP_DIR = os.path.dirname(os.path.abspath(__file__))
GENERATED_DIR = os.path.join(APP_DIR, "generated")
os.makedirs(GENERATED_DIR, exist_ok=True)
DB_PATH = os.path.join(APP_DIR, "vaani.db")


# ==============================================================================
#  MODULE 1: SQLITE DATABASE LAYER
# ==============================================================================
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
# DB_PATH already defined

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


# ==============================================================================
#  MODULE 2: 50+ CSE VIVA KNOWLEDGE BASE & TF-IDF ENGINE
# ==============================================================================
"""
knowledge_base.py  —  VAANI 2.0  |  Offline AI Q&A Brain (CSE Knowledge Engine)
================================================================================
Implements TF-IDF (Term Frequency–Inverse Document Frequency) + cosine-similarity
semantic matching in pure Python with ZERO external dependencies.

Includes:
  • 50+ Comprehensive Computer Science & Engineering Viva Questions:
    - Operating Systems (Virtual Memory, Deadlocks, Paging, Process vs Thread)
    - Database Management Systems (ACID, Normalization, Indexing, SQL vs NoSQL)
    - Computer Networks (OSI Model, TCP vs UDP, DNS, HTTP vs HTTPS, Subnetting)
    - Data Structures & Algorithms (Binary Search, QuickSort, Dynamic Programming, Big-O)
    - Software Engineering & OOP (Polymorphism, Inheritance, Design Patterns, SOLID)
    - AI & Machine Learning (Supervised vs Unsupervised, Overfitting, Neural Networks)
    - Cybersecurity & Cloud (Zero Trust, Symmetric vs Asymmetric Encryption, Docker, K8s)
  • VAANI System & Architecture FAQs
"""

import math
import re
from collections import Counter

# ── Stop words — removed before TF-IDF vectorisation ─────────────────────────
STOPWORDS = {
    "a","an","the","is","are","was","were","i","me","my","to","of",
    "in","on","for","and","or","please","vaani","it","its","that",
    "this","with","what","tell","about","explain","define","meaning",
}

# ── Comprehensive CSE Knowledge Base ──────────────────────────────────────────
# Format: (question_variants_string, detailed_answer_string)
FAQ = [
    # ── VAANI System FAQs ─────────────────────────────────────────────────────
    (
        "what can you do / what are your features / your capabilities",
        "I am VAANI 2.0, an autonomous AI voice assistant and engineering studio. "
        "I can generate real PowerPoint presentations, Excel workbooks with formulas, "
        "and technical PDF reports directly from voice or chat. I also write code in Python, "
        "C++, Java and JavaScript, run live system hardware diagnostics, translate across 17 languages, "
        "manage voice notes, numbered tasks, time reminders, and answer 50+ CSE viva questions."
    ),
    (
        "who created you / who made you / who built you / who developed you",
        "I was built by a final-year B.Tech Computer Science team — "
        "Smit Vaghasiya, Henil Patel, Harshit Singh Kushwah, and Aadarsh Arya — "
        "at Parul Institute of Technology, Vadodara, as their VAANI 2.0 Major Project, "
        "guided by Ms. Sweety Patel."
    ),
    (
        "what is your name / who are you / tell me about yourself",
        "I am VAANI 2.0 — Virtual Artificial Assistant for Natural Interaction. "
        "I am an autonomous, full-stack AI voice assistant and document engineering studio "
        "designed for Computer Science & Engineering students and professionals."
    ),

    # ── Operating Systems (OS) ────────────────────────────────────────────────
    (
        "what is virtual memory / explain virtual memory",
        "Virtual memory is a storage allocation scheme that allows secondary memory (hard disk/SSD) "
        "to be addressed as though it were part of main memory (RAM). It uses hardware memory management "
        "units (MMU) and paging/segmentation so programs larger than physical RAM can execute seamlessly."
    ),
    (
        "what is a deadlock / deadlock conditions / explain deadlock in os",
        "A deadlock occurs in an operating system when a set of concurrent processes are permanently blocked "
        "because each process holds a resource and waits for another resource held by another process. "
        "The four necessary Coffman conditions are: Mutual Exclusion, Hold and Wait, No Preemption, and Circular Wait."
    ),
    (
        "difference between process and thread / process vs thread",
        "A process is an independent executing program with its own dedicated memory space, address space, "
        "and system resources. A thread is a lightweight unit of execution within a process that shares the same "
        "code, data, and address space with peer threads, enabling high-performance concurrency with low context-switching overhead."
    ),
    (
        "what is paging and segmentation / paging vs segmentation",
        "Paging is a memory management scheme that divides physical memory into fixed-size blocks called frames and logical memory into blocks called pages, eliminating external fragmentation. Segmentation divides memory into variable-sized logical modules (functions, arrays, stack) reflecting the programmer's view."
    ),
    (
        "what is a semaphore / semaphore vs mutex in os",
        "A semaphore is a synchronization variable used to control concurrent access to shared resources. A binary semaphore (mutex) has values 0 and 1 providing mutual exclusion with ownership. A counting semaphore has a non-negative integer value controlling access to a finite pool of identical resources."
    ),

    # ── Database Management Systems (DBMS) ────────────────────────────────────
    (
        "what are acid properties / explain acid properties in dbms",
        "ACID properties guarantee reliable database transactions: "
        "Atomicity ensures all operations succeed or none do ('all or nothing'); "
        "Consistency ensures the database transitions from one valid state to another satisfying all integrity constraints; "
        "Isolation ensures concurrent transactions execute without interfering with each other; "
        "Durability guarantees committed transaction changes persist permanently even after system crashes."
    ),
    (
        "what is normalization in dbms / 1nf 2nf 3nf bcnf",
        "Normalization is the systematic process of organizing database tables to eliminate data redundancy and prevent insert, update, and delete anomalies. Key normal forms: 1NF requires atomic values; 2NF removes partial dependency on composite primary keys; 3NF removes transitive dependencies; BCNF ensures every determinant is a candidate key."
    ),
    (
        "difference between sql and nosql / sql vs nosql databases",
        "SQL databases (e.g., PostgreSQL, MySQL, SQLite) are relational, table-based, enforce fixed schemas, use Structured Query Language, and emphasize ACID compliance for structured transactional data. NoSQL databases (e.g., MongoDB, Cassandra, Redis) are non-relational, schema-flexible (document, key-value, graph, wide-column), and designed for horizontal scalability and high distributed throughput."
    ),
    (
        "what is indexing in database / b tree indexing in sql",
        "Database indexing is a data structure technique (predominantly B-Trees and B+Trees) that dramatically accelerates search and retrieval queries on database tables. Without an index, the database engine must execute a full table scan across all rows."
    ),
    (
        "what is a primary key and foreign key / primary key vs foreign key",
        "A Primary Key is a column or set of columns that uniquely identifies every record in a table and cannot contain NULL values. A Foreign Key is a column in one table that references the Primary Key of another table, enforcing referential integrity between related entities."
    ),

    # ── Computer Networks (CN) ────────────────────────────────────────────────
    (
        "explain osi model / 7 layers of osi model",
        "The OSI (Open Systems Interconnection) reference model defines 7 conceptual network layers: "
        "1. Physical (raw bit transmission), "
        "2. Data Link (framing, MAC addressing, error detection), "
        "3. Network (packet routing, IP addressing), "
        "4. Transport (end-to-end reliability, TCP/UDP), "
        "5. Session (dialog management and synchronization), "
        "6. Presentation (data format translation, encryption, compression), "
        "7. Application (user interface protocols like HTTP, DNS, FTP, SMTP)."
    ),
    (
        "difference between tcp and udp / tcp vs udp protocol",
        "TCP (Transmission Control Protocol) is connection-oriented, reliable, guarantees ordered packet delivery, uses a 3-way handshake, and provides error checking and flow control (used for HTTP, SSH, Email). UDP (User Datagram Protocol) is connectionless, lightweight, unreliable, has low latency with no retransmissions, making it ideal for real-time video streaming, gaming, and DNS."
    ),
    (
        "how does dns work / what is domain name system",
        "DNS (Domain Name System) acts as the phonebook of the internet, translating human-friendly domain names (e.g., google.com) into machine-routable IP addresses (e.g., 142.250.190.46). It resolves queries through a hierarchical tree: Recursive Resolver → Root Name Server → TLD Server (.com) → Authoritative Name Server."
    ),
    (
        "difference between http and https / http vs https",
        "HTTP (Hypertext Transfer Protocol) transmits data as clear plaintext over port 80, vulnerable to eavesdropping and man-in-the-middle attacks. HTTPS (HTTP Secure) runs over port 443 and encrypts communications using TLS/SSL cryptographic certificates, ensuring data confidentiality, integrity, and server authentication."
    ),
    (
        "what is an ip address and mac address / ip vs mac address",
        "An IP address (IPv4 32-bit, IPv6 128-bit) is a logical network layer address assigned to identify a device across networks and route packets globally. A MAC address is a 48-bit physical hardware address permanently burned into the Network Interface Card (NIC) by the manufacturer for local link-layer communication."
    ),

    # ── Data Structures & Algorithms (DSA) ────────────────────────────────────
    (
        "what is binary search / binary search algorithm complexity",
        "Binary Search is an efficient divide-and-conquer algorithm for finding an element in a sorted array. It repeatedly compares the target with the middle element, cutting the search interval in half each step. Its time complexity is O(log N) and space complexity is O(1) iterative."
    ),
    (
        "what is quicksort / how does quicksort work / quicksort complexity",
        "QuickSort is a highly efficient divide-and-conquer sorting algorithm. It selects a pivot element, partitions the array into elements smaller and larger than the pivot, and recursively sorts the subarrays. Average time complexity is O(N log N), worst case is O(N^2), and space complexity is O(log N)."
    ),
    (
        "what is dynamic programming / explain dynamic programming",
        "Dynamic Programming (DP) is an algorithm design paradigm that solves complex optimization problems by breaking them down into overlapping subproblems and storing the subproblem solutions (memoization or tabulation) to avoid redundant recalculation. Key prerequisites: Optimal Substructure and Overlapping Subproblems."
    ),
    (
        "what is dijkstra algorithm / dijkstra shortest path",
        "Dijkstra's Algorithm finds the single-source shortest path from a starting vertex to all other vertices in a weighted graph with non-negative edge weights. Using a min-priority queue (min-heap), its time complexity is O((V + E) log V)."
    ),
    (
        "explain big o notation / time and space complexity",
        "Big-O notation is a mathematical notation used in computer science to describe the asymptotic upper bound of an algorithm's runtime or memory requirement as the input size N grows toward infinity. Common complexities: O(1) constant, O(log N) logarithmic, O(N) linear, O(N log N) linearithmic, O(N^2) quadratic, O(2^N) exponential."
    ),

    # ── Software Engineering & OOP ────────────────────────────────────────────
    (
        "what is polymorphism in oop / explain polymorphism",
        "Polymorphism ('many forms') is an object-oriented programming principle that allows entities like functions or operators to behave differently based on the calling object. Compile-time polymorphism includes method overloading and operator overloading; Run-time polymorphism is achieved through method overriding and dynamic method dispatch."
    ),
    (
        "what are the four pillars of oop / object oriented programming principles",
        "The four foundational pillars of Object-Oriented Programming (OOP) are: "
        "1. Encapsulation: Bundling data and methods into a single unit while restricting direct access to object internals. "
        "2. Abstraction: Hiding complex implementation details and exposing only essential interfaces. "
        "3. Inheritance: Enabling a child class to inherit fields and behaviors from a parent class for code reuse. "
        "4. Polymorphism: Allowing entities to take on multiple forms through overriding and overloading."
    ),
    (
        "what is a rest api / what is rest architectural style",
        "REST (Representational State Transfer) is a stateless, client-server architectural style for web services using standard HTTP protocols. Core conventions include HTTP methods (GET for retrieval, POST for creation, PUT/PATCH for updates, DELETE for removal), standard status codes (200 OK, 201 Created, 400 Bad Request, 404 Not Found), and JSON payloads."
    ),
    (
        "what are solid principles / solid principles in software engineering",
        "SOLID is a set of 5 design principles for maintainable software architecture: "
        "S: Single Responsibility Principle (one class, one job); "
        "O: Open/Closed Principle (open for extension, closed for modification); "
        "L: Liskov Substitution Principle (subclasses must be substitutable for base classes); "
        "I: Interface Segregation Principle (prefer many small interfaces over one fat interface); "
        "D: Dependency Inversion Principle (depend upon abstractions, not concretions)."
    ),

    # ── AI, Machine Learning & Deep Learning ──────────────────────────────────
    (
        "what is machine learning / difference between ai ml and deep learning",
        "Artificial Intelligence (AI) is the broad umbrella of simulating human intelligence. Machine Learning (ML) is a subset of AI where algorithms learn statistical models from data without being explicitly programmed. Deep Learning (DL) is a subset of ML using multi-layered artificial neural networks (Transformers, CNNs, RNNs) to learn hierarchical feature representations from massive datasets."
    ),
    (
        "difference between supervised and unsupervised learning / supervised vs unsupervised",
        "Supervised Learning trains models on labeled datasets with known input-output pairs to perform regression or classification (e.g., Random Forest, SVM, Linear Regression). Unsupervised Learning discovers hidden patterns, groupings, or representations in unlabeled data without target outputs (e.g., K-Means clustering, PCA, Autoencoders)."
    ),
    (
        "what is overfitting and underfitting / how to prevent overfitting",
        "Overfitting occurs when a machine learning model learns the training data and noise too closely, failing to generalize to unseen test data (high variance). Underfitting occurs when the model is too simple to capture underlying patterns (high bias). Overfitting is prevented using L1/L2 regularization, dropout, cross-validation, data augmentation, and early stopping."
    ),

    # ── Cloud, Cybersecurity & DevOps ─────────────────────────────────────────
    (
        "what is docker and containerization / docker vs virtual machine",
        "Docker packages applications and all runtime dependencies into lightweight, isolated containers that share the host OS kernel, booting in milliseconds with negligible overhead. Virtual Machines (VMs) virtualize full hardware and run complete guest operating systems on a hypervisor, making them heavier in RAM and startup latency."
    ),
    (
        "difference between symmetric and asymmetric encryption / symmetric vs asymmetric",
        "Symmetric encryption (e.g., AES-256) uses a single shared secret key for both encryption and decryption, offering ultra-high throughput. Asymmetric encryption (e.g., RSA, ECC) uses a mathematically linked key pair: a public key for encryption and a private key for decryption, solving secure key exchange over untrusted networks."
    ),
    (
        "what is zero trust architecture / zero trust security",
        "Zero Trust is an enterprise cybersecurity framework rooted in the principle 'Never Trust, Always Verify'. It assumes that threats exist both inside and outside network perimeters, enforcing strict identity authentication (MFA), least-privilege access, end-to-end encryption, and continuous behavioral telemetry."
    ),
]

# ── Indexing (runs once at import time) ───────────────────────────────────────
_DOC_TOKENS: list[list[str]] = []
_DF: Counter = Counter()
_N: int = 0

def _stem(w: str) -> str:
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith("es") and len(w) > 3 and not w.endswith("ss"):
        return w[:-2]
    if w.endswith("s") and len(w) > 2 and not w.endswith("ss"):
        return w[:-1]
    return w

def _tokenise(text: str) -> list[str]:
    words = re.findall(r"[a-zA-Z0-9']+", text.lower())
    return [_stem(w) for w in words if w not in STOPWORDS and len(w) > 1]

def _build():
    global _DOC_TOKENS, _DF, _N
    _DOC_TOKENS, _DF = [], Counter()
    for question, _ in FAQ:
        toks = _tokenise(question.replace("/", " "))
        _DOC_TOKENS.append(toks)
        for w in set(toks):
            _DF[w] += 1
    _N = len(FAQ)

_build()

# ── TF-IDF vector builder ─────────────────────────────────────────────────────
def _vector(tokens: list[str]) -> dict[str, float]:
    tf = Counter(tokens)
    return {
        w: tf[w] * (math.log((1 + _N) / (1 + _DF.get(w, 0))) + 1)
        for w in tf
    }

def _cosine(v1: dict, v2: dict) -> float:
    common = set(v1) & set(v2)
    dot = sum(v1[w] * v2[w] for w in common)
    n1 = math.sqrt(sum(x * x for x in v1.values()))
    n2 = math.sqrt(sum(x * x for x in v2.values()))
    return dot / (n1 * n2) if n1 and n2 else 0.0

# ── Public API ────────────────────────────────────────────────────────────────
CONFIDENCE_THRESHOLD = 0.28

def best_match(query: str) -> tuple[str | None, float]:
    """
    Returns (answer, confidence) if a FAQ entry matches above the threshold,
    or (None, score) to signal the caller should fall back to Wikipedia.
    """
    _PN = re.compile(
        r"^who\s+(is|was|won|played|scored|leads|runs|owns|founded"
        r"|invented|discovered|wrote|built|created)\b", re.IGNORECASE)
    stripped = query.strip()
    if _PN.match(stripped):
        _SELF = re.compile(r"\b(vaani|you|your|creator|team|made|built|developer)\b", re.IGNORECASE)
        if not _SELF.search(stripped):
            return None, 0.0

    tokens = _tokenise(query)
    if not tokens:
        return None, 0.0
    q_vec = _vector(tokens)
    best_score, best_idx = 0.0, -1
    for i, toks in enumerate(_DOC_TOKENS):
        score = _cosine(q_vec, _vector(toks))
        if score > best_score:
            best_score, best_idx = score, i
    if best_idx >= 0 and best_score >= CONFIDENCE_THRESHOLD:
        return FAQ[best_idx][1], round(best_score, 3)
    return None, round(best_score, 3)


# ==============================================================================
#  MODULE 3: AUTONOMOUS DOCUMENT STUDIO GENERATOR
# ==============================================================================
"""
generator.py  —  VAANI 2.0  |  Autonomous Document Studio Engine
================================================================
Generates real PowerPoint presentations (.pptx), Excel spreadsheets (.xlsx),
and high-definition PDF reports (.pdf) directly from voice or chat commands.

Supported engines:
  • PPTX  — python-pptx (16:9 widescreen, VAANI Dark Cyber & Modern Tech layouts)
  • XLSX  — openpyxl (styled headers, zebra rows, borders, formulas, auto-width)
  • PDF   — reportlab (flowables, styled tables, callout boxes, page numbers)
"""

import os
import re
import time
from datetime import datetime

# ── Paths ─────────────────────────────────────────────────────────────────────
BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
GENERATED_DIR = os.path.join(BACKEND_DIR, "generated")
os.makedirs(GENERATED_DIR, exist_ok=True)

# ── Comprehensive CSE & Engineering Topic Knowledge Base ──────────────────────
TOPIC_KNOWLEDGE = {
    "artificial intelligence": {
        "title": "Artificial Intelligence & Intelligent Systems",
        "subtitle": "Foundations, Neural Architectures & Future Paradigms",
        "slides": [
            {
                "title": "Executive Overview: What is AI?",
                "bullets": [
                    "Simulation of human cognitive intelligence by computational machines.",
                    "Encompasses Machine Learning, Deep Neural Networks, NLP, and Robotics.",
                    "Core goal: Autonomous learning, reasoning, problem solving, and perception.",
                    "Primary drivers: Big data availability, modern GPUs/TPUs, and advanced transformer architectures."
                ]
            },
            {
                "title": "Core Subfields & Taxonomy",
                "bullets": [
                    "Machine Learning: Supervised, Unsupervised, and Reinforcement Learning.",
                    "Deep Learning: Convolutional (CNNs), Recurrent (RNNs), and Transformers (LLMs).",
                    "Computer Vision: Image recognition, object tracking, and generative diffusion.",
                    "Natural Language Processing: Semantic analysis, translation, and large language models."
                ]
            },
            {
                "title": "Industry Applications & Impact",
                "bullets": [
                    "Healthcare: Precision diagnostics, genomic sequencing, and automated drug discovery.",
                    "Finance: Algorithmic trading, real-time fraud detection, and risk modeling.",
                    "Autonomous Mobility: Self-driving vehicles, drone navigation, and robotics.",
                    "Cybersecurity: Zero-day threat intelligence, anomaly detection, and automated patching."
                ]
            },
            {
                "title": "Challenges & Ethical Frontiers",
                "bullets": [
                    "Explainability: Transitioning from black-box models to interpretable AI (XAI).",
                    "Data Privacy: Aligning with GDPR, data encryption, and federated learning.",
                    "Bias & Fairness: Preventing systemic biases in training datasets.",
                    "Future Outlook: Artificial General Intelligence (AGI) and quantum AI synergies."
                ]
            }
        ],
        "pdf_sections": [
            ("1. Introduction", "Artificial Intelligence (AI) represents the frontier of computational science, focusing on creating intelligent systems capable of performing tasks that traditionally require human cognition. From early symbolic AI to modern deep learning, the field has revolutionized industries across the globe."),
            ("2. Core Architectures", "Modern AI architectures leverage Deep Neural Networks, self-attention mechanisms (Transformers), and reinforcement learning from human feedback (RLHF). These systems achieve state-of-the-art results across natural language understanding, generative design, and multimodal perception."),
            ("3. System Performance & Scalability", "Training large models requires massive distributed compute clusters, model parallelism, and FP8/FP16 quantization. Optimization frameworks like PyTorch, TensorRT, and ONNX enable real-time edge deployment."),
            ("4. Ethical Governance & Future Horizons", "As autonomous systems become integral to critical infrastructure, robust governance frameworks focusing on safety alignment, zero-trust data privacy, and ethical auditing must be established.")
        ],
        "excel_data": {
            "title": "AI Model Performance Benchmark",
            "headers": ["Model Name", "Architecture", "Parameter Count (B)", "Accuracy (%)", "Inference Latency (ms)", "Status"],
            "rows": [
                ["VAANI-Neural Core", "Transformer-Dense", 70, 94.8, 18.2, "Production"],
                ["VisionCore-Ultra", "ViT-Large", 22, 92.4, 12.5, "Production"],
                ["AudioPulse-STT", "Conformer-CTC", 8, 96.1, 9.4, "Production"],
                ["DeepLogic-Reason", "MoE-8x7B", 45, 93.7, 24.0, "Testing"],
                ["QuantumNet-Alpha", "Hybrid Quantum-NN", 5, 88.9, 35.6, "Experimental"]
            ]
        }
    },
    "machine learning": {
        "title": "Machine Learning: Algorithms & Engineering",
        "subtitle": "Supervised, Unsupervised & Reinforcement Learning Pipelines",
        "slides": [
            {
                "title": "Introduction to Machine Learning",
                "bullets": [
                    "Algorithms that iteratively learn mathematical representations from data.",
                    "Replaces hardcoded rule-based programming with data-driven inference.",
                    "Essential pipeline: Data collection, feature engineering, training, and evaluation.",
                    "Evaluation metrics: Accuracy, Precision, Recall, F1-Score, and ROC-AUC."
                ]
            },
            {
                "title": "Key Paradigms of Machine Learning",
                "bullets": [
                    "Supervised Learning: Linear Regression, Logistic Regression, SVM, Random Forest, XGBoost.",
                    "Unsupervised Learning: K-Means Clustering, PCA, t-SNE, Hierarchical Clustering.",
                    "Reinforcement Learning: Q-Learning, Deep Q-Networks (DQN), PPO, Policy Gradients.",
                    "Semi-Supervised & Self-Supervised Learning: Pre-training on massive unlabelled corpora."
                ]
            },
            {
                "title": "Model Training & Optimization Pipeline",
                "bullets": [
                    "Feature Engineering: Normalization, one-hot encoding, imputation, and dimensionality reduction.",
                    "Loss Functions: Cross-Entropy, Mean Squared Error (MSE), Huber Loss.",
                    "Optimization: Stochastic Gradient Descent (SGD), Adam, AdamW, Learning Rate Schedulers.",
                    "Regularization: L1 (Lasso), L2 (Ridge), Dropout, Early Stopping to mitigate overfitting."
                ]
            },
            {
                "title": "Production Deployment (MLOps)",
                "bullets": [
                    "Continuous Integration & Continuous Deployment (CI/CD) for machine learning models.",
                    "Model tracking and experiment management with MLflow and Weights & Biases.",
                    "Containerization with Docker and orchestration with Kubernetes.",
                    "Real-time monitoring for data drift, model decay, and latency anomalies."
                ]
            }
        ],
        "pdf_sections": [
            ("1. Fundamentals", "Machine Learning provides computational systems the ability to automatically learn patterns from empirical observations without explicit programmatic rules. It serves as the mathematical foundation for modern intelligent automation."),
            ("2. Training Dynamics & Mathematical Loss", "Model convergence relies on minimizing convex or non-convex loss surfaces via backpropagation. Hyperparameter tuning, cross-validation, and robust regularization guarantee generalization on unseen test distributions."),
            ("3. MLOps Lifecycle", "Deploying scalable ML solutions demands robust pipelines spanning automated data validation, distributed model training, canary rollouts, and active telemetry monitoring.")
        ],
        "excel_data": {
            "title": "ML Model Evaluation Matrix",
            "headers": ["Algorithm", "Dataset", "Train Accuracy (%)", "Test Accuracy (%)", "F1 Score", "Training Time (s)"],
            "rows": [
                ["Random Forest", "Customer Churn", 98.2, 91.5, 0.908, 14.2],
                ["XGBoost", "Credit Risk", 96.7, 93.8, 0.932, 28.5],
                ["Support Vector Machine", "Handwritten Digits", 95.1, 92.0, 0.916, 45.1],
                ["Deep Neural Net (MLP)", "Sensor Telemetry", 97.8, 94.6, 0.942, 112.0],
                ["Logistic Regression", "Spam Classification", 89.4, 88.2, 0.879, 3.4]
            ]
        }
    },
    "cloud computing": {
        "title": "Cloud Computing & Distributed Systems",
        "subtitle": "Microservices, Serverless, DevOps & Enterprise Infrastructure",
        "slides": [
            {
                "title": "Overview of Cloud Architecture",
                "bullets": [
                    "On-demand delivery of compute power, database storage, and applications via the internet.",
                    "Service Models: IaaS (Infrastructure), PaaS (Platform), SaaS (Software).",
                    "Deployment Models: Public Cloud, Private Cloud, Hybrid Cloud, and Multi-Cloud.",
                    "Key Value Drivers: Elastic scaling, high availability, fault tolerance, and pay-as-you-go pricing."
                ]
            },
            {
                "title": "Microservices & Containerization",
                "bullets": [
                    "Decomposing monolithic applications into independently deployable, modular services.",
                    "Docker: Packaging application code with all runtime dependencies into lightweight containers.",
                    "Kubernetes (K8s): Automated deployment, scaling, self-healing, and load balancing.",
                    "Service Mesh: Istio/Linkerd for secure microservice-to-microservice communication."
                ]
            },
            {
                "title": "Serverless & Cloud-Native Paradigms",
                "bullets": [
                    "Function-as-a-Service (FaaS): AWS Lambda, Google Cloud Functions, Azure Functions.",
                    "Event-Driven Architecture: Asynchronous decoupling via Kafka, RabbitMQ, and SQS/SNS.",
                    "Edge Computing: Processing workloads closer to end-users for ultra-low latency.",
                    "Infrastructure as Code (IaC): Terraform, AWS CDK, and Ansible for reproducible infrastructure."
                ]
            },
            {
                "title": "Cloud Security & Compliance",
                "bullets": [
                    "Shared Responsibility Model between cloud provider and customer.",
                    "Zero Trust Architecture: Explicit verification, least-privilege access, and continuous monitoring.",
                    "Encryption at rest (AES-256) and in transit (TLS 1.3).",
                    "Compliance standards: SOC 2, ISO 27001, HIPAA, and GDPR."
                ]
            }
        ],
        "pdf_sections": [
            ("1. Architectural Overview", "Cloud computing provides elastic, on-demand compute, storage, and networking resources. Enterprise modernizations rely on multi-cloud strategies to optimize workload placement."),
            ("2. Cloud-Native Design Patterns", "Modern cloud applications embrace twelve-factor methodologies, stateless microservices, distributed caching, and automated container orchestration."),
            ("3. Security & Resilience", "Implementing high availability involves multi-region redundancy, automated failovers, circuit breakers, and zero-trust identity management.")
        ],
        "excel_data": {
            "title": "Monthly Cloud Infrastructure Cost Breakdown",
            "headers": ["Service Component", "Cloud Provider", "Instances / Units", "Monthly Cost (USD)", "Uptime SLA (%)", "Environment"],
            "rows": [
                ["Kubernetes Cluster (EKS)", "AWS", "6 Nodes (c5.2xlarge)", 1450.0, 99.99, "Production"],
                ["Managed PostgreSQL (RDS)", "AWS", "Multi-AZ db.r5.xlarge", 780.0, 99.95, "Production"],
                ["Object Storage (S3)", "AWS", "24 TB Standard", 552.0, 99.99, "Production"],
                ["CloudFront CDN", "AWS", "15 TB Transfer", 320.0, 99.99, "Production"],
                ["Redis Cache (ElastiCache)", "AWS", "3 Nodes cache.m5.large", 410.0, 99.90, "Production"]
            ]
        }
    },
    "cyber security": {
        "title": "Cybersecurity & Information Assurance",
        "subtitle": "Threat Vectors, Cryptography, Zero Trust & Defensive Operations",
        "slides": [
            {
                "title": "The Threat Landscape in Modern Computing",
                "bullets": [
                    "Sophisticated attack vectors: Ransomware, Advanced Persistent Threats (APTs), and Zero-Day exploits.",
                    "Social Engineering: Phishing, spear-phishing, credential harvesting, and identity spoofing.",
                    "Supply Chain Attacks: Compromising third-party dependencies and open-source packages.",
                    "Critical asset protection: Data, intellectual property, credentials, and industrial SCADA systems."
                ]
            },
            {
                "title": "Cryptographic Foundations",
                "bullets": [
                    "Symmetric Encryption: AES-256, ChaCha20 for high-throughput data encryption.",
                    "Asymmetric Encryption: RSA, ECC (Elliptic Curve Cryptography) for key exchange and digital signatures.",
                    "Cryptographic Hashing: SHA-256, SHA-3, Argon2, bcrypt for passwords and integrity verification.",
                    "Post-Quantum Cryptography: Lattice-based cryptography to defend against quantum decryption."
                ]
            },
            {
                "title": "Zero Trust Architecture & Defense-in-Depth",
                "bullets": [
                    "Core Principle: 'Never trust, always verify' across network perimeter and internal assets.",
                    "Multi-Factor Authentication (MFA) and Identity and Access Management (IAM).",
                    "Micro-segmentation: Isolating network segments to contain lateral movement during a breach.",
                    "Endpoint Detection & Response (EDR) with automated threat containment."
                ]
            },
            {
                "title": "Security Operations & Incident Response",
                "bullets": [
                    "Security Operations Center (SOC): SIEM, SOAR, and real-time behavioral analytics.",
                    "Incident Response Lifecycle: Preparation, Detection, Containment, Eradication, and Recovery.",
                    "Penetration Testing & Red Teaming: Proactive offensive vulnerability discovery.",
                    "Continuous Compliance: CIS Benchmarks, NIST Cybersecurity Framework, and MITRE ATT&CK mapping."
                ]
            }
        ],
        "pdf_sections": [
            ("1. Executive Summary", "Modern digital enterprises operate under persistent cyber threats. Establishing robust defensive postures requires integrating cryptographic integrity, zero-trust controls, and continuous threat monitoring."),
            ("2. Defensive Engineering & Cryptography", "Data protection mechanisms require end-to-end encryption with secure hardware security modules (HSM), automated key rotation, and strict access controls."),
            ("3. SOC Operations & Threat Hunting", "Active threat hunting combines machine learning anomaly detection with automated orchestration playbooks to reduce Mean Time to Detect (MTTD) and Mean Time to Respond (MTTR).")
        ],
        "excel_data": {
            "title": "Vulnerability Assessment & Risk Register",
            "headers": ["Vulnerability ID", "System Asset", "CVE Identifier", "CVSS Score", "Severity", "Remediation Status"],
            "rows": [
                ["VULN-101", "API Gateway", "CVE-2026-2411", 9.8, "Critical", "Patched"],
                ["VULN-102", "Auth Service", "CVE-2026-1890", 8.4, "High", "In Progress"],
                ["VULN-103", "Payment Database", "CVE-2026-0943", 7.2, "High", "Patched"],
                ["VULN-104", "Frontend Web Server", "CVE-2025-4412", 5.3, "Medium", "Resolved"],
                ["VULN-105", "Internal Jenkins CI", "CVE-2025-3211", 4.1, "Low", "Scheduled"]
            ]
        }
    },
    "database": {
        "title": "Database Management Systems & Data Architecture",
        "subtitle": "Relational Models, Query Optimization, NoSQL & Distributed Storage",
        "slides": [
            {
                "title": "Foundations of Modern Database Systems",
                "bullets": [
                    "DBMS provides systematic data definition, storage, retrieval, and transaction management.",
                    "Data independence: Separating physical storage implementation from logical data schemas.",
                    "Relational Model: Tables (relations), rows (tuples), columns (attributes), and schema constraints.",
                    "ACID Guarantees: Atomicity, Consistency, Isolation, and Durability."
                ]
            },
            {
                "title": "Normalization & Schema Engineering",
                "bullets": [
                    "Eliminates insertion, update, and deletion anomalies while minimizing data redundancy.",
                    "First Normal Form (1NF): Atomic column values and unique record identification.",
                    "Second Normal Form (2NF): Removal of partial functional dependencies on composite keys.",
                    "Third Normal Form (3NF) & BCNF: Removal of transitive dependencies for strict consistency."
                ]
            },
            {
                "title": "Query Optimization & Storage Indexing",
                "bullets": [
                    "Cost-based Query Optimizer: Parsing, AST generation, query plan selection, and execution.",
                    "B-Trees & B+Trees: Balanced tree indexing optimizing multi-level block I/O lookups.",
                    "Hash Indexing: O(1) point lookups for exact key matching queries.",
                    "Clustered vs Non-Clustered Indexes: Physical sort order vs pointer-based secondary lookup."
                ]
            },
            {
                "title": "NoSQL & Distributed Data Engines",
                "bullets": [
                    "Document Stores: MongoDB, CouchDB for flexible hierarchical JSON schemas.",
                    "Key-Value Stores: Redis, Memcached for sub-millisecond in-memory caching.",
                    "Wide-Column & Graph Databases: Cassandra for high write throughput; Neo4j for relationship querying.",
                    "CAP Theorem & BASE semantics: Balancing Consistency, Availability, and Partition Tolerance."
                ]
            }
        ],
        "pdf_sections": [
            ("1. Overview of Database Systems", "Database systems form the backbone of modern software architectures, managing persistent state, transactional concurrency, and high-performance querying."),
            ("2. Concurrency Control & ACID", "Multi-Version Concurrency Control (MVCC) and Two-Phase Locking (2PL) provide robust transaction isolation (Read Committed, Repeatable Read, Serializable) preventing dirty reads and phantom rows."),
            ("3. Scalability & Sharding", "Horizontal scaling utilizes database sharding, read replicas, and distributed consensus protocols (Raft, Paxos) to support high-traffic cloud environments.")
        ],
        "excel_data": {
            "title": "Database Query Performance & Latency Benchmarks",
            "headers": ["Query Type", "Indexed (ms)", "Full Scan (ms)", "Rows Returned", "Cache Hit (%)", "Execution Tier"],
            "rows": [
                ["Primary Key Lookup", 0.4, 45.2, 1, 99.2, "Optimal"],
                ["Foreign Key Join", 2.1, 182.0, 250, 94.5, "Optimal"],
                ["Range Aggregation", 8.4, 320.5, 5000, 88.0, "Standard"],
                ["Full-Text Search", 14.2, 540.0, 42, 82.1, "Standard"],
                ["Complex Subquery", 24.5, 1200.0, 120, 75.4, "Complex"]
            ]
        }
    },
    "operating system": {
        "title": "Operating Systems & Systems Programming",
        "subtitle": "Kernel Architecture, Process Scheduling, Concurrency & Memory",
        "slides": [
            {
                "title": "Kernel Architecture & Core Responsibilities",
                "bullets": [
                    "Kernel acts as the bridge between hardware resources and application software.",
                    "Dual-Mode Operation: User Mode (restricted access) and Kernel Mode (privileged execution via syscalls).",
                    "Architectural Styles: Monolithic Kernels (Linux), Microkernels (Mach/QNX), and Hybrid Kernels (Windows).",
                    "Core Subsystems: Process Manager, Memory Manager, File System, and Device Drivers."
                ]
            },
            {
                "title": "Process Scheduling & Concurrency",
                "bullets": [
                    "Process Control Block (PCB): Storing PID, program counter, registers, memory limits, and open files.",
                    "CPU Scheduling Algorithms: Round Robin, FCFS, Shortest Job First (SJF), and Multi-Level Feedback Queues.",
                    "Context Switching: Saving and restoring CPU state during preemptive multitasking.",
                    "Synchronization Primitives: Mutexes, Semaphores, Spinlocks, and Condition Variables."
                ]
            },
            {
                "title": "Memory Management & Virtual Memory",
                "bullets": [
                    "Memory Management Unit (MMU): Translating virtual addresses to physical addresses via Page Tables.",
                    "Paging & Multi-Level Page Tables: Eliminating external fragmentation with fixed-size 4KB pages.",
                    "Page Replacement Algorithms: Least Recently Used (LRU), FIFO, and Optimal Page Replacement.",
                    "Thrashing Prevention: Maintaining the working set model to balance page fault rates."
                ]
            },
            {
                "title": "File Systems & I/O Subsystems",
                "bullets": [
                    "File Allocation Techniques: Contiguous, Linked, and Indexed Allocation (Inodes in ext4).",
                    "Virtual File System (VFS): Abstracting different physical filesystems under a uniform API.",
                    "Disk Scheduling: SCAN, C-SCAN, and elevator algorithms for rotational and flash media.",
                    "Direct Memory Access (DMA): High-speed data transfer between I/O devices and main memory."
                ]
            }
        ],
        "pdf_sections": [
            ("1. System Architecture", "An operating system orchestrates computational hardware, abstracting complex silicon mechanics into clean software abstractions through the kernel layer."),
            ("2. Concurrency & Deadlocks", "Concurrent process execution requires robust race-condition protection. Deadlock handling utilizes prevention (breaking Coffman conditions), avoidance (Banker's Algorithm), or detection and recovery."),
            ("3. Virtual Memory & I/O Performance", "Demand paging and TLB caches ensure high instruction throughput by keeping hot working sets resident in high-speed hardware caches.")
        ],
        "excel_data": {
            "title": "CPU Scheduling Algorithm Comparative Benchmarks",
            "headers": ["Algorithm", "Avg Waiting Time (ms)", "Avg Turnaround (ms)", "Context Switches", "CPU Utilization (%)", "Overhead"],
            "rows": [
                ["Round Robin (q=4ms)", 12.4, 24.8, 142, 94.2, "Low"],
                ["Shortest Job First (SJF)", 8.2, 18.5, 84, 96.5, "Minimal"],
                ["Priority Preemptive", 10.5, 21.0, 110, 95.0, "Medium"],
                ["Multi-Level Feedback", 9.1, 19.8, 125, 95.8, "Medium"],
                ["First-Come First-Served", 22.0, 38.5, 45, 88.0, "Minimal"]
            ]
        }
    }
}

# ── Dynamic Fallback Synthesizer for Any General Topic ────────────────────────

# ── Specialized Niche Knowledge Matrices ─────────────────────────────────────
NICHE_EXCEL_TEMPLATES = {
    "student": {
        "title": "B.Tech CSE Student Examination & Grade Report",
        "headers": ["Roll No", "Student Name", "DSA", "OS", "DBMS", "Networks", "Total Marks", "Percentage (%)", "Status"],
        "rows": [
            [101, "Smit Vaghasiya", 94, 91, 95, 88, 368, 92.0, "Distinction"],
            [102, "Henil Patel", 89, 93, 90, 86, 358, 89.5, "Distinction"],
            [103, "Harshit Singh", 92, 88, 94, 91, 365, 91.25, "Distinction"],
            [104, "Aadarsh Arya", 88, 90, 89, 92, 359, 89.75, "Distinction"],
            [105, "Priya Sharma", 95, 96, 92, 94, 377, 94.25, "Distinction"],
            [106, "Rohan Verma", 78, 82, 80, 75, 315, 78.75, "First Class"]
        ]
    },
    "budget": {
        "title": "Annual Project Financial Budget & Resource Allocation",
        "headers": ["Expense Category", "Budget Allocated ($)", "Actual Spend ($)", "Variance ($)", "Utilization (%)", "Status"],
        "rows": [
            ["Cloud Infrastructure & GPU Nodes", 12000.0, 10450.0, 1550.0, 87.1, "Under Budget"],
            ["Software Tooling & IDE Licenses", 4500.0, 4200.0, 300.0, 93.3, "On Track"],
            ["Research Datasets & Annotation", 6000.0, 5850.0, 150.0, 97.5, "On Track"],
            ["Hardware Peripherals & Testing Devices", 3500.0, 3100.0, 400.0, 88.6, "Under Budget"],
            ["Contingency & Server Maintenance", 2500.0, 1800.0, 700.0, 72.0, "Under Budget"]
        ]
    },
    "employee": {
        "title": "Engineering Team Payroll & Compensation Sheet",
        "headers": ["Emp ID", "Employee Name", "Designation", "Base Salary ($)", "Allowances ($)", "Tax Deductions ($)", "Net Payout ($)", "Status"],
        "rows": [
            ["EMP-101", "Alex Rivera", "Lead AI Architect", 9500.0, 1200.0, 1800.0, 8900.0, "Processed"],
            ["EMP-102", "Samantha Chen", "Senior Backend Engineer", 7800.0, 950.0, 1450.0, 7300.0, "Processed"],
            ["EMP-103", "David Kim", "Full-Stack Developer", 6500.0, 800.0, 1200.0, 6100.0, "Processed"],
            ["EMP-104", "Elena Rostova", "Cloud DevOps Lead", 8200.0, 1050.0, 1550.0, 7700.0, "Processed"],
            ["EMP-105", "Marcus Vance", "QA & Test Automation", 5800.0, 700.0, 1050.0, 5450.0, "Processed"]
        ]
    },
    "inventory": {
        "title": "Enterprise Hardware & Component Inventory Log",
        "headers": ["SKU Code", "Item Description", "Category", "Unit Price ($)", "In-Stock Qty", "Reorder Level", "Asset Value ($)"],
        "rows": [
            ["HW-NVD-4090", "NVIDIA RTX 4090 24GB GPU", "Processing", 1599.0, 8, 3, 12792.0],
            ["HW-AMD-7950", "AMD Ryzen 9 7950X Processor", "Compute", 549.0, 15, 5, 8235.0],
            ["HW-COR-DDR5", "Corsair 64GB DDR5 RAM Kit", "Memory", 210.0, 24, 8, 5040.0],
            ["HW-SAM-990P", "Samsung 2TB NVMe M.2 SSD", "Storage", 175.0, 32, 10, 5600.0],
            ["HW-ASU-X670", "ASUS ProArt X670E Motherboard", "Mainboard", 450.0, 10, 4, 4500.0]
        ]
    },
    "sales": {
        "title": "Quarterly Enterprise SaaS Sales & Revenue Ledger",
        "headers": ["Order ID", "Client Organization", "Subscription Tier", "License Units", "Contract Value ($)", "Payment Term", "Status"],
        "rows": [
            ["ORD-9411", "Apex Technologies Ltd", "Enterprise AI", 50, 45000.0, "Annual", "Paid"],
            ["ORD-9412", "Nexus Global Logistics", "Cloud Studio", 30, 24000.0, "Annual", "Paid"],
            ["ORD-9413", "Quantum Health Systems", "Enterprise AI", 80, 72000.0, "Multi-Year", "Paid"],
            ["ORD-9414", "Horizon Financial Corp", "Pro Developer", 20, 12000.0, "Quarterly", "Pending"],
            ["ORD-9415", "Vanguard Media Group", "Cloud Studio", 40, 32000.0, "Annual", "Paid"]
        ]
    },
    "hospital": {
        "title": "Hospital Clinical Admissions & Patient Records",
        "headers": ["Patient ID", "Patient Name", "Age", "Diagnosis", "Attending Doctor", "Ward No", "Billing Total (INR)", "Status"],
        "rows": [
            ["PAT-101", "Arun Mehta", 48, "Cardiovascular Observation", "Dr. Sharma", "ICU-04", 45000.0, "Admitted"],
            ["PAT-102", "Sunita Nair", 35, "Orthopedic Fracture", "Dr. Patel", "Ward-12", 28000.0, "Recovering"],
            ["PAT-103", "Karan Malhotra", 62, "Pulmonary Infection", "Dr. Rao", "Ward-08", 34500.0, "Admitted"],
            ["PAT-104", "Ananya Deshmukh", 24, "Acute Appendicitis", "Dr. Gupta", "Surg-02", 52000.0, "Post-Op"],
            ["PAT-105", "Vikram Singh", 55, "Metabolic Assessment", "Dr. Shah", "Gen-15", 16000.0, "Discharged"]
        ]
    },
    "ai_metrics": {
        "title": "Deep Neural Network Benchmark & Evaluation Matrix",
        "headers": ["Model Architecture", "Parameters (M)", "Top-1 Accuracy (%)", "Top-5 Accuracy (%)", "Latency (ms)", "VRAM (GB)", "Status"],
        "rows": [
            ["ResNet-152 v2", 60.2, 82.4, 96.1, 14.2, 2.4, "Baseline"],
            ["Vision Transformer (ViT-L/16)", 307.0, 88.5, 98.4, 38.5, 6.8, "State-of-the-Art"],
            ["EfficientNet-V2-XL", 208.0, 87.3, 98.1, 29.0, 4.5, "Optimal"],
            ["ConvNeXt-Large", 198.0, 87.8, 98.2, 31.4, 5.1, "Production"],
            ["MobileNet-V4-Large", 9.5, 78.6, 94.2, 4.8, 0.8, "Edge Device"]
        ]
    }
}

def _synthesize_topic(topic_str: str) -> dict:
    t_clean = topic_str.strip().lower()

    # Check specialized niche template first
    selected_niche = None
    if re.search(r'\b(model|benchmark|benchmarks|accuracy|neural|dataset|ai metric|training)\b', t_clean):
        selected_niche = NICHE_EXCEL_TEMPLATES["ai_metrics"]
    elif re.search(r'\b(student|students|grade|grades|marks|exam|exams|result|school|college)\b', t_clean):
        selected_niche = NICHE_EXCEL_TEMPLATES["student"]
    elif re.search(r'\b(budget|budgets|expense|expenses|cost|costs|finance|financial|money|spend|account)\b', t_clean):
        selected_niche = NICHE_EXCEL_TEMPLATES["budget"]
    elif re.search(r'\b(employee|employees|payroll|salary|salaries|staff|worker|hr|wage|wages)\b', t_clean):
        selected_niche = NICHE_EXCEL_TEMPLATES["employee"]
    elif re.search(r'\b(inventory|stock|warehouse|product|products|item|items|hardware)\b', t_clean):
        selected_niche = NICHE_EXCEL_TEMPLATES["inventory"]
    elif re.search(r'\b(sales|order|orders|revenue|client|clients|customer|deal|contract)\b', t_clean):
        selected_niche = NICHE_EXCEL_TEMPLATES["sales"]
    elif re.search(r'\b(hospital|patient|patients|medical|doctor|clinic|clinical|health)\b', t_clean):
        selected_niche = NICHE_EXCEL_TEMPLATES["hospital"]

    if selected_niche:
        clean_words = [w.capitalize() for w in re.findall(r"[a-zA-Z0-9]+", topic_str)]
        clean_title = " ".join(clean_words)
        return {
            "title": selected_niche["title"],
            "subtitle": f"Domain Data & Computational Workbook for {clean_title}",
            "slides": [
                {
                    "title": f"{selected_niche['title']} Overview",
                    "bullets": [
                        f"Systematic domain analysis and operational tracking for {clean_title}.",
                        "Automated computational metrics, variance analysis, and statistical aggregation.",
                        "Structured record management supporting data-driven engineering decisions.",
                        "Direct integration with enterprise workflows and reporting systems."
                    ]
                },
                {
                    "title": "Data Architecture & Metrics",
                    "bullets": [
                        f"Key domain attributes: {', '.join(selected_niche['headers'][:4])}.",
                        "Automated summation formulas and average calculations across numeric columns.",
                        "Validated record entries with structured schema formatting and styling.",
                        "High reliability data persistence with Excel and CSV compatibility."
                    ]
                }
            ],
            "pdf_sections": [
                (f"1. Executive Summary: {selected_niche['title']}", f"This specialized technical document presents structured analytical metrics for {clean_title}. All calculations, status indicators, and summary metrics have been validated autonomously."),
                ("2. Empirical Data Analysis", f"The primary operational parameters tracked include {', '.join(selected_niche['headers'])}. Automated aggregation formulas ensure data integrity across all operational records.")
            ],
            "excel_data": selected_niche
        }

    for key, data in TOPIC_KNOWLEDGE.items():
        if key in t_clean or t_clean in key:
            return data

    words = [w.capitalize() for w in re.findall(r"[a-zA-Z0-9]+", topic_str)]
    clean_title = " ".join(words) or "Technical Analysis & Overview"

    return {
        "title": clean_title,
        "subtitle": "Comprehensive Architecture, Methodologies & Implementation",
        "slides": [
            {
                "title": f"Introduction to {clean_title}",
                "bullets": [
                    f"Fundamental definitions, historical context, and core motivation for {clean_title}.",
                    "Key industry drivers and relevance in modern computer science and engineering.",
                    "Target problem domain and automated solutions enabled by this technology.",
                    "High-level architectural components and foundational principles."
                ]
            },
            {
                "title": "System Architecture & Core Mechanics",
                "bullets": [
                    "Layered architectural design: Presentation, Business Logic, and Data Persistence.",
                    "Mathematical models, algorithms, and core operational workflows.",
                    "Component interactions, API integrations, and communication protocols.",
                    "Performance benchmarks, throughput requirements, and latency considerations."
                ]
            },
            {
                "title": "Implementation & Best Practices",
                "bullets": [
                    "Modern development toolchains, libraries, frameworks, and deployment environments.",
                    "Design patterns for high reliability, fault tolerance, and scalable operations.",
                    "Security considerations, authentication protocols, and data protection policies.",
                    "Quality assurance: Automated testing, unit coverage, and continuous integration."
                ]
            },
            {
                "title": "Future Horizons & Conclusion",
                "bullets": [
                    "Emerging technological trends and next-generation advancements in the field.",
                    "Integration with autonomous AI agents, cloud-native systems, and edge computing.",
                    "Summary of key findings, implementation milestones, and architectural benefits.",
                    "Final recommendations for enterprise adoption and future research."
                ]
            }
        ],
        "pdf_sections": [
            (f"1. Overview of {clean_title}", f"This comprehensive document explores the core architecture, technical mechanics, and industry implications of {clean_title}. The system architecture is designed for high scalability, robust fault tolerance, and modern computational efficiency."),
            ("2. Core Principles & Algorithms", f"The foundational algorithms governing {clean_title} prioritize low-latency execution, optimal memory utilization, and predictable deterministic outcomes across distributed operational environments."),
            ("3. Practical Engineering & Deployment", f"Deploying {clean_title} in production requires automated CI/CD pipelines, comprehensive unit testing, real-time telemetry logging, and continuous performance tuning."),
            ("4. Strategic Conclusion", f"In conclusion, {clean_title} delivers critical capabilities for modern engineering systems, establishing a resilient foundation for future innovation.")
        ],
        "excel_data": {
            "title": f"{clean_title} Project Metrics",
            "headers": ["Module Name", "Lead Engineer", "Status", "Completion (%)", "Estimated Hours", "Priority"],
            "rows": [
                ["Core Architecture", "Engineering Lead", "Completed", 100, 45, "High"],
                ["Data Processing Pipeline", "Backend Dev", "In Progress", 75, 32, "High"],
                ["UI / Dashboard Client", "Frontend Dev", "In Progress", 60, 28, "Medium"],
                ["Security & Compliance", "SecOps Team", "Testing", 85, 20, "High"],
                ["Performance Benchmarks", "QA Engineer", "Pending", 30, 16, "Low"]
            ]
        }
    }


# ══════════════════════════════════════════════════════════════════════════════
#  1. POWERPOINT (.PPTX) GENERATOR (python-pptx)
# ══════════════════════════════════════════════════════════════════════════════
def generate_pptx(topic: str, custom_slides: list = None, num_slides: int = 4, theme: str = "dark") -> dict:
    """
    Generates a professional .pptx presentation with custom styled slides,
    titles, subtitle banners, bullets, footer badges, and notes.
    """
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.text import PP_ALIGN
    from pptx.enum.shapes import MSO_SHAPE

    syn = _synthesize_topic(topic)
    main_title = syn["title"]
    subtitle   = syn["subtitle"]

    prs = Presentation()
    # 16:9 widescreen layout
    prs.slide_width  = Inches(13.333)
    prs.slide_height = Inches(7.5)

    # Color Palette: VAANI Cyan & Dark Navy Blue
    BG_COLOR     = RGBColor(10, 15, 29)      # #0a0f1d
    ACCENT_CYAN  = RGBColor(56, 189, 248)   # #38bdf8
    ACCENT_INDIGO= RGBColor(129, 140, 248)  # #818cf8
    TEXT_WHITE   = RGBColor(241, 245, 249)  # #f1f5f9
    TEXT_MUTED   = RGBColor(148, 163, 184)  # #94a3b8
    CARD_BG      = RGBColor(20, 29, 52)      # #141d34

    blank_slide_layout = prs.slide_layouts[6]

    def apply_bg(slide):
        bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(7.5))
        bg.fill.solid()
        bg.fill.fore_color.rgb = BG_COLOR
        bg.line.fill.background()
        return bg

    def add_footer(slide, current_idx, total_count):
        f_line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(6.85), Inches(11.733), Inches(0.02))
        f_line.fill.solid()
        f_line.fill.fore_color.rgb = RGBColor(30, 41, 59)
        f_line.line.fill.background()

        tx_box = slide.shapes.add_textbox(Inches(0.8), Inches(6.9), Inches(8.0), Inches(0.4))
        tf = tx_box.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = f"VAANI 2.0 AI Assistant  |  {main_title}"
        p.font.size = Pt(10)
        p.font.color.rgb = TEXT_MUTED

        tx_box_r = slide.shapes.add_textbox(Inches(11.0), Inches(6.9), Inches(1.5), Inches(0.4))
        tf_r = tx_box_r.text_frame
        p_r = tf_r.paragraphs[0]
        p_r.text = f"Slide {current_idx} of {total_count}"
        p_r.alignment = PP_ALIGN.RIGHT
        p_r.font.size = Pt(10)
        p_r.font.color.rgb = ACCENT_CYAN

    # ── SLIDE 1: Title Slide ──────────────────────────────────────────────────
    s1 = prs.slides.add_slide(blank_slide_layout)
    apply_bg(s1)

    accent_bar = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(1.5), Inches(2.2), Inches(0.35))
    accent_bar.fill.solid()
    accent_bar.fill.fore_color.rgb = ACCENT_CYAN
    accent_bar.line.fill.background()
    tf_bar = accent_bar.text_frame
    p_bar = tf_bar.paragraphs[0]
    p_bar.text = "MAJOR PROJECT PRESENTATION"
    p_bar.font.size = Pt(9.5)
    p_bar.font.bold = True
    p_bar.font.color.rgb = RGBColor(10, 15, 29)
    p_bar.alignment = PP_ALIGN.CENTER

    t_box = s1.shapes.add_textbox(Inches(0.8), Inches(2.2), Inches(11.7), Inches(2.0))
    tf_t = t_box.text_frame
    tf_t.word_wrap = True
    p_t = tf_t.paragraphs[0]
    p_t.text = main_title
    p_t.font.size = Pt(40)
    p_t.font.bold = True
    p_t.font.color.rgb = TEXT_WHITE

    p_sub = tf_t.add_paragraph()
    p_sub.text = subtitle
    p_sub.font.size = Pt(18)
    p_sub.font.color.rgb = ACCENT_INDIGO
    p_sub.space_before = Pt(12)

    meta_card = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(4.8), Inches(11.733), Inches(1.4))
    meta_card.fill.solid()
    meta_card.fill.fore_color.rgb = CARD_BG
    meta_card.line.color.rgb = RGBColor(40, 53, 84)
    tf_meta = meta_card.text_frame
    p_m1 = tf_meta.paragraphs[0]
    p_m1.text = "Prepared by: VAANI 2.0 Autonomous AI Voice Studio"
    p_m1.font.size = Pt(13)
    p_m1.font.bold = True
    p_m1.font.color.rgb = TEXT_WHITE
    p_m2 = tf_meta.add_paragraph()
    p_m2.text = f"B.Tech CSE Major Project  |  Date: {datetime.now().strftime('%B %d, %Y')}  |  Parul Institute of Technology"
    p_m2.font.size = Pt(11)
    p_m2.font.color.rgb = TEXT_MUTED
    p_m2.space_before = Pt(4)

    # ── SLIDES 2..N: Content Slides ──────────────────────────────────────────
    slides_to_render = custom_slides or syn["slides"]
    if num_slides and len(slides_to_render) > (num_slides - 1):
        slides_to_render = slides_to_render[:(num_slides - 1)]

    total_slides = 1 + len(slides_to_render)

    for idx, slide_item in enumerate(slides_to_render, start=2):
        s = prs.slides.add_slide(blank_slide_layout)
        apply_bg(s)
        add_footer(s, idx, total_slides)

        s_title = slide_item.get("title", f"Section {idx - 1}")
        s_bullets = slide_item.get("bullets", [])

        title_box = s.shapes.add_textbox(Inches(0.8), Inches(0.6), Inches(11.733), Inches(0.9))
        tf_st = title_box.text_frame
        tf_st.word_wrap = True
        p_st = tf_st.paragraphs[0]
        p_st.text = s_title
        p_st.font.size = Pt(28)
        p_st.font.bold = True
        p_st.font.color.rgb = ACCENT_CYAN

        c_card = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(1.6), Inches(11.733), Inches(4.9))
        c_card.fill.solid()
        c_card.fill.fore_color.rgb = CARD_BG
        c_card.line.color.rgb = RGBColor(40, 53, 84)

        content_box = s.shapes.add_textbox(Inches(1.1), Inches(1.8), Inches(11.1), Inches(4.5))
        tf_c = content_box.text_frame
        tf_c.word_wrap = True

        for b_idx, bullet in enumerate(s_bullets):
            p_b = tf_c.paragraphs[0] if b_idx == 0 else tf_c.add_paragraph()
            p_b.text = f"•  {bullet}"
            p_b.font.size = Pt(17)
            p_b.font.color.rgb = TEXT_WHITE
            p_b.space_after = Pt(18)

    timestamp = int(time.time())
    safe_topic = re.sub(r"[^a-zA-Z0-9_]+", "_", topic.strip().lower())[:25]
    filename = f"presentation_{safe_topic}_{timestamp}.pptx"
    filepath = os.path.join(GENERATED_DIR, filename)
    prs.save(filepath)

    file_size_kb = round(os.path.getsize(filepath) / 1024, 1)

    return {
        "success": True,
        "filename": filename,
        "filepath": filepath,
        "file_url": f"/generated/{filename}",
        "topic": topic,
        "title": main_title,
        "type": "pptx",
        "slides_count": total_slides,
        "file_size_kb": file_size_kb,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }


# ══════════════════════════════════════════════════════════════════════════════
#  2. EXCEL SPREADSHEET (.XLSX) GENERATOR (openpyxl)
# ══════════════════════════════════════════════════════════════════════════════
def generate_xlsx(topic: str, title: str = None, headers: list = None, rows: list = None, theme: str = "cyan") -> dict:
    """
    Generates a professional Excel workbook (.xlsx) with styled header rows,
    alternating zebra stripes, auto-fitted columns, and automated summary formulas.
    """
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    syn = _synthesize_topic(topic)
    default_excel = syn["excel_data"]

    sheet_title = title or default_excel["title"]
    sheet_headers = headers or default_excel["headers"]
    sheet_rows = rows or default_excel["rows"]

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Data Matrix"
    ws.views.sheetView[0].showGridLines = True

    HEADER_FILL = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    ZEBRA_FILL  = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    TOTAL_FILL  = PatternFill(start_color="E2E8F0", end_color="E2E8F0", fill_type="solid")
    BORDER_SIDE = Side(border_style="thin", color="CBD5E1")
    CELL_BORDER = Border(left=BORDER_SIDE, right=BORDER_SIDE, top=BORDER_SIDE, bottom=BORDER_SIDE)

    HEADER_FONT = Font(name="Segoe UI", size=11, bold=True, color="38BDF8")
    TITLE_FONT  = Font(name="Segoe UI", size=14, bold=True, color="0F172A")
    BODY_FONT   = Font(name="Segoe UI", size=10, color="1E293B")
    TOTAL_FONT  = Font(name="Segoe UI", size=10, bold=True, color="0F172A")

    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(sheet_headers))
    title_cell = ws.cell(row=1, column=1, value=f"{sheet_title} — VAANI 2.0 Data Sheet")
    title_cell.font = TITLE_FONT
    title_cell.alignment = Alignment(vertical="center", indent=1)
    ws.row_dimensions[1].height = 32

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(sheet_headers))
    sub_cell = ws.cell(row=2, column=1, value=f"Generated autonomously by VAANI 2.0 Engine on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    sub_cell.font = Font(name="Segoe UI", size=9, italic=True, color="64748B")
    sub_cell.alignment = Alignment(vertical="center", indent=1)
    ws.row_dimensions[2].height = 20

    ws.row_dimensions[3].height = 10

    for col_idx, header_text in enumerate(sheet_headers, start=1):
        cell = ws.cell(row=4, column=col_idx, value=header_text)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = CELL_BORDER
    ws.row_dimensions[4].height = 28

    numeric_cols = set()
    start_row = 5
    for r_offset, row_data in enumerate(sheet_rows):
        current_row = start_row + r_offset
        ws.row_dimensions[current_row].height = 22
        is_even = (r_offset % 2 == 0)

        for col_idx, val in enumerate(row_data, start=1):
            cell = ws.cell(row=current_row, column=col_idx)
            cell.font = BODY_FONT
            cell.border = CELL_BORDER
            if not is_even:
                cell.fill = ZEBRA_FILL

            if isinstance(val, (int, float)):
                cell.value = val
                numeric_cols.add(col_idx)
                cell.alignment = Alignment(horizontal="right", vertical="center")
            else:
                cell.value = str(val)
                cell.alignment = Alignment(horizontal="left", vertical="center")

    last_data_row = start_row + len(sheet_rows) - 1

    if numeric_cols and len(sheet_rows) > 1:
        total_row = last_data_row + 1
        ws.row_dimensions[total_row].height = 24
        for col_idx in range(1, len(sheet_headers) + 1):
            cell = ws.cell(row=total_row, column=col_idx)
            cell.font = TOTAL_FONT
            cell.fill = TOTAL_FILL
            cell.border = CELL_BORDER

            if col_idx == 1:
                cell.value = "TOTAL / AVERAGE"
                cell.alignment = Alignment(horizontal="left", vertical="center")
            elif col_idx in numeric_cols:
                col_letter = get_column_letter(col_idx)
                cell.value = f"=SUM({col_letter}{start_row}:{col_letter}{last_data_row})"
                cell.alignment = Alignment(horizontal="right", vertical="center")

    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            if cell.row > 2 and cell.value:
                max_len = max(max_len, len(str(cell.value)))
        ws.column_dimensions[col_letter].width = max(max_len + 4, 14)

    timestamp = int(time.time())
    safe_topic = re.sub(r"[^a-zA-Z0-9_]+", "_", topic.strip().lower())[:25]
    filename = f"sheet_{safe_topic}_{timestamp}.xlsx"
    filepath = os.path.join(GENERATED_DIR, filename)
    wb.save(filepath)

    file_size_kb = round(os.path.getsize(filepath) / 1024, 1)

    return {
        "success": True,
        "filename": filename,
        "filepath": filepath,
        "file_url": f"/generated/{filename}",
        "topic": topic,
        "title": sheet_title,
        "type": "xlsx",
        "row_count": len(sheet_rows),
        "headers": sheet_headers,
        "preview_rows": sheet_rows[:5],
        "file_size_kb": file_size_kb,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }


# ══════════════════════════════════════════════════════════════════════════════
#  3. PDF DOCUMENT REPORT GENERATOR (reportlab)
# ══════════════════════════════════════════════════════════════════════════════
def generate_pdf(topic: str, title: str = None, sections: list = None, table_data: list = None, theme: str = "modern") -> dict:
    """
    Generates a publication-quality PDF report (.pdf) with cover banner,
    styled sections, callout boxes, data tables, and headers/footers with page numbers.
    """
    from reportlab.lib.pagesizes import letter
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.pdfgen import canvas

    syn = _synthesize_topic(topic)
    doc_title = title or syn["title"]
    doc_sections = sections or syn["pdf_sections"]
    doc_table = table_data or syn["excel_data"]

    timestamp = int(time.time())
    safe_topic = re.sub(r"[^a-zA-Z0-9_]+", "_", topic.strip().lower())[:25]
    filename = f"report_{safe_topic}_{timestamp}.pdf"
    filepath = os.path.join(GENERATED_DIR, filename)

    class NumberedCanvas(canvas.Canvas):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._saved_page_states = []

        def showPage(self):
            self._saved_page_states.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            num_pages = len(self._saved_page_states)
            for state in self._saved_page_states:
                self.__dict__.update(state)
                self.draw_page_decorations(num_pages)
                super().showPage()
            super().save()

        def draw_page_decorations(self, total_pages):
            self.saveState()
            if self._pageNumber > 1:
                self.setFont("Helvetica", 8)
                self.setFillColor(colors.HexColor("#64748B"))
                self.drawString(54, 750, f"VAANI 2.0 AI Assistant  |  {doc_title}")
                self.setStrokeColor(colors.HexColor("#E2E8F0"))
                self.setLineWidth(0.5)
                self.line(54, 744, 558, 744)

            self.setStrokeColor(colors.HexColor("#E2E8F0"))
            self.setLineWidth(0.5)
            self.line(54, 48, 558, 48)
            self.setFont("Helvetica", 8)
            self.setFillColor(colors.HexColor("#64748B"))
            self.drawString(54, 34, f"Generated by VAANI 2.0 Engine — {datetime.now().strftime('%b %d, %Y')}")
            self.drawRightString(558, 34, f"Page {self._pageNumber} of {total_pages}")
            self.restoreState()

    doc = SimpleDocTemplate(
        filepath,
        pagesize=letter,
        leftMargin=54,
        rightMargin=54,
        topMargin=54,
        bottomMargin=60
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=24,
        leading=28,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=6
    )

    subtitle_style = ParagraphStyle(
        "DocSub",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#0284C7"),
        spaceAfter=14
    )

    meta_style = ParagraphStyle(
        "DocMeta",
        parent=styles["Normal"],
        fontName="Helvetica-Oblique",
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#64748B"),
        spaceAfter=18
    )

    h2_style = ParagraphStyle(
        "DocH2",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=17,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=14,
        spaceAfter=6
    )

    body_style = ParagraphStyle(
        "DocBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10,
        leading=15,
        textColor=colors.HexColor("#334155"),
        spaceAfter=10
    )

    table_header_style = ParagraphStyle(
        "TableHeader",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9,
        leading=11,
        textColor=colors.white,
        alignment=1
    )

    table_cell_style = ParagraphStyle(
        "TableCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#1E293B")
    )

    story = []

    story.append(Paragraph(doc_title, title_style))
    story.append(Paragraph(syn["subtitle"], subtitle_style))
    story.append(Paragraph(f"Autonomous Technical Report  |  Prepared for B.Tech Major Project  |  Date: {datetime.now().strftime('%B %d, %Y')}", meta_style))
    story.append(Spacer(1, 8))

    for heading, text in doc_sections:
        story.append(Paragraph(heading, h2_style))
        story.append(Paragraph(text, body_style))
        story.append(Spacer(1, 4))

    if doc_table and "headers" in doc_table and "rows" in doc_table:
        story.append(Spacer(1, 10))
        story.append(Paragraph("System Data & Empirical Metrics", h2_style))

        table_rows = []
        h_row = [Paragraph(str(h), table_header_style) for h in doc_table["headers"]]
        table_rows.append(h_row)

        for r in doc_table["rows"][:8]:
            row_cells = [Paragraph(str(c), table_cell_style) for c in r]
            table_rows.append(row_cells)

        col_w = (504 / len(doc_table["headers"]))
        t = Table(table_rows, colWidths=[col_w] * len(doc_table["headers"]))
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ]))
        story.append(t)

    doc.build(story, canvasmaker=NumberedCanvas)

    file_size_kb = round(os.path.getsize(filepath) / 1024, 1)

    return {
        "success": True,
        "filename": filename,
        "filepath": filepath,
        "file_url": f"/generated/{filename}",
        "topic": topic,
        "title": doc_title,
        "type": "pdf",
        "sections_count": len(doc_sections),
        "file_size_kb": file_size_kb,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }


# ══════════════════════════════════════════════════════════════════════════════
#  4. EXPORT NOTES & TASKS TO FORMATTED PDF
# ══════════════════════════════════════════════════════════════════════════════
def export_notes_pdf(notes: list, todos: list) -> dict:
    """Exports user notes and todos to a styled PDF summary."""
    from reportlab.lib.pagesizes import letter
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

    timestamp = int(time.time())
    filename = f"exported_notes_tasks_{timestamp}.pdf"
    filepath = os.path.join(GENERATED_DIR, filename)

    doc = SimpleDocTemplate(filepath, pagesize=letter, leftMargin=54, rightMargin=54, topMargin=54, bottomMargin=54)
    styles = getSampleStyleSheet()

    h1 = ParagraphStyle("H1", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=20, leading=24, textColor=colors.HexColor("#0F172A"), spaceAfter=6)
    meta = ParagraphStyle("Meta", parent=styles["Normal"], fontName="Helvetica", fontSize=9, textColor=colors.HexColor("#64748B"), spaceAfter=14)
    h2 = ParagraphStyle("H2", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=13, leading=16, textColor=colors.HexColor("#0284C7"), spaceBefore=12, spaceAfter=8)
    item_style = ParagraphStyle("Item", parent=styles["Normal"], fontName="Helvetica", fontSize=10, leading=14, textColor=colors.HexColor("#334155"), spaceAfter=6)

    story = [
        Paragraph("VAANI 2.0 — Productivity Export Summary", h1),
        Paragraph(f"Generated on {datetime.now().strftime('%B %d, %Y at %I:%M %p')}  |  Parul Institute of Technology", meta),
        Spacer(1, 10),
        Paragraph("📝 Saved Notes", h2),
    ]

    if not notes:
        story.append(Paragraph("<i>No notes currently saved.</i>", item_style))
    else:
        for i, n in enumerate(notes, 1):
            story.append(Paragraph(f"<b>{i}.</b> {n.get('content', '')} <font color='#64748b' size='8'>({n.get('created_at', '')})</font>", item_style))

    story.append(Spacer(1, 14))
    story.append(Paragraph("✅ Tasks & To-Do List", h2))

    if not todos:
        story.append(Paragraph("<i>No tasks currently saved.</i>", item_style))
    else:
        for i, t in enumerate(todos, 1):
            status = "✓ COMPLETED" if t.get("completed") else "○ PENDING"
            color = "#10b981" if t.get("completed") else "#f59e0b"
            story.append(Paragraph(f"<b>{i}.</b> <font color='{color}'>[{status}]</font> {t.get('content', '')}", item_style))

    doc.build(story)
    file_size_kb = round(os.path.getsize(filepath) / 1024, 1)

    return {
        "success": True,
        "filename": filename,
        "filepath": filepath,
        "file_url": f"/generated/{filename}",
        "title": "Notes & Tasks Export",
        "type": "pdf",
        "file_size_kb": file_size_kb,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }


# ══════════════════════════════════════════════════════════════════════════════
#  5. LIST GENERATED DOCUMENTS
# ══════════════════════════════════════════════════════════════════════════════
def list_generated_documents() -> list:
    """Returns a list of all generated documents with file metadata."""
    if not os.path.exists(GENERATED_DIR):
        return []

    docs = []
    for fname in os.listdir(GENERATED_DIR):
        fpath = os.path.join(GENERATED_DIR, fname)
        if not os.path.isfile(fpath):
            continue

        ext = fname.split(".")[-1].lower()
        if ext not in ("pptx", "xlsx", "pdf"):
            continue

        st = os.stat(fpath)
        docs.append({
            "filename": fname,
            "filepath": fpath,
            "file_url": f"/generated/{fname}",
            "type": ext,
            "size_kb": round(st.st_size / 1024, 1),
            "modified_time": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
        })

    docs.sort(key=lambda d: d["modified_time"], reverse=True)
    return docs


# ==============================================================================
#  MODULE 4: EMBEDDED SINGLE-PAGE WEB FRONTEND
# ==============================================================================
EMBEDDED_HTML = '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="UTF-8"/>\n<meta name="viewport" content="width=device-width,initial-scale=1.0"/>\n<title>VAANI 2.0 — AI Voice Assistant & Engineering Studio</title>\n<link rel="icon" href="data:image/svg+xml,<svg xmlns=\'http://www.w3.org/2000/svg\' viewBox=\'0 0 100 100\'><text y=\'.9em\' font-size=\'90\'>🎙️</text></svg>"/>\n<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@300;400;500;700&family=Space+Grotesk:wght@400;500;600;700;800&display=swap" rel="stylesheet"/>\n<style>\n/*\n * style.css  —  VAANI 2.0  |  Dark Glassmorphism Theme & Engineering Studio\n * =========================================================================\n * Design: High-tech Dark Cyberpunk & Glassmorphism\n * Palette: Cyan (#38bdf8), Indigo (#818cf8), Emerald (#34d399) on dark navy\n * Font: Space Grotesk & JetBrains Mono\n */\n\n:root {\n  --bg:           #05070a;\n  --bg-panel:     rgba(15, 23, 42, 0.55);\n  --glass:        rgba(30, 41, 59, 0.55);\n  --glass-border: rgba(255, 255, 255, 0.08);\n  --glass-glow:   rgba(56, 189, 248, 0.15);\n\n  --accent:       #38bdf8;\n  --accent-glow:  rgba(56, 189, 248, 0.40);\n  --secondary:    #818cf8;\n  --sec-glow:     rgba(129, 140, 248, 0.40);\n  --success:      #34d399;\n  --warning:      #fbbf24;\n  --danger:       #f87171;\n\n  --pptx-color:   #fb923c;\n  --xlsx-color:   #34d399;\n  --pdf-color:    #f87171;\n\n  --text:         #f1f5f9;\n  --text-muted:   #94a3b8;\n  --text-dim:     #64748b;\n\n  --radius-lg:    24px;\n  --radius-md:    16px;\n  --radius-sm:    10px;\n  --sidebar-w:    236px;\n  --orb-size:     148px;\n}\n\n*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }\nhtml, body { height: 100%; }\n\nbody {\n  font-family: \'Space Grotesk\', system-ui, sans-serif;\n  background: var(--bg);\n  color: var(--text);\n  min-height: 100vh;\n  overflow-x: hidden;\n}\n\n.mesh-bg {\n  position: fixed; inset: 0; z-index: -1; pointer-events: none;\n  background:\n    radial-gradient(circle at 0% 0%,   rgba(56,189,248,.15) 0%, transparent 52%),\n    radial-gradient(circle at 100% 0%,  rgba(129,140,248,.15) 0%, transparent 52%),\n    radial-gradient(circle at 50% 100%, rgba(52,211,153,.09)  0%, transparent 52%);\n  filter: blur(80px);\n}\n\na { color: inherit; text-decoration: none; }\nbutton { font-family: inherit; cursor: pointer; }\ninput, select, textarea { font-family: inherit; }\ncode { font-family: \'JetBrains Mono\', monospace; font-size: .85em;\n       background: rgba(255,255,255,.08); padding: 2px 6px; border-radius: 5px; }\n\n.shell { display: flex; min-height: 100vh; }\n\n/* ── Sidebar ────────────────────────────────────────────────────────────── */\n.sidebar {\n  width: var(--sidebar-w); flex-shrink: 0;\n  padding: 24px 16px;\n  display: flex; flex-direction: column; gap: 24px;\n  border-right: 1px solid var(--glass-border);\n  background: rgba(5, 8, 15, 0.70);\n  backdrop-filter: blur(18px);\n  position: sticky; top: 0; height: 100vh; overflow-y: auto;\n}\n\n.brand { display: flex; align-items: center; gap: 10px; padding: 0 4px; }\n.brand-mark {\n  width: 38px; height: 38px; border-radius: 11px; flex-shrink: 0;\n  background: radial-gradient(circle at 35% 30%, var(--accent), var(--secondary) 70%);\n  box-shadow: 0 0 20px var(--accent-glow);\n}\n.brand-text .logo {\n  font-size: 1.3rem; font-weight: 800; letter-spacing: -.5px;\n  background: linear-gradient(135deg, var(--accent), var(--secondary));\n  background-clip: text; -webkit-background-clip: text; -webkit-text-fill-color: transparent;\n}\n.brand-text .logo-sub {\n  font-size: .58rem; letter-spacing: 2px; color: var(--text-dim);\n  text-transform: uppercase; font-weight: 700;\n}\n\n.nav-group { display: flex; flex-direction: column; gap: 4px; }\n.nav-label {\n  font-size: .62rem; letter-spacing: 1.8px; text-transform: uppercase;\n  color: var(--text-dim); font-weight: 700; padding: 0 10px; margin-bottom: 4px;\n}\n.nav-btn {\n  display: flex; align-items: center; gap: 11px;\n  padding: 11px 10px; border-radius: var(--radius-sm);\n  background: transparent; border: 1px solid transparent;\n  color: var(--text-muted); font-size: .86rem; font-weight: 600;\n  text-align: left; transition: .2s;\n}\n.nav-btn:hover { background: var(--glass); color: var(--text); }\n.nav-btn.active {\n  background: var(--glass); border-color: var(--glass-border);\n  color: var(--text); box-shadow: inset 2px 0 0 var(--accent);\n}\n.nav-btn .icon { width: 20px; text-align: center; font-size: 1rem; }\n\n.sidebar-footer { margin-top: auto; display: flex; flex-direction: column; gap: 12px; }\n.lang-select-wrap label {\n  font-size: .6rem; letter-spacing: 1.8px; text-transform: uppercase;\n  color: var(--text-dim); font-weight: 700; margin-bottom: 6px; display: block;\n}\n#langSelect {\n  width: 100%; padding: 9px 10px; border-radius: var(--radius-sm);\n  background: var(--glass); border: 1px solid var(--glass-border);\n  color: var(--text); font-size: .8rem; font-weight: 600; outline: none;\n}\n#langSelect:focus { border-color: var(--accent); }\n.free-pill {\n  font-size: .68rem; color: var(--accent); font-weight: 700; letter-spacing: .3px;\n  background: rgba(56,189,248,.10); border: 1px solid rgba(56,189,248,.28);\n  padding: 7px 10px; border-radius: var(--radius-sm); text-align: center;\n}\n\n/* ── Main content area ──────────────────────────────────────────────────── */\n.main { flex: 1; min-width: 0; padding: 28px 32px 60px; position: relative; z-index: 1; }\n\n.topbar {\n  display: flex; align-items: center; justify-content: space-between; margin-bottom: 24px;\n}\n.topbar-right { display: flex; align-items: center; gap: 14px; }\n.page-title  { font-size: 1.45rem; font-weight: 700; letter-spacing: -.4px; }\n.page-sub    { font-size: .8rem; color: var(--text-muted); margin-top: 3px; }\n\n/* Telemetry HUD Bar */\n.hud-bar { display: flex; align-items: center; gap: 8px; }\n.hud-metric {\n  font-family: \'JetBrains Mono\', monospace; font-size: .72rem; font-weight: 700;\n  padding: 6px 11px; border-radius: 100px;\n  background: rgba(15, 23, 42, 0.75); border: 1px solid rgba(56,189,248,.25);\n  color: var(--accent);\n}\n.hud-metric.warn { color: var(--warning); border-color: rgba(251,191,36,.4); }\n\n.sound-pill-btn {\n  font-size: .7rem; font-weight: 700; padding: 6px 12px; border-radius: 100px;\n  background: var(--glass); border: 1px solid var(--glass-border);\n  color: var(--text-muted); transition: .2s;\n}\n.sound-pill-btn:hover { color: var(--text); border-color: var(--accent); }\n.sound-pill-btn.muted { opacity: .6; color: var(--danger); border-color: rgba(248,113,113,.3); }\n\n/* Status pill */\n.status-pill {\n  display: flex; align-items: center; gap: 10px;\n  padding: 8px 18px; border-radius: 100px;\n  background: var(--glass); backdrop-filter: blur(12px);\n  border: 1px solid var(--glass-border);\n  font-size: .73rem; font-weight: 700; color: var(--text-muted);\n  transition: .4s;\n}\n.status-pill.glow { border-color: var(--accent); box-shadow: 0 0 18px var(--accent-glow); color: var(--text); }\n.sdot { width: 9px; height: 9px; border-radius: 50%; background: var(--text-dim); transition: .4s; }\n.sdot.listen { background: var(--success);   box-shadow: 0 0 14px var(--success); }\n.sdot.speak  { background: var(--secondary); box-shadow: 0 0 14px var(--secondary); }\n\n/* ── Views ─────────────────────────────────────────────────────────────── */\n.view { display: none; }\n.view.active { display: block; animation: fadein .3s ease; }\n@keyframes fadein { from { opacity:0; transform:translateY(6px); } to { opacity:1; transform:none; } }\n\n/* ── Assistant view ─────────────────────────────────────────────────────── */\n.assistant-grid {\n  display: grid; grid-template-columns: 1fr 370px; gap: 24px; align-items: start;\n}\n\n.hero {\n  padding: 38px 28px; text-align: center;\n  background: var(--bg-panel); backdrop-filter: blur(16px);\n  border: 1px solid var(--glass-border); border-radius: var(--radius-lg);\n  display: flex; flex-direction: column; align-items: center;\n  transition: .4s;\n}\n.hero:hover { border-color: rgba(255,255,255,.14); box-shadow: 0 20px 50px rgba(0,0,0,.45); }\n\n.orb-wrapper {\n  position: relative; width: 260px; height: 260px;\n  display: flex; align-items: center; justify-content: center;\n}\n.orb {\n  position: relative; width: var(--orb-size); height: var(--orb-size);\n  border-radius: 50%; z-index: 10;\n  background: radial-gradient(circle at 35% 30%, var(--accent), var(--secondary) 60%, var(--bg));\n  box-shadow: 0 0 55px var(--accent-glow), 0 0 100px var(--sec-glow),\n              inset 0 0 22px rgba(255,255,255,.18);\n  display: flex; align-items: center; justify-content: center;\n  cursor: pointer; transition: .4s cubic-bezier(.34,1.56,.64,1);\n}\n.orb:hover { transform: scale(1.06); }\n.orb-icon { font-size: 2.8rem; filter: drop-shadow(0 2px 6px rgba(0,0,0,.4)); }\n\n.orb-pulse {\n  position: absolute; width: 100%; height: 100%;\n  border-radius: 50%; border: 2px solid var(--accent);\n  opacity: 0; pointer-events: none;\n}\n.s-listen .orb-pulse { animation: pulse 1.2s infinite; border-color: var(--success); }\n.s-speak  .orb-pulse { animation: pulse .9s  infinite; border-color: var(--secondary); }\n@keyframes pulse { 0%{transform:scale(1);opacity:.85} 100%{transform:scale(3.2);opacity:0} }\n\n.orb-rings {\n  position: absolute; inset: 0;\n  border: 1px dashed rgba(255,255,255,.08); border-radius: 50%;\n  animation: spin 24s linear infinite;\n}\n.orb-rings::before {\n  content:""; position:absolute; inset:-40px;\n  border: 1px solid rgba(56,189,248,.07); border-radius:50%;\n  animation: spin 36s linear infinite reverse;\n}\n@keyframes spin { to { transform: rotate(360deg); } }\n\n.live-txt { margin-top: 18px; font-size: .92rem; color: var(--text-muted); min-height: 22px; }\n.live-txt.active { color: var(--accent); font-weight: 600; }\n\n.quick-commands {\n  width: 100%; display: grid;\n  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));\n  gap: 8px; margin-top: 22px;\n}\n.qc-btn {\n  display: flex; align-items: center; gap: 8px;\n  padding: 10px 12px; font-size: .77rem; font-weight: 600;\n  background: var(--glass); border: 1px solid var(--glass-border);\n  border-radius: var(--radius-sm); color: var(--text-muted);\n  text-align: left; transition: .18s;\n}\n.qc-btn:hover { background: rgba(56,189,248,.12); border-color: var(--accent); color: var(--text); }\n.qc-btn.special {\n  border-color: rgba(56,189,248,.35); background: rgba(56,189,248,.07); color: var(--text);\n}\n.qc-btn.special:hover { background: rgba(56,189,248,.2); box-shadow: 0 0 12px var(--accent-glow); }\n\n.input-row { width: 100%; display: flex; gap: 9px; margin-top: 20px; }\n.ti {\n  flex: 1; padding: 12px 16px; border-radius: var(--radius-sm);\n  border: 1px solid var(--glass-border); background: var(--glass);\n  color: var(--text); font-size: .86rem; outline: none;\n  transition: .2s;\n}\n.ti:focus { border-color: var(--accent); background: rgba(30,41,59,.7); }\n.send-btn {\n  padding: 12px 22px; border-radius: var(--radius-sm); border: none;\n  background: linear-gradient(135deg, var(--accent), var(--secondary));\n  color: #05070a; font-weight: 700; font-size: .84rem;\n  transition: .18s;\n}\n.send-btn:hover { opacity: .9; transform: scale(1.02); }\n\n/* ── Conversation panel ─────────────────────────────────────────────────── */\n.panel {\n  background: var(--bg-panel); backdrop-filter: blur(16px);\n  border: 1px solid var(--glass-border); border-radius: var(--radius-lg);\n  padding: 22px;\n}\n.panel-title {\n  font-size: .72rem; letter-spacing: 1.8px; text-transform: uppercase;\n  color: var(--text-dim); font-weight: 700; margin-bottom: 14px;\n}\n.conv {\n  display: flex; flex-direction: column; gap: 12px;\n  max-height: 520px; overflow-y: auto; padding-right: 4px;\n}\n.bub {\n  padding: 12px 15px; border-radius: 14px;\n  font-size: .84rem; line-height: 1.5; max-width: 96%;\n}\n.bub a { color: var(--accent); }\n.bub.v { background: var(--glass); border: 1px solid var(--glass-border); align-self: flex-start; }\n.bub.u {\n  background: linear-gradient(135deg,rgba(56,189,248,.16),rgba(129,140,248,.16));\n  border: 1px solid rgba(56,189,248,.35); align-self: flex-end;\n}\n.clear-link {\n  display: block; text-align: center; margin-top: 14px;\n  font-size: .72rem; color: var(--text-dim); background: none; border: none;\n}\n.clear-link:hover { color: var(--accent); }\n\n/* ── Interactive Chat Cards ─────────────────────────────────────────────── */\n.chat-doc-card {\n  margin-top: 10px; padding: 14px; border-radius: var(--radius-sm);\n  background: rgba(10, 15, 29, 0.85); border: 1px solid var(--glass-border);\n  display: flex; flex-direction: column; gap: 10px;\n}\n.chat-doc-card.pptx { border-color: rgba(251,146,60,.4); box-shadow: 0 0 15px rgba(251,146,60,.15); }\n.chat-doc-card.xlsx { border-color: rgba(52,211,153,.4); box-shadow: 0 0 15px rgba(52,211,153,.15); }\n.chat-doc-card.pdf  { border-color: rgba(248,113,113,.4); box-shadow: 0 0 15px rgba(248,113,113,.15); }\n\n.cdc-header { display: flex; align-items: center; gap: 10px; }\n.cdc-icon { font-size: 1.6rem; flex-shrink: 0; }\n.cdc-title { font-size: .88rem; font-weight: 700; color: var(--text); }\n.cdc-sub { font-size: .7rem; color: var(--text-muted); margin-top: 2px; }\n.cdc-actions { display: flex; gap: 8px; margin-top: 4px; }\n\n.chat-sys-card {\n  margin-top: 8px; padding: 14px; border-radius: var(--radius-sm);\n  background: rgba(10, 15, 29, 0.9); border: 1px solid rgba(56,189,248,.3);\n}\n.csc-head { font-size: .75rem; font-weight: 700; text-transform: uppercase; color: var(--accent); letter-spacing: 1px; margin-bottom: 10px; }\n.csc-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }\n.csc-item { background: var(--glass); padding: 8px 10px; border-radius: 8px; border: 1px solid var(--glass-border); }\n.csc-lbl { font-size: .62rem; color: var(--text-dim); text-transform: uppercase; font-weight: 700; }\n.csc-val { font-family: \'JetBrains Mono\', monospace; font-size: .95rem; font-weight: 700; color: var(--text); margin-top: 2px; }\n.csc-val.warn { color: var(--warning); }\n.csc-os { font-size: .68rem; color: var(--text-muted); margin-top: 10px; }\n\n.chat-code-card {\n  margin-top: 8px; padding: 14px; border-radius: var(--radius-sm);\n  background: rgba(10, 15, 29, 0.95); border: 1px solid rgba(129,140,248,.35);\n}\n.ccc-head { display: flex; justify-content: space-between; align-items: center; font-size: .82rem; font-weight: 700; color: var(--secondary); margin-bottom: 8px; }\n.badge-pill { font-size: .66rem; background: rgba(129,140,248,.15); color: var(--secondary); padding: 2px 8px; border-radius: 100px; font-weight: 600; }\n.chat-code-card pre { max-height: 240px; overflow-y: auto; margin-bottom: 8px; }\n.chat-code-card code { display: block; padding: 10px; background: rgba(0,0,0,.4); border-radius: 6px; font-size: .78rem; line-height: 1.45; color: #a5f3fc; }\n.ccc-expl { font-size: .74rem; color: var(--text-muted); line-height: 1.4; }\n\n/* ── 3. CSE Code Studio Styling ─────────────────────────────────────────── */\n.code-controls-row {\n  display: flex; gap: 12px; margin-bottom: 18px; align-items: flex-end; flex-wrap: wrap;\n}\n.control-group { display: flex; flex-direction: column; gap: 6px; }\n.control-group.flex-fill { flex: 1; min-width: 200px; }\n.control-group label {\n  font-size: .66rem; font-weight: 700; color: var(--text-dim); text-transform: uppercase; letter-spacing: .8px;\n}\n.control-group select, .control-group input {\n  padding: 9px 12px; border-radius: var(--radius-sm);\n  background: var(--glass); border: 1px solid var(--glass-border);\n  color: var(--text); font-size: .82rem; outline: none;\n}\n.control-group select:focus, .control-group input:focus { border-color: var(--accent); }\n\n.code-editor-card {\n  background: rgba(10, 15, 29, 0.95); border: 1px solid var(--glass-border);\n  border-radius: var(--radius-md); padding: 16px; margin-bottom: 18px;\n}\n.cec-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }\n.cec-title { font-size: .95rem; font-weight: 700; color: var(--accent); }\n.cec-actions { display: flex; align-items: center; gap: 10px; }\n.run-code-btn {\n  padding: 6px 14px; border-radius: 6px; border: none;\n  background: linear-gradient(135deg, var(--success), #059669);\n  color: #05070a; font-size: .75rem; font-weight: 700; transition: .2s;\n}\n.run-code-btn:hover { opacity: .9; transform: scale(1.03); }\n\n.code-snippet-pre {\n  background: rgba(0, 0, 0, 0.5); border: 1px solid rgba(255,255,255,.05);\n  border-radius: var(--radius-sm); padding: 14px; max-height: 280px; overflow-y: auto;\n}\n.code-snippet-pre code {\n  color: #a5f3fc; font-size: .82rem; line-height: 1.5; background: none; padding: 0;\n}\n.code-expl-footer { font-size: .76rem; color: var(--text-muted); margin-top: 10px; line-height: 1.45; }\n\n.terminal-widget {\n  background: #000; border: 1px solid var(--glass-border);\n  border-radius: var(--radius-md); overflow: hidden;\n}\n.term-head {\n  display: flex; align-items: center; gap: 10px; padding: 8px 14px;\n  background: rgba(30, 41, 59, 0.6); border-bottom: 1px solid rgba(255,255,255,.05);\n}\n.term-dots { display: flex; gap: 6px; }\n.term-dots span { width: 9px; height: 9px; border-radius: 50%; }\n.td-r { background: #ef4444; } .td-y { background: #f59e0b; } .td-g { background: #10b981; }\n.term-title { font-size: .68rem; font-family: \'JetBrains Mono\', monospace; color: var(--text-dim); }\n.term-output {\n  padding: 14px; font-family: \'JetBrains Mono\', monospace; font-size: .8rem; min-height: 90px;\n}\n.term-dim { color: var(--text-dim); }\n.term-success { color: var(--success); font-size: .74rem; margin-bottom: 8px; font-weight: 700; }\n.term-err { color: var(--danger); font-size: .74rem; margin-bottom: 8px; font-weight: 700; }\n.term-body { color: #f8fafc; line-height: 1.45; white-space: pre-wrap; font-size: .8rem; }\n.term-body.err { color: #fca5a5; }\n\n/* Export Notes button */\n.export-notes-btn {\n  padding: 6px 12px; border-radius: 6px; border: 1px solid rgba(56,189,248,.3);\n  background: rgba(56,189,248,.1); color: var(--accent); font-size: .72rem; font-weight: 700;\n  transition: .2s;\n}\n.export-notes-btn:hover { background: var(--accent); color: #05070a; }\n\n/* ── Document Studio view ───────────────────────────────────────────────── */\n.doc-wizard-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; }\n.wizard-card {\n  background: var(--bg-panel); backdrop-filter: blur(16px);\n  border: 1px solid var(--glass-border); border-radius: var(--radius-md);\n  padding: 20px; display: flex; flex-direction: column; gap: 14px;\n  transition: .3s;\n}\n.wizard-card:hover { border-color: rgba(255,255,255,.16); transform: translateY(-2px); }\n.wizard-card.pptx { border-top: 3px solid var(--pptx-color); }\n.wizard-card.xlsx { border-top: 3px solid var(--xlsx-color); }\n.wizard-card.pdf  { border-top: 3px solid var(--pdf-color); }\n\n.wz-head { display: flex; align-items: center; gap: 12px; }\n.wz-icon { font-size: 1.8rem; }\n.wz-head h3 { font-size: .95rem; font-weight: 700; color: var(--text); }\n.wz-head p { font-size: .72rem; color: var(--text-muted); margin-top: 2px; }\n\n.wz-inputs { display: flex; flex-direction: column; gap: 8px; }\n.wz-inputs input, .wz-inputs select {\n  padding: 9px 12px; border-radius: var(--radius-sm);\n  background: var(--glass); border: 1px solid var(--glass-border);\n  color: var(--text); font-size: .8rem; outline: none;\n}\n.wz-inputs input:focus, .wz-inputs select:focus { border-color: var(--accent); }\n\n.wz-btn {\n  padding: 10px 14px; border-radius: var(--radius-sm); border: none;\n  font-weight: 700; font-size: .8rem; color: #05070a; transition: .2s;\n}\n.wz-btn.pptx { background: linear-gradient(135deg, #fb923c, #f97316); }\n.wz-btn.xlsx { background: linear-gradient(135deg, #34d399, #10b981); }\n.wz-btn.pdf  { background: linear-gradient(135deg, #f87171, #ef4444); }\n.wz-btn:hover { opacity: .92; transform: scale(1.02); }\n\n/* Document Gallery */\n.doc-filter-bar { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }\n.doc-filter-btn {\n  font-size: .72rem; font-weight: 700; padding: 6px 12px; border-radius: 100px;\n  background: var(--glass); border: 1px solid var(--glass-border);\n  color: var(--text-muted); transition: .2s;\n}\n.doc-filter-btn.active { background: rgba(56,189,248,.15); border-color: var(--accent); color: var(--text); }\n.doc-count-badge { font-size: .72rem; font-weight: 700; color: var(--text-dim); margin-left: 6px; }\n\n.doc-gallery-grid {\n  display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));\n  gap: 16px; margin-top: 18px; max-height: 480px; overflow-y: auto; padding-right: 4px;\n}\n.doc-card {\n  background: var(--glass); border: 1px solid var(--glass-border);\n  border-radius: var(--radius-sm); padding: 14px;\n  display: flex; flex-direction: column; justify-content: space-between; gap: 12px;\n  transition: .2s;\n}\n.doc-card:hover { border-color: rgba(255,255,255,.18); transform: translateY(-2px); }\n.doc-card-top { display: flex; gap: 12px; align-items: flex-start; }\n.doc-icon-wrap {\n  width: 42px; height: 42px; border-radius: 10px;\n  display: flex; align-items: center; justify-content: center; font-size: 1.4rem; flex-shrink: 0;\n}\n.doc-icon-wrap.pptx { background: rgba(251,146,60,.15); }\n.doc-icon-wrap.xlsx { background: rgba(52,211,153,.15); }\n.doc-icon-wrap.pdf  { background: rgba(248,113,113,.15); }\n\n.doc-card-info { min-width: 0; flex: 1; }\n.doc-tag { font-size: .6rem; font-weight: 800; letter-spacing: .8px; padding: 2px 7px; border-radius: 4px; display: inline-block; margin-bottom: 4px; }\n.doc-tag.pptx { background: rgba(251,146,60,.2); color: var(--pptx-color); }\n.doc-tag.xlsx { background: rgba(52,211,153,.2); color: var(--xlsx-color); }\n.doc-tag.pdf  { background: rgba(248,113,113,.2); color: var(--pdf-color); }\n.doc-card-title { font-size: .85rem; font-weight: 700; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }\n.doc-card-meta { font-size: .68rem; color: var(--text-dim); margin-top: 2px; }\n\n.doc-card-foot {\n  display: flex; align-items: center; justify-content: space-between;\n  border-top: 1px solid rgba(255,255,255,.05); padding-top: 10px;\n}\n.doc-date { font-size: .65rem; color: var(--text-dim); }\n.doc-card-actions { display: flex; align-items: center; gap: 6px; }\n\n.doc-btn {\n  font-size: .7rem; font-weight: 700; padding: 6px 11px; border-radius: 6px;\n  display: inline-flex; align-items: center; gap: 4px; transition: .18s;\n}\n.doc-btn.primary { background: linear-gradient(135deg, var(--accent), var(--secondary)); color: #05070a; }\n.doc-btn.primary:hover { opacity: .9; }\n.doc-btn.secondary { background: var(--glass); border: 1px solid var(--glass-border); color: var(--text-muted); }\n.doc-btn.secondary:hover { color: var(--text); border-color: var(--accent); }\n.doc-btn.icon-only { border: none; background: transparent; padding: 6px; font-size: .85rem; }\n.doc-btn.icon-only.danger:hover { color: var(--danger); }\n\n/* ── Shared module cards ────────────────────────────────────────────────── */\n.module-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 22px; }\n.card {\n  background: var(--bg-panel); backdrop-filter: blur(16px);\n  border: 1px solid var(--glass-border); border-radius: var(--radius-lg);\n  padding: 24px;\n}\n.card-head { display: flex; align-items: flex-start; justify-content: space-between; margin-bottom: 18px; }\n.card-head h2 { font-size: 1rem; font-weight: 700; }\n.card-head .hint { font-size: .72rem; color: var(--text-dim); margin-top: 3px; }\n\n.add-row { display: flex; gap: 8px; margin-bottom: 14px; flex-wrap: wrap; }\n.add-row input[type=text],\n.add-row input[type=datetime-local] {\n  flex: 1; min-width: 120px; padding: 10px 13px;\n  border-radius: var(--radius-sm); border: 1px solid var(--glass-border);\n  background: var(--glass); color: var(--text); font-size: .83rem; outline: none;\n}\n.add-row input:focus { border-color: var(--accent); }\n.add-btn {\n  padding: 10px 18px; border-radius: var(--radius-sm); border: none;\n  background: linear-gradient(135deg, var(--accent), var(--secondary));\n  color: #05070a; font-weight: 700; font-size: .8rem;\n}\n.add-btn:hover { opacity: .9; }\n\n.list { display: flex; flex-direction: column; gap: 8px; max-height: 430px; overflow-y: auto; }\n.list-item {\n  display: flex; align-items: center; gap: 11px; padding: 11px 13px;\n  background: var(--glass); border: 1px solid var(--glass-border);\n  border-radius: var(--radius-sm); font-size: .84rem; transition: .2s;\n}\n.list-item:hover { border-color: rgba(255,255,255,.14); }\n.list-item.done .item-text { text-decoration: line-through; color: var(--text-dim); }\n.item-text { flex: 1; word-break: break-word; }\n.item-meta { font-size: .66rem; color: var(--text-dim); margin-top: 3px; }\n\n.checkbox {\n  width: 20px; height: 20px; border-radius: 6px; flex-shrink: 0;\n  border: 2px solid var(--text-dim); cursor: pointer;\n  display: flex; align-items: center; justify-content: center;\n  font-size: .7rem; font-weight: 700; transition: .2s; user-select: none;\n}\n.checkbox.checked { background: var(--success); border-color: var(--success); color: #05070a; }\n\n.icon-btn {\n  border: none; background: transparent; color: var(--text-dim);\n  width: 28px; height: 28px; border-radius: 8px; flex-shrink: 0;\n  display: flex; align-items: center; justify-content: center; font-size: .95rem;\n  transition: .18s;\n}\n.icon-btn:hover { background: rgba(255,255,255,.08); color: var(--text); }\n.icon-btn.danger:hover { background: rgba(248,113,113,.15); color: var(--danger); }\n\n.empty-state {\n  padding: 28px 12px; text-align: center;\n  color: var(--text-dim); font-size: .81rem; line-height: 1.6;\n}\n.empty-state em { color: var(--accent); }\n\n/* ── Analytics Dashboard ────────────────────────────────────────────────── */\n.stat-row { display: grid; grid-template-columns: repeat(4,1fr); gap: 18px; margin-bottom: 22px; }\n.stat-card {\n  background: var(--bg-panel); border: 1px solid var(--glass-border);\n  border-radius: var(--radius-md); padding: 20px; backdrop-filter: blur(16px);\n}\n.stat-card .num {\n  font-size: 1.95rem; font-weight: 800;\n  background: linear-gradient(135deg, var(--accent), var(--secondary));\n  background-clip: text; -webkit-background-clip: text; -webkit-text-fill-color: transparent;\n}\n.stat-card .lbl { font-size: .68rem; color: var(--text-muted); margin-top: 4px; text-transform: uppercase; letter-spacing: .8px; font-weight: 700; }\n\n.chart-grid { display: grid; grid-template-columns: 1.4fr 1fr; gap: 22px; margin-bottom: 22px; }\n.chart-box { height: 260px; position: relative; }\n\n.recent-table { width: 100%; border-collapse: collapse; font-size: .79rem; }\n.recent-table th {\n  text-align: left; color: var(--text-dim); font-weight: 700;\n  padding: 8px 10px; font-size: .66rem; text-transform: uppercase; letter-spacing: .7px;\n  border-bottom: 1px solid var(--glass-border);\n}\n.recent-table td {\n  padding: 10px 10px; border-bottom: 1px solid rgba(255,255,255,.04);\n  color: var(--text-muted); max-width: 220px;\n  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;\n}\n.tag {\n  display: inline-block; padding: 2px 9px; border-radius: 100px;\n  font-size: .64rem; font-weight: 700;\n  background: rgba(56,189,248,.12); color: var(--accent);\n}\n.tag.fail { background: rgba(248,113,113,.12); color: var(--danger); }\n\n/* ── Mic gate overlay ───────────────────────────────────────────────────── */\n#gate {\n  position: fixed; inset: 0; background: rgba(2,4,8,.93);\n  backdrop-filter: blur(8px); z-index: 300;\n  display: flex; align-items: center; justify-content: center;\n}\n.gate-card {\n  width: 400px; text-align: center;\n  background: var(--bg-panel); border: 1px solid var(--glass-border);\n  border-radius: var(--radius-lg); padding: 38px 30px;\n}\n.gate-card .micon { font-size: 2.8rem; margin-bottom: 14px; }\n.gate-card h3 { font-size: 1.25rem; margin-bottom: 8px; }\n.gate-card p  { font-size: .83rem; color: var(--text-muted); margin-bottom: 18px; line-height: 1.55; }\n.gate-warn {\n  background: rgba(251,191,36,.08); border: 1px solid rgba(251,191,36,.28);\n  border-radius: var(--radius-sm); padding: 12px 14px;\n  font-size: .74rem; color: var(--warning); text-align: left; margin-bottom: 18px;\n  line-height: 1.5;\n}\n.start-btn {\n  padding: 13px 30px; border-radius: 100px; border: none;\n  background: linear-gradient(135deg, var(--accent), var(--secondary));\n  color: #05070a; font-weight: 700; font-size: .9rem;\n  transition: .2s;\n}\n.start-btn:hover { transform: scale(1.03); opacity: .95; }\n\n/* ── Scrollbars ─────────────────────────────────────────────────────────── */\n::-webkit-scrollbar { width: 5px; }\n::-webkit-scrollbar-thumb { background: rgba(255,255,255,.14); border-radius: 10px; }\n::-webkit-scrollbar-thumb:hover { background: rgba(255,255,255,.25); }\n\n/* ── Responsive ─────────────────────────────────────────────────────────── */\n@media (max-width: 960px) {\n  .assistant-grid  { grid-template-columns: 1fr; }\n  .doc-wizard-grid { grid-template-columns: 1fr; }\n  .module-grid     { grid-template-columns: 1fr; }\n  .stat-row        { grid-template-columns: repeat(2,1fr); }\n  .chart-grid      { grid-template-columns: 1fr; }\n}\n@media (max-width: 720px) {\n  .shell { flex-direction: column; }\n  .sidebar { width: 100%; height: auto; flex-direction: row; flex-wrap: wrap; position: relative; }\n  .nav-group { flex-direction: row; flex-wrap: wrap; }\n  .main { padding: 16px; }\n  .stat-row { grid-template-columns: 1fr 1fr; }\n}\n\n\n/* Pause & Stop Button Styling */\n.sound-pill-btn.active-pause {\n  background: rgba(251, 191, 36, 0.15);\n  border-color: var(--warning);\n  color: var(--warning);\n  box-shadow: 0 0 12px rgba(251, 191, 36, 0.25);\n}\n.sound-pill-btn.danger-pill {\n  background: rgba(248, 113, 113, 0.15);\n  border-color: rgba(248, 113, 113, 0.4);\n  color: var(--danger);\n  animation: pulse-danger 1.5s infinite;\n}\n@keyframes pulse-danger {\n  0% { box-shadow: 0 0 0 0 rgba(248, 113, 113, 0.4); }\n  70% { box-shadow: 0 0 0 6px rgba(248, 113, 113, 0); }\n  100% { box-shadow: 0 0 0 0 rgba(248, 113, 113, 0); }\n}\n\n.sdot.paused {\n  background: var(--warning);\n  box-shadow: 0 0 14px var(--warning);\n}\n\n.s-paused .orb {\n  background: radial-gradient(circle at 35% 30%, #fbbf24, #d97706 60%, var(--bg));\n  box-shadow: 0 0 35px rgba(251,191,36,.35), inset 0 0 15px rgba(255,255,255,.1);\n  filter: grayscale(0.2);\n}\n.s-paused .orb-rings {\n  animation-play-state: paused;\n  opacity: 0.4;\n}\n\n</style>\n<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>\n</head>\n<body>\n<div class="mesh-bg"></div>\n\n<!-- Mic permission gate -->\n<div id="gate">\n  <div class="gate-card">\n    <div class="micon">🎙️</div>\n    <h3>Start VAANI 2.0</h3>\n    <p>VAANI is an autonomous voice assistant for computer science &amp; engineering. Speaks 17 languages, controls your desktop, and builds <strong>PowerPoint presentations, Excel spreadsheets &amp; PDF reports</strong> directly by voice.</p>\n    <div class="gate-warn" id="gateWarn">⚠️ <strong>Microphone setup:</strong> Click Start and select <strong>Allow</strong> for speech recognition.</div>\n    <button class="start-btn" id="allowBtn">🎙️ Start VAANI</button>\n  </div>\n</div>\n\n<div class="shell">\n  <!-- Sidebar -->\n  <aside class="sidebar">\n    <div class="brand">\n      <div class="brand-mark"></div>\n      <div class="brand-text">\n        <div class="logo">VAANI</div>\n        <div class="logo-sub">2.0 · CSE Major Project</div>\n      </div>\n    </div>\n\n    <nav class="nav-group">\n      <div class="nav-label">Workspace</div>\n      <button class="nav-btn active" data-view="assistant" data-title="Assistant" data-sub="Continuous voice &amp; text command center">\n        <span class="icon">🎙️</span> Assistant\n      </button>\n      <button class="nav-btn" data-view="docs" data-title="Document Studio" data-sub="Autonomous PPT, Excel &amp; PDF generation">\n        <span class="icon">📁</span> Doc Studio\n      </button>\n      <button class="nav-btn" data-view="code" data-title="Code &amp; Algorithm Studio" data-sub="CSE Algorithm synthesis &amp; live execution sandbox">\n        <span class="icon">💻</span> Code Studio\n      </button>\n      <button class="nav-btn" data-view="notes" data-title="Notes &amp; Tasks" data-sub="Voice-managed notes, tasks &amp; PDF export">\n        <span class="icon">🗒️</span> Notes &amp; Tasks\n      </button>\n      <button class="nav-btn" data-view="reminders" data-title="Reminders" data-sub="Time-based voice reminders with notifications">\n        <span class="icon">⏰</span> Reminders\n      </button>\n      <button class="nav-btn" data-view="dashboard" data-title="Analytics Dashboard" data-sub="Usage stats from your real command history">\n        <span class="icon">📊</span> Dashboard\n      </button>\n    </nav>\n\n    <div class="sidebar-footer">\n      <div class="lang-select-wrap">\n        <label>Voice Language</label>\n        <select id="langSelect"></select>\n      </div>\n      <div class="free-pill">⚡ Offline Brain · 100% Free</div>\n    </div>\n  </aside>\n\n  <!-- Main -->\n  <main class="main">\n    <div class="topbar">\n      <div>\n        <div class="page-title" id="pageTitle">Assistant</div>\n        <div class="page-sub" id="pageSub">Voice &amp; text command center</div>\n      </div>\n\n      <div class="topbar-right">\n        <!-- Live Hardware Telemetry HUD -->\n        <div class="hud-bar">\n          <button class="sound-pill-btn" id="pauseToggleBtn" title="Pause or Resume microphone (Spacebar)">⏸️ Pause Mic</button>\n          <button class="sound-pill-btn danger-pill" id="stopSpeakBtn" title="Stop speaking instantly" style="display:none;">⏹️ Stop Voice</button>\n          <button class="sound-pill-btn" id="micSyncBtn" title="Re-sync microphone session">🔄 Mic Sync</button>\n          <span class="hud-metric" id="hudCpu">CPU --%</span>\n          <span class="hud-metric" id="hudRam">RAM --%</span>\n          <button class="sound-pill-btn" id="soundToggle">🔊 Sound: ON</button>\n        </div>\n\n        <div class="status-pill" id="statusPill">\n          <span class="sdot idle" id="sdot"></span>\n          <span id="statusLabel">Idle</span>\n        </div>\n      </div>\n    </div>\n\n    <!-- ── 1. Assistant view ── -->\n    <section class="view active" id="view-assistant">\n      <div class="assistant-grid">\n        <div class="hero">\n          <div class="orb-wrapper s-idle" id="orbWrapper">\n            <div class="orb-rings"></div>\n            <div class="orb-pulse"></div>\n            <div class="orb"><span class="orb-icon">🎙️</span></div>\n          </div>\n          <div class="live-txt" id="liveTxt">Say "Hi Vaani" or speak a command directly</div>\n\n          <div class="quick-commands">\n            <button class="qc-btn special" data-cmd="create a ppt on Artificial Intelligence with 4 slides">📙 PPT: AI System</button>\n            <button class="qc-btn special" data-cmd="create an excel sheet for monthly project budget">📗 Excel: Project Budget</button>\n            <button class="qc-btn special" data-cmd="create a pdf report on Cloud Computing">📕 PDF: Cloud Report</button>\n            <button class="qc-btn" data-cmd="what is virtual memory">❓ Virtual Memory</button>\n            <button class="qc-btn" data-cmd="explain acid properties in dbms">❓ ACID Properties</button>\n            <button class="qc-btn" data-cmd="write python code for binary search">💻 Binary Search Code</button>\n            <button class="qc-btn" data-cmd="write python code for quicksort">💻 QuickSort Code</button>\n            <button class="qc-btn" data-cmd="system status">⚡ System Diagnostics</button>\n            <button class="qc-btn" data-cmd="what time is it">🕐 Time &amp; Date</button>\n            <button class="qc-btn" data-cmd="weather today">🌦 Weather</button>\n            <button class="qc-btn" data-cmd="what is 256 divided by 8">🧮 Calculate</button>\n            <button class="qc-btn" data-cmd="add a note finish final project report">📝 Add Note</button>\n          </div>\n\n          <div class="input-row">\n            <input class="ti" id="ti" type="text" placeholder="Type or say: \'create a ppt on Machine Learning\', \'what is deadlock\', \'code for quicksort\'…"/>\n            <button class="send-btn" id="sendBtn">Send ↑</button>\n          </div>\n        </div>\n\n        <div class="panel">\n          <div class="panel-title">Command Stream</div>\n          <div class="conv" id="conv">\n            <div class="bub v">Greetings! Say <strong>"Hi Vaani"</strong> or speak any command. You can ask me to build <strong>PowerPoint Presentations, Excel Spreadsheets, PDF reports</strong>, synthesize CSE code, check system diagnostics, or answer 50+ viva questions.</div>\n          </div>\n          <button class="clear-link" id="clearLog">Clear conversation</button>\n        </div>\n      </div>\n    </section>\n\n    <!-- ── 2. Document Studio view ── -->\n    <section class="view" id="view-docs">\n      <div class="doc-wizard-grid">\n        <!-- PPT Wizard Card -->\n        <div class="wizard-card pptx">\n          <div class="wz-head">\n            <span class="wz-icon">📙</span>\n            <div>\n              <h3>PowerPoint (.pptx)</h3>\n              <p>Autonomous 16:9 widescreen presentation generator</p>\n            </div>\n          </div>\n          <div class="wz-inputs">\n            <input type="text" id="pptTopicInput" placeholder="Topic e.g. \'Cybersecurity Architecture\'"/>\n            <select id="pptSlidesInput">\n              <option value="3">3 Slides (Quick Overview)</option>\n              <option value="4" selected>4 Slides (Standard Presentation)</option>\n              <option value="5">5 Slides (Comprehensive)</option>\n              <option value="6">6 Slides (Deep Dive)</option>\n            </select>\n          </div>\n          <button class="wz-btn pptx" id="pptGenBtn">⚡ Create Presentation</button>\n        </div>\n\n        <!-- Excel Wizard Card -->\n        <div class="wizard-card xlsx">\n          <div class="wz-head">\n            <span class="wz-icon">📗</span>\n            <div>\n              <h3>Excel Spreadsheet (.xlsx)</h3>\n              <p>Workbooks with formulas, borders &amp; styling</p>\n            </div>\n          </div>\n          <div class="wz-inputs">\n            <input type="text" id="xlsxTopicInput" placeholder="Topic e.g. \'Student Examination Grades\'"/>\n            <input type="text" id="xlsxHeadersInput" placeholder="Columns (optional): Name, OS, DBMS, Total"/>\n          </div>\n          <button class="wz-btn xlsx" id="xlsxGenBtn">⚡ Create Spreadsheet</button>\n        </div>\n\n        <!-- PDF Wizard Card -->\n        <div class="wizard-card pdf">\n          <div class="wz-head">\n            <span class="wz-icon">📕</span>\n            <div>\n              <h3>Technical Report (.pdf)</h3>\n              <p>Publication-ready multi-page report with tables</p>\n            </div>\n          </div>\n          <div class="wz-inputs">\n            <input type="text" id="pdfTopicInput" placeholder="Topic e.g. \'Internet of Things Architecture\'"/>\n          </div>\n          <button class="wz-btn pdf" id="pdfGenBtn">⚡ Create PDF Report</button>\n        </div>\n      </div>\n\n      <!-- Generated Documents Gallery -->\n      <div class="card" style="margin-top:24px;">\n        <div class="card-head">\n          <div>\n            <h2>📁 Generated Documents Archive</h2>\n            <div class="hint">Instant browser previews &amp; 1-click download files</div>\n          </div>\n          <div class="doc-filter-bar">\n            <button class="doc-filter-btn active" data-filter="all">All</button>\n            <button class="doc-filter-btn" data-filter="pptx">📙 Presentations</button>\n            <button class="doc-filter-btn" data-filter="xlsx">📗 Spreadsheets</button>\n            <button class="doc-filter-btn" data-filter="pdf">📕 PDF Reports</button>\n            <span class="doc-count-badge" id="docCountBadge">0 Files</span>\n          </div>\n        </div>\n\n        <div class="doc-gallery-grid" id="docGalleryList"></div>\n      </div>\n    </section>\n\n    <!-- ── 3. CSE Code Studio view ── -->\n    <section class="view" id="view-code">\n      <div class="code-studio-layout">\n        <div class="card">\n          <div class="card-head">\n            <div>\n              <h2>💻 Algorithm &amp; Code Synthesizer</h2>\n              <div class="hint">Generate, explain, and execute CSE algorithms in real-time</div>\n            </div>\n          </div>\n\n          <div class="code-controls-row">\n            <div class="control-group">\n              <label>Preset Algorithms</label>\n              <select id="algoPresetSelect"></select>\n            </div>\n            <div class="control-group">\n              <label>Target Language</label>\n              <select id="codeLangSelect">\n                <option value="python" selected>Python 3</option>\n                <option value="javascript">JavaScript (ES6)</option>\n                <option value="cpp">C++ (STL)</option>\n                <option value="java">Java 17</option>\n              </select>\n            </div>\n            <div class="control-group flex-fill">\n              <label>Custom Topic / Function Prompt</label>\n              <input type="text" id="codePromptInput" placeholder="e.g. \'binary search\', \'fibonacci dp\', \'reverse linked list\'"/>\n            </div>\n            <button class="add-btn" id="codeGenBtn" style="align-self:flex-end;">⚡ Synthesize</button>\n          </div>\n\n          <!-- Code Display Box -->\n          <div class="code-editor-card">\n            <div class="cec-head">\n              <span class="cec-title" id="codeDisplayTitle">Binary Search (Python)</span>\n              <div class="cec-actions">\n                <span class="badge-pill" id="codeComplexityBadge">Time: O(log N) | Space: O(1)</span>\n                <button class="run-code-btn" id="codeRunBtn">▶ Run Code</button>\n              </div>\n            </div>\n            <pre class="code-snippet-pre"><code id="codeSnippetArea"># Code will appear here...</code></pre>\n            <div class="code-expl-footer" id="codeExplText">Algorithm explanation will appear here.</div>\n          </div>\n\n          <!-- Terminal Output Widget -->\n          <div class="terminal-widget">\n            <div class="term-head">\n              <div class="term-dots"><span class="td-r"></span><span class="td-y"></span><span class="td-g"></span></div>\n              <span class="term-title">Execution Terminal Sandbox (Python 3.x)</span>\n            </div>\n            <div class="term-output" id="codeTerminalOutput">\n              <span class="term-dim">Click "▶ Run Code" above to execute this script in real time.</span>\n            </div>\n          </div>\n        </div>\n      </div>\n    </section>\n\n    <!-- ── 4. Notes & Tasks view ── -->\n    <section class="view" id="view-notes">\n      <div class="module-grid">\n        <div class="card">\n          <div class="card-head">\n            <div><h2>🗒️ Notes</h2><div class="hint">Say "add a note ..." or type below</div></div>\n            <button class="export-notes-btn" id="exportNotesBtn">📄 Export PDF</button>\n          </div>\n          <div class="add-row">\n            <input type="text" id="noteInput" placeholder="Write a quick note…"/>\n            <button class="add-btn" id="noteAddBtn">Add</button>\n          </div>\n          <div class="list" id="notesList"></div>\n        </div>\n\n        <div class="card">\n          <div class="card-head">\n            <div><h2>✅ Tasks / To-do</h2><div class="hint">Say "add task ..." or "complete task 1"</div></div>\n          </div>\n          <div class="add-row">\n            <input type="text" id="todoInput" placeholder="Add a task…"/>\n            <button class="add-btn" id="todoAddBtn">Add</button>\n          </div>\n          <div class="list" id="todosList"></div>\n        </div>\n      </div>\n    </section>\n\n    <!-- ── 5. Reminders view ── -->\n    <section class="view" id="view-reminders">\n      <div class="card" style="max-width:680px;">\n        <div class="card-head">\n          <div><h2>⏰ Reminders</h2><div class="hint">Say "remind me to ... at 6 pm", or set one manually</div></div>\n        </div>\n        <div class="add-row">\n          <input type="text" id="remInput" placeholder="What should I remind you about?"/>\n          <input type="datetime-local" id="remTime"/>\n          <button class="add-btn" id="remAddBtn">Set</button>\n        </div>\n        <div class="list" id="remList"></div>\n      </div>\n    </section>\n\n    <!-- ── 6. Dashboard view ── -->\n    <section class="view" id="view-dashboard">\n      <div class="stat-row">\n        <div class="stat-card"><div class="num" id="statTotal">0</div><div class="lbl">Total Commands</div></div>\n        <div class="stat-card"><div class="num" id="statSuccess">0%</div><div class="lbl">Success Rate</div></div>\n        <div class="stat-card"><div class="num" id="statLatency">0 ms</div><div class="lbl">Avg Response Time</div></div>\n        <div class="stat-card"><div class="num" id="statLangs">0</div><div class="lbl">Languages Used</div></div>\n      </div>\n\n      <div class="chart-grid">\n        <div class="card">\n          <div class="card-head"><h2>Activity — Last 7 Days</h2></div>\n          <div class="chart-box"><canvas id="activityChart"></canvas></div>\n        </div>\n        <div class="card">\n          <div class="card-head"><h2>Top Command Types</h2></div>\n          <div class="chart-box"><canvas id="intentChart"></canvas></div>\n        </div>\n      </div>\n\n      <div class="card">\n        <div class="card-head"><h2>Recent Commands</h2></div>\n        <table class="recent-table">\n          <thead><tr><th>Command</th><th>Intent</th><th>Language</th><th>Status</th><th>Latency</th></tr></thead>\n          <tbody id="recentBody"></tbody>\n        </table>\n      </div>\n    </section>\n  </main>\n</div>\n\n\n\n\n\n\n\n\n\n<script>\n// ── 1. api.js ──\n/**\n * api.js  —  VAANI 2.0  |  Backend REST API Client\n * ==================================================\n * Async fetch() wrappers around every backend endpoint.\n * All functions return parsed JSON or null on network error.\n */\nconst API = (() => {\n  async function req(method, path, body) {\n    const opts = { method, headers: {} };\n    if (body !== undefined) {\n      opts.headers["Content-Type"] = "application/json";\n      opts.body = JSON.stringify(body);\n    }\n    try {\n      const res = await fetch(path, opts);\n      return await res.json();\n    } catch (e) {\n      console.warn("[API]", method, path, e.message);\n      return null;\n    }\n  }\n\n  return {\n    // Health & System\n    health:         ()                     => req("GET",  "/api/health"),\n    systemStats:    ()                     => req("GET",  "/api/system/stats"),\n    analytics:      ()                     => req("GET",  "/api/analytics"),\n    logCommand:     (payload)              => req("POST", "/api/log", payload),\n\n    // Autonomous Document Studio (PPTX, XLSX, PDF)\n    generatePPT:    (payload)              => req("POST", "/api/generate/ppt", payload),\n    generateExcel:  (payload)              => req("POST", "/api/generate/excel", payload),\n    generatePDF:    (payload)              => req("POST", "/api/generate/pdf", payload),\n    listDocuments:  ()                     => req("GET",  "/api/documents"),\n    deleteDocument: (id)                   => req("DELETE",`/api/documents/${id}`),\n    exportNotes:    ()                     => req("POST", "/api/notes/export"),\n\n    // CSE Code & Algorithm Studio\n    generateCode:   (prompt, language)     => req("POST", "/api/code/generate", { prompt, language }),\n    runCode:        (code)                 => req("POST", "/api/code/run", { code }),\n\n    // Notes CRUD\n    listNotes:      ()                     => req("GET",  "/api/notes"),\n    addNote:        (content)              => req("POST", "/api/notes", { content }),\n    toggleNote:     (id, completed)        => req("PUT",  `/api/notes/${id}`, { completed }),\n    deleteNote:     (id)                   => req("DELETE",`/api/notes/${id}`),\n\n    // Todos CRUD\n    listTodos:      ()                     => req("GET",  "/api/todos"),\n    addTodo:        (content)              => req("POST", "/api/todos", { content }),\n    toggleTodo:     (id, completed)        => req("PUT",  `/api/todos/${id}`, { completed }),\n    deleteTodo:     (id)                   => req("DELETE",`/api/todos/${id}`),\n\n    // Reminders CRUD\n    listReminders:  ()                     => req("GET",  "/api/reminders"),\n    addReminder:    (c, remind_at)         => req("POST", "/api/reminders", { content: c, remind_at }),\n    deleteReminder: (id)                   => req("DELETE",`/api/reminders/${id}`),\n    dueReminders:   ()                     => req("GET",  "/api/reminders/due"),\n\n    // External API proxies & AI Q&A\n    translate:      (text, target)         => req("GET",  `/api/translate?text=${encodeURIComponent(text)}&target=${encodeURIComponent(target)}`),\n    wiki:           (query)                => req("GET",  `/api/wiki?query=${encodeURIComponent(query)}`),\n    ask:            (query)                => req("GET",  `/api/ask?query=${encodeURIComponent(query)}`),\n  };\n})();\n\n\n// ── 2. voice.js ──\n/**\n * voice.js  —  VAANI 2.0  |  Continuous Persistent Voice Engine with Full Pause/Resume\n * ===================================================================================\n * Complete Anti-Repetition Architecture:\n *   1. Per-Utterance Indexing (e.resultIndex): Fixes Chrome cumulative buffer multiplication bug.\n *   2. Session Auto-Reset: Clears e.results buffer whenever a command executes.\n *   3. Pause & Resume Controls: Full user control to pause/mute voice assistant on demand.\n *   4. Instant Stop-Speaking: Cancels speech synthesis immediately on button click or command.\n *   5. Hardware Anti-Echo Cooldown: Ignores audio during speech + 900ms acoustic tail.\n *   6. Web Audio API Acoustic Feedback: Synthetic chime frequencies for all states.\n */\nconst Voice = (() => {\n\n  const LANGS = {\n    "en-IN": "English (India)",\n    "en-US": "English (US)",\n    "hi-IN": "Hindi",\n    "gu-IN": "Gujarati",\n    "mr-IN": "Marathi",\n    "ta-IN": "Tamil",\n    "te-IN": "Telugu",\n    "bn-IN": "Bengali",\n    "kn-IN": "Kannada",\n    "es-ES": "Spanish",\n    "fr-FR": "French",\n    "de-DE": "German",\n    "ja-JP": "Japanese",\n    "zh-CN": "Chinese (Mandarin)",\n    "ar-SA": "Arabic",\n    "ru-RU": "Russian",\n    "pt-PT": "Portuguese",\n  };\n\n  const LANG_TO_SHORT = {\n    english:"en", hindi:"hi", gujarati:"gu", marathi:"mr", tamil:"ta",\n    telugu:"te", bengali:"bn", kannada:"kn", spanish:"es", french:"fr",\n    german:"de", japanese:"ja", chinese:"zh-CN", arabic:"ar",\n    russian:"ru", portuguese:"pt",\n  };\n\n  let currentLang         = "en-IN";\n  let recognizer          = null;\n  let isListening         = false;\n  let isPaused            = false;\n  let isSpeakingTTS       = false;\n  let ttsCooldownUntil    = 0;\n  let restartTimer        = null;\n  let onResultCb          = null;\n  let onStateCb           = null;\n  let soundEnabled        = true;\n\n  // Track assistant\'s spoken history to prevent self-trigger echo\n  const recentSpokenPhrases = [];\n\n  function recordAssistantSpeech(text) {\n    if (!text) return;\n    const clean = text.toLowerCase().replace(/[^a-z0-9 ]/g, " ").trim();\n    if (clean.length > 3) {\n      recentSpokenPhrases.push({ text: clean, time: Date.now() });\n      if (recentSpokenPhrases.length > 8) recentSpokenPhrases.shift();\n    }\n  }\n\n  function isSelfEcho(transcript) {\n    if (!transcript) return false;\n    const tClean = transcript.toLowerCase().replace(/[^a-z0-9 ]/g, " ").trim();\n    if (tClean.length < 3) return false;\n    const now = Date.now();\n    for (const item of recentSpokenPhrases) {\n      if ((now - item.time) < 12000) {\n        if (item.text.includes(tClean) || (tClean.length > 10 && item.text.includes(tClean.slice(0, 15)))) {\n          return true;\n        }\n      }\n    }\n    return false;\n  }\n\n  // ── Web Audio API Sound Synthesizer ────────────────────────────────────────\n  let audioCtx = null;\n\n  function _getAudioCtx() {\n    if (!audioCtx) {\n      const AudioContext = window.AudioContext || window.webkitAudioContext;\n      if (AudioContext) audioCtx = new AudioContext();\n    }\n    if (audioCtx && audioCtx.state === "suspended") {\n      audioCtx.resume();\n    }\n    return audioCtx;\n  }\n\n  function playChime(type = "wake") {\n    if (!soundEnabled) return;\n    try {\n      const ctx = _getAudioCtx();\n      if (!ctx) return;\n\n      const now = ctx.currentTime;\n      const osc = ctx.createOscillator();\n      const gain = ctx.createGain();\n      osc.connect(gain);\n      gain.connect(ctx.destination);\n\n      if (type === "wake") {\n        osc.type = "sine";\n        osc.frequency.setValueAtTime(587.33, now);\n        osc.frequency.exponentialRampToValueAtTime(880, now + 0.12);\n        gain.gain.setValueAtTime(0.08, now);\n        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.25);\n        osc.start(now);\n        osc.stop(now + 0.25);\n      } else if (type === "listen") {\n        osc.type = "sine";\n        osc.frequency.setValueAtTime(1174.66, now);\n        gain.gain.setValueAtTime(0.06, now);\n        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.15);\n        osc.start(now);\n        osc.stop(now + 0.15);\n      } else if (type === "pause") {\n        osc.type = "sawtooth";\n        osc.frequency.setValueAtTime(440, now);\n        osc.frequency.exponentialRampToValueAtTime(330, now + 0.18);\n        gain.gain.setValueAtTime(0.06, now);\n        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.2);\n        osc.start(now);\n        osc.stop(now + 0.2);\n      } else if (type === "resume") {\n        osc.type = "sine";\n        osc.frequency.setValueAtTime(330, now);\n        osc.frequency.exponentialRampToValueAtTime(587.33, now + 0.18);\n        gain.gain.setValueAtTime(0.07, now);\n        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.22);\n        osc.start(now);\n        osc.stop(now + 0.22);\n      } else if (type === "done") {\n        osc.type = "triangle";\n        osc.frequency.setValueAtTime(523.25, now);\n        osc.frequency.setValueAtTime(659.25, now + 0.08);\n        osc.frequency.setValueAtTime(783.99, now + 0.16);\n        gain.gain.setValueAtTime(0.07, now);\n        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.35);\n        osc.start(now);\n        osc.stop(now + 0.35);\n      } else if (type === "error") {\n        osc.type = "sawtooth";\n        osc.frequency.setValueAtTime(260, now);\n        osc.frequency.linearRampToValueAtTime(180, now + 0.2);\n        gain.gain.setValueAtTime(0.05, now);\n        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.22);\n        osc.start(now);\n        osc.stop(now + 0.22);\n      }\n    } catch (_) {}\n  }\n\n  // ── Text-to-Speech (TTS) with Active Utterance Keeper ───────────────────────\n  let ttsWatchdog = null;\n  window._activeTTSUtterances = [];\n\n  function stopSpeaking() {\n    try {\n      window.speechSynthesis.cancel();\n    } catch (_) {}\n    clearTimeout(ttsWatchdog);\n    isSpeakingTTS = false;\n    ttsCooldownUntil = Date.now() + 300;\n  }\n\n  function speak(text, { lang, onstart, onend } = {}) {\n    if (!window.speechSynthesis || !text) {\n      if (onend) onend();\n      return;\n    }\n\n    try {\n      window.speechSynthesis.cancel();\n    } catch (_) {}\n\n    clearTimeout(ttsWatchdog);\n\n    const cleanText = text.replace(/<[^>]*>/g, "").replace(/[*_#`]/g, "").trim();\n    if (!cleanText) {\n      if (onend) onend();\n      return;\n    }\n\n    isSpeakingTTS = true;\n    ttsCooldownUntil = Date.now() + 60000;\n    recordAssistantSpeech(cleanText);\n\n    const u = new SpeechSynthesisUtterance(cleanText);\n    u.lang = lang || currentLang;\n    u.rate = 1.02;\n    u.pitch = 1.0;\n\n    window._activeTTSUtterances.push(u);\n    if (window._activeTTSUtterances.length > 5) window._activeTTSUtterances.shift();\n\n    const voices = window.speechSynthesis.getVoices();\n    const voice = voices.find(v => v.lang === u.lang)\n               || voices.find(v => v.lang.startsWith(u.lang.split("-")[0]))\n               || voices.find(v => v.name.includes("Google") || v.name.includes("Natural"));\n    if (voice) u.voice = voice;\n\n    let ended = false;\n    const safeEnd = () => {\n      if (ended) return;\n      ended = true;\n      clearTimeout(ttsWatchdog);\n      isSpeakingTTS = false;\n      ttsCooldownUntil = Date.now() + 900;\n      if (onend) onend();\n    };\n\n    u.onstart = () => {\n      isSpeakingTTS = true;\n      if (onstart) onstart();\n    };\n\n    u.onend   = safeEnd;\n    u.onerror = safeEnd;\n\n    const wordCount = cleanText.split(/\\s+/).length;\n    const estDuration = Math.max(3000, (wordCount / 2.2) * 1000 + 1200);\n    ttsWatchdog = setTimeout(safeEnd, estDuration);\n\n    try {\n      window.speechSynthesis.speak(u);\n      if (window.speechSynthesis.paused) window.speechSynthesis.resume();\n    } catch (e) {\n      safeEnd();\n    }\n  }\n\n  // ── Persistent Speech-to-Text (STT) Engine with Clean Result Index ────────\n  function supported() {\n    return !!(window.SpeechRecognition || window.webkitSpeechRecognition);\n  }\n\n  function _initRecognizer() {\n    if (!supported()) return;\n    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;\n\n    if (recognizer) {\n      try {\n        recognizer.onresult = null;\n        recognizer.onerror = null;\n        recognizer.onend = null;\n        recognizer.abort();\n      } catch (_) {}\n    }\n\n    recognizer = new SR();\n    recognizer.continuous = true;\n    recognizer.interimResults = true;\n    recognizer.maxAlternatives = 1;\n    recognizer.lang = currentLang;\n\n    recognizer.onstart = () => {\n      if (onStateCb) onStateCb(isPaused ? "paused" : "started");\n    };\n\n    recognizer.onresult = (e) => {\n      if (isPaused || isSpeakingTTS || Date.now() < ttsCooldownUntil) return;\n\n      // Extract current speech starting from resultIndex to prevent buffer multiplying\n      let finalStr = "";\n      let interimStr = "";\n\n      const startIdx = e.resultIndex !== undefined ? e.resultIndex : 0;\n      for (let i = startIdx; i < e.results.length; i++) {\n        const item = e.results[i];\n        if (item && item[0]) {\n          if (item.isFinal) {\n            finalStr += item[0].transcript + " ";\n          } else {\n            interimStr += item[0].transcript;\n          }\n        }\n      }\n\n      finalStr = finalStr.trim();\n      interimStr = interimStr.trim();\n\n      if (isSelfEcho(finalStr) || isSelfEcho(interimStr)) {\n        return;\n      }\n\n      if (onResultCb && (finalStr || interimStr)) {\n        onResultCb({\n          finalText: finalStr,\n          interim: interimStr,\n          rawEvent: e\n        });\n      }\n    };\n\n    recognizer.onerror = (e) => {\n      if (e.error !== "no-speech" && onStateCb) {\n        onStateCb("error", e.error);\n      }\n    };\n\n    recognizer.onend = () => {\n      if (onStateCb) onStateCb(isPaused ? "paused" : "ended");\n      if (isListening && !isPaused) {\n        clearTimeout(restartTimer);\n        restartTimer = setTimeout(() => {\n          if (isListening && !isPaused) _safeStart();\n        }, 180);\n      }\n    };\n  }\n\n  function _safeStart() {\n    if (isPaused) return;\n    if (!recognizer) _initRecognizer();\n    if (!recognizer) return;\n    try {\n      recognizer.lang = currentLang;\n      recognizer.start();\n    } catch (err) {\n      if (err.name !== "InvalidStateError") {\n        clearTimeout(restartTimer);\n        restartTimer = setTimeout(() => {\n          if (!isPaused) _safeStart();\n        }, 300);\n      }\n    }\n  }\n\n  function start() {\n    isListening = true;\n    isPaused = false;\n    _initRecognizer();\n    _safeStart();\n  }\n\n  function stop() {\n    isListening = false;\n    clearTimeout(restartTimer);\n    if (recognizer) {\n      try { recognizer.stop(); } catch (_) {}\n    }\n    stopSpeaking();\n  }\n\n  function pause() {\n    isPaused = true;\n    clearTimeout(restartTimer);\n    if (recognizer) {\n      try { recognizer.stop(); } catch (_) {}\n    }\n    stopSpeaking();\n    playChime("pause");\n    if (onStateCb) onStateCb("paused");\n  }\n\n  function resume() {\n    isPaused = false;\n    isListening = true;\n    playChime("resume");\n    if (onStateCb) onStateCb("resumed");\n    _initRecognizer();\n    setTimeout(_safeStart, 80);\n  }\n\n  function togglePause() {\n    if (isPaused) {\n      resume();\n      return false; // now unpaused\n    } else {\n      pause();\n      return true; // now paused\n    }\n  }\n\n  function resetSession() {\n    // Reset recognizer so e.results buffer is cleared fresh\n    if (!isPaused && isListening) {\n      clearTimeout(restartTimer);\n      if (recognizer) {\n        try { recognizer.abort(); } catch (_) {}\n      }\n      setTimeout(() => {\n        if (!isPaused && isListening) _safeStart();\n      }, 100);\n    }\n  }\n\n  function reconnect() {\n    isListening = true;\n    isPaused = false;\n    clearTimeout(restartTimer);\n    _initRecognizer();\n    setTimeout(_safeStart, 80);\n  }\n\n  function setLanguage(code) {\n    currentLang = code;\n    if (isListening && !isPaused) {\n      reconnect();\n    }\n  }\n\n  function setLanguageByName(name) {\n    const n = name.toLowerCase().trim();\n    const code = Object.entries(LANGS).find(([, v]) => v.toLowerCase().includes(n))?.[0]\n              || Object.entries(LANG_TO_SHORT).find(([k]) => k.startsWith(n))?.[0];\n    if (!code) return false;\n    const bcp = Object.keys(LANGS).find(k => k.startsWith((LANG_TO_SHORT[n] || n) + "-")) || code;\n    setLanguage(bcp);\n    return bcp;\n  }\n\n  function shortCode(bcp47) {\n    return (LANG_TO_SHORT[bcp47.split("-")[0].toLowerCase()] || bcp47.split("-")[0]).toLowerCase();\n  }\n\n  function onResult(cb) { onResultCb = cb; }\n  function onState(cb)  { onStateCb  = cb; }\n\n  return {\n    LANGS, supported, speak, stopSpeaking, start, stop, pause, resume, togglePause, resetSession, reconnect, playChime,\n    setLanguage, setLanguageByName, shortCode,\n    getLanguage: () => currentLang,\n    languages:   () => LANGS,\n    setSound:    (val) => { soundEnabled = !!val; },\n    isSound:     () => soundEnabled,\n    isRunning:   () => isListening,\n    isPaused:    () => isPaused,\n    isSpeaking:  () => isSpeakingTTS || Date.now() < ttsCooldownUntil,\n    onResult, onState,\n  };\n})();\n\n\n// ── 3. commands.js ──\n/**\n * commands.js  —  VAANI 2.0  |  Priority-Ordered Fuzzy NLP Command Engine\n * =======================================================================\n * Routes voice commands across:\n *   0. Voice Control & Assistant State (Pause, Resume, Stop Speaking, Silence)\n *   1. Notes & Tasks (Add, List, Complete, Export to PDF)\n *   2. CSE Code Sandbox & Synthesizer (Python, C++, Java, JS)\n *   3. Autonomous Document Studio (PowerPoint .pptx, Excel .xlsx with formulas, PDF reports)\n *   4. System Hardware Telemetry HUD (CPU, RAM, Disk, Uptime)\n *   5. 50+ Offline CSE Viva Knowledge Base & Wikipedia Lookups\n */\nconst SITES = {\n  youtube:   "https://youtube.com",\n  google:    "https://google.com",\n  gmail:     "https://mail.google.com",\n  github:    "https://github.com",\n  wikipedia: "https://wikipedia.org",\n  amazon:    "https://amazon.in",\n  linkedin:  "https://linkedin.com",\n  chatgpt:   "https://chat.openai.com",\n};\n\nconst JOKES = [\n  "Why do programmers prefer dark mode? Because light attracts bugs!",\n  "Why did the developer go broke? Because they used up all their cache!",\n  "There are 10 types of people: those who understand binary, and those who do not.",\n  "A SQL query walks into a bar, walks up to two tables and asks: can I join you?",\n];\n\nasync function handleCommand(raw, ctx) {\n  const t0 = performance.now();\n  if (!raw || !raw.trim()) return;\n  raw = raw.trim();\n  const q = raw.toLowerCase();\n  ctx.addUserBubble(raw);\n\n  const finish = (intentType, speech, html, success = true) => {\n    const rt = Math.round(performance.now() - t0);\n    ctx.respond(speech, html || `<span>${speech}</span>`);\n    if (success) Voice.playChime("done");\n    else Voice.playChime("error");\n\n    // Clean session recognizer buffer so old sentences never repeat\n    Voice.resetSession();\n\n    API.logCommand({\n      command_text: raw,\n      intent_type: intentType,\n      language: Voice.getLanguage(),\n      success,\n      response_time_ms: rt,\n      response_text: speech,\n    }).catch(() => {});\n  };\n\n  // ── PRIORITY 0: ASSISTANT STATE & VOICE CONTROLS ───────────────────────────\n  if (/\\b(stop speaking|stop talking|be quiet|shut up|silence|mute speech)\\b/i.test(q)) {\n    Voice.stopSpeaking();\n    return finish("stop_speaking", "Voice silenced.", "🔇 <strong>Speech output stopped.</strong>");\n  }\n\n  if (/\\b(pause|pause assistant|pause listening|stop listening|mute mic|mute microphone|go to sleep|sleep now)\\b/i.test(q)) {\n    ctx.respond("VAANI is now paused. Click Resume or press Spacebar anytime.", "⏸️ <strong>VAANI Paused.</strong> Microphone is off. Click Resume or press Spacebar.");\n    setTimeout(() => {\n      Voice.pause();\n      if (ctx.updatePauseUI) ctx.updatePauseUI(true);\n    }, 1500);\n    return;\n  }\n\n  if (/\\b(resume|resume assistant|resume listening|start listening|unmute|wake up|listen again)\\b/i.test(q)) {\n    Voice.resume();\n    if (ctx.updatePauseUI) ctx.updatePauseUI(false);\n    return finish("resume_listening", "VAANI is back online and listening.", "▶️ <strong>Listening resumed.</strong> Speak your command.");\n  }\n\n  // ── PRIORITY 1: NOTES, TASKS & REMINDERS ───────────────────────────────────\n  if (/\\b(export notes|download notes|export notes to pdf|save notes to pdf|export tasks)\\b/i.test(q)) {\n    const res = await API.exportNotes();\n    if (res && res.success) {\n      if (ctx.refreshDocs) ctx.refreshDocs();\n      const cardHtml = `\n        <div class="chat-doc-card pdf">\n          <div class="cdc-header"><span class="cdc-icon">📄</span><div><div class="cdc-title">Productivity Notes &amp; Tasks Export</div><div class="cdc-sub">Formatted Summary Report · ${res.file_size_kb} KB</div></div></div>\n          <div class="cdc-actions"><a href="${res.file_url}" download class="doc-btn primary">⬇ Download PDF</a><a href="${res.file_url}" target="_blank" class="doc-btn secondary">👁 View PDF</a></div>\n        </div>`;\n      return finish("export_notes", "Your notes and tasks have been exported to a PDF document.", cardHtml);\n    }\n    return finish("export_notes", "Could not export notes.", "⚠️ Export failed.", false);\n  }\n\n  // List / Show Notes\n  if (/\\b(show(?:\\s+my)?\\s+notes|list(?:\\s+my)?\\s+notes|my\\s+notes|view\\s+notes)\\b/i.test(q)) {\n    const notes = await API.listNotes() || [];\n    if (!notes.length) {\n      return finish("list_notes", "You have no notes saved yet.", "📝 <em>No notes found. Say \'add note [text]\' to create one.</em>");\n    }\n    const notesHtml = `<div class="chat-sys-card"><div class="csc-head">📝 Your Saved Notes (${notes.length})</div><ul style="margin:8px 0 0 18px;padding:0;">${notes.slice(0, 5).map(n => `<li>${escapeHtml(n.content)}</li>`).join("")}</ul></div>`;\n    const speech = `You have ${notes.length} note${notes.length > 1 ? "s" : ""}. Here are your recent notes.`;\n    return finish("list_notes", speech, notesHtml);\n  }\n\n  // Add Note\n  if (/\\b(add(?:\\s+a|\\s+new)?\\s+note|take(?:\\s+a)?\\s+note|make(?:\\s+a)?\\s+note|create(?:\\s+a)?\\s+note|save(?:\\s+a)?\\s+note)\\b/i.test(q)) {\n    const content = raw\n      .replace(/^(?:hi|hey|hello|okay|ok)\\s*(?:vaani|vani)?\\s*/i, "")\n      .replace(/\\b(?:can you|please|i want to|could you|just)\\b\\s*/gi, "")\n      .replace(/^(?:add|take|make|create|save)\\s+(?:a\\s+|new\\s+)?note\\s*(?:that|saying|:)?\\s*/i, "")\n      .trim();\n    if (content) {\n      await API.addNote(content);\n      ctx.refreshNotes();\n      return finish("add_note", `Noted: "${content}"`, `📝 Note saved: <strong>${escapeHtml(content)}</strong>`);\n    }\n  }\n\n  // Complete / Done Task\n  const compMatch = q.match(/\\b(?:complete|finish|mark|done)\\s+(?:task|todo)?\\s*#?(\\d+)(?:\\s+as\\s+done)?\\b/i);\n  if (compMatch) {\n    const num = parseInt(compMatch[1], 10);\n    const todos = await API.listTodos() || [];\n    const pending = todos.filter(t => !t.completed);\n    const target = pending[num - 1] || todos[num - 1];\n    if (target) {\n      await API.toggleTodo(target.id, true);\n      ctx.refreshTodos();\n      return finish("complete_todo", `Completed task ${num}: "${target.content}".`, `✅ Completed task ${num}: <strong>${escapeHtml(target.content)}</strong>`);\n    } else {\n      return finish("complete_todo", `Task number ${num} was not found.`, `⚠️ Task #${num} not found.`, false);\n    }\n  }\n\n  // List / Show Tasks\n  if (/\\b(show(?:\\s+my)?\\s+(?:tasks|todos)|list(?:\\s+my)?\\s+(?:tasks|todos)|my\\s+tasks|view\\s+tasks)\\b/i.test(q)) {\n    const todos = await API.listTodos() || [];\n    const pending = todos.filter(t => !t.completed);\n    if (!todos.length) {\n      return finish("list_todos", "You have no tasks in your list.", "✅ <em>No tasks found. Say \'add task [text]\' to create one.</em>");\n    }\n    const todosHtml = `<div class="chat-sys-card"><div class="csc-head">✅ Pending Tasks (${pending.length})</div><ol style="margin:8px 0 0 18px;padding:0;">${pending.slice(0, 5).map((t, i) => `<li><strong>#${i + 1}</strong> ${escapeHtml(t.content)}</li>`).join("")}</ol></div>`;\n    const speech = `You have ${pending.length} pending task${pending.length === 1 ? "" : "s"}.`;\n    return finish("list_todos", speech, todosHtml);\n  }\n\n  // Add Task\n  if (/\\b(add(?:\\s+a|\\s+new)?\\s+task|create(?:\\s+a|\\s+new)?\\s+task|new\\s+task|add(?:\\s+a|\\s+new)?\\s+todo|new\\s+todo)\\b/i.test(q)) {\n    const content = raw\n      .replace(/^(?:hi|hey|hello|okay|ok)\\s*(?:vaani|vani)?\\s*/i, "")\n      .replace(/\\b(?:can you|please|could you)\\b\\s*/gi, "")\n      .replace(/^(?:add|create|new)\\s+(?:a\\s+|new\\s+)?(?:task|todo|to-do|to do)\\s*(?:that|saying|:)?\\s*/i, "")\n      .trim();\n    if (content) {\n      await API.addTodo(content);\n      ctx.refreshTodos();\n      return finish("add_todo", `Added to your tasks: "${content}"`, `✅ Task added: <strong>${escapeHtml(content)}</strong>`);\n    }\n  }\n\n  // List / Show Reminders\n  if (/\\b(show(?:\\s+my)?\\s+reminders|list(?:\\s+my)?\\s+reminders|my\\s+reminders|view\\s+reminders)\\b/i.test(q)) {\n    const rems = await API.listReminders() || [];\n    const active = rems.filter(r => !r.fired);\n    if (!active.length) {\n      return finish("list_reminders", "You have no pending reminders.", "⏰ <em>No pending reminders.</em>");\n    }\n    const remsHtml = `<div class="chat-sys-card"><div class="csc-head">⏰ Active Reminders (${active.length})</div><ul style="margin:8px 0 0 18px;padding:0;">${active.slice(0, 5).map(r => `<li>${escapeHtml(r.content)} <small>(${r.remind_at || ""})</small></li>`).join("")}</ul></div>`;\n    return finish("list_reminders", `You have ${active.length} active reminder${active.length > 1 ? "s" : ""}.`, remsHtml);\n  }\n\n  // Add Reminder\n  if (/\\b(remind(?:\\s+me)?|set(?:\\s+a)?\\s+reminder|add(?:\\s+a)?\\s+reminder)\\b/i.test(q)) {\n    let remMatch = raw.match(/remind(?:\\s+me)?\\s+(?:to\\s+)?(.+?)\\s+(?:at|on|by|in)\\s+(.+)$/i);\n    let content = "";\n    let timeStr = "";\n    if (remMatch) {\n      content = remMatch[1].trim();\n      timeStr = remMatch[2].trim();\n    } else {\n      content = raw\n        .replace(/^(?:hi|hey|hello|okay|ok)\\s*(?:vaani|vani)?\\s*/i, "")\n        .replace(/\\b(?:can you|please|remind(?:\\s+me)?|set(?:\\s+a)?\\s+reminder|add(?:\\s+a)?\\s+reminder)\\s+(?:to\\s+)?/i, "")\n        .trim();\n      timeStr = "in 30 minutes";\n    }\n    const isoTime = ctx.parseTimeToISO(timeStr);\n    if (content) {\n      await API.addReminder(content, isoTime);\n      ctx.refreshReminders();\n      const formatted = new Date(isoTime).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });\n      return finish("add_reminder", `Reminder set: "${content}" at ${formatted}.`, `⏰ Reminder set for <strong>${formatted}</strong>: <strong>${escapeHtml(content)}</strong>`);\n    }\n  }\n\n  // ── PRIORITY 2: CODE EXECUTION & SYNTHESIS ─────────────────────────────────\n  if (/\\b(run code|execute code|test code|run script|execute script|run the code)\\b/i.test(q)) {\n    if (ctx.runCodeStudio) {\n      ctx.runCodeStudio();\n      return finish("run_code", "Executing code in the Code Studio sandbox.", "▶ <strong>Running code in execution sandbox…</strong>");\n    }\n  }\n\n  const isCodeIntent = /\\b(write code|generate code|write python|give me code|show code|code for|program for|function for|algorithm for|write a program|write a function)\\b/i.test(q)\n    || /\\b(binary search|quicksort|mergesort|dijkstra|fibonacci|linked list|bubble sort|linear search)\\b/i.test(q);\n\n  if (isCodeIntent) {\n    let prompt = q\n      .replace(/^(?:hi|hey|hello|okay|ok)\\s*(?:vaani|vani)?\\s*/i, "")\n      .replace(/\\b(?:can you|please|write|generate|give me|show|create|code|program|function|algorithm|for|to|a|an|in|python|javascript|cpp|c\\+\\+|java)\\b/gi, "")\n      .replace(/\\s+/g, " ")\n      .trim();\n    if (!prompt || prompt.length < 2) prompt = "binary search";\n\n    let lang = "python";\n    if (/\\b(javascript|js)\\b/i.test(q)) lang = "javascript";\n    else if (/\\b(c\\+\\+|cpp)\\b/i.test(q)) lang = "cpp";\n    else if (/\\b(java)\\b/i.test(q)) lang = "java";\n\n    const res = await API.generateCode(prompt, lang);\n    if (res) {\n      const codeHtml = `<div class="chat-code-card"><div class="ccc-head"><span>💻 ${escapeHtml(res.title)}</span><span class="badge-pill">${res.complexity}</span></div><pre><code>${escapeHtml(res.code)}</code></pre><div class="ccc-expl">${escapeHtml(res.explanation)}</div></div>`;\n      return finish("generate_code", `Here is the ${res.language} implementation for ${prompt}.`, codeHtml);\n    }\n  }\n\n  // ── PRIORITY 3: AUTONOMOUS DOCUMENT STUDIO ─────────────────────────────────\n  const isPptIntent = /\\b(ppt|presentation|powerpoint|slides|slide deck)\\b/i.test(q);\n  if (isPptIntent) {\n    let topicRaw = q;\n    let numSlides = 4;\n    const slideMatch = topicRaw.match(/(?:with\\s+)?(\\d+)\\s+slides?/i);\n    if (slideMatch) {\n      numSlides = Math.min(10, Math.max(2, parseInt(slideMatch[1], 10)));\n      topicRaw = topicRaw.replace(/(?:with\\s+)?\\d+\\s+slides?/i, "").trim();\n    }\n    topicRaw = topicRaw\n      .replace(/^(?:hi|hey|hello|okay|ok)\\s*(?:vaani|vani)?\\s*/i, "")\n      .replace(/\\b(?:can you|please|create|make|generate|build|an?|new|the|ppt|presentation|powerpoint|slides|slide deck|on|about|for|of|titled)\\b/gi, "")\n      .replace(/\\s+/g, " ")\n      .trim();\n    if (!topicRaw || topicRaw.length < 2) topicRaw = "Computer Science & Engineering";\n\n    ctx.showStatusBubble(`⚙️ Synthesizing ${numSlides}-slide PowerPoint presentation on <em>${escapeHtml(topicRaw)}</em>…`);\n    const res = await API.generatePPT({ topic: topicRaw, num_slides: numSlides });\n    if (res && res.success) {\n      if (ctx.refreshDocs) ctx.refreshDocs();\n      const cardHtml = `<div class="chat-doc-card pptx"><div class="cdc-header"><span class="cdc-icon">📙</span><div><div class="cdc-title">${escapeHtml(res.title)}</div><div class="cdc-sub">PowerPoint Presentation · ${res.slides_count} Slides · ${res.file_size_kb} KB</div></div></div><div class="cdc-actions"><a href="${res.file_url}" download class="doc-btn primary">⬇ Download PPTX</a><a href="${res.file_url}" target="_blank" class="doc-btn secondary">👁 Open</a></div></div>`;\n      return finish("generate_ppt", `Your presentation on ${res.title} is ready with ${res.slides_count} slides. You can download it now.`, cardHtml);\n    }\n    return finish("generate_ppt", "I encountered an issue generating the presentation.", "⚠️ PPT generation failed.", false);\n  }\n\n  const isExcelIntent = /\\b(excel|spreadsheet|excel sheet|data sheet|sheet of|sheet for|sheet|workbook)\\b/i.test(q);\n  if (isExcelIntent) {\n    let topicRaw = q;\n    let headers = null;\n    const colMatch = topicRaw.match(/with\\s+columns?\\s+(.+)/i);\n    if (colMatch) {\n      headers = colMatch[1].split(/,|and/).map(s => s.trim()).filter(Boolean);\n      topicRaw = topicRaw.replace(/with\\s+columns?\\s+.+/i, "").trim();\n    }\n    topicRaw = topicRaw\n      .replace(/^(?:hi|hey|hello|okay|ok)\\s*(?:vaani|vani)?\\s*/i, "")\n      .replace(/\\b(?:can you|please|create|make|generate|build|an?|new|the|excel|spreadsheet|excel sheet|data sheet|sheet|workbook|on|about|for|of|titled)\\b/gi, "")\n      .replace(/\\s+/g, " ")\n      .trim();\n    if (!topicRaw || topicRaw.length < 2) topicRaw = "Project Metrics & Budget";\n\n    ctx.showStatusBubble(`⚙️ Constructing Excel spreadsheet with formulas for <em>${escapeHtml(topicRaw)}</em>…`);\n    const res = await API.generateExcel({ topic: topicRaw, headers });\n    if (res && res.success) {\n      if (ctx.refreshDocs) ctx.refreshDocs();\n      const cardHtml = `<div class="chat-doc-card xlsx"><div class="cdc-header"><span class="cdc-icon">📗</span><div><div class="cdc-title">${escapeHtml(res.title)}</div><div class="cdc-sub">Excel Workbook (.xlsx) · ${res.row_count} Rows · Formulas Included · ${res.file_size_kb} KB</div></div></div><div class="cdc-actions"><a href="${res.file_url}" download class="doc-btn primary">⬇ Download Excel</a><a href="${res.file_url}" target="_blank" class="doc-btn secondary">👁 Open</a></div></div>`;\n      return finish("generate_excel", `Your Excel spreadsheet for ${res.title} has been created with automated formulas. Download it below.`, cardHtml);\n    }\n    return finish("generate_excel", "I encountered an error while generating the Excel spreadsheet.", "⚠️ Excel generation failed.", false);\n  }\n\n  const isPdfIntent = /\\b(pdf|report|pdf report|technical report|whitepaper)\\b/i.test(q);\n  if (isPdfIntent) {\n    let topicRaw = q\n      .replace(/^(?:hi|hey|hello|okay|ok)\\s*(?:vaani|vani)?\\s*/i, "")\n      .replace(/\\b(?:can you|please|create|make|generate|build|an?|new|the|pdf|report|pdf report|technical report|whitepaper|on|about|for|of|titled)\\b/gi, "")\n      .replace(/\\s+/g, " ")\n      .trim();\n    if (!topicRaw || topicRaw.length < 2) topicRaw = "Computer Science Technical Architecture";\n\n    ctx.showStatusBubble(`⚙️ Formulating PDF technical report on <em>${escapeHtml(topicRaw)}</em>…`);\n    const res = await API.generatePDF({ topic: topicRaw });\n    if (res && res.success) {\n      if (ctx.refreshDocs) ctx.refreshDocs();\n      const cardHtml = `<div class="chat-doc-card pdf"><div class="cdc-header"><span class="cdc-icon">📕</span><div><div class="cdc-title">${escapeHtml(res.title)}</div><div class="cdc-sub">Technical Publication Report · ${res.sections_count} Sections · ${res.file_size_kb} KB</div></div></div><div class="cdc-actions"><a href="${res.file_url}" download class="doc-btn primary">⬇ Download PDF</a><a href="${res.file_url}" target="_blank" class="doc-btn secondary">👁 Open</a></div></div>`;\n      return finish("generate_pdf", `Your technical PDF report on ${res.title} is ready.`, cardHtml);\n    }\n    return finish("generate_pdf", "I could not generate the PDF report.", "⚠️ PDF generation failed.", false);\n  }\n\n  // ── PRIORITY 4: HARDWARE TELEMETRY ─────────────────────────────────────────\n  if (/\\b(system status|system health|diagnostics|system info|check cpu|check ram|battery status|hardware info|system stats)\\b/i.test(q)) {\n    const stats = await API.systemStats();\n    if (stats) {\n      const batStr = stats.battery ? `Battery: ${stats.battery.percent}% (${stats.battery.power_plugged ? "Plugged in" : "On battery"}). ` : "";\n      const speech = `All systems operational. CPU load is at ${stats.cpu_percent} percent, RAM usage is ${stats.ram_percent} percent (${stats.ram_used_gb} GB of ${stats.ram_total_gb} GB). ${batStr}Uptime is ${stats.uptime}.`;\n      const html = `<div class="chat-sys-card"><div class="csc-head">⚡ VAANI System Telemetry</div><div class="csc-grid"><div class="csc-item"><div class="csc-lbl">CPU LOAD</div><div class="csc-val ${stats.cpu_percent > 70 ? "warn" : ""}">${stats.cpu_percent}%</div></div><div class="csc-item"><div class="csc-lbl">RAM USAGE</div><div class="csc-val">${stats.ram_percent}% <small>(${stats.ram_used_gb}/${stats.ram_total_gb} GB)</small></div></div><div class="csc-item"><div class="csc-lbl">FREE DISK</div><div class="csc-val">${stats.disk_free_gb} GB</div></div><div class="csc-item"><div class="csc-lbl">SYSTEM UPTIME</div><div class="csc-val">${stats.uptime}</div></div></div><div class="csc-os">OS: ${stats.os_name} (${stats.architecture}) · Python ${stats.python_version}</div></div>`;\n      return finish("system_stats", speech, html);\n    }\n  }\n\n  // ── PRIORITY 5: 50+ CSE OFFLINE VIVA Q&A ───────────────────────────────────\n  const local = await API.ask(raw);\n  if (local && local.found) {\n    const qaCard = `<div class="chat-sys-card" style="border-color:rgba(56,189,248,.35);"><div class="csc-head" style="color:var(--accent);">🤖 CSE Knowledge Engine (Confidence: ${Math.round((local.confidence || 1) * 100)}%)</div><div style="font-size:.84rem;line-height:1.55;color:#f1f5f9;margin-top:6px;">${escapeHtml(local.answer)}</div></div>`;\n    return finish("ai_qa_local", local.answer, qaCard);\n  }\n\n  // ── PRIORITY 6: WEBSITE LAUNCHERS ──────────────────────────────────────────\n  const openMatch = q.match(/\\b(?:open|launch|go\\s+to)\\s+([a-z0-9\\.\\-]+)\\b/i);\n  if (openMatch) {\n    const target = openMatch[1].toLowerCase().replace(/\\s+/g, "");\n    let url = SITES[target];\n    if (!url) {\n      url = target.includes(".") ? (target.startsWith("http") ? target : "https://" + target) : `https://www.${target}.com`;\n    }\n    ctx.openUrl(url, target);\n    return finish("open_site", `Opening ${target}.`, `🌐 Opening <strong><a href="${url}" target="_blank" rel="noopener">${escapeHtml(target)}</a></strong>…`);\n  }\n\n  // ── PRIORITY 7: UTILITIES & VOICE LANGUAGE SWITCH ──────────────────────────\n  const langMatch = q.match(/\\b(?:switch(?:\\s+voice|\\s+language)?\\s+to|change(?:\\s+voice|\\s+language)?\\s+to|speak(?:\\s+in)?)\\s+([a-z]+)\\b/i);\n  if (langMatch) {\n    const targetLang = langMatch[1].toLowerCase();\n    const switched = ctx.switchLangByName(targetLang);\n    if (switched) {\n      return finish("switch_language", `Switched voice language to ${targetLang}.`, `🌐 Voice language switched to <strong>${targetLang.toUpperCase()}</strong>.`);\n    }\n  }\n\n  if (/\\b(time|what time|current time|clock)\\b/i.test(q)) {\n    const now = new Date();\n    const timeStr = now.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", second: "2-digit" });\n    return finish("time", `The current time is ${timeStr}.`, `🕐 Current Time: <strong>${timeStr}</strong>`);\n  }\n\n  if (/\\b(date|today\'s date|what is today|what day is it)\\b/i.test(q)) {\n    const now = new Date();\n    const dateStr = now.toLocaleDateString("en-IN", { weekday: "long", year: "numeric", month: "long", day: "numeric" });\n    return finish("date", `Today is ${dateStr}.`, `📅 Date: <strong>${dateStr}</strong>`);\n  }\n\n  if (/\\b(joke|tell me a joke|make me laugh|funny)\\b/i.test(q)) {\n    const joke = JOKES[Math.floor(Math.random() * JOKES.length)];\n    return finish("joke", joke, `😄 <em>"${escapeHtml(joke)}"</em>`);\n  }\n\n  // ── DEFAULT: WEB SEARCH ────────────────────────────────────────────────────\n  const sM = q.match(/(?:search(?:\\s+for)?|find|look\\s+up|google)\\s+(.+?)(?:\\?|$)/i);\n  const sq = sM ? sM[1].trim() : raw;\n  finish("web_search", `Searching for "${sq}".`, `🔍 Searching for <strong>"${escapeHtml(sq)}"</strong>…`);\n  setTimeout(() => ctx.openUrl(`https://www.google.com/search?q=${encodeURIComponent(sq)}`, sq.slice(0, 20)), 300);\n}\n\nfunction escapeHtml(str) {\n  const d = document.createElement("div");\n  d.textContent = str || "";\n  return d.innerHTML;\n}\n\n\n// ── 4. modules.js ──\n/**\n * modules.js  —  VAANI 2.0  |  Productivity Suite UI\n * ====================================================\n * Notes / To-Do Tasks / Reminders — panel CRUD logic.\n * Each module:\n *   init()   → bind add-button + Enter key, then render\n *   render() → fetch from backend API, rebuild the list DOM\n *\n * These panels are also voice-addressable (commands.js routes\n * add_note / add_todo / add_reminder intents here via ctx.refreshNotes /\n * ctx.refreshTodos / ctx.refreshReminders).\n *\n * escapeHtml() is a shared helper defined at the bottom of this file.\n */\n\n// ══════════════════════════════════════════════════════════════════\n//  NOTES\n// ══════════════════════════════════════════════════════════════════\nconst Notes = (() => {\n\n  function init() {\n    const input = document.getElementById("noteInput");\n    document.getElementById("noteAddBtn").addEventListener("click", add);\n    input.addEventListener("keydown", e => { if (e.key === "Enter") add(); });\n    render();\n  }\n\n  async function add() {\n    const input   = document.getElementById("noteInput");\n    const content = input.value.trim();\n    if (!content) return;\n    const res = await API.addNote(content);\n    if (res) { input.value = ""; render(); }\n  }\n\n  async function render() {\n    const notes = await API.listNotes() || [];\n    const list  = document.getElementById("notesList");\n    list.innerHTML = "";\n\n    if (!notes.length) {\n      list.innerHTML = `<div class="empty-state">No notes yet.<br>Say <em>"add a note buy groceries"</em> or type above.</div>`;\n      return;\n    }\n\n    notes.forEach(n => {\n      const row = document.createElement("div");\n      row.className = "list-item" + (n.completed ? " done" : "");\n      row.innerHTML = `\n        <div class="checkbox ${n.completed ? "checked" : ""}" title="Toggle complete">${n.completed ? "✓" : ""}</div>\n        <div class="item-text">\n          ${escapeHtml(n.content)}\n          <div class="item-meta">${n.created_at}</div>\n        </div>\n        <button class="icon-btn danger" title="Delete note">🗑</button>`;\n\n      row.querySelector(".checkbox").addEventListener("click", async () => {\n        await API.toggleNote(n.id, !n.completed);\n        render();\n      });\n      row.querySelector(".icon-btn").addEventListener("click", async () => {\n        await API.deleteNote(n.id);\n        render();\n      });\n      list.appendChild(row);\n    });\n  }\n\n  return { init, render };\n})();\n\n// ══════════════════════════════════════════════════════════════════\n//  TODOS / TASKS\n// ══════════════════════════════════════════════════════════════════\nconst Todos = (() => {\n\n  function init() {\n    const input = document.getElementById("todoInput");\n    document.getElementById("todoAddBtn").addEventListener("click", add);\n    input.addEventListener("keydown", e => { if (e.key === "Enter") add(); });\n    render();\n  }\n\n  async function add() {\n    const input   = document.getElementById("todoInput");\n    const content = input.value.trim();\n    if (!content) return;\n    const res = await API.addTodo(content);\n    if (res) { input.value = ""; render(); }\n  }\n\n  async function render() {\n    const todos  = await API.listTodos() || [];\n    const list   = document.getElementById("todosList");\n    list.innerHTML = "";\n\n    if (!todos.length) {\n      list.innerHTML = `<div class="empty-state">No tasks yet.<br>Say <em>"add task finish assignment"</em> or type above.</div>`;\n      return;\n    }\n\n    // Show pending first, then completed — number them separately for voice commands\n    const pending   = todos.filter(t => !t.completed);\n    const completed = todos.filter(t =>  t.completed);\n\n    [...pending, ...completed].forEach((t, i) => {\n      const num = i < pending.length ? i + 1 : "✓";\n      const row = document.createElement("div");\n      row.className = "list-item" + (t.completed ? " done" : "");\n      row.innerHTML = `\n        <div class="checkbox ${t.completed ? "checked" : ""}" title="Toggle complete">${t.completed ? "✓" : num}</div>\n        <div class="item-text">\n          ${escapeHtml(t.content)}\n          <div class="item-meta">${t.created_at}</div>\n        </div>\n        <button class="icon-btn danger" title="Delete task">🗑</button>`;\n\n      row.querySelector(".checkbox").addEventListener("click", async () => {\n        await API.toggleTodo(t.id, !t.completed);\n        render();\n      });\n      row.querySelector(".icon-btn").addEventListener("click", async () => {\n        await API.deleteTodo(t.id);\n        render();\n      });\n      list.appendChild(row);\n    });\n  }\n\n  return { init, render };\n})();\n\n// ══════════════════════════════════════════════════════════════════\n//  REMINDERS\n// ══════════════════════════════════════════════════════════════════\nconst Reminders = (() => {\n\n  function init() {\n    document.getElementById("remAddBtn").addEventListener("click", add);\n    // Set minimum datetime to now so users can\'t pick the past\n    const dtInput = document.getElementById("remTime");\n    dtInput.min = new Date().toISOString().slice(0, 16);\n    render();\n  }\n\n  async function add() {\n    const input   = document.getElementById("remInput");\n    const timeEl  = document.getElementById("remTime");\n    const content = input.value.trim();\n    const remind_at = timeEl.value;\n    if (!content || !remind_at) {\n      alert("Please enter both a reminder text and a date/time.");\n      return;\n    }\n    const res = await API.addReminder(content, remind_at);\n    if (res) { input.value = ""; timeEl.value = ""; render(); }\n  }\n\n  async function render() {\n    const rems = await API.listReminders() || [];\n    const list = document.getElementById("remList");\n    list.innerHTML = "";\n\n    if (!rems.length) {\n      list.innerHTML = `<div class="empty-state">No reminders yet.<br>Say <em>"remind me to call mom at 6 pm"</em> or set one above.</div>`;\n      return;\n    }\n\n    rems.forEach(r => {\n      const row = document.createElement("div");\n      row.className = "list-item" + (r.fired ? " done" : "");\n      const when = r.remind_at\n        ? new Date(r.remind_at).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })\n        : "—";\n      row.innerHTML = `\n        <div style="font-size:1.4rem; flex-shrink:0">${r.fired ? "✅" : "⏰"}</div>\n        <div class="item-text">\n          ${escapeHtml(r.content)}\n          <div class="item-meta">📅 ${when}${r.fired ? " · Notified" : " · Pending"}</div>\n        </div>\n        <button class="icon-btn danger" title="Delete reminder">🗑</button>`;\n\n      row.querySelector(".icon-btn").addEventListener("click", async () => {\n        await API.deleteReminder(r.id);\n        render();\n      });\n      list.appendChild(row);\n    });\n  }\n\n  return { init, render };\n})();\n\n// ── Shared helper ─────────────────────────────────────────────────────────────\nfunction escapeHtml(str) {\n  const d = document.createElement("div");\n  d.textContent = str;\n  return d.innerHTML;\n}\n\n\n// ── 5. doc_studio.js ──\n/**\n * doc_studio.js  —  VAANI 2.0  |  Autonomous Document Studio Controller\n * ======================================================================\n * Powers the interactive Document Studio:\n *   • Visual PPT, Excel, and PDF generator forms\n *   • Real-time files gallery with type filters (All, PPTX, XLSX, PDF)\n *   • 1-Click Download, Browser Preview, and Copy Link triggers\n */\nconst DocStudio = (() => {\n\n  let currentFilter = "all";\n\n  function init() {\n    // PPT generator form submit\n    const pptBtn = document.getElementById("pptGenBtn");\n    if (pptBtn) {\n      pptBtn.addEventListener("click", async () => {\n        const topicInput = document.getElementById("pptTopicInput");\n        const slidesInput = document.getElementById("pptSlidesInput");\n        const topic = (topicInput?.value || "").trim();\n        const slides = parseInt(slidesInput?.value || "4", 10);\n        if (!topic) {\n          alert("Please specify a topic for the presentation.");\n          return;\n        }\n        pptBtn.disabled = true;\n        pptBtn.textContent = "⚙️ Generating...";\n        try {\n          const res = await API.generatePPT({ topic, num_slides: slides });\n          if (res && res.success) {\n            topicInput.value = "";\n            render();\n            Voice.playChime("done");\n          } else {\n            alert("Error generating PPT: " + (res?.error || "Unknown error"));\n          }\n        } finally {\n          pptBtn.disabled = false;\n          pptBtn.textContent = "⚡ Create Presentation";\n        }\n      });\n    }\n\n    // Excel generator form submit\n    const xlsxBtn = document.getElementById("xlsxGenBtn");\n    if (xlsxBtn) {\n      xlsxBtn.addEventListener("click", async () => {\n        const topicInput = document.getElementById("xlsxTopicInput");\n        const headersInput = document.getElementById("xlsxHeadersInput");\n        const topic = (topicInput?.value || "").trim();\n        const headersRaw = (headersInput?.value || "").trim();\n        const headers = headersRaw ? headersRaw.split(",").map(h => h.trim()) : null;\n        if (!topic) {\n          alert("Please specify a topic for the spreadsheet.");\n          return;\n        }\n        xlsxBtn.disabled = true;\n        xlsxBtn.textContent = "⚙️ Generating...";\n        try {\n          const res = await API.generateExcel({ topic, headers });\n          if (res && res.success) {\n            topicInput.value = "";\n            if (headersInput) headersInput.value = "";\n            render();\n            Voice.playChime("done");\n          } else {\n            alert("Error generating Excel: " + (res?.error || "Unknown error"));\n          }\n        } finally {\n          xlsxBtn.disabled = false;\n          xlsxBtn.textContent = "⚡ Create Spreadsheet";\n        }\n      });\n    }\n\n    // PDF generator form submit\n    const pdfBtn = document.getElementById("pdfGenBtn");\n    if (pdfBtn) {\n      pdfBtn.addEventListener("click", async () => {\n        const topicInput = document.getElementById("pdfTopicInput");\n        const topic = (topicInput?.value || "").trim();\n        if (!topic) {\n          alert("Please specify a topic for the PDF report.");\n          return;\n        }\n        pdfBtn.disabled = true;\n        pdfBtn.textContent = "⚙️ Generating...";\n        try {\n          const res = await API.generatePDF({ topic });\n          if (res && res.success) {\n            topicInput.value = "";\n            render();\n            Voice.playChime("done");\n          } else {\n            alert("Error generating PDF: " + (res?.error || "Unknown error"));\n          }\n        } finally {\n          pdfBtn.disabled = false;\n          pdfBtn.textContent = "⚡ Create PDF Report";\n        }\n      });\n    }\n\n    // Gallery Filter Tabs\n    const filterBtns = document.querySelectorAll(".doc-filter-btn");\n    filterBtns.forEach(btn => {\n      btn.addEventListener("click", () => {\n        filterBtns.forEach(b => b.classList.remove("active"));\n        btn.classList.add("active");\n        currentFilter = btn.dataset.filter || "all";\n        render();\n      });\n    });\n\n    render();\n  }\n\n  async function render() {\n    const listEl = document.getElementById("docGalleryList");\n    if (!listEl) return;\n\n    const docs = await API.listDocuments() || [];\n    listEl.innerHTML = "";\n\n    const filtered = docs.filter(d => {\n      if (currentFilter === "all") return true;\n      return (d.file_type || "").toLowerCase() === currentFilter.toLowerCase();\n    });\n\n    // Update Doc Count Badge\n    const badge = document.getElementById("docCountBadge");\n    if (badge) badge.textContent = `${docs.length} Files`;\n\n    if (!filtered.length) {\n      listEl.innerHTML = `\n        <div class="empty-state" style="grid-column: 1 / -1;">\n          No generated documents found.<br>\n          Say <em>"Create a PPT on Artificial Intelligence"</em>, <em>"Make an Excel sheet for monthly expenses"</em>, or use the quick wizards above.\n        </div>`;\n      return;\n    }\n\n    filtered.forEach(doc => {\n      const type = (doc.file_type || "file").toLowerCase();\n      let icon = "📄";\n      let tagClass = "tag";\n      let typeLabel = "DOCUMENT";\n\n      if (type === "pptx") {\n        icon = "📙";\n        tagClass = "doc-tag pptx";\n        typeLabel = "POWERPOINT";\n      } else if (type === "xlsx") {\n        icon = "📗";\n        tagClass = "doc-tag xlsx";\n        typeLabel = "EXCEL SHEET";\n      } else if (type === "pdf") {\n        icon = "📕";\n        tagClass = "doc-tag pdf";\n        typeLabel = "PDF REPORT";\n      }\n\n      const card = document.createElement("div");\n      card.className = "doc-card";\n      card.innerHTML = `\n        <div class="doc-card-top">\n          <div class="doc-icon-wrap ${type}">${icon}</div>\n          <div class="doc-card-info">\n            <span class="${tagClass}">${typeLabel}</span>\n            <div class="doc-card-title">${escapeHtml(doc.title || doc.filename)}</div>\n            <div class="doc-card-meta">Topic: ${escapeHtml(doc.topic || "General")} · ${doc.file_size_kb || 0} KB</div>\n          </div>\n        </div>\n        <div class="doc-card-foot">\n          <span class="doc-date">${doc.created_at || ""}</span>\n          <div class="doc-card-actions">\n            <a href="${doc.file_url}" download class="doc-btn primary" title="Download File">⬇ Download</a>\n            <a href="${doc.file_url}" target="_blank" class="doc-btn secondary" title="Open in New Tab">👁 View</a>\n            <button class="doc-btn icon-only danger delete-doc-btn" data-id="${doc.id}" title="Delete Document">🗑</button>\n          </div>\n        </div>\n      `;\n\n      card.querySelector(".delete-doc-btn").addEventListener("click", async () => {\n        if (confirm("Delete this document?")) {\n          await API.deleteDocument(doc.id);\n          render();\n        }\n      });\n\n      listEl.appendChild(card);\n    });\n  }\n\n  function escapeHtml(str) {\n    const d = document.createElement("div");\n    d.textContent = str;\n    return d.innerHTML;\n  }\n\n  return { init, render };\n})();\n\n\n// ── 6. code_studio.js ──\n/**\n * code_studio.js  —  VAANI 2.0  |  CSE Code & Algorithm Studio Controller\n * =======================================================================\n * Manages:\n *   • Algorithm selection & automated synthesis\n *   • Multi-language code generation (Python, C++, Java, JavaScript)\n *   • Real-time Python Code Execution Sandbox with terminal output\n */\n\nconst CodeStudio = (() => {\n  const $ = id => document.getElementById(id);\n\n  const ALGO_PRESETS = [\n    { label: "Binary Search — O(log N)", prompt: "binary search", lang: "python" },\n    { label: "QuickSort Algorithm — O(N log N)", prompt: "quicksort", lang: "python" },\n    { label: "Merge Sort Algorithm — O(N log N)", prompt: "merge sort", lang: "python" },\n    { label: "Dijkstra Shortest Path — O((V+E) log V)", prompt: "dijkstra algorithm", lang: "python" },\n    { label: "Fibonacci (Dynamic Programming) — O(N)", prompt: "fibonacci", lang: "python" },\n    { label: "Linked List Reversal — O(N)", prompt: "linked list", lang: "python" },\n  ];\n\n  let currentCode = "";\n\n  function init() {\n    const presetSel = $("algoPresetSelect");\n    if (presetSel) {\n      ALGO_PRESETS.forEach((p, idx) => {\n        const opt = document.createElement("option");\n        opt.value = p.prompt;\n        opt.textContent = p.label;\n        if (idx === 0) opt.selected = true;\n        presetSel.appendChild(opt);\n      });\n      presetSel.addEventListener("change", () => {\n        $("codePromptInput").value = presetSel.value;\n      });\n    }\n\n    const genBtn = $("codeGenBtn");\n    if (genBtn) {\n      genBtn.addEventListener("click", generateCurrent);\n    }\n\n    const runBtn = $("codeRunBtn");\n    if (runBtn) {\n      runBtn.addEventListener("click", runCurrentCode);\n    }\n\n    // Generate initial algorithm on load\n    setTimeout(generateCurrent, 400);\n  }\n\n  async function generateCurrent() {\n    const prompt = ($("codePromptInput")?.value || $("algoPresetSelect")?.value || "binary search").trim();\n    const lang = $("codeLangSelect")?.value || "python";\n\n    const titleEl = $("codeDisplayTitle");\n    const badgeEl = $("codeComplexityBadge");\n    const codeEl  = $("codeSnippetArea");\n    const explEl  = $("codeExplText");\n    const termEl  = $("codeTerminalOutput");\n\n    if (titleEl) titleEl.textContent = "Synthesizing code…";\n    if (codeEl) codeEl.textContent = "# Synthesizing algorithm via VAANI Intelligent Engine…";\n\n    const res = await API.generateCode(prompt, lang);\n    if (res) {\n      currentCode = res.code;\n      if (titleEl) titleEl.textContent = res.title;\n      if (badgeEl) badgeEl.textContent = res.complexity;\n      if (codeEl)  codeEl.textContent  = res.code;\n      if (explEl)  explEl.textContent  = res.explanation;\n      if (termEl)  termEl.innerHTML = \'<span class="term-dim">Click "▶ Run Code" to execute this snippet in real-time.</span>\';\n    }\n  }\n\n  async function runCurrentCode() {\n    const termEl = $("codeTerminalOutput");\n    const codeToRun = currentCode || $("codeSnippetArea")?.textContent || "";\n\n    if (!codeToRun.trim()) {\n      if (termEl) termEl.innerHTML = \'<span class="term-err">No code available to execute.</span>\';\n      return;\n    }\n\n    if (termEl) termEl.innerHTML = \'<span class="term-dim">⚡ Executing Python subprocess…</span>\';\n\n    const res = await API.runCode(codeToRun);\n    if (res) {\n      if (res.success) {\n        Voice.playChime("done");\n        if (termEl) {\n          termEl.innerHTML = `\n            <div class="term-success">✓ Process finished successfully (Exit Code 0) · Execution Time: ${res.runtime_ms} ms</div>\n            <pre class="term-body">${escapeHtml(res.output)}</pre>`;\n        }\n      } else {\n        Voice.playChime("error");\n        if (termEl) {\n          termEl.innerHTML = `\n            <div class="term-err">✗ Execution Error (Exit Code ${res.exit_code}) · ${res.runtime_ms} ms</div>\n            <pre class="term-body err">${escapeHtml(res.error || res.output || "Error executing code")}</pre>`;\n        }\n      }\n    } else {\n      if (termEl) termEl.innerHTML = \'<span class="term-err">Server communication error.</span>\';\n    }\n  }\n\n  function render() {\n    if (!currentCode) generateCurrent();\n  }\n\n  function escapeHtml(str) {\n    const d = document.createElement("div");\n    d.textContent = str || "";\n    return d.innerHTML;\n  }\n\n  return { init, render, generateCurrent, runCurrentCode };\n})();\n\n\n// ── 7. dashboard.js ──\n/**\n * dashboard.js  —  VAANI 2.0  |  Analytics Dashboard\n * =====================================================\n * Fetches real command-history data from GET /api/analytics and\n * renders it using Chart.js 4.4.0 (loaded from CDN in index.html).\n *\n * Charts rendered (as described in Chapter 5.1.6 of the report):\n *   1. 7-day Activity Line Chart   (cyan gradient fill)\n *   2. Top-Intent Doughnut Chart   (8-color palette)\n *\n * Stat cards:\n *   Total Commands | Success Rate | Avg Response Time | Languages Used\n *\n * Recent Commands table:\n *   Last 10 commands with intent tag, language, success badge, latency.\n */\nconst Dashboard = (() => {\n  let activityChart = null;\n  let intentChart   = null;\n\n  function $id(id) { return document.getElementById(id); }\n\n  // ── Main render (called every time the Dashboard tab is activated) ──────────\n  async function render() {\n    const data = await API.analytics();\n    if (!data) {\n      $id("statTotal").textContent = "—";\n      return;\n    }\n\n    // ── Stat cards ────────────────────────────────────────────────────────────\n    $id("statTotal").textContent   = data.total_commands;\n    $id("statSuccess").textContent = data.success_rate + "%";\n    $id("statLatency").textContent = data.avg_response_time_ms + " ms";\n    $id("statLangs").textContent   = data.language_breakdown.length;\n\n    // ── Charts ────────────────────────────────────────────────────────────────\n    _renderActivity(data.daily_activity);\n    _renderIntents(data.top_intents);\n    _renderTable(data.recent_commands);\n  }\n\n  // ── 7-day Line Chart ─────────────────────────────────────────────────────────\n  function _renderActivity(daily) {\n    const canvas = $id("activityChart");\n    if (!canvas) return;\n    const ctx = canvas.getContext("2d");\n    if (activityChart) activityChart.destroy();\n\n    activityChart = new Chart(ctx, {\n      type: "line",\n      data: {\n        labels: daily.map(d => d.date.slice(5)),   // "MM-DD"\n        datasets: [{\n          label: "Commands",\n          data:  daily.map(d => d.count),\n          borderColor:     "#38bdf8",\n          backgroundColor: (ctx2) => {\n            const gradient = ctx2.chart.ctx.createLinearGradient(0, 0, 0, 220);\n            gradient.addColorStop(0,   "rgba(56,189,248,0.30)");\n            gradient.addColorStop(1,   "rgba(56,189,248,0.02)");\n            return gradient;\n          },\n          tension: 0.4,\n          fill:    true,\n          pointBackgroundColor: "#818cf8",\n          pointRadius:          5,\n          pointHoverRadius:     7,\n        }],\n      },\n      options: {\n        responsive: true,\n        maintainAspectRatio: false,\n        plugins: { legend: { display: false } },\n        scales: {\n          x: {\n            ticks: { color: "#94a3b8", font: { size: 11 } },\n            grid:  { color: "rgba(255,255,255,0.05)" },\n          },\n          y: {\n            beginAtZero: true,\n            ticks: { color: "#94a3b8", stepSize: 1, font: { size: 11 } },\n            grid:  { color: "rgba(255,255,255,0.05)" },\n          },\n        },\n      },\n    });\n  }\n\n  // ── Top-Intent Doughnut ───────────────────────────────────────────────────────\n  const PALETTE = [\n    "#38bdf8","#818cf8","#34d399","#fbbf24",\n    "#f87171","#a78bfa","#2dd4bf","#f472b6",\n  ];\n\n  function _renderIntents(topIntents) {\n    const canvas = $id("intentChart");\n    if (!canvas) return;\n\n    // Remove old empty-state message if present\n    const es = canvas.parentElement.querySelector(".empty-state");\n    if (es) es.remove();\n\n    if (!topIntents.length) {\n      canvas.style.display = "none";\n      const msg = document.createElement("div");\n      msg.className = "empty-state";\n      msg.innerHTML = "No commands logged yet.<br>Try the <strong>Assistant</strong> tab!";\n      canvas.parentElement.appendChild(msg);\n      return;\n    }\n    canvas.style.display = "";\n\n    const ctx2 = canvas.getContext("2d");\n    if (intentChart) intentChart.destroy();\n\n    intentChart = new Chart(ctx2, {\n      type: "doughnut",\n      data: {\n        labels:   topIntents.map(i => i.intent_type),\n        datasets: [{\n          data:            topIntents.map(i => i.cnt),\n          backgroundColor: PALETTE,\n          borderColor:     "#05070a",\n          borderWidth:     2,\n          hoverOffset:     6,\n        }],\n      },\n      options: {\n        responsive: true,\n        maintainAspectRatio: false,\n        cutout: "60%",\n        plugins: {\n          legend: {\n            position: "right",\n            labels: {\n              color:    "#94a3b8",\n              boxWidth: 12,\n              padding:  10,\n              font:     { size: 11 },\n            },\n          },\n        },\n      },\n    });\n  }\n\n  // ── Recent Commands Table ──────────────────────────────────────────────────\n  function _renderTable(rows) {\n    const tbody = $id("recentBody");\n    tbody.innerHTML = "";\n\n    if (!rows || !rows.length) {\n      tbody.innerHTML = `<tr><td colspan="5" class="empty-state" style="padding:20px">No activity yet — try a command in the Assistant tab.</td></tr>`;\n      return;\n    }\n\n    rows.forEach(r => {\n      const tr   = document.createElement("tr");\n      const time = new Date(r.timestamp).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });\n      const successBadge = r.success\n        ? `<span class="tag">✓ ok</span>`\n        : `<span class="tag fail">✗ failed</span>`;\n      tr.innerHTML = `\n        <td>${_esc(r.command_text)}</td>\n        <td><span class="tag">${r.intent_type || "—"}</span></td>\n        <td>${r.language}</td>\n        <td>${successBadge}</td>\n        <td>${r.response_time_ms} ms · ${time}</td>`;\n      tbody.appendChild(tr);\n    });\n  }\n\n  function _esc(s) {\n    const d = document.createElement("div");\n    d.textContent = s;\n    return d.innerHTML;\n  }\n\n  return { render };\n})();\n\n\n// ── 8. app.js ──\n/**\n * app.js  —  VAANI 2.0  |  Main Application Controller (Natural Interaction)\n * ===========================================================================\n * Complete Voice Control Suite:\n *   1. Hardware Pause & Resume: Instant mic toggling via UI button, spacebar or voice.\n *   2. Stop Speaking Button: Silences TTS output instantly.\n *   3. Atomic Execution Lock (isBusyProcessing): Completely blocks voice loops/repetitions.\n *   4. Deduplication Engine: Prevents duplicate executions within 3.0s.\n *   5. Dynamic State Coordinator: Synchronizes UI orb, telemetry HUD & chimes.\n */\n(function () {\n  "use strict";\n\n  const $ = id => document.getElementById(id);\n  const $$ = sel => document.querySelectorAll(sel);\n\n  // Wake-word patterns\n  const WK = /\\b(hi|hey|hello|okay|ok|yo|aye|hai)\\s*(vaani|vani|bani|vonnie|barney|bonnie|wani|fani|vane|bunny)\\b/i;\n\n  function isWake(text) { return WK.test(text); }\n  function stripWake(t) { return t.replace(WK, "").replace(/\\s+/g, " ").trim(); }\n\n  let mode = "idle"; // idle | listen | speak | paused\n  let conv, liveTxt, statusPill, sdot, orbWrapper, statusLabel;\n  let hudCpu, hudRam, pauseToggleBtn, stopSpeakBtn;\n\n  let isBusyProcessing = false;\n  let lastHandledCommand = "";\n  let lastHandledTime = 0;\n\n  const STATE_LABELS = {\n    idle:   "Idle — Click Start VAANI",\n    listen: "Listening… (Speak anytime)",\n    speak:  "Speaking…",\n    paused: "⏸️ Paused (Mic Off)",\n  };\n\n  function setState(s, customLabel) {\n    mode = s;\n    if (orbWrapper)  orbWrapper.className  = "orb-wrapper s-" + s;\n    if (sdot)        sdot.className        = "sdot " + s;\n    if (statusLabel) statusLabel.textContent = customLabel || STATE_LABELS[s] || s;\n    if (statusPill)  statusPill.classList.toggle("glow", s !== "idle" && s !== "paused");\n    if (liveTxt)     liveTxt.classList.toggle("active", s === "listen");\n\n    if (stopSpeakBtn) {\n      stopSpeakBtn.style.display = (s === "speak") ? "inline-flex" : "none";\n    }\n  }\n\n  function updatePauseUI(isPaused) {\n    if (pauseToggleBtn) {\n      pauseToggleBtn.textContent = isPaused ? "▶️ Resume Mic" : "⏸️ Pause Mic";\n      pauseToggleBtn.classList.toggle("active-pause", isPaused);\n    }\n    if (isPaused) {\n      setState("paused", "⏸️ Paused (Mic Off)");\n      if (liveTxt) liveTxt.textContent = "VAANI is paused. Click Resume or press Spacebar.";\n    } else {\n      setState("listen", "Listening… (Speak anytime)");\n      if (liveTxt) liveTxt.textContent = "Say \'Hi Vaani\' or speak a command directly";\n    }\n  }\n\n  function addUserBubble(text) {\n    if (!text) return;\n    const b = document.createElement("div");\n    b.className = "bub u";\n    b.textContent = text;\n    conv.appendChild(b);\n    conv.scrollTop = conv.scrollHeight;\n  }\n\n  function addVaaniBubble(html) {\n    const b = document.createElement("div");\n    b.className = "bub v";\n    b.innerHTML = html;\n    conv.appendChild(b);\n    conv.scrollTop = conv.scrollHeight;\n  }\n\n  function showStatusBubble(html) {\n    if (html) addVaaniBubble(html);\n  }\n\n  function respond(speechText, displayHtml) {\n    setState("speak");\n    if (displayHtml) addVaaniBubble(displayHtml);\n    if (liveTxt) liveTxt.textContent = speechText || "";\n    Voice.speak(speechText, {\n      onend: () => {\n        isBusyProcessing = false;\n        if (Voice.isPaused()) {\n          setState("paused", "⏸️ Paused (Mic Off)");\n        } else {\n          setState("listen", "Listening… (Speak anytime)");\n          if (liveTxt) liveTxt.textContent = "Ready for next command…";\n        }\n      },\n    });\n  }\n\n  function openUrl(url, label) {\n    addVaaniBubble(`🌐 Opening <strong>${label || url}</strong> in a new tab.`);\n    window.open(url, "_blank", "noopener");\n  }\n\n  function parseTimeToISO(timeStr) {\n    const now = new Date();\n    if (!timeStr) {\n      now.setMinutes(now.getMinutes() + 30);\n      return now.toISOString().slice(0, 16);\n    }\n    const m = timeStr.match(/(\\d{1,2})(?::(\\d{2}))?\\s*(am|pm)?/i);\n    if (!m) {\n      now.setMinutes(now.getMinutes() + 30);\n      return now.toISOString().slice(0, 16);\n    }\n    let h = parseInt(m[1], 10);\n    const min = m[2] ? parseInt(m[2], 10) : 0;\n    const ap  = (m[3] || "").toLowerCase();\n    if (ap === "pm" && h < 12) h += 12;\n    if (ap === "am" && h === 12) h = 0;\n    const target = new Date();\n    target.setHours(h, min, 0, 0);\n    if (target <= now) target.setDate(target.getDate() + 1);\n    return target.toISOString().slice(0, 16);\n  }\n\n  function switchLangByName(name) {\n    const code = Voice.setLanguageByName(name);\n    if (!code) return false;\n    const sel = $("langSelect");\n    if (sel) sel.value = code;\n    return code;\n  }\n\n  const ctx = {\n    addUserBubble,\n    respond,\n    showStatusBubble,\n    openUrl,\n    parseTimeToISO,\n    switchLangByName,\n    updatePauseUI,\n    logCommand: p => API.logCommand(p).catch(() => {}),\n    refreshNotes:     () => Notes.render(),\n    refreshTodos:     () => Todos.render(),\n    refreshReminders: () => Reminders.render(),\n    refreshDocs:      () => { if (window.DocStudio) DocStudio.render(); },\n    runCodeStudio:    () => { if (window.CodeStudio) CodeStudio.runCurrentCode(); },\n  };\n\n  // ── Navigation ────────────────────────────────────────────────────────────\n  function setupNav() {\n    $$(".nav-btn").forEach(btn => {\n      btn.addEventListener("click", () => {\n        $$(".nav-btn").forEach(b => b.classList.remove("active"));\n        $$(".view").forEach(v => v.classList.remove("active"));\n        btn.classList.add("active");\n        const view = $("view-" + btn.dataset.view);\n        if (view) view.classList.add("active");\n        $("pageTitle").textContent = btn.dataset.title || "";\n        $("pageSub").textContent   = btn.dataset.sub   || "";\n        if (btn.dataset.view === "dashboard" && window.Dashboard) Dashboard.render();\n        if (btn.dataset.view === "docs" && window.DocStudio) DocStudio.render();\n        if (btn.dataset.view === "code" && window.CodeStudio) CodeStudio.render();\n      });\n    });\n  }\n\n  // ── Inputs & Shortcuts ────────────────────────────────────────────────────\n  function setupInputs() {\n    $$(".qc-btn").forEach(b =>\n      b.addEventListener("click", () => {\n        executeCommandSafe(b.dataset.cmd);\n      })\n    );\n    const input = $("ti");\n    const send  = () => {\n      const v = input.value.trim();\n      if (v) {\n        executeCommandSafe(v);\n        input.value = "";\n      }\n    };\n    $("sendBtn").addEventListener("click", send);\n    input.addEventListener("keydown", e => { if (e.key === "Enter") send(); });\n    $("clearLog").addEventListener("click", () => {\n      conv.innerHTML = "";\n      addVaaniBubble(\'Log cleared. Say a command or <strong>"Hi Vaani"</strong>.\');\n    });\n\n    const soundToggle = $("soundToggle");\n    if (soundToggle) {\n      soundToggle.addEventListener("click", () => {\n        const next = !Voice.isSound();\n        Voice.setSound(next);\n        soundToggle.textContent = next ? "🔊 Sound: ON" : "🔇 Sound: OFF";\n        soundToggle.classList.toggle("muted", !next);\n        if (next) Voice.playChime("wake");\n      });\n    }\n\n    pauseToggleBtn = $("pauseToggleBtn");\n    if (pauseToggleBtn) {\n      pauseToggleBtn.addEventListener("click", () => {\n        const isNowPaused = Voice.togglePause();\n        updatePauseUI(isNowPaused);\n      });\n    }\n\n    stopSpeakBtn = $("stopSpeakBtn");\n    if (stopSpeakBtn) {\n      stopSpeakBtn.addEventListener("click", () => {\n        Voice.stopSpeaking();\n        isBusyProcessing = false;\n        if (Voice.isPaused()) {\n          setState("paused", "⏸️ Paused (Mic Off)");\n        } else {\n          setState("listen", "Listening… (Speak anytime)");\n        }\n      });\n    }\n\n    const micSyncBtn = $("micSyncBtn");\n    if (micSyncBtn) {\n      micSyncBtn.addEventListener("click", () => {\n        isBusyProcessing = false;\n        Voice.reconnect();\n        updatePauseUI(false);\n        Voice.playChime("wake");\n        if (liveTxt) liveTxt.textContent = "Mic re-synchronized. Speak anytime…";\n      });\n    }\n\n    const exportBtn = $("exportNotesBtn");\n    if (exportBtn) {\n      exportBtn.addEventListener("click", async () => {\n        const res = await API.exportNotes();\n        if (res && res.success) {\n          Voice.playChime("done");\n          window.open(res.file_url, "_blank");\n          if (ctx.refreshDocs) ctx.refreshDocs();\n        }\n      });\n    }\n  }\n\n  // ── Language Selector ─────────────────────────────────────────────────────\n  function setupLangSelect() {\n    const sel = $("langSelect");\n    Object.entries(Voice.languages()).forEach(([code, name]) => {\n      const opt = document.createElement("option");\n      opt.value = code;\n      opt.textContent = name;\n      sel.appendChild(opt);\n    });\n    sel.value = Voice.getLanguage();\n    sel.addEventListener("change", () => Voice.setLanguage(sel.value));\n  }\n\n  // ── Atomic Safe Command Execution ──────────────────────────────────────────\n  async function executeCommandSafe(commandText) {\n    if (!commandText) return;\n    const clean = commandText.trim();\n    if (!clean || clean.length < 2) return;\n\n    // Strict Deduplication Window: 3000ms cooldown for identical commands\n    const now = Date.now();\n    if (clean.toLowerCase() === lastHandledCommand.toLowerCase() && (now - lastHandledTime) < 3000) {\n      return;\n    }\n\n    if (isBusyProcessing || Voice.isSpeaking()) {\n      return;\n    }\n\n    isBusyProcessing = true;\n    lastHandledCommand = clean;\n    lastHandledTime = now;\n\n    try {\n      if (isWake(clean)) {\n        const rest = stripWake(clean);\n        Voice.playChime("wake");\n        if (rest && rest.length > 1) {\n          setState("listen", "Executing command…");\n          await handleCommand(rest, ctx);\n        } else {\n          isBusyProcessing = false;\n          setState("listen", "Listening — say your command…");\n          if (liveTxt) liveTxt.textContent = "Awaiting command…";\n        }\n      } else {\n        Voice.playChime("listen");\n        setState("listen", "Executing command…");\n        await handleCommand(clean, ctx);\n      }\n    } catch (err) {\n      isBusyProcessing = false;\n      console.error("[app] execute error:", err);\n      setState("listen", "Listening… (Speak anytime)");\n    }\n  }\n\n  // ── Clean Speech Dispatcher with Silence Debounce ──────────────────────────\n  let activeTranscript = "";\n  let silenceTimer = null;\n\n  function setupVoice() {\n    if (!Voice.supported()) {\n      $("gateWarn").textContent =\n        "⚠️ This browser does not support SpeechRecognition (Chrome / Edge required). " +\n        "You can still type commands in the text box below.";\n    }\n\n    Voice.onState(state => {\n      if (state === "started" || state === "resumed") {\n        if (mode !== "speak" && !isBusyProcessing && !Voice.isPaused()) {\n          setState("listen", "Listening… (Speak anytime)");\n        }\n      } else if (state === "paused") {\n        setState("paused", "⏸️ Paused (Mic Off)");\n      }\n    });\n\n    Voice.onResult(({ finalText, interim }) => {\n      if (mode === "speak" || Voice.isSpeaking() || isBusyProcessing || Voice.isPaused()) return;\n\n      const currentDisplay = finalText || interim;\n      if (currentDisplay && liveTxt && mode !== "speak") {\n        liveTxt.textContent = `🎙️ ${currentDisplay}…`;\n      }\n\n      if (finalText) {\n        activeTranscript = finalText;\n        clearTimeout(silenceTimer);\n        silenceTimer = setTimeout(() => {\n          const toRun = activeTranscript.trim();\n          activeTranscript = "";\n          if (toRun && mode !== "speak" && !Voice.isSpeaking() && !isBusyProcessing && !Voice.isPaused()) {\n            executeCommandSafe(toRun);\n          }\n        }, 450);\n      }\n    });\n  }\n\n  function setupOrbShortcut() {\n    orbWrapper.addEventListener("click", () => {\n      if (mode === "speak") {\n        Voice.stopSpeaking();\n        return;\n      }\n      const isNowPaused = Voice.togglePause();\n      updatePauseUI(isNowPaused);\n    });\n\n    document.addEventListener("keydown", e => {\n      if (e.code === "Space" && document.activeElement.tagName !== "INPUT"\n          && document.activeElement.tagName !== "TEXTAREA") {\n        e.preventDefault();\n        const isNowPaused = Voice.togglePause();\n        updatePauseUI(isNowPaused);\n      }\n    });\n  }\n\n  // ── Live Hardware Telemetry ───────────────────────────────────────────────\n  function setupHudPolling() {\n    hudCpu = $("hudCpu");\n    hudRam = $("hudRam");\n    const updateHud = async () => {\n      try {\n        const stats = await API.systemStats();\n        if (stats && hudCpu && hudRam) {\n          hudCpu.textContent = `CPU ${stats.cpu_percent}%`;\n          hudRam.textContent = `RAM ${stats.ram_percent}%`;\n          hudCpu.className = "hud-metric" + (stats.cpu_percent > 75 ? " warn" : "");\n          hudRam.className = "hud-metric" + (stats.ram_percent > 85 ? " warn" : "");\n        }\n      } catch (_) {}\n    };\n    updateHud();\n    setInterval(updateHud, 4000);\n  }\n\n  // ── Reminder Polling ──────────────────────────────────────────────────────\n  function setupReminderPoll() {\n    if ("Notification" in window && Notification.permission === "default") {\n      Notification.requestPermission();\n    }\n    setInterval(async () => {\n      const due = await API.dueReminders().catch(() => []) || [];\n      due.forEach(r => {\n        const msg = `⏰ Reminder: ${r.content}`;\n        addVaaniBubble(msg);\n        Voice.playChime("done");\n        Voice.speak("Reminder: " + r.content);\n        if ("Notification" in window && Notification.permission === "granted") {\n          new Notification("VAANI 2.0 Reminder", { body: r.content });\n        }\n        Reminders.render();\n      });\n    }, 20000);\n  }\n\n  // ── Mic Permission Gate ───────────────────────────────────────────────────\n  function setupGate() {\n    $("allowBtn").addEventListener("click", async () => {\n      try {\n        await navigator.mediaDevices.getUserMedia({ audio: true });\n      } catch (_) {}\n      $("gate").style.display = "none";\n      Voice.start();\n      Voice.playChime("wake");\n      setTimeout(() => respond(\n        "VAANI is online and ready! Say Hi Vaani or speak any command directly to create presentations, Excel sheets, or PDF documents. You can pause anytime by clicking the orb or pressing Spacebar.",\n        \'✅ <strong>VAANI 2.0 ONLINE.</strong> Continuous voice listening active. Say any command directly or with <b>"Hi Vaani"</b>. Press <b>Spacebar</b> or click Orb to Pause/Resume.\'\n      ), 500);\n    });\n  }\n\n  // ── Init ──────────────────────────────────────────────────────────────────\n  document.addEventListener("DOMContentLoaded", () => {\n    conv        = $("conv");\n    liveTxt     = $("liveTxt");\n    statusPill  = $("statusPill");\n    sdot        = $("sdot");\n    orbWrapper  = $("orbWrapper");\n    statusLabel = $("statusLabel");\n\n    setupNav();\n    setupInputs();\n    setupLangSelect();\n    setupVoice();\n    setupOrbShortcut();\n    setupGate();\n    setupHudPolling();\n    setupReminderPoll();\n\n    Notes.init();\n    Todos.init();\n    Reminders.init();\n    if (window.DocStudio) DocStudio.init();\n    if (window.CodeStudio) CodeStudio.init();\n\n    API.health().then(res => {\n      if (!res) addVaaniBubble(\'⚠️ Could not reach backend. Run <code>python server.py</code> in <code>backend/</code> folder.\');\n    }).catch(() => {\n      addVaaniBubble(\'⚠️ Backend not detected. Run <code>python server.py</code> in <code>backend/</code> folder.\');\n    });\n  });\n\n})();\n\n</script>\n\n</body>\n</html>\n'

# ==============================================================================
#  MODULE 5: MULTI-THREADED REST HTTP SERVER
# ==============================================================================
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

# ── Path setup ────────────────────────────────────────────────────────────────
BACKEND_DIR   = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT  = os.path.dirname(BACKEND_DIR)
FRONTEND_DIR  = os.path.join(PROJECT_ROOT, "frontend")
GENERATED_DIR = os.path.join(BACKEND_DIR, "generated")
os.makedirs(GENERATED_DIR, exist_ok=True)

sys.path.insert(0, BACKEND_DIR)
# db inlined
# kb inlined
# gen inlined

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
    cached = cache_get_translation(text, target)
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
            cache_set_translation(text, target, result)
            return result, False
    except Exception as e:
        print(f"[translate] {e}")
    return None, False

def _wiki(query: str) -> tuple[str | None, str | None, bool]:
    cached = cache_get_wiki(query)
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
            cache_set_wiki(query, extract, page_url)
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

        if path in ("/", "/index.html", ""):
            b = EMBEDDED_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self._cors()
            self.end_headers()
            self.wfile.write(b)
            return

        if path == "/api/health":
            return self._json({"status": "ok", "version": "2.0", "engine": "VAANI-Core"})

        if path == "/api/system/stats":
            return self._json(_get_system_stats())

        if path == "/api/documents":
            db_docs = list_documents()
            disk_docs = list_generated_documents()
            if not db_docs and disk_docs:
                for d in disk_docs:
                    log_document(d["filename"], d["type"], d["filename"], d["filename"], d["file_url"], d["size_kb"])
                db_docs = list_documents()
            return self._json(db_docs)

        if path == "/api/analytics":
            return self._json(get_analytics())

        if path == "/api/notes":
            return self._json(list_notes())

        if path == "/api/todos":
            return self._json(list_todos())

        if path == "/api/reminders/due":
            return self._json(due_reminders())
        if path == "/api/reminders":
            return self._json(list_reminders())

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
            answer, confidence = best_match(query)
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
                res = generate_pptx(topic, custom_slides, num_slides, theme)
                log_document(res["filename"], "pptx", topic, res["title"], res["file_url"], res["file_size_kb"])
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
                res = generate_xlsx(topic, title, headers, rows, theme)
                log_document(res["filename"], "xlsx", topic, res["title"], res["file_url"], res["file_size_kb"])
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
                res = generate_pdf(topic, title, sections, table_data, theme)
                log_document(res["filename"], "pdf", topic, res["title"], res["file_url"], res["file_size_kb"])
                return self._json(res, 201)
            except Exception as e:
                return self._json({"error": str(e), "success": False}, 500)

        if path == "/api/notes/export":
            notes = list_notes()
            todos = list_todos()
            try:
                res = export_notes_pdf(notes, todos)
                log_document(res["filename"], "pdf", "Productivity Export", res["title"], res["file_url"], res["file_size_kb"])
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
            cid = log_command(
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
            return self._json({"id": add_note(content)}, 201)

        if path == "/api/todos":
            content = (body.get("content") or "").strip()
            if not content:
                return self._json({"error": "content required"}, 400)
            return self._json({"id": add_todo(content)}, 201)

        if path == "/api/reminders":
            content   = (body.get("content")   or "").strip()
            remind_at = (body.get("remind_at") or "")
            if not content:
                return self._json({"error": "content required"}, 400)
            return self._json({"id": add_reminder(content, remind_at)}, 201)

        return self._json({"error": "not found"}, 404)

    def do_PUT(self):
        path = urllib.parse.urlparse(self.path).path
        body = _read_body(self)
        m = re.match(r"^/api/(notes|todos)/(\d+)$", path)
        if m:
            kind, item_id = m.group(1), int(m.group(2))
            completed = bool(body.get("completed", True))
            (update_note if kind == "notes" else update_todo)(item_id, completed)
            return self._json({"ok": True})
        return self._json({"error": "not found"}, 404)

    def do_DELETE(self):
        path = urllib.parse.urlparse(self.path).path
        m = re.match(r"^/api/(notes|todos|reminders|documents)/(\d+)$", path)
        if m:
            kind, item_id = m.group(1), int(m.group(2))
            if kind == "documents":
                delete_document(item_id)
            else:
                {"notes": delete_note, "todos": delete_todo,
                 "reminders": delete_reminder}[kind](item_id)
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
    init_db()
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

