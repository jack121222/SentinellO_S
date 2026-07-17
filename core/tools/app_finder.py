"""AppFinder — searches all installation sources and returns AppEntry results.

Searches:
  - dpkg / apt-get (installed .deb packages)
  - snap list
  - flatpak list
  - /opt/* directories
  - /usr/local/bin/* executables
  - ~/.local/share/applications/*.desktop
  - /usr/share/applications/*.desktop
  - Wine (.wine) installed programs
  - ~/Applications (AppImages)
  - pip / pip3 packages
  - npm -g packages
  - /usr/bin/* executables
  - ~/.config/* directories
  - ~/.local/share/* data directories
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional

from core.logging.logger import get_logger

log = get_logger(__name__)

HOME = Path.home()


# ── AppEntry ──────────────────────────────────────────────────────────────────

@dataclass
class AppEntry:
    """One discovered installation trace of an application."""
    name: str                        # Display name
    source: str                      # 'apt', 'snap', 'flatpak', 'opt', 'wine', etc.
    location: str                    # Human-readable path / package id
    size_bytes: int = 0              # Disk size (0 = unknown)
    package_id: str = ""             # Package manager ID for removal
    version: str = ""                # Version string if known
    removable: bool = True
    paths: List[str] = field(default_factory=list)  # all associated paths

    @property
    def source_icon(self) -> str:
        return {
            "apt":     "📦",
            "snap":    "🔧",
            "flatpak": "📱",
            "pip":     "🐍",
            "npm":     "📦",
            "opt":     "📂",
            "wine":    "🍷",
            "appimage":"⚡",
            "desktop": "🖥",
            "binary":  "⚙",
            "config":  "⚙",
        }.get(self.source, "📂")

    def human_size(self) -> str:
        b = float(self.size_bytes)
        for u in ("B", "KB", "MB", "GB"):
            if b < 1024:
                return f"{b:.1f} {u}"
            b /= 1024
        return f"{b:.1f} TB"


# ── AppFinder ─────────────────────────────────────────────────────────────────

class AppFinder:
    """Search all installation sources for apps matching a query string."""

    def __init__(self) -> None:
        self._home = HOME

    def search(
        self,
        query: str,
        on_result: Optional[Callable[[AppEntry], None]] = None,
    ) -> List[AppEntry]:
        """Search every source and return matching AppEntry objects.

        Args:
            query:     Case-insensitive search string.
            on_result: Called immediately when each entry is found so the UI
                       can update incrementally (invoked from the caller's thread).

        Returns:
            Flat list of all matching AppEntry objects found.
        """
        q = query.strip().lower()
        if not q:
            return []

        results: List[AppEntry] = []
        seen: set[str] = set()   # dedup by (source, package_id/location)

        def _add(entry: AppEntry) -> None:
            key = (entry.source, entry.package_id or entry.location)
            if key in seen:
                return
            seen.add(key)
            results.append(entry)
            if on_result:
                on_result(entry)

        # Run all finders
        for finder in [
            self._find_apt,
            self._find_snap,
            self._find_flatpak,
            self._find_pip,
            self._find_npm,
            self._find_opt,
            self._find_usr_local_bin,
            self._find_usr_bin,
            self._find_desktop_files,
            self._find_wine,
            self._find_appimages,
            self._find_config_dirs,
            self._find_local_share_dirs,
        ]:
            try:
                for entry in finder(q):
                    _add(entry)
            except Exception as exc:
                log.debug("AppFinder.%s failed: %s", finder.__name__, exc)

        return results

    # ── Source-specific finders ───────────────────────────────────────────────

    def _find_apt(self, q: str) -> List[AppEntry]:
        results = []
        if not shutil.which("dpkg"):
            return results
        try:
            out = subprocess.run(
                ["dpkg", "-l", f"*{q}*"],
                capture_output=True, text=True, timeout=10,
            ).stdout
            for line in out.splitlines():
                if not line.startswith("ii"):
                    continue
                parts = line.split()
                if len(parts) < 3:
                    continue
                pkg_name = parts[1]
                version  = parts[2]
                if q not in pkg_name.lower():
                    continue
                size = self._dpkg_size(pkg_name)
                results.append(AppEntry(
                    name=pkg_name,
                    source="apt",
                    location=f"/usr  (dpkg package: {pkg_name})",
                    size_bytes=size,
                    package_id=pkg_name,
                    version=version,
                ))
        except Exception as exc:
            log.debug("apt search error: %s", exc)
        return results

    def _find_snap(self, q: str) -> List[AppEntry]:
        results = []
        if not shutil.which("snap"):
            return results
        try:
            out = subprocess.run(
                ["snap", "list"],
                capture_output=True, text=True, timeout=10,
            ).stdout
            for line in out.splitlines()[1:]:  # skip header
                parts = line.split()
                if not parts:
                    continue
                pkg = parts[0]
                if q not in pkg.lower():
                    continue
                ver = parts[1] if len(parts) > 1 else ""
                snap_dir = Path("/snap") / pkg
                size = self._dir_size(snap_dir)
                results.append(AppEntry(
                    name=pkg,
                    source="snap",
                    location=str(snap_dir),
                    size_bytes=size,
                    package_id=pkg,
                    version=ver,
                    paths=[str(snap_dir)],
                ))
        except Exception as exc:
            log.debug("snap search error: %s", exc)
        return results

    def _find_flatpak(self, q: str) -> List[AppEntry]:
        results = []
        if not shutil.which("flatpak"):
            return results
        try:
            out = subprocess.run(
                ["flatpak", "list", "--app", "--columns=name,application,version,size"],
                capture_output=True, text=True, timeout=10,
            ).stdout
            for line in out.splitlines():
                if q not in line.lower():
                    continue
                parts = line.split("\t")
                name    = parts[0].strip() if parts else line
                app_id  = parts[1].strip() if len(parts) > 1 else ""
                ver     = parts[2].strip() if len(parts) > 2 else ""
                size_s  = parts[3].strip() if len(parts) > 3 else "0"
                size    = self._parse_flatpak_size(size_s)
                fp_dir  = self._home / ".local/share/flatpak/app" / app_id
                results.append(AppEntry(
                    name=name or app_id,
                    source="flatpak",
                    location=str(fp_dir) if fp_dir.exists() else app_id,
                    size_bytes=size,
                    package_id=app_id,
                    version=ver,
                    paths=[str(fp_dir)] if fp_dir.exists() else [],
                ))
        except Exception as exc:
            log.debug("flatpak search error: %s", exc)
        return results

    def _find_pip(self, q: str) -> List[AppEntry]:
        results = []
        for pip in ("pip3", "pip"):
            if not shutil.which(pip):
                continue
            try:
                out = subprocess.run(
                    [pip, "list"],
                    capture_output=True, text=True, timeout=10,
                ).stdout
                for line in out.splitlines()[2:]:   # skip headers
                    parts = line.split()
                    if not parts or q not in parts[0].lower():
                        continue
                    pkg_name = parts[0]
                    ver      = parts[1] if len(parts) > 1 else ""
                    # Find install location
                    loc_out = subprocess.run(
                        [pip, "show", pkg_name],
                        capture_output=True, text=True, timeout=6,
                    ).stdout
                    loc = ""
                    for l in loc_out.splitlines():
                        if l.startswith("Location:"):
                            loc = l.split(":", 1)[1].strip()
                    results.append(AppEntry(
                        name=pkg_name,
                        source="pip",
                        location=loc or "(pip site-packages)",
                        package_id=pkg_name,
                        version=ver,
                    ))
                break
            except Exception as exc:
                log.debug("pip search error: %s", exc)
        return results

    def _find_npm(self, q: str) -> List[AppEntry]:
        results = []
        if not shutil.which("npm"):
            return results
        try:
            out = subprocess.run(
                ["npm", "list", "-g", "--depth=0"],
                capture_output=True, text=True, timeout=10,
            ).stdout
            for line in out.splitlines():
                if q not in line.lower():
                    continue
                m = re.search(r"── ([^\s@]+)@([\S]+)", line)
                if m:
                    pkg, ver = m.group(1), m.group(2)
                    results.append(AppEntry(
                        name=pkg,
                        source="npm",
                        location="npm global",
                        package_id=pkg,
                        version=ver,
                    ))
        except Exception as exc:
            log.debug("npm search error: %s", exc)
        return results

    def _find_opt(self, q: str) -> List[AppEntry]:
        results = []
        opt = Path("/opt")
        if not opt.exists():
            return results
        try:
            for entry in opt.iterdir():
                if q in entry.name.lower():
                    size = self._dir_size(entry)
                    results.append(AppEntry(
                        name=entry.name,
                        source="opt",
                        location=str(entry),
                        size_bytes=size,
                        package_id=entry.name,
                        paths=[str(entry)],
                    ))
        except Exception:
            pass
        return results

    def _find_usr_local_bin(self, q: str) -> List[AppEntry]:
        results = []
        for base in (Path("/usr/local/bin"), Path("/usr/local/sbin")):
            if not base.exists():
                continue
            try:
                for p in base.iterdir():
                    if q in p.name.lower() and p.is_file():
                        results.append(AppEntry(
                            name=p.name,
                            source="binary",
                            location=str(p),
                            size_bytes=p.stat().st_size,
                            package_id=str(p),
                            paths=[str(p)],
                        ))
            except Exception:
                pass
        return results

    def _find_usr_bin(self, q: str) -> List[AppEntry]:
        results = []
        for base in (Path("/usr/bin"), Path("/usr/sbin")):
            if not base.exists():
                continue
            try:
                for p in base.iterdir():
                    if q in p.name.lower() and p.is_file():
                        results.append(AppEntry(
                            name=p.name,
                            source="binary",
                            location=str(p),
                            size_bytes=p.stat().st_size,
                            package_id=str(p),
                            paths=[str(p)],
                        ))
            except Exception:
                pass
        return results

    def _find_desktop_files(self, q: str) -> List[AppEntry]:
        results = []
        desktop_dirs = [
            Path("/usr/share/applications"),
            Path("/usr/local/share/applications"),
            self._home / ".local/share/applications",
        ]
        for d in desktop_dirs:
            if not d.exists():
                continue
            try:
                for p in d.glob("*.desktop"):
                    if q not in p.stem.lower():
                        # Also check Name= inside the file
                        try:
                            content = p.read_text(errors="ignore").lower()
                            if q not in content:
                                continue
                            # Extract Name=
                            m = re.search(r"^name=(.+)$", content, re.MULTILINE)
                            if not m or q not in m.group(1):
                                continue
                        except Exception:
                            continue
                    try:
                        content = p.read_text(errors="ignore")
                        name_m  = re.search(r"^Name=(.+)$", content, re.MULTILINE)
                        exec_m  = re.search(r"^Exec=(.+)$", content, re.MULTILINE)
                        display_name = name_m.group(1).strip() if name_m else p.stem
                        exec_path    = exec_m.group(1).strip() if exec_m else ""
                    except Exception:
                        display_name = p.stem
                        exec_path    = ""
                    results.append(AppEntry(
                        name=display_name,
                        source="desktop",
                        location=str(p),
                        package_id=str(p),
                        paths=[str(p), exec_path] if exec_path else [str(p)],
                    ))
            except Exception:
                pass
        return results

    def _find_wine(self, q: str) -> List[AppEntry]:
        """Find Windows programs installed in Wine prefixes."""
        results = []
        wine_prefixes = [
            self._home / ".wine",
            self._home / ".local/share/bottles",
        ]
        # Also check WINEPREFIX env
        env_prefix = os.environ.get("WINEPREFIX")
        if env_prefix:
            wine_prefixes.append(Path(env_prefix))

        for prefix in wine_prefixes:
            if not prefix.exists():
                continue
            prog_dirs = [
                prefix / "drive_c/Program Files",
                prefix / "drive_c/Program Files (x86)",
                prefix / "drive_c/users/Public",
            ]
            for prog_dir in prog_dirs:
                if not prog_dir.exists():
                    continue
                try:
                    for p in prog_dir.iterdir():
                        if p.is_dir() and q in p.name.lower():
                            size = self._dir_size(p)
                            results.append(AppEntry(
                                name=p.name,
                                source="wine",
                                location=str(p),
                                size_bytes=size,
                                package_id=str(p),
                                paths=[str(p)],
                                version="(Wine/Windows app)",
                            ))
                except Exception:
                    pass
        return results

    def _find_appimages(self, q: str) -> List[AppEntry]:
        """Find AppImage files in common locations."""
        results = []
        search_dirs = [
            self._home / "Applications",
            self._home / "Downloads",
            self._home / "Desktop",
            Path("/opt"),
            Path("/usr/local/bin"),
        ]
        for d in search_dirs:
            if not d.exists():
                continue
            try:
                for p in d.iterdir():
                    if q in p.name.lower() and (
                        p.suffix.lower() in (".appimage", ".AppImage")
                        or "appimage" in p.name.lower()
                    ):
                        results.append(AppEntry(
                            name=p.stem,
                            source="appimage",
                            location=str(p),
                            size_bytes=p.stat().st_size,
                            package_id=str(p),
                            paths=[str(p)],
                        ))
            except Exception:
                pass
        return results

    def _find_config_dirs(self, q: str) -> List[AppEntry]:
        """Find matching ~/.config/* directories."""
        results = []
        cfg = self._home / ".config"
        if not cfg.exists():
            return results
        try:
            for p in cfg.iterdir():
                if q in p.name.lower() and p.is_dir():
                    size = self._dir_size(p)
                    results.append(AppEntry(
                        name=p.name,
                        source="config",
                        location=str(p),
                        size_bytes=size,
                        package_id=str(p),
                        paths=[str(p)],
                        removable=True,
                    ))
        except Exception:
            pass
        return results

    def _find_local_share_dirs(self, q: str) -> List[AppEntry]:
        """Find matching ~/.local/share/* directories."""
        results = []
        share = self._home / ".local/share"
        if not share.exists():
            return results
        try:
            for p in share.iterdir():
                if q in p.name.lower() and p.is_dir():
                    # Skip well-known non-app dirs
                    if p.name in ("recently-used.xbel", "Trash", "applications",
                                  "thumbnails", "icons", "fonts", "mime"):
                        continue
                    size = self._dir_size(p)
                    results.append(AppEntry(
                        name=p.name,
                        source="config",
                        location=str(p),
                        size_bytes=size,
                        package_id=str(p),
                        paths=[str(p)],
                        removable=True,
                    ))
        except Exception:
            pass
        return results

    # ── Utilities ─────────────────────────────────────────────────────────────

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
                    except OSError:
                        pass
        except OSError:
            pass
        return total

    @staticmethod
    def _dpkg_size(pkg_name: str) -> int:
        """Return installed size of a dpkg package in bytes."""
        try:
            out = subprocess.run(
                ["dpkg-query", "-Wf", "${Installed-Size}", pkg_name],
                capture_output=True, text=True, timeout=5,
            ).stdout.strip()
            return int(out) * 1024   # dpkg reports in KB
        except Exception:
            return 0

    @staticmethod
    def _parse_flatpak_size(s: str) -> int:
        """Parse a flatpak size string like '45.2 MB' into bytes."""
        try:
            m = re.match(r"([\d.]+)\s*([KMGT]?B?)", s.strip())
            if m:
                val = float(m.group(1))
                unit = m.group(2).upper()
                mult = {"B": 1, "K": 1024, "KB": 1024, "M": 1024**2,
                        "MB": 1024**2, "G": 1024**3, "GB": 1024**3}
                return int(val * mult.get(unit, 1))
        except Exception:
            pass
        return 0
