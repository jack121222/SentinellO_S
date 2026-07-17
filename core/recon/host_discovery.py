"""Host discovery module — finds live hosts on a network segment."""
from __future__ import annotations
import socket
from typing import Any, Dict, List
from core.tools.tool_manager import get_tool_manager
from core.logging.logger import get_logger
log = get_logger(__name__)

class HostDiscovery:
    """Discover live hosts using nmap ping scan or socket fallback."""

    def __init__(self) -> None:
        """Initialise with the global tool manager."""
        self._tm = get_tool_manager()

    def run(self, target: str) -> Dict[str, Any]:
        """Discover live hosts on *target*.

        Args:
            target: IP, CIDR range, or hostname.

        Returns:
            Dict with hosts list (each: {ip, hostname, state}).
        """
        nmap = self._tm.get_or_none("nmap")
        if nmap and nmap.detect():
            try:
                result = nmap.run(target, {"-sn": None, "-T4": None})
                return result
            except Exception as exc:
                log.warning("nmap host discovery failed: %s — trying socket.", exc)
        # Socket fallback
        try:
            ip = socket.gethostbyname(target)
            return {"hosts": [{"ip": ip, "hostname": target, "state": "up"}], "total": 1}
        except Exception:
            return {"hosts": [], "total": 0}
