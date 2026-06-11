"""Historique des générations — SQLite (stdlib), accès sérialisé par un verrou."""

import sqlite3
import threading
from pathlib import Path
from typing import Any

_LOCK = threading.Lock()

_SCHEMA = """
CREATE TABLE IF NOT EXISTS generations (
    id               TEXT PRIMARY KEY,
    created_at       TEXT NOT NULL,
    title            TEXT NOT NULL,
    filename         TEXT NOT NULL,
    voice            TEXT NOT NULL,
    speed            REAL NOT NULL,
    characters       INTEGER NOT NULL,
    duration_seconds REAL NOT NULL,
    source           TEXT NOT NULL
)
"""


def _connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    connection.execute(_SCHEMA)
    return connection


def add_generation(db_path: Path, record: dict[str, Any]) -> None:
    with _LOCK, _connect(db_path) as connection:
        connection.execute(
            """
            INSERT INTO generations
                (id, created_at, title, filename, voice, speed,
                 characters, duration_seconds, source)
            VALUES (:id, :created_at, :title, :filename, :voice, :speed,
                    :characters, :duration_seconds, :source)
            """,
            record,
        )


def list_generations(db_path: Path, limit: int = 50) -> list[dict[str, Any]]:
    with _LOCK, _connect(db_path) as connection:
        rows = connection.execute(
            "SELECT * FROM generations ORDER BY created_at DESC, id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_generation(db_path: Path, generation_id: str) -> dict[str, Any] | None:
    with _LOCK, _connect(db_path) as connection:
        row = connection.execute(
            "SELECT * FROM generations WHERE id = ?", (generation_id,)
        ).fetchone()
    return dict(row) if row else None


def delete_generation(db_path: Path, generation_id: str) -> bool:
    with _LOCK, _connect(db_path) as connection:
        cursor = connection.execute("DELETE FROM generations WHERE id = ?", (generation_id,))
    return cursor.rowcount > 0
