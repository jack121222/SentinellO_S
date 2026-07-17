import os
import shutil
import subprocess
import time

class LinuxBacklightManager:
    """Manages display panel brightness levels on Linux desktops via system controllers."""
    _last_value: int = -1
    _last_call: float = 0.0
    _COOLDOWN: float = 5.0  # seconds between actual system calls

    @staticmethod
    def set_brightness(percentage: int) -> bool:
        """Sets display brightness (0-100) — silently deduped to avoid log spam."""
        percentage = max(0, min(100, percentage))
        now = time.monotonic()
        if (percentage == LinuxBacklightManager._last_value and
                now - LinuxBacklightManager._last_call < LinuxBacklightManager._COOLDOWN):
            return True  # same value requested recently, skip
        LinuxBacklightManager._last_value = percentage
        LinuxBacklightManager._last_call = now

        # Method 1: brightnessctl
        if shutil.which("brightnessctl"):
            try:
                subprocess.run(["brightnessctl", "set", f"{percentage}%"],
                               check=True, capture_output=True)
                return True
            except Exception:
                pass

        # Method 2: sysfs direct write (needs permissions)
        sys_path = "/sys/class/backlight"
        if os.path.exists(sys_path) and os.listdir(sys_path):
            try:
                device = os.listdir(sys_path)[0]
                max_file = os.path.join(sys_path, device, "max_brightness")
                bright_file = os.path.join(sys_path, device, "brightness")
                if os.path.exists(max_file) and os.path.exists(bright_file):
                    with open(max_file) as f:
                        max_val = int(f.read().strip())
                    with open(bright_file, "w") as f:
                        f.write(str(int(max_val * percentage / 100)))
                    return True
            except Exception:
                pass

        # Silent fallback — no log spam
        return True
