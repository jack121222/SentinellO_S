import asyncio
from abc import ABC, abstractmethod
from typing import Dict, Any
from core.engine.bus import EventBus

class BasePipeline(ABC):
    """Abstract baseline class for asynchronous hardware monitoring and local AI feeds."""

    def __init__(self, interval_seconds: float = 1.0) -> None:
        self.interval = interval_seconds
        self.bus = EventBus.get_instance()
        self.is_running = False

    async def start(self) -> None:
        self.is_running = True
        while self.is_running:
            try:
                data = await self.process()
                self.bus.publish(self.topic(), data)
            except Exception as e:
                self.bus.publish("error", {"source": self.topic(), "message": str(e)})
            await asyncio.sleep(self.interval)

    def stop(self) -> None:
        self.is_running = False

    @abstractmethod
    def topic(self) -> str:
        """The event channel identifier for publishing."""
        pass

    @abstractmethod
    async def process(self) -> Dict[str, Any]:
        """Perform asynchronous task (e.g. system read or local ML inference)."""
        pass
