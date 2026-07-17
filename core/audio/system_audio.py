"""ALSA system audio control via amixer (no PulseAudio required)."""
from __future__ import annotations

import re
import shutil
import subprocess
from typing import Optional, Tuple

from core.logging.logger import get_logger

log = get_logger(__name__)

_CONTROL = "Master"
_STEP = 10


def _amixer(args: list[str], timeout: float = 5.0) -> subprocess.CompletedProcess[str]:
    if not shutil.which("amixer"):
        raise RuntimeError("amixer not found — install alsa-utils")
    return subprocess.run(
        ["amixer", *args],
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def _parse_volume_mute(text: str) -> Tuple[Optional[int], bool]:
    """Return (volume_percent, is_muted) from amixer sget output."""
    vol_match = re.search(r"(\d+)%", text)
    vol = int(vol_match.group(1)) if vol_match else None
    muted = "[off]" in text or "Playback [off]" in text
    return vol, muted


def get_status() -> dict:
    """Return current Master volume and mute state."""
    try:
        result = _amixer(["sget", _CONTROL])
        vol, muted = _parse_volume_mute(result.stdout)
        return {"volume": vol, "muted": muted, "control": _CONTROL}
    except Exception as exc:
        log.warning("Audio status read failed: %s", exc)
        return {"volume": None, "muted": None, "control": _CONTROL, "error": str(exc)}


def unmute() -> str:
    """Unmute Master and PCM."""
    msgs = []
    for ctrl in (_CONTROL, "PCM"):
        try:
            _amixer(["sset", ctrl, "unmute"])
            msgs.append(f"{ctrl} unmuted")
        except Exception as exc:
            msgs.append(f"{ctrl}: {exc}")
    log.info("Audio unmute: %s", msgs)
    return "; ".join(msgs)


def mute() -> str:
    """Mute Master."""
    _amixer(["sset", _CONTROL, "mute"])
    log.info("Audio muted")
    return "Audio muted."


def set_volume(percent: int) -> str:
    """Set Master volume (0–100) and unmute."""
    pct = max(0, min(100, percent))
    _amixer(["sset", _CONTROL, f"{pct}%", "unmute"])
    log.info("Volume set to %d%%", pct)
    return f"Volume set to {pct}%."


def volume_up(step: int = _STEP) -> str:
    """Raise volume by step percent."""
    status = get_status()
    current = status.get("volume") or 50
    return set_volume(current + step)


def volume_down(step: int = _STEP) -> str:
    """Lower volume by step percent."""
    status = get_status()
    current = status.get("volume") or 50
    return set_volume(current - step)


def ensure_audio_ready() -> None:
    """Unmute and set a sensible default volume at boot."""
    try:
        status = get_status()
        if status.get("muted") or (status.get("volume") or 0) < 20:
            unmute()
            if (status.get("volume") or 0) < 50:
                set_volume(80)
        else:
            unmute()
        log.info("System audio ready: %s", get_status())
    except Exception as exc:
        log.warning("Could not prepare system audio: %s", exc)
