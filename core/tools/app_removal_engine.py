"""AppRemovalEngine — deep system-level application removal for SentinelOS.

Finds and removes ALL traces of an application:
  - System package manager (apt/dnf/pacman/snap/flatpak)
  - pip packages
  - Config files (~/.config, ~/.local, ~/.<appname>)
  - Desktop entries, icons, man pages
  - /opt, /usr/local installs
  - Log files in /var/log
  - Systemd service files
"""
from __future__ import annotations

import glob
import os
import re
import shutil
import subprocess
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Optional

from core.logging.logger import get_logger

log = get_logger(__name__)


# ── Data structures ────────────────────────────────────────────────────────────

@dataclass
class RemovalStep:
    description: str
    found: bool = False
    removed: bool = False
    details: str = ""
    error: str = ""
    bytes_freed: int = 0


@dataclass
class RemovalReport:
    app_name: str
    steps: List[RemovalStep] = field(default_factory=list)
    total_removed: int = 0
    total_failed: int = 0
    bytes_freed: int = 0

    def summary(self) -> str:
        lines = [f"🗑  Removal report for: {self.app_name}",
                 f"   Removed: {self.total_removed}  |  Skipped/Failed: {self.total_failed}",
                 f"   Space freed: {self._human(self.bytes_freed)}",
                 ""]
        for s in self.steps:
            icon = "✓" if s.removed else ("⚠" if s.found else "─")
            line = f"  [{icon}] {s.description}"
            if s.details:
                line += f"  →  {s.details}"
            if s.error:
                line += f"  !! {s.error}"
            lines.append(line)
        return "\n".join(lines)

    @staticmethod
    def _human(b: int) -> str:
        for u in ("B", "KB", "MB", "GB"):
            if b < 1024:
                return f"{b:.1f} {u}"
            b /= 1024
        return f"{b:.1f} TB"


# ── Main engine ────────────────────────────────────────────────────────────────

