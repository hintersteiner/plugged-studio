"""YouTube "Type Beats"-Scanner.

Bevorzugt die YouTube Data API v3 (kostenloses Kontingent). Ohne API-Key
faellt der Scanner auf das Parsen der Suchergebnis-Seite zurueck (fragil,
klar gekapselt in _scrape_*). Instagram-Handles werden aus Video-Beschreibung
und Kanal-Beschreibung extrahiert.
"""
from __future__ import annotations

import asyncio
import json
import re
from datetime import datetime, timedelta, timezone
from typing import Callable

import httpx

from .extract import extract_socials

API_BASE = "https://www.googleapis.com/youtube/v3"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"


async def scan_type_beats(
    api_key: str, query: str, months_back: int, min_views: int, max_results: int,
    progress: Callable[[int, int, str], None],
) -> list[dict]:
    async with httpx.AsyncClient(timeout=25, headers={"User-Agent": UA}, follow_redirects=True) as http:
        if api_key.strip():
            videos = await _api_search(http, api_key.strip(), query, months_back, max_results, progress)
        else:
            videos = await _scrape_search(http, query, months_back, max_results, progress)

        producers: dict[str, dict] = {}
        total = len(videos)
        for i, v in enumerate(videos):
            progress(i + 1, total, f"Auswertung: {v['channel_title']}")
            if min_views and v.get("views", 0) < min_views:
                continue
            key = v["channel_id"] or v["channel_title"].lower()
            slot = producers.setdefault(key, {
                "name": v["channel_title"],
                "image_url": "",
                "credits": [],
                "contacts": [],
                "_texts": [],
            })
            slot["credits"].append({
                "source": "youtube",
                "artist": _artist_from_query(query),
                "album": "",
                "song": v["title"],
                "role": "haupt",
                "year": v.get("year"),
                "source_url": f"https://www.youtube.com/watch?v={v['video_id']}",
            })
            slot["_texts"].append(v.get("description", ""))
            if v.get("channel_id"):
                slot["youtube_url"] = f"https://www.youtube.com/channel/{v['channel_id']}"

        # Kanal-Beschreibungen nachladen (nur API-Modus, spart Quota-schonend Handles)
        if api_key.strip():
            await _fetch_channel_descriptions(http, api_key.strip(), producers)

        out = []
        for p in producers.values():
            texts = "\n".join(p.pop("_texts", []))
            # Aus Beschreibungstext extrahiert => "wahrscheinlich"
            for s in extract_socials(texts):
                p["contacts"].append({**s, "confidence": "wahrscheinlich"})
            if p.get("youtube_url"):
                p["contacts"].append({
                    "channel": "youtube", "handle_or_url": p.pop("youtube_url"),
                    "confidence": "sicher",
                })
            # Duplikate innerhalb des Eintrags entfernen
            seen, dedup = set(), []
            for c in p["contacts"]:
                k = (c["channel"], c["handle_or_url"])
                if k not in seen:
                    seen.add(k)
                    dedup.append(c)
            p["contacts"] = dedup
            out.append(p)
        return out


def _artist_from_query(query: str) -> str:
    """'gunna type beat' -> 'Gunna' als Artist-Bezug fuer die Gruppierung."""
    m = re.match(r"^(.*?)\s+type\s+beat", query, re.I)
    return m.group(1).strip().title() if m else ""


# ---------- Offizielle API ----------

async def _api_search(http, api_key, query, months_back, max_results, progress) -> list[dict]:
    published_after = (datetime.now(timezone.utc) - timedelta(days=30 * months_back)) \
        .isoformat(timespec="seconds").replace("+00:00", "Z")
    videos, page_token = [], None
    progress(0, max_results, "YouTube-Suche (API) ...")
    while len(videos) < max_results:
        params = {
            "part": "snippet", "q": query, "type": "video",
            "maxResults": min(50, max_results - len(videos)),
            "publishedAfter": published_after, "key": api_key,
        }
        if page_token:
            params["pageToken"] = page_token
        r = await http.get(f"{API_BASE}/search", params=params)
        r.raise_for_status()
        data = r.json()
        ids = [it["id"]["videoId"] for it in data.get("items", []) if it.get("id", {}).get("videoId")]
        if ids:
            vr = await http.get(f"{API_BASE}/videos", params={
                "part": "snippet,statistics", "id": ",".join(ids), "key": api_key,
            })
            vr.raise_for_status()
            for it in vr.json().get("items", []):
                sn, st = it.get("snippet", {}), it.get("statistics", {})
                videos.append({
                    "video_id": it["id"],
                    "title": sn.get("title", ""),
                    "description": sn.get("description", ""),
                    "channel_id": sn.get("channelId", ""),
                    "channel_title": sn.get("channelTitle", ""),
                    "views": int(st.get("viewCount", 0) or 0),
                    "year": int(sn.get("publishedAt", "0000")[:4] or 0) or None,
                })
        page_token = data.get("nextPageToken")
        if not page_token:
            break
    return videos[:max_results]


