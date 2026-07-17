from PySide6.QtWidgets import QWidget, QVBoxLayout, QPushButton
from PySide6.QtCore import Signal


class Sidebar(QWidget):

    navigate = Signal(str)

    def __init__(self, app_context=None):
        super().__init__()

        self.ctx = app_context

        layout = QVBoxLayout(self)

        self.dashboard_btn = QPushButton("Dashboard")
        self.ai_btn = QPushButton("AI")
        self.terminal_btn = QPushButton("Terminal")
        self.files_btn = QPushButton("Files")
        self.system_btn = QPushButton("System")
        self.security_btn = QPushButton("Security")
        self.settings_btn = QPushButton("Settings")

        layout.addWidget(self.dashboard_btn)
        layout.addWidget(self.ai_btn)
        layout.addWidget(self.terminal_btn)
        layout.addWidget(self.files_btn)
        layout.addWidget(self.system_btn)
        layout.addWidget(self.security_btn)
        layout.addWidget(self.settings_btn)

        # Navigation routing (FINAL CONSISTENT KEYS)
        self.dashboard_btn.clicked.connect(lambda: self.navigate.emit("dashboard"))
        self.ai_btn.clicked.connect(lambda: self.navigate.emit("ai"))
        self.terminal_btn.clicked.connect(lambda: self.navigate.emit("terminal"))
        self.files_btn.clicked.connect(lambda: self.navigate.emit("files"))
        self.system_btn.clicked.connect(lambda: self.navigate.emit("system"))
        self.security_btn.clicked.connect(lambda: self.navigate.emit("security"))
        self.settings_btn.clicked.connect(lambda: self.navigate.emit("settings"))
