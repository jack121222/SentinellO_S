"""SmartTerminal — OS terminal with AI auto-correction and spoken error feedback."""
from __future__ import annotations

import os
import threading
from typing import Callable, Optional

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QInputDialog,
    QMessageBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)
from ui.styles.theme import ACCENT1, ACCENT2, TEXT_PRI, TEXT_SEC, RED, YELLOW, ORANGE

# Commands that trigger deep removal instead of the shell guardian
_REMOVE_VERBS = ("remove", "uninstall", "purge", "delete")


class GuardianWorker(QThread):
    """Run CommandGuardian off the UI thread."""

    finished = pyqtSignal(object)

    def __init__(
        self,
        command: str,
        speak_fn: Optional[Callable[[str], None]] = None,
        cancel_fn: Optional[Callable[[], bool]] = None,
        status_fn: Optional[Callable[[str], None]] = None,
    ) -> None:
        super().__init__()
        self.command = command
        self._speak_fn = speak_fn
        self._fast_mode = False
        self._cancel_fn = cancel_fn
        self._status_fn = status_fn

    def set_fast_mode(self, fast: bool) -> None:
        self._fast_mode = bool(fast)

    def run(self) -> None:
        from core.brain.command_guardian import CommandGuardian
        guardian = CommandGuardian(speak_fn=self._speak_fn, auto_install=True, fast_mode=self._fast_mode)
        result = guardian.execute_with_pipeline(
            self.command,
            cancel_fn=self._cancel_fn,
            emit_status=self._status_fn,
            use_llm=False,
        )
        self.finished.emit(result)


class DeepRemoveWorker(QThread):
    """Run AppRemovalEngine off the UI thread with live progress streaming."""

    progress = pyqtSignal(str)   # live line-by-line updates
    finished = pyqtSignal(object)  # final RemovalReport

    def __init__(self, app_name: str) -> None:
        super().__init__()
        self.app_name = app_name

    def run(self) -> None:
        try:
            from core.tools.app_removal_engine import AppRemovalEngine
            engine = AppRemovalEngine()
            report = engine.remove(self.app_name, on_progress=lambda m: self.progress.emit(m))
            self.finished.emit(report)
        except Exception as e:
            self.progress.emit(f"❌ Removal engine error: {e}")
            self.finished.emit(None)


