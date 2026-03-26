"""Application configuration constants."""

import os
from pathlib import Path

# Path to the SQLite database.  It lives alongside the application code by default.
DB_PATH = os.path.join(Path(__file__).resolve().parent.parent, "reading_journal.db")

# Default markdown template shown for new days.  Users can overwrite this.
DEFAULT_SUMMARY_TEMPLATE = (
    "# Daily Reading Summary\n\n"
    "## What I read\n\n"
    "## Main ideas\n\n"
    "## What I understood\n\n"
    "## What confused me\n\n"
    "## Follow-up questions\n"
)

# Application name used in window titles and file dialogs.
APP_NAME = "Reading Journal"
