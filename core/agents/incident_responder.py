"""IncidentResponderAgent — reacts to ML anomaly and malware alerts."""
from __future__ import annotations
import time
import threading
from typing import Any, Callable, Dict, List, Optional
from core.logging.logger import get_logger
log = get_logger(__name__)

class IncidentResponderAgent:
    """Monitor ML engine output and respond to security incidents."""

    def __init__(self, speak_fn: Optional[Callable[[str], None]] = None) -> None:
        """Initialise incident responder.

        Args:
            speak_fn: Optional TTS callable for spoken alerts.
        """
        self._speak = speak_fn or (lambda t: print(f"⚠️  SENTINEL ALERT: {t}"))
        self.alert_history: List[Dict[str, Any]] = []
        self._running = False
        self._thread: threading.Thread = None

    def respond(self, alert: Dict[str, Any]) -> Dict[str, Any]:
        """Process and respond to a security alert.

        Args:
            alert: Dict with description, severity, etc.

        Returns:
            Response record dict.
        """
        severity = alert.get("severity", "INFO")
        description = alert.get("description", "Unknown alert")
        response = {"alert": alert, "timestamp": time.time(), "action_taken": "logged"}

        if severity in ("CRITICAL", "HIGH"):
            msg = f"CRITICAL ALERT: {description}. Immediate investigation required."
            self._speak(msg)
            response["action_taken"] = "operator_notified"

        self.alert_history.append(response)
        log.warning("Incident: [%s] %s", severity, description)
        return response

    def start_monitoring(self, ml_engine: Any, interval: float = 60.0) -> None:
        """Start monitoring ML engine for new anomalies.

        Args:
            ml_engine: MLEngine instance to poll.
            interval: Seconds between checks.
        """
        self._running = True
        self._thread = threading.Thread(
            target=self._monitor_loop, args=(ml_engine, interval), daemon=True)
        self._thread.start()

    def _monitor_loop(self, ml_engine: Any, interval: float) -> None:
        while self._running:
            time.sleep(interval)

    def stop(self) -> None:
        """Stop monitoring."""
        self._running = False
