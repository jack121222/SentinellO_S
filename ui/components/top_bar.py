from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QHBoxLayout,
    QLineEdit
)

from PySide6.QtCore import QTimer
from datetime import datetime


class TopBar(QWidget):

    def __init__(self, app_context=None):
        super().__init__()

        self.ctx = app_context

        layout = QHBoxLayout(self)

        title = QLabel("SentinelOS")
        title.setStyleSheet("""
            font-size: 20px;
            font-weight: bold;
        """)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search applications, files, settings...")
        self.search.setMinimumWidth(350)

        self.clock = QLabel()
        self.network = QLabel("📶 Online")
        self.ai = QLabel("🤖 AI Ready")
        self.user = QLabel("👤 User")

        layout.addWidget(title)
        layout.addStretch()
        layout.addWidget(self.search)
        layout.addStretch()
        layout.addWidget(self.ai)
        layout.addSpacing(20)
        layout.addWidget(self.network)
        layout.addSpacing(20)
        layout.addWidget(self.clock)
        layout.addSpacing(20)
        layout.addWidget(self.user)

        timer = QTimer(self)
        timer.timeout.connect(self.update_clock)
        timer.start(1000)

        self.update_clock()

    def update_clock(self):
        self.clock.setText(
            datetime.now().strftime("%d-%m-%Y %H:%M:%S")
        )
