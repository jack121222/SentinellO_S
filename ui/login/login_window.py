"""SentinelOS Secure Login Window.

Authenticates the operator, prompts for password/PIN, and unlocks the dashboard.
"""
from __future__ import annotations

import math
import random
from typing import Callable, List, Optional, Tuple

from core.security import DEFAULT_LOGIN_VALIDATOR
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QLineEdit, QPushButton, QFrame,
    QGraphicsOpacityEffect,
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QPropertyAnimation, QEasingCurve
from PyQt6.QtGui import (
    QColor, QFont, QLinearGradient, QPainter, QBrush, QPen, QRadialGradient,
)
from ui.styles.theme import ACCENT1, ACCENT2, TEXT_PRI, TEXT_SEC, RED


COL_BG_TOP = QColor(4, 17, 30)
COL_BG_MID = QColor(8, 24, 42)
COL_BG_BOT = QColor(10, 30, 48)
COL_GLOW = QColor(ACCENT1)
COL_GLOW2 = QColor(ACCENT2)


class LoginWindow(QWidget):
    """Secure dark-theme login screen for SentinelOS."""

    login_success = pyqtSignal()

    def __init__(
        self,
        salutation: str = "Operator",
        password_validator: Callable[[str], bool] = DEFAULT_LOGIN_VALIDATOR,
    ) -> None:
        super().__init__()
        self._password_validator = password_validator
        self.salutation = salutation
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint
        )
        self.showFullScreen()

        self._stars: List[Tuple[float, float, float, int]] = [
            (random.uniform(0, 1), random.uniform(0, 1),
             random.uniform(0.5, 2.0), random.randint(60, 160))
            for _ in range(120)
        ]
        self._pulse = 0.0
        self._pulse_timer = QTimer(self)
        self._pulse_timer.timeout.connect(self._on_pulse)
        self._pulse_timer.start(32)

        self._build_ui()
        self._fade_in()

    def _on_pulse(self) -> None:
        self._pulse = (self._pulse + 0.04) % (2 * math.pi)
        self.update()

    def _fade_in(self) -> None:
        effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(effect)
        anim = QPropertyAnimation(effect, b"opacity", self)
        anim.setDuration(650)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0.0, COL_BG_TOP)
        grad.setColorAt(0.5, COL_BG_MID)
        grad.setColorAt(1.0, COL_BG_BOT)
        p.fillRect(0, 0, w, h, QBrush(grad))

        glow = QRadialGradient(w // 2, h // 2, int(max(w, h) * 0.45))
        glow.setColorAt(0.0, QColor(0, 80, 150, 30))
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.fillRect(0, 0, w, h, QBrush(glow))

        p.setPen(Qt.PenStyle.NoPen)
        for fx, fy, r, a in self._stars:
            twinkle = int(a * (0.7 + 0.3 * math.sin(self._pulse * 2 + fx * 10)))
            p.setBrush(QBrush(QColor(200, 220, 255, twinkle)))
            p.drawEllipse(int(fx * w) - int(r), int(fy * h) - int(r),
                          int(r * 2), int(r * 2))

        title_grad = QLinearGradient(w // 2 - 180, 0, w // 2 + 180, 0)
        title_grad.setColorAt(0.0, COL_GLOW2)
        title_grad.setColorAt(1.0, COL_GLOW)
        p.setPen(QPen(QBrush(title_grad), 1))
        p.setFont(QFont("Segoe UI", 28, QFont.Weight.Bold))
        p.drawText(0, 48, w, 40, Qt.AlignmentFlag.AlignHCenter, "SentinelOS")

        p.setPen(QColor(100, 140, 180, 140))
        p.setFont(QFont("Segoe UI", 11))
        p.drawText(0, 88, w, 24, Qt.AlignmentFlag.AlignHCenter,
                   "Secure Operator Authentication")

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.setContentsMargins(0, 0, 0, 0)

        card = QFrame()
        card.setFixedSize(420, 480)
        card.setObjectName("card")
        card.setStyleSheet(f"""
            QFrame#card {{
                background: rgba(13, 20, 33, 0.92);
                border: 2px solid rgba(92, 207, 230, 0.25);
                border-radius: 16px;
            }}
            QLabel {{
                color: {TEXT_PRI};
                font-family: 'Segoe UI', Arial, sans-serif;
            }}
            QLineEdit {{
                background: rgba(255, 255, 255, 0.05);
                border: 1px solid rgba(92, 207, 230, 0.18);
                border-radius: 8px;
                color: {TEXT_PRI};
                padding: 10px 14px;
                font-size: 14px;
            }}
            QLineEdit:focus {{
                border-color: {ACCENT1};
                background: rgba(92, 207, 230, 0.10);
            }}
            QPushButton {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 {ACCENT1}, stop:1 {ACCENT2});
                color: #000;
                border: none;
                border-radius: 8px;
                padding: 12px;
                font-weight: 700;
                font-size: 14px;
            }}
            QPushButton:hover {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 {ACCENT2}, stop:1 {ACCENT1});
            }}
        """)

        cl = QVBoxLayout(card)
        cl.setContentsMargins(30, 40, 30, 40)
        cl.setSpacing(20)

        icon_lbl = QLabel("🛡️")
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_lbl.setFont(QFont("Segoe UI", 48))
        cl.addWidget(icon_lbl)

        title_lbl = QLabel(f"Welcome back, {self.salutation}")
        title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_lbl.setFont(QFont("Segoe UI", 18, QFont.Weight.Bold))
        cl.addWidget(title_lbl)

        desc_lbl = QLabel("Access Restricted to Authorised Personnel Only")
        desc_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        desc_lbl.setFont(QFont("Segoe UI", 10))
        desc_lbl.setStyleSheet(f"color: {TEXT_SEC};")
        cl.addWidget(desc_lbl)

        cl.addSpacing(10)

        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("Enter Security Key / Password")
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.returnPressed.connect(self._verify)
        cl.addWidget(self.password_input)

        self.err_lbl = QLabel("")
        self.err_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.err_lbl.setStyleSheet(f"color: {RED}; font-size: 11px;")
        cl.addWidget(self.err_lbl)

        btn = QPushButton("Decrypt & Unlock")
        btn.clicked.connect(self._verify)
        cl.addWidget(btn)

        hint = QLabel("Demo: leave blank or use  admin")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setStyleSheet(f"color: {TEXT_SEC}; font-size: 10px;")
        cl.addWidget(hint)

        root.addWidget(card)

        QTimer.singleShot(400, self.password_input.setFocus)

    def _verify(self) -> None:
        pw = self.password_input.text().strip()
        if not self._password_validator(pw):
            self.err_lbl.setText("Invalid security key. Try again or leave blank.")
            self.password_input.clear()
            self.password_input.setFocus()
            return

        self.err_lbl.setText("")
        self._pulse_timer.stop()
        self.login_success.emit()
        self.close()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.close()
            return
        super().keyPressEvent(event)
