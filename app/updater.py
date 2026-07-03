"""Auto-Update ueber GitHub: pruefen per `git fetch`, installieren per `git pull`.

Funktioniert auf beiden Seiten (Windows und macOS), solange das Projekt per
`git clone` geholt wurde. Kein Token noetig -- es laeuft alles ueber git.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parent.parent


def _git(*args: str, timeout: int = 30) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args],
        cwd=REPO_DIR, capture_output=True, text=True, timeout=timeout,
    )


def is_git_repo() -> bool:
    return (REPO_DIR / ".git").exists()


def check_update() -> dict:
    """Vergleicht lokalen Stand mit origin/main. Defensiv: Fehler => kein Update."""
    if not is_git_repo():
        return {"available": False, "reason": "Kein Git-Repository (per ZIP installiert?)"}
    try:
        fetch = _git("fetch", "origin", "main", timeout=25)
        if fetch.returncode != 0:
            return {"available": False, "reason": "GitHub nicht erreichbar"}
        behind_raw = _git("rev-list", "--count", "HEAD..origin/main").stdout.strip()
        behind = int(behind_raw or 0)
        if behind == 0:
            return {"available": False, "reason": "Aktuell"}
        message = _git("log", "-1", "--format=%s", "origin/main").stdout.strip()
        date = _git("log", "-1", "--format=%cs", "origin/main").stdout.strip()
        return {
            "available": True,
            "behind": behind,
            "message": message,
            "date": date,
        }
    except (subprocess.TimeoutExpired, OSError, ValueError) as exc:
        return {"available": False, "reason": f"Update-Check fehlgeschlagen: {exc}"}


def install_update() -> dict:
    """Holt den neuesten Stand (nur Fast-Forward, ueberschreibt nichts Lokales)."""
    if not is_git_repo():
        return {"ok": False, "error": "Kein Git-Repository."}
    try:
        pull = _git("pull", "--ff-only", "origin", "main", timeout=60)
        if pull.returncode != 0:
            return {
                "ok": False,
                "error": "Update konnte nicht angewendet werden (lokale Änderungen?). "
                         + pull.stderr.strip()[:300],
            }
        return {"ok": True, "output": pull.stdout.strip()[:300], "restart_required": True}
    except (subprocess.TimeoutExpired, OSError) as exc:
        return {"ok": False, "error": f"Update fehlgeschlagen: {exc}"}
