# Plugged Studio – Producer Discovery & Outreach

Lokales Dashboard zum Finden und Anschreiben von Musikproduzenten.
Läuft komplett auf deinem Rechner (Windows und macOS), alle Daten gehören dir,
keine Cloud, keine Limits, kein Massenversand.

## Start

**Windows:** Doppelklick auf `Start Plugged Studio.bat`
**macOS:** Doppelklick auf `Start Plugged Studio.command`
(beim allerersten Mal ggf. Rechtsklick → Öffnen, oder einmalig im Terminal:
`chmod +x "Start Plugged Studio.command"`)

Der Launcher richtet beim ersten Start automatisch eine virtuelle
Python-Umgebung ein, installiert die Abhängigkeiten und öffnet das Dashboard
im Browser unter <http://127.0.0.1:8756>.

Voraussetzung: Python 3.10+ (<https://python.org>).

## Installation auf dem MacBook (einmalig)

1. **Python installieren:** <https://python.org/downloads> → macOS-Installer
2. **Terminal öffnen** (Cmd+Leertaste → „Terminal“) und eingeben:
   ```
   cd ~/Desktop
   git clone https://github.com/hintersteiner/plugged-studio.git "Plugged Studio"
   chmod +x "Plugged Studio/Start Plugged Studio.command" "Plugged Studio/Sync zu GitHub.command"
   ```
   (git ist auf dem Mac dabei; falls nicht, fragt macOS automatisch nach der
   Installation der Entwicklerwerkzeuge – einfach bestätigen)
3. Ab jetzt: Ordner „Plugged Studio“ auf dem Desktop → Doppelklick auf
   **Start Plugged Studio.command** (erstes Mal: Rechtsklick → Öffnen)

## Updates & Sync zwischen Windows und Mac

Das Programm prüft **bei jedem Start automatisch**, ob auf GitHub eine neuere
Version liegt. Wenn ja, erscheint oben im Dashboard ein Banner mit
**„Update installieren“** – ein Klick, App neu starten, fertig.

Änderungen hochladen (egal von welchem Rechner):
**Doppelklick auf `Sync zu GitHub.bat`** (Windows) bzw.
**`Sync zu GitHub.command`** (Mac). Danach erscheint auf dem jeweils anderen
Rechner beim nächsten Start der Update-Button.

Wichtig: Synchronisiert wird nur der **Programmcode**. Die Datenbank und die
API-Tokens (`~/PluggedStudio/`) bleiben privat auf jedem Rechner.

## API-Zugänge (alle optional, aber empfohlen)

Im Dashboard unter **Einstellungen** eintragen:

| Zugang | Wofür | Woher | Ohne Zugang |
|---|---|---|---|
| Genius API Token | Artist- & Album-Scanner | kostenlos auf [genius.com/api-clients](https://genius.com/api-clients) → "Client Access Token" | Public-API-Fallback (fragiler) |
| YouTube Data API Key | Type-Beat-Scanner | Google Cloud Console → YouTube Data API v3 aktivieren → API-Key (kostenloses Kontingent) | Scraping-Fallback (fragil, kann brechen) |
| Anthropic API Key | AI-personalisierte DMs | [console.anthropic.com](https://console.anthropic.com) | Nur Template-Fill (funktioniert weiter) |

## Funktionen

- **Genius Artist Scanner** – neueste 5–50 Songs eines Artists, alle Producer-Credits
  (Haupt, Co, Additional Production, optional Mixing/Mastering)
- **Genius Album Scanner** – alle Tracks eines Albums
- **YouTube Type-Beat-Scanner** – Keyword-Suche mit Zeitraum-Filter,
  Instagram-Handles aus Video- und Kanalbeschreibung
- **Vorschau vor dem Import** – abwählbar, Duplikate werden quellenübergreifend
  zusammengeführt (ein Producer, alle Quellen)
- **Reachout-Score (0–100)** – priorisiert nach Kontaktierbarkeit,
  Credit-Menge, Aktualität, Rollen und Newcomer-Faktor (Gewichtung
  dokumentiert in `app/scoring.py`)
- **Instagram-Anreicherung** – Websuche mit Cross-Check und Confidence-Level
  (sicher / wahrscheinlich / unsicher)
- **Kontakt-Fallback-Kette** – Instagram → Twitter/X → Website → SoundCloud → E-Mail → TikTok
- **CRM mit Status-Pipeline** – neu → angeschrieben → geantwortet → deal,
  als Tabelle oder Kanban
- **DM-Werkzeug** – Template mit `{name}` `{artist}` `{album}` `{song}`,
  optional AI-personalisiert (bezieht sich auf konkrete Credits),
  Ein-Klick "Kopieren & Instagram-Chat öffnen". Kein automatischer Versand.
- **Analytics** – Producer gesamt, ready to contact, kontaktiert,
  Antwortquote, Deals, stärkste Quelle, Verlauf
- **Export & Backup** – CSV / Markdown, DB-Backup per Klick

## Datenablage

| Was | Wo |
|---|---|
| Datenbank | `~/PluggedStudio/plugged.db` (SQLite, änderbar in `config.json`) |
| Konfiguration & Tokens | `~/PluggedStudio/config.json` |
| Backups | `~/PluggedStudio/plugged-backup-<datum>.db` |

Unter Windows ist `~` dein Benutzerordner (`C:\Users\<Name>\PluggedStudio`),
unter macOS `/Users/<Name>/PluggedStudio`. Die Daten sind zwischen beiden
Systemen portabel – einfach den Ordner kopieren.

## Hinweise

- Instagram hat keine offizielle API – die Anreicherung nutzt Websuche mit
  Cross-Check. Die Trefferquote ist bewusst mit Confidence-Levels abgesichert,
  100 % gibt es nicht.
- Die Scraping-Fallbacks (Genius ohne Token, YouTube ohne Key) sind als
  fragiler markiert und können brechen, wenn die Seiten ihr Layout ändern.
  Mit API-Zugängen läuft alles stabil.
- Das Tool bereitet Outreach vor – gesendet wird immer von dir selbst.
