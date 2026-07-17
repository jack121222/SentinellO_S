"""Process intelligence — maps raw process names to human explanations."""
from __future__ import annotations

import os
from typing import Optional

from core.process_guardian.knowledge_base import get_knowledge_base
from core.process_guardian.models import ProcessInfo, ProcessProfile, RiskLevel


# Hardcoded deny-list for processes not yet in the KB
_CRITICAL_NAMES = frozenset({
    "systemd", "init", "kthreadd", "ksoftirqd", "rcu_sched", "rcu_preempt",
    "kdevtmpfs", "kauditd", "khungtaskd", "oom_reaper", "writeback",
})

_LOCKED_PREFIXES = ("kworker", "migration/", "cpuhp/", "idle_inject/", "irq/")


class ProcessIntelligence:
    """Resolves process metadata and risk from the knowledge base."""

    def __init__(self) -> None:
        self._kb = get_knowledge_base()

    def enrich(self, proc: ProcessInfo) -> ProcessInfo:
        profile = self._kb.lookup(proc.name, comm=proc.comm, exe=proc.exe)
        proc.profile = profile
        proc.risk_level = self._resolve_risk(proc, profile)
        return proc

    def explain(self, proc: ProcessInfo) -> ProcessProfile:
        if proc.profile:
            return proc.profile
        return self._fallback_profile(proc)

    def _resolve_risk(self, proc: ProcessInfo, profile: Optional[ProcessProfile]) -> RiskLevel:
        if proc.pid <= 2:
            return RiskLevel.LOCKED
        if proc.name in _CRITICAL_NAMES:
            return RiskLevel.LOCKED
        if any(proc.name.startswith(p) for p in _LOCKED_PREFIXES):
            return RiskLevel.LOCKED
        if proc.exe in ("/usr/lib/systemd/systemd", "/sbin/init"):
            return RiskLevel.LOCKED
        if profile:
            return profile.risk_level
        if proc.user == "root" and proc.ppid <= 1:
            return RiskLevel.CRITICAL
        return RiskLevel.SAFE

    def _fallback_profile(self, proc: ProcessInfo) -> ProcessProfile:
        risk = proc.risk_level
        if risk == RiskLevel.LOCKED:
            return ProcessProfile(
                display_name=proc.name,
                purpose="System or kernel process",
                why_running="Required for operating system stability",
                close_effect="Closing may crash or destabilize the system",
                keep_effect="Normal system operation",
                risk_level=RiskLevel.LOCKED,
                kill_allowed=0,
                category="system",
            )
        if proc.user == "root":
            return ProcessProfile(
                display_name=proc.name,
                purpose="System service or daemon",
                why_running="Running as root to manage system resources",
                close_effect="Dependent services may stop working",
                keep_effect="May use CPU/RAM while active",
                risk_level=RiskLevel.WARN,
                kill_allowed=1,
                category="service",
            )
        return ProcessProfile(
            display_name=proc.name,
            purpose="User application or background task",
            why_running="Started by a user session or desktop environment",
            close_effect=f"{proc.name} will stop immediately",
            keep_effect="Continues using CPU and RAM while running",
            risk_level=RiskLevel.SAFE,
            kill_allowed=2,
            category="application",
        )
