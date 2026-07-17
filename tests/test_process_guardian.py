"""Tests for Smart Process Guardian core logic."""
from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from core.process_guardian.intelligence import ProcessIntelligence
from core.process_guardian.knowledge_base import ProcessKnowledgeBase
from core.process_guardian.models import ProcessInfo, RiskLevel
from core.process_guardian.optimizer import OptimizationAssistant
from core.process_guardian.safety_controller import SafetyController


def test_kb_lookup_chrome():
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "test.db"
        kb = ProcessKnowledgeBase(db_path=db)
        profile = kb.lookup("chrome")
        assert profile is not None
        assert profile.display_name == "Chrome"
        assert profile.risk_level == RiskLevel.SAFE


def test_intelligence_locked_kernel_thread():
    intel = ProcessIntelligence()
    proc = ProcessInfo(pid=42, name="kworker/0:1", cpu_percent=0.1, ram_mb=1.0, user="root", status="sleeping")
    intel.enrich(proc)
    assert proc.risk_level == RiskLevel.LOCKED


def test_safety_blocks_systemd():
    intel = ProcessIntelligence()
    safety = SafetyController(intel)
    proc = ProcessInfo(pid=1, name="systemd", cpu_percent=0.0, ram_mb=10.0, user="root", status="sleeping")
    intel.enrich(proc)
    allowed, reason = safety.can_kill(proc)
    assert allowed is False
    assert "locked" in reason.lower() or "cannot" in reason.lower()


def test_optimizer_finds_suggestions():
    intel = ProcessIntelligence()
    from core.process_guardian.models import ProcessSnapshot, SystemStats

    procs = []
    for name, ram in [("chrome", 800), ("apt-daily", 120), ("systemd", 50)]:
        p = ProcessInfo(pid=100 + len(procs), name=name, cpu_percent=1.0, ram_mb=ram, user="sk", status="running")
        intel.enrich(p)
        procs.append(p)

    snap = ProcessSnapshot(system=SystemStats(), processes=procs)
    suggestions = OptimizationAssistant().analyze(snap)
    assert len(suggestions) >= 1
