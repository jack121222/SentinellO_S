"""Network anomaly detector using rule-based Z-score analysis."""
from __future__ import annotations
from typing import Any, Dict, List
from ml.base_model import BaseMLModel
from core.logging.logger import get_logger
log = get_logger(__name__)

C2_PORTS = {4444, 1337, 31337, 6667, 6697, 9001, 9050, 1234, 4321}
SUSPICIOUS_COMBOS = [
    ({4444}, "Metasploit default listener port detected"),
    ({31337, 1337}, "Elite hacker ports — possible backdoor"),
    ({9001, 9050}, "Tor relay/proxy ports detected"),
]

class AnomalyDetector(BaseMLModel):
    """Detect anomalous port patterns in scan results."""

    def train(self, X: Any, y: Any) -> None:
        """No training required.

        Args:
            X: Unused.
            y: Unused.
        """
        self._is_trained = True

    def predict(self, X: Any) -> Any:
        """Predict anomaly score.

        Args:
            X: Scan result dict.

        Returns:
            Number of anomalies detected.
        """
        return len(self.detect(X)["anomalies"])

    def detect(self, scan_results: Dict[str, Any]) -> Dict[str, Any]:
        """Detect anomalies in *scan_results*.

        Args:
            scan_results: Recon report or tool result dict.

        Returns:
            Dict with anomalies list [{description, severity, score}].
        """
        anomalies: List[Dict[str, Any]] = []
        all_hosts = []
        for tool_data in scan_results.get("tool_results", {}).values():
            all_hosts.extend(tool_data.get("hosts", []))
        if not all_hosts:
            hosts_data = scan_results.get("hosts", [])
            if hosts_data:
                all_hosts = hosts_data

        for host in all_hosts:
            open_ports = {p["port"] for p in host.get("ports", []) if p.get("state") == "open"}
            c2 = open_ports & C2_PORTS
            if c2:
                anomalies.append({"description": f"C2 ports detected on {host.get('ip')}: {sorted(c2)}",
                                   "severity": "CRITICAL", "score": 9.5})
            if len(open_ports) > 25:
                anomalies.append({"description": f"Excessive open ports on {host.get('ip')}: {len(open_ports)}",
                                   "severity": "HIGH", "score": 7.0})
            for ports_set, msg in SUSPICIOUS_COMBOS:
                if ports_set.issubset(open_ports):
                    anomalies.append({"description": f"{msg} on {host.get('ip')}",
                                       "severity": "HIGH", "score": 8.0})
        return {"anomalies": anomalies, "total": len(anomalies)}
