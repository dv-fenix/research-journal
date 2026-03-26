"""Dialog for viewing or editing a full summary in either preview or edit mode."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QPlainTextEdit,
                               QSplitter, QTabWidget, QTextBrowser,
                               QVBoxLayout, QWidget)

from ..utils.markdown_helper import render_markdown


class SummaryDialog(QDialog):
    """A dialog that shows a summary in either view or edit mode."""

    def __init__(self, parent=None, text: str = "") -> None:
        super().__init__(parent)
        self.setWindowTitle("Summary Viewer")
        self.resize(800, 600)
        self._original_text = text
        self._current_text = text

        layout = QVBoxLayout()
        self.setLayout(layout)

        # Tabs: View and Edit
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        # View tab
        self.view_widget = QWidget()
        view_layout = QVBoxLayout()
        self.view_widget.setLayout(view_layout)
        self.view_browser = QTextBrowser()
        view_layout.addWidget(self.view_browser)
        self.tabs.addTab(self.view_widget, "View")
        # Edit tab
        self.edit_widget = QWidget()
        edit_layout = QVBoxLayout()
        self.edit_widget.setLayout(edit_layout)
        # Splitter: left editor, right preview
        splitter = QSplitter(Qt.Horizontal)
        self.edit_editor = QPlainTextEdit()
        splitter.addWidget(self.edit_editor)
        self.edit_preview = QTextBrowser()
        splitter.addWidget(self.edit_preview)
        splitter.setSizes([1, 1])
        edit_layout.addWidget(splitter)
        self.tabs.addTab(self.edit_widget, "Edit")

        # Buttons
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        # Populate initial content
        self.edit_editor.setPlainText(self._current_text)
        self.update_preview()
        # Connect editor change to preview update
        self.edit_editor.textChanged.connect(self.update_preview)

    def update_preview(self) -> None:
        """Update both the view tab and the edit preview."""
        text = self.edit_editor.toPlainText()
        html = render_markdown(text)
        self.edit_preview.setHtml(html)
        self.view_browser.setHtml(html)

    def get_text(self) -> str:
        """Return the edited text if OK was pressed, otherwise return original text."""
        return self.edit_editor.toPlainText()
