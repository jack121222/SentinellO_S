"""DustbinScanner — parallel filesystem scanner for Smart Dustbin.

Uses a ThreadPoolExecutor so every category is scanned concurrently.
Each category emits its own ``on_category_done`` callback so the UI can
update incrementally as results arrive.
"""
from __future__ import annotations

import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Callable, List, Optional

from core.logging.logger import get_logger
from core.tools.dustbin.categories import CleanCategory, CleanTarget

log = get_logger(__name__)

# ── Safety exclusion sets ────────────────────────────────────────────────────

# Absolute paths that are NEVER entered by the scanner
SYSTEM_EXCLUDE: set[str] = {
    "/bin", "/sbin", "/usr/bin", "/usr/sbin",
    "/lib", "/lib32", "/lib64", "/usr/lib",
    "/etc", "/boot", "/dev", "/proc", "/sys",
    "/run", "/snap",
}

# Home-relative paths never entered (relative to HOME)
HOME_PROTECT: set[str] = {
    "Documents", "Pictures", "Videos", "Music", "Downloads",
    ".ssh", ".gnupg", ".config/sentinel",
    ".local/share/keyrings",
}

# Cache sub-dirs that are managed by their own dedicated categories
# (prevents double-counting when app_cache scans ~/.cache)
CACHE_SUBCATEGORY_DIRS: set[str] = {
    "thumbnails", "google-chrome", "chromium",
    "mozilla", "microsoft-edge", "pip", "uv",
    "mesa_shader_cache", "radv_builtin_shaders64",
    "nvidia", "flatpak", "yarn",
}


class DustbinScanner:
    """Scan all enabled :class:`CleanCategory` objects in parallel."""

    def __init__(self, categories: List[CleanCategory]) -> None:
        self._cats = categories

    # ── Public API ───────────────────────────────────────────────────────────

    def scan_all(
        self,
        on_category_done: Optional[Callable[[CleanCategory], None]] = None,
        on_progress: Optional[Callable[[str], None]] = None,
        max_workers: int = 8,
    ) -> List[CleanCategory]:
        """Scan every enabled category concurrently.

        Args:
            on_category_done: Invoked on the worker thread when a category
                              finishes scanning — signal it to the Qt main
                              thread via ``pyqtSignal``.
            on_progress:      Invoked with a status string during scanning.
            max_workers:      ThreadPoolExecutor concurrency cap.

        Returns:
            The same ``categories`` list with runtime fields populated.
        """
        enabled = [c for c in self._cats if c.enabled]
        if not enabled:
            return self._cats

        with ThreadPoolExecutor(max_workers=min(max_workers, len(enabled))) as pool:
            future_to_cat = {
                pool.submit(self._scan_category, cat, on_progress): cat
                for cat in enabled
            }
            for future in as_completed(future_to_cat):
                cat = future_to_cat[future]
                try:
                    future.result()
                except Exception as exc:
                    cat.error = str(exc)[:160]
                    log.warning("Scan failed for %s: %s", cat.id, exc)
                cat.scan_done = True
                if on_category_done:
                    on_category_done(cat)

        return self._cats

    # ── Private helpers ──────────────────────────────────────────────────────

    def _scan_category(
        self,
        cat: CleanCategory,
        on_progress: Optional[Callable[[str], None]],
    ) -> None:
        if on_progress:
            on_progress(f"Scanning {cat.name}…")

        # Special handler for journalctl
        if cat.id == "journal_logs":
            cat.size_bytes = self._journal_size()
            cat.file_count = 1
            return

        total_size = total_files = total_folders = 0

        for target in cat.targets:
            path = target.resolved()
            if not path.exists():
                continue
            if self._is_system_excluded(path):
                log.debug("Skipping system path: %s", path)
                continue
            try:
                s, f, d = self._walk(path, target, cat.id)
                total_size    += s
                total_files   += f
                total_folders += d
            except PermissionError:
                pass
            except OSError as exc:
                log.debug("Scan OSError %s: %s", path, exc)

        cat.size_bytes    = total_size
        cat.file_count    = total_files
        cat.folder_count  = total_folders

    def _walk(
        self,
        root: Path,
        target: CleanTarget,
        cat_id: str,
    ) -> tuple[int, int, int]:
        """Walk *root* and return (total_bytes, file_count, folder_count)."""
        now = time.time()
        min_age_s = target.min_age_hours * 3600
        size = files = folders = 0

        if root.is_file():
            try:
                st = root.stat()
                if min_age_s == 0 or (now - st.st_mtime) >= min_age_s:
                    size += st.st_size
                    files += 1
            except OSError:
                pass
            return size, files, folders

        iterator = (
            root.rglob("*") if target.recursive else root.iterdir()
        )

        for entry in iterator:
            try:
                # Skip protected paths
                if self._is_protected(entry):
                    continue
                # When scanning generic app_cache, skip sub-dirs handled by
                # their own categories (browser caches, pip, GPU, etc.)
                if cat_id == "app_cache" and self._is_cache_subcategory(entry):
                    continue

                if entry.is_symlink():
                    continue

                if entry.is_file(follow_symlinks=False):
                    st = entry.stat(follow_symlinks=False)
                    if min_age_s == 0 or (now - st.st_mtime) >= min_age_s:
                        size  += st.st_size
                        files += 1
                elif entry.is_dir(follow_symlinks=False):
                    folders += 1

            except OSError:
                pass

        return size, files, folders

    # ── Protection checks ────────────────────────────────────────────────────

    @staticmethod
    def _is_system_excluded(path: Path) -> bool:
        s = str(path)
        return any(s == ex or s.startswith(ex + "/") for ex in SYSTEM_EXCLUDE)

    @staticmethod
    def _is_protected(entry: Path) -> bool:
        """Return True if *entry* should never be touched."""
        s = str(entry)
        # System paths
        for ex in SYSTEM_EXCLUDE:
            if s.startswith(ex):
                return True
        # Home protected dirs
        home = str(Path.home())
        for rel in HOME_PROTECT:
            if s.startswith(os.path.join(home, rel)):
                return True
        return False

    @staticmethod
    def _is_cache_subcategory(entry: Path) -> bool:
        """Return True when entry is a top-level cache dir handled separately."""
        if entry.parent == Path.home() / ".cache":
            return entry.name in CACHE_SUBCATEGORY_DIRS
        return False

    # ── Journal estimation ───────────────────────────────────────────────────

    @staticmethod
    def _journal_size() -> int:
        """Estimate bytes that ``journalctl --vacuum-time=7d`` would reclaim."""
        try:
            import re
            import subprocess
            res = subprocess.run(
                ["journalctl", "--disk-usage"],
                capture_output=True, text=True, timeout=6,
            )
            m = re.search(r"([\d.]+)\s*([KMGT]?)B", res.stdout)
            if m:
                val = float(m.group(1))
                prefix = m.group(2)
                mult = {"": 1, "K": 1024, "M": 1024**2, "G": 1024**3, "T": 1024**4}
                total = int(val * mult.get(prefix, 1))
                return int(total * 0.65)   # assume 65% of journal is reclaimable
        except Exception:
            pass
        return 0
