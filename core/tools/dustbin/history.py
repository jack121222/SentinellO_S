"""Cleanup history tracker — persists each Smart Dustbin session to disk."""
from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import List, Optional

from core.logging.logger import get_logger

log = get_logger(__name__)

HISTORY_PATH = Path.home() / ".sentinel" / "dustbin_history.json"


@dataclass
class CleanSession:
    """Record of one completed cleaning run."""
    timestamp: float
    files_removed: int
    folders_cleaned: int
    bytes_freed: int
    time_taken: float
    mode: str = "quick"     # "quick" | "deep"
    errors: int = 0

    # ── Human-readable helpers ────────────────────────────────────────────────

    def datetime_str(self) -> str:
        import datetime
        return datetime.datetime.fromtimestamp(self.timestamp).strftime("%Y-%m-%d %H:%M")

    def human_size(self) -> str:
        b = float(self.bytes_freed)
        for unit in ("B", "KB", "MB", "GB"):
            if b < 1024:
                return f"{b:.1f} {unit}"
            b /= 1024
        return f"{b:.1f} TB"

    def days_ago(self) -> int:
        return int((time.time() - self.timestamp) / 86400)


class CleanHistory:
    """Persists up to 50 :class:`CleanSession` records as JSON."""

    _MAX_SESSIONS = 50

    def __init__(self) -> None:
        self._sessions: List[CleanSession] = []
        self._load()

    # ── Public API ────────────────────────────────────────────────────────────

    def add(self, session: CleanSession) -> None:
        """Prepend *session* and persist.  Keeps at most 50 records."""
        self._sessions.insert(0, session)
        self._sessions = self._sessions[: self._MAX_SESSIONS]
        self._save()

    def sessions(self) -> List[CleanSession]:
        return list(self._sessions)

    def last_session(self) -> Optional[CleanSession]:
        return self._sessions[0] if self._sessions else None

    def total_freed(self) -> int:
        return sum(s.bytes_freed for s in self._sessions)

    # ── Persistence ───────────────────────────────────────────────────────────

    def _load(self) -> None:
        try:
            if HISTORY_PATH.exists():
                raw = json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
                self._sessions = [
                    CleanSession(**s) for s in raw.get("sessions", [])
                ]
        except Exception as exc:
            log.debug("Dustbin history load failed: %s", exc)

    def _save(self) -> None:
        try:
            HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
            data = {"sessions": [asdict(s) for s in self._sessions]}
            HISTORY_PATH.write_text(
                json.dumps(data, indent=2), encoding="utf-8"
            )
        except Exception as exc:
            log.debug("Dustbin history save failed: %s", exc)
