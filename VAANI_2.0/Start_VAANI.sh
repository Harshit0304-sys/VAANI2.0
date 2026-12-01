#!/bin/bash
# VAANI 2.0 — Linux / macOS launcher
echo ""
echo " VAANI 2.0 | AI Voice Assistant | Major Project"
echo " Parul Institute of Technology"
echo " -----------------------------------------------"
echo ""

# Check Python
if ! command -v python3 &> /dev/null; then
    echo " [ERROR] Python 3 is not installed."
    echo " Install it from: https://www.python.org/downloads/"
    exit 1
fi

echo " [OK] $(python3 --version) found."
echo " [..] Starting VAANI 2.0 backend server..."
echo " [..] Open http://127.0.0.1:3000 in Chrome or Edge."
echo ""
echo " Press Ctrl+C to stop VAANI."
echo ""

cd "$(dirname "$0")/backend"
python3 server.py
