"""SudoManager — configure passwordless sudo for SentinelOS once and never again.

On first run: shows a one-time dialog asking for the system password, then writes
/etc/sudoers.d/sentinel-nopasswd so all future sudo calls work silently.

Subsequent boots: checks the rule exists and returns immediately.

IMPORTANT: show_setup_dialog() must ONLY be called from the Qt main thread.
           is_nopasswd_configured() is thread-safe.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from core.logging.logger import get_logger

log = get_logger(__name__)

SUDOERS_RULE_PATH = Path("/etc/sudoers.d/sentinel-nopasswd")
_NOPASSWD_CONTENT = "# SentinelOS: allow all sudo without password\n{user} ALL=(ALL) NOPASSWD: ALL\n"


def _current_user() -> str:
    return os.environ.get("USER", os.environ.get("LOGNAME", "sk"))


def is_nopasswd_configured() -> bool:
    """Return True if passwordless sudo already works (thread-safe)."""
    result = subprocess.run(
        ["sudo", "-n", "true"],
        capture_output=True,
        timeout=5,
    )
    return result.returncode == 0


def write_nopasswd_rule(system_password: str) -> bool:
    """Write the NOPASSWD sudoers rule using *system_password* (typed once).

    Uses sudo -S to read the password from stdin — no interactive terminal needed.
    Returns True on success.
    """
    user = _current_user()
    rule = _NOPASSWD_CONTENT.format(user=user)

    try:
        # sudo -S reads password from stdin (first line before \n is the password)
        proc = subprocess.run(
            ["sudo", "-S", "tee", str(SUDOERS_RULE_PATH)],
            input=f"{system_password}\n{rule}".encode(),
            capture_output=True,
            timeout=15,
        )
        if proc.returncode != 0:
            log.warning("sudo tee failed (rc=%d): %s", proc.returncode, proc.stderr.decode()[:200])
            return False

        # Restrict permissions on the sudoers drop-in
        subprocess.run(
            ["sudo", "-n", "chmod", "0440", str(SUDOERS_RULE_PATH)],
            capture_output=True, timeout=10,
        )
        log.info("NOPASSWD sudoers rule written to %s", SUDOERS_RULE_PATH)
        return True
    except Exception as e:
        log.error("Failed to write sudoers rule: %s", e)
        return False


def show_setup_dialog(parent=None) -> bool:
    """Show a one-time PyQt6 password dialog on the MAIN THREAD.

    Must only be called from the Qt main/GUI thread.
    Returns True if the rule was successfully applied.
    """
    try:
        from PyQt6.QtCore import Qt
        from PyQt6.QtWidgets import (
            QApplication, QDialog, QHBoxLayout, QLabel,
            QLineEdit, QPushButton, QVBoxLayout,
        )
        from ui.styles.theme import ACCENT1, BG_DARK, RED, TEXT_PRI, TEXT_SEC

        dialog = QDialog(parent)
        dialog.setWindowTitle("SentinelOS — One-Time Setup")
        dialog.setWindowModality(Qt.WindowModality.ApplicationModal)
        dialog.setMinimumWidth(460)
        dialog.setStyleSheet(f"""
            QDialog {{
                background: {BG_DARK};
                border: 1px solid rgba(0,255,136,0.2);
                border-radius: 12px;
            }}
            QLabel {{ color: {TEXT_PRI}; }}
            QLineEdit {{
                background: rgba(255,255,255,0.06);
                border: 1px solid rgba(0,255,136,0.33);
                border-radius: 8px;
                color: {TEXT_PRI};
                padding: 10px 14px;
                font-size: 14px;
            }}
            QPushButton {{
                background: {ACCENT1};
                color: #000;
                border: none;
                border-radius: 8px;
                padding: 10px 24px;
                font-weight: 700;
                font-size: 13px;
            }}
            QPushButton:hover {{ background: #00ffaa; }}
            QPushButton[skip="true"] {{
                background: rgba(255,255,255,0.08);
                color: {TEXT_SEC};
            }}
        """)

        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)

        title = QLabel("🔐  One-Time sudo Setup")
        title.setStyleSheet(f"color: {ACCENT1}; font-size: 18px; font-weight: 700;")
        layout.addWidget(title)

        desc = QLabel(
            "SentinelOS needs to configure passwordless sudo so commands\n"
            "run without asking for your password repeatedly.\n\n"
            "This is a one-time setup. Enter your Linux login password:"
        )
        desc.setWordWrap(True)
        desc.setStyleSheet(f"color: {TEXT_SEC}; font-size: 13px;")
        layout.addWidget(desc)

        pw_input = QLineEdit()
        pw_input.setPlaceholderText("System login password")
        pw_input.setEchoMode(QLineEdit.EchoMode.Password)
        layout.addWidget(pw_input)

        err_label = QLabel("")
        err_label.setStyleSheet(f"color: {RED}; font-size: 12px;")
        err_label.hide()
        layout.addWidget(err_label)

        btn_row = QHBoxLayout()
        skip_btn = QPushButton("Skip for now")
        skip_btn.setProperty("skip", True)
        skip_btn.setStyleSheet(
            f"background: rgba(255,255,255,0.08); color: {TEXT_SEC};"
            "border: none; border-radius: 8px; padding: 10px 20px;"
        )
        skip_btn.clicked.connect(dialog.reject)
        btn_row.addWidget(skip_btn)
        btn_row.addStretch()

        ok_btn = QPushButton("Apply & Never Ask Again")
        ok_btn.setDefault(True)
        btn_row.addWidget(ok_btn)
        layout.addLayout(btn_row)

        def _apply() -> None:
            pw = pw_input.text().strip()
            if not pw:
                err_label.setText("Please enter your system password.")
                err_label.show()
                return
            ok_btn.setText("Applying...")
            ok_btn.setEnabled(False)
            QApplication.processEvents()
            if write_nopasswd_rule(pw):
                dialog.accept()
            else:
                err_label.setText("❌ Wrong password or permission denied. Try again.")
                err_label.show()
                ok_btn.setText("Apply & Never Ask Again")
                ok_btn.setEnabled(True)

        ok_btn.clicked.connect(_apply)
        pw_input.returnPressed.connect(_apply)

        return dialog.exec() == QDialog.DialogCode.Accepted

    except Exception as e:
        log.error("Setup dialog failed: %s", e)
        return False


def ensure_nopasswd_on_main_thread(parent=None) -> None:
    """Check sudo status and show dialog if needed — CALL FROM MAIN THREAD ONLY."""
    if is_nopasswd_configured():
        log.info("sudo NOPASSWD already active — no prompt needed.")
        return
    log.info("sudo NOPASSWD not configured — showing one-time setup dialog.")
    show_setup_dialog(parent)
