"""Unit tests for SentinelOS WorkflowEngine."""
from __future__ import annotations
import pytest
from core.workflow.engine import WorkflowEngine, WorkflowStep
from core.errors import WorkflowError

def test_engine_add_step():
    engine = WorkflowEngine()
    step = WorkflowStep("step1", lambda ctx: {"res": 1})
    engine.add_step(step)
    assert len(engine._steps) == 1

def test_duplicate_step_raises():
    engine = WorkflowEngine()
    step = WorkflowStep("step1", lambda ctx: {})
    engine.add_step(step)
    with pytest.raises(WorkflowError):
        engine.add_step(step)

def test_execute_workflow():
    engine = WorkflowEngine()
    step1 = WorkflowStep("step1", lambda ctx: {"val": 10})
    step2 = WorkflowStep("step2", lambda ctx: {"doubled": ctx["step1"]["val"] * 2}, depends_on=["step1"])
    engine.add_step(step1)
    engine.add_step(step2)
    ctx = engine.run()
    assert ctx["step1"]["val"] == 10
    assert ctx["step2"]["doubled"] == 20
