"""ThinkingEngine — brainstorm, silent execution, report, verbal briefing."""
from __future__ import annotations

import random
from typing import Any, Callable, Dict, List, Optional

from core.logging.logger import get_logger

log = get_logger(__name__)

CONVERSATIONAL_THINK = [
    "Let me think about that for a moment...",
    "Hmm, give me a second...",
    "Okay, I'm working through this...",
]


class ThinkingEngine:
    """Brainstorm → silent execute → report file → verbal briefing."""

    def __init__(
        self,
        memory=None,
        speak_fn: Optional[Callable[[str], None]] = None,
        uncensored: bool = True,
    ) -> None:
        self._memory = memory
        self._speak = speak_fn or (lambda t: None)
        self._uncensored = uncensored
        self._learner = None
        self._agent = None
        self._context: Dict[str, Any] = {}
        self._init_subsystems()

    def _init_subsystems(self) -> None:
        try:
            from ml.conversation_learner import ConversationLearner
            self._learner = ConversationLearner()
        except Exception as e:
            log.warning("ConversationLearner unavailable: %s", e)

        try:
            from core.brain.uncensored_agent import UncensoredAgent
            self._agent = UncensoredAgent(
                speak_fn=self._speak,
                silent_fn=lambda t: log.debug(t),
                uncensored=self._uncensored,
            )
        except Exception as e:
            log.error("UncensoredAgent unavailable: %s", e)

    def set_context(self, context: Dict[str, Any]) -> None:
        self._context.update(context)

    def think_and_act(
        self,
        user_input: str,
        salutation: str = "Operator",
        silent_mode: bool = False,
    ) -> str:
        """Full pipeline: brainstorm → execute silently → report → brief user."""
        user_input = user_input.strip()
        if not user_input:
            return ""

        if self._memory:
            self._context["history"] = self._memory.recent_history(30)
            self._context["facts"] = self._memory.all_facts()

        # Conversational thinking (spoken to user like a person)
        if not silent_mode:
            self._speak(random.choice(CONVERSATIONAL_THINK))

        if not self._agent:
            return f"Understood, {salutation}. Processing your request."

        # Run full mission — errors handled silently inside agent
        report = self._agent.run_mission(
            user_input,
            context={**self._context, "salutation": salutation},
            salutation=salutation,
        )

        # Verbal briefing from report (this is when user hears everything)
        briefing = self._agent.verbal_briefing(report, salutation)
        return briefing

    def auto_complete(self, partial: str) -> List[str]:
        if self._learner:
            return self._learner.auto_complete(partial)
        return []

    def _train(self, user_input: str, response: str) -> None:
        if not self._learner or not self._memory:
            return
        try:
            self._learner.train_from_memory(
                self._memory.full_history(),
                self._memory.recent_tasks(100),
            )
        except Exception as e:
            log.debug("Training update failed: %s", e)
