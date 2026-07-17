"""SQLite-backed process knowledge base."""
from __future__ import annotations

import fnmatch
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import yaml

from core.logging.logger import get_logger
from core.process_guardian.models import ProcessProfile, RiskLevel

log = get_logger(__name__)

_DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "process_kb"
_DB_PATH = _DATA_DIR / "process_kb.db"
_SCHEMA_PATH = _DATA_DIR / "schema.sql"
_SEED_PATH = _DATA_DIR / "seed_processes.yaml"


class ProcessKnowledgeBase:
    """Stores and resolves process profiles from SQLite."""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        self._db_path = db_path or _DB_PATH
        self._conn: Optional[sqlite3.Connection] = None
        self._ensure_db()

    def _connect(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = sqlite3.connect(str(self._db_path), check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
        return self._conn

    def _ensure_db(self) -> None:
        _DATA_DIR.mkdir(parents=True, exist_ok=True)
        conn = self._connect()
        if _SCHEMA_PATH.exists():
            conn.executescript(_SCHEMA_PATH.read_text(encoding="utf-8"))
            conn.commit()

        cur = conn.execute("SELECT COUNT(*) FROM process_profiles")
        count = cur.fetchone()[0]
        if count == 0:
            self._seed_from_yaml()

    def _seed_from_yaml(self) -> None:
        if not _SEED_PATH.exists():
            log.warning("Process KB seed file missing: %s", _SEED_PATH)
            return
        try:
            entries = yaml.safe_load(_SEED_PATH.read_text(encoding="utf-8")) or []
        except Exception as e:
            log.warning("Process KB seed load failed: %s", e)
            return

        conn = self._connect()
        for entry in entries:
            conn.execute(
                """INSERT INTO process_profiles
                   (match_pattern, match_type, display_name, purpose, why_running,
                    close_effect, keep_effect, risk_level, kill_allowed, category, battery_impact)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    entry.get("match_pattern", ""),
                    entry.get("match_type", "name"),
                    entry.get("display_name", ""),
                    entry.get("purpose", ""),
                    entry.get("why_running", ""),
                    entry.get("close_effect", ""),
                    entry.get("keep_effect", ""),
                    entry.get("risk_level", "safe"),
                    entry.get("kill_allowed", 1),
                    entry.get("category", ""),
                    entry.get("battery_impact", "low"),
                ),
            )
        conn.commit()
        log.info("Seeded %d process profiles", len(entries))

    def all_profiles(self) -> List[ProcessProfile]:
        conn = self._connect()
        rows = conn.execute("SELECT * FROM process_profiles ORDER BY id").fetchall()
        return [self._row_to_profile(r) for r in rows]

    def lookup(
        self,
        name: str,
        comm: str = "",
        exe: str = "",
    ) -> Optional[ProcessProfile]:
        conn = self._connect()
        rows = conn.execute("SELECT * FROM process_profiles").fetchall()
        candidates: List[tuple[int, ProcessProfile]] = []

        for row in rows:
            profile = self._row_to_profile(row)
            match_type = profile.match_type
            pattern = profile.match_pattern
            target = ""
            if match_type == "name":
                target = name
            elif match_type == "comm":
                target = comm or name
            elif match_type == "exe_path":
                target = exe
            else:
                target = name

            if fnmatch.fnmatch(target, pattern) or fnmatch.fnmatch(target.lower(), pattern.lower()):
                specificity = len(pattern.replace("*", ""))
                candidates.append((specificity, profile))

        if not candidates:
            return None
        candidates.sort(key=lambda x: x[0], reverse=True)
        return candidates[0][1]

    def log_kill(
        self,
        pid: int,
        name: str,
        action: str,
        reason: str = "",
        operator: str = "operator",
    ) -> None:
        conn = self._connect()
        conn.execute(
            "INSERT INTO kill_audit (ts, pid, name, action, reason, operator) VALUES (?, ?, ?, ?, ?, ?)",
            (datetime.now().isoformat(timespec="seconds"), pid, name, action, reason, operator),
        )
        conn.commit()

    @staticmethod
    def _row_to_profile(row: sqlite3.Row) -> ProcessProfile:
        try:
            risk = RiskLevel(row["risk_level"])
        except ValueError:
            risk = RiskLevel.SAFE
        return ProcessProfile(
            match_pattern=row["match_pattern"],
            match_type=row["match_type"],
            display_name=row["display_name"],
            purpose=row["purpose"],
            why_running=row["why_running"] or "",
            close_effect=row["close_effect"],
            keep_effect=row["keep_effect"] or "",
            risk_level=risk,
            kill_allowed=int(row["kill_allowed"]),
            category=row["category"] or "",
            battery_impact=row["battery_impact"] or "low",
        )


_kb: Optional[ProcessKnowledgeBase] = None


def get_knowledge_base() -> ProcessKnowledgeBase:
    global _kb
    if _kb is None:
        _kb = ProcessKnowledgeBase()
    return _kb
