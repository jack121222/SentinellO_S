"""Text-to-Speech engine for SentinelOS.

Priority order: pyttsx3 → espeak (system) → print fallback.
All speech runs in a background daemon thread so the UI never blocks.
"""
from __future__ import annotations
import threading
import subprocess
import shutil
from typing import Optional
from core.logging.logger import get_logger
log = get_logger(__name__)


class TTSEngine:
    """Non-blocking TTS engine with automatic fallback."""

    def __init__(self) -> None:
        """Initialise TTS, trying pyttsx3 first."""
        self._engine = None
        self._lock = threading.Lock()
        self._speaking = False
        self._rate = 175
        self._volume = 1.0
        self._thread: Optional[threading.Thread] = None
        self._init_engine()

    def _init_engine(self) -> None:
        """Try to initialise pyttsx3."""
        try:
            import pyttsx3
            self._engine = pyttsx3.init()
            self._engine.setProperty("rate", self._rate)
            self._engine.setProperty("volume", self._volume)
            log.info("TTS: pyttsx3 initialised.")
        except Exception as e:
            log.warning("pyttsx3 unavailable: %s — using espeak/print fallback.", e)

    def speak(self, text: str) -> None:
        """Speak *text* in a background thread (non-blocking).

        Args:
            text: Text to synthesise and speak.
        """
        if not text:
            return
        t = threading.Thread(target=self._speak_sync, args=(text,), daemon=True)
        t.start()
        self._thread = t

    def _speak_sync(self, text: str) -> None:
        """Internal blocking speak — runs inside thread.

        Args:
            text: Text to speak.
        """
        self._speaking = True
        try:
            if self._engine:
                with self._lock:
                    self._engine.say(text)
                    self._engine.runAndWait()
            else:
                clean = text.replace('"', '').replace("'", "")
                if shutil.which("espeak"):
                    subprocess.run(
                        ["espeak", clean],
                        capture_output=True,
                        timeout=120,
                    )
                else:
                    print(f"\n🔊 SENTINEL: {text}")
        except Exception as e:
            log.warning("TTS speak failed: %s", e)
            print(f"\n🔊 SENTINEL: {text}")
        finally:
            self._speaking = False

    def stop(self) -> None:
        """Stop any ongoing speech."""
        try:
            if self._engine:
                self._engine.stop()
        except Exception:
            pass
        self._speaking = False

    def set_rate(self, rate: int) -> None:
        """Set speech rate (words per minute).

        Args:
            rate: Speech rate, typically 100-300.
        """
        self._rate = rate
        if self._engine:
            self._engine.setProperty("rate", rate)

    def set_volume(self, vol: float) -> None:
        """Set volume level.

        Args:
            vol: Volume 0.0–1.0.
        """
        self._volume = vol
        if self._engine:
            self._engine.setProperty("volume", vol)

    @property
    def is_speaking(self) -> bool:
        """Return True if currently speaking."""
        return self._speaking
