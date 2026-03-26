"""Data model representing a single reading entry (book or paper)."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class ReadingEntry:
    """Represents a reading entry for a particular date."""

    # Unique identifier (primary key).  None if not yet persisted.
    id: Optional[int] = None
    # Date string in ISO format (YYYY-MM-DD) identifying the day this entry belongs to.
    date: str = ""
    # Kind of entry: either "paper" or "book".  Must not be empty.
    kind: str = "paper"
    # Title of the paper or book.  Required.
    title: str = ""
    # Optional list of authors as a string.
    authors: Optional[str] = None
    # Optional link to the paper or book.
    source_link: Optional[str] = None
    # Optional start page number (for books) or section start (for papers).
    start_page: Optional[int] = None
    # Optional end page number (for books) or section end (for papers).
    end_page: Optional[int] = None
    # Optional section text (for papers) describing which section was read.
    section_text: Optional[str] = None
    # Optional freeform notes about the reading.
    notes: Optional[str] = None
    # Optional minutes spent reading.
    minutes_spent: Optional[int] = None
    # Timestamp of when the entry was created.
    created_at: datetime = field(default_factory=datetime.now)
    # Timestamp of when the entry was last updated.
    updated_at: datetime = field(default_factory=datetime.now)

    def to_db_tuple(self) -> tuple:
        """Return a tuple in the order expected by the database insert statement."""
        return (
            self.date,
            self.kind,
            self.title,
            self.authors,
            self.source_link,
            self.start_page,
            self.end_page,
            self.section_text,
            self.notes,
            self.minutes_spent,
            self.created_at.isoformat(),
            self.updated_at.isoformat(),
        )
