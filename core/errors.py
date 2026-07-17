"""SentinelOS error hierarchy.

All custom exceptions inherit from ``SentinelError`` so callers can catch
the base type or be specific about the kind of failure.
"""


class SentinelError(Exception):
    """Root exception for all SentinelOS errors."""

    def __init__(self, message: str, detail: str = "") -> None:
        """Create a SentinelError.

        Args:
            message: Short human‑readable description.
            detail: Additional context (stack info, raw output, etc.).
        """
        super().__init__(message)
        self.detail = detail

    def __str__(self) -> str:
        if self.detail:
            return f"{super().__str__()} | detail: {self.detail}"
        return super().__str__()


# ── Tool errors ──────────────────────────────────────────────────────────────

class ToolError(SentinelError):
    """Raised when a tool wrapper encounters an unrecoverable error."""


class ToolNotInstalledError(ToolError):
    """Raised when the required binary is not found on the system."""


class ToolExecutionError(ToolError):
    """Raised when the tool subprocess fails (non‑zero exit code)."""


class ToolParseError(ToolError):
    """Raised when tool output cannot be parsed into structured data."""


class ToolTimeoutError(ToolError):
    """Raised when a tool subprocess exceeds its allowed execution time."""


# ── Configuration errors ─────────────────────────────────────────────────────

class ConfigError(SentinelError):
    """Raised when configuration is invalid or missing."""


class ConfigFileNotFoundError(ConfigError):
    """Raised when the configuration file does not exist."""


class ConfigValidationError(ConfigError):
    """Raised when configuration values fail schema validation."""


# ── Recon errors ─────────────────────────────────────────────────────────────

class ReconError(SentinelError):
    """Raised when a reconnaissance module fails."""


class ScanProfileError(ReconError):
    """Raised when a scan profile is invalid or cannot be loaded."""


# ── Workflow errors ───────────────────────────────────────────────────────────

class WorkflowError(SentinelError):
    """Raised when the workflow engine encounters an error."""


class WorkflowStepError(WorkflowError):
    """Raised when a single workflow step fails."""


# ── AI / Planner errors ───────────────────────────────────────────────────────

class AIError(SentinelError):
    """Raised when the AI planner or command parser fails."""


class IntentParseError(AIError):
    """Raised when user input cannot be mapped to a known intent."""


# ── Plugin errors ─────────────────────────────────────────────────────────────

class PluginError(SentinelError):
    """Raised when a plugin fails to load or execute."""


class PluginNotFoundError(PluginError):
    """Raised when a requested plugin does not exist."""


# ── ML errors ─────────────────────────────────────────────────────────────────

class MLError(SentinelError):
    """Raised when a machine‑learning component encounters an error."""


class ModelNotLoadedError(MLError):
    """Raised when a model file is missing or corrupted."""


# ── Voice errors ──────────────────────────────────────────────────────────────

class VoiceError(SentinelError):
    """Raised when the TTS or STT engine encounters an error."""


# ── Agent errors ──────────────────────────────────────────────────────────────

class AgentError(SentinelError):
    """Raised when an autonomous agent fails during its operation."""


# ── Reporting errors ──────────────────────────────────────────────────────────

class ReportError(SentinelError):
    """Raised when report generation fails."""
