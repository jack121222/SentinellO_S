"""Rule-based device type classifier."""
from __future__ import annotations
from typing import Any, Dict, List
from ml.base_model import BaseMLModel
from core.logging.logger import get_logger
log = get_logger(__name__)

RULES = [
    {"types": {"printer"}, "ports": {9100, 515, 631}},
    {"types": {"voip"}, "ports": {5060, 5061}},
    {"types": {"camera"}, "ports": {554, 8554}},
    {"types": {"database_server"}, "ports": {3306, 5432, 1433, 27017, 6379}},
    {"types": {"web_server"}, "ports": {80, 443, 8080, 8443}},
    {"types": {"mail_server"}, "ports": {25, 465, 587, 110, 143, 993, 995}},
    {"types": {"router"}, "ports": {23, 161}},
]

class DeviceClassifier(BaseMLModel):
    """Classify host device type from open ports and services."""

    def train(self, X: Any, y: Any) -> None:
        """No training needed for rule-based classifier.

        Args:
            X: Unused.
            y: Unused.
        """
        self._is_trained = True

    def predict(self, X: Any) -> Any:
        """Predict device type from features.

        Args:
            X: Host info dict.

        Returns:
            Device type string.
        """
        return self.classify(X)["device_type"]

    def classify(self, host_info: Dict[str, Any]) -> Dict[str, Any]:
        """Classify a host by its open ports.

        Args:
            host_info: Dict with ``ports`` list (each with ``port`` key).

        Returns:
            Dict with device_type, confidence, features.
        """
        open_ports = {p["port"] for p in host_info.get("ports", []) if p.get("state") == "open"}
        scores: Dict[str, int] = {}
        for rule in RULES:
            overlap = open_ports & rule["ports"]
            if overlap:
                for t in rule["types"]:
                    scores[t] = scores.get(t, 0) + len(overlap)
        if scores:
            device_type = max(scores, key=scores.get)
            confidence = min(1.0, scores[device_type] / 3)
        else:
            # Generic classification by port combos
            if {22, 80, 443}.issubset(open_ports):
                device_type, confidence = "linux_server", 0.75
            elif 22 in open_ports:
                device_type, confidence = "server", 0.6
            elif open_ports:
                device_type, confidence = "unknown_device", 0.3
            else:
                device_type, confidence = "offline", 0.9
        return {"device_type": device_type, "confidence": round(confidence, 2),
                "features": {"open_ports": sorted(open_ports)}}
