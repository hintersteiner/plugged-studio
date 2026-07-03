#!/bin/bash
# Plugged Studio Launcher (macOS) - Doppelklick startet Server + Browser.
# Falls macOS meckert: Rechtsklick > Oeffnen, oder einmalig:
#   chmod +x "Start Plugged Studio.command"
cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 wurde nicht gefunden. Bitte von python.org installieren."
  read -r -p "Enter zum Beenden ..."
  exit 1
fi

if [ ! -d .venv ]; then
  echo "Erste Einrichtung: erstelle virtuelle Umgebung ..."
  python3 -m venv .venv
fi

source .venv/bin/activate
python3 -m pip install --quiet --disable-pip-version-check -r requirements.txt
python3 run.py
