"""Vulnerability enumeration combining nikto and built-in checks."""
from __future__ import annotations
import socket
from typing import Any, Dict, List
from core.tools.tool_manager import get_tool_manager
from core.logging.logger import get_logger
log = get_logger(__name__)

BUILTIN_CHECKS = [
    {"port": 23, "id": "TELNET-OPEN", "title": "Telnet service exposed", "severity": "HIGH",
     "description": "Telnet transmits credentials in plaintext."},
    {"port": 21, "id": "FTP-OPEN", "title": "FTP service open", "severity": "MEDIUM",
     "description": "FTP may allow anonymous access or transmit credentials in plaintext."},
    {"port": 3389, "id": "RDP-OPEN", "title": "RDP exposed", "severity": "HIGH",
     "description": "Remote Desktop Protocol is a common brute-force target."},
    {"port": 445, "id": "SMB-OPEN", "title": "SMB port open", "severity": "HIGH",
     "description": "SMB is commonly exploited (EternalBlue, PrintNightmare)."},
    {"port": 5900, "id": "VNC-OPEN", "title": "VNC exposed", "severity": "HIGH",
     "description": "VNC can allow graphical takeover if misconfigured."},
]

class VulnerabilityEnumerator:
    """Enumerate vulnerabilities using nikto and built-in port checks."""

    def __init__(self) -> None:
        """Initialise with the global tool manager."""
        self._tm = get_tool_manager()

    def run(self, target: str) -> Dict[str, Any]:
        """Enumerate vulnerabilities on *target*.

        Args:
            target: IP or URL.

        Returns:
            Dict with vulnerabilities list.
        """
        vulns: List[Dict[str, Any]] = []

        # nikto if available
        nikto = self._tm.get_or_none("nikto")
        if nikto and nikto.detect():
            try:
                result = nikto.run(target)
                vulns.extend(result.get("vulnerabilities", []))
            except Exception as e:
                log.warning("nikto failed: %s", e)

        # Built-in TCP checks
        host = target.replace("http://", "").replace("https://", "").split("/")[0]
        for check in BUILTIN_CHECKS:
            try:
                with socket.create_connection((host, check["port"]), timeout=2):
                    vulns.append({
                        "id": check["id"], "title": check["title"],
                        "severity": check["severity"], "cvss": 7.5,
                        "description": check["description"],
                    })
            except Exception:
                pass

        log.info("Vuln enum on %s: %d findings.", target, len(vulns))
        return {"vulnerabilities": vulns, "total": len(vulns)}
