"""SQLite storage for ClarityNotes sessions."""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from models import Session

# Database file lives next to this module
DB_PATH = Path(__file__).parent / "claritynotes.db"


def _get_connection() -> sqlite3.Connection:
    """Open a connection with row-friendly settings."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create the sessions table if it does not exist yet."""
    with _get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                raw_transcript TEXT NOT NULL,
                summary TEXT NOT NULL,
                simplified_summary TEXT NOT NULL,
                action_items TEXT NOT NULL
            )
            """
        )
        conn.commit()


def save_session(data: dict[str, Any]) -> int:
    """
    Save a new session to the database.

    Expected keys: raw_transcript, summary, simplified_summary, action_items.
    Returns the new session id.
    """
    created_at = datetime.now(timezone.utc).isoformat()
    action_items_json = json.dumps(data["action_items"])

    with _get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO sessions (
                created_at, raw_transcript, summary, simplified_summary, action_items
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                created_at,
                data["raw_transcript"],
                data["summary"],
                data["simplified_summary"],
                action_items_json,
            ),
        )
        conn.commit()
        return cursor.lastrowid


def get_all_sessions() -> list[Session]:
    """Return all sessions, newest first."""
    with _get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, created_at, raw_transcript, summary, simplified_summary, action_items
            FROM sessions
            ORDER BY created_at DESC
            """
        ).fetchall()

    return [Session.from_row(tuple(row)) for row in rows]


def get_session(session_id: int) -> Session | None:
    """Return one session by id, or None if not found."""
    with _get_connection() as conn:
        row = conn.execute(
            """
            SELECT id, created_at, raw_transcript, summary, simplified_summary, action_items
            FROM sessions
            WHERE id = ?
            """,
            (session_id,),
        ).fetchone()

    if row is None:
        return None

    return Session.from_row(tuple(row))
