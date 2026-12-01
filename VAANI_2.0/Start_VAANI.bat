@echo off
title VAANI 2.0 - AI Voice Assistant
color 0B
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cls
echo.
echo  ██╗   ██╗ █████╗  █████╗ ███╗   ██╗██╗
echo  ██║   ██║██╔══██╗██╔══██╗████╗  ██║██║
echo  ██║   ██║███████║███████║██╔██╗ ██║██║
echo  ╚██╗ ██╔╝██╔══██║██╔══██║██║╚██╗██║██║
echo   ╚████╔╝ ██║  ██║██║  ██║██║ ╚████║██║
echo    ╚═══╝  ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═══╝╚═╝
echo.
echo  VAANI 2.0 ^| AI Voice Assistant ^| Major Project
echo  Parul Institute of Technology
echo  -----------------------------------------------
echo.

:: Check Python is installed
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo  [ERROR] Python is not installed or not in PATH.
    echo.
    echo  Please install Python 3.8+ from: https://www.python.org/downloads/
    echo  Make sure to check "Add Python to PATH" during installation.
    echo.
    pause
    exit /b 1
)

echo  [OK] Python found.
python -c "import pptx, openpyxl, reportlab, psutil" >nul 2>&1
if %errorlevel% neq 0 (
    echo  [..] First time setup: Installing required libraries...
    pip install python-pptx openpyxl reportlab psutil
)
echo  [..] Starting VAANI 2.0 backend server...
echo  [..] Chrome will open automatically at http://127.0.0.1:3000
echo.
echo  Press Ctrl+C in this window to stop VAANI.
echo.

cd /d "%~dp0backend"
python server.py
pause
