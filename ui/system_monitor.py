import psutil

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel
)


class SystemMonitor(QWidget):

    def __init__(self, app_context=None):
        super().__init__()

        self.ctx = app_context

        self._build_ui()
        self._start_timer()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        self.cpu_label = QLabel("CPU: ...")
        self.ram_label = QLabel("RAM: ...")
        self.disk_label = QLabel("Disk: ...")
        self.net_label = QLabel("Network: ...")

        self.cpu_label.setStyleSheet("font-size:16px;")
        self.ram_label.setStyleSheet("font-size:16px;")
        self.disk_label.setStyleSheet("font-size:16px;")
        self.net_label.setStyleSheet("font-size:16px;")

        layout.addWidget(QLabel("📊 System Monitor"))
        layout.addWidget(self.cpu_label)
        layout.addWidget(self.ram_label)
        layout.addWidget(self.disk_label)
        layout.addWidget(self.net_label)

    def _start_timer(self):
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_stats)
        self.timer.start(1000)

        self.update_stats()

    def update_stats(self):
        cpu = psutil.cpu_percent(interval=0.1)
        ram = psutil.virtual_memory().percent
        disk = psutil.disk_usage("/").percent

        net = psutil.net_io_counters()

        self.cpu_label.setText(f"CPU Usage: {cpu}%")
        self.ram_label.setText(f"RAM Usage: {ram}%")
        self.disk_label.setText(f"Disk Usage: {disk}%")
        self.net_label.setText(
            f"Network: Sent {net.bytes_sent // 1024} KB | Recv {net.bytes_recv // 1024} KB"
        )
