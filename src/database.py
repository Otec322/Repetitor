"""Слой работы с базой данных SQLite для «НаставникПро»."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from . import config

SCHEMA_FILE = Path(__file__).resolve().parent / "schema.sql"


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    target = Path(db_path or config.DATABASE_PATH)
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


@contextmanager
def db_session(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    sql = SCHEMA_FILE.read_text(encoding="utf-8")
    with db_session(db_path) as conn:
        conn.executescript(sql)


def create_notification(
    conn: sqlite3.Connection,
    user_id: int,
    title: str,
    body: str,
    link_url: str = "",
) -> None:
    conn.execute(
        "INSERT INTO notifications(user_id, title, body, link_url) VALUES (?, ?, ?, ?)",
        (user_id, title, body, link_url),
    )
