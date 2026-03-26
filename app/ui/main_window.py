"""Main application window containing the calendar and day editor."""

from __future__ import annotations

import datetime
from typing import Optional, Tuple

from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QAction, QBrush, QColor
from PySide6.QtWidgets import (QAbstractItemView, QApplication,
                               QCalendarWidget, QFileDialog, QHBoxLayout,
                               QInputDialog, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMainWindow, QMessageBox,
                               QPlainTextEdit, QPushButton, QSplitter,
                               QTableWidget, QTableWidgetItem, QTextBrowser,
                               QToolBar, QVBoxLayout, QWidget)

from ..config import APP_NAME
from ..models.reading_entry import ReadingEntry
from ..storage.db import DataStore
from ..utils.markdown_helper import render_markdown
from .entry_dialog import EntryDialog


class SearchDialog(QMessageBox):
    """Simple dialog for displaying search results and selecting a date."""

    def __init__(self, parent: QWidget, results: list[Tuple[str, str]]):
        super().__init__(parent)
        self.setWindowTitle("Search Results")
        self.setIcon(QMessageBox.Information)
        if not results:
            self.setText("No results found.")
            self.setStandardButtons(QMessageBox.Ok)
            self.result_date: Optional[str] = None
        else:
            self.setText("Select a date from the list below:")
            self.result_date = None
            # Create custom content widget: a list of dates
            list_widget = QListWidget()
            for date_str, snippet in results:
                item = QListWidgetItem(f"{date_str} — {snippet}")
                item.setData(Qt.UserRole, date_str)
                list_widget.addItem(item)
            list_widget.itemDoubleClicked.connect(self.on_item_double_clicked)
            # Insert list widget into message box layout
            layout = self.layout()
            # Remove default label row by row
            # Actually easier: set detailed text
            self.layout().addWidget(list_widget, 1, 0, 1, self.layout().columnCount())
            self.addButton("Select", QMessageBox.AcceptRole)
            self.addButton("Cancel", QMessageBox.RejectRole)
            self.list_widget = list_widget

    def on_item_double_clicked(self, item: QListWidgetItem) -> None:
        self.result_date = item.data(Qt.UserRole)
        self.accept()

    def exec(self) -> int:
        result = super().exec()
        if result == QMessageBox.AcceptRole and hasattr(self, "list_widget"):
            item = self.list_widget.currentItem()
            if item:
                self.result_date = item.data(Qt.UserRole)
        return result


