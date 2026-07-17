"""SelfCleanerAgent — autonomously cleans temp files, logs, and processes."""
from __future__ import annotations
import os
import glob
import time
import threading
from typing import Any, Dict
from core.logging.logger import get_logger
log = get_logger(__name__)

class SelfCleanerAgent:
    """Background agent that keeps SentinelOS clean automatically."""

    def __init__(self, interval_hours: float = 6) -> None:
        """Initialise cleaner.

        Args:
            interval_hours: Hours between automatic clean cycles.
        """
        self._interval = interval_hours * 3600
        self._thread: threading.Thread = None
        self._running = False

    def run_now(self) -> Dict[str, Any]:
        """Run a full clean cycle immediately.

        Returns:
            Dict with files_removed and bytes_freed counts.
        """
        files_removed = 0
        bytes_freed = 0
        for pattern in ["/tmp/sentinel_*", "/tmp/nmap_*", "/tmp/sqlmap_*"]:
            for path in glob.glob(pattern):
                try:
                    age = time.time() - os.path.getmtime(path)
                    if age > 86400:  # older than 24h
                        size = os.path.getsize(path) if os.path.isfile(path) else 0
                        os.remove(path) if os.path.isfile(path) else None
                        files_removed += 1
                        bytes_freed += size
                except Exception as e:
                    log.debug("Clean error for %s: %s", path, e)
        log.info("Clean complete: %d files, %d bytes freed.", files_removed, bytes_freed)
        return {"files_removed": files_removed, "bytes_freed": bytes_freed}

    def _loop(self) -> None:
        """Background clean loop."""
        while self._running:
            time.sleep(self._interval)
            if self._running:
                self.run_now()

    def start(self) -> None:
        """Start the background cleaning thread."""
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        log.info("SelfCleanerAgent started (interval=%.1fh).", self._interval / 3600)

    def stop(self) -> None:
        """Stop the background cleaning thread."""
        self._running = False
        log.info("SelfCleanerAgent stopped.")
