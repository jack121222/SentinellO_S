"""Unit tests for SentinelOS ML Log Anomaly Detector."""
from __future__ import annotations
import pytest
from ml.log_anomaly_detector import LogAnomalyDetector

def test_log_anomaly_clean():
    detector = LogAnomalyDetector()
    res = detector.analyze_line("Jun 28 03:03:01 sentinel-vm systemd[1]: Clean session started.")
    assert res["is_anomaly"] is False

def test_log_anomaly_failed_keyword():
    detector = LogAnomalyDetector()
    res = detector.analyze_line("sshd[1243]: Failed password for root from 192.168.1.55")
    assert res["is_anomaly"] is True
    assert any("Failed password" in r or "sshd" in r or "sshd" in res["line"].lower() or "keyword" in r for r in res["reasons"])