class SmartTerminalWidget(QWidget):
    """Professional terminal with SENTINEL command guardian."""

    def __init__(self, speak_fn: Optional[Callable[[str], None]] = None) -> None:
        super().__init__()
        self._speak = speak_fn
        self._cwd = os.path.expanduser("~")
        self._worker: Optional[GuardianWorker] = None
        self._history: list[str] = []
        self._hist_idx = -1
        self._cancel_requested = False
        self._build_ui()
        self._print_system(
            "SentinelOS Smart Terminal — AI command guardian active.\n"
            "Wrong commands are auto-corrected. Missing packages are installed.\n"
            "All tasks and errors are logged to your task journal.\n"
        )

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        hdr = QHBoxLayout()
        title = QLabel("⌨  Smart Terminal")
        title.setStyleSheet(f"color: {ACCENT1}; font-size: 16px; font-weight: 700;")
        hdr.addWidget(title)
        hdr.addStretch()
        self._guardian_dot = QLabel("● GUARDIAN ON")
        self._guardian_dot.setStyleSheet(f"color: {ACCENT1}; font-size: 11px;")
        hdr.addWidget(self._guardian_dot)
        root.addLayout(hdr)

        self._output = QTextEdit()
        self._output.setReadOnly(True)
        self._output.setFont(QFont("Consolas", 11))
        self._output.setStyleSheet(
            f"background: rgba(0,0,0,0.45); border: 1px solid rgba(92,207,230,0.18); "
            f"border-radius: 10px; color: {TEXT_PRI}; padding: 12px;"
        )
        self._output.setMinimumHeight(380)
        root.addWidget(self._output)

        row = QHBoxLayout()
        self._prompt = QLabel()
        self._prompt.setFont(QFont("Consolas", 11))
        self._prompt.setStyleSheet(f"color: {ACCENT2};")
        self._update_prompt()
        row.addWidget(self._prompt)

        self._input = QLineEdit()
        self._input.setFont(QFont("Consolas", 11))
        self._input.setPlaceholderText("Type any command — AI fixes typos and installs missing tools...")
        self._input.returnPressed.connect(self._run)
        self._input.setStyleSheet(
            f"background: rgba(255,255,255,0.05); border: 1px solid rgba(92,207,230,0.18); "
            f"border-radius: 8px; color: {TEXT_PRI}; padding: 8px;"
        )
        row.addWidget(self._input)
        root.addLayout(row)

        btn_row = QHBoxLayout()
        run_btn = QPushButton("▶ Run")
        run_btn.clicked.connect(self._run)
        run_btn.setStyleSheet(
            f"background: {ACCENT1}; color: #000; border: none; border-radius: 8px; "
            f"padding: 8px 16px; font-weight: 700;"
        )
        btn_row.addWidget(run_btn)

        clear_btn = QPushButton("Clear")
        clear_btn.clicked.connect(self._output.clear)
        clear_btn.setStyleSheet(
            f"background: rgba(255,255,255,0.06); color: {TEXT_SEC}; border-radius: 8px; padding: 8px 16px;"
        )
        btn_row.addWidget(clear_btn)

        stop_btn = QPushButton("■ Stop")
        stop_btn.clicked.connect(self._cancel_current_run)
        stop_btn.setStyleSheet(
            f"background: rgba(255,255,255,0.06); color: {ORANGE}; border-radius: 8px; padding: 8px 16px;"
        )
        btn_row.addWidget(stop_btn)
        btn_row.addStretch()
        root.addLayout(btn_row)

    def _update_prompt(self) -> None:
        short = self._cwd.replace(os.path.expanduser("~"), "~")
        self._prompt.setText(f"sentinel:{short}$")

    def _print_system(self, text: str) -> None:
        self._append_html(f'<span style="color:{TEXT_SEC};">{text.replace(chr(10), "<br>")}</span>')

    def _append_html(self, html: str) -> None:
        self._output.append(html)
        sb = self._output.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _run(self) -> None:
        cmd = self._input.text().strip()
        if not cmd:
            return
        self._input.clear()
        self._history.append(cmd)
        self._hist_idx = len(self._history)

        if cmd.startswith("cd "):
            self._handle_cd(cmd)
            return

        self._cancel_requested = False
        try:
            os.chdir(self._cwd)
        except Exception:
            pass

        self._append_html(
            f'<span style="color:{ACCENT2};">sentinel:{self._cwd.replace(os.path.expanduser("~"), "~")}$</span> '
            f'<span style="color:{TEXT_PRI};">{cmd}</span>'
        )

        # Intercept deep-removal commands before handing off to guardian
        tokens = cmd.split()
        if tokens and tokens[0].lower() in _REMOVE_VERBS and len(tokens) >= 2:
            app_name = " ".join(tokens[1:])
            self._run_deep_remove(app_name)
            return

        self._guardian_dot.setText("● FIXING...")
        self._guardian_dot.setStyleSheet(f"color: {YELLOW}; font-size: 11px;")
        self._input.setEnabled(False)

        def _speak_safe(msg: str) -> None:
            if self._speak:
                threading.Thread(target=lambda: self._speak(msg), daemon=True).start()

        # Fast-mode heuristics: short/simple commands that should respond quickly
        fast_mode = False
        try:
            if len(tokens) <= 2 and not cmd.startswith("sudo") and all(c not in cmd for c in "|&;>"):
                fast_mode = True
        except Exception:
            fast_mode = False

        self._worker = GuardianWorker(
            cmd,
            speak_fn=_speak_safe,
            cancel_fn=lambda: self._cancel_requested,
            status_fn=self._update_guardian_status,
        )
        if fast_mode:
            self._worker.set_fast_mode(True)
        self._worker.finished.connect(self._on_result)
        self._worker.start()

    def _update_guardian_status(self, status: str) -> None:
        self._guardian_dot.setText(status)
        self._guardian_dot.setStyleSheet(
            f"color: {YELLOW if 'BUILDING' in status.upper() else ACCENT1}; font-size: 11px;"
        )

    def _cancel_current_run(self) -> None:
        self._cancel_requested = True
        self._append_html(f'<span style="color:{ORANGE};">Stop requested — the current guardian loop will stop after the next checkpoint.</span>')

    def _run_deep_remove(self, app_name: str) -> None:
        """Launch AppRemovalEngine for a full deep-clean of *app_name*."""
        self._guardian_dot.setText("● REMOVING...")
        self._guardian_dot.setStyleSheet(f"color: {ORANGE}; font-size: 11px;")
        self._input.setEnabled(False)
        self._append_html(
            f'<span style="color:{ORANGE};">🗑  Deep removing: <b>{app_name}</b> — all data, configs, and traces...</span>'
        )

        self._remove_worker = DeepRemoveWorker(app_name)
        self._remove_worker.progress.connect(self._on_remove_progress)
        self._remove_worker.finished.connect(self._on_remove_done)
        self._remove_worker.start()

    def _on_remove_progress(self, msg: str) -> None:
        """Stream live removal lines into the terminal output."""
        color = ACCENT1 if msg.startswith("  ✓") else (
            RED if "error" in msg.lower() or "!!" in msg else
            (ORANGE if "→" in msg else TEXT_SEC)
        )
        safe = msg.replace("<", "&lt;").replace(">", "&gt;")
        self._append_html(f'<span style="color:{color};">{safe}</span>')

    def _on_remove_done(self, report) -> None:
        """Called when removal finishes — show summary."""
        self._input.setEnabled(True)
        self._guardian_dot.setText("● GUARDIAN ON")
        self._guardian_dot.setStyleSheet(f"color: {ACCENT1}; font-size: 11px;")
        if report is not None:
            summary = report.summary().replace("<", "&lt;")
            self._append_html(
                f'<pre style="color:{ACCENT1}; margin:4px 0;">{summary}</pre>'
            )
        else:
            self._append_html(f'<span style="color:{RED};">Removal failed — check logs.</span>')

    def _handle_cd(self, cmd: str) -> None:
        target = cmd[3:].strip() or os.path.expanduser("~")
        if target.startswith("~"):
            target = os.path.expanduser(target)
        if not os.path.isabs(target):
            target = os.path.normpath(os.path.join(self._cwd, target))
        if os.path.isdir(target):
            self._cwd = target
            self._update_prompt()
            self._print_system(f"Changed directory to {target}")
        else:
            self._append_html(f'<span style="color:{RED};">cd: {target}: No such directory</span>')

    def _on_result(self, result) -> None:
        self._input.setEnabled(True)
        self._guardian_dot.setText("● GUARDIAN ON")
        self._guardian_dot.setStyleSheet(f"color: {ACCENT1}; font-size: 11px;")
        self._cancel_requested = False
        self._worker = None

        if getattr(result, "project_loop_interrupted", False):
            self._append_html(f'<span style="color:{ORANGE};">⚠ Project fix loop interrupted. Applied changes remain on disk.</span>')
        elif getattr(result, "needs_project_confirmation", False):
            self._append_html(f'<span style="color:{ORANGE};">⚠ A project-style failure needs a goal. I will ask once and then continue the repair loop.</span>')
            self._capture_project_intent(result)
            return

        if result.fixes:
            for fix in result.fixes:
                self._append_html(f'<span style="color:{YELLOW};">🤖 SENTINEL: {fix}</span>')

        if result.final_command != result.original_command:
            self._append_html(
                f'<span style="color:{ACCENT1};">→ Executed: {result.final_command}</span>'
            )

        out = (result.stdout + result.stderr).strip()
        if out:
            color = TEXT_PRI if result.success else RED
            self._append_html(
                f'<pre style="color:{color}; margin:4px 0;">{out.replace("<", "&lt;")}</pre>'
            )
        elif result.success:
            self._append_html(f'<span style="color:{TEXT_SEC};">(completed successfully)</span>')

        if result.success:
            self._append_html(f'<span style="color:{ACCENT1};">✅ Project fix loop completed. Output now matches the stated goal.</span>')
        elif not result.success:
            self._append_html(f'<span style="color:{RED};">Exit code: {result.returncode}</span>')
            if getattr(result, "project_intent", None) is None and not getattr(result, "needs_project_confirmation", False):
                self._offer_remediation(result)
            elif getattr(result, "project_intent", None):
                self._append_html(f'<span style="color:{ACCENT1};">Project goal remembered: {result.project_intent}</span>')
            else:
                self._capture_project_intent(result)

    def _capture_project_intent(self, result) -> None:
        prompt = (
            "What is this project about? What are you trying to build or achieve?\n"
            "This helps the guardian reason about real project bugs rather than generic command fixes."
        )
        intent, ok = QInputDialog.getText(self, "Project Goal", prompt)
        if not ok or not intent.strip():
            self._append_html(f'<span style="color:{ORANGE};">Project goal not captured — the loop will stop here.</span>')
            return
        from core.brain.command_guardian import ProjectFixLoop
        loop = ProjectFixLoop()
        loop.set_intent(result.original_command, os.getcwd(), intent.strip())
        self._append_html(f'<span style="color:{ACCENT1};">Project goal captured: {intent.strip()}</span>')
        self._input.setText(result.original_command)
        self._run()

    def _offer_remediation(self, result) -> None:
        """Prompt the user for what they intended to create and offer next-step options."""
        prompt = (
            "It looks like your command failed. What were you trying to create?\n"
            "Enter a short description and I can suggest the next step."
        )
        description, ok = QInputDialog.getText(self, "Create Assistance", prompt)
        if not ok or not description.strip():
            return

        options = self._build_suggestions(description.strip(), result)
        if not options:
            self._append_html(
                f'<span style="color:{YELLOW};">No focused suggestions were available for "{description}".</span>'
            )
            return

        choice, ok = QInputDialog.getItem(
            self,
            "Choose next action",
            f"What should I do next for: {description}",
            options,
            0,
            False,
        )
        if not ok or not choice:
            return

        self._append_html(
            f'<span style="color:{ACCENT1};">Selected next step: {choice}</span>'
        )
        self._input.setText(choice)

    def _build_suggestions(self, description: str, result) -> list[str]:
        desc = description.lower()
        suggestions: list[str] = []

        if any(term in desc for term in ("script", "python", "program", "app", "tool")):
            suggestions.extend([
                f"touch {description.replace(' ', '_')}.py",
                f"python3 -m venv ./venv && source ./venv/bin/activate",
                "pip install -r requirements.txt",
            ])
        if any(term in desc for term in ("website", "web", "html", "site")):
            suggestions.extend([
                f"mkdir -p {description.replace(' ', '_')}",
                "code .",
                "python3 -m http.server 8000",
            ])
        if any(term in desc for term in ("dashboard", "ui", "interface", "app")):
            suggestions.extend([
                "python3 -m pip install pyqt6",
                "code .",
                "python3 main.py",
            ])
        if any(term in desc for term in ("report", "log", "document")):
            suggestions.extend([
                f"mkdir -p reports && touch reports/{description.replace(' ', '_')}.md",
                "code reports/",
                "python3 tools/generate_report.py",
            ])

        if not suggestions and result.stderr:
            suggestions.append("echo 'Inspect the error and retry' && exit 1")

        return suggestions[:5]

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Up and self._history:
            self._hist_idx = max(0, self._hist_idx - 1)
            self._input.setText(self._history[self._hist_idx])
        elif event.key() == Qt.Key.Key_Down and self._history:
            self._hist_idx = min(len(self._history), self._hist_idx + 1)
            self._input.setText(
                self._history[self._hist_idx] if self._hist_idx < len(self._history) else ""
            )
        else:
            super().keyPressEvent(event)
