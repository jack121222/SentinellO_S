"""MLEngine — coordinates all SentinelOS ML models for comprehensive analysis."""
from __future__ import annotations
from typing import Any, Dict, List
from ml.device_classifier import DeviceClassifier
from ml.risk_scorer import RiskScorer
from ml.anomaly_detector import AnomalyDetector
from ml.attack_predictor import AttackPredictor
from ml.exploit_recommender import ExploitRecommender
from ml.malware_detector import MalwareDetector

# New ML Models
from ml.log_anomaly_detector import LogAnomalyDetector
from ml.cve_predictor import CVEPredictor
from ml.attack_path_generator import AttackPathGenerator
from ml.intelligent_exploit_selector import IntelligentExploitSelector

from core.logging.logger import get_logger
log = get_logger(__name__)

class MLEngine:
    """Aggregate all ML models and produce a comprehensive security analysis."""

    def __init__(self) -> None:
        """Initialise all ML model instances."""
        self._classifier = DeviceClassifier()
        self._risk = RiskScorer()
        self._anomaly = AnomalyDetector()
        self._predictor = AttackPredictor()
        self._recommender = ExploitRecommender()
        self._malware = MalwareDetector()
        
        # Extended Brain Features
        self._log_anomaly = LogAnomalyDetector()
        self._cve_pred = CVEPredictor()
        self._path_gen = AttackPathGenerator()
        self._exploit_sel = IntelligentExploitSelector()
        
        log.info("MLEngine initialised.")

    def analyze(self, recon_report: Dict[str, Any]) -> Dict[str, Any]:
        """Run all ML models on *recon_report*.

        Args:
            recon_report: Full recon report from ReconManager.

        Returns:
            Comprehensive analysis dict.
        """
        hosts = []
        for tool_data in recon_report.get("tool_results", {}).values():
            hosts.extend(tool_data.get("hosts", []))
            
        return {
            "anomalies": self._anomaly.detect(recon_report),
            "risk_scores": self._risk.score_network(recon_report),
            "malware_indicators": self._malware.detect(recon_report),
            "attack_paths": self._path_gen.generate_paths(hosts),
        }

    def full_analysis(self, target: str, recon_report: Dict[str, Any]) -> Dict[str, Any]:
        """Run full per-host analysis on all hosts in *recon_report*.

        Args:
            target: Target identifier.
            recon_report: Full recon report.

        Returns:
            Dict with per-host classifications, attack vectors, and recommendations.
        """
        base = self.analyze(recon_report)
        host_details: list = []
        all_hosts = []
        for tool_data in recon_report.get("tool_results", {}).values():
            all_hosts.extend(tool_data.get("hosts", []))
            
        for host in all_hosts:
            ip = host.get("ip")
            
            # Predict CVEs for open ports
            predicted_cves = []
            for p in host.get("ports", []):
                svc = p.get("service", "unknown")
                banner = p.get("version", "unknown")
                cve_res = self._cve_pred.predict_cves(svc, banner)
                if cve_res["has_vulnerabilities"]:
                    predicted_cves.extend(cve_res["matched_cves"])
            
            details = {
                "ip": ip,
                "device_type": self._classifier.classify(host),
                "attack_vectors": self._predictor.predict_vectors(host),
                "exploit_recommendations": self._recommender.recommend(host),
                "intelligent_exploits": self._exploit_sel.recommend_exploits(host),
                "predicted_cves": predicted_cves,
                "host_risk": self._risk.score_host(host),
            }
            host_details.append(details)
            
        base["target"] = target
        base["host_analysis"] = host_details
        return base
        
    def analyze_logs(self, log_lines: List[str]) -> Dict[str, Any]:
        """Expose log anomaly analysis function.

        Args:
            log_lines: List of system log lines.

        Returns:
            Dict of detected log anomalies.
        """
        return self._log_anomaly.detect_anomalies(log_lines)
