"""Genius-Quelle: Artist-Scanner und Album-Scanner.

Bevorzugt die offizielle API (api.genius.com, kostenloser Token).
Ohne Token faellt der Client auf die oeffentliche Web-API (genius.com/api)
zurueck -- die ist inoffiziell und damit fragiler, funktioniert aber ohne
Anmeldung. Beide liefern dieselben JSON-Strukturen.
"""
from __future__ import annotations

import asyncio
from typing import Callable

import httpx

API_BASE = "https://api.genius.com"
PUBLIC_BASE = "https://genius.com/api"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) PluggedStudio/1.0"

# Rollen-Mapping von Genius custom_performances Labels auf unser Schema
_ROLE_LABELS = {
    "co-producer": "co",
    "additional production": "additional",
    "mixing engineer": "mixing",
    "mastering engineer": "mixing",
    "recording engineer": "mixing",
}


class GeniusClient:
    def __init__(self, token: str = ""):
        self.token = token.strip()
        headers = {"User-Agent": UA}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        self.http = httpx.AsyncClient(headers=headers, timeout=20, follow_redirects=True)
        self._artist_cache: dict[int, dict] = {}
        self._sem = asyncio.Semaphore(5)

    async def close(self):
        await self.http.aclose()

    async def _get(self, path: str, params: dict | None = None) -> dict:
        """Ein Pfad, zwei Basen: offizielle API mit Token, sonst Public-Fallback."""
        base = API_BASE if self.token else PUBLIC_BASE
        async with self._sem:
            for attempt in range(3):
                try:
                    r = await self.http.get(f"{base}{path}", params=params)
                    if r.status_code == 429:
                        await asyncio.sleep(2 * (attempt + 1))
                        continue
                    r.raise_for_status()
                    return r.json().get("response", {})
                except (httpx.HTTPError, ValueError):
                    if attempt == 2:
                        raise
                    await asyncio.sleep(1.5 * (attempt + 1))
        return {}

    # ---------- Suche ----------

    async def search_artists(self, query: str) -> list[dict]:
        resp = await self._get("/search", {"q": query})
        results, seen = [], set()
        for hit in resp.get("hits", []):
            artist = (hit.get("result") or {}).get("primary_artist") or {}
            if artist.get("id") and artist["id"] not in seen:
                seen.add(artist["id"])
                results.append({
                    "id": artist["id"],
                    "name": artist.get("name", ""),
                    "image_url": artist.get("image_url", ""),
                })
        return results

    async def search_albums(self, query: str) -> list[dict]:
        # Album-Suche gibt es nur auf der Public-API; mit Token nutzen wir sie trotzdem
        async with self._sem:
            r = await self.http.get(
                f"{PUBLIC_BASE}/search/album", params={"q": query},
                headers={"User-Agent": UA, "Authorization": ""},
            )
            r.raise_for_status()
            sections = r.json().get("response", {}).get("sections", [])
        albums = []
        for sec in sections:
            for hit in sec.get("hits", []):
                res = hit.get("result") or {}
                if hit.get("type") == "album" or res.get("_type") == "album":
                    albums.append({
                        "id": res.get("id"),
                        "name": res.get("name") or res.get("full_title", ""),
                        "artist": ((res.get("artist") or {}).get("name", "")),
                        "cover_url": res.get("cover_art_thumbnail_url", ""),
                    })
        return albums

    # ---------- Detail-Endpunkte ----------

    async def artist(self, artist_id: int) -> dict:
        if artist_id in self._artist_cache:
            return self._artist_cache[artist_id]
        resp = await self._get(f"/artists/{artist_id}")
        artist = resp.get("artist", {}) or {}
        self._artist_cache[artist_id] = artist
        return artist

    async def artist_songs(self, artist_id: int, limit: int) -> list[dict]:
        songs, page = [], 1
        while len(songs) < limit and page <= 10:
            resp = await self._get(
                f"/artists/{artist_id}/songs",
                {"sort": "release_date", "per_page": 50, "page": page},
            )
            batch = resp.get("songs", [])
            if not batch:
                break
            # Nur Songs, auf denen der Artist wirklich Primary ist
            songs.extend(s for s in batch if (s.get("primary_artist") or {}).get("id") == artist_id)
            if resp.get("next_page") is None:
                break
            page += 1
        return songs[:limit]

    async def song(self, song_id: int) -> dict:
        resp = await self._get(f"/songs/{song_id}")
        return resp.get("song", {}) or {}

    async def album_tracks(self, album_id: int) -> list[dict]:
        # /albums/{id}/tracks existiert auf beiden Basen (offiziell undokumentiert)
        resp = await self._get(f"/albums/{album_id}/tracks", {"per_page": 50})
        return [t.get("song") or {} for t in resp.get("tracks", [])]


