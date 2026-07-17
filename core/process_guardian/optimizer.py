"""Optimization assistant — suggests closable background processes."""
from __future__ import annotations

from typing import List

from core.process_guardian.models import OptimizationSuggestion, ProcessInfo, ProcessSnapshot, RiskLevel


class OptimizationAssistant:
    """Analyzes snapshots and recommends safe resource recovery actions."""

    _CLOSABLE_CATEGORIES = frozenset({"updater", "browser", "application"})
    _MIN_RAM_MB = 50.0

    def analyze(self, snapshot: ProcessSnapshot) -> List[OptimizationSuggestion]:
        suggestions: List[OptimizationSuggestion] = []
        closable = self._find_closable(snapshot.processes)

        if closable:
            ram_gain = sum(p.ram_mb for p in closable)
            battery_gain = int(len(closable) * 5 + ram_gain / 200)
            suggestions.append(
                OptimizationSuggestion(
                    title="Background process cleanup",
                    description=(
                        f"Found {len(closable)} background process(es) that can be safely closed. "
                        f"Estimated RAM recovery: +{ram_gain:.0f} MB."
                    ),
                    processes=closable,
                    ram_gain_mb=ram_gain,
                    battery_gain_min=battery_gain,
                )
            )

        heavy = [p for p in snapshot.processes if p.ram_mb >= 500 and p.risk_level == RiskLevel.SAFE]
        if len(heavy) >= 2:
            ram_gain = sum(p.ram_mb for p in heavy[:3]) * 0.6
            suggestions.append(
                OptimizationSuggestion(
                    title="Heavy memory users",
                    description=(
                        f"{len(heavy)} processes are using over 500 MB RAM each. "
                        "Review and close unused applications."
                    ),
                    processes=heavy[:5],
                    ram_gain_mb=ram_gain,
                    battery_gain_min=int(ram_gain / 100),
                )
            )

        updaters = [
            p for p in snapshot.processes
            if p.profile and p.profile.category == "updater" and p.risk_level == RiskLevel.SAFE
        ]
        if updaters:
            suggestions.append(
                OptimizationSuggestion(
                    title="Idle update services",
                    description="Package update services are running but not critical right now.",
                    processes=updaters,
                    ram_gain_mb=sum(p.ram_mb for p in updaters),
                    battery_gain_min=10,
                )
            )

        return suggestions

    def _find_closable(self, processes: List[ProcessInfo]) -> List[ProcessInfo]:
        result: List[ProcessInfo] = []
        for proc in processes:
            if proc.risk_level != RiskLevel.SAFE:
                continue
            if proc.ram_mb < self._MIN_RAM_MB:
                continue
            if proc.profile and proc.profile.kill_allowed >= 2:
                if proc.profile.category in self._CLOSABLE_CATEGORIES:
                    result.append(proc)
            elif not proc.profile and proc.user not in ("root", ""):
                result.append(proc)
        return result[:8]
