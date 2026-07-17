"""
SentinelOS Application Context
Provides shared access to all core services.
"""

from core.ai_executor import AIExecutor
from core.config.config_manager import ConfigManager
from core.logging.logger import get_logger
from core.events.event_bus import EventBus
from core.services.service_manager import ServiceManager
from core.automation_engine import AutomationEngine
from core.plugin_manager import PluginManager
from core.memory_engine import MemoryEngine
from core.command_router import CommandRouter
from core.window_manager import WindowManager
from core.notification_manager import NotificationManager
from core.ai_reasoning_engine import AIReasoningEngine

class AppContext:

    def __init__(self):

        self.config = ConfigManager()
        self.logger = get_logger("sentinel.app")
        self.events = EventBus()
        self.services = ServiceManager()
        self.ai_executor = AIExecutor(self)
        self.plugins = PluginManager(self)
        self.plugins.load_plugins()
        self.memory = MemoryEngine(self)
        self.command_router = CommandRouter(self)
        self.window_manager = WindowManager(self)
        self.notifications = NotificationManager(self)
        self.reasoner = AIReasoningEngine(self)

        # ⚙ Automation engine (IMPORTANT)
        self.automation = AutomationEngine(self)

    def notify(self, title, message, level="info"):
        return self.notifications.push(title, message, level)
