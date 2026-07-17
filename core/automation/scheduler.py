"""SentinelScheduler — schedule recurring or one-shot scans."""
from __future__ import annotations
import threading
import time
from typing import Any, Callable, Dict, List, Optional
from core.logging.logger import get_logger
log = get_logger(__name__)

class SentinelScheduler:
    """Schedule periodic scan jobs."""

    def __init__(self) -> None:
        """Initialise empty scheduler."""
        self._jobs: Dict[str, Dict[str, Any]] = {}
        self._running = False
        self._thread: Optional[threading.Thread] = None

    def schedule_scan(self, name: str, target: str, profile: str,
                      interval_minutes: int = 60,
                      callback: Optional[Callable] = None) -> None:
        """Schedule a periodic scan.

        Args:
            name: Job name (unique).
            target: Scan target.
            profile: Scan profile name.
            interval_minutes: Minutes between runs.
            callback: Optional callable called with results.
        """
        self._jobs[name] = {
            "target": target, "profile": profile,
            "interval": interval_minutes * 60,
            "callback": callback, "last_run": 0, "runs": 0,
        }
        log.info("Scheduled job '%s' every %dm.", name, interval_minutes)

    def remove_job(self, name: str) -> None:
        """Remove a scheduled job.

        Args:
            name: Job name.
        """
        self._jobs.pop(name, None)
        log.info("Removed job '%s'.", name)

    def list_jobs(self) -> List[Dict[str, Any]]:
        """Return all scheduled jobs.

        Returns:
            List of job info dicts.
        """
        return [{"name": n, **{k: v for k, v in j.items() if k != "callback"}}
                for n, j in self._jobs.items()]

    def _loop(self) -> None:
        while self._running:
            now = time.time()
            for name, job in list(self._jobs.items()):
                if now - job["last_run"] >= job["interval"]:
                    job["last_run"] = now
                    job["runs"] += 1
                    self._run_job(name, job)
            time.sleep(30)

    def _run_job(self, name: str, job: Dict[str, Any]) -> None:
        try:
            from core.recon.manager import ReconManager
            mgr = ReconManager()
            result = mgr.run(job["target"], job["profile"])
            log.info("Scheduled job '%s' run #%d complete.", name, job["runs"])
            if job.get("callback"):
                job["callback"](result)
        except Exception as e:
            log.error("Scheduled job '%s' failed: %s", name, e)

    def start(self) -> None:
        """Start the scheduler loop."""
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stop the scheduler."""
        self._running = False
