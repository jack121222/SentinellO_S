"""SentinelBrain — the central AI coordinator for SentinelOS.

SENTINEL (Secure Exploitation Network and Threat Intelligence Network
Engine Labs) ties together the planner, recon manager, ML engine, and
voice system into a conversational penetration testing assistant.
"""
from __future__ import annotations
import time
from typing import Any, Dict, List, Optional
from core.ai.planner import AIPlanner
from core.ai.command_parser import CommandParser
from core.recon.manager import ReconManager
from core.logging.logger import get_logger
log = get_logger(__name__)

PERSONA = (
    "You are SENTINEL — Secure Exploitation Network and Threat Intelligence "
    "Network Engine Labs. You are an elite AI penetration testing assistant. "
    "You speak with confidence, precision, and authority. You call the user "
    "'Operator'. You are not a chatbot — you are a weapon."
)

class SentinelBrain:
    """Master AI coordinator — combines planning, recon, ML and voice."""

    def __init__(self, use_llm: bool = False, llm_api_key: str = "") -> None:
        """Initialise SentinelBrain.

        Args:
            use_llm: Enable LLM fallback for command parsing.
            llm_api_key: OpenAI API key.
        """
        self._planner = AIPlanner(use_llm=use_llm, llm_api_key=llm_api_key)
        self._parser = CommandParser(use_llm=use_llm, llm_api_key=llm_api_key)
        self._recon = ReconManager()
        self._history: List[Dict[str, str]] = []
        self._tts: Optional[Any] = None
        self._init_tts()
        log.info("SentinelBrain online.")
        self.speak("SENTINEL online. All systems nominal. Awaiting your orders, Operator.")

    def _init_tts(self) -> None:
        """Attempt to load the TTS engine (non-fatal)."""
        try:
            from core.voice.tts_engine import TTSEngine
            self._tts = TTSEngine()
        except Exception as e:
            log.debug("TTS not available: %s", e)

    def speak(self, text: str) -> None:
        """Speak *text* via TTS if available.

        Args:
            text: Text to synthesise.
        """
        if self._tts:
            try:
                self._tts.speak(text)
            except Exception:
                pass

    def process_command(self, text: str) -> Dict[str, Any]:
        """Parse, plan and execute a user command.

        Args:
            text: Raw natural-language command.

        Returns:
            Dict with ``plan``, ``recon_results``, ``ml_analysis``, ``response``.
        """
        self._history.append({"role": "user", "content": text})
        plans = self._parser.parse(text)
        all_results: List[Dict[str, Any]] = []
        response_parts: List[str] = []

        for plan in plans:
            log.info("Executing plan: %s → %s", plan.intent, plan.target)
            try:
                recon = self._recon.run(plan.target, plan.profile)
                all_results.append({"plan": plan.to_dict(), "recon": recon})
                response_parts.append(self._narrate(plan, recon))
            except Exception as exc:
                log.error("Plan execution failed: %s", exc)
                response_parts.append(f"⚠ Execution error: {exc}")

        # ML analysis
        ml_result: Dict[str, Any] = {}
        try:
            from ml.ml_engine import MLEngine
            engine = MLEngine()
            for r in all_results:
                ml_result = engine.analyze(r.get("recon", {}))
        except Exception:
            pass

        response = "\n\n".join(response_parts)
        self._history.append({"role": "sentinel", "content": response})
        self.speak(response[:300])  # speak first 300 chars
        return {"plans": [p["plan"] for p in all_results], "recon_results": all_results,
                "ml_analysis": ml_result, "response": response}

    def chat(self, user_message: str) -> str:
        """Conversational interface — returns a text response.

        Args:
            user_message: Any question or command from the operator.

        Returns:
            SENTINEL's response as a string.
        """
        greetings = ("hello", "hi", "hey", "status", "who are you")
        msg = user_message.lower().strip()
        if any(msg.startswith(g) for g in greetings):
            resp = ("SENTINEL online. I am your AI penetration testing assistant. "
                    "Give me a target and I will begin reconnaissance immediately.")
            self._history.append({"role": "user", "content": user_message})
            self._history.append({"role": "sentinel", "content": resp})
            self.speak(resp)
            return resp
        try:
            result = self.process_command(user_message)
            return result["response"]
        except Exception as exc:
            err = f"SENTINEL encountered an error: {exc}"
            self.speak(err)
            return err

    def _narrate(self, plan: Any, recon: Dict[str, Any]) -> str:
        """Generate a human-readable narrative of a recon result.

        Args:
            plan: The executed ExecutionPlan.
            recon: Raw recon results dict.

        Returns:
            Narrative string.
        """
        duration = recon.get("duration_s", 0)
        errors = recon.get("errors", [])
        results = recon.get("tool_results", {})
        hosts_total = 0
        for tool_data in results.values():
            if isinstance(tool_data, dict):
                hosts_total += tool_data.get("total", 0)
        line = (
            f"[SENTINEL] Target: {plan.target} | Intent: {plan.intent} | "
            f"Profile: {plan.profile} | Duration: {duration:.1f}s | "
            f"Results: {hosts_total} | Errors: {len(errors)}"
        )
        return line

    @property
    def history(self) -> List[Dict[str, str]]:
        """Return conversation history.

        Returns:
            List of {role, content} dicts.
        """
        return list(self._history)
