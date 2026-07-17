from PySide6.QtWidgets import QWidget
from PySide6.QtCore import QObject


class WindowManager(QObject):

    def __init__(self, app_context):
        super().__init__()

        self.ctx = app_context
        self.windows = {}

    def register(self, name: str, window_class):
        """Register a window type"""
        self.windows[name] = window_class

    def open(self, name: str):
        if name not in self.windows:
            return f"Window '{name}' not registered"

        window = self.windows[name](self.ctx)
        window.show()

        # store reference so taskbar can see it
        self.windows[name] = self.windows[name]

        # refresh taskbar if available
        if hasattr(self.ctx, "main_window"):
            if hasattr(self.ctx.main_window, "taskbar"):
                self.ctx.main_window.taskbar.refresh()

        return f"Opened {name}"

    def close_all(self):
        """Close all managed windows"""
        for win in self.windows.values():
            try:
                win.close()
            except:
                pass
