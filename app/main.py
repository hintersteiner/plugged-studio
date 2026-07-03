"""Plugged Studio -- lokaler FastAPI-Server (Producer Discovery & Outreach)."""
from __future__ import annotations

import csv
import io
import shutil
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import ai, config, database, merge, scoring, updater
from .jobs import manager as jobs
from .sources import enrich, genius, youtube

app = FastAPI(title="Plugged Studio", docs_url=None, redoc_url=None)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


def db():
    return database.get_conn(config.load_config()["db_path"])


# ---------------------------------------------------------------- Einstellungen

class ConfigUpdate(BaseModel):
    genius_token: str | None = None
    youtube_api_key: str | None = None
    anthropic_api_key: str | None = None
    db_path: str | None = None
    youtube_months_back: int | None = None
    youtube_min_views: int | None = None
    include_mixing_credits: bool | None = None


@app.get("/api/config")
def get_config():
    return config.load_config()


@app.put("/api/config")
def put_config(update: ConfigUpdate):
    return config.save_config(update.model_dump(exclude_none=True))


@app.get("/api/template")
def get_template():
    return {"template": database.get_setting(db(), "dm_template", database.DEFAULT_TEMPLATE)}


class TemplateUpdate(BaseModel):
    template: str


@app.put("/api/template")
def put_template(update: TemplateUpdate):
    database.set_setting(db(), "dm_template", update.template)
    return {"template": update.template}


# ---------------------------------------------------------------- Genius-Suche

@app.get("/api/genius/artists")
async def genius_artist_search(q: str):
    client = genius.GeniusClient(config.load_config()["genius_token"])
    try:
        return await client.search_artists(q)
    finally:
        await client.close()


@app.get("/api/genius/albums")
async def genius_album_search(q: str):
    client = genius.GeniusClient(config.load_config()["genius_token"])
    try:
        return await client.search_albums(q)
    finally:
        await client.close()


# ---------------------------------------------------------------- Scans / Jobs

class ScanRequest(BaseModel):
    type: str                      # genius_artist | genius_album | youtube
    query: str = ""                # Anzeigename fuer den Verlauf
    artist_id: int | None = None
    album_id: int | None = None
    song_count: int = 20
    keyword: str = ""
    max_results: int = 40


@app.post("/api/scans")
async def start_scan(req: ScanRequest):
    cfg = config.load_config()

    if req.type == "genius_artist":
        if not req.artist_id:
            raise HTTPException(400, "artist_id fehlt")
        count = max(5, min(50, req.song_count))
        job = jobs.start("genius_artist", req.query, lambda j: genius.scan_artist(
            cfg["genius_token"], req.artist_id, count,
            cfg["include_mixing_credits"], j.report))
    elif req.type == "genius_album":
        if not req.album_id:
            raise HTTPException(400, "album_id fehlt")
        job = jobs.start("genius_album", req.query, lambda j: genius.scan_album(
            cfg["genius_token"], req.album_id, cfg["include_mixing_credits"], j.report))
    elif req.type == "youtube":
        if not req.keyword.strip():
            raise HTTPException(400, "Suchbegriff fehlt")
        job = jobs.start("youtube", req.keyword, lambda j: youtube.scan_type_beats(
            cfg["youtube_api_key"], req.keyword, cfg["youtube_months_back"],
            cfg["youtube_min_views"], max(5, min(100, req.max_results)), j.report))
    else:
        raise HTTPException(400, f"Unbekannter Scan-Typ: {req.type}")
    return job.to_dict()


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(404, "Job nicht gefunden")
    return job.to_dict()


class ImportRequest(BaseModel):
    indices: list[int] | None = None   # None = alle uebernehmen


@app.post("/api/jobs/{job_id}/import")
def import_job(job_id: str, req: ImportRequest):
    job = jobs.get(job_id)
    if not job or job.status != "fertig" or not isinstance(job.result, list):
        raise HTTPException(400, "Job ist nicht fertig oder hat kein Ergebnis")
    items = job.result
    if req.indices is not None:
        items = [items[i] for i in req.indices if 0 <= i < len(items)]
    conn = db()
    counts = merge.import_preview_items(conn, items)
    conn.execute(
        "INSERT INTO scan(type, query, created_at, result_count) VALUES(?,?,?,?)",
        (job.type, job.query, database.now(), len(items)),
    )
    conn.commit()
    scoring.recompute_all(conn)
    return counts


@app.get("/api/scans")
def scan_history():
    return database.rows_to_dicts(
        db().execute("SELECT * FROM scan ORDER BY id DESC LIMIT 50"))


