#!/bin/bash
# Plugged Studio - Sync zu GitHub (macOS)
cd "$(dirname "$0")"
echo "Lade lokale Aenderungen zu GitHub hoch ..."
git add -A
git commit -m "Sync von Mac ($(date '+%Y-%m-%d %H:%M'))" >/dev/null 2>&1
git pull --rebase origin main
git push origin main && echo "Fertig! Auf dem anderen Rechner erscheint jetzt der Update-Button." \
  || echo "FEHLER beim Hochladen - Internetverbindung pruefen."
read -r -p "Enter zum Schliessen ..."
