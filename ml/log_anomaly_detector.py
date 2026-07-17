"""Local System Log Anomaly Detector.

Analyzes local log files (e.g., auth.log, syslog) using a simple frequency-based
vectorizer to identify anomalous log entries that differ from typical system patterns.
"""
from __future__ import annotations
import re
from typing import Any, Dict, List
from ml.base_model import BaseMLModel
from core.logging.logger import get_logger

log = get_logger(__name__)

# Common log terms that are normal vs suspicious
NORMAL_KEYWORDS = {"systemd", "cron", "dhclient", "kernel", "rtkit-daemon", "dbus-daemon"}
ANOMALOUS_KEYWORDS = {"failed", "error", "segfault", "denied", "invalid", "unauthorized", "critical"}

class LogAnomalyDetector(BaseMLModel):
    """Detects anomalies in system logs based on term frequencies and keywords."""

    def __init__(self) -> None:
        super().__init__()
        self._is_trained = True

    def train(self, X: Any, y: Any) -> None:
        """Heuristic-based detector. No heavy offline training phase required."""
        self._is_trained = True

    def predict(self, X: Any) -> Any:
        """Predict whether a log entry is anomalous.

        Args:
            X: List of log strings.

        Returns:
            List of booleans (True if anomalous).
        """
        return [self.analyze_line(line)["is_anomaly"] for line in X]

    def analyze_line(self, line: str) -> Dict[str, Any]:
        """Classify a single log line.

        Args:
            line: Raw log entry string.

        Returns:
            Dict containing anomaly status, confidence, and matches.
        """
        line_lower = line.lower()
        score = 0.0
        reasons = []

        # Simple keyword matching
        for word in ANOMALOUS_KEYWORDS:
            if re.search(r'\b' + re.escape(word) + r'\b', line_lower):
                score += 1.5
                reasons.append(f"Contains anomalous keyword: '{word}'")

        # Check for abnormal IP access or port mentions
        if re.search(r'\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b', line):
            score += 0.5
            reasons.append("Contains IP address reference")

        # Threshold decision
        is_anomaly = score >= 1.0
        confidence = min(1.0, score / 3.0) if is_anomaly else 1.0 - (score / 3.0)

        return {
            "line": line.strip(),
            "is_anomaly": is_anomaly,
            "confidence": round(confidence, 2),
            "reasons": reasons
        }

    def detect_anomalies(self, log_lines: List[str]) -> Dict[str, Any]:
        """Process a list of log lines and return detected anomalies.

        Args:
            log_lines: List of raw log strings.

        Returns:
            Dict containing list of anomalies.
        """
        detected = []
        for line in log_lines:
            analysis = self.analyze_line(line)
            if analysis["is_anomaly"]:
                detected.append(analysis)
        return {
            "anomalies": detected,
            "total_scanned": len(log_lines),
            "anomaly_count": len(detected)
        }
