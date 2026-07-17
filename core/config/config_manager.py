"""SentinelOS configuration manager.

Loads configuration from YAML or JSON files, supports environment-variable
overrides and optional hot-reloading via a background watchdog thread.

Usage::

    from core.config.config_manager import config
    api_key = config.get("openai.api_key")
    config.set("scan.timeout", 300)
"""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from typing import Any, Dict, Optional

try:
    import yaml
    _YAML_AVAILABLE = True
except ImportError:
    _YAML_AVAILABLE = False

from core.errors import ConfigFileNotFoundError, ConfigValidationError


# ── Default configuration ──────────────────────────────────────────────────────

DEFAULTS: Dict[str, Any] = {
    "app": {
        "name": "SentinelOS",
        "version": "1.0.0",
        "debug": False,
    },
    "logging": {
        "level": "INFO",
        "format": "both",            # "json" | "text" | "both"
        "dir": "logs",
    },
    "scan": {
        "timeout": 120,
        "parallel_workers": 4,
        "default_profile": "quick",
    },
    "ai": {
        "provider": "openai",
        "model": "gpt-4o-mini",
        "api_key": "",               # override via OPENAI_API_KEY env var
        "max_tokens": 2048,
    },
    "voice": {
        "enabled": True,
        "tts_engine": "pyttsx3",
        "language": "en-US",
        "rate": 180,
        "volume": 1.0,
    },
    "security": {
        "harden_on_start": False,
        "require_root_for_raw": True,
        "simple_login": True,
    },
    "agents": {
        "self_cleaner_interval_hours": 6,
        "self_updater_interval_hours": 24,
        "auto_install_packages": False,
    },
}


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """Recursively merge *override* into *base*, returning a new dict.

    Args:
        base: Base dictionary.
        override: Values to apply on top of base.

    Returns:
        Merged dictionary.
    """
    result = dict(base)
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def _apply_env_overrides(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Apply environment‑variable overrides using ``SENTINEL_`` prefix.

    Nested keys use double‑underscore separators, e.g.
    ``SENTINEL_AI__API_KEY`` maps to ``cfg["ai"]["api_key"]``.

    Also handles ``OPENAI_API_KEY`` directly.

    Args:
        cfg: Configuration dict to update.

    Returns:
        Updated configuration dict.
    """
    # Special case for OpenAI key
    if key := os.environ.get("OPENAI_API_KEY"):
        cfg.setdefault("ai", {})["api_key"] = key

    prefix = "SENTINEL_"
    for env_key, env_val in os.environ.items():
        if not env_key.startswith(prefix):
            continue
        parts = env_key[len(prefix):].lower().split("__")
        node = cfg
        for part in parts[:-1]:
            node = node.setdefault(part, {})
        node[parts[-1]] = env_val
    return cfg


class ConfigManager:
    """Central configuration manager for SentinelOS.

    Loads YAML/JSON config files, merges with defaults, applies env overrides,
    and (optionally) hot‑reloads when the file changes.
    """

    def __init__(self, config_path: Optional[str] = None, hot_reload: bool = True) -> None:
        """Initialise the ConfigManager.

        Args:
            config_path: Path to a YAML or JSON configuration file. Defaults to
                ``config/sentinel.yaml`` relative to the working directory.
            hot_reload: If ``True``, start a background thread that watches
                the config file for changes and reloads automatically.
        """
        self._path = Path(config_path or "config/sentinel.yaml")
        self._lock = threading.RLock()
        self._data: Dict[str, Any] = {}
        self._last_mtime: float = 0.0
        self._hot_reload = hot_reload
        self._watcher_thread: Optional[threading.Thread] = None

        self._load()

        if hot_reload:
            self._start_watcher()

    # ── Loading ────────────────────────────────────────────────────────────────

    def _load(self) -> None:
        """Load configuration from file and apply env overrides."""
        raw: Dict[str, Any] = {}

        if self._path.exists():
            try:
                text = self._path.read_text(encoding="utf-8")
                if self._path.suffix in {".yaml", ".yml"} and _YAML_AVAILABLE:
                    raw = yaml.safe_load(text) or {}
                elif self._path.suffix == ".json":
                    raw = json.loads(text)
                self._last_mtime = self._path.stat().st_mtime
            except Exception as exc:
                raise ConfigValidationError(
                    f"Failed to parse config file: {self._path}", str(exc)
                ) from exc

        merged = _deep_merge(DEFAULTS, raw)
        merged = _apply_env_overrides(merged)

        with self._lock:
            self._data = merged

    def reload(self) -> None:
        """Force a reload of the configuration file."""
        self._load()

    # ── Hot‑reload watcher ─────────────────────────────────────────────────────

    def _start_watcher(self) -> None:
        """Start a daemon thread that watches the config file for changes."""
        self._watcher_thread = threading.Thread(
            target=self._watch_loop, daemon=True, name="config-watcher"
        )
        self._watcher_thread.start()

    def _watch_loop(self) -> None:
        """Periodically poll the config file for modification."""
        while True:
            time.sleep(5)
            if self._path.exists():
                mtime = self._path.stat().st_mtime
                if mtime != self._last_mtime:
                    try:
                        self._load()
                    except Exception:
                        pass  # Keep running with old config on parse error

    # ── Accessors ──────────────────────────────────────────────────────────────

    def get(self, key: str, default: Any = None) -> Any:
        """Get a configuration value using dot‑notation keys.

        Args:
            key: Dot‑separated key path, e.g. ``"ai.api_key"``.
            default: Value returned when the key is absent.

        Returns:
            The configuration value or *default*.
        """
        with self._lock:
            parts = key.split(".")
            node: Any = self._data
            for part in parts:
                if isinstance(node, dict):
                    node = node.get(part)
                else:
                    return default
                if node is None:
                    return default
            return node

    def set(self, key: str, value: Any) -> None:
        """Override a configuration value at runtime (not persisted to disk).

        Args:
            key: Dot‑separated key path.
            value: New value.
        """
        with self._lock:
            parts = key.split(".")
            node = self._data
            for part in parts[:-1]:
                node = node.setdefault(part, {})
            node[parts[-1]] = value

    def all(self) -> Dict[str, Any]:
        """Return a shallow copy of the full configuration dict.

        Returns:
            A copy of the current configuration.
        """
        with self._lock:
            return dict(self._data)

    def save(self, path: Optional[str] = None) -> None:
        """Persist current configuration to disk as YAML.

        Args:
            path: Target file path. Defaults to the original config path.
        """
        target = Path(path or self._path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            data = self._data
        if _YAML_AVAILABLE:
            target.write_text(yaml.dump(data, default_flow_style=False), encoding="utf-8")
        else:
            target.write_text(json.dumps(data, indent=2), encoding="utf-8")


# ── Singleton ──────────────────────────────────────────────────────────────────

config = ConfigManager()
