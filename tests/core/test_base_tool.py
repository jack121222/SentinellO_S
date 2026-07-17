"""Unit tests for SentinelOS BaseTool and StandardTool interfaces."""
from __future__ import annotations
import pytest
from core.tools.base_tool import BaseTool
from core.tools.standard_tool import StandardTool

class ConcreteTestTool(StandardTool):
    def __init__(self):
        super().__init__("test_tool", ["ls"])

    def _build_command(self, target, args=None):
        return [self._executable_path, target]

    def parse_output(self, raw):
        return {"raw": raw, "parsed": True}

def test_concrete_tool_instantiation():
    tool = ConcreteTestTool()
    assert tool.name == "test_tool"
    assert "ls" in tool._binary_names

def test_concrete_tool_detection():
    tool = ConcreteTestTool()
    # ls should exist on Linux systems
    assert tool.detect() is True

def test_concrete_tool_parsing():
    tool = ConcreteTestTool()
    parsed = tool.parse_output("test stdout")
    assert parsed["parsed"] is True
    assert parsed["raw"] == "test stdout"
