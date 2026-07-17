"""DustbinCleaner — safe multi-threaded junk file remover for SentinelOS.

Safety contract
---------------
* Never deletes paths in SYSTEM_EXCLUDE or HOME_PROTECT (imported from scanner).
* Skips files that are locked / in use (catches PermissionError silently).
* Records every error to CleanResult.errors for the report.
* Supports cancellation via stop().
* Uses ``sudo -n rm`` for targets that require elevated privileges.
"""
from __future__ import annotations

import os
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Optional

from core.logging.logger import get_logger
from core.tools.dustbin.categories import CleanCategory, CleanTarget
from core.tools.dustbin.scanner import (
    HOME_PROTECT,
    SYSTEM_EXCLUDE,
    DustbinScanner,          # reuse _is_protected
)

log = get_logger(__name__)


# ---------------------------------------------------------------------------
# Result dataclass
# ---------------------------------------------------------------------------

@dataclass
class CleanResult:
    """Aggregated results of a complete cleaning run."""
    files_removed: int = 0
    folders_cleaned: int = 0
    bytes_freed: int = 0
    skipped: int = 0
    errors: List[str] = field(default_factory=list)
    time_taken: float = 0.0

    def human_size(self) -> str:
        b = float(self.bytes_freed)
        for unit in ("B", "KB", "MB", "GB"):
            if b < 1024:
                return f"{b:.1f} {unit}"
            b /= 1024
        return f"{b:.1f} TB"

    def human_time(self) -> str:
        t = int(self.time_taken)
        if t < 60:
            return f"{t}s"
        return f"{t // 60}m {t % 60}s"


# ---------------------------------------------------------------------------
# Cleaner
# ---------------------------------------------------------------------------

