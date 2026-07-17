import asyncio
import threading
from core.engine.ml_sim import VisionPipelineWorker, VoicePipelineWorker

class AsyncEngineRunner(threading.Thread):
    """Background execution engine hosting the asyncio loop and running ML tasks."""

    def __init__(self) -> None:
        super().__init__(daemon=True)
        self.loop = asyncio.new_event_loop()
        self.workers = []

    def run(self) -> None:
        asyncio.set_event_loop(self.loop)

        # Register workers
        vision_worker = VisionPipelineWorker(interval_seconds=8.0)
        voice_worker = VoicePipelineWorker(interval_seconds=4.0)
        
        self.workers.extend([vision_worker, voice_worker])

        for worker in self.workers:
            self.loop.create_task(worker.start())

        self.loop.run_forever()

    def stop(self) -> None:
        for worker in self.workers:
            worker.stop()
        self.loop.call_soon_threadsafe(self.loop.stop)
