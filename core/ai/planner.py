"""SentinelOS AI Planner – converts natural language commands into execution plans.

The planner uses a rule‑based intent matcher as the primary engine (works fully
offline) and optionally upgrades to an LLM (OpenAI / compatible) for ambiguous
or complex commands.

Usage::

    from core.ai.planner import AIPlanner
    planner = AIPlanner()
    plan = planner.plan("scan my network 192.168.1.0/24")
    # plan = {"intent": "network_scan", "target": "192.168.1.0/24", "profile": "quick", ...}
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from core.errors import IntentParseError
from core.logging.logger import get_logger
from core.scans.profile import profile_registry

log = get_logger(__name__)

# ── Regex intent patterns ─────────────────────────────────────────────────────

_IP_RE = r"(\d{1,3}(?:\.\d{1,3}){3}(?:/\d{1,2})?)"
_HOST_RE = r"([a-zA-Z0-9_\-\.]+\.[a-zA-Z]{2,})"
_URL_RE = r"(https?://[^\s]+)"

_INTENT_PATTERNS: List[Dict[str, Any]] = [
    # Network / port scans
    {"intent": "network_scan",      "profile": "quick",      "patterns": [
        r"scan\s+(?:my\s+)?network",
        r"quick\s+scan",
        r"discover\s+hosts",
        r"host\s+discovery",
    ]},
    {"intent": "full_scan",         "profile": "full",       "patterns": [
        r"full\s+scan",
        r"complete\s+scan",
        r"comprehensive\s+scan",
        r"deep\s+scan",
        r"thorough\s+scan",
    ]},
    {"intent": "stealth_scan",      "profile": "stealth",    "patterns": [
        r"stealth\s+scan",
        r"quiet\s+scan",
        r"low[\s\-]noise",
        r"evade\s+detection",
    ]},
    # Web
    {"intent": "web_scan",          "profile": "web",        "patterns": [
        r"web\s+vuln",
        r"find\s+web\s+vuln",
        r"scan\s+web(?:\s+app)?",
        r"web\s+application\s+scan",
        r"http\s+scan",
        r"website\s+scan",
    ]},
    # SMB / Windows
    {"intent": "smb_enum",          "profile": "smb",        "patterns": [
        r"enumerate\s+smb",
        r"smb\s+enum",
        r"check\s+smb",
        r"windows\s+enum",
        r"samba\s+scan",
    ]},
    # SQL injection
    {"intent": "sqli_scan",         "profile": "web",        "patterns": [
        r"sql\s+injection",
        r"check\s+sql",
        r"sqli",
        r"sql\s+vuln",
    ]},
    # Credentials
    {"intent": "credential_attack", "profile": "credential", "patterns": [
        r"brute\s*force",
        r"crack\s+password",
        r"password\s+attack",
        r"credential",
        r"hydra",
        r"john",
    ]},
    # OSINT / Recon
    {"intent": "osint_recon",       "profile": "recon",      "patterns": [
        r"osint",
        r"passive\s+recon",
        r"subdomain\s+enum",
        r"find\s+subdomain",
        r"email\s+harvest",
        r"theHarvester",
        r"amass",
    ]},
]


def _extract_target(text: str) -> Optional[str]:
    """Extract the first IP address, CIDR range, URL or hostname from *text*.

    Args:
        text: Free‑form user input.

    Returns:
        Extracted target string or ``None``.
    """
    # Prefer explicit CIDR / IP
    m = re.search(_IP_RE, text)
    if m:
        return m.group(1)
    # Then URL
    m = re.search(_URL_RE, text)
    if m:
        return m.group(1)
    # Then bare hostname
    m = re.search(_HOST_RE, text)
    if m:
        return m.group(1)
    return None


# ── Plan dataclass ────────────────────────────────────────────────────────────

@dataclass
class ExecutionPlan:
    """Structured execution plan produced by the AI Planner.

    Attributes:
        intent: Detected intent name (e.g. ``"network_scan"``).
        target: Extracted target string.
        profile: Matching scan profile name.
        tools: Tools recommended by the profile.
        options: Per‑tool option overrides.
        confidence: Planner confidence score 0‑1.
        raw_input: Original user input.
        explanation: Human‑readable explanation of the plan.
    """

    intent: str
    target: str
    profile: str
    tools: List[str] = field(default_factory=list)
    options: Dict[str, Any] = field(default_factory=dict)
    confidence: float = 1.0
    raw_input: str = ""
    explanation: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Serialise the plan to a plain dictionary."""
        return {
            "intent": self.intent,
            "target": self.target,
            "profile": self.profile,
            "tools": self.tools,
            "options": self.options,
            "confidence": self.confidence,
            "raw_input": self.raw_input,
            "explanation": self.explanation,
        }


# ── Planner ───────────────────────────────────────────────────────────────────