class MainWindow(QMainWindow):
    """Main window for the reading journal application."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1000, 600)

        # Data store
        self.store = DataStore()

        # UI components
        splitter = QSplitter()
        splitter.setOrientation(Qt.Horizontal)
        # Left side: calendar
        self.calendar = QCalendarWidget()
        self.calendar.setGridVisible(True)
        # Connect date selection
        self.calendar.selectionChanged.connect(self.on_date_selected)
        splitter.addWidget(self.calendar)
        # Right side: vertical layout
        right_widget = QWidget()
        right_layout = QVBoxLayout()
        right_widget.setLayout(right_layout)

        # Search bar
        search_layout = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Search titles, authors, summaries…")
        self.search_edit.returnPressed.connect(self.on_search)
        search_btn = QPushButton("Search")
        search_btn.clicked.connect(self.on_search)
        search_layout.addWidget(self.search_edit)
        search_layout.addWidget(search_btn)
        right_layout.addLayout(search_layout)

        # Entries table
        self.entries_table = QTableWidget(0, 6)  # show some columns
        self.entries_table.setHorizontalHeaderLabels(
            [
                "Type",
                "Title",
                "Authors",
                "Pages/Section",
                "Minutes",
                "Summary",
            ]
        )
        self.entries_table.horizontalHeader().setStretchLastSection(True)
        # Configure selection and editing behavior using QAbstractItemView enums
        self.entries_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.entries_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        right_layout.addWidget(self.entries_table)

        # Buttons for entry operations
        buttons_layout = QHBoxLayout()
        add_btn = QPushButton("Add Entry")
        edit_btn = QPushButton("Edit Entry")
        del_btn = QPushButton("Delete Entry")
        add_btn.clicked.connect(self.on_add_entry)
        edit_btn.clicked.connect(self.on_edit_entry)
        del_btn.clicked.connect(self.on_delete_entry)
        buttons_layout.addWidget(add_btn)
        buttons_layout.addWidget(edit_btn)
        buttons_layout.addWidget(del_btn)
        buttons_layout.addStretch()
        right_layout.addLayout(buttons_layout)

        # Export button at bottom
        bottom_layout = QHBoxLayout()
        export_btn = QPushButton("Export Day")
        export_btn.clicked.connect(self.on_export_day)
        bottom_layout.addWidget(export_btn)
        bottom_layout.addStretch()
        right_layout.addLayout(bottom_layout)

        splitter.addWidget(right_widget)
        splitter.setStretchFactor(1, 1)
        self.setCentralWidget(splitter)

        # Initialize selected date to today
        today = QDate.currentDate()
        self.calendar.setSelectedDate(today)
        self.current_date_str = today.toString("yyyy-MM-dd")
        self.load_date(self.current_date_str)
        self.update_calendar_highlights()

    # ------------------- Date handling -------------------
    def on_date_selected(self) -> None:
        qdate = self.calendar.selectedDate()
        date_str = qdate.toString("yyyy-MM-dd")
        self.current_date_str = date_str
        self.load_date(date_str)

    def load_date(self, date_str: str) -> None:
        """Load entries and summary for the given date into the UI."""
        # Load entries
        entries = self.store.get_entries_for_date(date_str)
        self.populate_entries_table(entries)
        # There is no daily summary; summaries are stored per entry

    def populate_entries_table(self, entries: list[ReadingEntry]) -> None:
        """Populate the entries table with a list of ReadingEntry objects."""
        self.entries_table.setRowCount(len(entries))
        for row_idx, entry in enumerate(entries):
            # Type
            type_item = QTableWidgetItem(entry.kind.capitalize())
            type_item.setData(Qt.UserRole, entry.id)
            self.entries_table.setItem(row_idx, 0, type_item)
            # Title
            self.entries_table.setItem(row_idx, 1, QTableWidgetItem(entry.title))
            # Authors
            self.entries_table.setItem(
                row_idx, 2, QTableWidgetItem(entry.authors or "")
            )
            # Pages/Section
            if entry.kind == "book":
                pages_str = (
                    f"{entry.start_page}–{entry.end_page}"
                    if entry.start_page and entry.end_page
                    else ""
                )
            else:
                parts = []
                if entry.start_page and entry.end_page:
                    parts.append(f"{entry.start_page}–{entry.end_page}")
                if entry.section_text:
                    parts.append(entry.section_text)
                pages_str = "; ".join(parts)
            self.entries_table.setItem(row_idx, 3, QTableWidgetItem(pages_str))
            # Minutes
            self.entries_table.setItem(
                row_idx,
                4,
                QTableWidgetItem(
                    str(entry.minutes_spent) if entry.minutes_spent else ""
                ),
            )
            # Summary
            summary = (
                (entry.notes[:50] + "…")
                if entry.notes and len(entry.notes) > 50
                else (entry.notes or "")
            )
            self.entries_table.setItem(row_idx, 5, QTableWidgetItem(summary))

    def update_calendar_highlights(self) -> None:
        """Highlight dates on the calendar that have entries or summaries."""
        fmt_default = self.calendar.dateTextFormat(
            QDate.currentDate()
        )  # copy of default
        # Clear all formatting by resetting for previously highlighted
        # Remove highlight for all previously set – easiest is to reset the whole calendar
        self.calendar.setDateTextFormat(QDate(), fmt_default)
        # Now apply highlight to active dates
        active_dates = self.store.get_dates_with_activity()
        highlight_format = self.calendar.weekdayTextFormat(Qt.Monday)  # copy a base
        # Use turquoise color from the palette to mark active days
        highlight_format.setForeground(QBrush(QColor("#4ce0d2")))
        for date_str in active_dates:
            try:
                qdate = QDate.fromString(date_str, "yyyy-MM-dd")
                if qdate.isValid():
                    self.calendar.setDateTextFormat(qdate, highlight_format)
            except Exception:
                continue

    # ------------------- Entry operations -------------------
    def on_add_entry(self) -> None:
        """Open a dialog to add a new entry to the current date."""
        dialog = EntryDialog(self)
        if dialog.exec():
            entry = dialog.get_entry_data(self.current_date_str)
            self.store.add_entry(entry)
            self.load_date(self.current_date_str)
            self.update_calendar_highlights()

    def on_edit_entry(self) -> None:
        """Open a dialog to edit the selected entry."""
        row = self.entries_table.currentRow()
        if row < 0:
            QMessageBox.information(
                self, "Edit Entry", "Please select an entry to edit."
            )
            return
        entry_id = self.entries_table.item(row, 0).data(Qt.UserRole)
        entry = self.store.get_entry_by_id(entry_id)
        if not entry:
            QMessageBox.warning(
                self, "Edit Entry", "Selected entry could not be found."
            )
            return
        dialog = EntryDialog(self, entry)
        if dialog.exec():
            updated = dialog.get_entry_data(self.current_date_str)
            self.store.update_entry(updated)
            self.load_date(self.current_date_str)
            self.update_calendar_highlights()

    def on_delete_entry(self) -> None:
        """Delete the selected entry after confirmation."""
        row = self.entries_table.currentRow()
        if row < 0:
            QMessageBox.information(
                self, "Delete Entry", "Please select an entry to delete."
            )
            return
        entry_id = self.entries_table.item(row, 0).data(Qt.UserRole)
        resp = QMessageBox.question(
            self,
            "Delete Entry",
            "Are you sure you want to delete the selected entry?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if resp == QMessageBox.Yes:
            self.store.delete_entry(entry_id)
            self.load_date(self.current_date_str)
            self.update_calendar_highlights()

    # ------------------- Summary operations -------------------
    def on_summary_changed(self) -> None:
        """No-op; daily summaries are no longer supported."""
        pass

    def update_preview(self, markdown_text: str) -> None:
        """No-op; daily summaries are no longer supported."""
        pass

    def save_current_day(self) -> None:
        """No-op; daily summaries are no longer supported."""
        pass

    # ------------------- Search -------------------
    def on_search(self) -> None:
        """Perform a search based on the text in the search bar."""
        keyword = self.search_edit.text().strip()
        if not keyword:
            return
        results = self.store.search(keyword)
        dlg = SearchDialog(self, results)
        if dlg.exec() == QMessageBox.AcceptRole and dlg.result_date:
            self.current_date_str = dlg.result_date
            qdate = QDate.fromString(self.current_date_str, "yyyy-MM-dd")
            if qdate.isValid():
                self.calendar.setSelectedDate(qdate)
                self.load_date(self.current_date_str)

    # ------------------- Export -------------------
    def on_export_day(self) -> None:
        """Open a file dialog to export the current day's log to a markdown file."""
        export_text = self.store.get_day_export(self.current_date_str)
        # Ask for file destination
        default_filename = f"reading_log_{self.current_date_str}.md"
        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Export Day",
            default_filename,
            "Markdown files (*.md);;All files (*)",
        )
        if filename:
            try:
                with open(filename, "w", encoding="utf-8") as f:
                    f.write(export_text)
                QMessageBox.information(self, "Export", f"Exported to {filename}")
            except Exception as e:
                QMessageBox.warning(self, "Export", f"Could not write file: {e}")

    def closeEvent(self, event) -> None:
        """Handle window close by closing the database store."""
        # No daily summary to save; entries are already persisted when added/edited.
        self.store.close()
        super().closeEvent(event)


