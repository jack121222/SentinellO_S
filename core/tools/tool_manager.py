"""SentinelOS ToolManager – centralised registry for all tool wrappers.

The ToolManager is a singleton‑style service that:
* Maintains a name‑indexed registry of :class:`~core.tools.base_tool.BaseTool` instances.
* Supports lazy registration from multiple sources (built‑in, plugins, wrappers).
* Provides ``get``, ``list_tools``, and ``detect_all`` helpers.
* Automatically attempts to detect which tools are installed at startup.
"""

from __future__ import annotations

from typing import Dict, Iterator, List, Optional, Type

from core.tools.base_tool import BaseTool
from core.errors import ToolError
from core.logging.logger import get_logger

log = get_logger(__name__)


class ToolManager:
    """Central registry for all SentinelOS tool wrappers.

    Usage::

        manager = ToolManager()
        manager.register_instance(NmapTool())
        nmap = manager.get("nmap")
        result = nmap.run("192.168.1.0/24")
    """

    def __init__(self) -> None:
        """Initialise an empty tool registry."""
        self._tools: Dict[str, BaseTool] = {}

    # ── Registration ───────────────────────────────────────────────────────────

    def register(self, tool: BaseTool) -> None:
        """Register a tool instance in the registry.

        Args:
            tool: An instance of a :class:`BaseTool` subclass.
        """
        if tool.name in self._tools:
            log.debug("Tool '%s' already registered – skipping.", tool.name)
            return
        self._tools[tool.name] = tool
        log.info("Registered tool: %s", tool.name)

    def register_class(self, cls: Type[BaseTool], *args, **kwargs) -> None:
        """Instantiate *cls* with ``*args, **kwargs`` and register it.

        Args:
            cls: A :class:`BaseTool` subclass.
            *args: Positional arguments forwarded to the constructor.
            **kwargs: Keyword arguments forwarded to the constructor.
        """
        instance = cls(*args, **kwargs)
        self.register(instance)

    def unregister(self, name: str) -> None:
        """Remove a tool from the registry.

        Args:
            name: Tool name.
        """
        if name in self._tools:
            del self._tools[name]
            log.info("Unregistered tool: %s", name)

    # ── Lookup ─────────────────────────────────────────────────────────────────

    def get(self, name: str) -> BaseTool:
        """Return the tool with *name*.

        Args:
            name: Registered tool name.

        Returns:
            The :class:`BaseTool` instance.

        Raises:
            ToolError: If the tool is not in the registry.
        """
        tool = self._tools.get(name)
        if tool is None:
            available = ", ".join(sorted(self._tools.keys())) or "none"
            raise ToolError(
                f"Tool '{name}' not found.",
                f"Available tools: {available}",
            )
        return tool

    def get_or_none(self, name: str) -> Optional[BaseTool]:
        """Return the tool with *name* or ``None`` if not registered.

        Args:
            name: Registered tool name.

        Returns:
            The tool instance or ``None``.
        """
        return self._tools.get(name)

    def list_tools(self) -> List[str]:
        """Return a sorted list of registered tool names.

        Returns:
            Sorted list of tool name strings.
        """
        return sorted(self._tools.keys())

    def __iter__(self) -> Iterator[BaseTool]:
        """Iterate over all registered tool instances."""
        return iter(self._tools.values())

    def __len__(self) -> int:
        """Return the number of registered tools."""
        return len(self._tools)

    # ── Detection ──────────────────────────────────────────────────────────────

    def detect_all(self) -> Dict[str, bool]:
        """Run :meth:`~BaseTool.detect` on every registered tool.

        Returns:
            A dict mapping each tool name to its detection result (``True`` /
            ``False``).
        """
        results: Dict[str, bool] = {}
        for name, tool in self._tools.items():
            try:
                results[name] = tool.detect()
            except Exception as exc:
                log.error("Error detecting tool '%s': %s", name, exc)
                results[name] = False
        return results

    def installed_tools(self) -> List[str]:
        """Return the names of tools that are currently installed.

        Returns:
            List of tool names whose :meth:`~BaseTool.detect` returned ``True``.
        """
        return [name for name, ok in self.detect_all().items() if ok]


# ── Module‑level singleton ─────────────────────────────────────────────────────

_default_manager: Optional[ToolManager] = None


def get_tool_manager() -> ToolManager:
    """Return the global :class:`ToolManager` singleton, creating it if needed.

    Returns:
        The module‑level ``ToolManager`` instance.
    """
    global _default_manager
    if _default_manager is None:
        _default_manager = ToolManager()
        _register_builtin_tools(_default_manager)
    return _default_manager


def _register_builtin_tools(manager: ToolManager) -> None:
    """Auto‑register all built‑in tool wrappers with *manager*.

    Wrappers are imported lazily so that missing binaries do not prevent startup.

    Args:
        manager: The :class:`ToolManager` to register tools into.
    """
    wrappers = [
        ("tools.wrappers.nmap_wrapper", "NmapTool"),
        ("tools.wrappers.masscan_wrapper", "MasscanTool"),
        ("tools.wrappers.rustscan_wrapper", "RustScanTool"),
        ("tools.wrappers.nikto_wrapper", "NiktoTool"),
        ("tools.wrappers.whatweb_wrapper", "WhatWebTool"),
        ("tools.wrappers.gobuster_wrapper", "GobusterTool"),
        ("tools.wrappers.ffuf_wrapper", "FFUFTool"),
        ("tools.wrappers.sqlmap_wrapper", "SQLMapTool"),
        ("tools.wrappers.hydra_wrapper", "HydraTool"),
        ("tools.wrappers.john_wrapper", "JohnTool"),
        ("tools.wrappers.hashcat_wrapper", "HashcatTool"),
        ("tools.wrappers.amass_wrapper", "AmassTool"),
        ("tools.wrappers.subfinder_wrapper", "SubfinderTool"),
        ("tools.wrappers.theharvester_wrapper", "TheHarvesterTool"),
        ("tools.wrappers.enum4linux_wrapper", "Enum4LinuxTool"),
        ("tools.wrappers.cme_wrapper", "CrackMapExecTool"),
        ("tools.wrappers.responder_wrapper", "ResponderTool"),
        ("tools.wrappers.aircrack_wrapper", "AircrackTool"),
        ("tools.wrappers.tshark_wrapper", "TSharkTool"),
    ]
    for module_path, class_name in wrappers:
        try:
            import importlib
            module = importlib.import_module(module_path)
            cls = getattr(module, class_name)
            manager.register_class(cls)
        except ImportError:
            log.debug("Optional wrapper not available: %s.%s", module_path, class_name)
        except Exception as exc:
            log.warning("Failed to register %s.%s: %s", module_path, class_name, exc)
