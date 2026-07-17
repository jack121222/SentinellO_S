"""Operator task journal — persistent log of commands, errors, and fixes.

Human-readable markdown plus structured JSON for AI briefings on startup.
"""
from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.logging.logger import get_logger

log = get_logger(__name__)

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
JOURNAL_JSON = DATA_DIR / "operator_tasks.json"
JOURNAL_MD = DATA_DIR / "operator_tasks.md"
MAX_ENTRIES = 500


class TaskJournal:
    """Records every operator task with errors and auto-corrections."""

    def __init__(self) -> None:
        self._entries: List[Dict[str, Any]] = []
        self._load()

    def _load(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if JOURNAL_JSON.exists():
            try:
                data = json.loads(JOURNAL_JSON.read_text())
                self._entries = data.get("entries", [])
            except Exception as e:
                log.warning("Task journal load failed: %s", e)
                self._entries = []

    def _save(self) -> None:
        if len(self._entries) > MAX_ENTRIES:
            self._entries = self._entries[-MAX_ENTRIES:]
        try:
            JOURNAL_JSON.write_text(
                json.dumps(
                    {"updated": time.time(), "entries": self._entries},
                    indent=2,
                    default=str,
                )
            )
            self._write_markdown()
        except Exception as e:
            log.warning("Task journal save failed: %s", e)

    def _write_markdown(self) -> None:
        lines = [
            "# SentinelOS Operator Task Journal",
            "",
            f"*Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*",
            "",
            "All commands, errors, and auto-corrections performed by SENTINEL.",
            "",
            "---",
            "",
        ]
        for entry in reversed(self._entries[-50:]):
            ts = datetime.fromtimestamp(entry.get("timestamp", 0)).strftime(
                "%Y-%m-%d %H:%M:%S"
            )
            status = "OK" if entry.get("success") else "FAILED"
            lines += [
                f"## [{ts}] {status} — `{entry.get('command', '')}`",
                "",
            ]
            if entry.get("corrected_command") and entry["corrected_command"] != entry.get("command"):
                lines += [
                    f"**Auto-corrected to:** `{entry['corrected_command']}`",
                    "",
                ]
            if entry.get("errors"):
                lines.append("### Errors")
                for err in entry["errors"]:
                    lines.append(f"- {err}")
                lines.append("")
            if entry.get("fixes"):
                lines.append("### Fixes applied")
                for fix in entry["fixes"]:
                    lines.append(f"- {fix}")
                lines.append("")
            if entry.get("output"):
                lines += [
                    "### Output",
                    "```",
                    str(entry["output"])[:800],
                    "```",
                    "",
                ]
            lines.append("---")
            lines.append("")

        JOURNAL_MD.write_text("\n".join(lines))

    def log(
        self,
        command: str,
        success: bool,
        output: str = "",
        errors: Optional[List[str]] = None,
        fixes: Optional[List[str]] = None,
        corrected_command: str = "",
        source: str = "terminal",
    ) -> None:
        """Append a task record."""
        entry = {
            "timestamp": time.time(),
            "command": command,
            "corrected_command": corrected_command or command,
            "success": success,
            "output": (output or "")[:2000],
            "errors": errors or [],
            "fixes": fixes or [],
            "source": source,
        }
        self._entries.append(entry)
        self._save()
        log.info("Task logged: %s [%s]", command[:60], "OK" if success else "FAIL")

    def recent(self, n: int = 10) -> List[Dict[str, Any]]:
        return list(self._entries[-n:])

    def pending_errors(self) -> List[Dict[str, Any]]:
        return [e for e in self._entries if not e.get("success")][-10:]

    def stats(self) -> Dict[str, int]:
        total = len(self._entries)
        failed = sum(1 for e in self._entries if not e.get("success"))
        fixed = sum(1 for e in self._entries if e.get("fixes"))
        return {"total": total, "failed": failed, "auto_fixed": fixed}

    def generate_briefing(self, salutation: str = "Operator") -> str:
        """Spoken summary for startup or AI panel open."""
        if not self._entries:
            return (
                f"{salutation}, your task journal is empty. "
                f"I will record every command, error, and fix from here on."
            )

        stats = self.stats()
        recent = self.recent(5)
        parts = [
            f"{salutation}, I reviewed your task journal. "
            f"You have {stats['total']} recorded tasks. "
            f"{stats['failed']} had errors, and I auto-fixed {stats['auto_fixed']} of them.",
        ]

        pending = self.pending_errors()
        if pending:
            last = pending[-1]
            parts.append(
                f"Your most recent failed task was: {last.get('command', 'unknown')}. "
                f"The error was: {(last.get('errors') or ['unknown'])[0][:100]}."
            )

        if recent:
            parts.append("Recent activity:")
            for entry in reversed(recent[-3:]):
                status = "succeeded" if entry.get("success") else "failed"
                cmd = entry.get("command", "")[:60]
                parts.append(f"- {cmd} — {status}.")

        parts.append(
            f"Full details are in {JOURNAL_MD.name}. "
            f"Ask me to open the task journal anytime."
        )
        return " ".join(parts)

    def path_markdown(self) -> str:
        return str(JOURNAL_MD)

    def path_json(self) -> str:
        return str(JOURNAL_JSON)


_journal: Optional[TaskJournal] = None


def get_task_journal() -> TaskJournal:
    global _journal
    if _journal is None:
        _journal = TaskJournal()
    return _journal