def _song_year(song: dict) -> int | None:
    comps = song.get("release_date_components") or {}
    return comps.get("year")


def _collect_producers_from_song(song: dict, include_mixing: bool) -> list[dict]:
    """Liest alle Producer-Rollen aus einem Song-Objekt der Genius-API."""
    out = []
    artist_name = (song.get("primary_artist") or {}).get("name", "")
    base = {
        "artist": artist_name,
        "album": ((song.get("album") or {}).get("name", "")) if song.get("album") else "",
        "song": song.get("title", ""),
        "year": _song_year(song),
        "source_url": song.get("url", ""),
    }
    for p in song.get("producer_artists") or []:
        out.append({"genius_artist": p, "role": "haupt", **base})
    for perf in song.get("custom_performances") or []:
        role = _ROLE_LABELS.get((perf.get("label") or "").lower())
        if role is None:
            continue
        if role == "mixing" and not include_mixing:
            continue
        for p in perf.get("artists") or []:
            out.append({"genius_artist": p, "role": role, **base})
    return out


async def _build_preview(
    client: GeniusClient,
    song_stubs: list[dict],
    include_mixing: bool,
    progress: Callable[[int, int, str], None],
    exclude_artist_id: int | None = None,
) -> list[dict]:
    """Laedt Song-Details + Producer-Profile und aggregiert pro Producer."""
    producers: dict[int, dict] = {}
    total = len(song_stubs)

    async def handle_song(idx: int, stub: dict):
        try:
            song = await client.song(stub["id"])
        except httpx.HTTPError:
            return
        progress(idx + 1, total, f"Scanne: {song.get('title', '?')}")
        for entry in _collect_producers_from_song(song, include_mixing):
            ga = entry["genius_artist"]
            gid = ga.get("id")
            if not gid or gid == exclude_artist_id:
                continue
            slot = producers.setdefault(gid, {
                "genius_id": gid,
                "name": ga.get("name", ""),
                "image_url": ga.get("image_url", ""),
                "credits": [],
                "contacts": [],
            })
            slot["credits"].append({
                "source": "genius",
                "artist": entry["artist"], "album": entry["album"],
                "song": entry["song"], "role": entry["role"],
                "year": entry["year"], "source_url": entry["source_url"],
            })

    await asyncio.gather(*(handle_song(i, s) for i, s in enumerate(song_stubs)))

    # Producer-Profile laden: Genius fuehrt Social-Handles direkt am Artist
    plist = list(producers.values())
    for i, p in enumerate(plist):
        progress(total, total, f"Lade Producer-Profil: {p['name']} ({i + 1}/{len(plist)})")
        try:
            artist = await client.artist(p["genius_id"])
        except httpx.HTTPError:
            artist = {}
        # Direkt am Genius-Profil hinterlegt => Confidence "sicher"
        if artist.get("instagram_name"):
            p["contacts"].append({"channel": "instagram", "handle_or_url": artist["instagram_name"].lower(), "confidence": "sicher"})
        if artist.get("twitter_name"):
            p["contacts"].append({"channel": "twitter", "handle_or_url": artist["twitter_name"].lower(), "confidence": "sicher"})
        if artist.get("url"):
            p["contacts"].append({"channel": "website", "handle_or_url": artist["url"], "confidence": "sicher"})
    return plist


async def scan_artist(
    token: str, artist_id: int, song_count: int, include_mixing: bool,
    progress: Callable[[int, int, str], None],
) -> list[dict]:
    client = GeniusClient(token)
    try:
        progress(0, song_count, "Lade Song-Liste ...")
        stubs = await client.artist_songs(artist_id, song_count)
        return await _build_preview(client, stubs, include_mixing, progress, exclude_artist_id=artist_id)
    finally:
        await client.close()


async def scan_album(
    token: str, album_id: int, include_mixing: bool,
    progress: Callable[[int, int, str], None],
) -> list[dict]:
    client = GeniusClient(token)
    try:
        progress(0, 1, "Lade Album-Tracks ...")
        tracks = await client.album_tracks(album_id)
        stubs = [t for t in tracks if t.get("id")]
        return await _build_preview(client, stubs, include_mixing, progress)
    finally:
        await client.close()
