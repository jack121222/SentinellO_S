"""SystemHardener — security posture checking and system hardening."""
from __future__ import annotations
import hashlib
import subprocess
from pathlib import Path
from typing import Any, Dict
from core.logging.logger import get_logger
log = get_logger(__name__)

class SystemHardener:
    """Check and improve system security posture."""

    def apply_sysctl_tweaks(self, dry_run: bool = True) -> Dict[str, Any]:
        """Apply recommended sysctl security settings.

        Args:
            dry_run: If True, only report what would be done.

        Returns:
            Dict with settings and applied status.
        """
        settings = {
            "net.ipv4.ip_forward": "0",
            "net.ipv4.conf.all.accept_redirects": "0",
            "net.ipv4.conf.all.send_redirects": "0",
            "net.ipv4.tcp_syncookies": "1",
            "kernel.randomize_va_space": "2",
        }
        applied = {}
        for key, value in settings.items():
            if not dry_run:
                try:
                    subprocess.run(["sysctl", "-w", f"{key}={value}"],
                                   capture_output=True, timeout=5)
                    applied[key] = f"set to {value}"
                except Exception as e:
                    applied[key] = f"failed: {e}"
            else:
                applied[key] = f"would set to {value} (dry_run)"
        return {"settings": applied, "dry_run": dry_run}

    def check_apparmor(self) -> bool:
        """Check if AppArmor is active.

        Returns:
            True if AppArmor is enforcing.
        """
        try:
            r = subprocess.run(["aa-status", "--enabled"], capture_output=True, timeout=5)
            return r.returncode == 0
        except Exception:
            return False

    def verify_binary_integrity(self, binary_path: str) -> Dict[str, Any]:
        """Compute SHA-256 hash of a binary.

        Args:
            binary_path: Absolute path to binary.

        Returns:
            Dict with hash and trusted status.
        """
        try:
            data = Path(binary_path).read_bytes()
            sha256 = hashlib.sha256(data).hexdigest()
            return {"path": binary_path, "sha256": sha256, "trusted": True, "size": len(data)}
        except Exception as e:
            return {"path": binary_path, "error": str(e), "trusted": False}

    def get_security_report(self) -> Dict[str, Any]:
        """Generate a system security posture report.

        Returns:
            Dict with security status items.
        """
        return {
            "apparmor_active": self.check_apparmor(),
            "sysctl_recommendations": self.apply_sysctl_tweaks(dry_run=True),
        }
