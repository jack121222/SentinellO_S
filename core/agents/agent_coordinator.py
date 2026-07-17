"""AgentCoordinator — manages all SentinelOS autonomous agents."""
from __future__ import annotations
from typing import Any, Dict, Optional
from core.agents.self_cleaner import SelfCleanerAgent
from core.agents.self_updater import SelfUpdaterAgent
from core.agents.incident_responder import IncidentResponderAgent
from core.logging.logger import get_logger
log = get_logger(__name__)

class AgentCoordinator:
    """Start, stop, and monitor all autonomous SentinelOS agents."""

    def __init__(self, speak_fn=None) -> None:
        """Initialise all agent instances.

        Args:
            speak_fn: Optional TTS callable for incident alerts.
        """
        self._cleaner = SelfCleanerAgent()
        self._updater = SelfUpdaterAgent()
        self._responder = IncidentResponderAgent(speak_fn=speak_fn)

    def start_all(self) -> None:
        """Start all agents in background threads."""
        self._cleaner.start()
        self._updater.start()
        log.info("All agents started.")

    def stop_all(self) -> None:
        """Stop all running agents."""
        self._cleaner.stop()
        self._updater.stop()
        self._responder.stop()
        log.info("All agents stopped.")

    def status(self) -> Dict[str, Any]:
        """Return status of all agents with a richer summary."""
        return {
            "self_cleaner": self._cleaner._running,
            "self_updater": self._updater._running,
            "incident_responder": self._responder._running,
            "agents_active": any([
                self._cleaner._running,
                self._updater._running,
                self._responder._running,
            ]),
            "capabilities": [
                "auto_cleanup",
                "tool_monitoring",
                "incident_alerts",
                "self_healing_support",
            ],
        }

    def run_clean_now(self) -> Dict[str, Any]:
        """Trigger an immediate clean cycle.

        Returns:
            Clean result dict.
        """
        return self._cleaner.run_now()

    def check_tools(self) -> list:
        """Return tool installation status.

        Returns:
            List of tool status dicts.
        """
        return self._updater.check_wrapper_updates()
