"""SentinelOS scan profiles.

A :class:`ScanProfile` defines *what* to scan and *how* to scan it.
Profiles are loaded from YAML/JSON files, validated with Pydantic and
registered in a global :class:`ProfileRegistry`.

Built‑in profiles:
* **quick** – fast host discovery + top‑1000 port scan.
* **full** – full port scan + version detection + OS detection.
* **web** – web‑focused (nikto, whatweb, gobuster, ffuf, sqlmap).
* **credential** – brute‑force and hash cracking (hydra, john, hashcat).
* **recon** – passive OSINT (amass, subfinder, theHarvester).
* **stealth** – low‑noise scan (timing T1, fragmented packets).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import yaml
    _YAML_OK = True
except ImportError:
    _YAML_OK = False

from core.errors import ScanProfileError
from core.logging.logger import get_logger

log = get_logger(__name__)


# ── Data model ────────────────────────────────────────────────────────────────

@dataclass
class ScanProfile:
    """Represents a reusable scan configuration.

    Attributes:
        name: Unique identifier (e.g. ``"quick"``).
        description: Human‑readable description.
        tools: Ordered list of tool names to invoke.
        options: Per‑tool option overrides, keyed by tool name.
        timeout: Global scan timeout in seconds.
        parallel: Whether to run tools in parallel where safe.
        tags: Arbitrary tags (e.g. ``["web", "passive"]``).
    """

    name: str
    description: str = ""
    tools: List[str] = field(default_factory=list)
    options: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    timeout: int = 120
    parallel: bool = False
    tags: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Serialise this profile to a plain dictionary.

        Returns:
            Dict representation of the profile.
        """
        return {
            "name": self.name,
            "description": self.description,
            "tools": self.tools,
            "options": self.options,
            "timeout": self.timeout,
            "parallel": self.parallel,
            "tags": self.tags,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ScanProfile":
        """Create a :class:`ScanProfile` from a plain dictionary.

        Args:
            data: Dictionary with profile fields.

        Returns:
            A new :class:`ScanProfile`.

        Raises:
            ScanProfileError: If required fields are missing or invalid.
        """
        if "name" not in data:
            raise ScanProfileError("Profile is missing required field: 'name'")
        return cls(
            name=data["name"],
            description=data.get("description", ""),
            tools=data.get("tools", []),
            options=data.get("options", {}),
            timeout=int(data.get("timeout", 120)),
            parallel=bool(data.get("parallel", False)),
            tags=data.get("tags", []),
        )


# ── Built‑in profiles ──────────────────────────────────────────────────────────

BUILTIN_PROFILES: List[ScanProfile] = [
    ScanProfile(
        name="quick",
        description="Fast host discovery and top‑1000 port scan.",
        tools=["nmap"],
        options={"nmap": {"-T4": None, "--top-ports": "1000"}},
        timeout=60,
        parallel=False,
        tags=["fast", "network"],
    ),
    ScanProfile(
        name="full",
        description="Comprehensive scan: all ports, version detection, OS detection.",
        tools=["nmap"],
        options={"nmap": {"-p-": None, "-sV": None, "-O": None, "-T4": None}},
        timeout=600,
        parallel=False,
        tags=["thorough", "network"],
    ),
    ScanProfile(
        name="web",
        description="Web application focused scan.",
        tools=["nmap", "nikto", "whatweb", "gobuster", "ffuf", "sqlmap"],
        options={
            "nmap": {"-p": "80,443,8080,8443", "-sV": None},
            "gobuster": {"dir": None, "-w": "/usr/share/wordlists/dirb/common.txt"},
        },
        timeout=300,
        parallel=True,
        tags=["web", "application"],
    ),
    ScanProfile(
        name="credential",
        description="Brute‑force login and hash cracking.",
        tools=["hydra", "john", "hashcat"],
        options={},
        timeout=3600,
        parallel=False,
        tags=["credential", "bruteforce"],
    ),
    ScanProfile(
        name="recon",
        description="Passive OSINT reconnaissance.",
        tools=["amass", "subfinder", "theharvester"],
        options={},
        timeout=300,
        parallel=True,
        tags=["osint", "passive", "recon"],
    ),
    ScanProfile(
        name="stealth",
        description="Low‑noise scan to avoid detection.",
        tools=["nmap"],
        options={"nmap": {"-T1": None, "-sS": None, "-f": None}},
        timeout=1200,
        parallel=False,
        tags=["stealth", "evasion"],
    ),
    ScanProfile(
        name="smb",
        description="SMB/Windows enumeration.",
        tools=["nmap", "enum4linux", "cme"],
        options={"nmap": {"-p": "139,445", "-sV": None}},
        timeout=180,
        parallel=False,
        tags=["smb", "windows"],
    ),
]


# ── Profile registry ──────────────────────────────────────────────────────────

class ProfileRegistry:
    """In‑memory registry of :class:`ScanProfile` instances.

    Profiles can be loaded from files or added programmatically.
    """

    def __init__(self) -> None:
        """Initialise with built‑in profiles."""
        self._profiles: Dict[str, ScanProfile] = {}
        for profile in BUILTIN_PROFILES:
            self.add(profile)

    def add(self, profile: ScanProfile) -> None:
        """Add or replace a profile.

        Args:
            profile: :class:`ScanProfile` to register.
        """
        self._profiles[profile.name] = profile
        log.debug("Registered scan profile: %s", profile.name)

    def get(self, name: str) -> ScanProfile:
        """Retrieve a profile by name.

        Args:
            name: Profile name.

        Returns:
            The requested :class:`ScanProfile`.

        Raises:
            ScanProfileError: If the profile does not exist.
        """
        profile = self._profiles.get(name)
        if profile is None:
            available = ", ".join(sorted(self._profiles.keys()))
            raise ScanProfileError(
                f"Unknown scan profile: '{name}'",
                f"Available: {available}",
            )
        return profile

    def list_profiles(self) -> List[str]:
        """Return sorted list of profile names.

        Returns:
            Sorted list of profile name strings.
        """
        return sorted(self._profiles.keys())

    def load_from_file(self, path: str) -> None:
        """Load profiles from a YAML or JSON file.

        Each file may contain a single profile dict or a list of profile dicts.

        Args:
            path: Path to the profile definition file.

        Raises:
            ScanProfileError: If the file cannot be parsed.
        """
        p = Path(path)
        if not p.exists():
            raise ScanProfileError(f"Profile file not found: {path}")
        try:
            text = p.read_text(encoding="utf-8")
            if p.suffix in {".yaml", ".yml"} and _YAML_OK:
                raw = yaml.safe_load(text)
            else:
                raw = json.loads(text)
        except Exception as exc:
            raise ScanProfileError(f"Failed to parse profile file: {path}", str(exc)) from exc

        items = raw if isinstance(raw, list) else [raw]
        for item in items:
            profile = ScanProfile.from_dict(item)
            self.add(profile)
            log.info("Loaded scan profile from file: %s → %s", path, profile.name)


# ── Singleton ─────────────────────────────────────────────────────────────────

profile_registry = ProfileRegistry()
