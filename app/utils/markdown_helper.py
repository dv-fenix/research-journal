"""Utility functions for converting markdown to HTML."""

from markdown import markdown as md


def render_markdown(text: str) -> str:
    """Convert a markdown string to HTML suitable for display in a QTextBrowser."""
    # Use common extensions for code blocks and tables
    return md(text or "", extensions=["fenced_code", "tables", "sane_lists"])