# ---------------------------------------------------------------- Producer-CRM

_PRODUCER_BASE_SQL = """
SELECT p.*,
  (SELECT handle_or_url FROM contact c WHERE c.producer_id=p.id AND c.channel='instagram'
     ORDER BY CASE c.confidence WHEN 'sicher' THEN 0 WHEN 'wahrscheinlich' THEN 1 ELSE 2 END LIMIT 1) AS instagram,
  (SELECT confidence FROM contact c WHERE c.producer_id=p.id AND c.channel='instagram'
     ORDER BY CASE c.confidence WHEN 'sicher' THEN 0 WHEN 'wahrscheinlich' THEN 1 ELSE 2 END LIMIT 1) AS instagram_confidence,
  (SELECT COUNT(*) FROM credit cr WHERE cr.producer_id=p.id) AS credit_count,
  (SELECT COUNT(*) FROM contact c WHERE c.producer_id=p.id) AS contact_count,
  (SELECT GROUP_CONCAT(DISTINCT artist) FROM credit cr WHERE cr.producer_id=p.id AND artist != '') AS artists,
  (SELECT GROUP_CONCAT(DISTINCT source) FROM credit cr WHERE cr.producer_id=p.id) AS sources,
  EXISTS(SELECT 1 FROM contact c WHERE c.producer_id=p.id
         AND c.confidence IN ('sicher','wahrscheinlich')) AS ready
FROM producer p
"""


@app.get("/api/producers")
def list_producers(
    search: str = "", status: str = "", artist: str = "",
    source: str = "", ready: bool = False, sort: str = "score",
):
    where, params = [], []
    if search:
        where.append("p.name LIKE ?")
        params.append(f"%{search}%")
    if status:
        where.append("p.status = ?")
        params.append(status)
    if artist:
        where.append("EXISTS(SELECT 1 FROM credit cr WHERE cr.producer_id=p.id AND cr.artist=?)")
        params.append(artist)
    if source:
        where.append("EXISTS(SELECT 1 FROM credit cr WHERE cr.producer_id=p.id AND cr.source=?)")
        params.append(source)
    if ready:
        where.append("EXISTS(SELECT 1 FROM contact c WHERE c.producer_id=p.id "
                     "AND c.confidence IN ('sicher','wahrscheinlich'))")
    order = {
        "score": "p.reachout_score DESC, p.name",
        "name": "p.name COLLATE NOCASE",
        "neueste": "p.created_at DESC",
        "credits": "credit_count DESC",
    }.get(sort, "p.reachout_score DESC, p.name")
    sql = _PRODUCER_BASE_SQL + (" WHERE " + " AND ".join(where) if where else "") + f" ORDER BY {order}"
    return database.rows_to_dicts(db().execute(sql, params))


@app.get("/api/producers/{pid}")
def get_producer(pid: int):
    conn = db()
    row = conn.execute(_PRODUCER_BASE_SQL + " WHERE p.id=?", (pid,)).fetchone()
    if not row:
        raise HTTPException(404, "Producer nicht gefunden")
    result = dict(row)
    result["contacts"] = database.rows_to_dicts(conn.execute(
        "SELECT * FROM contact WHERE producer_id=? "
        "ORDER BY is_primary DESC, CASE confidence WHEN 'sicher' THEN 0 "
        "WHEN 'wahrscheinlich' THEN 1 ELSE 2 END", (pid,)))
    result["credits"] = database.rows_to_dicts(conn.execute(
        "SELECT * FROM credit WHERE producer_id=? ORDER BY year DESC, artist", (pid,)))
    result["messages"] = database.rows_to_dicts(conn.execute(
        "SELECT * FROM message WHERE producer_id=? ORDER BY id DESC", (pid,)))
    return result


class ProducerUpdate(BaseModel):
    status: str | None = None
    note: str | None = None
    name: str | None = None


@app.patch("/api/producers/{pid}")
def update_producer(pid: int, update: ProducerUpdate):
    conn = db()
    if update.status is not None:
        if update.status not in ("neu", "angeschrieben", "geantwortet", "deal"):
            raise HTTPException(400, "Ungueltiger Status")
        conn.execute("UPDATE producer SET status=?, updated_at=? WHERE id=?",
                     (update.status, database.now(), pid))
    if update.note is not None:
        conn.execute("UPDATE producer SET note=?, updated_at=? WHERE id=?",
                     (update.note, database.now(), pid))
    if update.name is not None and update.name.strip():
        conn.execute("UPDATE producer SET name=?, updated_at=? WHERE id=?",
                     (update.name.strip(), database.now(), pid))
    conn.commit()
    return get_producer(pid)


