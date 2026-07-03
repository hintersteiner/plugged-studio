@echo off
title Plugged Studio - Sync zu GitHub
cd /d "%~dp0"
echo Lade lokale Aenderungen zu GitHub hoch ...
git add -A
git commit -m "Sync von Windows (%date% %time:~0,5%)" >nul 2>&1
git pull --rebase origin main
git push origin main
if errorlevel 1 (
  echo.
  echo FEHLER beim Hochladen - Internetverbindung pruefen.
) else (
  echo.
  echo Fertig! Auf dem anderen Rechner erscheint jetzt der Update-Button.
)
pause
