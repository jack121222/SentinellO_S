"""Port scanner module — discovers open ports on a target host."""
from __future__ import annotations
from typing import Any, Dict, Optional
from core.tools.tool_manager import get_tool_manager
from core.logging.logger import get_logger
log = get_logger(__name__)

class PortScanner:
    """Scan TCP ports using nmap."""

    def __init__(self) -> None:
        """Initialise with the global tool manager."""
        self._tm = get_tool_manager()

    def run(self, target: str, mode: str = "quick") -> Dict[str, Any]:
        """Run a port scan.

        Args:
            target: IP or hostname.
            mode: ``'quick'`` (top 1000) or ``'full'`` (all 65535).

        Returns:
            Dict with hosts and open_ports summary.
        """
        nmap = self._tm.get_or_none("nmap")
        if not nmap or not nmap.detect():
            log.warning("nmap not available for port scan.")
            return {"hosts": [], "error": "nmap not installed"}
        args: Dict[str, Any] = {"-T4": None, "-sV": None}
        if mode == "full":
            args["-p-"] = None
        else:
            args["--top-ports"] = "1000"
        return nmap.run(target, args)
