"""Service version detection using nmap -sV."""
from __future__ import annotations
from typing import Any, Dict
from core.tools.tool_manager import get_tool_manager
from core.logging.logger import get_logger
log = get_logger(__name__)

class VersionDetector:
    """Detect service versions on open ports."""

    def __init__(self) -> None:
        """Initialise with the global tool manager."""
        self._tm = get_tool_manager()

    def run(self, target: str) -> Dict[str, Any]:
        """Run service version detection.

        Args:
            target: IP or hostname.

        Returns:
            Dict with hosts containing services with version info.
        """
        nmap = self._tm.get_or_none("nmap")
        if not nmap or not nmap.detect():
            return {"hosts": [], "error": "nmap not installed"}
        return nmap.run(target, {"-sV": None, "-T4": None, "--version-intensity": "5"})
