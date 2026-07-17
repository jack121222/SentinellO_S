"""Multi-step command parser for SentinelOS.

Splits compound commands on natural-language connectors
(``then``, ``and then``, ``;``) and plans each part independently.
"""
from __future__ import annotations
import re
from typing import List
from core.ai.planner import AIPlanner, ExecutionPlan
from core.logging.logger import get_logger
log = get_logger(__name__)

_SPLIT_RE = re.compile(r"\s*(?:and\s+)?then\s+|\s*;\s*", re.I)

class CommandParser:
    """Parse natural-language commands into one or more execution plans."""

    def __init__(self, use_llm: bool = False, llm_api_key: str = "") -> None:
        """Initialise with an AIPlanner.

        Args:
            use_llm: Enable LLM fallback for ambiguous commands.
            llm_api_key: OpenAI API key.
        """
        self._planner = AIPlanner(use_llm=use_llm, llm_api_key=llm_api_key)

    def parse(self, text: str) -> List[ExecutionPlan]:
        """Parse *text* into a list of execution plans.

        Args:
            text: Raw user command (may contain multiple steps).

        Returns:
            List of :class:`ExecutionPlan` objects.
        """
        parts = [p.strip() for p in _SPLIT_RE.split(text) if p.strip()]
        if not parts:
            parts = [text.strip()]
        plans: List[ExecutionPlan] = []
        for part in parts:
            try:
                plans.append(self._planner.plan(part))
            except Exception as exc:
                log.warning("Could not plan part %r: %s", part, exc)
        log.info("Parsed %d plans from: %r", len(plans), text)
        return plans
