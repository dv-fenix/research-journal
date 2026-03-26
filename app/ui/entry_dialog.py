"""Dialog for adding or editing a reading entry."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox,
                               QFormLayout, QHBoxLayout, QLabel, QLineEdit,
                               QMessageBox, QPlainTextEdit, QPushButton,
                               QSpinBox, QStackedWidget, QTextBrowser,
                               QVBoxLayout, QWidget)

from ..models.reading_entry import ReadingEntry
from ..utils.markdown_helper import render_markdown
from .summary_dialog import SummaryDialog


class EntryDialog(QDialog):
    """A modal dialog used for creating or editing a reading entry."""

    def __init__(self, parent=None, entry: ReadingEntry | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Entry")
        self.entry = entry

        # Provide a reasonable default size and allow resizing
        self.resize(600, 500)

        # Form fields
        self.kind_combo = QComboBox()
        self.kind_combo.addItems(["paper", "book"])
        self.title_edit = QLineEdit()
        self.authors_edit = QLineEdit()
        self.source_edit = QLineEdit()
        self.start_spin = QSpinBox()
        self.start_spin.setMinimum(0)
        self.start_spin.setMaximum(100000)
        self.start_spin.setSpecialValueText("")
        self.end_spin = QSpinBox()
        self.end_spin.setMinimum(0)
        self.end_spin.setMaximum(100000)
        self.end_spin.setSpecialValueText("")
        self.section_edit = QLineEdit()
        self.minutes_spin = QSpinBox()
        self.minutes_spin.setMinimum(0)
        self.minutes_spin.setMaximum(10000)
        self.minutes_spin.setSpecialValueText("")

        form_layout = QFormLayout()
        form_layout.addRow("Type:", self.kind_combo)
        form_layout.addRow("Title:", self.title_edit)
        form_layout.addRow("Authors:", self.authors_edit)
        form_layout.addRow("Link:", self.source_edit)
        form_layout.addRow("Start page:", self.start_spin)
        form_layout.addRow("End page:", self.end_spin)
        form_layout.addRow("Section (papers):", self.section_edit)
        # Add summary stack and toggle within a container
        # Summary will be previewed by default; editing is toggled via button or double click
        summary_container = QWidget()
        summary_layout = QVBoxLayout()
        summary_layout.setContentsMargins(0, 0, 0, 0)
        # Stacked widget: page 0 = preview, page 1 = edit
        self.summary_stack = QStackedWidget()
        # Preview
        self.summary_preview = QTextBrowser()
        # Double‑click toggles editing
        self.summary_preview.mouseDoubleClickEvent = self.on_summary_double_click  # type: ignore
        self.summary_stack.addWidget(self.summary_preview)
        # Editor
        self.summary_edit = QPlainTextEdit()
        self.summary_edit.textChanged.connect(self.update_summary_preview)
        self.summary_stack.addWidget(self.summary_edit)
        # Toggle button
        self.toggle_button = QPushButton("Edit Summary")
        self.toggle_button.clicked.connect(self.toggle_summary_mode)
        # Full editor button
        self.full_button = QPushButton("Full Editor")
        self.full_button.clicked.connect(self.open_full_editor)
        # Assemble container
        summary_layout.addWidget(self.summary_stack)
        # Buttons layout: horizontal row for toggle and full editor
        btn_row = QWidget()
        btn_layout = QHBoxLayout()
        btn_layout.setContentsMargins(0, 0, 0, 0)
        btn_layout.addWidget(self.toggle_button)
        btn_layout.addWidget(self.full_button)
        btn_layout.addStretch()
        btn_row.setLayout(btn_layout)
        summary_layout.addWidget(btn_row)
        summary_container.setLayout(summary_layout)
        form_layout.addRow("Summary:", summary_container)
        form_layout.addRow("Minutes:", self.minutes_spin)

        # Buttons
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        # Layout
        layout = QVBoxLayout()
        layout.addLayout(form_layout)
        layout.addWidget(buttons)
        self.setLayout(layout)

        # Populate fields if editing
        if entry:
            self.kind_combo.setCurrentText(entry.kind)
            self.title_edit.setText(entry.title)
            self.authors_edit.setText(entry.authors or "")
            self.source_edit.setText(entry.source_link or "")
            # If None, leave spin boxes at 0 (special value indicates unset)
            if entry.start_page is not None:
                self.start_spin.setValue(entry.start_page)
            if entry.end_page is not None:
                self.end_spin.setValue(entry.end_page)
            self.section_edit.setText(entry.section_text or "")
            # Load summary: stored in entry.notes field
            initial_summary = entry.notes or ""
            self.summary_edit.setPlainText(initial_summary)
            # Render preview
            self.update_summary_preview()
            if entry.minutes_spent is not None:
                self.minutes_spin.setValue(entry.minutes_spent)
        else:
            # No entry passed; initialize empty summary preview
            self.summary_edit.setPlainText("")
        # Ensure preview is updated to reflect current content
        self.update_summary_preview()

    def open_full_editor(self) -> None:
        """Open a separate dialog for viewing or editing the full summary."""
        dialog = SummaryDialog(self, self.summary_edit.toPlainText())
        # Use view tab by default
        if dialog.exec() == QDialog.Accepted:
            new_text = dialog.get_text()
            self.summary_edit.setPlainText(new_text)
            # update preview and ensure we return to preview mode
            self.summary_stack.setCurrentIndex(0)
            self.toggle_button.setText("Edit Summary")
            self.update_summary_preview()

    # ------------------- Summary toggle and preview -------------------
    def toggle_summary_mode(self) -> None:
        """Toggle between preview and edit modes for the summary."""
        if self.summary_stack.currentIndex() == 0:
            # Switch to edit mode
            self.summary_stack.setCurrentIndex(1)
            self.toggle_button.setText("Preview Summary")
        else:
            # Switch to preview mode
            self.summary_stack.setCurrentIndex(0)
            self.toggle_button.setText("Edit Summary")
            self.update_summary_preview()

    def update_summary_preview(self) -> None:
        """Render the markdown summary into HTML for preview."""
        text = self.summary_edit.toPlainText()
        html = render_markdown(text)
        self.summary_preview.setHtml(html)

    def on_summary_double_click(self, event) -> None:
        """Handle double click on the preview to switch to edit mode."""
        self.toggle_summary_mode()

    def accept(self) -> None:
        """Validate input before closing."""
        title = self.title_edit.text().strip()
        if not title:
            QMessageBox.warning(self, "Validation Error", "Title cannot be empty.")
            return
        super().accept()

    def get_entry_data(self, date_str: str) -> ReadingEntry:
        """Return a ReadingEntry populated with form values."""
        entry = self.entry or ReadingEntry()
        entry.date = date_str
        entry.kind = self.kind_combo.currentText()
        entry.title = self.title_edit.text().strip()
        authors = self.authors_edit.text().strip()
        entry.authors = authors or None
        source = self.source_edit.text().strip()
        entry.source_link = source or None
        entry.start_page = self.start_spin.value() or None
        entry.end_page = self.end_spin.value() or None
        section = self.section_edit.text().strip()
        entry.section_text = section or None
        # Summary is stored in the notes field of the entry
        summary_text = self.summary_edit.toPlainText().strip()
        entry.notes = summary_text or None
        entry.minutes_spent = self.minutes_spin.value() or None
        return entry