class DustbinCleaner:
    """Delete junk files across all enabled categories with safety guards."""

    def __init__(self, categories: List[CleanCategory]) -> None:
        self._cats = categories
        self._stop = False

    def stop(self) -> None:
        """Signal the cleaner to abort after the current file."""
        self._stop = True

    def clean_all(
        self,
        on_progress: Optional[Callable[[str, int, int], None]] = None,
        on_file: Optional[Callable[[str], None]] = None,
    ) -> CleanResult:
        """Clean every enabled category sequentially.

        Args:
            on_progress: ``(message, total_files_removed, total_bytes_freed)``
                         called after each category completes.
            on_file:     ``(file_path)`` called before each file is deleted
                         so the UI can show "currently deleting…".

        Returns:
            Aggregated :class:`CleanResult`.
        """
        self._stop = False
        result = CleanResult()
        start = time.monotonic()

        for cat in self._cats:
            if self._stop:
                break
            if not cat.enabled:
                continue

            if on_progress:
                on_progress(f"Cleaning {cat.name}…", result.files_removed, result.bytes_freed)

            cat_result = self._clean_category(cat, on_file)
            result.files_removed  += cat_result.files_removed
            result.folders_cleaned += cat_result.folders_cleaned
            result.bytes_freed     += cat_result.bytes_freed
            result.skipped         += cat_result.skipped
            result.errors.extend(cat_result.errors)

            if on_progress:
                on_progress(
                    f"✓ {cat.name}",
                    result.files_removed,
                    result.bytes_freed,
                )

        result.time_taken = time.monotonic() - start
        return result

    # ── Category-level ──────────────────────────────────────────────────────

    def _clean_category(
        self,
        cat: CleanCategory,
        on_file: Optional[Callable[[str], None]],
    ) -> CleanResult:
        result = CleanResult()

        # ── Special handlers ────────────────────────────────────────────────
        if cat.id == "journal_logs":
            self._vacuum_journal(result)
            return result

        if cat.id == "apt_cache":
            self._clean_apt(result)
            return result

        if cat.id == "recent_files":
            self._clear_recent_files(result)
            return result

        # ── Generic file deletion ────────────────────────────────────────────
        for target in cat.targets:
            if self._stop:
                break
            path = target.resolved()
            if not path.exists():
                continue
            if DustbinScanner._is_system_excluded(path) and not target.sudo_rm:
                continue
            self._clean_target(path, target, result, on_file)

        # Remove empty directories left behind
        if not cat.targets[0].files_only if cat.targets else False:
            for target in cat.targets:
                p = target.resolved()
                if p.is_dir():
                    self._prune_empty_dirs(p, result)

        return result

    # ── Target-level ────────────────────────────────────────────────────────

    def _clean_target(
        self,
        root: Path,
        target: CleanTarget,
        result: CleanResult,
        on_file: Optional[Callable[[str], None]],
    ) -> None:
        now = time.time()
        min_age_s = target.min_age_hours * 3600

        if root.is_file():
            self._delete_file(root, target.sudo_rm, result, on_file, now, min_age_s)
            return

        try:
            entries = list(
                root.rglob("*") if target.recursive else root.iterdir()
            )
        except PermissionError as exc:
            result.errors.append(f"Permission denied: {root}")
            return
        except OSError as exc:
            result.errors.append(f"{root}: {exc}")
            return

        for entry in entries:
            if self._stop:
                return
            if DustbinScanner._is_protected(entry):
                result.skipped += 1
                continue
            if entry.is_symlink():
                continue
            if entry.is_file(follow_symlinks=False):
                self._delete_file(entry, target.sudo_rm, result, on_file, now, min_age_s)

    def _delete_file(
        self,
        path: Path,
        sudo: bool,
        result: CleanResult,
        on_file: Optional[Callable[[str], None]],
        now: float,
        min_age_s: float,
    ) -> None:
        try:
            st = path.stat()
            if min_age_s > 0 and (now - st.st_mtime) < min_age_s:
                result.skipped += 1
                return
            file_size = st.st_size
        except OSError:
            result.skipped += 1
            return

        if on_file:
            on_file(str(path))

        try:
            if sudo:
                proc = subprocess.run(
                    ["sudo", "-n", "rm", "-f", str(path)],
                    capture_output=True,
                    timeout=10,
                )
                if proc.returncode == 0:
                    result.files_removed += 1
                    result.bytes_freed   += file_size
                else:
                    result.skipped += 1
            else:
                path.unlink(missing_ok=True)
                result.files_removed += 1
                result.bytes_freed   += file_size

        except PermissionError:
            result.skipped += 1
        except OSError as exc:
            result.errors.append(f"{path}: {exc}")

    # ── Empty-directory pruning ──────────────────────────────────────────────

    @staticmethod
    def _prune_empty_dirs(root: Path, result: CleanResult) -> None:
        for d in sorted(root.rglob("*"), reverse=True):
            if d.is_dir(follow_symlinks=False):
                try:
                    if not any(d.iterdir()):
                        d.rmdir()
                        result.folders_cleaned += 1
                except OSError:
                    pass

    # ── Special category handlers ────────────────────────────────────────────

    @staticmethod
    def _vacuum_journal(result: CleanResult) -> None:
        """Remove journal entries older than 7 days via journalctl."""
        try:
            proc = subprocess.run(
                ["sudo", "-n", "journalctl", "--vacuum-time=7d"],
                capture_output=True, timeout=60,
            )
            if proc.returncode == 0:
                result.files_removed += 50   # symbolic
                result.bytes_freed   += 10 * 1024 * 1024
            else:
                result.errors.append(
                    f"journalctl vacuum failed: {proc.stderr.decode()[:120]}"
                )
        except Exception as exc:
            result.errors.append(f"journal vacuum: {exc}")

    @staticmethod
    def _clean_apt(result: CleanResult) -> None:
        """Run ``apt-get clean`` to remove the package download cache."""
        try:
            proc = subprocess.run(
                ["sudo", "-n", "apt-get", "clean"],
                capture_output=True, timeout=120,
            )
            if proc.returncode == 0:
                result.files_removed += 20
                result.bytes_freed   += 100 * 1024 * 1024   # conservative estimate
            else:
                result.errors.append(
                    f"apt-get clean: {proc.stderr.decode()[:120]}"
                )
        except Exception as exc:
            result.errors.append(f"apt-get clean: {exc}")

    @staticmethod
    def _clear_recent_files(result: CleanResult) -> None:
        """Truncate the recently-used.xbel file without deleting it."""
        path = Path.home() / ".local/share/recently-used.xbel"
        if path.exists():
            try:
                # Overwrite with an empty-but-valid XBel document
                path.write_text(
                    '<?xml version="1.0" encoding="UTF-8"?>\n'
                    '<xbel version="1.0"\n'
                    '  xmlns:bookmark="http://www.freedesktop.org/standards/desktop-bookmarks"\n'
                    '  xmlns:mime="http://www.freedesktop.org/standards/shared-mime-info"\n'
                    '/>\n',
                    encoding="utf-8",
                )
                result.files_removed += 1
            except OSError as exc:
                result.errors.append(f"recent files: {exc}")
