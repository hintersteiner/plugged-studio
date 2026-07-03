"""SQLite-Schicht: Schema, Verbindung, kleine Query-Helfer."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS producer (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    name_normalized TEXT NOT NULL UNIQUE,
    reachout_score INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'neu',   -- neu | angeschrieben | geantwortet | deal
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS contact (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    producer_id INTEGER NOT NULL REFERENCES producer(id) ON DELETE CASCADE,
    channel TEXT NOT NULL,        -- instagram | twitter | website | soundcloud | email | tiktok | youtube
    handle_or_url TEXT NOT NULL,
    confidence TEXT NOT NULL DEFAULT 'unsicher',  -- sicher | wahrscheinlich | unsicher
    is_primary INTEGER NOT NULL DEFAULT 0,
    UNIQUE(producer_id, channel, handle_or_url)
);

CREATE TABLE IF NOT EXISTS credit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    producer_id INTEGER NOT NULL REFERENCES producer(id) ON DELETE CASCADE,
    source TEXT NOT NULL,         -- genius | youtube | spotify | soundcloud
    artist TEXT NOT NULL DEFAULT '',
    album TEXT NOT NULL DEFAULT '',
    song TEXT NOT NULL DEFAULT '',
    role TEXT NOT NULL DEFAULT 'haupt',  -- haupt | co | additional | mixing
    year INTEGER,
    source_url TEXT NOT NULL DEFAULT '',
    UNIQUE(producer_id, source, artist, song, role)
);

CREATE TABLE IF NOT EXISTS message (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    producer_id INTEGER NOT NULL REFERENCES producer(id) ON DELETE CASCADE,
    draft TEXT NOT NULL,
    personalized INTEGER NOT NULL DEFAULT 0,
    sent_at TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS scan (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    type TEXT NOT NULL,           -- genius_artist | genius_album | youtube
    query TEXT NOT NULL,
    created_at TEXT NOT NULL,
    result_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS setting (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_contact_producer ON contact(producer_id);
CREATE INDEX IF NOT EXISTS idx_credit_producer ON credit(producer_id);
CREATE INDEX IF NOT EXISTS idx_credit_artist ON credit(artist);
CREATE INDEX IF NOT EXISTS idx_message_producer ON message(producer_id);
"""

DEFAULT_TEMPLATE = (
    "Hey {name}! Deine Produktion auf „{song}“ von {artist} ist stark. "
    "Ich bin selbst Artist und suche genau diesen Sound – hättest du Interesse an einer Zusammenarbeit? "
    "Kann dir gern Referenzen schicken."
)

_conn: sqlite3.Connection | None = None
_db_path: str | None = None


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_conn(db_path: str) -> sqlite3.Connection:
    global _conn, _db_path
    if _conn is None or _db_path != db_path:
        if _conn is not None:
            _conn.close()
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        _conn = sqlite3.connect(db_path, check_same_thread=False)
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.execute("PRAGMA foreign_keys=ON")
        _conn.executescript(SCHEMA)
        _conn.execute(
            "INSERT OR IGNORE INTO setting(key, value) VALUES('dm_template', ?)",
            (DEFAULT_TEMPLATE,),
        )
        _conn.commit()
        _db_path = db_path
    return _conn


def rows_to_dicts(rows) -> list[dict]:
    return [dict(r) for r in rows]


def get_setting(conn: sqlite3.Connection, key: str, default: str = "") -> str:
    row = conn.execute("SELECT value FROM setting WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO setting(key, value) VALUES(?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, value),
    )
    conn.commit()
