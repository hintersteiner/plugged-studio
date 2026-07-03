"""Instagram-Anreicherung mit Confidence-Level.

Es gibt keinen sauberen offiziellen Instagram-API-Zugang. Vorgehen pro
Producer (defensiv, Trefferquote < 100% ist einkalkuliert):

1. Direkt hinterlegte Links (Genius-Profil, YouTube-Kanal) sind beim Scan
   schon erfasst -> Confidence "sicher".
2. Fehlt Instagram: gezielte Websuche ueber DuckDuckGo-HTML
   ('"<Name>" producer instagram').
3. Cross-Check: taucht Name oder ein Credit-Artist im Treffertext auf,
   gilt der Fund als "wahrscheinlich", sonst "unsicher".
"""
from __future__ import annotations

import re
from urllib.parse import unquote

import httpx

from ..merge import normalize_name

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"

_RESULT = re.compile(
    r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>.*?'
    r'(?:<a[^>]+class="result__snippet"[^>]*>(.*?)</a>)?',
    re.S,
)
_IG_PROFILE = re.compile(r"instagram\.com/([A-Za-z0-9._]{2,30})/?(?:[?\"']|$)")
_TAG = re.compile(r"<[^>]+>")
_IG_BLOCKLIST = {"p", "reel", "reels", "stories", "explore", "accounts", "tv"}


async def find_instagram(name: str, credit_artists: list[str]) -> dict | None:
    """Sucht ein Instagram-Handle per Websuche. Gibt {handle, confidence} oder None."""
    query = f'"{name}" producer instagram'
    try:
        async with httpx.AsyncClient(timeout=15, headers={"User-Agent": UA}, follow_redirects=True) as http:
            r = await http.post("https://html.duckduckgo.com/html/", data={"q": query})
            r.raise_for_status()
            html = r.text
    except httpx.HTTPError:
        return None

    name_norm = normalize_name(name)
    artists_lower = [a.lower() for a in credit_artists if a]

    best: dict | None = None
    for m in _RESULT.finditer(html):
        href = unquote(m.group(1))
        title = _TAG.sub("", m.group(2) or "")
        snippet = _TAG.sub("", m.group(3) or "")
        ig = _IG_PROFILE.search(href) or _IG_PROFILE.search(title) or _IG_PROFILE.search(snippet)
        if not ig or ig.group(1).lower() in _IG_BLOCKLIST:
            continue
        handle = ig.group(1).lower()
        text = f"{title} {snippet}".lower()

        # Cross-Check gegen Name, Handle-Aehnlichkeit und Credit-Artists
        handle_matches_name = name_norm and (name_norm in normalize_name(handle) or normalize_name(handle) in name_norm)
        name_in_text = name.lower() in text
        artist_in_text = any(a in text for a in artists_lower)

        if handle_matches_name and (name_in_text or artist_in_text):
            return {"handle": handle, "confidence": "wahrscheinlich"}
        if best is None and (handle_matches_name or name_in_text):
            best = {"handle": handle, "confidence": "unsicher"}
    return best
