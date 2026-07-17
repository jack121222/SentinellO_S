from PySide6.QtWidgets import QWidget, QHBoxLayout, QLabel


class StatusBar(QWidget):

    def __init__(self, app_context=None):
        super().__init__()

        self.ctx = app_context

        layout = QHBoxLayout(self)

        self.cpu = QLabel("CPU: OK")
        self.ram = QLabel("RAM: OK")
        self.disk = QLabel("Disk: OK")
        self.network = QLabel("Network: OK")
        self.ai = QLabel("AI: Ready")

        layout.addWidget(self.cpu)
        layout.addWidget(self.ram)
        layout.addWidget(self.disk)
        layout.addWidget(self.network)
        layout.addWidget(self.ai)
