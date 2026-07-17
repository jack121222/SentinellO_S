from PySide6.QtWidgets import QWidget, QHBoxLayout, QLabel


class TopBar(QWidget):
    def __init__(self, ctx=None):
        super().__init__()

        layout = QHBoxLayout(self)

        label = QLabel("SentinelOS")
        layout.addWidget(label)
