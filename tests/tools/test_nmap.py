"""Unit tests for nmap wrapper (optional python-nmap dependency)."""
from __future__ import annotations

import pytest

try:
    import nmap  # noqa: F401
    HAS_PYTHON_NMAP = True
except ImportError:
    HAS_PYTHON_NMAP = False


@pytest.mark.skipif(not HAS_PYTHON_NMAP, reason="python-nmap not installed")
def test_nmap_scan_localhost():
    from tools.network.nmap_wrapper import NmapScanner

    scanner = NmapScanner()
    result = scanner.scan("127.0.0.1")
    assert isinstance(result, dict)
