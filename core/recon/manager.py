"""SentinelOS ReconManager – high‑level reconnaissance orchestrator.

Combines multiple tool wrappers into a cohesive reconnaissance pipeline driven
by :class:`~core.scans.profile.ScanProfile`.  Results from each tool are merged
into a single structured JSON report.

Usage::

    from core.recon.manager import ReconManager
    manager = ReconManager()
    report = manager.run(target="192.168.1.0/24", profile_name="quick")
"""

from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Optional

from core.errors import ReconError
from core.logging.logger import get_logger
from core.scans.profile import ScanProfile, profile_registry
from core.tools.tool_manager import get_tool_manager

log = get_logger(__name__)


class ReconManager:
    """Orchestrate multi‑tool reconnaissance runs.

    The manager loads a :class:`~core.scans.profile.ScanProfile`, resolves the
    required tools from the :class:`~core.tools.tool_manager.ToolManager`, and
    executes them against the specified target.  Results are aggregated into a
    unified report dictionary.
    """

    def __init__(self, max_workers: int = 4) -> None:
        """Create a ReconManager.

        Args:
            max_workers: Maximum parallel tool threads (when the profile allows).
        """
        self._tool_manager = get_tool_manager()
        self._max_workers = max_workers

    def run(
        self,
        target: str,
        profile_name: str = "quick",
        extra_options: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Run a full reconnaissance scan.

        Args:
            target: IP address, CIDR range, hostname, or URL to scan.
            profile_name: Name of the :class:`ScanProfile` to use.
            extra_options: Optional per‑tool option overrides that take precedence
                over the profile's built‑in options.

        Returns:
            A unified report dictionary with keys ``"target"``, ``"profile"``,
            ``"started_at"``, ``"finished_at"``, ``"duration_s"``,
            ``"tool_results"`` (dict keyed by tool name), and ``"errors"``.

        Raises:
            ReconError: If the profile cannot be found or a critical tool fails.
        """
        profile = profile_registry.get(profile_name)
        log.info("Starting recon: target=%s profile=%s", target, profile_name)

        # Build merged options
        merged_opts = dict(profile.options)
        if extra_options:
            for tool_name, opts in extra_options.items():
                merged_opts.setdefault(tool_name, {}).update(opts)

        # Resolve tools
        tools_to_run = self._resolve_tools(profile)

        started_at = time.time()
        tool_results: Dict[str, Any] = {}
        errors: List[Dict[str, str]] = []

        if profile.parallel and len(tools_to_run) > 1:
            tool_results, errors = self._run_parallel(target, tools_to_run, merged_opts)
        else:
            tool_results, errors = self._run_serial(target, tools_to_run, merged_opts)

        finished_at = time.time()
        report = {
            "target": target,
            "profile": profile_name,
            "started_at": started_at,
            "finished_at": finished_at,
            "duration_s": round(finished_at - started_at, 2),
            "tool_results": tool_results,
            "errors": errors,
        }
        log.info(
            "Recon complete: target=%s profile=%s duration=%.1fs",
            target, profile_name, report["duration_s"],
        )
        return report

    def _resolve_tools(self, profile: ScanProfile) -> List[Any]:
        """Return tool instances for the profile, logging missing ones.

        Args:
            profile: The :class:`ScanProfile` whose tools to resolve.

        Returns:
            List of tool instances available on this system.
        """
        resolved = []
        for tool_name in profile.tools:
            tool = self._tool_manager.get_or_none(tool_name)
            if tool is None:
                log.warning("Profile '%s' requires '%s' but it is not registered.", profile.name, tool_name)
                continue
            if not tool.detect():
                log.warning("Tool '%s' is not installed – skipping.", tool_name)
                continue
            resolved.append(tool)
        return resolved

    def _run_serial(
        self,
        target: str,
        tools: List[Any],
        options: Dict[str, Dict[str, Any]],
    ) -> tuple[Dict[str, Any], List[Dict[str, str]]]:
        """Run tools one by one.

        Args:
            target: Scan target.
            tools: List of resolved tool instances.
            options: Per‑tool options dict.

        Returns:
            Tuple of (results, errors).
        """
        results: Dict[str, Any] = {}
        errors: List[Dict[str, str]] = []
        for tool in tools:
            try:
                opts = options.get(tool.name, {})
                results[tool.name] = tool.run(target, opts if opts else None)
            except Exception as exc:
                log.error("Tool '%s' failed: %s", tool.name, exc)
                errors.append({"tool": tool.name, "error": str(exc)})
        return results, errors

    def _run_parallel(
        self,
        target: str,
        tools: List[Any],
        options: Dict[str, Dict[str, Any]],
    ) -> tuple[Dict[str, Any], List[Dict[str, str]]]:
        """Run tools concurrently using a thread pool.

        Args:
            target: Scan target.
            tools: List of resolved tool instances.
            options: Per‑tool options dict.

        Returns:
            Tuple of (results, errors).
        """
        results: Dict[str, Any] = {}
        errors: List[Dict[str, str]] = []

        with ThreadPoolExecutor(max_workers=self._max_workers) as pool:
            futures = {
                pool.submit(tool.run, target, options.get(tool.name) or None): tool
                for tool in tools
            }
            for future in as_completed(futures):
                tool = futures[future]
                try:
                    results[tool.name] = future.result()
                except Exception as exc:
                    log.error("Parallel tool '%s' failed: %s", tool.name, exc)
                    errors.append({"tool": tool.name, "error": str(exc)})

        return results, errors

    def available_profiles(self) -> List[str]:
        """Return all registered scan profile names.

        Returns:
            Sorted list of profile name strings.
        """
        return profile_registry.list_profiles()

    def installed_tools(self) -> List[str]:
        """Return names of tools that are currently installed on the system.

        Returns:
            List of installed tool name strings.
        """
        return self._tool_manager.installed_tools()
