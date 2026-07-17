from datetime import datetime


class NotificationManager:

    def __init__(self, app_context):
        self.ctx = app_context
        self.notifications = []

    def push(self, title: str, message: str, level="info"):
        """Create a new notification"""

        notification = {
            "title": title,
            "message": message,
            "level": level,
            "time": datetime.now().isoformat()
        }

        self.notifications.append(notification)

        # Emit system event (for UI + plugins)
        self.ctx.events.emit("notification", notification)

        # Auto-refresh UI if available
        if hasattr(self.ctx, "main_window"):
            if hasattr(self.ctx.main_window, "notify_center"):
                self.ctx.main_window.notify_center.refresh()

        return notification

    def list(self):
        return self.notifications

    def clear(self):
        self.notifications = []
