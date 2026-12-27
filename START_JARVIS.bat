@echo off
title JARVIS Desktop Assistant
cd /d "D:\jarvis"
"D:\jarvis\.venv\Scripts\python.exe" main.py gui
if errorlevel 1 (
    echo.
    echo [ERROR] JARVIS exited with an error.
    pause
)
