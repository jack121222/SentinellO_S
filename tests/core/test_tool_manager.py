"""Unit tests for SentinelOS ToolManager."""
from __future__ import annotations
import pytest
from core.tools.tool_manager import ToolManager, get_tool_manager
from core.errors import ToolError

class DummyTool:
    def __init__(self, name):
        self.name = name
    def detect(self):
        return True

def test_tool_manager_registration():
    mgr = ToolManager()
    tool = DummyTool("dummy")
    mgr.register(tool)
    assert "dummy" in mgr.list_tools()
    assert mgr.get_or_none("dummy") is tool

def test_tool_manager_missing_raises():
    mgr = ToolManager()
    with pytest.raises(ToolError):
        mgr.get("nonexistent_tool")

def test_global_singleton():
    mgr1 = get_tool_manager()
    mgr2 = get_tool_manager()
    assert mgr1 is mgr2
