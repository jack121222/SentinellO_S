from PySide6.QtWidgets import QWidget, QLineEdit, QVBoxLayout
from PySide6.QtCore import Qt


class CommandBar(QWidget):

    def __init__(self, app_context):
        super().__init__()

        self.ctx = app_context

        layout = QVBoxLayout(self)

        self.input = QLineEdit()
        self.input.setPlaceholderText("Search / Run command / Ask AI...")

        self.input.setStyleSheet("""
            padding:10px;
            font-size:14px;
            border-radius:8px;
            background:#111;
            color:#0f0;
        """)

        layout.addWidget(self.input)

        self.setLayout(layout)

        self.input.returnPressed.connect(self.execute)

    def execute(self):
        text = self.input.text().strip()
        self.input.clear()

        if not text:
            return

        result = self.ctx.command_router.handle(text)

        print("[COMMAND RESULT]", result)
