"""Konfiguration: liegt unter ~/PluggedStudio/config.json, nicht im Code."""
from __future__ import annotations

import json
from pathlib import Path

DATA_DIR = Path.home() / "PluggedStudio"
CONFIG_PATH = DATA_DIR / "config.json"

DEFAULTS = {
    # API Tokens (alle optional -- ohne Token greifen Scraping-Fallbacks)
    "genius_token": "",        # kostenlos: https://genius.com/api-clients
    "youtube_api_key": "",     # Google Cloud Console, YouTube Data API v3
    "anthropic_api_key": "",   # fuer AI-personalisierte DMs (optional)
    # Speicherort der Datenbank
    "db_path": str(DATA_DIR / "plugged.db"),
    # Scan-Verhalten
    "youtube_months_back": 12,
    "youtube_min_views": 0,
    "include_mixing_credits": False,
}


def ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def load_config() -> dict:
    ensure_data_dir()
    cfg = dict(DEFAULTS)
    if CONFIG_PATH.exists():
        try:
            cfg.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, OSError):
            pass
    return cfg


def save_config(updates: dict) -> dict:
    cfg = load_config()
    for key in DEFAULTS:
        if key in updates and updates[key] is not None:
            cfg[key] = updates[key]
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    return cfg
