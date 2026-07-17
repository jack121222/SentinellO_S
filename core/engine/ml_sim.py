import asyncio
import random
from typing import Dict, Any
from core.engine.base import BasePipeline
from core.engine.bus import EventBus

class VisionPipelineWorker(BasePipeline):
    """Simulates webcam attention tracking, postural alignment, and unauthorized entrant detection."""

    def topic(self) -> str:
        return "vision.data"

    async def process(self) -> Dict[str, Any]:
        # Simulating frame processing rate
        states = ["Attentive", "Looking Away", "Slouching", "Unidentified Person"]
        state = random.choices(states, weights=[0.70, 0.15, 0.10, 0.05])[0]
        posture_score = random.randint(55, 100) if state != "Unidentified Person" else 95

        return {
            "state": state,
            "posture_score": posture_score,
            "dim_screen": (state == "Looking Away"),
            "lock_trigger": (state == "Unidentified Person")
        }


class VoicePipelineWorker(BasePipeline):
    """Simulates room volume spikes and Whisper audio transcribing actions."""

    def topic(self) -> str:
        return "voice.data"

    async def process(self) -> Dict[str, Any]:
        db = random.uniform(20.0, 75.0)
        action_pool = [
            "Send updated code spec to server repository",
            "Review Llama-3 local model integration details",
            "Optimize QPainter drawing loops on canvas",
            "Audit memory allocation metrics before test run"
        ]
        
        # 15% chance to extract an actionable todo item
        action = None
        if random.random() < 0.15:
            action = random.choice(action_pool)

        return {
            "db_level": db,
            "mode": "Focus Mode" if db < 45.0 else "Discussion Mode",
            "new_action": action
        }