class AIPlanner:
    """Convert natural language security commands into :class:`ExecutionPlan`.

    The planner operates in two modes:

    1. **Rule‑based** (default): Uses regex patterns to detect intent.
       Fast, offline, deterministic.
    2. **LLM‑augmented**: Falls back to an OpenAI‑compatible API when the
       rule engine cannot determine the intent with sufficient confidence.
    """

    def __init__(self, use_llm: bool = False, llm_api_key: str = "") -> None:
        """Create an AIPlanner instance.

        Args:
            use_llm: Enable LLM fallback for ambiguous commands.
            llm_api_key: OpenAI API key. Reads from ``OPENAI_API_KEY`` env var
                if empty.
        """
        self._use_llm = use_llm
        self._llm_api_key = llm_api_key
        log.info("AIPlanner initialised. LLM fallback: %s", use_llm)

    def plan(self, user_input: str) -> ExecutionPlan:
        """Parse *user_input* and return an :class:`ExecutionPlan`.

        Args:
            user_input: Raw natural‑language command from the user.

        Returns:
            A populated :class:`ExecutionPlan`.

        Raises:
            IntentParseError: If intent cannot be determined.
        """
        text = user_input.lower().strip()
        log.debug("Planning from input: %r", text)

        target = _extract_target(user_input)
        if target and re.search(r"\b(scan|probe|discover|recon)\b", text):
            return self._make_plan(
                intent="network_scan",
                profile_name="quick",
                target=target,
                raw=user_input,
                confidence=0.88,
            )

        # Try rule‑based match
        plan = self._rule_based(text, user_input)
        if plan:
            return plan

        # LLM fallback
        if self._use_llm:
            return self._llm_plan(user_input)

        raise IntentParseError(
            f"Cannot determine intent from: '{user_input}'",
            "Try commands like: 'scan my network', 'find web vulnerabilities', 'enumerate smb'",
        )

    def _rule_based(self, text: str, raw: str) -> Optional[ExecutionPlan]:
        """Attempt intent detection using regex patterns.

        Args:
            text: Lowercased user input.
            raw: Original user input for the plan record.

        Returns:
            An :class:`ExecutionPlan` if a pattern matches, else ``None``.
        """
        for entry in _INTENT_PATTERNS:
            for pattern in entry["patterns"]:
                if re.search(pattern, text):
                    target = _extract_target(raw) or "127.0.0.1"
                    profile_name = entry["profile"]
                    try:
                        profile = profile_registry.get(profile_name)
                    except Exception:
                        profile_name = "quick"
                        profile = profile_registry.get("quick")

                    plan = ExecutionPlan(
                        intent=entry["intent"],
                        target=target,
                        profile=profile_name,
                        tools=list(profile.tools),
                        options=dict(profile.options),
                        confidence=0.9,
                        raw_input=raw,
                        explanation=(
                            f"Detected intent '{entry['intent']}' → "
                            f"using profile '{profile_name}' targeting '{target}'."
                        ),
                    )
                    log.info("Plan created: %s → %s @ %s", raw, plan.intent, plan.target)
                    return plan
        return None

    def _make_plan(
        self,
        intent: str,
        profile_name: str,
        target: str,
        raw: str,
        confidence: float = 0.9,
    ) -> ExecutionPlan:
        try:
            profile = profile_registry.get(profile_name)
        except Exception:
            profile_name = "quick"
            profile = profile_registry.get("quick")

        plan = ExecutionPlan(
            intent=intent,
            target=target,
            profile=profile_name,
            tools=list(profile.tools),
            options=dict(profile.options),
            confidence=confidence,
            raw_input=raw,
            explanation=(
                f"Detected intent '{intent}' → "
                f"using profile '{profile_name}' targeting '{target}'."
            ),
        )
        log.info("Plan created: %s → %s @ %s", raw, plan.intent, plan.target)
        return plan

    def _llm_plan(self, user_input: str) -> ExecutionPlan:
        """Use an LLM to interpret the command and produce a plan.

        This method sends a structured prompt to OpenAI and parses the JSON
        response into an :class:`ExecutionPlan`.

        Args:
            user_input: Raw user command.

        Returns:
            Parsed :class:`ExecutionPlan`.

        Raises:
            IntentParseError: If the LLM returns an unusable response.
        """
        import os
        try:
            import openai
        except ImportError:
            raise IntentParseError(
                "openai package is not installed.",
                "pip install openai",
            )

        api_key = self._llm_api_key or os.environ.get("OPENAI_API_KEY", "")
        if not api_key:
            raise IntentParseError("OPENAI_API_KEY is not set.")

        profiles = profile_registry.list_profiles()
        system_prompt = (
            "You are a penetration testing assistant. "
            "Parse the user's command and return a JSON object with fields: "
            "intent (string), target (string), profile (one of: "
            f"{profiles}), tools (list of strings), confidence (0-1). "
            "Only return valid JSON."
        )

        client = openai.OpenAI(api_key=api_key)
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_input},
            ],
            max_tokens=512,
            temperature=0.1,
        )
        content = response.choices[0].message.content.strip()

        try:
            data = json.loads(content)
        except json.JSONDecodeError as exc:
            raise IntentParseError("LLM returned invalid JSON.", content) from exc

        profile_name = data.get("profile", "quick")
        try:
            profile = profile_registry.get(profile_name)
        except Exception:
            profile = profile_registry.get("quick")
            profile_name = "quick"

        return ExecutionPlan(
            intent=data.get("intent", "unknown"),
            target=data.get("target", "127.0.0.1"),
            profile=profile_name,
            tools=data.get("tools", profile.tools),
            options=profile.options,
            confidence=float(data.get("confidence", 0.7)),
            raw_input=user_input,
            explanation=f"LLM plan: {data.get('intent')} → {data.get('target')}",
        )

    def explain(self, user_input: str) -> str:
        """Return a human‑readable explanation of what the planner will do.

        Args:
            user_input: Raw natural‑language command.

        Returns:
            Explanation string.
        """
        try:
            plan = self.plan(user_input)
            return plan.explanation
        except IntentParseError as exc:
            return str(exc)
