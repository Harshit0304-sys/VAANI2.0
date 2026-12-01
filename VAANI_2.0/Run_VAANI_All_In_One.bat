@echo off
title VAANI 2.0 - AI Voice Assistant (All-in-One Standalone)
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
echo ========================================================
echo   Starting VAANI 2.0 All-in-One Standalone Application
echo ========================================================
python -c "import pptx, openpyxl, reportlab, psutil" >nul 2>&1
if %errorlevel% neq 0 (
    echo [..] First time setup: Installing required libraries...
    pip install python-pptx openpyxl reportlab psutil
)
python vaani_all_in_one.py
pause
