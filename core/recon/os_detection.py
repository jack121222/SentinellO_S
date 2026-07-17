"""OS detection module using nmap -O."""
from __future__ import annotations
from typing import Any, Dict
from core.tools.tool_manager import get_tool_manager
from core.logging.logger import get_logger
log = get_logger(__name__)

class OSDetector:
    """Detect the operating system of a remote host."""

    def __init__(self) -> None:
        """Initialise with the global tool manager."""
        self._tm = get_tool_manager()

    def run(self, target: str) -> Dict[str, Any]:
        """Run OS fingerprinting.

        Args:
            target: IP or hostname (requires root for raw sockets).

        Returns:
            Dict with hosts and os field populated.
        """
        nmap = self._tm.get_or_none("nmap")
        if not nmap or not nmap.detect():
            return {"hosts": [], "error": "nmap not installed"}
        return nmap.run(target, {"-O": None, "-T4": None})
