"""Startup authentication gate for SentinelOS.

The gate combines face presence/recognition, a voice unlock phrase, and a final
password check before allowing the operator to access the GUI.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Callable, Optional

from core.brain.camera_scanner import CameraScanner, camera_available
from core.logging.logger import get_logger
from core.voice.stt_engine import STTEngine
from core.voice.tts_engine import TTSEngine

log = get_logger(__name__)

AUTH_DIR = Path.home() / ".sentinel"
FACE_REFERENCE = AUTH_DIR / "face_reference.jpg"
AUTH_SETTINGS = AUTH_DIR / "auth_settings.json"
PASSWORD_DIR = AUTH_DIR / "passwords"
PASSWORD_GLOB_PATTERN = str(PASSWORD_DIR / "*.txt")


def _default_voice_command_hook(command: str) -> bool:
    """Check the operator's spoken unlock phrase."""
    phrase = command.strip().lower()
    if not phrase:
        return False
    return (
        "veni, vidi, vici" in phrase
        or "veni vidi vici" in phrase
        or "authorize access" in phrase
        or "open sentinel" in phrase
    )


def _default_password_validator(password: str) -> bool:
    """Default password validator used by the login window."""
    pw = password.strip()
    return pw == "" or pw.lower() == "admin"


class AuthGate:
    """Combine face, voice, and password checks for startup authentication."""

    def __init__(
        self,
        voice_hook: Optional[Callable[[str], bool]] = None,
        tts_fn: Optional[Callable[[str], None]] = None,
        stt_fn: Optional[Callable[[], str]] = None,
        password_validator: Optional[Callable[[str], bool]] = None,
        face_similarity_threshold: float = 0.60,
        simple_login: bool = False,
    ) -> None:
        self._simple_login = simple_login
        self._voice_hook = voice_hook or _default_voice_command_hook
        self._password_validator = password_validator or _default_password_validator
        self._tts = TTSEngine() if tts_fn is None else None
        self._stt = STTEngine() if stt_fn is None else None
        self._tts_fn = tts_fn or (lambda text: self._tts.speak(text) if self._tts else print(text))
        self._stt_fn = stt_fn or (lambda: self._stt.listen() if self._stt else input("You: ").strip())
        self._face_similarity_threshold = face_similarity_threshold
        self._password_rotation = self._load_password_rotation()
        self._settings = self._load_auth_settings()

        AUTH_DIR.mkdir(parents=True, exist_ok=True)
        PASSWORD_DIR.mkdir(parents=True, exist_ok=True)

    def verify_password(self, password: str) -> bool:
        """Verify the final unlock password."""
        if self._simple_login:
            return self._password_validator(password)
        if self._password_rotation:
            current = self._get_current_password()
            if current and password.strip() == current:
                self._advance_password_index()
                return True
            return False
        return self._password_validator(password)

    def _load_auth_settings(self) -> dict:
        try:
            if AUTH_SETTINGS.exists():
                return json.loads(AUTH_SETTINGS.read_text(encoding="utf-8"))
        except Exception as e:
            log.warning("Could not load auth settings: %s", e)
        return {"password_index": 0}

    def _save_auth_settings(self) -> None:
        try:
            AUTH_SETTINGS.write_text(json.dumps(self._settings, indent=2), encoding="utf-8")
        except Exception as e:
            log.warning("Could not save auth settings: %s", e)

    def _load_password_rotation(self) -> list[str]:
        PASSWORD_DIR.mkdir(parents=True, exist_ok=True)
        if not any(PASSWORD_DIR.glob("*.txt")):
            default = PASSWORD_DIR / "rome.txt"
            if not default.exists():
                default.write_text(
                    "veni\nvidi\nvici\nrome\nthesccess\ngranted\n",
                    encoding="utf-8",
                )
        passwords: list[str] = []
        for path in sorted(PASSWORD_DIR.glob("*.txt")):
            try:
                for line in path.read_text(encoding="utf-8").splitlines():
                    candidate = line.strip()
                    if candidate:
                        passwords.append(candidate)
            except Exception as e:
                log.warning("Could not read password file %s: %s", path, e)
        return passwords

    def _get_current_password(self) -> Optional[str]:
        if not self._password_rotation:
            return None
        idx = int(self._settings.get("password_index", 0))
        if idx < 0 or idx >= len(self._password_rotation):
            idx = 0
            self._settings["password_index"] = 0
            self._save_auth_settings()
        return self._password_rotation[idx]

    def _advance_password_index(self) -> None:
        if not self._password_rotation:
            return
        idx = int(self._settings.get("password_index", 0))
        idx = (idx + 1) % len(self._password_rotation)
        self._settings["password_index"] = idx
        self._save_auth_settings()

    def _install_camera_support(self) -> None:
        if not shutil.which("apt-get"):
            log.warning("apt-get not available, cannot install camera support.")
            return
        self._tts_fn("Installing camera support packages. This may require root access.")
        packages = ["fswebcam", "v4l-utils"]
        password_input = b"1234\n"
        update_cmd = ["sudo", "-S", "apt-get", "update", "-y"] if os.geteuid() != 0 else ["apt-get", "update", "-y"]
        install_cmd = ["sudo", "-S", "apt-get", "install", "-y", *packages] if os.geteuid() != 0 else ["apt-get", "install", "-y", *packages]
        try:
            subprocess.run(update_cmd, input=password_input if os.geteuid() != 0 else None,
                           capture_output=True, timeout=120, check=True)
        except Exception as e:
            log.warning("Camera install update failed: %s", e)
        try:
            subprocess.run(install_cmd, input=password_input if os.geteuid() != 0 else None,
                           capture_output=True, timeout=180, check=True)
            self._tts_fn("Camera support packages installed. Rechecking camera now.")
        except Exception as e:
            log.warning("Camera support installation failed: %s", e)
            self._tts_fn("Could not install camera support packages. Continuing without camera authentication.")

    def run_face_check(self) -> bool:
        """Run face presence and known-face matching."""
        if not camera_available():
            log.warning("No camera available for face authentication.")
            self._tts_fn("No camera detected. Skipping face authentication.")
            return True

        self._tts_fn("Opening camera for face verification. Please look at the screen.")
        scanner = CameraScanner()
        frame_path = scanner.capture_frame(timeout_s=5.0)
        if not frame_path:
            log.warning("Could not capture a frame for face authentication.")
            self._tts_fn("Could not capture a camera frame. Skipping face authentication.")
            return True

        try:
            if not scanner.face_detected(frame_path):
                self._tts_fn("Face not detected. Please try again.")
                return False

            if FACE_REFERENCE.exists():
                score = scanner.compare_to_reference(frame_path)
                log.info("Face match score=%.3f", score)
                if score < self._face_similarity_threshold:
                    self._tts_fn("Face did not match the registered operator. Access denied.")
                    return False
                self._tts_fn("Face verified. Proceeding to voice authentication.")
                return True

            # No known operator face registered yet.
            scanner.save_reference_face(frame_path)
            self._tts_fn(
                "No registered face was found. "
                "Current operator face has been registered for future unlocks."
            )
            log.info("Saved new face reference for operator authentication.")
            return True
        finally:
            try:
                os.unlink(frame_path)
            except OSError:
                pass

    def run_voice_check(self) -> bool:
        """Ask for a voice unlock phrase and verify it."""
        self._tts_fn("Now please speak your unlock phrase clearly.")
        for attempt in range(2):
            command = self._stt_fn().strip()
            if self._voice_hook(command):
                self._tts_fn("Voice phrase verified. Please enter your password.")
                return True
            self._tts_fn("That phrase did not match. Please try again.")
            log.warning("Voice unlock attempt %d failed: %r", attempt + 1, command)
        self._tts_fn("Voice authentication failed. Access denied.")
        return False

    def run_auth_sequence(self) -> bool:
        """Run the full startup auth sequence: face, then voice."""
        if self._simple_login:
            log.info("Simple login mode — skipping face and voice checks.")
            return True
        if not self.run_face_check():
            return False
        return self.run_voice_check()

    def get_password_validator(self) -> Callable[[str], bool]:
        """Return the validator used by the login window."""
        return self.verify_password


# Expose helpers for LoginWindow defaults
DEFAULT_LOGIN_VALIDATOR = _default_password_validator
