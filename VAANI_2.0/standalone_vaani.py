"""
================================================================================
  VAANI 2.0 — All-in-One Autonomous AI Voice Assistant & Engineering Studio
  Virtual Artificial Assistant for Natural Interaction | B.Tech CSE Major Project
================================================================================
This script runs the entire VAANI 2.0 application (Backend REST API Server,
Autonomous Document Studio, 50+ CSE Knowledge Base, Code Studio, and Frontend).
"""

import os
import sys
import webbrowser
import threading
import time

if sys.platform == "win32":
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Ensure backend directory is in sys.path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.join(BASE_DIR, "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import server
import database as db

def main():
    print("=" * 70)
    print("  VAANI 2.0 — AI Voice Assistant & Engineering Studio")
    print("  Virtual Artificial Assistant for Natural Interaction")
    print("  B.Tech Computer Science & Engineering Final Year Major Project")
    print("=" * 70)
    
    # Initialize Database
    db.init_db()
    print("[✓] SQLite Database Initialized (WAL Mode)")
    
    # Start Backend Server
    HOST = server.HOST
    PORT = server.PORT
    httpd = server.VANIServer((HOST, PORT), server.VANIHandler)
    
    server_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    server_thread.start()
    print(f"[✓] VAANI Core Server running at http://{HOST}:{PORT}")
    
    # Auto-launch Chrome / Browser
    url = f"http://{HOST}:{PORT}"
    print(f"[✓] Opening browser at {url} ...")
    time.sleep(1.0)
    webbrowser.open(url)
    
    print("\n" + "=" * 70)
    print("  VAANI 2.0 is ACTIVE! Press Ctrl+C in this terminal to stop.")
    print("=" * 70 + "\n")
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[!] Shutting down VAANI 2.0...")
        httpd.shutdown()
        print("[✓] Server stopped cleanly. Goodbye!")

if __name__ == "__main__":
    main()
