import psutil
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget


class LiveDashboard(QWidget):
    def __init__(self, app_context=None):
        super().__init__()

        self.ctx = app_context

        self._build_ui()
        self._start_timer()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        title = QLabel("🖥 SentinelOS Dashboard")
        title.setStyleSheet("font-size:22px;font-weight:bold;")

        # --- Stats row ---
        self.cpu = QLabel("CPU: ...")
        self.ram = QLabel("RAM: ...")
        self.disk = QLabel("Disk: ...")
        self.ai = QLabel("AI: Online")

        stats_row = QHBoxLayout()
        stats_row.addWidget(self.cpu)
        stats_row.addWidget(self.ram)
        stats_row.addWidget(self.disk)
        stats_row.addWidget(self.ai)

        # --- Quick actions ---
        self.btn_ai = QPushButton("Open AI")
        self.btn_files = QPushButton("Open Files")
        self.btn_terminal = QPushButton("Open Terminal")

        actions = QHBoxLayout()
        actions.addWidget(self.btn_ai)
        actions.addWidget(self.btn_files)
        actions.addWidget(self.btn_terminal)

        layout.addWidget(title)
        layout.addLayout(stats_row)
        layout.addSpacing(10)
        layout.addLayout(actions)

        self.setLayout(layout)

    def _start_timer(self):
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_stats)
        self.timer.start(1000)
        self.update_stats()

    def update_stats(self):
        self.cpu.setText(f"CPU: {psutil.cpu_percent()}%")
        self.ram.setText(f"RAM: {psutil.virtual_memory().percent}%")
        self.disk.setText(f"Disk: {psutil.disk_usage('/').percent}%")
