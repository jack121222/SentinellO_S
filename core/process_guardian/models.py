"""Data models for the Smart Linux Process Guardian."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional


class RiskLevel(str, Enum):
    SAFE = "safe"
    WARN = "warn"
    CRITICAL = "critical"
    LOCKED = "locked"


@dataclass
class ProcessProfile:
    """Knowledge-base entry describing a process type."""

    display_name: str
    purpose: str
    why_running: str
    close_effect: str
    keep_effect: str
    risk_level: RiskLevel
    kill_allowed: int  # 0=never, 1=confirm, 2=free
    category: str = ""
    battery_impact: str = "low"
    match_pattern: str = ""
    match_type: str = "name"


@dataclass
class ProcessInfo:
    pid: int
    name: str
    cpu_percent: float
    ram_mb: float
    user: str
    status: str
    comm: str = ""
    exe: str = ""
    ppid: int = 0
    children: List[int] = field(default_factory=list)
    uptime_s: float = 0.0
    profile: Optional[ProcessProfile] = None
    risk_level: RiskLevel = RiskLevel.SAFE

    @property
    def risk_label(self) -> str:
        return {
            RiskLevel.SAFE: "Safe",
            RiskLevel.WARN: "Warn",
            RiskLevel.CRITICAL: "Critical",
            RiskLevel.LOCKED: "Locked",
        }.get(self.risk_level, "Unknown")

    @property
    def risk_icon(self) -> str:
        return {
            RiskLevel.SAFE: "🟢",
            RiskLevel.WARN: "🟡",
            RiskLevel.CRITICAL: "🔴",
            RiskLevel.LOCKED: "🔴",
        }.get(self.risk_level, "⚪")


@dataclass
class SystemStats:
    cpu_percent: float = 0.0
    ram_used_mb: float = 0.0
    ram_total_mb: float = 0.0
    disk_percent: float = 0.0
    battery_percent: Optional[float] = None
    battery_impact: str = "unknown"
    process_count: int = 0


@dataclass
class ProcessSnapshot:
    system: SystemStats
    processes: List[ProcessInfo] = field(default_factory=list)


@dataclass
class KillResult:
    success: bool
    message: str
    action: str  # blocked | term | kill
    pid: int = 0
    name: str = ""


@dataclass
class OptimizationSuggestion:
    title: str
    description: str
    processes: List[ProcessInfo]
    ram_gain_mb: float
    battery_gain_min: int
