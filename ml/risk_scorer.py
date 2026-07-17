"""CVSS-style risk scorer for hosts and networks."""
from __future__ import annotations
from typing import Any, Dict, List
from core.logging.logger import get_logger
log = get_logger(__name__)

CRITICAL_PORTS = {22, 23, 445, 3389, 5900, 1433, 3306, 5432, 6379, 27017, 4444, 1337, 31337}
HIGH_RISK_PORTS = {80, 443, 8080, 8443, 21, 25, 110, 143}

def _risk_level(score: float) -> str:
    if score >= 9.0: return "Critical"
    if score >= 7.0: return "High"
    if score >= 4.0: return "Medium"
    return "Low"

class RiskScorer:
    """Calculate risk scores for hosts based on exposure and vulnerability data."""

    def score_host(self, host_data: Dict[str, Any]) -> Dict[str, Any]:
        """Score an individual host.

        Args:
            host_data: Dict with ports, vulnerabilities, os fields.

        Returns:
            Dict with score (0-10), risk_level, factors.
        """
        score = 0.0
        factors: List[str] = []
        ports = host_data.get("ports", [])
        open_ports = {p["port"] for p in ports if p.get("state") == "open"}
        vulns = host_data.get("vulnerabilities", [])

        # Port-based scoring
        crit = open_ports & CRITICAL_PORTS
        if crit:
            score += min(4.0, len(crit) * 1.5)
            factors.append(f"Critical ports open: {sorted(crit)}")
        high = open_ports & HIGH_RISK_PORTS
        if high:
            score += min(2.0, len(high) * 0.5)
            factors.append(f"High-risk ports open: {sorted(high)}")
        if len(open_ports) > 20:
            score += 1.5
            factors.append(f"Excessive open ports: {len(open_ports)}")

        # Vulnerability-based scoring
        for v in vulns:
            sev = v.get("severity", "").upper()
            if sev == "CRITICAL":
                score += 2.0
            elif sev == "HIGH":
                score += 1.5
            elif sev == "MEDIUM":
                score += 0.5
        if vulns:
            factors.append(f"{len(vulns)} vulnerabilities found")

        score = min(10.0, score)
        return {"score": round(score, 1), "risk_level": _risk_level(score), "factors": factors}

    def score_network(self, recon_report: Dict[str, Any]) -> Dict[str, Any]:
        """Score an entire network from a recon report.

        Args:
            recon_report: Full recon report dict from ReconManager.

        Returns:
            Dict with per-host scores and overall network_risk_level.
        """
        host_scores: List[Dict[str, Any]] = []
        tool_results = recon_report.get("tool_results", {})
        for tool_data in tool_results.values():
            for host in tool_data.get("hosts", []):
                hs = self.score_host(host)
                hs["ip"] = host.get("ip", "unknown")
                host_scores.append(hs)
        if host_scores:
            max_score = max(h["score"] for h in host_scores)
        else:
            max_score = 0.0
        return {"host_scores": host_scores, "network_risk_level": _risk_level(max_score),
                "max_score": max_score, "hosts_analysed": len(host_scores)}
