"""Data structures used across ClarityNotes."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass
class Session:
    """One saved transcript and its generated notes."""

    id: int
    created_at: datetime
    raw_transcript: str
    summary: str
    simplified_summary: str
    action_items: list[dict[str, Any]]

    @classmethod
    def from_row(cls, row: tuple) -> "Session":
        """Build a Session from a SQLite row tuple."""
        import json

        return cls(
            id=row[0],
            created_at=datetime.fromisoformat(row[1]),
            raw_transcript=row[2],
            summary=row[3],
            simplified_summary=row[4],
            action_items=json.loads(row[5]),
        )
