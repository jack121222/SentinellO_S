from PySide6.QtWidgets import QMainWindow


class BaseWindow(QMainWindow):

    def __init__(self, app_context, title="Window"):
        super().__init__()

        self.ctx = app_context
        self.setWindowTitle(title)
        self.resize(800, 500)

    def open(self):
        self.show()
