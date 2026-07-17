"""Linux wallpaper engine — supports GNOME, XFCE, KDE, and fallback WMs."""
import os
import shutil
import signal
import subprocess


class LinuxWallpaperEngine:
    """Linux-specific desktop wallpaper management — GNOME / XFCE / KDE / feh / swww."""

    @staticmethod
    def set_wallpaper(image_path: str) -> bool:
        path = os.path.abspath(image_path)
        if not os.path.exists(path):
            print(f"[WallpaperEngine] Image not found: {path}")
            return False

        de = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()

        try:
            # ── XFCE ─────────────────────────────────────────────────────────
            if "xfce" in de:
                result = subprocess.run(
                    ["xfconf-query", "-c", "xfce4-desktop", "-l"],
                    capture_output=True, text=True
                )
                props = [l.strip() for l in result.stdout.splitlines() if "last-image" in l]
                for prop in props:
                    subprocess.run(
                        ["xfconf-query", "-c", "xfce4-desktop", "-p", prop, "-s", path],
                        capture_output=True
                    )
                # Reload xfdesktop via SIGHUP (the correct mechanism)
                pids = subprocess.run(
                    ["pgrep", "xfdesktop"], capture_output=True, text=True
                ).stdout.strip().splitlines()
                for pid_str in pids:
                    try:
                        os.kill(int(pid_str), signal.SIGHUP)
                    except (ProcessLookupError, ValueError):
                        pass
                return bool(props)

            # ── GNOME / Ubuntu ────────────────────────────────────────────────
            elif any(k in de for k in ("gnome", "ubuntu", "unity")):
                uri = f"file://{path}"
                subprocess.run(
                    ["gsettings", "set", "org.gnome.desktop.background",
                     "picture-uri", uri], capture_output=True
                )
                subprocess.run(
                    ["gsettings", "set", "org.gnome.desktop.background",
                     "picture-uri-dark", uri], capture_output=True
                )
                return True

            # ── KDE Plasma ────────────────────────────────────────────────────
            elif "kde" in de:
                script = f"""
var desktops = desktops();
for (var i = 0; i < desktops.length; i++) {{
    desktops[i].currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    desktops[i].writeConfig("Image", "file://{path}");
}}
"""
                subprocess.run(
                    ["qdbus", "org.kde.plasmashell", "/PlasmaShell",
                     "org.kde.PlasmaShell.evaluateScript", script],
                    capture_output=True
                )
                return True

            # ── Wayland WMs (swww, swaybg) ────────────────────────────────────
            elif shutil.which("swww"):
                subprocess.run(["swww", "img", path], capture_output=True)
                return True

            # ── X11 WMs (feh, xwallpaper, nitrogen) ──────────────────────────
            elif shutil.which("feh"):
                subprocess.run(["feh", "--bg-fill", path], capture_output=True)
                return True

            elif shutil.which("xwallpaper"):
                subprocess.run(["xwallpaper", "--zoom", path], capture_output=True)
                return True

            elif shutil.which("nitrogen"):
                subprocess.run(["nitrogen", "--set-scaled", path], capture_output=True)
                return True

        except Exception as e:
            print(f"[WallpaperEngine] Error: {e}")

        print(f"[WallpaperEngine] No supported wallpaper tool found for DE='{de}'")
        return False
