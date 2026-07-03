"""Duplikat-Zusammenfuehrung: derselbe Producer aus mehreren Quellen wird ein Eintrag.

Merge-Schluessel ist der normalisierte Name. Contacts und Credits werden per
UNIQUE-Constraint dedupliziert, ein hoeheres Confidence-Level gewinnt.
"""
from __future__ import annotations

import re
import sqlite3
import unicodedata

from . import database

CONFIDENCE_RANK = {"unsicher": 0, "wahrscheinlich": 1, "sicher": 2}

# Anhaengsel, die auf Genius/YouTube oft am Producer-Namen kleben
_STRIP_PATTERNS = [
    r"\(.*?\)",              # Klammerzusaetze
    r"\bprod(\.|uced)?\s*(by)?\b",
    r"\bbeats?\b$",
    r"\bofficial\b",
    r"\bmusic\b$",
    r"\btv\b$",
]


def normalize_name(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    s = s.lower()
    for pat in _STRIP_PATTERNS:
        s = re.sub(pat, " ", s)
    s = re.sub(r"[^a-z0-9]+", "", s)
    return s or re.sub(r"\s+", "", name.lower())


def upsert_producer(conn: sqlite3.Connection, name: str) -> int:
    norm = normalize_name(name)
    row = conn.execute("SELECT id FROM producer WHERE name_normalized=?", (norm,)).fetchone()
    if row:
        return row["id"]
    ts = database.now()
    cur = conn.execute(
        "INSERT INTO producer(name, name_normalized, created_at, updated_at) VALUES(?,?,?,?)",
        (name.strip(), norm, ts, ts),
    )
    return cur.lastrowid


def add_contact(
    conn: sqlite3.Connection,
    producer_id: int,
    channel: str,
    handle_or_url: str,
    confidence: str = "unsicher",
) -> None:
    handle_or_url = handle_or_url.strip()
    if not handle_or_url:
        return
    existing = conn.execute(
        "SELECT id, confidence FROM contact WHERE producer_id=? AND channel=? AND handle_or_url=?",
        (producer_id, channel, handle_or_url),
    ).fetchone()
    if existing:
        if CONFIDENCE_RANK.get(confidence, 0) > CONFIDENCE_RANK.get(existing["confidence"], 0):
            conn.execute("UPDATE contact SET confidence=? WHERE id=?", (confidence, existing["id"]))
        return
    conn.execute(
        "INSERT INTO contact(producer_id, channel, handle_or_url, confidence) VALUES(?,?,?,?)",
        (producer_id, channel, handle_or_url, confidence),
    )
    _ensure_primary(conn, producer_id)


# Fallback-Kette: kein Fund geht verloren, aber Instagram zuerst
_CHANNEL_PRIORITY = ["instagram", "twitter", "website", "soundcloud", "email", "tiktok", "youtube"]


def _ensure_primary(conn: sqlite3.Connection, producer_id: int) -> None:
    contacts = conn.execute(
        "SELECT id, channel, confidence FROM contact WHERE producer_id=?", (producer_id,)
    ).fetchall()
    if not contacts:
        return

    def sort_key(c):
        try:
            chan = _CHANNEL_PRIORITY.index(c["channel"])
        except ValueError:
            chan = len(_CHANNEL_PRIORITY)
        return (chan, -CONFIDENCE_RANK.get(c["confidence"], 0))

    best = min(contacts, key=sort_key)
    conn.execute("UPDATE contact SET is_primary=0 WHERE producer_id=?", (producer_id,))
    conn.execute("UPDATE contact SET is_primary=1 WHERE id=?", (best["id"],))


def add_credit(
    conn: sqlite3.Connection,
    producer_id: int,
    source: str,
    artist: str = "",
    album: str = "",
    song: str = "",
    role: str = "haupt",
    year: int | None = None,
    source_url: str = "",
) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO credit(producer_id, source, artist, album, song, role, year, source_url) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (producer_id, source, artist.strip(), album.strip(), song.strip(), role, year, source_url),
    )


def import_preview_items(conn: sqlite3.Connection, items: list[dict]) -> dict:
    """Speichert Scan-Vorschau-Eintraege in die DB. Gibt Zaehler zurueck."""
    imported, merged = 0, 0
    for item in items:
        norm = normalize_name(item["name"])
        existed = conn.execute(
            "SELECT 1 FROM producer WHERE name_normalized=?", (norm,)
        ).fetchone() is not None
        pid = upsert_producer(conn, item["name"])
        for c in item.get("contacts", []):
            add_contact(conn, pid, c["channel"], c["handle_or_url"], c.get("confidence", "unsicher"))
        for cr in item.get("credits", []):
            add_credit(
                conn, pid, cr.get("source", "genius"),
                artist=cr.get("artist", ""), album=cr.get("album", ""),
                song=cr.get("song", ""), role=cr.get("role", "haupt"),
                year=cr.get("year"), source_url=cr.get("source_url", ""),
            )
        conn.execute("UPDATE producer SET updated_at=? WHERE id=?", (database.now(), pid))
        merged += 1 if existed else 0
        imported += 0 if existed else 1
    conn.commit()
    return {"neu": imported, "zusammengefuehrt": merged}
