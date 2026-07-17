from PySide6.QtWidgets import QWidget, QHBoxLayout, QPushButton


class TaskBar(QWidget):

    def __init__(self, app_context):
        super().__init__()

        self.ctx = app_context
        self.buttons = {}

        self.layout = QHBoxLayout(self)
        self.layout.setContentsMargins(5, 5, 5, 5)

        self.refresh()

    def refresh(self):
        """Rebuild taskbar from window manager"""

        # clear old buttons
        for i in reversed(range(self.layout.count())):
            self.layout.itemAt(i).widget().deleteLater()

        self.buttons.clear()

        for name in self.ctx.window_manager.windows.keys():
            btn = QPushButton(name)

            btn.clicked.connect(lambda checked, n=name: self.focus_window(n))

            self.layout.addWidget(btn)
            self.buttons[name] = btn

        self.layout.addStretch()

    def focus_window(self, name):
        """Bring window to front / reopen if needed"""
        self.ctx.window_manager.open(name)
