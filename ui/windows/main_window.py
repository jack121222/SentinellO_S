from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QStackedWidget
)

from apps.file_manager import FileManager
from ui.components.top_bar import TopBar
from ui.components.status_bar import StatusBar
from ui.components.sidebar import Sidebar
from ui.dashboard.live_dashboard import LiveDashboard

from apps.security_center import SecurityCenter
from ui.dashboard.live_dashboard import LiveDashboard as SystemMonitor
from apps.terminal import Terminal
from ui.components.command_bar import CommandBar
from ui.components.taskbar import TaskBar
from ui.components.system_tray import SystemTray
from ui.components.notification_center import NotificationCenter

# Placeholder pages
class AIAssistant(QWidget): pass
class SettingsPage(QWidget): pass


class MainWindow(QMainWindow):

    def __init__(self, app_context):
        super().__init__()

        self.ctx = app_context

        self.setWindowTitle("SentinelOS")
        self.resize(1200, 750)

        self._build_ui()
        self._connect_signals()
        self.ctx.main_window = self

    def _build_ui(self):

        central = QWidget()
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Top bar
        self.topbar = TopBar(self.ctx)
        root.addWidget(self.topbar)
        self.command_bar = CommandBar(self.ctx)
        root.addWidget(self.command_bar)

        # Middle layout
        middle = QWidget()
        middle_layout = QHBoxLayout(middle)

        # Sidebar
        self.sidebar = Sidebar(self.ctx)
        middle_layout.addWidget(self.sidebar)

        # Stack
        self.stack = QStackedWidget()

        self.pages = {
            "dashboard": LiveDashboard(self.ctx),
            "ai": AIAssistant(),
            "terminal": Terminal(self.ctx),
            "files": FileManager(self.ctx),
            "system": SystemMonitor(self.ctx),
            "security": SecurityCenter(self.ctx),
            "settings": SettingsPage(),
        }

        for page in self.pages.values():
            self.stack.addWidget(page)

        middle_layout.addWidget(self.stack)

        root.addWidget(middle)

        # Status bar
        self.statusbar = StatusBar(self.ctx)
        root.addWidget(self.statusbar)

        self.set_page("dashboard")

        self.taskbar = TaskBar(self.ctx)
        root.addWidget(self.taskbar)

        self.tray = SystemTray(self.ctx)
        root.addWidget(self.tray)

        self.notify_center = NotificationCenter(self.ctx)
        root.addWidget(self.notify_center)

    def _connect_signals(self):
        self.sidebar.navigate.connect(self.set_page)

    def set_page(self, name: str):
        page = self.pages.get(name)
        if page:
            self.stack.setCurrentWidget(page)
