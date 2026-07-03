"""Extraktion von Social-Handles aus freiem Text (Video-Beschreibungen, Bios)."""
from __future__ import annotations

import re

_IG_URL = re.compile(r"(?:https?://)?(?:www\.)?instagr(?:am\.com|\.am)/([A-Za-z0-9._]{2,30})", re.I)
_IG_TEXT = re.compile(r"(?:^|\s)(?:ig|insta|instagram)\s*[:\-@]\s*@?([A-Za-z0-9._]{2,30})", re.I)
_TW_URL = re.compile(r"(?:https?://)?(?:www\.)?(?:twitter\.com|x\.com)/([A-Za-z0-9_]{2,15})", re.I)
_TT_URL = re.compile(r"(?:https?://)?(?:www\.)?tiktok\.com/@([A-Za-z0-9._]{2,24})", re.I)
_SC_URL = re.compile(r"(?:https?://)?(?:www\.)?soundcloud\.com/([A-Za-z0-9\-_]{2,40})", re.I)
_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")

_IG_BLOCKLIST = {"p", "reel", "reels", "stories", "explore", "accounts", "tv", "direct"}
_TW_BLOCKLIST = {"intent", "share", "home", "search", "hashtag", "i"}
_SC_BLOCKLIST = {"discover", "stream", "upload", "you", "search"}


def extract_socials(text: str) -> list[dict]:
    """Gibt Liste von {channel, handle_or_url} aus einem Text zurueck."""
    if not text:
        return []
    found: list[dict] = []
    seen: set[tuple[str, str]] = set()

    def add(channel: str, handle: str):
        handle = handle.strip().strip(".").lower()
        if not handle:
            return
        key = (channel, handle)
        if key not in seen:
            seen.add(key)
            found.append({"channel": channel, "handle_or_url": handle})

    for m in _IG_URL.finditer(text):
        if m.group(1).lower() not in _IG_BLOCKLIST:
            add("instagram", m.group(1))
    for m in _IG_TEXT.finditer(text):
        if m.group(1).lower() not in _IG_BLOCKLIST:
            add("instagram", m.group(1))
    for m in _TW_URL.finditer(text):
        if m.group(1).lower() not in _TW_BLOCKLIST:
            add("twitter", m.group(1))
    for m in _TT_URL.finditer(text):
        add("tiktok", m.group(1))
    for m in _SC_URL.finditer(text):
        if m.group(1).lower() not in _SC_BLOCKLIST:
            add("soundcloud", m.group(1))
    for m in _EMAIL.finditer(text):
        add("email", m.group(0))
    return found
