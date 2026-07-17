"""Persistent memory store for SentinelOS Brain.

Stores conversation history, learned facts, and operator preferences
in a JSON file so SENTINEL remembers everything across sessions.
"""
from __future__ import annotations
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from core.logging.logger import get_logger

log = get_logger(__name__)
MEMORY_PATH = Path.home() / ".sentinel" / "memory.json"
MAX_HISTORY = 2000  # max conversation turns to keep


class MemoryStore:
    """Persistent JSON-backed memory for the AI brain."""

    def __init__(self) -> None:
        """Load or create the memory store."""
        self._data: Dict[str, Any] = {
            "conversations": [],
            "facts": {},
            "tasks_done": [],
            "operator_prefs": {},
            "scan_results": [],
            "total_sessions": 0,
        }
        self._load()

    # ── Persistence ───────────────────────────────────────────────────────────

    def _load(self) -> None:
        """Load memory from disk."""
        if MEMORY_PATH.exists():
            try:
                self._data = json.loads(MEMORY_PATH.read_text())
                log.info("Memory loaded: %d conversations.", len(self._data.get("conversations", [])))
            except Exception as e:
                log.warning("Memory load failed: %s", e)

    def save(self) -> None:
        """Persist memory to disk."""
        MEMORY_PATH.parent.mkdir(parents=True, exist_ok=True)
        # Trim history
        if len(self._data["conversations"]) > MAX_HISTORY:
            self._data["conversations"] = self._data["conversations"][-MAX_HISTORY:]
        try:
            MEMORY_PATH.write_text(json.dumps(self._data, indent=2, default=str))
        except Exception as e:
            log.warning("Memory save failed: %s", e)

    # ── Conversation ──────────────────────────────────────────────────────────

    def add_turn(self, role: str, content: str) -> None:
        """Add a conversation turn.

        Args:
            role: ``'user'`` or ``'sentinel'``.
            content: Message content.
        """
        self._data["conversations"].append({
            "role": role,
            "content": content,
            "timestamp": time.time(),
        })
        self.save()

    def recent_history(self, n: int = 20) -> List[Dict[str, str]]:
        """Return the *n* most recent conversation turns.

        Args:
            n: Number of turns to return.

        Returns:
            List of {role, content} dicts.
        """
        turns = self._data["conversations"][-n:]
        return [{"role": t["role"], "content": t["content"]} for t in turns]

    def full_history(self) -> List[Dict[str, Any]]:
        """Return complete conversation history.

        Returns:
            Full list of conversation turn dicts.
        """
        return list(self._data["conversations"])

    # ── Facts / Knowledge ─────────────────────────────────────────────────────

    def remember_fact(self, key: str, value: Any) -> None:
        """Store a key-value fact.

        Args:
            key: Fact name.
            value: Fact value.
        """
        self._data["facts"][key] = {"value": value, "timestamp": time.time()}
        self.save()

    def recall_fact(self, key: str) -> Optional[Any]:
        """Retrieve a stored fact by key.

        Args:
            key: Fact name.

        Returns:
            Stored value or ``None``.
        """
        entry = self._data["facts"].get(key)
        return entry["value"] if entry else None

    def all_facts(self) -> Dict[str, Any]:
        """Return all stored facts.

        Returns:
            Dict of fact keys to values.
        """
        return {k: v["value"] for k, v in self._data["facts"].items()}

    # ── Tasks ─────────────────────────────────────────────────────────────────

    def log_task(self, task: str, result: Any) -> None:
        """Log a completed task.

        Args:
            task: Task description.
            result: Task result summary.
        """
        self._data["tasks_done"].append({
            "task": task, "result": str(result)[:500],
            "timestamp": time.time(),
        })
        self.save()

    def recent_tasks(self, n: int = 10) -> List[Dict[str, Any]]:
        """Return the *n* most recent completed tasks.

        Args:
            n: Number of tasks.

        Returns:
            List of task dicts.
        """
        return self._data["tasks_done"][-n:]

    # ── Scan results ──────────────────────────────────────────────────────────

    def store_scan(self, target: str, result: Dict[str, Any]) -> None:
        """Persist a scan result.

        Args:
            target: Scan target.
            result: Scan result dict.
        """
        self._data["scan_results"].append({
            "target": target, "result": result, "timestamp": time.time()
        })
        if len(self._data["scan_results"]) > 100:
            self._data["scan_results"] = self._data["scan_results"][-100:]
        self.save()

    def increment_sessions(self) -> int:
        """Increment and return total session count.

        Returns:
            New session count.
        """
        self._data["total_sessions"] = self._data.get("total_sessions", 0) + 1
        self.save()
        return self._data["total_sessions"]
