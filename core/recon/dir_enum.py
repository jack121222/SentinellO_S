"""Directory enumeration using HTTP probing."""
from __future__ import annotations
from typing import Any, Dict, List
from core.tools.tool_manager import get_tool_manager
from core.logging.logger import get_logger
log = get_logger(__name__)

COMMON_PATHS = [
    "/", "/admin", "/login", "/api", "/api/v1", "/wp-admin", "/wp-login.php",
    "/robots.txt", "/.git", "/config", "/backup", "/phpmyadmin",
    "/.env", "/server-status", "/actuator", "/swagger", "/graphql",
]

class DirEnumerator:
    """Enumerate web directories using gobuster/ffuf or built-in HTTP probing."""

    def __init__(self) -> None:
        """Initialise with the global tool manager."""
        self._tm = get_tool_manager()

    def run(self, url: str) -> Dict[str, Any]:
        """Enumerate directories on *url*.

        Args:
            url: Base URL to scan.

        Returns:
            Dict with found_paths list [{path, status_code}].
        """
        # Try gobuster first
        for tool_name in ("gobuster", "ffuf"):
            tool = self._tm.get_or_none(tool_name)
            if tool and tool.detect():
                try:
                    return tool.run(url)
                except Exception as e:
                    log.warning("%s failed: %s", tool_name, e)

        # Fallback: manual HTTP probing
        found: List[Dict[str, Any]] = []
        try:
            import requests
            base = url.rstrip("/")
            for path in COMMON_PATHS:
                try:
                    r = requests.get(base + path, timeout=3, allow_redirects=False,
                                     headers={"User-Agent": "SentinelOS/1.0"})
                    if r.status_code < 404:
                        found.append({"path": path, "status_code": r.status_code,
                                      "size": len(r.content)})
                except Exception:
                    pass
        except ImportError:
            log.warning("requests not installed — cannot do HTTP probing.")
        return {"found_paths": found, "total": len(found)}
