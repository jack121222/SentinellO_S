"""SentinelOS — Main Entry Point."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import threading
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.logging.logger import get_logger

log = get_logger("sentinel.main")

BANNER = r"""
 ____  _____ _   _ _____ ___ _   _ _____ _     ___  ____
/ ___|| ____| \ | |_   _|_ _| \ | | ____| |   / _ \/ ___|
\___ \|  _| |  \| | | |  | ||  \| |  _| | |  | | | \___ \
 ___) | |___| |\  | | |  | || |\  | |___| |__| |_| |___) |
|____/|_____|_| \_| |_| |___|_| \_|_____|_____\___/|____/

  AI Operating System  v2.1.0
  SENTINEL — Smart Engine for Network Tasks, Intelligence & Execution Labs
"""


def parse_args():
    p = argparse.ArgumentParser(
        prog="sentinelos",
        description="SentinelOS — AI Operating System with smart terminal and voice agent",
    )
    p.add_argument("--headless", action="store_true", help="Run without GUI")
    p.add_argument("--voice", action="store_true", help="Voice-only interaction mode")
    p.add_argument("--scan", action="store_true", help="Run a scan and exit")
    p.add_argument("--target", type=str, help="Scan target")
    p.add_argument("--profile", type=str, default="quick", help="Scan profile")
    p.add_argument("--list-tools", action="store_true", help="List installed tools")
    p.add_argument("--no-voice", action="store_true", help="Disable TTS")
    p.add_argument(
        "--simple-login",
        action="store_true",
        help="Password-only login (skip face/voice)",
    )
    p.add_argument("--version", action="version", version="SentinelOS 2.1.0")
    return p.parse_args()


def list_tools() -> None:
    from core.tools.tool_manager import get_tool_manager

    mgr = get_tool_manager()
    all_tools = mgr.list_tools()
    installed = mgr.installed_tools()
    print(f"\n{'─' * 50}")
    print(f"  SentinelOS Tools  ({len(installed)}/{len(all_tools)} installed)")
    print(f"{'─' * 50}")
    for name in all_tools:
        mark = "\033[32m✓\033[0m" if name in installed else "\033[31m✗\033[0m"
        print(f"  {mark}  {name}")
    print(f"{'─' * 50}\n")


_last_uncaught_error: str | None = None


def _format_exception(exc_type, exc_value, exc_tb) -> str:
    return ''.join(traceback.format_exception(exc_type, exc_value, exc_tb))


def _exception_hook(exc_type, exc_value, exc_tb) -> None:
    global _last_uncaught_error
    _last_uncaught_error = _format_exception(exc_type, exc_value, exc_tb)
    log.error("Uncaught exception:\n%s", _last_uncaught_error)
    try:
        from PyQt6.QtWidgets import QApplication
        app = QApplication.instance()
        if app is not None:
            app.quit()
    except Exception:
        pass


def _normalize_path_component(text: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", text.strip())
    return safe.strip("_") or "new_file"


def _build_project_suggestions(description: str, error_text: str) -> list[tuple[str, str]]:
    desc = description.lower()
    err = error_text.lower()
    suggestions: list[tuple[str, str]] = []

    if "module not found" in err:
        match = re.search(r"No module named ['\"]([^'\"]+)['\"]", error_text)
        if match:
            module = match.group(1)
            suggestions.append((f"Install missing module {module}", f"python3 -m pip install {module}"))

    if "pyqt" in err or "qt" in err or "qtcore" in err:
        suggestions.append(("Install PyQt6", "python3 -m pip install pyqt6"))

    if "no such file or directory" in err or "file not found" in err:
        match = re.search(r"(?:No such file or directory|file not found)[: ]+['\"]?([^'\"]+)['\"]?", error_text, re.I)
        if match:
            path = match.group(1)
            parent = os.path.dirname(path) or "."
            suggestions.append((f"Create missing path {path}", f"mkdir -p {parent}"))

    if any(term in desc for term in ("script", "python", "tool", "program")):
        fname = _normalize_path_component(description) + ".py"
        suggestions.extend([
            (f"Create Python script {fname}", f"touch {fname}"),
            ("Install requirements", "python3 -m pip install -r requirements.txt"),
            ("Run the project", "python3 main.py"),
        ])

    if any(term in desc for term in ("website", "web", "html", "site")):
        dirname = _normalize_path_component(description)
        suggestions.extend([
            (f"Create website folder {dirname}", f"mkdir -p {dirname}"),
            ("Install Flask", "python3 -m pip install flask"),
            ("Run example server", "python3 -m http.server 8000"),
        ])

    if any(term in desc for term in ("dashboard", "ui", "interface", "app")):
        suggestions.extend([
            ("Install PyQt6", "python3 -m pip install pyqt6"),
            ("Open project in editor", "code ."),
            ("Run the project", "python3 main.py"),
        ])

    if any(term in desc for term in ("report", "log", "document")):
        fname = _normalize_path_component(description) + ".md"
        suggestions.extend([
            (f"Create report file {fname}", f"mkdir -p reports && touch reports/{fname}"),
            ("Open reports folder", "code reports/"),
            ("Install PDF tools", "python3 -m pip install reportlab"),
        ])

    if not suggestions:
        suggestions.extend([
            ("Install requirements", "python3 -m pip install -r requirements.txt"),
            ("Install PyQt6", "python3 -m pip install pyqt6"),
            ("Create placeholder script", f"touch {_normalize_path_component(description)}.py"),
        ])

    # Deduplicate by command order preserving labels
    seen = set()
    unique = []
    for label, cmd in suggestions:
        if cmd not in seen:
            seen.add(cmd)
            unique.append((label, cmd))
    return unique


def _run_shell_command(command: str) -> tuple[bool, str, str]:
    result = subprocess.run(command, shell=True, capture_output=True, text=True)
    return result.returncode == 0, result.stdout.strip(), result.stderr.strip()


def _ask_user_text(prompt: str) -> tuple[str, bool]:
    try:
        from PyQt6.QtWidgets import QApplication, QInputDialog
        app = QApplication.instance()
        if app is not None:
            return QInputDialog.getText(None, "SentinelOS Recovery", prompt)
    except Exception:
        pass
    try:
        answer = input(prompt + "\n> ")
        return answer, True
    except Exception:
        return "", False


def _ask_user_choice(title: str, prompt: str, options: list[str]) -> tuple[str, bool]:
    try:
        from PyQt6.QtWidgets import QApplication, QInputDialog
        app = QApplication.instance()
        if app is not None:
            return QInputDialog.getItem(None, title, prompt, options, 0, False)
    except Exception:
        pass
    print(prompt)
    for idx, option in enumerate(options, start=1):
        print(f"{idx}. {option}")
    try:
        choice = int(input("Choose a number: "))
        if 1 <= choice <= len(options):
            return options[choice - 1], True
    except Exception:
        pass
    return "", False


def _inform_user(message: str) -> None:
    try:
        from PyQt6.QtWidgets import QApplication, QMessageBox
        app = QApplication.instance()
        if app is not None:
            QMessageBox.information(None, "SentinelOS Recovery", message)
            return
    except Exception:
        pass
    print(message)


def _interactive_recovery_loop(error_text: str) -> bool:
    description, ok = _ask_user_text(
        "An error occurred while running SentinelOS. What are you trying to create?"
    )
    if not ok or not description.strip():
        return False

    suggestions = _build_project_suggestions(description.strip(), error_text)
    labels = [label for label, _cmd in suggestions]
    selected, ok = _ask_user_choice(
        "Choose a fix",
        "Select the next action that best matches your goal:",
        labels,
    )
    if not ok or not selected:
        return False

    command = next((cmd for label, cmd in suggestions if label == selected), "")
    if not command:
        return False

    success, stdout, stderr = _run_shell_command(command)
    _inform_user(
        f"Ran: {command}\nSuccess: {success}\n\nstdout:\n{stdout}\n\nstderr:\n{stderr}"
    )

    if success:
        return True

    retry, ok = _ask_user_choice(
        "Fix failed",
        "The selected fix did not complete successfully. Try a different fix?",
        ["Yes", "No"],
    )
    return ok and retry == "Yes"


def _attempt_ai_recovery(error_text: str) -> bool:
    try:
        from smart_runner import SmartRunner
    except Exception as e:
        log.warning("AI self-healer module unavailable: %s", e)
        return False

    try:
        runner = SmartRunner([sys.executable, os.path.abspath(__file__)])
        healed = runner._diagnose_and_heal(error_text)
        if healed:
            _inform_user(
                "AI self-healing attempted to resolve the error. Restarting SentinelOS..."
            )
            return True
        log.warning("AI self-healing could not resolve the runtime error.")
        return False
    except Exception as e:
        log.error("AI self-healing failed: %s", e)
        return False


def run_headless(target: str, profile: str) -> None:
    import json

    from core.recon.manager import ReconManager

    log.info("Headless scan: %s [%s]", target, profile)
    print(f"[SENTINEL] Scanning {target} with profile '{profile}'...")
    try:
        mgr = ReconManager()
        result = mgr.run(target, profile)
        print(json.dumps(result, indent=2, default=str))
    except Exception as e:
        print(f"[ERROR] {e}")
        sys.exit(1)


def run_voice_mode() -> None:
    print(BANNER)
    print("[SENTINEL] Starting voice interaction mode...")
    from core.brain.sentinel_brain import SentinelBrain

    brain = SentinelBrain(defer_camera=False)
    brain.run()


def start_agents(speak_fn=None) -> None:
    try:
        from core.agents.agent_coordinator import AgentCoordinator

        coord = AgentCoordinator(speak_fn=speak_fn)
        coord.start_all()
        log.info("Autonomous agents started.")
    except Exception as e:
        log.warning("Could not start agents: %s", e)


def launch_gui(simple_login: bool | None = None) -> None:
    from PyQt6.QtCore import QObject, QTimer, pyqtSignal
    from PyQt6.QtGui import QFont
    from PyQt6.QtWidgets import QApplication

    from core.audio.system_audio import ensure_audio_ready
    from core.config.config_manager import config

    ensure_audio_ready()

    if simple_login is None:
        simple_login = bool(config.get("security.simple_login", True))

    app = QApplication(sys.argv)
    app.setApplicationName("SentinelOS")
    app.setApplicationVersion("2.0.0")
    app.setFont(QFont("Segoe UI", 10))

    # One-time sudo NOPASSWD setup — fires on main thread after UI is shown.
    # Uses QTimer so PyQt6 widgets are created safely on the GUI thread.
    try:
        from PyQt6.QtCore import QTimer
        from core.security.sudo_manager import ensure_nopasswd_on_main_thread
        QTimer.singleShot(3500, lambda: ensure_nopasswd_on_main_thread(None))
    except Exception as _sudo_err:
        log.debug("sudo_manager skipped: %s", _sudo_err)

    try:
        from core.brain.sentinel_brain import get_brain
        from core.security.auth import AuthGate
        from ui.login.login_window import LoginWindow
        from ui.os_shell import SentinelOSShell
        from ui.splash.owl_splash import OwlSplashScreen
    except Exception as e:
        log.error("GUI modules failed to import: %s", e)
        print(f"[ERROR] GUI not available: {e}")
        print("[SENTINEL] Falling back to voice mode...")
        run_voice_mode()
        return

    global splash, login, main_win, brain

    # Light boot — camera scan happens AFTER owl splash
    brain = get_brain(defer_camera=True)

    main_win = SentinelOSShell()
    if simple_login:
        brain.speak("Please enter your password to unlock Sentinel.")
    else:
        brain.speak("Preparing secure operator verification.")
    auth_gate = AuthGate(
        tts_fn=brain.speak,
        stt_fn=brain._listen_raw,
        simple_login=simple_login,
    )
    login = LoginWindow(
        salutation="Operator",
        password_validator=auth_gate.get_password_validator(),
    )
    splash = OwlSplashScreen()

    login.hide()
    main_win.hide()

    class BootBridge(QObject):
        """Thread-safe signal to return scan work to the GUI thread."""

        scan_complete = pyqtSignal()

    boot_bridge = BootBridge()

    def _show_login() -> None:
        splash.hide()
        sal = brain.salutation
        login.salutation = sal
        login.show()
        login.raise_()
        login.activateWindow()

    boot_bridge.scan_complete.connect(_show_login)

    def transition_to_login() -> None:
        """After owl: optional camera preview → login."""
        if simple_login:
            splash.set_status("Enter your password to continue...")
            try:
                if not auth_gate.run_auth_sequence():
                    splash.hide()
                    login.hide()
                    main_win.hide()
                    brain.speak(
                        "Authentication failed. Sentinel access has been denied."
                    )
                    QTimer.singleShot(1800, app.quit)
                    return
            except Exception as e:
                log.warning("Authentication gate failed: %s", e)
                splash.hide()
                login.hide()
                main_win.hide()
                brain.speak("Authentication failed. Sentinel access has been denied.")
                QTimer.singleShot(1800, app.quit)
                return
            boot_bridge.scan_complete.emit()
            return

        splash.set_status("Opening camera for operator verification...")

        def _deny_access() -> None:
            splash.hide()
            login.hide()
            main_win.hide()
            brain.speak("Authentication failed. Sentinel access has been denied.")
            QTimer.singleShot(1800, app.quit)

        def _on_camera_done(gender: str) -> None:
            try:
                if gender != "unknown" and brain._profile:
                    brain._profile.gender = gender
                    if brain._profiler:
                        brain._profiler.save_profile()
                brain.run_camera_scan_and_greet(skip_camera=True)
            except Exception as e:
                log.warning("Post-camera greet failed: %s", e)

            try:
                if not auth_gate.run_auth_sequence():
                    _deny_access()
                    return
            except Exception as e:
                log.warning("Authentication gate failed: %s", e)
                _deny_access()
                return

            boot_bridge.scan_complete.emit()

        def _show_camera() -> None:
            try:
                from ui.components.camera_preview import CameraPreviewWindow

                cam = CameraPreviewWindow()
                cam.scan_finished.connect(_on_camera_done)
                cam.show()
            except Exception as e:
                log.warning("Camera preview unavailable: %s", e)
                try:
                    brain.run_camera_scan_and_greet()
                except Exception as e2:
                    log.warning("Fallback scan failed: %s", e2)
                boot_bridge.scan_complete.emit()

        QTimer.singleShot(300, _show_camera)

    def transition_to_main() -> None:
        login.hide()
        main_win.show()
        main_win.raise_()
        main_win.activateWindow()
        sal = brain.salutation

        def _start_voice():
            try:
                from core.brain.task_journal import get_task_journal

                briefing = get_task_journal().generate_briefing(sal)
                brain.speak(briefing)
            except Exception:
                brain.speak(
                    f"Welcome in, {sal}. I'm your Sentinel brain. "
                    f"Talk to me naturally — I fix commands, install tools, "
                    f"and remember every task in your journal."
                )
            brain.speak(
                f"Use the smart terminal to type, or press Assistant Mode on the taskbar to speak commands."
            )
            if hasattr(main_win, "announce_task_journal"):
                main_win.announce_task_journal()

        QTimer.singleShot(500, _start_voice)

    splash.clicked.connect(transition_to_login)
    login.login_success.connect(transition_to_main)

    try:
        from core.engine.runner import AsyncEngineRunner
        engine = AsyncEngineRunner()
        engine.start()
        log.info("Async Engine Runner started.")
    except Exception as e:
        log.warning("Could not start AsyncEngineRunner: %s", e)
        engine = None

    splash.show()
    log.info("SentinelOS boot splash started.")
    try:
        sys.exit(app.exec())
    finally:
        if engine:
            engine.stop()


def main() -> None:
    print(BANNER)
    args = parse_args()
    log.info("SentinelOS v2.1.0 starting...")

    try:
        from core.audio.system_audio import ensure_audio_ready

        ensure_audio_ready()
    except Exception as e:
        log.warning("Audio prep skipped: %s", e)

    if args.list_tools:
        list_tools()
        return

    if args.headless or args.scan:
        if not args.target:
            print("[ERROR] --target required for scan mode.")
            sys.exit(1)
        start_agents()
        run_headless(args.target, args.profile)
        return

    if args.voice:
        start_agents()
        run_voice_mode()
        return

    start_agents()
    while True:
        try:
            launch_gui(simple_login=args.simple_login or None)
            break
        except Exception as exc:
            error_text = _format_exception(type(exc), exc, exc.__traceback__)
            log.error("Application failed at runtime:\n%s", error_text)

            if _attempt_ai_recovery(error_text):
                log.info("AI self-healing completed. Restarting SentinelOS.")
                continue

            should_retry = _interactive_recovery_loop(error_text)
            if not should_retry:
                print("Exiting SentinelOS due to unrecoverable error.")
                break


if __name__ == "__main__":
    sys.excepthook = _exception_hook
    main()
