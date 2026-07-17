"""Safety controller — validates process termination before signals are sent."""
from __future__ import annotations

import os
import signal
import time
from typing import List, Optional

import psutil

from core.brain.task_journal import get_task_journal
from core.logging.logger import get_logger
from core.process_guardian.intelligence import ProcessIntelligence
from core.process_guardian.knowledge_base import get_knowledge_base
from core.process_guardian.models import KillResult, ProcessInfo, RiskLevel

log = get_logger(__name__)

_GRACE_SECONDS = 3.0


class SafetyController:
    """Blocks unsafe kills and executes SIGTERM → SIGKILL with audit logging."""

    def __init__(self, intelligence: Optional[ProcessIntelligence] = None) -> None:
        self._intel = intelligence or ProcessIntelligence()
        self._kb = get_knowledge_base()
        self._journal = get_task_journal()

    def can_kill(self, proc: ProcessInfo) -> tuple[bool, str]:
        if proc.pid <= 2:
            return False, "Cannot terminate init or kernel thread (PID ≤ 2)."
        if proc.risk_level == RiskLevel.LOCKED:
            return False, f"{proc.name} is a locked system process."
        if proc.profile and proc.profile.kill_allowed == 0:
            return False, f"{proc.profile.display_name} must not be closed."
        if proc.risk_level == RiskLevel.CRITICAL:
            return False, f"{proc.name} is critical to system operation."
        try:
            me = psutil.Process()
            if proc.pid == me.pid:
                return False, "Cannot terminate SentinelOS while it is running."
        except Exception:
            pass
        children = self._child_names(proc.pid)
        if children:
            return True, f"Warning: {len(children)} child process(es) will also stop: {', '.join(children[:5])}"
        return True, "Safe to close."

    def kill(self, proc: ProcessInfo, force_confirm: bool = False) -> KillResult:
        allowed, reason = self.can_kill(proc)
        if not allowed:
            self._audit(proc, "blocked", reason)
            return KillResult(False, reason, "blocked", proc.pid, proc.name)

        if proc.risk_level == RiskLevel.WARN and not force_confirm:
            return KillResult(
                False,
                reason or "This process may affect system services. Confirm to proceed.",
                "blocked",
                proc.pid,
                proc.name,
            )

        try:
            p = psutil.Process(proc.pid)
            p.terminate()
            try:
                p.wait(timeout=_GRACE_SECONDS)
                msg = f"Sent SIGTERM to {proc.name} (PID {proc.pid}). Process exited."
                self._audit(proc, "term", msg)
                return KillResult(True, msg, "term", proc.pid, proc.name)
            except psutil.TimeoutExpired:
                p.kill()
                p.wait(timeout=2)
                msg = f"Sent SIGKILL to {proc.name} (PID {proc.pid}) after grace period."
                self._audit(proc, "kill", msg)
                return KillResult(True, msg, "kill", proc.pid, proc.name)
        except psutil.NoSuchProcess:
            msg = f"{proc.name} (PID {proc.pid}) already exited."
            self._audit(proc, "term", msg)
            return KillResult(True, msg, "term", proc.pid, proc.name)
        except psutil.AccessDenied:
            msg = f"Permission denied closing {proc.name}. Try with elevated privileges."
            self._audit(proc, "blocked", msg)
            return KillResult(False, msg, "blocked", proc.pid, proc.name)
        except Exception as e:
            msg = f"Failed to close {proc.name}: {e}"
            self._audit(proc, "blocked", msg)
            return KillResult(False, msg, "blocked", proc.pid, proc.name)

    def _child_names(self, pid: int) -> List[str]:
        names: List[str] = []
        try:
            proc = psutil.Process(pid)
            for child in proc.children(recursive=False):
                try:
                    names.append(child.name())
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
        return names

    def _audit(self, proc: ProcessInfo, action: str, reason: str) -> None:
        self._kb.log_kill(proc.pid, proc.name, action, reason)
        self._journal.log(
            command=f"process_guardian: {action} {proc.name} (PID {proc.pid})",
            success=action in ("term", "kill"),
            output=reason,
            source="process_guardian",
        )
        log.info("Process guardian %s PID %d (%s): %s", action, proc.pid, proc.name, reason)
