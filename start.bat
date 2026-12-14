@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
    echo Create the project environment first:
    echo python -m venv .venv
    echo .venv\Scripts\python.exe -m pip install -e ".[desktop]"
    pause
    exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" -m app.launcher
