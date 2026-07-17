"""Base abstract class for all tool wrappers in SentinelOS.

All external security tools (nmap, masscan, etc.) must inherit from this class.
It defines the minimal interface required by the ToolManager and the workflow engine.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict


class BaseTool(ABC):
    """Abstract base class for tool wrappers.

    Sub‑classes must implement three core methods:
    * ``detect`` – check whether the binary is installed and return ``True``/``False``.
    * ``execute`` – run the tool with supplied arguments and return raw output.
    * ``parse_output`` – convert the raw output into a structured ``dict``.
    """

    def __init__(self, name: str):
        self.name = name

    @abstractmethod
    def detect(self) -> bool:
        """Return ``True`` if the tool binary is available on the system.

        Implementations should perform a lightweight check, e.g., ``shutil.which``.
        """
        raise NotImplementedError

    @abstractmethod
    def execute(self, *args: Any, **kwargs: Any) -> str:
        """Execute the tool and return its raw stdout as a string.

        ``*args`` and ``**kwargs`` are tool‑specific arguments.
        """
        raise NotImplementedError

    @abstractmethod
    def parse_output(self, raw_output: str) -> Dict[str, Any]:
        """Parse the raw output and return a JSON‑serialisable dictionary.
        """
        raise NotImplementedError
