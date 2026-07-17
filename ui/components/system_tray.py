from PySide6.QtWidgets import QWidget, QHBoxLayout, QPushButton


class SystemTray(QWidget):

    def __init__(self, app_context):
        super().__init__()

        self.ctx = app_context
        self.layout = QHBoxLayout(self)
        self.layout.setContentsMargins(5, 2, 5, 2)

        self.refresh()

    def refresh(self):
        """Rebuild tray from services + system state"""

        # clear old widgets
        for i in reversed(range(self.layout.count())):
            item = self.layout.itemAt(i).widget()
            if item:
                item.deleteLater()

        # ─────────────────────────
        # SERVICES
        # ─────────────────────────
        services = getattr(self.ctx, "services", None)

        if services:
            for name in getattr(services, "running", {}).keys():
                btn = QPushButton(f"⚙ {name}")
                btn.clicked.connect(lambda checked, n=name: self.toggle_service(n))
                self.layout.addWidget(btn)

        # ─────────────────────────
        # PLUGINS STATUS
        # ─────────────────────────
        plugin_btn = QPushButton("🧩 Plugins")
        plugin_btn.clicked.connect(self.show_plugins)
        self.layout.addWidget(plugin_btn)

        # ─────────────────────────
        # SYSTEM BUTTON
        # ─────────────────────────
        sys_btn = QPushButton("🖥 System")
        sys_btn.clicked.connect(self.open_system)
        self.layout.addWidget(sys_btn)

        self.layout.addStretch()

    def toggle_service(self, name):
        """Start/stop service via ServiceManager"""

        if hasattr(self.ctx.services, "toggle"):
            self.ctx.services.toggle(name)

    def show_plugins(self):
        """Open plugin view via WindowManager"""
        self.ctx.window_manager.open("plugins")

    def open_system(self):
        """Open system monitor"""
        self.ctx.window_manager.open("system")
