"""Historique des générations — SQLite (stdlib), accès sérialisé par un verrou."""

import sqlite3
import threading
from pathlib import Path
from typing import Any

_LOCK = threading.Lock()

# Statuts terminaux : un job dans cet état ne sera jamais repris.
TERMINAL_STATUSES = ("done", "error", "cancelled")

_SCHEMA = (
    """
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
    """,
    # Jobs persistés : permettent la reprise après redémarrage et le suivi de progression.
    """
    CREATE TABLE IF NOT EXISTS jobs (
        id               TEXT PRIMARY KEY,
        status           TEXT NOT NULL,
        progress         INTEGER NOT NULL DEFAULT 0,
        total_chunks     INTEGER NOT NULL DEFAULT 0,
        completed_chunks INTEGER NOT NULL DEFAULT 0,
        characters       INTEGER NOT NULL DEFAULT 0,
        voice            TEXT NOT NULL,
        speed            REAL NOT NULL,
        title            TEXT NOT NULL,
        source           TEXT NOT NULL,
        output_format    TEXT NOT NULL,
        error            TEXT,
        created_at       TEXT NOT NULL,
        updated_at       TEXT NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_generations_created ON generations(created_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)",
)

# Colonnes ajoutées après coup : appliquées par migration aux bases existantes.
_ADDED_COLUMNS = {
    "generations": {
        "kind": "TEXT NOT NULL DEFAULT 'single'",
        "chapters": "INTEGER NOT NULL DEFAULT 0",
    },
    "jobs": {
        "kind": "TEXT NOT NULL DEFAULT 'single'",
        "chapter_marker": "TEXT",
        "book_title": "TEXT",
    },
}


def _connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    for statement in _SCHEMA:
        connection.execute(statement)
    _migrate(connection)
    return connection


def _migrate(connection: sqlite3.Connection) -> None:
    """Ajoute les colonnes manquantes aux tables existantes (évolutions de schéma)."""
    for table, columns in _ADDED_COLUMNS.items():
        existing = {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}
        for name, ddl in columns.items():
            if name not in existing:
                connection.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")


def add_generation(db_path: Path, record: dict[str, Any]) -> None:
    with _LOCK, _connect(db_path) as connection:
        connection.execute(
            """
            INSERT OR REPLACE INTO generations
                (id, created_at, title, filename, voice, speed,
                 characters, duration_seconds, source, kind, chapters)
            VALUES (:id, :created_at, :title, :filename, :voice, :speed,
                    :characters, :duration_seconds, :source, :kind, :chapters)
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


# --------------------------------------------------------------------------- jobs


def create_job(db_path: Path, record: dict[str, Any]) -> None:
    with _LOCK, _connect(db_path) as connection:
        connection.execute(
            """
            INSERT INTO jobs
                (id, status, progress, total_chunks, completed_chunks, characters,
                 voice, speed, title, source, output_format, error, created_at, updated_at,
                 kind, chapter_marker, book_title)
            VALUES (:id, :status, :progress, :total_chunks, :completed_chunks, :characters,
                    :voice, :speed, :title, :source, :output_format, :error,
                    :created_at, :updated_at, :kind, :chapter_marker, :book_title)
            """,
            record,
        )


def update_job(db_path: Path, job_id: str, *, updated_at: str, **fields: Any) -> None:
    """Met à jour les colonnes fournies d'un job. `updated_at` est obligatoire."""
    fields["updated_at"] = updated_at
    assignments = ", ".join(f"{column} = :{column}" for column in fields)
    fields["id"] = job_id
    with _LOCK, _connect(db_path) as connection:
        connection.execute(f"UPDATE jobs SET {assignments} WHERE id = :id", fields)


def get_job(db_path: Path, job_id: str) -> dict[str, Any] | None:
    with _LOCK, _connect(db_path) as connection:
        row = connection.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    return dict(row) if row else None


def list_unfinished_job_ids(db_path: Path) -> list[str]:
    """Jobs `pending`/`processing` à reprendre au démarrage (du plus ancien au plus récent)."""
    placeholders = ", ".join("?" for _ in TERMINAL_STATUSES)
    with _LOCK, _connect(db_path) as connection:
        rows = connection.execute(
            f"SELECT id FROM jobs WHERE status NOT IN ({placeholders}) ORDER BY created_at ASC",
            TERMINAL_STATUSES,
        ).fetchall()
    return [row["id"] for row in rows]
