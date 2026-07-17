from PyQt6.QtCore import QObject, pyqtSignal
from typing import Dict, Any

class EventBus(QObject):
    """Central event hub bridging async pipeline workers and GUI widgets."""
    # Signals (topic, data)
    event_emitted = pyqtSignal(str, dict)

    _instance = None

    @classmethod
    def get_instance(cls) -> "EventBus":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def publish(self, topic: str, data: Dict[str, Any]) -> None:
        """Publish an event to subscribers. Thread-safe."""
        self.event_emitted.emit(topic, data)
