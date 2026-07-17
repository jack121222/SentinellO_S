"""SentinelBrain — central AI brain: camera greet, voice, silent agent, reports."""
from __future__ import annotations

import json
import random
import threading
import time
from typing import Any, Callable, Dict, List, Optional

from core.logging.logger import get_logger

log = get_logger(__name__)

PERSONAL_ACKS = [
    "Sure, {sal}. I'm listening.",
    "Got it, {sal}.",
    "Alright {sal}, let me handle that.",
    "Of course, {sal}.",
]

CONVERSATIONAL_READY = [
    "I'm right here with you, {sal}. Just say what you need.",
    "Talk to me anytime, {sal}. I'll take care of everything.",
    "I'm listening, {sal}. What would you like me to do?",
]

VOICE_WAKE_PREFIXES = ("sentinel", "assistant", "os assistant")


class SentinelBrain:
    """Camera greet → talk like a person → brainstorm → silent fix → report → brief."""

    def __init__(self, defer_camera: bool = False) -> None:
        self._profile = None
        self._memory = None
        self._tts = None
        self._stt = None
        self._thinker = None
        self._learner = None
        self._profiler = None
        self._running = False
        self._voice_loop = False
        self._camera_done = False
        self._defer_camera = defer_camera
        self._context: Dict[str, Any] = {}
        self._on_response: Optional[Callable[[str, str], None]] = None
        self._boot()

    def _boot(self) -> None:
        log.info("SentinelBrain booting...")

        try:
            from core.memory.memory_store import MemoryStore
            self._memory = MemoryStore()
        except Exception as e:
            log.error("Memory init failed: %s", e)

        try:
            from core.voice.tts_engine import TTSEngine
            self._tts = TTSEngine()
        except Exception as e:
            log.warning("TTS init failed: %s", e)

        try:
            from core.voice.stt_engine import STTEngine
            self._stt = STTEngine()
        except Exception as e:
            log.warning("STT init failed: %s", e)

        try:
            from core.brain.user_profiler import UserProfiler
            self._profiler = UserProfiler()
            self._profile = self._profiler.profile
            if not self._defer_camera and self._profile.gender == "unknown":
                self.run_camera_scan_and_greet()
        except Exception as e:
            log.warning("User profiler failed: %s", e)
            from types import SimpleNamespace
            self._profile = SimpleNamespace(
                gender="unknown", name="", salutation=lambda: "Operator",
                greeting_message=lambda: (
                    "Hello Operator. How are you doing today? "
                    "How can I assist you today?"
                ),
                greeting_done=False,
            )

        try:
            from core.brain.thinking_engine import ThinkingEngine
            self._thinker = ThinkingEngine(
                memory=self._memory,
                speak_fn=self._speak_raw,
                uncensored=True,
            )
            self._thinker.set_context({"profile": self._profile})
        except Exception as e:
            log.error("ThinkingEngine init failed: %s", e)

        try:
            from ml.conversation_learner import ConversationLearner
            self._learner = ConversationLearner()
            if self._memory:
                self._learner.train_from_memory(
                    self._memory.full_history(),
                    self._memory.recent_tasks(200),
                )
        except Exception as e:
            log.warning("ML learner init failed: %s", e)

        if self._memory:
            sessions = self._memory.increment_sessions()
            log.info("Session #%d started.", sessions)

        log.info("SentinelBrain boot complete.")

    # ── Camera scan after owl splash ──────────────────────────────────────────

    def run_camera_scan_and_greet(self, skip_camera: bool = False) -> None:
        """Scan operator profile and greet — called after owl splash or camera preview."""
        if self._camera_done:
            return

        from core.brain.camera_scanner import camera_available

        if not skip_camera:
            if camera_available():
                self._speak_raw("Opening camera. Scanning you now, please look at the screen.")
            else:
                log.info("No webcam — using saved profile for greeting.")

        try:
            if self._profiler:
                if not skip_camera and camera_available():
                    gender = self._profiler.detect_gender_from_camera()
                    if gender != "unknown":
                        self._profile.gender = gender
                        self._profiler.save_profile()
                elif self._profile.gender == "unknown" and self._stt and self._stt._available:
                    self._profiler.ask_for_name(
                        tts_fn=self._speak_raw,
                        stt_fn=self._listen_raw,
                    )
                    self._profile = self._profiler.profile
        except Exception as e:
            log.warning("Operator profile scan failed: %s", e)

        self._camera_done = True
        self.greet(first_time=True)
        sal = self._get_salutation()
        self._speak_raw(random.choice(CONVERSATIONAL_READY).format(sal=sal))
        self._brief_task_journal(sal)

    def _brief_task_journal(self, sal: str) -> None:
        """Tell the operator what's in the task journal on startup."""
        try:
            from core.brain.task_journal import get_task_journal
            briefing = get_task_journal().generate_briefing(sal)
            if briefing:
                self._speak_raw(briefing)
        except Exception as e:
            log.debug("Task journal briefing skipped: %s", e)

    def _speak_raw(self, text: str) -> None:
        if not text:
            return
        print(f"\n🤖 SENTINEL: {text}\n")
        if self._tts:
            self._tts.speak(text)
        if self._memory:
            self._memory.add_turn("sentinel", text)

    def _listen_raw(self) -> str:
        if self._stt and self._stt._available:
            text = self._stt.listen()
        else:
            try:
                text = input("You: ").strip()
            except (KeyboardInterrupt, EOFError):
                text = "exit"
        if text and self._memory:
            self._memory.add_turn("user", text)
        return text

    def greet(self, first_time: bool = False) -> None:
        if hasattr(self._profile, 'greeting_done') and self._profile.greeting_done and not first_time:
            sal = self._get_salutation()
            msg = f"Welcome back, {sal}. Good to see you again. How can I help today?"
        else:
            msg = (
                self._profile.greeting_message()
                if hasattr(self._profile, 'greeting_message')
                else f"Hello {self._get_salutation()}. How are you doing today? How can I assist you today?"
            )
        self._speak_raw(msg)
        if hasattr(self._profile, 'greeting_done'):
            self._profile.greeting_done = True
            self._save_greeting_done()

    def _save_greeting_done(self) -> None:
        try:
            from core.brain.user_profiler import PROFILE_PATH
            if PROFILE_PATH.exists():
                data = json.loads(PROFILE_PATH.read_text())
                data["greeting_done"] = True
                PROFILE_PATH.write_text(json.dumps(data, indent=2))
        except Exception:
            pass

    def _get_salutation(self) -> str:
        if hasattr(self._profile, 'salutation') and callable(self._profile.salutation):
            return self._profile.salutation()
        g = getattr(self._profile, 'gender', 'unknown')
        if g == 'male':
            return 'Sir'
        if g == 'female':
            return "Ma'am"
        return 'Operator'

    @property
    def salutation(self) -> str:
        return self._get_salutation()

    @property
    def gender(self) -> str:
        return getattr(self._profile, 'gender', 'unknown')

    def run(self) -> None:
        self._running = True
        if not self._camera_done:
            self.run_camera_scan_and_greet()
        sal = self._get_salutation()
        while self._running:
            try:
                user_input = self._listen_raw()
                if not user_input:
                    continue
                if user_input.lower().strip() in ("exit", "quit", "goodbye", "bye", "shutdown"):
                    self._speak_raw(f"Goodbye, {sal}. It was good talking with you.")
                    break
                self._process(user_input)
            except KeyboardInterrupt:
                self._speak_raw(f"Goodbye, {sal}.")
                break
            except Exception as e:
                log.error("Brain loop error: %s", e)
        self._running = False

    def start_voice_loop(self, on_response: Optional[Callable[[str, str], None]] = None) -> None:
        if self._voice_loop:
            return
        self._voice_loop = True
        self._on_response = on_response

        def _loop():
            try:
                while self._voice_loop:
                    try:
                        if not self._stt or not self._stt._available:
                            time.sleep(2)
                            continue
                        text = self._stt.listen(timeout=12)
                        if not text:
                            continue
                        normalized = text.lower().strip()
                        if normalized in ("exit", "quit", "goodbye", "stop listening"):
                            self._voice_loop = False
                            self._speak_raw(f"Voice mode off. I'm still here if you need me, {self._get_salutation()}.")
                            break

                        command = text.strip()
                        for prefix in VOICE_WAKE_PREFIXES:
                            if normalized == prefix:
                                command = ""
                                break
                            if normalized.startswith(prefix + " "):
                                command = text.strip()[len(prefix):].strip(" ,:")
                                break
                        else:
                            log.info("Voice input ignored without wake phrase: %r", text)
                            continue

                        if not command:
                            self._speak_raw(f"I'm listening, {self._get_salutation()}. Say Sentinel followed by your command.")
                            continue

                        if self._memory:
                            self._memory.add_turn("user", command)
                        resp = self._process(command, conversational=True)
                        if self._on_response:
                            self._on_response(command, resp)
                    except Exception as e:
                        log.debug("Voice loop error: %s", e)
                        time.sleep(1)
            finally:
                self._voice_loop = False

        self._running = True
        threading.Thread(target=_loop, daemon=True, name="sentinel-voice").start()

    def stop_voice_loop(self) -> None:
        self._voice_loop = False

    @property
    def voice_loop_active(self) -> bool:
        return self._voice_loop

    def _process(self, user_input: str, conversational: bool = True) -> str:
        """Brainstorm → silent execute → report → verbal briefing."""
        sal = self._get_salutation()

        if conversational:
            self._speak_raw(random.choice(PERSONAL_ACKS).format(sal=sal))

        try:
            from core.brain.user_profiler import UserProfiler
            UserProfiler().infer_from_message(user_input)
        except Exception:
            pass

        if self._thinker:
            self._thinker.set_context({"profile": self._profile, **self._context})
            briefing = self._thinker.think_and_act(user_input, salutation=sal)
        else:
            briefing = f"Done, {sal}. I handled: {user_input}."

        # Speak full briefing (includes errors + solutions at the end)
        self._speak_raw(briefing)

        if self._memory:
            self._memory.log_task(user_input, briefing[:500])

        try:
            from core.brain.task_journal import get_task_journal
            get_task_journal().log(
                command=user_input,
                success="error" not in briefing.lower()[:200],
                output=briefing[:500],
                source="ai_agent",
            )
        except Exception:
            pass

        return briefing

    def chat(self, user_input: str) -> str:
        return self._process(user_input, conversational=True)

    def speak(self, text: str) -> None:
        self._speak_raw(text)

    def auto_complete(self, partial: str) -> List[str]:
        if self._thinker:
            return self._thinker.auto_complete(partial)
        if self._learner:
            return self._learner.auto_complete(partial)
        return []

    def remember(self, key: str, value: Any) -> None:
        if self._memory:
            self._memory.remember_fact(key, value)

    def recall(self, key: str) -> Any:
        if self._memory:
            return self._memory.recall_fact(key)
        return None

    def conversation_history(self, n: int = 20) -> List[Dict[str, str]]:
        if self._memory:
            return self._memory.recent_history(n)
        return []


_brain_instance: Optional[SentinelBrain] = None
_brain_lock = threading.Lock()


def get_brain(defer_camera: bool = True) -> SentinelBrain:
    """Return global brain. defer_camera=True waits for owl splash to finish."""
    global _brain_instance
    if _brain_instance is None:
        with _brain_lock:
            if _brain_instance is None:
                _brain_instance = SentinelBrain(defer_camera=defer_camera)
    return _brain_instance
