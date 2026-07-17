from PyQt6.QtWidgets import QWidget, QVBoxLayout

from ui.dashboard.live_dashboard import LiveDashboard


class DashboardPage(QWidget):

    def __init__(self):
        super().__init__()

        layout = QVBoxLayout()

        self.dashboard = LiveDashboard()

        layout.addWidget(self.dashboard)

        self.setLayout(layout)
