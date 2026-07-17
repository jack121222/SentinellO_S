"""Clean category definitions for Smart Dustbin on Linux / SentinelOS.

Each CleanCategory groups one or more CleanTargets (paths + glob options).
The scanner fills in the runtime fields (size_bytes, file_count, …).
The cleaner uses the same list to decide what to delete.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

HOME = Path.home()


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class CleanTarget:
    """A specific filesystem path to scan / clean.

    Attributes:
        path:           Supports ~ and $ENV_VAR expansion.
        pattern:        Glob pattern applied inside the directory.  ``"*"``
                        matches everything at top level; ``"**/*"`` is recursive.
        recursive:      Walk subdirectories when True.
        min_age_hours:  Only touch files older than this many hours.
        files_only:     When True, keep directories even if they are emptied.
        sudo_rm:        Delete via ``sudo -n rm`` (for system-owned paths).
    """
    path: str
    pattern: str = "*"
    recursive: bool = True
    min_age_hours: int = 0
    files_only: bool = True
    sudo_rm: bool = False

    def resolved(self) -> Path:
        """Return an expanded, absolute :class:`Path`."""
        return Path(os.path.expandvars(os.path.expanduser(self.path)))


@dataclass
class CleanCategory:
    """A named group of cleanup targets shown as one row in the UI.

    Attributes:
        id:           Unique identifier used in history / ignore-list.
        name:         Human-readable name shown in the UI.
        icon:         Emoji / glyph shown in the category row.
        description:  Short description shown below the name.
        targets:      List of :class:`CleanTarget` objects to scan / clean.
        color:        Accent colour for the category row border.
        needs_sudo:   Requires ``sudo -n`` for deletion.
        enabled:      Pre-checked state in the UI.
        safe:         Included in Quick Clean mode when True.

    Runtime fields (populated by :class:`DustbinScanner`):
        file_count, folder_count, size_bytes, error, scan_done
    """
    id: str
    name: str
    icon: str
    description: str
    targets: List[CleanTarget]
    color: str = "#00ff88"
    needs_sudo: bool = False
    enabled: bool = True
    safe: bool = True

    # Runtime — filled by DustbinScanner
    file_count: int = field(default=0, compare=False, repr=False)
    folder_count: int = field(default=0, compare=False, repr=False)
    size_bytes: int = field(default=0, compare=False, repr=False)
    error: str = field(default="", compare=False, repr=False)
    scan_done: bool = field(default=False, compare=False, repr=False)


# ---------------------------------------------------------------------------
# Category definitions  (Linux / SentinelOS)
# ---------------------------------------------------------------------------

CATEGORIES: List[CleanCategory] = [

    # ── Temp files ─────────────────────────────────────────────────────────
    CleanCategory(
        id="user_temp",
        name="Temp Files",
        icon="🌡",
        description="System /tmp and user cache temp directories",
        color="#00ff88",
        targets=[
            CleanTarget("/tmp", pattern="*", recursive=True, min_age_hours=1),
            CleanTarget("~/.cache/tmp", pattern="*", recursive=True),
            CleanTarget("~/.config/tmp", pattern="*", recursive=True),
        ],
    ),

    # ── App cache (generic) ─────────────────────────────────────────────────
    CleanCategory(
        id="app_cache",
        name="Application Cache",
        icon="🗃",
        description="General application cache in ~/.cache (excludes browsers, pip, GPU)",
        color="#00d4ff",
        targets=[
            # We explicitly exclude browser / special caches by targeting only
            # the safe generic cache dirs; the scanner will skip protected sub-dirs.
            CleanTarget("~/.cache", pattern="*", recursive=True, min_age_hours=24),
        ],
    ),

    # ── Thumbnail cache ─────────────────────────────────────────────────────
    CleanCategory(
        id="thumbnails",
        name="Thumbnail Cache",
        icon="🖼",
        description="Image thumbnail previews (~/.cache/thumbnails)",
        color="#a855f7",
        targets=[
            CleanTarget("~/.cache/thumbnails", pattern="*", recursive=True),
        ],
    ),

    # ── Trash ───────────────────────────────────────────────────────────────
    CleanCategory(
        id="trash",
        name="Trash / Recycle Bin",
        icon="🗑",
        description="Files waiting in the Trash (~/.local/share/Trash)",
        color="#ef4444",
        targets=[
            CleanTarget("~/.local/share/Trash/files",  pattern="*", recursive=True),
            CleanTarget("~/.local/share/Trash/info",   pattern="*", recursive=True),
            CleanTarget("~/.local/share/Trash/expunged", pattern="*", recursive=True),
        ],
    ),

    # ── Browser caches ──────────────────────────────────────────────────────
    CleanCategory(
        id="browser_chrome",
        name="Chrome / Chromium Cache",
        icon="🌐",
        description="Google Chrome and Chromium browser cache & temp data",
        color="#facc15",
        targets=[
            CleanTarget("~/.cache/google-chrome",           recursive=True),
            CleanTarget("~/.cache/chromium",                recursive=True),
            CleanTarget("~/.config/google-chrome/Default/Cache",   recursive=True),
            CleanTarget("~/.config/google-chrome/Default/Code Cache", recursive=True),
            CleanTarget("~/.config/chromium/Default/Cache",         recursive=True),
            CleanTarget("~/.config/chromium/Default/Code Cache",    recursive=True),
        ],
    ),

    CleanCategory(
        id="browser_firefox",
        name="Firefox Cache",
        icon="🦊",
        description="Mozilla Firefox browser cache and session storage",
        color="#f97316",
        targets=[
            CleanTarget("~/.cache/mozilla/firefox", recursive=True),
            CleanTarget("~/.mozilla/firefox",       pattern="*.db-wal", recursive=True),
            CleanTarget("~/.mozilla/firefox",       pattern="*.db-shm", recursive=True),
        ],
    ),

    CleanCategory(
        id="browser_edge",
        name="Microsoft Edge Cache",
        icon="🔷",
        description="Microsoft Edge browser cache and temporary data",
        color="#00d4ff",
        targets=[
            CleanTarget("~/.cache/microsoft-edge",                    recursive=True),
            CleanTarget("~/.config/microsoft-edge/Default/Cache",     recursive=True),
            CleanTarget("~/.config/microsoft-edge/Default/Code Cache", recursive=True),
        ],
    ),

    # ── Python / Node.js package caches ────────────────────────────────────
    CleanCategory(
        id="pip_cache",
        name="Python pip Cache",
        icon="🐍",
        description="Python package manager download cache (~/.cache/pip)",
        color="#00d4ff",
        targets=[
            CleanTarget("~/.cache/pip",  recursive=True),
            CleanTarget("~/.cache/uv",   recursive=True),
        ],
    ),

    CleanCategory(
        id="npm_cache",
        name="npm / Yarn / pnpm Cache",
        icon="📦",
        description="Node.js package manager caches",
        color="#facc15",
        targets=[
            CleanTarget("~/.npm/_cacache",  recursive=True),
            CleanTarget("~/.yarn/cache",    recursive=True),
            CleanTarget("~/.cache/yarn",    recursive=True),
            CleanTarget("~/.pnpm-store",    recursive=True),
        ],
    ),

    # ── GPU shader caches ───────────────────────────────────────────────────
    CleanCategory(
        id="gpu_shader",
        name="GPU Shader Cache",
        icon="🎮",
        description="Compiled GPU shader caches (Mesa / Vulkan / NVIDIA)",
        color="#a855f7",
        targets=[
            CleanTarget("~/.cache/mesa_shader_cache",        recursive=True),
            CleanTarget("~/.cache/radv_builtin_shaders64",   recursive=True),
            CleanTarget("~/.cache/nvidia/GLCache",           recursive=True),
            CleanTarget("~/.nv/ComputeCache",                recursive=True),
        ],
    ),

    # ── Crash dumps ─────────────────────────────────────────────────────────
    CleanCategory(
        id="crash_dumps",
        name="Crash Dumps & Reports",
        icon="💥",
        description="Application crash reports and core dumps",
        color="#ef4444",
        targets=[
            CleanTarget("/var/crash",                         recursive=True, sudo_rm=True),
            CleanTarget("~/.local/share/gnome-abrt",         recursive=True),
            CleanTarget("/var/lib/apport/coredump",          recursive=True, sudo_rm=True),
        ],
    ),

    # ── Log files ───────────────────────────────────────────────────────────
    CleanCategory(
        id="logs",
        name="Old Log Files",
        icon="📋",
        description="Rotated/compressed log files (*.gz, *.1, *.old)",
        color="#64748b",
        enabled=False,          # opt-in by default
        targets=[
            CleanTarget("/var/log", pattern="*.gz",  recursive=True, min_age_hours=24, sudo_rm=True),
            CleanTarget("/var/log", pattern="*.1",   recursive=True, min_age_hours=24, sudo_rm=True),
            CleanTarget("/var/log", pattern="*.old", recursive=True, min_age_hours=24, sudo_rm=True),
            CleanTarget("~/.local/share/xorg",       recursive=True),
        ],
    ),

    # ── Package manager cache (APT) ─────────────────────────────────────────
    CleanCategory(
        id="apt_cache",
        name="APT Package Cache",
        icon="📥",
        description="Downloaded .deb packages waiting in /var/cache/apt/archives",
        color="#a855f7",
        needs_sudo=True,
        enabled=True,
        targets=[
            CleanTarget("/var/cache/apt/archives", pattern="*.deb", recursive=False, sudo_rm=True),
        ],
    ),

    # ── Flatpak cache ───────────────────────────────────────────────────────
    CleanCategory(
        id="flatpak_cache",
        name="Flatpak Cache",
        icon="📱",
        description="Flatpak application temporary and repo cache",
        color="#00ff88",
        targets=[
            CleanTarget("~/.local/share/flatpak/repo/tmp", recursive=True),
            CleanTarget("~/.cache/flatpak",                recursive=True),
        ],
    ),

    # ── Snap cache ──────────────────────────────────────────────────────────
    CleanCategory(
        id="snap_cache",
        name="Snap Cache",
        icon="🔧",
        description="Snap package common cache directories",
        color="#f97316",
        enabled=False,
        targets=[
            CleanTarget("~/snap", pattern=".cache", recursive=True),
        ],
    ),

    # ── Docker build cache ──────────────────────────────────────────────────
    CleanCategory(
        id="docker_cache",
        name="Docker Temp Files",
        icon="🐳",
        description="Docker build temporary files",
        color="#00d4ff",
        enabled=False,
        targets=[
            CleanTarget("~/.docker", pattern="*.tmp", recursive=True),
            CleanTarget("/tmp/docker*", recursive=True),
        ],
    ),

    # ── Systemd journal (opt-in, needs sudo) ────────────────────────────────
    CleanCategory(
        id="journal_logs",
        name="Systemd Journal",
        icon="📖",
        description="Old systemd journal entries — keeps last 7 days",
        color="#64748b",
        needs_sudo=True,
        enabled=False,
        safe=False,
        targets=[],   # handled via journalctl --vacuum-time=7d
    ),

    # ── Recent files list ────────────────────────────────────────────────────
    CleanCategory(
        id="recent_files",
        name="Recent Files List",
        icon="🕘",
        description="Recently opened files history (~/.local/share/recently-used.xbel)",
        color="#64748b",
        enabled=False,
        targets=[
            CleanTarget(
                "~/.local/share/recently-used.xbel",
                recursive=False,
                files_only=True,
            ),
        ],
    ),
]

# Fast lookup dict
CATEGORY_MAP: Dict[str, CleanCategory] = {c.id: c for c in CATEGORIES}
