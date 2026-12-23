from __future__ import annotations

import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = BASE_DIR / os.environ.get("NASTAVNIK_DB_PATH", "nastavnik.db")

def _load_secret_key() -> str:
    env_key = os.environ.get("NASTAVNIK_SECRET_KEY", "").strip()
    if env_key:
        return env_key
    return secrets.token_hex(32)

SECRET_KEY = _load_secret_key()
SESSION_COOKIE_NAME = "nastavnik_session"
SESSION_MAX_AGE = 60 * 60 * 24 * 7
APP_TITLE = "НаставникПро"
APP_VERSION = "1.0.0"
