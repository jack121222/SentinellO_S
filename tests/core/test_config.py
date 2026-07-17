"""Unit tests for SentinelOS configuration manager."""
from __future__ import annotations
import pytest
from core.config.config_manager import ConfigManager

def test_config_defaults():
    cfg = ConfigManager()
    assert cfg.get("app.name") == "SentinelOS"
    assert cfg.get("logging.level") == "INFO"

def test_config_fallback():
    cfg = ConfigManager()
    assert cfg.get("nonexistent.key", "default_val") == "default_val"

def test_config_set_runtime():
    cfg = ConfigManager()
    cfg.set("custom.runtime.option", 42)
    assert cfg.get("custom.runtime.option") == 42