@app.delete("/api/producers/{pid}")
def delete_producer(pid: int):
    conn = db()
    conn.execute("DELETE FROM producer WHERE id=?", (pid,))
    conn.commit()
    return {"ok": True}


class ContactCreate(BaseModel):
    channel: str
    handle_or_url: str
    confidence: str = "sicher"    # manuell angelegt = User weiss es


@app.post("/api/producers/{pid}/contacts")
def add_contact(pid: int, c: ContactCreate):
    conn = db()
    merge.add_contact(conn, pid, c.channel, c.handle_or_url, c.confidence)
    conn.commit()
    scoring.recompute_producer(conn, pid)
    conn.commit()
    return get_producer(pid)


@app.delete("/api/contacts/{cid}")
def delete_contact(cid: int):
    conn = db()
    row = conn.execute("SELECT producer_id FROM contact WHERE id=?", (cid,)).fetchone()
    conn.execute("DELETE FROM contact WHERE id=?", (cid,))
    conn.commit()
    if row:
        scoring.recompute_producer(conn, row["producer_id"])
        conn.commit()
    return {"ok": True}


# ---------------------------------------------------------------- Anreicherung

@app.post("/api/producers/{pid}/enrich")
async def enrich_producer(pid: int):
    conn = db()
    producer = conn.execute("SELECT * FROM producer WHERE id=?", (pid,)).fetchone()
    if not producer:
        raise HTTPException(404, "Producer nicht gefunden")
    artists = [r["artist"] for r in conn.execute(
        "SELECT DISTINCT artist FROM credit WHERE producer_id=? AND artist != ''", (pid,))]
    found = await enrich.find_instagram(producer["name"], artists)
    if found:
        merge.add_contact(conn, pid, "instagram", found["handle"], found["confidence"])
        conn.commit()
        scoring.recompute_producer(conn, pid)
        conn.commit()
    return {"found": found, "producer": get_producer(pid)}


@app.post("/api/enrich-all")
async def enrich_all():
    """Hintergrund-Job: alle Producer ohne Instagram anreichern."""
    conn = db()
    targets = database.rows_to_dicts(conn.execute(
        "SELECT p.id, p.name FROM producer p WHERE NOT EXISTS("
        "SELECT 1 FROM contact c WHERE c.producer_id=p.id AND c.channel='instagram')"))

    async def run(job):
        import asyncio
        found_count = 0
        for i, t in enumerate(targets):
            job.report(i + 1, len(targets), f"Suche Instagram: {t['name']}")
            artists = [r["artist"] for r in conn.execute(
                "SELECT DISTINCT artist FROM credit WHERE producer_id=? AND artist != ''",
                (t["id"],))]
            result = await enrich.find_instagram(t["name"], artists)
            if result:
                merge.add_contact(conn, t["id"], "instagram", result["handle"], result["confidence"])
                scoring.recompute_producer(conn, t["id"])
                conn.commit()
                found_count += 1
            await asyncio.sleep(1.5)   # defensiv: Rate-Limit der Websuche respektieren
        return {"durchsucht": len(targets), "gefunden": found_count}

    job = jobs.start("enrich", f"{len(targets)} Producer", run)
    return job.to_dict()


# ---------------------------------------------------------------- DM-Werkzeug

class MessageRequest(BaseModel):
    personalized: bool = False


@app.post("/api/producers/{pid}/message")
async def create_message(pid: int, req: MessageRequest):
    conn = db()
    producer = get_producer(pid)
    template = database.get_setting(conn, "dm_template", database.DEFAULT_TEMPLATE)
    if req.personalized:
        api_key = config.load_config()["anthropic_api_key"]
        if not api_key:
            raise HTTPException(400, "Kein Anthropic-API-Key hinterlegt (Einstellungen).")
        try:
            draft = await ai.personalize(api_key, producer, template)
        except RuntimeError as exc:
            raise HTTPException(502, str(exc))
    else:
        draft = ai.fill_template(template, producer)
    cur = conn.execute(
        "INSERT INTO message(producer_id, draft, personalized, created_at) VALUES(?,?,?,?)",
        (pid, draft, int(req.personalized), database.now()))
    conn.commit()
    return {"id": cur.lastrowid, "draft": draft, "personalized": req.personalized}


