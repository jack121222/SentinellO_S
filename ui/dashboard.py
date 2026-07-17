from PyQt6.QtWidgets import (
    QWidget,
    QLabel,
    QFrame,
    QVBoxLayout,
    QGridLayout,
)

from PyQt6.QtCore import QTimer

import psutil
import platform
import socket
import datetime


class InfoCard(QFrame):

    def __init__(self, title):
        super().__init__()

        self.setStyleSheet("""
            QFrame{
                background:#1E293B;
                border-radius:15px;
            }

            QLabel{
                color:white;
            }
        """)

        layout = QVBoxLayout()

        self.title = QLabel(title)
        self.title.setStyleSheet("""
            font-size:15px;
        """)

        self.value = QLabel("--")

        self.value.setStyleSheet("""
            font-size:28px;
            color:#38BDF8;
            font-weight:bold;
        """)

        layout.addWidget(self.title)
        layout.addWidget(self.value)

        self.setLayout(layout)


class Dashboard(QWidget):

    def __init__(self):

        super().__init__()

        grid = QGridLayout()

        self.cpu = InfoCard("CPU")
        self.ram = InfoCard("RAM")
        self.disk = InfoCard("Disk")
        self.network = InfoCard("IP Address")
        self.system = InfoCard("System")
        self.time = InfoCard("Time")

        grid.addWidget(self.cpu,0,0)
        grid.addWidget(self.ram,0,1)
        grid.addWidget(self.disk,0,2)

        grid.addWidget(self.network,1,0)
        grid.addWidget(self.system,1,1)
        grid.addWidget(self.time,1,2)

        self.setLayout(grid)

        timer = QTimer(self)
        timer.timeout.connect(self.refresh)
        timer.start(1000)

        self.refresh()

    def refresh(self):

        self.cpu.value.setText(f"{psutil.cpu_percent()} %")

        ram = psutil.virtual_memory()

        self.ram.value.setText(
            f"{ram.percent}%"
        )

        disk = psutil.disk_usage("/")

        self.disk.value.setText(
            f"{disk.percent}%"
        )

        try:
            ip = socket.gethostbyname(socket.gethostname())
        except:
            ip = "Unavailable"

        self.network.value.setText(ip)

        self.system.value.setText(
            platform.system()
        )

        self.time.value.setText(
            datetime.datetime.now().strftime("%H:%M:%S")
        )
