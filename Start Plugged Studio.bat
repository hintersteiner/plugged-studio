@echo off
title Plugged Studio
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo Python wurde nicht gefunden. Bitte Python 3.10+ von python.org installieren.
  pause
  exit /b 1
)

if not exist .venv (
  echo Erste Einrichtung: erstelle virtuelle Umgebung ...
  python -m venv .venv
)

call .venv\Scripts\activate.bat
python -m pip install --quiet --disable-pip-version-check -r requirements.txt
python run.py
pause
