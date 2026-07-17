"""TaskJournalPanel — view operator task history with errors and fixes."""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)
from ui.styles.theme import ACCENT1, TEXT_PRI, TEXT_SEC


class TaskJournalPanel(QWidget):
    """Displays the operator task journal markdown content."""

    def __init__(self) -> None:
        super().__init__()
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        hdr = QHBoxLayout()
        title = QLabel("📋 Operator Task Journal")
        title.setStyleSheet(f"color: {ACCENT1}; font-size: 16px; font-weight: 700;")
        hdr.addWidget(title)
        hdr.addStretch()

        refresh_btn = QPushButton("↻ Refresh")
        refresh_btn.clicked.connect(self.refresh)
        refresh_btn.setStyleSheet(
            f"background: rgba(92,207,230,0.12); color: {ACCENT1}; border-radius: 8px; padding: 8px 14px;"
        )
        hdr.addWidget(refresh_btn)
        root.addLayout(hdr)

        self._stats = QLabel("")
        self._stats.setStyleSheet(f"color: {TEXT_SEC}; font-size: 12px;")
        root.addWidget(self._stats)

        self._view = QTextEdit()
        self._view.setReadOnly(True)
        self._view.setFont(QFont("Consolas", 10))
        self._view.setStyleSheet(
            f"background: rgba(0,0,0,0.42); border: 1px solid rgba(92,207,230,0.18); "
            f"border-radius: 10px; color: {TEXT_PRI}; padding: 12px;"
        )
        root.addWidget(self._view)

    def refresh(self) -> None:
        from core.brain.task_journal import get_task_journal
        journal = get_task_journal()
        stats = journal.stats()
        self._stats.setText(
            f"Total: {stats['total']} tasks  |  "
            f"Failed: {stats['failed']}  |  "
            f"Auto-fixed: {stats['auto_fixed']}  |  "
            f"File: {journal.path_markdown()}"
        )
        path = journal.path_markdown()
        try:
            from pathlib import Path
            p = Path(path)
            if p.exists():
                self._view.setPlainText(p.read_text())
            else:
                self._view.setPlainText(
                    "No tasks recorded yet.\n\n"
                    "Use the Smart Terminal or talk to SENTINEL — "
                    "every command, error, and fix will appear here."
                )
        except Exception as e:
            self._view.setPlainText(f"Could not load journal: {e}")

    def get_briefing_text(self) -> str:
        from core.brain.task_journal import get_task_journal
        return get_task_journal().generate_briefing()