def main() -> None:
    app = QApplication([])
    window = MainWindow()
    # Apply global style sheet using the specified color palette
    style = """
    QWidget {
        background-color: #041b15;
        color: #ffffff;
        font-family: Arial, sans-serif;
        font-size: 14px;
    }
    QCalendarWidget QWidget {
        background-color: #041b15;
        color: #ffffff;
    }
    QCalendarWidget QAbstractItemView {
        background-color: #041b15;
        selection-background-color: #22aaa1;
        selection-color: #041b15;
    }
    QTableWidget {
        background-color: #0a3b30;
        alternate-background-color: #0a3b30;
        color: #ffffff;
        gridline-color: #4ce0d2;
    }
    QHeaderView::section {
        background-color: #22aaa1;
        color: #041b15;
        padding: 4px;
        border: none;
    }
    QTableWidget::item:selected {
        background-color: #4ce0d2;
        color: #041b15;
    }
    QPushButton {
        background-color: #22aaa1;
        color: #041b15;
        border: 1px solid #136f63;
        border-radius: 4px;
        padding: 6px 12px;
    }
    QPushButton:hover {
        background-color: #4ce0d2;
    }
    QPushButton:pressed {
        background-color: #136f63;
    }
    QLineEdit, QPlainTextEdit, QTextEdit {
        background-color: #0a3b30;
        color: #ffffff;
        border: 1px solid #136f63;
        border-radius: 4px;
        padding: 4px;
    }
    QListWidget {
        background-color: #136f63;
        color: #ffffff;
    }
    QDialog {
        background-color: #041b15;
    }
    QTabWidget::pane {
        border: 1px solid #136f63;
    }
    QTabBar::tab {
        background: #136f63;
        color: #ffffff;
        padding: 6px;
    }
    QTabBar::tab:selected {
        background: #22aaa1;
        color: #041b15;
    }
    """
    app.setStyleSheet(style)
    window.show()
    app.exec()


if __name__ == "__main__":
    main()
