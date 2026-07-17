"""SentinelOS logging subsystem.

Provides a single, pre‑configured logger that writes:
* Colourised human‑readable lines to the console.
* Structured JSON lines to a rotating file at ``logs/sentinelos.jsonl``.

Usage::

    from core.logging.logger import get_logger
    log = get_logger(__name__)
    log.info("Scan started", target="192.168.1.0/24")
"""

from __future__ import annotations

import json
import logging
import logging.handlers
import os
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict


# ── Constants ─────────────────────────────────────────────────────────────────

LOG_DIR = Path(os.environ.get("SENTINEL_LOG_DIR", "logs"))
LOG_DIR.mkdir(parents=True, exist_ok=True)

LOG_FILE = LOG_DIR / "sentinelos.jsonl"
MAX_BYTES = 10 * 1024 * 1024   # 10 MB per file
BACKUP_COUNT = 5                # keep last 5 rotated files


# ── JSON formatter ─────────────────────────────────────────────────────────────

class JsonFormatter(logging.Formatter):
    """Format log records as newline‑delimited JSON for structured logging."""

    def format(self, record: logging.LogRecord) -> str:
        """Return a JSON string for the log record."""
        payload: Dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key, value in record.__dict__.items():
            if key not in {
                "name", "msg", "args", "levelname", "levelno", "pathname",
                "filename", "module", "exc_info", "exc_text", "stack_info",
                "lineno", "funcName", "created", "msecs", "relativeCreated",
                "thread", "threadName", "processName", "process", "message",
                "taskName",
            }:
                payload[key] = value
        if record.exc_info:
            payload["exc"] = traceback.format_exception(*record.exc_info)
        return json.dumps(payload, default=str)


# ── Colour formatter ───────────────────────────────────────────────────────────

_COLOURS: Dict[str, str] = {
    "DEBUG":    "\033[36m",
    "INFO":     "\033[32m",
    "WARNING":  "\033[33m",
    "ERROR":    "\033[31m",
    "CRITICAL": "\033[35m",
}
_RESET = "\033[0m"


class ColourFormatter(logging.Formatter):
    """Format log records with ANSI colour codes for terminal output."""

    FMT = "{colour}[{level}]{reset} {ts} {name} \u00bb {msg}"

    def format(self, record: logging.LogRecord) -> str:
        """Return a colourised string for the log record."""
        colour = _COLOURS.get(record.levelname, "")
        ts = datetime.fromtimestamp(record.created, tz=timezone.utc).strftime("%H:%M:%S")
        return self.FMT.format(
            colour=colour,
            level=record.levelname[0],
            reset=_RESET,
            ts=ts,
            name=record.name,
            msg=record.getMessage(),
        )


# ── Logger factory ─────────────────────────────────────────────────────────────

def _build_root_logger() -> logging.Logger:
    """Configure and return the root ``sentinel`` logger."""
    root = logging.getLogger("sentinel")
    if root.handlers:
        return root
    root.setLevel(logging.DEBUG)
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(logging.INFO)
    console.setFormatter(ColourFormatter())
    root.addHandler(console)
    file_handler = logging.handlers.RotatingFileHandler(
        LOG_FILE,
        maxBytes=MAX_BYTES,
        backupCount=BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(JsonFormatter())
    root.addHandler(file_handler)
    return root


_ROOT = _build_root_logger()


def get_logger(name: str) -> logging.Logger:
    """Return a child logger namespaced under ``sentinel``.

    Args:
        name: Typically ``__name__`` of the calling module.

    Returns:
        A :class:`logging.Logger` instance.
    """
    return _ROOT.getChild(name.replace("sentinel.", ""))
