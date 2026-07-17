"""UserProfiler — detects and remembers the operator's identity and gender.

The profiler uses several signals in priority order:
1. Saved profile from a previous session (JSON file).
2. Voice pitch analysis (via SpeechRecognition + scipy if available).
3. Name-based gender heuristic (common name lists).
4. Direct question to the operator.

The profile is persisted to ``~/.sentinel/user_profile.json``.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Dict, Optional

from core.logging.logger import get_logger

log = get_logger(__name__)

PROFILE_PATH = Path.home() / ".sentinel" / "user_profile.json"

# Extensive name lists for heuristic gender detection
MALE_NAMES = {
    "ali", "ahmed", "muhammad", "usman", "omar", "hassan", "bilal", "fahad",
    "khalid", "tariq", "adnan", "imran", "zain", "hamza", "faisal", "saad",
    "james", "john", "robert", "michael", "william", "david", "richard",
    "joseph", "thomas", "charles", "chris", "mark", "kevin", "steve",
    "alex", "andrew", "daniel", "paul", "ryan", "jason", "eric", "adam",
    "carlos", "miguel", "antonio", "raj", "arjun", "vikram", "suresh",
    "chen", "wei", "zhang", "yang", "liang", "sir", "bro", "man", "dude",
}
FEMALE_NAMES = {
    "ayesha", "fatima", "zainab", "sana", "nadia", "amna", "hina", "saira",
    "mehwish", "anum", "maryam", "aisha", "sara", "maria", "noor",
    "emily", "emma", "olivia", "sophia", "ava", "isabella", "mia",
    "charlotte", "amelia", "harper", "jessica", "sarah", "ashley",
    "amanda", "melissa", "stephanie", "jennifer", "lisa", "angela",
    "priya", "anita", "kavya", "shruti", "deepa", "pooja", "neha",
    "liu", "mei", "ying", "xin", "ma'am", "mam", "miss", "ms", "mrs",
}


class UserProfile:
    """Holds all known data about the current operator."""

    def __init__(self) -> None:
        """Initialise with empty/default profile values."""
        self.gender: str = "unknown"          # 'male' | 'female' | 'unknown'
        self.name: str = ""
        self.greeting_done: bool = False
        self.session_count: int = 0
        self.preferences: Dict[str, Any] = {}
        self.history_summary: str = ""

    def salutation(self) -> str:
        """Return the appropriate salutation for this operator.

        Returns:
            ``'Sir'``, ``'Ma'am'``, or ``'Operator'``.
        """
        if self.gender == "male":
            return "Sir"
        if self.gender == "female":
            return "Ma'am"
        return "Operator"

    def greeting_message(self) -> str:
        """Compose the personalised opening greeting.

        Returns:
            Full greeting string to be spoken and displayed.
        """
        if self.gender == "male":
            return (
                "Hello Sir. How are you doing today? "
                "How can I assist you today?"
            )
        elif self.gender == "female":
            return (
                "Hello Ma'am. How are you doing today? "
                "How can I assist you today?"
            )
        return (
            "Hello Operator. How are you doing today? "
            "How can I assist you today?"
        )

    def to_dict(self) -> Dict[str, Any]:
        """Serialise profile to dict."""
        return {
            "gender": self.gender,
            "name": self.name,
            "greeting_done": self.greeting_done,
            "session_count": self.session_count,
            "preferences": self.preferences,
            "history_summary": self.history_summary,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "UserProfile":
        """Deserialise from dict."""
        p = cls()
        p.gender = d.get("gender", "unknown")
        p.name = d.get("name", "")
        p.greeting_done = d.get("greeting_done", False)
        p.session_count = d.get("session_count", 0)
        p.preferences = d.get("preferences", {})
        p.history_summary = d.get("history_summary", "")
        return p


class UserProfiler:
    """Detect and manage the operator's profile across sessions."""

    def __init__(self) -> None:
        """Load existing profile or create a fresh one."""
        self.profile = self._load_profile()

    # ── Persistence ───────────────────────────────────────────────────────────

    def _load_profile(self) -> UserProfile:
        """Load saved profile from disk if it exists.

        Returns:
            Loaded or fresh :class:`UserProfile`.
        """
        if PROFILE_PATH.exists():
            try:
                data = json.loads(PROFILE_PATH.read_text())
                p = UserProfile.from_dict(data)
                log.info("Loaded user profile: gender=%s name=%s", p.gender, p.name)
                return p
            except Exception as e:
                log.warning("Could not load profile: %s", e)
        return UserProfile()

    def save_profile(self) -> None:
        """Persist the current profile to disk."""
        PROFILE_PATH.parent.mkdir(parents=True, exist_ok=True)
        PROFILE_PATH.write_text(json.dumps(self.profile.to_dict(), indent=2))
        log.debug("Profile saved.")

    # ── Detection ─────────────────────────────────────────────────────────────

    def detect_gender_from_name(self, name: str) -> str:
        """Infer gender from a given first name using word lists.

        Args:
            name: Name string to classify.

        Returns:
            ``'male'``, ``'female'``, or ``'unknown'``.
        """
        n = name.strip().lower().split()[0] if name.strip() else ""
        if n in MALE_NAMES:
            return "male"
        if n in FEMALE_NAMES:
            return "female"
        return "unknown"

    def detect_gender_from_text(self, text: str) -> str:
        """Scan *text* for gendered pronouns and honorifics.

        Args:
            text: Any text spoken or typed by the user.

        Returns:
            ``'male'``, ``'female'``, or ``'unknown'``.
        """
        t = text.lower()
        male_signals = r"\b(he|him|his|mr\.?|sir|man|boy|male|bro|brother)\b"
        female_signals = r"\b(she|her|hers|ms\.?|mrs\.?|miss|ma'?am|woman|girl|female|sis|sister)\b"
        if re.search(female_signals, t):
            return "female"
        if re.search(male_signals, t):
            return "male"
        return "unknown"

    def detect_from_voice_pitch(self, audio_path: str) -> str:
        """Estimate gender from voice pitch in an audio file.

        Uses scipy to analyse fundamental frequency (F0).
        Typical male F0: 85-180 Hz, female: 165-265 Hz.

        Args:
            audio_path: Path to a WAV audio file.

        Returns:
            ``'male'``, ``'female'``, or ``'unknown'``.
        """
        try:
            import numpy as np
            import scipy.io.wavfile as wav
            rate, data = wav.read(audio_path)
            if data.ndim > 1:
                data = data[:, 0]
            data = data.astype(np.float32)
            # Simple autocorrelation-based pitch estimation
            frame = data[:int(rate * 0.05)]  # 50ms frame
            corr = np.correlate(frame, frame, mode="full")
            corr = corr[len(corr) // 2:]
            # Find first peak after lag 20
            d = np.diff(corr)
            try:
                start = np.where(d > 0)[0][0]
                peak = np.argmax(corr[start:]) + start
                f0 = rate / peak if peak > 0 else 0
                if 85 <= f0 <= 165:
                    return "male"
                elif 165 < f0 <= 300:
                    return "female"
            except Exception:
                pass
        except ImportError:
            log.debug("scipy/numpy not available for pitch analysis.")
        except Exception as e:
            log.debug("Voice pitch detection failed: %s", e)
        return "unknown"

    def infer_from_message(self, message: str) -> None:
        """Update profile gender from any message if still unknown.

        Args:
            message: Latest user message.
        """
        if self.profile.gender == "unknown":
            g = self.detect_gender_from_text(message)
            if g != "unknown":
                self.profile.gender = g
                log.info("Gender inferred from message: %s", g)
                self.save_profile()

    def ask_for_name(self, tts_fn=None, stt_fn=None) -> None:
        """Interactively ask the operator for their name to detect gender.

        Args:
            tts_fn: Optional callable to speak text.
            stt_fn: Optional callable to listen and return text.
        """
        question = "May I know your name so I can address you properly?"
        if tts_fn:
            tts_fn(question)
        else:
            print(f"\nSENTINEL: {question}")

        if stt_fn:
            answer = stt_fn()
        else:
            try:
                answer = input("You: ").strip()
            except Exception:
                answer = ""

        if answer:
            # Extract first word as name
            name = answer.strip().split()[0]
            self.profile.name = name
            g = self.detect_gender_from_name(name)
            if g != "unknown":
                self.profile.gender = g
            else:
                # Try pronoun scan
                g = self.detect_gender_from_text(answer)
                self.profile.gender = g if g != "unknown" else "male"  # default
            log.info("Name captured: %s, gender: %s", name, self.profile.gender)
            self.save_profile()

    def detect_gender_from_camera(self) -> str:
        """Scan operator via webcam and detect gender.

        Returns:
            ``'male'``, ``'female'``, or ``'unknown'``.
        """
        try:
            from core.brain.camera_scanner import CameraScanner
            scanner = CameraScanner()
            gender, confidence = scanner.scan()
            if gender != "unknown" and confidence >= 0.5:
                log.info("Camera detected gender: %s (%.0f%%)", gender, confidence * 100)
                return gender
        except Exception as e:
            log.debug("Camera gender detection failed: %s", e)
        return "unknown"

    def ensure_profile_ready(self, tts_fn=None, stt_fn=None) -> None:
        """Ensure gender/name is known before greeting.

        Priority: saved profile → camera scan → voice/name question.

        Args:
            tts_fn: TTS callable.
            stt_fn: STT callable.
        """
        if self.profile.gender != "unknown":
            return

        # 1. Camera scan on startup
        if tts_fn:
            tts_fn("Scanning operator via camera. One moment please.")
        gender = self.detect_gender_from_camera()
        if gender != "unknown":
            self.profile.gender = gender
            self.save_profile()
            return

        # 2. Ask by voice/name
        self.ask_for_name(tts_fn, stt_fn)
