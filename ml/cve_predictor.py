"""CVE Predictor and Vulnerability Impact Estimator.

Maps discovered service banners to potential CVE records and estimates CVSS impact.
"""
from __future__ import annotations
import re
from typing import Any, Dict, List
from core.logging.logger import get_logger

log = get_logger(__name__)

# Basic embedded dictionary mapping service names and version patterns to CVEs
VULN_KB = [
    {
        "service": "ssh",
        "pattern": r"openssh[/\s]([0-7]\.[0-9]|[8]\.[0-1])",
        "cves": [
            {"id": "CVE-2020-15778", "cvss": 7.8, "description": "Command injection vulnerability in scp in OpenSSH"},
            {"id": "CVE-2018-15473", "cvss": 5.3, "description": "Username enumeration vulnerability via malformed packets"}
        ]
    },
    {
        "service": "http",
        "pattern": r"apache[/\s](2\.[0-3]\.[0-9]|2\.4\.[0-4][0-9])",
        "cves": [
            {"id": "CVE-2021-41773", "cvss": 7.5, "description": "Path traversal and file disclosure in Apache HTTP Server 2.4.49"}
        ]
    },
    {
        "service": "http",
        "pattern": r"nginx[/\s](1\.[0-9]\.[0-9]|1\.20\.[0-1])",
        "cves": [
            {"id": "CVE-2021-23017", "cvss": 7.5, "description": "Resolver memory corruption vulnerability in nginx DNS parsing"}
        ]
    }
]

class CVEPredictor:
    """Predicts potential CVE vulnerability mappings from service metadata."""

    def predict_cves(self, service_name: str, banner: str) -> Dict[str, Any]:
        """Correlate a service and its version banner against the vulnerability database.

        Args:
            service_name: Name of the service (e.g., 'ssh', 'http').
            banner: Service banner version string.

        Returns:
            Dict containing matched CVE list and overall max CVSS risk.
        """
        matched_cves = []
        max_cvss = 0.0
        
        banner_clean = banner.lower().strip()
        svc_clean = service_name.lower().strip()
        
        for entry in VULN_KB:
            if entry["service"] in svc_clean or entry["service"] in banner_clean:
                if re.search(entry["pattern"], banner_clean):
                    for cve in entry["cves"]:
                        matched_cves.append({
                            "cve_id": cve["id"],
                            "cvss": cve["cvss"],
                            "description": cve["description"]
                        })
                        if cve["cvss"] > max_cvss:
                            max_cvss = cve["cvss"]
                            
        return {
            "service": service_name,
            "banner": banner,
            "matched_cves": matched_cves,
            "max_cvss": max_cvss,
            "has_vulnerabilities": len(matched_cves) > 0
        }
