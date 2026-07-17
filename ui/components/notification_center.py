from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QTextEdit


class NotificationCenter(QWidget):

    def __init__(self, app_context):
        super().__init__()

        self.ctx = app_context

        self.layout = QVBoxLayout(self)

        self.title = QLabel("Notifications")
        self.layout.addWidget(self.title)

        self.view = QTextEdit()
        self.view.setReadOnly(True)

        self.layout.addWidget(self.view)

        self.refresh()

    def refresh(self):
        """Reload notifications"""

        self.view.clear()

        for n in reversed(self.ctx.notifications.list()):
            self.view.append(
                f"[{n['level'].upper()}] {n['title']}: {n['message']}"
            )
