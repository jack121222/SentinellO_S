"""SelfUpdaterAgent — checks for binary updates and refreshes knowledge base."""
from __future__ import annotations
import shutil
import subprocess
import threading
import time
from typing import Any, Dict, List
from core.logging.logger import get_logger
log = get_logger(__name__)

TRACKED_TOOLS = ["nmap", "masscan", "nikto", "sqlmap", "hydra", "john", "hashcat",
                 "gobuster", "ffuf", "amass", "subfinder", "tshark"]

class SelfUpdaterAgent:
    """Check tool versions and suggest/apply updates."""

    def __init__(self, interval_hours: float = 24) -> None:
        """Initialise updater.

        Args:
            interval_hours: Hours between update checks.
        """
        self._interval = interval_hours * 3600
        self._running = False
        self._thread: threading.Thread = None

    def check_wrapper_updates(self) -> List[Dict[str, str]]:
        """Check which tools are installed and their versions.

        Returns:
            List of {tool, installed, version} dicts.
        """
        results: List[Dict[str, str]] = []
        for tool in TRACKED_TOOLS:
            path = shutil.which(tool)
            version = "unknown"
            if path:
                try:
                    r = subprocess.run([path, "--version"], capture_output=True,
                                       text=True, timeout=5)
                    version = (r.stdout + r.stderr).strip().split("\n")[0][:80]
                except Exception:
                    pass
            results.append({"tool": tool, "installed": bool(path), "version": version,
                             "path": path or "not found"})
        return results

    def auto_update(self, confirm: bool = False) -> Dict[str, Any]:
        """Update missing tools via apt if confirm=True.

        Args:
            confirm: If False, only report; if True, attempt install.

        Returns:
            Dict with actions taken.
        """
        check = self.check_wrapper_updates()
        missing = [t["tool"] for t in check if not t["installed"]]
        if not confirm:
            return {"missing": missing, "action": "none — set confirm=True to install"}
        installed = []
        for tool in missing:
            try:
                r = subprocess.run(["sudo", "apt-get", "install", "-y", tool],
                                   capture_output=True, text=True, timeout=120)
                if r.returncode == 0:
                    installed.append(tool)
            except Exception as e:
                log.warning("Could not install %s: %s", tool, e)
        return {"missing": missing, "installed": installed}

    def _loop(self) -> None:
        while self._running:
            time.sleep(self._interval)
            if self._running:
                log.info("SelfUpdater running check...")
                self.check_wrapper_updates()

    def start(self) -> None:
        """Start background update check thread."""
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        log.info("SelfUpdaterAgent started.")

    def stop(self) -> None:
        """Stop background thread."""
        self._running = False
