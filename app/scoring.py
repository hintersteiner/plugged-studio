"""Reachout-Score: Priorisierung statt roher Liste (0-100).

Gewichtung:
  - Kontaktierbarkeit (max 35): Instagram sicher 35 / wahrscheinlich 25 /
    unsicher 12, sonst bester anderer Kanal 10.
  - Credits-Menge (max 20): 4 Punkte pro Credit.
  - Aktualitaet (max 20): Credit im aktuellen/letzten Jahr 20, bis 3 Jahre 12,
    bis 5 Jahre 6.
  - Rollen-Qualitaet (max 10): mind. ein Haupt-Credit 10, sonst co/additional 5.
  - Newcomer-Faktor (max 15): 1-4 verschiedene Artists 15 (fokussiert,
    eher ansprechbar), 5-10 Artists 10, mehr 4 (etablierter Producer,
    schwerer erreichbar).
"""
from __future__ import annotations

import sqlite3
from datetime import datetime


def compute_score(contacts: list[dict], credits: list[dict]) -> int:
    score = 0

    # Kontaktierbarkeit
    insta = [c for c in contacts if c["channel"] == "instagram"]
    if insta:
        best = max(insta, key=lambda c: {"sicher": 2, "wahrscheinlich": 1}.get(c["confidence"], 0))
        score += {"sicher": 35, "wahrscheinlich": 25}.get(best["confidence"], 12)
    elif contacts:
        score += 10

    # Credits-Menge
    score += min(20, len(credits) * 4)

    # Aktualitaet
    year_now = datetime.now().year
    years = [c["year"] for c in credits if c.get("year")]
    if years:
        newest = max(years)
        if newest >= year_now - 1:
            score += 20
        elif newest >= year_now - 3:
            score += 12
        elif newest >= year_now - 5:
            score += 6

    # Rollen-Qualitaet
    roles = {c.get("role") for c in credits}
    if "haupt" in roles:
        score += 10
    elif roles & {"co", "additional"}:
        score += 5

    # Newcomer-Faktor
    artists = {c["artist"].lower() for c in credits if c.get("artist")}
    if artists:
        n = len(artists)
        score += 15 if n <= 4 else (10 if n <= 10 else 4)

    return min(100, score)


def recompute_producer(conn: sqlite3.Connection, producer_id: int) -> int:
    contacts = [dict(r) for r in conn.execute(
        "SELECT channel, confidence FROM contact WHERE producer_id=?", (producer_id,))]
    credits = [dict(r) for r in conn.execute(
        "SELECT artist, role, year FROM credit WHERE producer_id=?", (producer_id,))]
    score = compute_score(contacts, credits)
    conn.execute("UPDATE producer SET reachout_score=? WHERE id=?", (score, producer_id))
    return score


def recompute_all(conn: sqlite3.Connection) -> None:
    ids = [r["id"] for r in conn.execute("SELECT id FROM producer")]
    for pid in ids:
        recompute_producer(conn, pid)
    conn.commit()
