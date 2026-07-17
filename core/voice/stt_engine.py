"""Speech-to-Text engine for SentinelOS.

Uses SpeechRecognition library with Google Web Speech API.
Falls back to console input if no microphone or library available.
"""
from __future__ import annotations
import contextlib
import os
import sys
from typing import Optional
from core.logging.logger import get_logger
log = get_logger(__name__)


@contextlib.contextmanager
def _suppress_native_stderr():
    """Silence ALSA/JACK probing noise emitted by native audio libraries."""
    saved_fd = os.dup(2)
    try:
        with open(os.devnull, "w", encoding="utf-8") as devnull:
            os.dup2(devnull.fileno(), 2)
        yield
    finally:
        os.dup2(saved_fd, 2)
        os.close(saved_fd)


class STTEngine:
    """Listen for operator voice input and convert to text."""

    def __init__(self) -> None:
        """Initialise the STT recogniser."""
        self._recogniser = None
        self._mic = None
        self._available = False
        self._init()

    def _init(self) -> None:
        """Try to initialise speech_recognition."""
        try:
            import speech_recognition as sr
            self._recogniser = sr.Recognizer()
            self._recogniser.energy_threshold = 300
            self._recogniser.dynamic_energy_threshold = True
            self._recogniser.operation_timeout = 10
            self._recogniser.pause_threshold = 0.7
            # Determine microphone index from env var (optional)
            mic_index: int | None = None
            env_index = os.getenv("SENTINEL_MIC_INDEX")
            if env_index and env_index.isdigit():
                mic_index = int(env_index)
                log.info("STT: Using microphone index from SENTINEL_MIC_INDEX: %d", mic_index)

            # List available microphones
            mic_names = []
            try:
                mic_names = sr.Microphone.list_microphone_names()
            except Exception:
                pass

            def try_open(index: int) -> bool:
                try:
                    with _suppress_native_stderr():
                        self._mic = sr.Microphone(device_index=index)
                    with self._mic as source:
                        self._recogniser.adjust_for_ambient_noise(source, duration=0.5)
                    return True
                except Exception as exc:
                    name = mic_names[index] if index < len(mic_names) else "unknown"
                    log.debug("STT: microphone %s (index %d) failed: %s", name, index, exc)
                    return False

            # Determine which microphone to use, with graceful fallback if none are available
            selected_name = None
            if mic_index is not None:
                if try_open(mic_index):
                    selected_name = mic_names[mic_index] if mic_index < len(mic_names) else "unknown"
                    log.info("STT: Selected microphone %s (index %d) via SENTINEL_MIC_INDEX", selected_name, mic_index)
                else:
                    log.warning("STT: Specified microphone index %d could not be opened; voice disabled", mic_index)
            else:
                for i in range(len(mic_names)):
                    if try_open(i):
                        mic_index = i
                        selected_name = mic_names[i]
                        log.info("STT: Selected microphone %s (index %d)", selected_name, i)
                        break
                if selected_name is None:
                    log.warning("STT: No functional microphone found; voice disabled")
            # Mark availability based on whether a microphone was successfully selected
            self._available = selected_name is not None
            if self._available:
                log.info("STT: SpeechRecognition initialised with microphone %s (index %d)", selected_name, mic_index)
        except Exception as e:
            log.warning("STT unavailable: %s — using text input fallback.", e)

    @classmethod
    def is_available(cls) -> bool:
        """Return True if the STT engine can capture audio.

        Returns:
            True if speech_recognition and a microphone are available.
        """
        try:
            import speech_recognition as sr
            with _suppress_native_stderr():
                sr.Microphone()
            return True
        except Exception:
            return False

    def listen(self, timeout: int = 8) -> str:
        """Listen for speech and return transcribed text.

        Args:
            timeout: Max seconds to wait for speech to start.

        Returns:
            Transcribed string, or empty string on failure.
        """
        if not self._available or not self._recogniser or not self._mic:
            return self._fallback_input()
        try:
            import speech_recognition as sr
            print("🎙️  Listening...", end="", flush=True)
            with _suppress_native_stderr():
                with self._mic as source:
                    audio = self._recogniser.listen(source, timeout=timeout, phrase_time_limit=12)
            print(" ✓")
            try:
                text = self._recogniser.recognize_google(audio)
                log.info("STT recognised: %r", text)
                return text.strip()
            except (sr.RequestError, sr.UnknownValueError) as exc:
                log.debug("STT recognition failed: %s", exc)
                print(" ✗")
                return self._fallback_input()
        except Exception as e:
            log.debug("STT listen failed: %s", e)
            print(" ✗")
            return self._fallback_input()

    def _fallback_input(self) -> str:
        """Read text from stdin as fallback.

        Returns:
            User-typed input string.
        """
        try:
            return input("You: ").strip()
        except (KeyboardInterrupt, EOFError):
            return "exit"
