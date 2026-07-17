# core/hardware/fan_controller.py

"""Fan controller for SentinelOS.

Provides real‑time PWM fan control with manual and automatic (temperature‑based) modes.
Runs in a QThread so UI remains responsive.
"""

import pathlib
import time
from typing import Dict, Optional

from PyQt6.QtCore import QThread, pyqtSignal

# Optional psutil import – used for temperature sensors.
try:
    import psutil
except Exception:  # pragma: no cover – psutil may be missing in test env
    psutil = None


class FanController(QThread):
    """Background thread handling PWM fan speed.

    Parameters
    ----------
    pwm_path: str
        Path to the sysfs PWM control file (e.g. ``/sys/class/hwmon/hwmon0/pwm1``).
    fan_input_path: Optional[str]
        Path to the RPM sensor file (e.g. ``.../fan1_input``). If ``None`` RPM is not displayed.
    auto_map: Optional[Dict[int, int]]
        Mapping ``temperature (°C) -> PWM percent`` used when auto‑mode is active.
    """

    speed_changed = pyqtSignal(int)  # percent 0‑100
    error = pyqtSignal(str)

    def __init__(
        self,
        pwm_path: str,
        fan_input_path: Optional[str] = None,
        auto_map: Optional[Dict[int, int]] = None,
    ) -> None:
        super().__init__()
        self._pwm_path = pathlib.Path(pwm_path)
        self._fan_input_path = pathlib.Path(fan_input_path) if fan_input_path else None
        self._auto_map = auto_map or {
            30: 20,
            40: 35,
            50: 55,
            60: 75,
            70: 90,
            80: 100,
        }
        self._manual_percent: Optional[int] = None
        self._auto_enabled: bool = False
        self._running = True
        self._simulation = False

        # Verify existence / permissions – fall back to simulation if needed.
        if not self._pwm_path.is_file():
            self._simulation = True
            self.error.emit(f"PWM path {self._pwm_path} not found – simulation mode.")
        else:
            try:
                with self._pwm_path.open("rb"):
                    pass
            except PermissionError:
                self._simulation = True
                self.error.emit(
                    f"No permission to write PWM file {self._pwm_path} – simulation mode."
                )

    # ------------------------------------------------------------------
    # Public API used by UI
    # ------------------------------------------------------------------
    def set_speed(self, percent: int) -> None:
        """Set fan speed (0‑100 %). Disables auto‑mode until re‑enabled."""
        self._manual_percent = max(0, min(100, percent))
        self._auto_enabled = False
        self._apply_speed(self._manual_percent)

    def enable_auto(self, enabled: bool) -> None:
        """Toggle automatic temperature‑based regulation."""
        self._auto_enabled = enabled
        if not enabled and self._manual_percent is not None:
            self._apply_speed(self._manual_percent)

    def current_speed(self) -> int:
        return self._manual_percent or 0

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _apply_speed(self, percent: int) -> None:
        pwm_val = int(round(percent / 100 * 255))
        if self._simulation:
            self.speed_changed.emit(percent)
            return
        try:
            with self._pwm_path.open("wb") as f:
                f.write(f"{pwm_val}\n".encode())
            self.speed_changed.emit(percent)
        except Exception as e:  # pragma: no cover – defensive
            self.error.emit(f"Failed to write PWM: {e}")

    def _read_temperature(self) -> Optional[float]:
        if not psutil:
            return None
        temps = psutil.sensors_temperatures()
        for entry in temps.values():
            for sensor in entry:
                if sensor.current is not None:
                    return sensor.current
        return None

    def _temp_to_percent(self, temp_c: float) -> int:
        points = sorted(self._auto_map.items())
        if temp_c <= points[0][0]:
            return points[0][1]
        if temp_c >= points[-1][0]:
            return points[-1][1]
        for i in range(1, len(points)):
            t0, p0 = points[i - 1]
            t1, p1 = points[i]
            if t0 <= temp_c <= t1:
                ratio = (temp_c - t0) / (t1 - t0)
                return int(round(p0 + ratio * (p1 - p0)))
        return 0

    # ------------------------------------------------------------------
    # Thread main loop
    # ------------------------------------------------------------------
    def run(self) -> None:
        while self._running:
            if self._auto_enabled:
                temp = self._read_temperature()
                if temp is not None:
                    percent = self._temp_to_percent(temp)
                    self._apply_speed(percent)
            # Emit current speed for UI sync.
            if self._manual_percent is not None:
                self.speed_changed.emit(self._manual_percent)
            time.sleep(2)

    def stop(self) -> None:
        self._running = False
        self.wait()

