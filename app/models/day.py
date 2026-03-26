"""Data model representing a day's summary and metadata."""

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Day:
    """Represents a single calendar day with an optional markdown summary."""

    date: str
    summary_markdown: str = ""
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    def to_db_tuple(self) -> tuple:
        """Return a tuple in the order expected by the database insert statement."""
        return (
            self.date,
            self.summary_markdown,
            self.created_at.isoformat(),
            self.updated_at.isoformat(),
        )
