"""SQLite persistence layer for the reading journal application."""

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple

from ..config import DB_PATH, DEFAULT_SUMMARY_TEMPLATE
from ..models.day import Day
from ..models.reading_entry import ReadingEntry


class DataStore:
    """Encapsulates all database operations for the reading journal."""

    def __init__(self, db_path: Optional[str] = None) -> None:
        """Open a connection and ensure tables exist."""
        self.db_path = db_path or DB_PATH
        # Ensure the parent directory exists
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self.init_db()

    def init_db(self) -> None:
        """Create the tables if they do not already exist."""
        cur = self.conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS days (
                date TEXT PRIMARY KEY,
                summary_markdown TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS reading_entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                kind TEXT NOT NULL,
                title TEXT NOT NULL,
                authors TEXT,
                source_link TEXT,
                start_page INTEGER,
                end_page INTEGER,
                section_text TEXT,
                notes TEXT,
                minutes_spent INTEGER,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY(date) REFERENCES days(date) ON DELETE CASCADE
            )
            """)
        self.conn.commit()

    def get_entries_for_date(self, date_str: str) -> List[ReadingEntry]:
        """Return a list of ReadingEntry objects for the given date, sorted by creation time."""
        cur = self.conn.cursor()
        cur.execute(
            "SELECT * FROM reading_entries WHERE date = ? ORDER BY created_at ASC",
            (date_str,),
        )
        rows = cur.fetchall()
        entries: List[ReadingEntry] = []
        for row in rows:
            entry = ReadingEntry(
                id=row["id"],
                date=row["date"],
                kind=row["kind"],
                title=row["title"],
                authors=row["authors"],
                source_link=row["source_link"],
                start_page=row["start_page"],
                end_page=row["end_page"],
                section_text=row["section_text"],
                notes=row["notes"],
                minutes_spent=row["minutes_spent"],
                created_at=datetime.fromisoformat(row["created_at"]),
                updated_at=datetime.fromisoformat(row["updated_at"]),
            )
            entries.append(entry)
        return entries

    def add_entry(self, entry: ReadingEntry) -> int:
        """Persist a new reading entry and return its assigned ID."""
        now = datetime.now().isoformat()
        entry.created_at = datetime.fromisoformat(now)
        entry.updated_at = datetime.fromisoformat(now)
        # Ensure day exists before adding entry
        self._ensure_day_exists(entry.date)
        cur = self.conn.cursor()
        cur.execute(
            """
            INSERT INTO reading_entries (
                date, kind, title, authors, source_link, start_page, end_page,
                section_text, notes, minutes_spent, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            entry.to_db_tuple(),
        )
        entry_id = cur.lastrowid
        self.conn.commit()
        return entry_id

    def update_entry(self, entry: ReadingEntry) -> None:
        """Update an existing reading entry."""
        if entry.id is None:
            raise ValueError("Entry must have an ID to update")
        entry.updated_at = datetime.now()
        cur = self.conn.cursor()
        cur.execute(
            """
            UPDATE reading_entries
            SET kind = ?, title = ?, authors = ?, source_link = ?, start_page = ?,
                end_page = ?, section_text = ?, notes = ?, minutes_spent = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                entry.kind,
                entry.title,
                entry.authors,
                entry.source_link,
                entry.start_page,
                entry.end_page,
                entry.section_text,
                entry.notes,
                entry.minutes_spent,
                entry.updated_at.isoformat(),
                entry.id,
            ),
        )
        self.conn.commit()

    def delete_entry(self, entry_id: int) -> None:
        """Delete a reading entry by its ID."""
        cur = self.conn.cursor()
        cur.execute("DELETE FROM reading_entries WHERE id = ?", (entry_id,))
        self.conn.commit()

    def get_summary(self, date_str: str) -> str:
        """Return the summary markdown for the specified date (empty string if none)."""
        cur = self.conn.cursor()
        cur.execute("SELECT summary_markdown FROM days WHERE date = ?", (date_str,))
        row = cur.fetchone()
        return row["summary_markdown"] if row else ""

    def update_summary(self, date_str: str, summary: str) -> None:
        """Insert or update the day's summary markdown."""
        now = datetime.now().isoformat()
        # Check if day exists
        cur = self.conn.cursor()
        cur.execute("SELECT date FROM days WHERE date = ?", (date_str,))
        row = cur.fetchone()
        if row:
            cur.execute(
                "UPDATE days SET summary_markdown = ?, updated_at = ? WHERE date = ?",
                (summary, now, date_str),
            )
        else:
            # Insert new day row
            day = Day(date=date_str, summary_markdown=summary)
            day.created_at = datetime.fromisoformat(now)
            day.updated_at = datetime.fromisoformat(now)
            cur.execute(
                "INSERT INTO days (date, summary_markdown, created_at, updated_at) VALUES (?, ?, ?, ?)",
                day.to_db_tuple(),
            )
        self.conn.commit()

    def _ensure_day_exists(self, date_str: str) -> None:
        """Ensure there is a record in the days table for this date (creating if needed)."""
        cur = self.conn.cursor()
        cur.execute("SELECT date FROM days WHERE date = ?", (date_str,))
        if not cur.fetchone():
            now = datetime.now().isoformat()
            day = Day(date=date_str, summary_markdown=DEFAULT_SUMMARY_TEMPLATE)
            day.created_at = datetime.fromisoformat(now)
            day.updated_at = datetime.fromisoformat(now)
            cur.execute(
                "INSERT INTO days (date, summary_markdown, created_at, updated_at) VALUES (?, ?, ?, ?)",
                day.to_db_tuple(),
            )
            self.conn.commit()

    def get_dates_with_activity(self) -> Set[str]:
        """
        Return a set of dates that have at least one reading entry.
        Summaries are stored on a per‑entry basis, so the presence of a day in this set
        is solely determined by entries.
        """
        cur = self.conn.cursor()
        cur.execute("SELECT DISTINCT date FROM reading_entries")
        return {row["date"] for row in cur.fetchall()}

    def search(self, keyword: str) -> List[Tuple[str, str]]:
        """
        Perform a simple search across entry titles, authors and summaries (notes).
        Returns a list of tuples (date, matched_snippet) sorted by date descending.
        """
        kw = f"%{keyword.lower()}%"
        results: List[Tuple[str, str]] = []
        seen_dates: Set[str] = set()
        cur = self.conn.cursor()
        # Search reading entries titles, authors and summaries
        cur.execute(
            """
            SELECT date, title AS snippet FROM reading_entries
            WHERE lower(title) LIKE ?
               OR lower(coalesce(authors, '')) LIKE ?
               OR lower(coalesce(notes, '')) LIKE ?
            ORDER BY date DESC
            """,
            (kw, kw, kw),
        )
        for row in cur.fetchall():
            date = row["date"]
            if date not in seen_dates:
                results.append((date, row["snippet"]))
                seen_dates.add(date)
        return results

    def get_entry_by_id(self, entry_id: int) -> Optional[ReadingEntry]:
        """Return a ReadingEntry with the given ID or None if not found."""
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM reading_entries WHERE id = ?", (entry_id,))
        row = cur.fetchone()
        if not row:
            return None
        return ReadingEntry(
            id=row["id"],
            date=row["date"],
            kind=row["kind"],
            title=row["title"],
            authors=row["authors"],
            source_link=row["source_link"],
            start_page=row["start_page"],
            end_page=row["end_page"],
            section_text=row["section_text"],
            notes=row["notes"],
            minutes_spent=row["minutes_spent"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def get_day_export(self, date_str: str) -> str:
        """
        Generate a markdown export for the specified date.  Includes entries and summary.
        """
        # Get entries
        entries = self.get_entries_for_date(date_str)
        lines: List[str] = []
        lines.append(f"# Reading Log — {date_str}\n")
        if entries:
            lines.append("## Entries\n")
            for entry in entries:
                lines.append(f"### {entry.kind.capitalize()}\n")
                lines.append(f"- **Title:** {entry.title}")
                if entry.authors:
                    lines.append(f"- **Authors:** {entry.authors}")
                if entry.kind == "book":
                    if entry.start_page is not None and entry.end_page is not None:
                        lines.append(
                            f"- **Pages:** {entry.start_page}–{entry.end_page}"
                        )
                else:  # paper
                    if entry.start_page is not None and entry.end_page is not None:
                        lines.append(
                            f"- **Pages:** {entry.start_page}–{entry.end_page}"
                        )
                    if entry.section_text:
                        lines.append(f"- **Section:** {entry.section_text}")
                if entry.source_link:
                    lines.append(f"- **Link:** {entry.source_link}")
                if entry.minutes_spent is not None:
                    lines.append(f"- **Minutes:** {entry.minutes_spent}")
                if entry.notes:
                    lines.append(f"- **Summary:** {entry.notes}")
                lines.append("")  # spacing
        else:
            lines.append("## Entries\n")
            lines.append("No reading entries recorded.\n")
        return "\n".join(lines)

    def close(self) -> None:
        """Close the database connection."""
        self.conn.close()