@app.post("/api/messages/{mid}/sent")
def mark_sent(mid: int):
    conn = db()
    row = conn.execute("SELECT producer_id FROM message WHERE id=?", (mid,)).fetchone()
    if not row:
        raise HTTPException(404, "Nachricht nicht gefunden")
    conn.execute("UPDATE message SET sent_at=? WHERE id=?", (database.now(), mid))
    conn.execute(
        "UPDATE producer SET status='angeschrieben', updated_at=? WHERE id=? AND status='neu'",
        (database.now(), row["producer_id"]))
    conn.commit()
    return {"ok": True}


# ---------------------------------------------------------------- Analytics

@app.get("/api/artists")
def list_artists():
    return [r["artist"] for r in db().execute(
        "SELECT DISTINCT artist FROM credit WHERE artist != '' ORDER BY artist COLLATE NOCASE")]


@app.get("/api/analytics")
def analytics():
    conn = db()
    by_status = {r["status"]: r["n"] for r in conn.execute(
        "SELECT status, COUNT(*) n FROM producer GROUP BY status")}
    total = sum(by_status.values())
    contacted = by_status.get("angeschrieben", 0) + by_status.get("geantwortet", 0) + by_status.get("deal", 0)
    replied = by_status.get("geantwortet", 0) + by_status.get("deal", 0)
    ready = conn.execute(
        "SELECT COUNT(*) n FROM producer p WHERE EXISTS(SELECT 1 FROM contact c "
        "WHERE c.producer_id=p.id AND c.confidence IN ('sicher','wahrscheinlich'))").fetchone()["n"]
    by_source = {r["source"]: r["n"] for r in conn.execute(
        "SELECT source, COUNT(DISTINCT producer_id) n FROM credit GROUP BY source")}
    timeline = database.rows_to_dicts(conn.execute(
        "SELECT substr(created_at, 1, 10) AS tag, COUNT(*) n FROM producer "
        "GROUP BY tag ORDER BY tag DESC LIMIT 30"))
    return {
        "producer_gesamt": total,
        "ready_to_contact": ready,
        "kontaktiert": contacted,
        "antwortquote": round(replied / contacted * 100, 1) if contacted else 0.0,
        "deals": by_status.get("deal", 0),
        "nach_status": by_status,
        "nach_quelle": by_source,
        "verlauf": list(reversed(timeline)),
    }


# ---------------------------------------------------------------- Export / Backup

@app.get("/api/export")
def export_data(format: str = "csv"):
    conn = db()
    producers = list_producers()
    stamp = datetime.now().strftime("%Y-%m-%d")
    if format == "md":
        lines = [f"# Plugged Studio Export ({stamp})", "",
                 "| Name | Score | Status | Instagram | Artists | Credits |",
                 "|---|---|---|---|---|---|"]
        for p in producers:
            lines.append(
                f"| {p['name']} | {p['reachout_score']} | {p['status']} "
                f"| {p['instagram'] or ''} | {(p['artists'] or '').replace(',', ', ')} "
                f"| {p['credit_count']} |")
        return PlainTextResponse(
            "\n".join(lines), media_type="text/markdown",
            headers={"Content-Disposition": f"attachment; filename=plugged-export-{stamp}.md"})

    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";")
    writer.writerow(["Name", "Reachout-Score", "Status", "Instagram", "Instagram-Confidence",
                     "Artists", "Credits", "Quellen", "Notiz"])
    for p in producers:
        writer.writerow([p["name"], p["reachout_score"], p["status"], p["instagram"] or "",
                         p["instagram_confidence"] or "", p["artists"] or "",
                         p["credit_count"], p["sources"] or "", p["note"]])
    return Response(
        buf.getvalue().encode("utf-8-sig"), media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=plugged-export-{stamp}.csv"})


@app.post("/api/backup")
def backup_db():
    cfg = config.load_config()
    src = Path(cfg["db_path"])
    if not src.exists():
        raise HTTPException(404, "Datenbank-Datei nicht gefunden")
    conn = db()
    conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    dest = src.with_name(f"plugged-backup-{datetime.now().strftime('%Y%m%d-%H%M%S')}.db")
    shutil.copy2(src, dest)
    return {"backup": str(dest)}


# ---------------------------------------------------------------- Auto-Update

@app.get("/api/update/check")
def update_check():
    return updater.check_update()


@app.post("/api/update/install")
def update_install():
    result = updater.install_update()
    if not result.get("ok"):
        raise HTTPException(500, result.get("error", "Update fehlgeschlagen"))
    return result


# ---------------------------------------------------------------- Static Frontend

app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")
