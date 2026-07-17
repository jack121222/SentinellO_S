"""StandardTool – a concrete base class that all tool wrappers extend.

``StandardTool`` sits between the abstract :class:`~core.tools.base_tool.BaseTool`
and the individual tool implementations.  It provides:

* Binary detection via :func:`shutil.which`.
* Safe subprocess execution with configurable timeout.
* Shared ``_run_subprocess`` helper.
* Automatic logging via the SentinelOS logging subsystem.
* Registration hook that calls :class:`~core.tools.tool_manager.ToolManager`.
"""

from __future__ import annotations

import shutil
import subprocess
from typing import Any, Dict, List, Optional

from core.tools.base_tool import BaseTool
from core.errors import (
    ToolNotInstalledError,
    ToolExecutionError,
    ToolTimeoutError,
)
from core.logging.logger import get_logger

log = get_logger(__name__)


class StandardTool(BaseTool):
    """Concrete base providing shared helpers for all tool wrappers.

    Sub‑classes only need to implement:
    * :meth:`parse_output` – convert raw stdout to a structured dict.

    They may override:
    * :meth:`_build_command` – assemble the exact argument list.
    * :meth:`execute` – if they need non‑default subprocess behaviour.
    """

    #: seconds before the subprocess is killed
    TIMEOUT: int = 120

    def __init__(self, name: str, binary_names: List[str]) -> None:
        """Create a new StandardTool instance.

        Args:
            name: Human‑readable name (e.g. ``"nmap"``).
            binary_names: Ordered list of binary names to search in PATH.
        """
        super().__init__(name)
        self._binary_names = binary_names
        self._executable_path: Optional[str] = None

    # ── Detection ─────────────────────────────────────────────────────────────

    def detect(self) -> bool:
        """Return ``True`` if the tool binary is available on the system.

        Searches each name in :attr:`_binary_names` via :func:`shutil.which`.
        Caches the resolved path in :attr:`_executable_path`.

        Returns:
            ``True`` if found, ``False`` otherwise.
        """
        for binary in self._binary_names:
            path = shutil.which(binary)
            if path:
                self._executable_path = path
                log.debug("Detected %s at %s", self.name, path)
                return True
        log.warning("Binary not found for tool: %s (tried: %s)", self.name, self._binary_names)
        return False

    # ── Execution ─────────────────────────────────────────────────────────────

    def _build_command(self, target: str, args: Optional[Dict[str, Any]] = None) -> List[str]:
        """Build the subprocess command list.

        Args:
            target: Target string (IP, URL, domain, file path, …).
            args: Optional extra flags as ``{flag: value}``.  Use ``None`` as
                the value for boolean flags (e.g. ``{"-v": None}``).

        Returns:
            A list suitable for :func:`subprocess.run`.

        Raises:
            ToolNotInstalledError: If the binary has not been detected.
        """
        if not self._executable_path:
            raise ToolNotInstalledError(
                f"{self.name} binary not found.",
                f"Searched: {self._binary_names}",
            )
        cmd: List[str] = [self._executable_path]
        if args:
            for flag, value in args.items():
                cmd.append(str(flag))
                if value is not None:
                    cmd.append(str(value))
        cmd.append(str(target))
        return cmd

    def execute(self, target: str, args: Optional[Dict[str, Any]] = None) -> str:
        """Execute the tool and return its raw stdout.

        Args:
            target: Scan target.
            args: Extra command‑line arguments.

        Returns:
            Raw stdout as a string.

        Raises:
            ToolNotInstalledError: Binary not found.
            ToolExecutionError: Non‑zero exit code.
            ToolTimeoutError: Process exceeded :attr:`TIMEOUT`.
        """
        if not self.detect():
            raise ToolNotInstalledError(
                f"{self.name} is not installed.",
                f"Searched: {self._binary_names}",
            )
        cmd = self._build_command(target, args)
        log.info("Running %s: %s", self.name, " ".join(cmd))
        return self._run_subprocess(cmd)

    def _run_subprocess(self, cmd: List[str]) -> str:
        """Low‑level subprocess runner.

        Args:
            cmd: Command list passed to :func:`subprocess.run`.

        Returns:
            Combined stdout string.

        Raises:
            ToolExecutionError: Non‑zero exit code.
            ToolTimeoutError: Subprocess timed out.
        """
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.TIMEOUT,
            )
        except subprocess.TimeoutExpired as exc:
            raise ToolTimeoutError(
                f"{self.name} timed out after {self.TIMEOUT}s.",
                str(exc),
            ) from exc
        except Exception as exc:
            raise ToolExecutionError(f"{self.name} failed to start.", str(exc)) from exc

        if result.returncode != 0:
            raise ToolExecutionError(
                f"{self.name} exited with code {result.returncode}.",
                result.stderr or result.stdout,
            )
        return result.stdout

    # ── Convenience ──────────────────────────────────────────────────────────

    def run(self, target: str, args: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Full lifecycle: detect → execute → parse.

        Args:
            target: Scan target.
            args: Extra arguments passed through to :meth:`execute`.

        Returns:
            Structured result dict from :meth:`parse_output`.

        Raises:
            ToolNotInstalledError: If the binary is missing.
            ToolExecutionError: If the process fails.
            ToolParseError: If output cannot be parsed.
        """
        raw = self.execute(target, args)
        return self.parse_output(raw)

    def parse_output(self, raw_output: str) -> Dict[str, Any]:
        """Return raw output wrapped in a minimal dict.

        Sub‑classes should override this to provide structured JSON.

        Args:
            raw_output: Raw stdout from the tool.

        Returns:
            A dictionary with key ``"raw"`` containing the raw output.
        """
        return {"raw": raw_output}