class AppRemovalEngine:
    """Zero-touch application removal across all known installation vectors."""

    def __init__(self) -> None:
        self._home = Path.home()

    def remove(
        self,
        app_name: str,
        on_progress: Optional[Callable[[str], None]] = None,
        entries: Optional[List[object]] = None,
    ) -> RemovalReport:
        """Remove every trace of *app_name* from the system.

        Args:
            app_name: Name of the application to remove (case-insensitive).
            on_progress: Optional callback(message) for live progress updates.
            entries: Optional list of explicit AppEntry objects to remove first.

        Returns:
            A RemovalReport detailing what was removed.
        """
        name = app_name.strip().lower()
        report = RemovalReport(app_name=app_name)
        emit = on_progress or (lambda m: None)

        # ── Phase 1: Targeted removal of user-selected entries ────────────────
        if entries:
            emit(f"🚀 Performing targeted removal of {len(entries)} user-selected trace(s)...")
            for entry in entries:
                try:
                    self._remove_explicit_entry(entry, emit, report)
                except Exception as e:
                    emit(f"  ❌ Error removing target: {e}")
                    log.warning("Explicit entry removal failed: %s", e)

        # ── Phase 2: System-wide generic scan-and-purge by name ────────────────
        emit(f"🔍 Performing deep search-and-purge for remaining traces of '{app_name}'...")
        steps = [
            self._remove_system_package,
            self._remove_snap,
            self._remove_flatpak,
            self._remove_pip_package,
            self._remove_npm_package,
            self._remove_config_dirs,
            self._remove_local_share,
            self._remove_opt_installs,
            self._remove_usr_local,
            self._remove_desktop_entries,
            self._remove_systemd_services,
            self._remove_log_files,
            self._remove_tmp_files,
            self._remove_home_dotfiles,
        ]

        for fn in steps:
            try:
                step = fn(name, emit)
                report.steps.append(step)
                if step.removed:
                    report.total_removed += 1
                    report.bytes_freed += step.bytes_freed
                elif step.found:
                    report.total_failed += 1
            except Exception as e:
                log.warning("Removal step %s failed: %s", fn.__name__, e)

        emit(f"✅ Deep removal complete. Freed: {report._human(report.bytes_freed)}")
        return report

    # ── Targeted explicit removal ──────────────────────────────────────────────

    def _remove_explicit_entry(self, entry: object, emit: Callable, report: RemovalReport) -> None:
        source = getattr(entry, "source", "")
        pkg_id = getattr(entry, "package_id", "")
        location = getattr(entry, "location", "")
        paths = getattr(entry, "paths", [])
        size = getattr(entry, "size_bytes", 0)

        emit(f"  ➜ Processing: [{source.upper()}] {getattr(entry, 'name', '') or location}")

        removed = False

        if source == "apt" and pkg_id:
            emit(f"    Uninstalling apt package: {pkg_id}...")
            res = subprocess.run(
                ["sudo", "-n", "apt-get", "remove", "--purge", "-y", pkg_id],
                capture_output=True, text=True, timeout=120
            )
            removed = (res.returncode == 0)
        elif source == "snap" and pkg_id:
            emit(f"    Uninstalling snap package: {pkg_id}...")
            res = subprocess.run(
                ["sudo", "-n", "snap", "remove", "--purge", pkg_id],
                capture_output=True, text=True, timeout=120
            )
            removed = (res.returncode == 0)
        elif source == "flatpak" and pkg_id:
            emit(f"    Uninstalling flatpak package: {pkg_id}...")
            res = subprocess.run(
                ["sudo", "-n", "flatpak", "uninstall", "-y", "--delete-data", pkg_id],
                capture_output=True, text=True, timeout=120
            )
            removed = (res.returncode == 0)
        elif source == "pip" and pkg_id:
            emit(f"    Uninstalling pip package: {pkg_id}...")
            for pip in ("pip3", "pip"):
                if shutil.which(pip):
                    res = subprocess.run([pip, "uninstall", "-y", pkg_id], capture_output=True, text=True, timeout=60)
                    removed = (res.returncode == 0)
                    break
        elif source == "npm" and pkg_id:
            emit(f"    Uninstalling npm package: {pkg_id}...")
            res = subprocess.run(["npm", "uninstall", "-g", pkg_id], capture_output=True, text=True, timeout=60)
            removed = (res.returncode == 0)
        else:
            # Delete explicit file paths
            del_paths = list(paths)
            if not del_paths and location and location.startswith("/"):
                del_paths = [location]

            if del_paths:
                success_count = 0
                for path_str in del_paths:
                    p = Path(path_str)
                    emit(f"    Deleting: {p}...")
                    if self._safe_delete(p, emit):
                        success_count += 1
                removed = (success_count > 0)

        if removed:
            emit(f"    ✓ Successfully removed")
            report.total_removed += 1
            report.bytes_freed += size
        else:
            emit(f"    ❌ Removal skipped or failed")
            report.total_failed += 1

    # ── Individual removal steps ───────────────────────────────────────────────

    def _remove_system_package(self, name: str, emit: Callable) -> RemovalStep:
        step = RemovalStep("System package manager (apt/dnf/pacman)")
        managers = [
            (["apt-get", "remove", "--purge", "-y", name], "apt-get"),
            (["dnf", "remove", "-y", name], "dnf"),
            (["pacman", "-Rns", "--noconfirm", name], "pacman"),
        ]
        for cmd, mgr in managers:
            if shutil.which(cmd[0]):
                emit(f"  → Checking {mgr} package: {name}...")
                try:
                    result = subprocess.run(
                        ["sudo", "-n"] + cmd if os.geteuid() != 0 else cmd,
                        capture_output=True, text=True, timeout=120,
                    )
                    if result.returncode == 0:
                        step.found = step.removed = True
                        step.details = f"Removed via {mgr}"
                        emit(f"  ✓ {mgr}: package removed")
                        return step
                except Exception as e:
                    step.error = str(e)[:80]
        return step

    def _remove_snap(self, name: str, emit: Callable) -> RemovalStep:
        step = RemovalStep("Snap package")
        if not shutil.which("snap"):
            return step
        try:
            check = subprocess.run(["snap", "list", name],
                                   capture_output=True, text=True, timeout=15)
            if check.returncode == 0 and name in check.stdout:
                emit(f"  → Removing snap: {name}...")
                res = subprocess.run(["sudo", "-n", "snap", "remove", "--purge", name],
                                     capture_output=True, text=True, timeout=60)
                step.found = True
                step.removed = res.returncode == 0
                step.details = "snap remove --purge"
                if step.removed:
                    emit("  ✓ Snap package removed")
                else:
                    step.error = res.stderr[:120]
        except Exception as e:
            step.error = str(e)[:80]
        return step

    def _remove_flatpak(self, name: str, emit: Callable) -> RemovalStep:
        step = RemovalStep("Flatpak application")
        if not shutil.which("flatpak"):
            return step
        try:
            check = subprocess.run(
                ["flatpak", "list", "--app", "--columns=application"],
                capture_output=True, text=True, timeout=15,
            )
            matches = [l for l in check.stdout.splitlines() if name in l.lower()]
            for app_id in matches:
                emit(f"  → Removing flatpak: {app_id}...")
                res = subprocess.run(
                    ["sudo", "-n", "flatpak", "uninstall", "-y", "--delete-data", app_id],
                    capture_output=True, text=True, timeout=60,
                )
                step.found = True
                step.removed = res.returncode == 0
                step.details = app_id
                if step.removed:
                    emit(f"  ✓ Flatpak removed: {app_id}")
        except Exception as e:
            step.error = str(e)[:80]
        return step

    def _remove_pip_package(self, name: str, emit: Callable) -> RemovalStep:
        step = RemovalStep("pip/pip3 Python package")
        for pip in ("pip3", "pip"):
            if not shutil.which(pip):
                continue
            try:
                check = subprocess.run([pip, "show", name],
                                       capture_output=True, text=True, timeout=15)
                if check.returncode == 0:
                    emit(f"  → pip uninstall {name}...")
                    res = subprocess.run([pip, "uninstall", "-y", name],
                                        capture_output=True, text=True, timeout=60)
                    step.found = True
                    step.removed = res.returncode == 0
                    step.details = f"pip: {name}"
                    if step.removed:
                        emit(f"  ✓ pip package removed: {name}")
                    break
            except Exception as e:
                step.error = str(e)[:80]
        return step

    def _remove_npm_package(self, name: str, emit: Callable) -> RemovalStep:
        step = RemovalStep("npm global package")
        if not shutil.which("npm"):
            return step
        try:
            check = subprocess.run(["npm", "list", "-g", "--depth=0", name],
                                   capture_output=True, text=True, timeout=15)
            if name in check.stdout:
                emit(f"  → npm uninstall -g {name}...")
                res = subprocess.run(["npm", "uninstall", "-g", name],
                                     capture_output=True, text=True, timeout=60)
                step.found = True
                step.removed = res.returncode == 0
                step.details = f"npm -g: {name}"
                if step.removed:
                    emit(f"  ✓ npm global package removed: {name}")
        except Exception as e:
            step.error = str(e)[:80]
        return step

    def _remove_config_dirs(self, name: str, emit: Callable) -> RemovalStep:
        step = RemovalStep("User config directories (~/.config/...)")
        config_root = self._home / ".config"
        removed_paths = []
        for p in config_root.iterdir() if config_root.exists() else []:
            if name in p.name.lower():
                try:
                    sz = self._dir_size(p)
                    emit(f"  → Removing config: {p}...")
                    if self._safe_delete(p, emit):
                        removed_paths.append(str(p))
                        step.bytes_freed += sz
                except Exception:
                    pass
        if removed_paths:
            step.found = step.removed = True
            step.details = ", ".join(removed_paths[:3])
            emit(f"  ✓ Config dirs removed: {len(removed_paths)}")
        return step

    def _remove_local_share(self, name: str, emit: Callable) -> RemovalStep:
        step = RemovalStep("Local share data (~/.local/share/...)")
        share_root = self._home / ".local" / "share"
        removed_paths = []
        for p in (share_root.iterdir() if share_root.exists() else []):
            if name in p.name.lower():
                # Skip system critical files
                if p.name in ("Trash", "applications", "icons", "fonts", "mime"):
                    continue
                try:
                    sz = self._dir_size(p)
                    emit(f"  → Removing local share: {p}...")
                    if self._safe_delete(p, emit):
                        removed_paths.append(str(p))
                        step.bytes_freed += sz
                except Exception:
                    pass
        if removed_paths:
            step.found = step.removed = True
            step.details = ", ".join(removed_paths[:3])
            emit(f"  ✓ Local share dirs removed: {len(removed_paths)}")
        return step

    def _remove_opt_installs(self, name: str, emit: Callable) -> RemovalStep:
        step = RemovalStep("/opt installation directory")
        opt = Path("/opt")
        for p in (opt.iterdir() if opt.exists() else []):
            if name in p.name.lower():
                try:
                    sz = self._dir_size(p)
                    emit(f"  → Removing /opt/{p.name}...")
                    if self._safe_delete(p, emit):
                        step.found = step.removed = True
                        step.details = str(p)
                        step.bytes_freed += sz
                        emit(f"  ✓ /opt entry removed: {p.name}")
                except Exception as e:
                    step.found = True
                    step.error = str(e)[:80]
        return step

    def _remove_usr_local(self, name: str, emit: Callable) -> RemovalStep:
        step = RemovalStep("/usr/local/bin executable")
        paths = list(Path("/usr/local/bin").glob(f"*{name}*")) + \
                list(Path("/usr/bin").glob(f"*{name}*")) + \
                list(Path("/usr/local/sbin").glob(f"*{name}*"))
        removed = []
        for p in paths:
            try:
                sz = p.stat().st_size if p.is_file() else 0
                emit(f"  → Removing binary: {p}...")
                if self._safe_delete(p, emit):
                    removed.append(str(p))
                    step.bytes_freed += sz
            except Exception as e:
                step.error = str(e)[:80]
        if removed:
            step.found = step.removed = True
            step.details = ", ".join(removed[:3])
            emit(f"  ✓ Binaries removed: {len(removed)}")
        return step

    def _remove_desktop_entries(self, name: str, emit: Callable) -> RemovalStep:
        step = RemovalStep(".desktop entries and icons")
        search_dirs = [
            Path("/usr/share/applications"),
            Path("/usr/local/share/applications"),
            self._home / ".local" / "share" / "applications",
        ]
        removed = []
        for d in search_dirs:
            if not d.exists():
                continue
            for p in d.glob(f"*{name}*.desktop"):
                try:
                    sz = p.stat().st_size
                    emit(f"  → Removing desktop entry: {p.name}...")
                    if self._safe_delete(p, emit):
                        removed.append(str(p))
                        step.bytes_freed += sz
                except Exception:
                    pass
        # Icons
        for icon_dir in Path("/usr/share/icons").rglob("*") if Path("/usr/share/icons").exists() else []:
            if name in icon_dir.name.lower() and icon_dir.is_file():
                try:
                    sz = icon_dir.stat().st_size
                    if self._safe_delete(icon_dir, emit):
                        removed.append(str(icon_dir))
                        step.bytes_freed += sz
                except Exception:
                    pass
        if removed:
            step.found = step.removed = True
            step.details = f"{len(removed)} entries"
            emit(f"  ✓ Desktop entries removed: {len(removed)}")
        return step

    def _remove_systemd_services(self, name: str, emit: Callable) -> RemovalStep:
        step = RemovalStep("systemd service files")
        service_dirs = [
            Path("/etc/systemd/system"),
            Path("/usr/lib/systemd/system"),
            self._home / ".config" / "systemd" / "user",
        ]
        removed = []
        for d in service_dirs:
            if not d.exists():
                continue
            for p in d.glob(f"*{name}*"):
                try:
                    # Stop the service first
                    subprocess.run(["sudo", "-n", "systemctl", "stop", p.name],
                                   capture_output=True, timeout=10)
                    subprocess.run(["sudo", "-n", "systemctl", "disable", p.name],
                                   capture_output=True, timeout=10)
                    if self._safe_delete(p, emit):
                        removed.append(str(p))
                        emit(f"  ✓ Service removed: {p.name}")
                except Exception:
                    pass
        if removed:
            step.found = step.removed = True
            step.details = f"{len(removed)} service(s)"
        return step

    def _remove_log_files(self, name: str, emit: Callable) -> RemovalStep:
        step = RemovalStep("Log files (/var/log/...)")
        log_dir = Path("/var/log")
        removed = []
        for p in (log_dir.iterdir() if log_dir.exists() else []):
            if name in p.name.lower():
                try:
                    sz = self._dir_size(p)
                    if self._safe_delete(p, emit):
                        removed.append(str(p))
                        step.bytes_freed += sz
                except Exception:
                    pass
        if removed:
            step.found = step.removed = True
            step.details = f"{len(removed)} log files"
            emit(f"  ✓ Log files removed: {len(removed)}")
        return step

    def _remove_tmp_files(self, name: str, emit: Callable) -> RemovalStep:
        step = RemovalStep("Temp files (/tmp/...)")
        removed = []
        for p in Path("/tmp").iterdir() if Path("/tmp").exists() else []:
            if name in p.name.lower():
                try:
                    sz = self._dir_size(p)
                    if self._safe_delete(p, emit):
                        removed.append(str(p))
                        step.bytes_freed += sz
                except Exception:
                    pass
        if removed:
            step.found = step.removed = True
            step.details = f"{len(removed)} tmp files"
            emit(f"  ✓ Temp files cleaned: {len(removed)}")
        return step

    def _remove_home_dotfiles(self, name: str, emit: Callable) -> RemovalStep:
        step = RemovalStep("Home directory dotfiles (~/.appname)")
        removed = []
        for p in self._home.iterdir():
            pname = p.name.lstrip(".")
            if name in pname.lower():
                try:
                    sz = self._dir_size(p)
                    emit(f"  → Removing: {p}...")
                    if self._safe_delete(p, emit):
                        removed.append(str(p))
                        step.bytes_freed += sz
                except Exception:
                    pass
        if removed:
            step.found = step.removed = True
            step.details = ", ".join(removed[:3])
            emit(f"  ✓ Dotfiles removed: {len(removed)}")
        return step

    # ── Safe Delete Helper ───────────────────────────────────────────────────

    def _safe_delete(self, p: Path, emit: Callable) -> bool:
        """Deletes files/folders safely, using sudo fallback if permission is denied."""
        if not p.exists():
            return True
        try:
            # Check write permission
            if os.access(p, os.W_OK) and os.access(p.parent, os.W_OK):
                if p.is_dir():
                    shutil.rmtree(p, ignore_errors=True)
                else:
                    p.unlink(missing_ok=True)
                return True
        except Exception:
            pass

        # Fallback to non-interactive sudo delete
        try:
            cmd = ["sudo", "-n", "rm", "-rf", str(p)]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            if res.returncode == 0:
                return True
            else:
                log.debug("Sudo delete failed for %s: %s", p, res.stderr)
                return False
        except Exception as e:
            log.debug("Sudo delete exception for %s: %s", p, e)
            return False

    # ── Utility ───────────────────────────────────────────────────────────────

    @staticmethod
    def _dir_size(p: Path) -> int:
        total = 0
        try:
            if p.is_file():
                return p.stat().st_size
            for f in p.rglob("*"):
                if f.is_file():
                    try:
                        total += f.stat().st_size
                    except Exception:
                        pass
        except Exception:
            pass
        return total