async def _fetch_channel_descriptions(http, api_key, producers: dict) -> None:
    """Kanal-Bios enthalten oft die Instagram-Handles."""
    ids = [k for k in producers if k.startswith("UC")]
    for i in range(0, len(ids), 50):
        try:
            r = await http.get(f"{API_BASE}/channels", params={
                "part": "snippet", "id": ",".join(ids[i:i + 50]), "key": api_key,
            })
            r.raise_for_status()
            for it in r.json().get("items", []):
                cid = it["id"]
                if cid in producers:
                    producers[cid]["_texts"].append(it.get("snippet", {}).get("description", ""))
                    thumb = (it.get("snippet", {}).get("thumbnails", {}).get("default") or {}).get("url", "")
                    producers[cid]["image_url"] = thumb
        except httpx.HTTPError:
            continue


# ---------- Scraping-Fallback (fragil) ----------

_YT_INITIAL = re.compile(r"var ytInitialData = ({.*?});</script>", re.S)
_SHORT_DESC = re.compile(r'"shortDescription":"((?:[^"\\]|\\.)*)"')


async def _scrape_search(http, query, months_back, max_results, progress) -> list[dict]:
    # sp=EgIIBQ== filtert auf "dieses Jahr"; fuer 12 Monate der naechstbeste Filter
    progress(0, max_results, "YouTube-Suche (Scraping-Fallback) ...")
    r = await http.get("https://www.youtube.com/results", params={
        "search_query": query, "sp": "EgIIBQ%3D%3D" if months_back <= 12 else "",
        "hl": "en", "gl": "US",
    })
    r.raise_for_status()
    m = _YT_INITIAL.search(r.text)
    if not m:
        raise RuntimeError("YouTube-Suchseite konnte nicht geparst werden (Layout geaendert?). "
                           "Bitte YouTube API-Key in den Einstellungen hinterlegen.")
    data = json.loads(m.group(1))
    videos = []
    for item in _walk_video_renderers(data):
        vid = item.get("videoId")
        title = "".join(run.get("text", "") for run in item.get("title", {}).get("runs", []))
        owner = item.get("ownerText", {}).get("runs", [{}])[0]
        channel_id = ((owner.get("navigationEndpoint") or {}).get("browseEndpoint") or {}).get("browseId", "")
        if vid and title:
            videos.append({
                "video_id": vid, "title": title, "description": "",
                "channel_id": channel_id, "channel_title": owner.get("text", ""),
                "views": 0, "year": None,
            })
        if len(videos) >= max_results:
            break

    # Beschreibungen von den Watch-Seiten holen (begrenzt, um Blocking zu vermeiden)
    sem = asyncio.Semaphore(4)

    async def fetch_desc(i: int, v: dict):
        async with sem:
            progress(i + 1, len(videos), f"Lade Beschreibung: {v['title'][:40]}")
            try:
                wr = await http.get(f"https://www.youtube.com/watch?v={v['video_id']}", params={"hl": "en"})
                dm = _SHORT_DESC.search(wr.text)
                if dm:
                    v["description"] = dm.group(1).encode().decode("unicode_escape", errors="ignore")
            except httpx.HTTPError:
                pass

    await asyncio.gather(*(fetch_desc(i, v) for i, v in enumerate(videos[:30])))
    return videos


def _walk_video_renderers(node):
    """Rekursiv alle videoRenderer-Objekte aus ytInitialData einsammeln."""
    if isinstance(node, dict):
        if "videoRenderer" in node:
            yield node["videoRenderer"]
        for v in node.values():
            yield from _walk_video_renderers(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk_video_renderers(v)
