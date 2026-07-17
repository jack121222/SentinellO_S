"""Professional HTML/Markdown/JSON report builder for SentinelOS."""
from __future__ import annotations
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional
from core.logging.logger import get_logger
log = get_logger(__name__)


class ReportBuilder:
    """Build penetration test reports in multiple formats."""

    def build_report(self, scan_results: Dict[str, Any],
                     ml_analysis: Optional[Dict[str, Any]] = None,
                     format: str = "html") -> str:
        """Build a complete report.

        Args:
            scan_results: Recon scan result dict.
            ml_analysis: Optional ML analysis dict.
            format: Output format: 'html', 'markdown', or 'json'.

        Returns:
            Report content as string.
        """
        data = {"scan": scan_results, "ml": ml_analysis or {},
                "generated_at": datetime.now().isoformat(),
                "target": scan_results.get("target", "Unknown")}
        if format == "json":
            return self._build_json(data)
        if format == "markdown":
            return self._build_markdown(data)
        return self._build_html(data)

    def _build_html(self, data: Dict[str, Any]) -> str:
        """Build HTML report.

        Args:
            data: Report data dict.

        Returns:
            HTML string.
        """
        target = data["target"]
        ts = data["generated_at"]
        scan = data["scan"]
        hosts = []
        for td in scan.get("tool_results", {}).values():
            hosts.extend(td.get("hosts", []))
        duration = scan.get("duration_s", 0)
        errors = scan.get("errors", [])

        rows = ""
        for h in hosts:
            ports = len(h.get("ports", []))
            rows += f"<tr><td>{h.get('ip','')}</td><td>{h.get('hostname','')}</td><td>{h.get('os','')}</td><td>{ports}</td><td>{h.get('state','')}</td></tr>"

        return f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><title>SentinelOS Pentest Report</title>
<style>
body{{font-family:'Segoe UI',Arial,sans-serif;background:#0a0e1a;color:#e0e6ff;margin:0;padding:20px}}
.header{{background:linear-gradient(135deg,#00ff88,#00d4ff);padding:30px;border-radius:12px;margin-bottom:20px}}
.header h1{{color:#000;margin:0;font-size:2em}}
.header p{{color:#000;margin:4px 0}}
.card{{background:rgba(255,255,255,0.05);border:1px solid rgba(0,255,136,0.3);border-radius:8px;padding:20px;margin:15px 0}}
.card h2{{color:#00ff88;margin-top:0}}
table{{width:100%;border-collapse:collapse}}
th{{background:rgba(0,212,255,0.2);color:#00d4ff;padding:10px;text-align:left}}
td{{padding:8px;border-bottom:1px solid rgba(255,255,255,0.05)}}
tr:hover{{background:rgba(0,255,136,0.05)}}
.badge{{padding:3px 10px;border-radius:12px;font-size:0.8em;font-weight:bold}}
.badge-high{{background:#ff4444;color:#fff}}
.badge-medium{{background:#ff8800;color:#fff}}
.badge-low{{background:#00ff88;color:#000}}
.footer{{text-align:center;color:#8892b0;margin-top:30px;font-size:0.85em}}
</style></head>
<body>
<div class="header">
  <h1>🛡️ SentinelOS Penetration Test Report</h1>
  <p>Target: <strong>{target}</strong> | Profile: {scan.get('profile','N/A')} | Duration: {duration:.1f}s</p>
  <p>Generated: {ts}</p>
</div>
<div class="card">
  <h2>📊 Executive Summary</h2>
  <p>Hosts discovered: <strong>{len(hosts)}</strong> | Errors: <strong>{len(errors)}</strong></p>
  <p>Scan profile: {scan.get('profile','quick')} | Tools used: {', '.join(scan.get('tool_results',{}).keys()) or 'None'}</p>
</div>
<div class="card">
  <h2>🖥️ Discovered Hosts</h2>
  <table><tr><th>IP</th><th>Hostname</th><th>OS</th><th>Open Ports</th><th>State</th></tr>
  {rows if rows else '<tr><td colspan="5">No hosts discovered</td></tr>'}
  </table>
</div>
<div class="card">
  <h2>⚡ Recommendations</h2>
  <ul>
    <li>Ensure all discovered hosts are patched against known CVEs.</li>
    <li>Review all open ports and disable unnecessary services.</li>
    <li>Implement network segmentation for critical assets.</li>
    <li>Enable IDS/IPS monitoring on perimeter devices.</li>
    <li>Conduct regular penetration tests to maintain security posture.</li>
  </ul>
</div>
<div class="card">
  <h2>🎯 MITRE ATT&CK Mapping</h2>
  <table><tr><th>Technique</th><th>Tactic</th><th>Relevance</th></tr>
  <tr><td>T1046 - Network Service Scanning</td><td>Discovery</td><td class="badge badge-medium">Medium</td></tr>
  <tr><td>T1190 - Exploit Public-Facing Application</td><td>Initial Access</td><td class="badge badge-high">High</td></tr>
  <tr><td>T1110 - Brute Force</td><td>Credential Access</td><td class="badge badge-medium">Medium</td></tr>
  </table>
</div>
<div class="footer">
  <p>SENTINEL — Secure Exploitation Network and Threat Intelligence Network Engine Labs</p>
  <p>SentinelOS v1.0.0 | {ts}</p>
</div>
</body></html>"""

    def _build_markdown(self, data: Dict[str, Any]) -> str:
        """Build Markdown report.

        Args:
            data: Report data dict.

        Returns:
            Markdown string.
        """
        scan = data["scan"]
        target = data["target"]
        hosts = []
        for td in scan.get("tool_results", {}).values():
            hosts.extend(td.get("hosts", []))
        lines = [
            f"# SentinelOS Pentest Report",
            f"**Target:** {target} | **Generated:** {data['generated_at']}",
            f"## Executive Summary",
            f"- Hosts: {len(hosts)}",
            f"- Duration: {scan.get('duration_s', 0):.1f}s",
            f"## Discovered Hosts",
            "| IP | Hostname | OS | Ports |",
            "|----|----------|----|-------|",
        ]
        for h in hosts:
            lines.append(f"| {h.get('ip','')} | {h.get('hostname','')} | {h.get('os','')} | {len(h.get('ports',[]))} |")
        return "\n".join(lines)

    def _build_json(self, data: Dict[str, Any]) -> str:
        """Build JSON report.

        Args:
            data: Report data dict.

        Returns:
            JSON string.
        """
        return json.dumps(data, indent=2, default=str)

    def save_report(self, content: str, path: str) -> None:
        """Save report content to a file.

        Args:
            content: Report string.
            path: Output file path.
        """
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(content, encoding="utf-8")
        log.info("Report saved: %s", path)
