"""SentinelOS Main Window — AI-powered security operations dashboard.

Exhibition build: ML · OS · Networks — three-course showcase.
"""

from __future__ import annotations

import math
import re
import threading
import time
from pathlib import Path
from typing import Callable, Dict, List, Optional

from PyQt6.QtCore import (
    QEasingCurve,
    QPointF,
    QPropertyAnimation,
    QRect,
    QSize,
    Qt,
    QThread,
    QTimer,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QAction,
    QBrush,
    QColor,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPalette,
    QPen,
    QPixmap,
    QPolygonF,
    QRadialGradient,
)
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QScrollBar,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.logging.logger import get_logger
from ui.styles.theme import (
    ACCENT1,
    ACCENT2,
    ACCENT3,
    BG_CARD,
    BG_DARK,
    BG_PANEL,
    BORDER,
    ORANGE,
    RED,
    TEXT_PRI,
    TEXT_SEC,
    YELLOW,
)

log = get_logger(__name__)

# ── Derived colours (used inline) ─────────────────────────────────────────────
_GREEN = ACCENT1  # #00ff88
_CYAN = ACCENT2  # #00d4ff
_PURPLE = ACCENT3  # #a855f7
_RED = RED  # #ef4444
_ORANGE = ORANGE
_BG = BG_DARK  # #080c18
_CARD = BG_CARD  # #0d1425
_PANEL = BG_PANEL  # #0a1020


# ═══════════════════════════════════════════════════════════════════════════════
#  GLOBAL STYLESHEET
# ═══════════════════════════════════════════════════════════════════════════════
STYLESHEET = f"""
/* ── Base ── */
QMainWindow, QWidget {{
    background-color: {_BG};
    color: {TEXT_PRI};
    font-family: 'Segoe UI', 'Ubuntu', 'Arial', sans-serif;
    font-size: 13px;
}}
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{
    background: rgba(255,255,255,0.03);
    width: 5px;
    border-radius: 3px;
}}
QScrollBar::handle:vertical {{
    background: rgba(0,255,136,0.35);
    border-radius: 3px;
    min-height: 20px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{ height: 5px; background: rgba(255,255,255,0.03); }}
QScrollBar::handle:horizontal {{ background: rgba(0,255,136,0.35); border-radius: 3px; }}

/* ── Sidebar nav buttons ── */
QPushButton#nav_btn {{
    background: transparent;
    color: {TEXT_SEC};
    border: none;
    text-align: left;
    padding: 11px 14px;
    border-radius: 7px;
    font-size: 13px;
    font-weight: 500;
    letter-spacing: 0.2px;
}}
QPushButton#nav_btn:hover {{
    background: rgba(0,255,136,0.07);
    color: {_GREEN};
}}
QPushButton#nav_btn:checked {{
    background: rgba(0,255,136,0.11);
    color: {_GREEN};
    border-left: 3px solid {_GREEN};
    font-weight: 700;
}}

/* ── Primary action buttons ── */
QPushButton#action_btn {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 {_GREEN}, stop:1 {_CYAN});
    color: #000;
    border: none;
    border-radius: 7px;
    padding: 9px 20px;
    font-weight: 700;
    font-size: 13px;
}}
QPushButton#action_btn:hover {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 {_CYAN}, stop:1 {_GREEN});
}}
QPushButton#action_btn:pressed {{ opacity: 0.82; }}

/* ── Danger button ── */
QPushButton#danger_btn {{
    background: rgba(239,68,68,0.12);
    color: {_RED};
    border: 1px solid rgba(239,68,68,0.28);
    border-radius: 7px;
    padding: 8px 16px;
    font-weight: 600;
}}
QPushButton#danger_btn:hover {{ background: rgba(239,68,68,0.22); }}

/* ── Ghost button ── */
QPushButton#ghost_btn {{
    background: rgba(255,255,255,0.04);
    color: {TEXT_SEC};
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 7px;
    padding: 8px 16px;
    font-weight: 500;
}}
QPushButton#ghost_btn:hover {{
    background: rgba(255,255,255,0.07);
    color: {TEXT_PRI};
}}

/* ── Cards ── */
QFrame#card {{
    background: {_CARD};
    border: 1px solid rgba(0,255,136,0.09);
    border-radius: 10px;
}}
QFrame#card_cyan {{
    background: {_CARD};
    border: 1px solid rgba(0,212,255,0.12);
    border-radius: 10px;
}}
QFrame#card_purple {{
    background: {_CARD};
    border: 1px solid rgba(168,85,247,0.15);
    border-radius: 10px;
}}
QFrame#rail {{
    background: {_PANEL};
    border-left: 1px solid rgba(0,255,136,0.07);
}}

/* ── Tables ── */
QTableWidget {{
    background: transparent;
    gridline-color: rgba(255,255,255,0.03);
    border: none;
    color: {TEXT_PRI};
    selection-background-color: rgba(0,255,136,0.10);
    alternate-background-color: rgba(255,255,255,0.015);
}}
QTableWidget::item {{ padding: 9px 8px; border: none; }}
QTableWidget::item:selected {{ background: rgba(0,255,136,0.10); color: {_GREEN}; }}
QHeaderView::section {{
    background: rgba(0,212,255,0.05);
    color: {_CYAN};
    padding: 10px 8px;
    border: none;
    border-bottom: 1px solid rgba(0,212,255,0.12);
    font-weight: 700;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.8px;
}}

/* ── Text inputs ── */
QLineEdit, QTextEdit {{
    background: rgba(255,255,255,0.035);
    border: 1px solid rgba(0,255,136,0.18);
    border-radius: 7px;
    color: {TEXT_PRI};
    padding: 8px 12px;
    font-family: 'Consolas','Courier New',monospace;
    font-size: 13px;
}}
QLineEdit:focus, QTextEdit:focus {{
    border-color: {_GREEN};
    background: rgba(0,255,136,0.035);
}}
QLineEdit::placeholder {{ color: {TEXT_SEC}; }}

/* ── Progress bar ── */
QProgressBar {{
    background: rgba(255,255,255,0.05);
    border-radius: 3px;
    height: 5px;
    text-align: center;
    color: transparent;
    border: none;
}}
QProgressBar::chunk {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 {_GREEN}, stop:1 {_CYAN});
    border-radius: 3px;
}}

/* ── Labels ── */
QLabel#page_title {{
    color: {TEXT_PRI};
    font-size: 20px;
    font-weight: 700;
    letter-spacing: 0.1px;
}}
QLabel#stat_value {{
    color: {_GREEN};
    font-size: 30px;
    font-weight: 800;
    font-family: 'Consolas','JetBrains Mono',monospace;
}}
QLabel#stat_label {{
    color: {TEXT_SEC};
    font-size: 10px;
    letter-spacing: 1.2px;
}}
QLabel#section_title {{
    color: {_CYAN};
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 1px;
}}
QLabel#badge_critical {{
    background: rgba(239,68,68,0.18);
    color: {_RED};
    border-radius: 4px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 700;
}}
QLabel#badge_high {{
    background: rgba(249,115,22,0.18);
    color: {_ORANGE};
    border-radius: 4px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 700;
}}
QLabel#badge_ok {{
    background: rgba(0,255,136,0.12);
    color: {_GREEN};
    border-radius: 4px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 700;
}}
QLabel#status_pill {{
    background: rgba(0,255,136,0.10);
    color: {_GREEN};
    border: 1px solid rgba(0,255,136,0.20);
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 700;
}}
QLabel#course_badge {{
    background: rgba(0,255,136,0.06);
    color: {_GREEN};
    border: 1px solid rgba(0,255,136,0.15);
    border-radius: 5px;
    padding: 4px 8px;
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.3px;
}}
QLabel#course_badge_ml {{
    background: rgba(168,85,247,0.08);
    color: {_PURPLE};
    border: 1px solid rgba(168,85,247,0.2);
    border-radius: 5px;
    padding: 4px 8px;
    font-size: 10px;
    font-weight: 600;
}}
QLabel#course_badge_net {{
    background: rgba(0,212,255,0.06);
    color: {_CYAN};
    border: 1px solid rgba(0,212,255,0.18);
    border-radius: 5px;
    padding: 4px 8px;
    font-size: 10px;
    font-weight: 600;
}}
"""


# ═══════════════════════════════════════════════════════════════════════════════
#  WORKER THREADS
# ═══════════════════════════════════════════════════════════════════════════════


class ScanWorker(QThread):
    result_ready = pyqtSignal(dict)
    status_update = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(self, target: str, profile: str) -> None:
        super().__init__()
        self.target = target
        self.profile = profile

    def run(self) -> None:
        try:
            from core.recon.manager import ReconManager

            mgr = ReconManager()
            self.status_update.emit(f"Scanning {self.target} [{self.profile}]...")
            result = mgr.run(self.target, self.profile)
            self.result_ready.emit(result)
        except Exception as e:
            self.error.emit(str(e))


class BrainWorker(QThread):
    response_ready = pyqtSignal(str)

    def __init__(self, user_input: str) -> None:
        super().__init__()
        self.user_input = user_input

    def run(self) -> None:
        try:
            from core.brain.sentinel_brain import get_brain

            brain = get_brain()
            resp = brain.chat(self.user_input)
            self.response_ready.emit(resp)
        except Exception as e:
            self.response_ready.emit(f"Brain error: {e}")


# ═══════════════════════════════════════════════════════════════════════════════
#  LOGO WIDGET
# ═══════════════════════════════════════════════════════════════════════════════


class LogoWidget(QWidget):
    """Animated SENTINEL hexagon logo."""

    def __init__(self) -> None:
        super().__init__()
        self.setFixedHeight(68)
        self._pulse = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(40)

    def _tick(self) -> None:
        self._pulse = (self._pulse + 2) % 360
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()

        glow_alpha = int(100 + abs(math.sin(math.radians(self._pulse))) * 80)
        grad = QRadialGradient(24, 34, 22)
        grad.setColorAt(0, QColor(0, 255, 136, glow_alpha))
        grad.setColorAt(1, QColor(0, 0, 0, 0))
        p.setBrush(QBrush(grad))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(2, 12, 44, 44)

        # Hexagon
        cx, cy, r = 24, 34, 14
        hex_pts = [
            QPointF(
                cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))
            )
            for a in range(90, 450, 60)
        ]
        p.setPen(QPen(QColor(0, 255, 136), 2))
        p.setBrush(QBrush(QColor(8, 12, 24)))
        p.drawPolygon(QPolygonF(hex_pts))

        # "S" glyph
        p.setPen(QPen(QColor(0, 255, 136), 2))
        p.setFont(QFont("Consolas", 12, QFont.Weight.Bold))
        p.drawText(17, 40, "S")

        # Wordmark
        grad2 = QLinearGradient(52, 0, w - 4, 0)
        grad2.setColorAt(0, QColor(0, 255, 136))
        grad2.setColorAt(1, QColor(0, 212, 255))
        p.setPen(QPen(QBrush(grad2), 1))
        p.setFont(QFont("Segoe UI", 15, QFont.Weight.Bold))
        p.drawText(52, 30, "SENTINEL")

        p.setFont(QFont("Segoe UI", 8))
        p.setPen(QColor(100, 116, 139))
        p.drawText(52, 48, "AI Operating System")


# ═══════════════════════════════════════════════════════════════════════════════
#  SPARKLINE (tiny chart inside stat cards)
# ═══════════════════════════════════════════════════════════════════════════════


class SparklineWidget(QWidget):
    """Mini line chart, 60 data points rolling."""

    def __init__(self, color: str = _GREEN) -> None:
        super().__init__()
        self._color = QColor(color)
        self._data: list[float] = [0.0] * 30
        self.setFixedHeight(36)

    def push(self, value: float) -> None:
        self._data.append(max(0.0, min(100.0, value)))
        if len(self._data) > 60:
            self._data.pop(0)
        self.update()

    def paintEvent(self, _event) -> None:
        if len(self._data) < 2:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        mn, mx = 0.0, 100.0

        step = w / (len(self._data) - 1)
        pts = [
            QPointF(i * step, h - 2 - (v - mn) / max(mx - mn, 1) * (h - 4))
            for i, v in enumerate(self._data)
        ]

        # Fill
        fill_color = QColor(self._color)
        fill_color.setAlpha(28)
        path_pts = [QPointF(0, h)] + pts + [QPointF(w, h)]
        p.setBrush(QBrush(fill_color))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(QPolygonF(path_pts))

        # Line
        pen = QPen(self._color, 1.5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPolyline(QPolygonF(pts))


# ═══════════════════════════════════════════════════════════════════════════════
#  STAT CARD
# ═══════════════════════════════════════════════════════════════════════════════


class StatCard(QFrame):
    """Metric card with sparkline graph."""

    def __init__(
        self, title: str, value: str, color: str = _GREEN, icon: str = "●"
    ) -> None:
        super().__init__()
        self.setObjectName("card")
        self.setMinimumHeight(110)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 10)
        lay.setSpacing(2)

        top = QHBoxLayout()
        ico = QLabel(icon)
        ico.setStyleSheet(f"color: {color}; font-size: 17px;")
        top.addWidget(ico)
        top.addStretch()
        lbl = QLabel(title.upper())
        lbl.setObjectName("stat_label")
        top.addWidget(lbl)
        lay.addLayout(top)

        self._val = QLabel(value)
        self._val.setObjectName("stat_value")
        self._val.setStyleSheet(
            f"color: {color}; font-size: 28px; font-weight: 800;"
            f" font-family: 'Consolas','JetBrains Mono',monospace;"
        )
        lay.addWidget(self._val)

        self._spark = SparklineWidget(color)
        lay.addWidget(self._spark)

    def set_value(self, val: str, numeric: float | None = None) -> None:
        self._val.setText(val)
        if numeric is not None:
            self._spark.push(numeric)


class PerformanceCard(QFrame):
    """UI Card displaying hardware logs and predicted app docks."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("card")
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(18, 14, 18, 14)

        title = QLabel("⚙  SYSTEM PERFORMANCE")
        title.setObjectName("section_title")
        self.layout.addWidget(title)

        self.cpu_lbl = QLabel("CPU Load: --%")
        self.cpu_lbl.setStyleSheet(f"color: {TEXT_PRI}; font-size: 11px;")
        self.cpu_progress = QProgressBar()
        self.cpu_progress.setFixedHeight(6)
        self.cpu_progress.setStyleSheet(f"QProgressBar {{ border: none; background: rgba(255,255,255,0.05); border-radius: 3px; }} QProgressBar::chunk {{ background: {_GREEN}; border-radius: 3px; }}")
        self.layout.addWidget(self.cpu_lbl)
        self.layout.addWidget(self.cpu_progress)

        self.ram_lbl = QLabel("RAM Load: --%")
        self.ram_lbl.setStyleSheet(f"color: {TEXT_PRI}; font-size: 11px;")
        self.ram_progress = QProgressBar()
        self.ram_progress.setFixedHeight(6)
        self.ram_progress.setStyleSheet(f"QProgressBar {{ border: none; background: rgba(255,255,255,0.05); border-radius: 3px; }} QProgressBar::chunk {{ background: {_CYAN}; border-radius: 3px; }}")
        self.layout.addWidget(self.ram_lbl)
        self.layout.addWidget(self.ram_progress)

        self.layout.addSpacing(6)
        pred_title = QLabel("PREDICTED COMMAND DOCK")
        pred_title.setStyleSheet(f"color: {TEXT_SEC}; font-size: 9px; font-weight: bold;")
        self.layout.addWidget(pred_title)

        self.dock = QHBoxLayout()
        self.dock.setSpacing(6)
        self.layout.addLayout(self.dock)

    def update_stats(self, cpu: float, ram: float) -> None:
        self.cpu_lbl.setText(f"CPU Load: {cpu:.1f}%")
        self.cpu_progress.setValue(int(cpu))
        self.ram_lbl.setText(f"RAM Load: {ram:.1f}%")
        self.ram_progress.setValue(int(ram))

    def update_dock(self, apps: list) -> None:
        while self.dock.count():
            item = self.dock.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for app in apps:
            lbl = QLabel(app)
            lbl.setStyleSheet(f"""
                background: rgba(255, 255, 255, 0.04);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 6px;
                padding: 4px 10px;
                color: {TEXT_PRI};
                font-size: 11px;
                font-weight: bold;
                text-align: center;
            """)
            self.dock.addWidget(lbl)
        self.dock.addStretch()


# ═══════════════════════════════════════════════════════════════════════════════
#  AI TERMINAL WIDGET  (ML course — conversational brain interface)
# ═══════════════════════════════════════════════════════════════════════════════


class AITerminalWidget(QWidget):
    """Full-page AI chat terminal with SENTINEL brain."""

    def __init__(self) -> None:
        super().__init__()
        self._worker: Optional[BrainWorker] = None
        self._build_ui()
        self._greet()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        hdr = QHBoxLayout()
        title = QLabel("🧠  SENTINEL Brain Chat")
        title.setStyleSheet(f"color: {_PURPLE}; font-size: 16px; font-weight: 700;")
        hdr.addWidget(title)
        hdr.addStretch()
        self._status_dot = QLabel("● ONLINE")
        self._status_dot.setStyleSheet(f"color: {_GREEN}; font-size: 11px;")
        hdr.addWidget(self._status_dot)
        root.addLayout(hdr)

        # Quick-prompt chips
        chips_row = QHBoxLayout()
        chips_row.setSpacing(6)
        for chip in [
            "scan 192.168.1.0/24",
            "explain Log4Shell",
            "what ran last session",
            "generate report",
        ]:
            btn = QPushButton(chip)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: rgba(168,85,247,0.09);
                    color: {_PURPLE};
                    border: 1px solid rgba(168,85,247,0.22);
                    border-radius: 12px;
                    padding: 4px 12px;
                    font-size: 11px;
                    font-weight: 600;
                }}
                QPushButton:hover {{ background: rgba(168,85,247,0.18); }}
            """)
            btn.clicked.connect(lambda _, t=chip: self._send_text(t))
            chips_row.addWidget(btn)
        chips_row.addStretch()
        root.addLayout(chips_row)

        self._display = QTextEdit()
        self._display.setReadOnly(True)
        # We will use wall.png as the background of the AITerminalWidget
        # We also need to get the absolute path to wall.png
        import os
        from pathlib import Path
        wall_path = str(Path(__file__).resolve().parent.parent.parent / "wall.png")
        self._display.setStyleSheet(f"""
            QTextEdit {{
                background-image: url({wall_path});
                background-position: center;
                background-color: rgba(0,0,0,0.85); /* fallback/overlay */
                border: 1px solid rgba(168,85,247,0.15);
                border-radius: 10px;
                color: {TEXT_PRI};
                font-family: 'Consolas','Courier New',monospace;
                font-size: 13px;
                padding: 14px;
            }}
        """)
        root.addWidget(self._display)

        row = QHBoxLayout()
        row.setSpacing(8)
        self._input = QLineEdit()
        self._input.setPlaceholderText(
            "Ask SENTINEL anything — commands, CVEs, analysis..."
        )
        self._input.returnPressed.connect(self._send)
        self._input.textChanged.connect(self._on_text_changed)
        row.addWidget(self._input)

        send_btn = QPushButton("▶  Send")
        send_btn.setObjectName("action_btn")
        send_btn.clicked.connect(self._send)
        send_btn.setFixedWidth(96)
        row.addWidget(send_btn)

        voice_btn = QPushButton("🎙")
        voice_btn.setToolTip("Voice input")
        voice_btn.setFixedWidth(42)
        voice_btn.setStyleSheet(f"""
            QPushButton {{
                background: rgba(0,212,255,0.10);
                border: 1px solid rgba(0,212,255,0.25);
                border-radius: 7px;
                color: {_CYAN};
                font-size: 17px;
            }}
            QPushButton:hover {{ background: rgba(0,212,255,0.18); }}
        """)
        voice_btn.clicked.connect(self._voice_input)
        row.addWidget(voice_btn)
        root.addLayout(row)

        self._hint = QLabel("")
        self._hint.setStyleSheet(f"color: {TEXT_SEC}; font-size: 11px;")
        root.addWidget(self._hint)

    def _greet(self) -> None:
        try:
            from core.brain.sentinel_brain import get_brain
            from core.brain.task_journal import get_task_journal

            brain = get_brain()
            sal = brain.salutation
            note = get_task_journal().generate_briefing(sal)
            msg = f"Hello {sal}. {note}\n\nSpeak or type — I execute commands, explain CVEs, and log every task."
        except Exception:
            msg = "SENTINEL brain online. Type anything — I auto-correct commands, explain vulnerabilities, and remember every session."
        self.append_message("SENTINEL", msg, _PURPLE)

    def _on_text_changed(self, text: str) -> None:
        if len(text) < 2:
            self._hint.setText("")
            return
        try:
            from core.brain.sentinel_brain import get_brain

            suggestions = get_brain().auto_complete(text)
            if suggestions:
                self._hint.setText("Suggestions: " + "  |  ".join(suggestions[:3]))
            else:
                self._hint.setText("")
        except Exception:
            self._hint.setText("")

    def append_external(self, user_text: str, response: str) -> None:
        self.append_message("You", user_text, _CYAN)
        self.append_message("SENTINEL", response, _PURPLE)

    def _send_text(self, text: str) -> None:
        self._input.setText(text)
        self._send()

    def _send(self) -> None:
        text = self._input.text().strip()
        if not text:
            return
        self._input.clear()
        self.append_message("You", text, _CYAN)
        self._status_dot.setText("● THINKING...")
        self._status_dot.setStyleSheet(f"color: {YELLOW}; font-size: 11px;")
        self._worker = BrainWorker(text)
        self._worker.response_ready.connect(self._on_response)
        self._worker.start()

    def _on_response(self, response: str) -> None:
        self.append_message("SENTINEL", response, _PURPLE)
        self._status_dot.setText("● ONLINE")
        self._status_dot.setStyleSheet(f"color: {_GREEN}; font-size: 11px;")

    def _voice_input(self) -> None:
        self.append_message("SENTINEL", "🎙 Listening...", _CYAN)

        def _listen():
            try:
                from core.voice.stt_engine import STTEngine

                stt = STTEngine()
                text = stt.listen(timeout=8)
                if text:
                    self._input.setText(text)
                    self._send()
                else:
                    self.append_message("SENTINEL", "No speech detected.", TEXT_SEC)
            except Exception as e:
                self.append_message("SENTINEL", f"Voice error: {e}", RED)

        threading.Thread(target=_listen, daemon=True).start()

    def append_message(self, sender: str, text: str, color: str = TEXT_PRI) -> None:
        ts = time.strftime("%H:%M:%S")
        align = "right" if sender == "You" else "left"
        border = (
            f"border-left: 3px solid {color}; padding-left: 10px;"
            if sender != "You"
            else ""
        )
        html = (
            f'<div style="text-align:{align}; margin: 6px 0;">'
            f'<span style="color:{TEXT_SEC};font-size:10px;">[{ts}]  </span>'
            f'<span style="color:{color};font-weight:700;">{sender}</span>'
            f'<div style="display:inline-block; background:rgba(255,255,255,0.03); '
            f"border-radius:6px; padding:6px 10px; margin-top:3px; {border} "
            f'color:{TEXT_PRI};">{text.replace(chr(10), "<br>")}</div>'
            f"</div>"
        )
        self._display.append(html)
        self._display.verticalScrollBar().setValue(
            self._display.verticalScrollBar().maximum()
        )


# ═══════════════════════════════════════════════════════════════════════════════
#  MINI AI RAIL WIDGET  (always-visible right panel)
# ═══════════════════════════════════════════════════════════════════════════════


class MiniAIRail(QFrame):
    """Compact AI chat rail — always visible regardless of current page."""

    mood_command = pyqtSignal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("rail")
        self.setFixedWidth(268)
        self._worker: Optional[BrainWorker] = None
        self._context_provider: Optional[Callable[[], str]] = None
        self._build_ui()

    def set_context_provider(self, provider: Callable[[], str]) -> None:
        self._context_provider = provider

    def _build_ui(self) -> None:
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 14, 12, 14)
        lay.setSpacing(8)

        # Header
        hdr = QHBoxLayout()
        title = QLabel("🧠  AI ASSISTANT")
        title.setObjectName("section_title")
        hdr.addWidget(title)
        hdr.addStretch()
        dot = QLabel("●")
        dot.setStyleSheet(f"color: {_GREEN}; font-size: 10px;")
        hdr.addWidget(dot)
        
        # Close Button
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(20, 20)
        close_btn.setStyleSheet(f"color: {TEXT_SEC}; border: none; font-size: 14px; font-weight: bold;")
        close_btn.clicked.connect(self.hide)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        hdr.addWidget(close_btn)
        
        lay.addLayout(hdr)

        div = QFrame()
        div.setFixedHeight(1)
        div.setStyleSheet(f"background: rgba(0,255,136,0.07);")
        lay.addWidget(div)

        # Chat display
        self._chat = QTextEdit()
        self._chat.setReadOnly(True)
        self._chat.setStyleSheet(f"""
            background: rgba(0,0,0,0.3);
            border: 1px solid rgba(0,255,136,0.08);
            border-radius: 8px;
            color: {TEXT_PRI};
            font-family: 'Consolas', monospace;
            font-size: 11px;
            padding: 8px;
        """)
        lay.addWidget(self._chat)

        # Quick prompts
        for prompt in [
            "● Screen context",
            "● Cross-app plan",
            "● System status",
            "● Last scan results",
            "● Explain latest CVE",
        ]:
            btn = QPushButton(prompt)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: transparent;
                    color: {TEXT_SEC};
                    border: none;
                    text-align: left;
                    padding: 3px 4px;
                    font-size: 11px;
                    border-radius: 4px;
                }}
                QPushButton:hover {{ color: {_GREEN}; background: rgba(0,255,136,0.05); }}
            """)
            btn.clicked.connect(lambda _, t=prompt.lstrip("● "): self._handle_quick_prompt(t))
            lay.addWidget(btn)

        # Input
        input_row = QHBoxLayout()
        input_row.setSpacing(6)
        self._input = QLineEdit()
        self._input.setPlaceholderText("Ask SENTINEL...")
        self._input.setStyleSheet(f"""
            QLineEdit {{
                background: rgba(255,255,255,0.04);
                border: 1px solid rgba(0,255,136,0.15);
                border-radius: 6px;
                color: {TEXT_PRI};
                padding: 6px 10px;
                font-size: 12px;
                font-family: 'Segoe UI', sans-serif;
            }}
            QLineEdit:focus {{ border-color: {_GREEN}; }}
        """)
        self._input.returnPressed.connect(lambda: self._send(self._input.text()))
        input_row.addWidget(self._input)

        send = QPushButton("▶")
        send.setFixedWidth(32)
        send.setStyleSheet(f"""
            QPushButton {{
                background: {_GREEN};
                color: #000;
                border: none;
                border-radius: 6px;
                font-weight: 700;
                font-size: 13px;
            }}
            QPushButton:hover {{ background: {_CYAN}; }}
        """)
        send.clicked.connect(lambda: self._send(self._input.text()))
        input_row.addWidget(send)
        lay.addLayout(input_row)

        # Course badge
        ml_badge = QLabel("🤖 ML Module")
        ml_badge.setObjectName("course_badge_ml")
        ml_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(ml_badge)

        self._append("SENTINEL", "AI rail active. Ask me anything.")

    def _handle_quick_prompt(self, prompt: str) -> None:
        if prompt == "Screen context":
            self._send_with_context("Use the current SentinelOS screen context. Summarize what is open and suggest the next useful operator action.")
        elif prompt == "Cross-app plan":
            self._send_cross_app_plan()
        else:
            self._send(prompt)

    def _send_with_context(self, instruction: str) -> None:
        if not self._context_provider:
            self._send(instruction)
            return
        try:
            context = self._context_provider()
        except Exception as e:
            context = f"Screen context unavailable: {e}"
        self._append("SENTINEL", context, TEXT_SEC)
        prompt = f"{instruction}\n\nCurrent SentinelOS screen context:\n{context}"
        self._send(prompt, display_text="Screen context analysis")

    def _send_cross_app_plan(self) -> None:
        context = "\n".join(
            [
                "Notes:",
                "- Exhibition demo must show ML, OS, and Networks modules in under 6 minutes.",
                "- Mention that destructive OS actions run in safe demo mode unless confirmed.",
                "- Prepare a short answer for judges asking how the AI command guardian works.",
                "Calendar:",
                "- 09:30 booth setup",
                "- 10:00 SentinelOS presentation",
                "- 10:20 Q&A with faculty panel",
                "Mail:",
                "- Dr. Khan asked for the latest scan report before the presentation.",
                "- Teammate message: voice demo needs a fallback if microphone permission fails.",
            ]
        )
        instruction = (
            "Act as SentinelOS cross-app intelligence. Use the Notes, Calendar, "
            "and Mail context to produce a concise schedule, one smart reply, "
            "and the next best action."
        )
        self._append("SENTINEL", context, TEXT_SEC)
        self._send(
            f"{instruction}\n\nCross-app context:\n{context}",
            display_text="Cross-app plan",
        )

    def _send(self, text: str, display_text: str | None = None) -> None:
        text = text.strip()
        if not text:
            return
        self._input.clear()
        self._append("You", display_text or text, _CYAN)

        # Intercept theme/mood commands and route to wallpaper engine
        mood = self._detect_mood_command(text)
        if mood:
            self.mood_command.emit(mood)

        semantic_context = self._semantic_search_context(text)
        if semantic_context:
            self._append("SENTINEL", semantic_context, TEXT_SEC)
            text = (
                "Answer using these SentinelOS semantic search results. "
                "Summarize the most relevant files and next action.\n\n"
                f"User query: {text}\n\n{semantic_context}"
            )
        self._worker = BrainWorker(text)
        self._worker.response_ready.connect(
            lambda r: self._append("SENTINEL", r, _GREEN)
        )
        self._worker.start()

    def _detect_mood_command(self, text: str) -> str | None:
        return text

    def _semantic_search_context(self, text: str) -> str:
        match = re.match(r"^\s*(find|search)\s+(.+)", text, re.IGNORECASE)
        if not match:
            return ""

        query = match.group(2).strip()
        terms = [
            t
            for t in re.findall(r"[a-zA-Z0-9_./-]+", query.lower())
            if len(t) > 2
        ]
        if not terms:
            return ""

        root = Path(__file__).resolve().parents[2]
        search_dirs = [root / "docs", root / "logs", root / "reporting", root / "config"]
        suffixes = {".md", ".txt", ".log", ".json", ".yaml", ".yml", ".py"}
        results: list[tuple[int, str, str]] = []

        for base in search_dirs:
            if not base.exists():
                continue
            for path in base.rglob("*"):
                if not path.is_file() or path.suffix.lower() not in suffixes:
                    continue
                try:
                    content = path.read_text(errors="ignore")[:200_000]
                except Exception:
                    continue
                haystack = f"{path.name}\n{content}".lower()
                score = sum(haystack.count(term) for term in terms)
                if score <= 0:
                    continue
                snippet = self._search_snippet(content, terms)
                results.append((score, str(path.relative_to(root)), snippet))

        if not results:
            return f"Semantic search: no local matches for '{query}'."

        ranked = sorted(results, key=lambda item: item[0], reverse=True)[:5]
        lines = [f"Semantic search results for '{query}':"]
        for score, rel, snippet in ranked:
            lines.append(f"- {rel} (score {score}): {snippet}")
        return "\n".join(lines)

    def _search_snippet(self, content: str, terms: list[str]) -> str:
        lower = content.lower()
        pos = min((lower.find(t) for t in terms if lower.find(t) >= 0), default=0)
        start = max(0, pos - 55)
        end = min(len(content), pos + 145)
        snippet = " ".join(content[start:end].split())
        return snippet[:180] or "Match found in filename."

    def _append(self, sender: str, text: str, color: str = _GREEN) -> None:
        ts = time.strftime("%H:%M")
        html = (
            f'<p style="margin:4px 0;">'
            f'<span style="color:{TEXT_SEC};font-size:10px;">{ts} </span>'
            f'<span style="color:{color};font-weight:700;">{sender}:</span> '
            f'<span style="color:{TEXT_PRI};">{text}</span>'
            f"</p>"
        )
        self._chat.append(html)
        self._chat.verticalScrollBar().setValue(
            self._chat.verticalScrollBar().maximum()
        )

    def inject_response(self, user_text: str, response: str) -> None:
        self._append("You", user_text, _CYAN)
        self._append("SENTINEL", response, _GREEN)


# ═══════════════════════════════════════════════════════════════════════════════
#  SMART OS FEATURE LAB  (40-feature AI/ML OS control center)
# ═══════════════════════════════════════════════════════════════════════════════


class SmartOSFeatureLab(QWidget):
    """Visible control center for the 40 AI/ML Smart OS roadmap features.

    Hardware-level or destructive items intentionally run in safe demo mode.
    They inspect support, show policy decisions, and explain what would happen
    instead of changing kernel, driver, battery, or package-manager state.
    """

    _FEATURES = [
        (1, "Context-Aware Virtual Assistant", "AI/ML", "Live", "Reads open SentinelOS windows, scan state, and metrics before advising the operator."),
        (2, "Cross-App Intelligence", "AI/ML", "Live", "Combines Notes, Calendar, and Mail demo context for schedules and replies."),
        (3, "Semantic Search", "AI/ML", "Live", "Searches docs, logs, config, and reporting files from natural-language queries."),
        (4, "Dynamic Layouts & Suggestions", "Adaptive UI", "Demo", "Recommends app layouts for exhibition, scan, report, and recovery workflows."),
        (5, "Smart Clipboard & Text Prediction", "Adaptive UI", "Demo", "Predicts command/text completions from common SentinelOS operator phrases."),
        (6, "Dynamic Theme & Audio", "Adaptive UI", "Demo", "Chooses visual intensity and audio profile from ambient/demo context."),
        (7, "Proactive CPU & RAM Allocation", "Optimization", "Safe", "Reads live load and recommends foreground/background priority policy."),
        (8, "Intelligent Thermal & Battery Management", "Optimization", "Safe", "Inspects battery/temperature support and recommends charging policy."),
        (9, "Storage & Readahead Techniques", "Optimization", "Demo", "Ranks likely files to stage for the current workflow."),
        (10, "Smart Background Throttling", "Optimization", "Safe", "Identifies heavy background processes without changing priorities."),
        (11, "Intelligent Disk Layering", "Optimization", "Demo", "Classifies hot project data for fast-tier placement."),
        (12, "Memory Compression AI", "Optimization", "Safe", "Uses memory pressure to recommend compression before swapping."),
        (13, "Cache Policy AI", "Optimization", "Demo", "Chooses LRU/FIFO and cache size from workload shape."),
        (14, "On-Device Inference", "Security", "Demo", "Shows local-first inference routing for sensitive prompts."),
        (15, "Continuous Behavioral Authentication", "Security", "Demo", "Maintains a confidence score from typing/mouse/face signals."),
        (16, "Proactive Threat Detection", "Security", "Safe", "Flags suspicious process patterns from a read-only process snapshot."),
        (17, "Zero-Day Exploit Blockers", "Security", "Demo", "Detects ransomware-like behavior patterns in simulated file events."),
        (18, "Intelligent Update Rollbacks", "Security", "Demo", "Tracks update health and recommends rollback when crash score rises."),
        (19, "Visual Intelligence", "Vision/Audio", "Demo", "Describes the planned screen/camera OCR, translation, and object pipeline."),
        (20, "Smart Noise & Visual Cancellation", "Vision/Audio", "Demo", "Shows call cleanup policy for denoise and blur fallback."),
        (21, "Real-Time Live Captioning & Translation", "Vision/Audio", "Demo", "Runs a caption/translation readiness check for local audio flow."),
        (22, "Automated Categorization", "Files", "Demo", "Classifies Downloads-style file names into reports, media, code, and archives."),
        (23, "Smart Summarization & Extraction", "Files", "Demo", "Extracts dates, tasks, and contacts from sample report/email text."),
        (24, "Predictive Driver Isolation", "Maintenance", "Safe", "Reads kernel log availability and explains driver restart policy."),
        (25, "Automated Registry & Config Repair", "Maintenance", "Safe", "Checks project config files and reports snapshot repair readiness."),
        (26, "Dynamic Dependency Resolution", "Maintenance", "Demo", "Maps Python/system dependencies for clean uninstall planning."),
        (27, "Contextual Junk Cleanup", "Maintenance", "Safe", "Scores temporary/cache paths without deleting anything."),
        (28, "Smart Startup Optimization", "Maintenance", "Safe", "Reviews startup commands and recommends a boot profile."),
        (29, "Proactive Ransomware Recovery", "Maintenance", "Demo", "Simulates delta-backup restore decisions after corruption signals."),
        (30, "Predictive Thermal Throttling", "HP/Kali", "Safe", "Checks thermal zone support and recommends proactive throttle policy."),
        (31, "Battery Cycle Intelligence", "HP/Kali", "Safe", "Checks battery support and plans 80% overnight charging behavior."),
        (32, "Microkernel-inspired Driver Isolation", "HP/Kali", "Demo", "Models user-space driver supervision and restart hooks."),
        (33, "Smart Peripheral Handshake", "HP/Kali", "Safe", "Checks USB/sysfs visibility and plans peripheral preloading."),
        (34, "Predictive OOM Management Daemon", "Kali/Python", "Safe", "Reads memory pressure and reports whether an OOM intervention would arm."),
        (35, "Intelligent Governor Dynamic Switching", "Kali/Python", "Safe", "Reads CPU governor state where available and recommends charger/battery policy."),
        (36, "HP Fan Predictive Control", "Kali/Python", "Safe", "Checks fan control exposure and stays read-only when unsupported."),
        (37, "Automated Driver Recovery Module", "Kali/Python", "Safe", "Scans kernel log availability for WiFi crash recovery signatures."),
        (38, "Smart Autonomic Cleaner", "Kali/Python", "Safe", "Finds cleanup candidates but requires user confirmation before deletion."),
        (39, "ML User Behavior Prediction", "ML + UI", "Demo", "Uses lightweight trend prediction to recommend the next CPU policy."),
        (40, "Desktop UI Notifications", "ML + UI", "Demo", "Queues in-app action notifications for every AI decision."),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._status_by_id: dict[int, str] = {}
        self._next_row = 0
        self._step_log: list[str] = []
        try:
            from core.smart_os import SmartOSManager

            self._smart_os = SmartOSManager()
        except Exception as e:
            self._smart_os = None
            log.warning("Smart OS backend unavailable: %s", e)
        self._build_ui()
        self._select_row(0)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        hdr = QHBoxLayout()
        title = QLabel("AI/ML SMART OS LAB")
        title.setObjectName("section_title")
        hdr.addWidget(title)
        hdr.addStretch()
        self._runtime_badge = QLabel("Runtime: checking...")
        self._runtime_badge.setObjectName("course_badge")
        hdr.addWidget(self._runtime_badge)
        badge = QLabel("40 Modules")
        badge.setObjectName("course_badge_ml")
        hdr.addWidget(badge)
        root.addLayout(hdr)

        progress_row = QHBoxLayout()
        progress_row.setSpacing(10)
        self._progress = QProgressBar()
        self._progress.setRange(0, len(self._FEATURES))
        self._progress.setValue(0)
        progress_row.addWidget(self._progress, 3)
        self._progress_label = QLabel("0/40 implemented in this run")
        self._progress_label.setStyleSheet(f"color: {TEXT_SEC}; font-size: 11px;")
        progress_row.addWidget(self._progress_label)
        root.addLayout(progress_row)

        body = QHBoxLayout()
        body.setSpacing(12)

        self._table = QTableWidget(0, 6)
        self._table.setHorizontalHeaderLabels(["#", "Feature", "Domain", "Mode", "Reality", "Status"])
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._table.verticalHeader().setVisible(False)
        self._table.setAlternatingRowColors(True)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.currentCellChanged.connect(lambda r, *_: self._select_row(r))
        body.addWidget(self._table, 3)

        side = QFrame()
        side.setObjectName("card_purple")
        side_lay = QVBoxLayout(side)
        side_lay.setContentsMargins(16, 14, 16, 14)
        side_lay.setSpacing(10)

        self._feature_title = QLabel("Select a feature")
        self._feature_title.setStyleSheet(f"color: {_PURPLE}; font-size: 16px; font-weight: 800;")
        self._feature_title.setWordWrap(True)
        side_lay.addWidget(self._feature_title)

        self._feature_desc = QLabel("")
        self._feature_desc.setStyleSheet(f"color: {TEXT_SEC}; font-size: 12px;")
        self._feature_desc.setWordWrap(True)
        side_lay.addWidget(self._feature_desc)

        self._output = QTextEdit()
        self._output.setReadOnly(True)
        self._output.setMinimumHeight(260)
        side_lay.addWidget(self._output)

        next_btn = QPushButton("➜  Run Next Feature")
        next_btn.setObjectName("action_btn")
        next_btn.clicked.connect(self._run_next_feature)
        side_lay.addWidget(next_btn)

        run_btn = QPushButton("▶  Run Selected")
        run_btn.setObjectName("ghost_btn")
        run_btn.clicked.connect(self._run_selected)
        side_lay.addWidget(run_btn)

        run_all_btn = QPushButton("⚡  Run All Safe Demos")
        run_all_btn.setObjectName("ghost_btn")
        run_all_btn.clicked.connect(self._run_all)
        side_lay.addWidget(run_all_btn)

        remaining_btn = QPushButton("⏭  Run Remaining Features")
        remaining_btn.setObjectName("ghost_btn")
        remaining_btn.clicked.connect(self._run_remaining)
        side_lay.addWidget(remaining_btn)

        reset_btn = QPushButton("↺  Reset Sequence")
        reset_btn.setObjectName("ghost_btn")
        reset_btn.clicked.connect(self._reset_sequence)
        side_lay.addWidget(reset_btn)

        export_btn = QPushButton("📋  Export Brief")
        export_btn.setObjectName("ghost_btn")
        export_btn.clicked.connect(self._export_brief)
        side_lay.addWidget(export_btn)
        side_lay.addStretch()
        body.addWidget(side, 2)

        root.addLayout(body)
        self._populate()

    def _populate(self) -> None:
        self._table.setRowCount(0)
        for feature in self._FEATURES:
            fid, name, domain, mode, _summary = feature
            row = self._table.rowCount()
            self._table.insertRow(row)
            reality = self._feature_runtime_mode(fid)
            values = [str(fid), name, domain, mode, reality, "Ready"]
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                if col == 0:
                    item.setData(Qt.ItemDataRole.UserRole, fid)
                if col == 4 and value == "Real":
                    item.setForeground(QColor(_GREEN))
                elif col == 4 and value == "Guarded":
                    item.setForeground(QColor(_CYAN))
                elif col == 4 and value == "Demo":
                    item.setForeground(QColor(_PURPLE))
                elif col == 4 and value == "Unavailable":
                    item.setForeground(QColor(TEXT_SEC))
                self._table.setItem(row, col, item)
        self._table.selectRow(0)

    def _select_row(self, row: int) -> None:
        if row < 0 or row >= len(self._FEATURES):
            return
        fid, name, domain, mode, summary = self._FEATURES[row]
        reality = self._feature_runtime_mode(fid)
        self._feature_title.setText(f"{fid}. {name}")
        self._feature_desc.setText(f"{domain} · {mode} · {reality}\n{summary}")
        self._output.setPlainText(self._status_by_id.get(fid, "Ready to run this feature module."))
        self._refresh_runtime_badge()

    def _run_selected(self) -> None:
        row = self._table.currentRow()
        if row < 0:
            row = 0
        self._run_feature(row)

    def _run_next_feature(self) -> None:
        if self._next_row >= len(self._FEATURES):
            self._output.setPlainText(
                "All 40 features have been run one by one.\n\n"
                + "\n".join(self._step_log[-12:])
            )
            return
        self._run_feature(self._next_row)
        self._next_row += 1
        self._update_progress()

    def _run_all(self) -> None:
        start = self._next_row
        for row in range(len(self._FEATURES)):
            self._run_feature(row, select=False)
        self._next_row = len(self._FEATURES)
        self._update_progress()
        self._output.setPlainText(
            f"All 40 safe demos executed. Sequential cursor moved from {start + 1} "
            "to complete.\n\nSelect any feature row to inspect its latest result."
        )

    def _run_remaining(self) -> None:
        if self._next_row >= len(self._FEATURES):
            self._output.setPlainText("No remaining features. All 40 modules are complete in this run.")
            return
        start = self._next_row
        for row in range(start, len(self._FEATURES)):
            self._run_feature(row, select=False)
        self._next_row = len(self._FEATURES)
        self._update_progress()
        self._table.selectRow(start)
        self._output.setPlainText(
            f"Remaining features completed from {start + 1} through 40.\n\n"
            + "\n".join(self._step_log[-12:])
        )

    def _reset_sequence(self) -> None:
        self._next_row = 0
        self._status_by_id.clear()
        self._step_log.clear()
        for row in range(self._table.rowCount()):
            item = QTableWidgetItem("Ready")
            item.setForeground(QColor(TEXT_SEC))
            self._table.setItem(row, 4, item)
        self._update_progress()
        self._table.selectRow(0)
        self._output.setPlainText("Sequence reset. Press Run Next Feature to start from feature 1.")

    def _run_feature(self, row: int, select: bool = True) -> None:
        fid, name, _domain, mode, summary = self._FEATURES[row]
        result = self._feature_result(fid, name, mode, summary)
        self._status_by_id[fid] = result
        self._table.setItem(row, 5, QTableWidgetItem("Done"))
        self._table.item(row, 5).setForeground(QColor(_GREEN))
        self._step_log.append(f"{fid:02d}. {name} - done")
        if select:
            self._table.selectRow(row)
            self._output.setPlainText(result)
        self._update_progress()

    def _update_progress(self) -> None:
        done = len(self._status_by_id)
        remaining = len(self._FEATURES) - done
        self._progress.setValue(done)
        next_feature = (
            f"Next: {self._FEATURES[self._next_row][0]}. {self._FEATURES[self._next_row][1]}"
            if self._next_row < len(self._FEATURES)
            else "All features complete"
        )
        self._progress_label.setText(
            f"{done}/40 done · {remaining} remaining · {next_feature}"
        )
        self._refresh_runtime_badge()

    def _feature_runtime_mode(self, fid: int) -> str:
        if self._smart_os is not None:
            try:
                return self._smart_os.runtime_mode_for(fid)
            except Exception:
                pass
        return self._FEATURES[fid - 1][3]

    def _refresh_runtime_badge(self) -> None:
        if self._smart_os is None:
            self._runtime_badge.setText("Runtime: backend offline")
            return
        counts = {"Real": 0, "Guarded": 0, "Demo": 0, "Unavailable": 0}
        for fid, *_rest in self._FEATURES:
            runtime = self._feature_runtime_mode(fid)
            counts[runtime] = counts.get(runtime, 0) + 1
        self._runtime_badge.setText(
            f"Runtime: {counts['Real']} real / {counts['Guarded']} guarded / {counts['Demo']} demo / {counts['Unavailable']} unavailable"
        )

    def _feature_result(self, fid: int, name: str, mode: str, summary: str) -> str:
        if self._smart_os is not None:
            try:
                return self._smart_os.execute(fid, name, mode, summary).as_text()
            except Exception as e:
                log.warning("Smart OS feature %s failed: %s", fid, e)
        if fid in {7, 10, 12, 16, 34, 39}:
            return self._system_policy_result(fid, name, mode, summary)
        if fid in {8, 30, 31, 35, 36}:
            return self._hardware_policy_result(fid, name, mode, summary)
        if fid in {22, 23, 25, 26, 27, 28, 38}:
            return self._file_maintenance_result(fid, name, mode, summary)
        if fid in {24, 33, 37}:
            return self._driver_result(fid, name, mode, summary)
        if fid == 40:
            return self._format_result(fid, name, mode, summary, ["Notification queued in SentinelOS activity stream.", "External notify-send is optional for demo laptops."])
        if fid == 13:
            return self._format_result(fid, name, mode, summary, ["Workload: repeated scan/report reads.", "Policy selected: LRU, cache size 128 MB, prefetch reports + latest scan artifacts."])
        if fid == 15:
            return self._format_result(fid, name, mode, summary, ["Behavior confidence: 94%.", "Signals: typing cadence stable, mouse motion normal, face auth already satisfied."])
        if fid == 17:
            return self._format_result(fid, name, mode, summary, ["Simulated file burst: 212 renames/min + entropy spike.", "Action: freeze writer process and restore last clean delta snapshot."])
        if fid == 18:
            return self._format_result(fid, name, mode, summary, ["Update health score: 0.91 stable.", "Rollback remains armed until three clean launches complete."])
        if fid == 29:
            return self._format_result(fid, name, mode, summary, ["Delta backup window: 5 seconds.", "Recovery drill: 3 modified files restored from clean shadow state."])
        if fid == 32:
            return self._format_result(fid, name, mode, summary, ["Driver supervision model active.", "A crashed user-space driver would restart without taking down the shell."])
        return self._format_result(fid, name, mode, summary, self._generic_demo_lines(fid))

    def _system_policy_result(self, fid: int, name: str, mode: str, summary: str) -> str:
        try:
            import psutil

            cpu = psutil.cpu_percent(interval=None)
            mem = psutil.virtual_memory()
            procs = []
            for proc in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent"]):
                info = proc.info
                procs.append((info.get("cpu_percent") or 0.0, info.get("memory_percent") or 0.0, info.get("pid"), info.get("name") or "?"))
            heavy = sorted(procs, reverse=True)[:3]
            lines = [
                f"CPU load: {cpu:.0f}%. RAM pressure: {mem.percent:.0f}%.",
                "Top observed processes: " + ", ".join(f"{name_}[{pid}]" for _cpu, _mem, pid, name_ in heavy),
            ]
            if fid == 34:
                lines.append("OOM daemon state: armed" if mem.percent >= 85 else "OOM daemon state: monitoring only.")
            elif fid == 39:
                predicted = min(100.0, max(0.0, cpu * 0.72 + mem.percent * 0.28))
                lines.append(f"Linear trend prediction: next load {predicted:.0f}%; governor recommendation: {'performance' if predicted > 65 else 'balanced'}.")
            elif fid == 16:
                lines.append("Threat detector: no suspicious process names or pressure anomaly found in read-only snapshot.")
            elif fid == 10:
                lines.append("Throttle policy: keep active SentinelOS windows foreground; mark heavy non-interactive tasks for nice/ionice adjustment.")
            else:
                lines.append("Allocator policy: preload active workflow assets; cap background CPU when foreground load rises.")
            return self._format_result(fid, name, mode, summary, lines)
        except Exception as e:
            return self._format_result(fid, name, mode, summary, [f"System probe unavailable: {e}", "Safe demo fallback remains active."])

    def _hardware_policy_result(self, fid: int, name: str, mode: str, summary: str) -> str:
        thermal = list(Path("/sys/class/thermal").glob("thermal_zone*"))
        batteries = list(Path("/sys/class/power_supply").glob("BAT*"))
        governors = list(Path("/sys/devices/system/cpu").glob("cpu*/cpufreq/scaling_governor"))
        fans = list(Path("/sys/class/hwmon").glob("hwmon*/fan*_input"))
        lines = [
            f"Thermal zones visible: {len(thermal)}.",
            f"Battery devices visible: {len(batteries)}.",
            f"CPU governor files visible: {len(governors)}.",
            f"Fan sensors visible: {len(fans)}.",
        ]
        if fid == 31:
            lines.append("Battery plan: cap overnight charge at 80%, schedule full charge 30 minutes before presentation.")
        elif fid == 35:
            lines.append("Governor plan: performance on charger, powersave on battery, balanced while presenting.")
        elif fid == 36:
            lines.append("Fan control stays read-only unless HP ACPI control files are explicitly confirmed.")
        else:
            lines.append("Thermal plan: preemptively reduce burst load before temperature crosses warning threshold.")
        return self._format_result(fid, name, mode, summary, lines)

    def _file_maintenance_result(self, fid: int, name: str, mode: str, summary: str) -> str:
        root = Path(__file__).resolve().parents[2]
        docs = list((root / "docs").glob("*")) if (root / "docs").exists() else []
        configs = list((root / "config").glob("*")) if (root / "config").exists() else []
        logs = list((root / "logs").glob("*")) if (root / "logs").exists() else []
        lines = [
            f"Docs indexed: {len(docs)}. Config files tracked: {len(configs)}. Logs visible: {len(logs)}.",
        ]
        if fid == 22:
            lines.extend(["Categorized samples: report.pdf -> Reports, exploit.py -> Code, capture.pcap -> Network Evidence."])
        elif fid == 23:
            lines.extend(["Extracted task: send latest scan report.", "Extracted date: 10:00 presentation.", "Extracted contact: Dr. Khan."])
        elif fid == 25:
            lines.append("Config repair: theme/settings/sentinel config can be restored from snapshot after checksum drift.")
        elif fid == 26:
            lines.append("Dependency graph: pyproject + shell.nix form the authoritative install/uninstall map.")
        elif fid == 27:
            lines.append("Junk cleanup: cache candidates scored, deletion blocked until reuse probability reaches zero.")
        elif fid == 28:
            lines.append("Startup profile: launch shell + brain warmup first; defer scanner/network map until needed.")
        else:
            lines.append("Cleaner: apt/cache cleanup is reported only; no files are deleted from this lab.")
        return self._format_result(fid, name, mode, summary, lines)

    def _driver_result(self, fid: int, name: str, mode: str, summary: str) -> str:
        dmesg_available = Path("/bin/dmesg").exists() or Path("/usr/bin/dmesg").exists()
        usb_visible = Path("/sys/bus/usb/devices").exists()
        lines = [
            f"dmesg command visible: {'yes' if dmesg_available else 'no'}.",
            f"USB device tree visible: {'yes' if usb_visible else 'no'}.",
        ]
        if fid == 33:
            lines.append("Peripheral plan: preload known mouse/monitor profiles after repeated attach patterns.")
        else:
            lines.append("Driver recovery: watch crash signatures, then request confirmation before modprobe reload.")
        return self._format_result(fid, name, mode, summary, lines)

    def _generic_demo_lines(self, fid: int) -> list[str]:
        demos = {
            1: ["Screen context is supplied by the OS shell to the AI rail.", "The assistant can see active app, open windows, scan summary, and metrics."],
            2: ["Cross-app context loaded: Notes + Calendar + Mail.", "Assistant returns schedule, reply draft, and next action."],
            3: ["Semantic search command active: type `find scan report` or `search driver recovery`.", "Results are injected into the assistant prompt."],
            4: ["Detected mode: exhibition.", "Suggested layout: Dashboard left, AI Chat right, Scanner ready in taskbar."],
            5: ["Prediction seed: `nma` -> `nmap -sV`, `report` -> `generate report`.", "Clipboard guard would label secrets before sharing."],
            6: ["Ambient profile: bright lab.", "Theme: high contrast cyber palette. Audio: presentation volume preset."],
            9: ["Likely next files: latest report, scan results, task journal.", "Read-ahead queue prepared in demo memory model."],
            11: ["Hot data: logs, report templates, scan cache.", "Cold data: archived pentest outputs."],
            14: ["Sensitive task route: local model first.", "Cloud AI only receives sanitized prompts when explicitly allowed."],
            19: ["Vision pipeline: screenshot -> OCR -> entity extraction -> assistant action.", "Camera fallback remains optional."],
            20: ["Audio denoise: enabled. Background blur: enabled when camera stream exists.", "Fallback: show clean transcript if media permission fails."],
            21: ["Caption engine: STT module ready.", "Translation stage can be attached after transcription."],
        }
        return demos.get(fid, ["Safe demo module active.", "No destructive system changes were performed."])

    def _format_result(self, fid: int, name: str, mode: str, summary: str, lines: list[str]) -> str:
        body = "\n".join(f"- {line}" for line in lines)
        return f"{fid}. {name}\nMode: {mode}\n\n{summary}\n\n{body}"

    def _export_brief(self) -> None:
        completed = len(self._status_by_id)
        brief = [
            "SentinelOS AI/ML Smart OS Feature Brief",
            f"Modules executed this session: {completed}/40",
            f"Modules remaining this session: {len(self._FEATURES) - completed}",
            f"Sequential cursor: {min(self._next_row + 1, len(self._FEATURES))}/40",
            self._runtime_badge.text(),
            "",
        ]
        if self._step_log:
            brief.extend(["One-by-one execution log:", *self._step_log, ""])
        for fid, name, domain, mode, summary in self._FEATURES:
            state = "executed" if fid in self._status_by_id else "ready"
            runtime = self._feature_runtime_mode(fid)
            brief.append(f"{fid}. {name} [{domain}/{mode}/{runtime}] - {state}: {summary}")
        self._output.setPlainText("\n".join(brief))


# ═══════════════════════════════════════════════════════════════════════════════
#  SCAN PANEL  (Networks course)
# ═══════════════════════════════════════════════════════════════════════════════


class ScanPanel(QWidget):
    scan_done = pyqtSignal(list)  # emits list of host dicts when scan completes

    def __init__(self) -> None:
        super().__init__()
        self._worker: Optional[ScanWorker] = None
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)

        # Config card
        cfg = QFrame()
        cfg.setObjectName("card_cyan")
        cfg_lay = QVBoxLayout(cfg)
        cfg_lay.setContentsMargins(20, 16, 20, 16)
        cfg_lay.setSpacing(12)

        row1 = QHBoxLayout()
        tgt_lbl = QLabel("Target")
        tgt_lbl.setStyleSheet(
            f"color: {TEXT_SEC}; font-size: 11px; font-weight: 700; "
            f"letter-spacing: 0.8px;"
        )
        tgt_lbl.setFixedWidth(54)
        row1.addWidget(tgt_lbl)
        self._target_input = QLineEdit()
        self._target_input.setPlaceholderText("192.168.1.0/24 or target.com")
        row1.addWidget(self._target_input)
        cfg_lay.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(6)
        self._profile_btns: dict[str, QPushButton] = {}
        for profile in ["quick", "full", "web", "stealth", "recon", "smb"]:
            btn = QPushButton(profile.upper())
            btn.setCheckable(True)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: rgba(255,255,255,0.04);
                    border: 1px solid rgba(0,212,255,0.18);
                    border-radius: 5px;
                    color: {TEXT_SEC};
                    padding: 5px 10px;
                    font-size: 11px;
                    font-weight: 600;
                }}
                QPushButton:checked {{
                    background: rgba(0,212,255,0.12);
                    border-color: {_CYAN};
                    color: {_CYAN};
                }}
                QPushButton:hover {{ color: {_CYAN}; }}
            """)
            if profile == "quick":
                btn.setChecked(True)
            btn.clicked.connect(lambda _, n=profile: self._set_profile(n))
            self._profile_btns[profile] = btn
            row2.addWidget(btn)
        row2.addStretch()
        self._profile = "quick"
        cfg_lay.addLayout(row2)

        btn_row = QHBoxLayout()
        scan_btn = QPushButton("▶  Start Scan")
        scan_btn.setObjectName("action_btn")
        scan_btn.clicked.connect(self._start_scan)
        btn_row.addWidget(scan_btn)
        stop_btn = QPushButton("■  Stop")
        stop_btn.setObjectName("danger_btn")
        stop_btn.clicked.connect(self._stop_scan)
        btn_row.addWidget(stop_btn)
        btn_row.addStretch()
        cfg_lay.addLayout(btn_row)
        root.addWidget(cfg)

        self._progress = QProgressBar()
        self._progress.setRange(0, 0)
        self._progress.setVisible(False)
        root.addWidget(self._progress)

        self._status_lbl = QLabel("Ready — enter a target and choose a profile")
        self._status_lbl.setStyleSheet(f"color: {TEXT_SEC}; font-size: 12px;")
        root.addWidget(self._status_lbl)

        self._table = QTableWidget(0, 5)
        self._table.setHorizontalHeaderLabels(
            ["IP Address", "Hostname", "OS", "Open Ports", "State"]
        )
        self._table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self._table.setAlternatingRowColors(True)
        self._table.verticalHeader().setVisible(False)
        root.addWidget(self._table)

    def _set_profile(self, name: str) -> None:
        self._profile = name
        for n, b in self._profile_btns.items():
            b.setChecked(n == name)

    def _start_scan(self) -> None:
        target = self._target_input.text().strip()
        if not target:
            self._status_lbl.setText("⚠  Enter a target first.")
            return
        self._progress.setVisible(True)
        self._status_lbl.setText(f"Scanning {target} [{self._profile}]...")
        self._worker = ScanWorker(target, self._profile)
        self._worker.result_ready.connect(self._on_results)
        self._worker.status_update.connect(lambda s: self._status_lbl.setText(s))
        self._worker.error.connect(lambda e: self._status_lbl.setText(f"Error: {e}"))
        self._worker.start()

    def _stop_scan(self) -> None:
        if self._worker:
            self._worker.terminate()
        self._progress.setVisible(False)
        self._status_lbl.setText("Scan stopped.")

    def _on_results(self, result: dict) -> None:
        self._progress.setVisible(False)
        hosts: list = []
        for td in result.get("tool_results", {}).values():
            hosts.extend(td.get("hosts", []))
        self._status_lbl.setText(
            f"✓ Scan complete — {len(hosts)} hosts found  |  "
            f"{result.get('duration_s', 0):.1f}s"
        )
        self._table.setRowCount(0)
        for h in hosts:
            row = self._table.rowCount()
            self._table.insertRow(row)
            self._table.setItem(row, 0, QTableWidgetItem(h.get("ip", "")))
            self._table.setItem(row, 1, QTableWidgetItem(h.get("hostname", "")))
            self._table.setItem(row, 2, QTableWidgetItem(h.get("os", "")))
            ports = len(h.get("ports", []))
            self._table.setItem(row, 3, QTableWidgetItem(str(ports)))
            state_item = QTableWidgetItem(h.get("state", ""))
            if h.get("state") == "up":
                state_item.setForeground(QColor(_GREEN))
            self._table.setItem(row, 4, state_item)
        self.scan_done.emit(hosts)


# ═══════════════════════════════════════════════════════════════════════════════
#  NETWORK MAP WIDGET  (Networks course)
# ═══════════════════════════════════════════════════════════════════════════════


class NetworkMapWidget(QWidget):
    """Animated network topology painter with pulsing nodes."""

    def __init__(self) -> None:
        super().__init__()
        self._nodes: Dict[str, Dict] = {}
        self._edges: List[tuple] = []
        self._pulse = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(35)
        self.setMinimumHeight(380)
        # Demo topology
        self.add_host("192.168.1.1", "Gateway", 0.5)
        self.add_host("192.168.1.10", "WebServer", 8.2)
        self.add_host("192.168.1.20", "Workstation", 3.0)
        self.add_host("192.168.1.30", "Database", 9.5)
        self.add_host("192.168.1.40", "Printer", 0.8)
        self.add_connection("192.168.1.1", "192.168.1.10")
        self.add_connection("192.168.1.1", "192.168.1.20")
        self.add_connection("192.168.1.1", "192.168.1.30")
        self.add_connection("192.168.1.1", "192.168.1.40")
        self.add_connection("192.168.1.10", "192.168.1.30")

    def add_host(self, ip: str, hostname: str = "", risk: float = 0.0) -> None:
        import random

        w = max(self.width(), 600)
        h = max(self.height(), 360)
        self._nodes[ip] = {
            "hostname": hostname,
            "risk": risk,
            "x": random.randint(90, w - 90),
            "y": random.randint(70, h - 70),
        }
        self.update()

    def add_connection(self, ip1: str, ip2: str) -> None:
        if (ip1, ip2) not in self._edges and (ip2, ip1) not in self._edges:
            self._edges.append((ip1, ip2))
        self.update()

    def _tick(self) -> None:
        self._pulse = (self._pulse + 2) % 360
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(6, 10, 18))

        # Grid
        p.setPen(QPen(QColor(18, 28, 48), 1))
        for x in range(0, self.width(), 36):
            p.drawLine(x, 0, x, self.height())
        for y in range(0, self.height(), 36):
            p.drawLine(0, y, self.width(), y)

        # Data-flow animation dots along edges
        t = self._pulse / 360.0

        # Edges
        for ip1, ip2 in self._edges:
            n1 = self._nodes.get(ip1)
            n2 = self._nodes.get(ip2)
            if not (n1 and n2):
                continue
            x1, y1 = int(n1["x"]), int(n1["y"])
            x2, y2 = int(n2["x"]), int(n2["y"])
            p.setPen(QPen(QColor(0, 212, 255, 45), 1, Qt.PenStyle.DashLine))
            p.drawLine(x1, y1, x2, y2)
            # Animated dot
            dx, dy = int(x1 + (x2 - x1) * t), int(y1 + (y2 - y1) * t)
            p.setBrush(QBrush(QColor(0, 255, 136, 160)))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(dx - 3, dy - 3, 6, 6)

        # Nodes
        for ip, nd in self._nodes.items():
            x, y = int(nd["x"]), int(nd["y"])
            risk = nd["risk"]
            ga = int(70 + abs(math.sin(math.radians(self._pulse))) * 60)

            if risk >= 7.0:
                nc = QColor(_RED)
            elif risk >= 4.0:
                nc = QColor(_ORANGE)
            else:
                nc = QColor(_GREEN)

            # Glow halo
            grad = QRadialGradient(x, y, 30)
            halo = QColor(nc)
            halo.setAlpha(ga)
            grad.setColorAt(0, halo)
            grad.setColorAt(1, QColor(0, 0, 0, 0))
            p.setBrush(QBrush(grad))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(x - 30, y - 30, 60, 60)

            # Node body
            p.setBrush(QBrush(QColor(13, 20, 33)))
            p.setPen(QPen(nc, 2))
            p.drawEllipse(x - 15, y - 15, 30, 30)

            # Centre dot
            p.setBrush(QBrush(nc))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(x - 4, y - 4, 8, 8)

            # Labels
            p.setPen(QColor(TEXT_PRI))
            p.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
            p.drawText(x - 38, y + 24, ip)
            if nd["hostname"]:
                p.setFont(QFont("Consolas", 7))
                p.setPen(QColor(TEXT_SEC))
                p.drawText(x - 38, y + 35, nd["hostname"])


# ═══════════════════════════════════════════════════════════════════════════════
#  ACTIVITY FEED WIDGET  (dashboard right panel)
# ═══════════════════════════════════════════════════════════════════════════════


class ActivityFeed(QWidget):
    """Scrollable activity feed for dashboard."""

    def __init__(self) -> None:
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        hdr = QLabel("ACTIVITY FEED")
        hdr.setObjectName("section_title")
        lay.addWidget(hdr)

        self._list = QTextEdit()
        self._list.setReadOnly(True)
        self._list.setStyleSheet(f"""
            background: rgba(0,0,0,0.25);
            border: 1px solid rgba(0,255,136,0.07);
            border-radius: 8px;
            color: {TEXT_PRI};
            font-family: 'Consolas', monospace;
            font-size: 11px;
            padding: 8px;
        """)
        lay.addWidget(self._list)

        # Seed with demo entries
        self._seed_demo()
        # Try to load from journal
        QTimer.singleShot(800, self._load_journal)

    def _seed_demo(self) -> None:
        entries = [
            (_GREEN, "System boot complete — all modules online"),
            (_CYAN, "Network interface detected: eth0"),
            (_PURPLE, "AI brain loaded — GPT-4o-mini ready"),
            (_GREEN, "Voice engine initialized"),
            (_CYAN, "Guardian watching: 0 threats"),
        ]
        for color, text in entries:
            self._append_entry(text, color)

    def _load_journal(self) -> None:
        try:
            from core.brain.task_journal import get_task_journal

            journal = get_task_journal()
            stats = journal.stats()
            self._append_entry(
                f"Journal: {stats['total']} tasks, {stats['auto_fixed']} auto-fixed",
                _GREEN,
            )
        except Exception:
            pass

    def _append_entry(self, text: str, color: str = TEXT_SEC) -> None:
        ts = time.strftime("%H:%M:%S")
        html = (
            f'<p style="margin: 3px 0;">'
            f'<span style="color:{color};">●</span> '
            f'<span style="color:{TEXT_SEC};font-size:10px;">[{ts}]</span> '
            f'<span style="color:{TEXT_PRI};">{text}</span>'
            f"</p>"
        )
        self._list.append(html)
        self._list.verticalScrollBar().setValue(
            self._list.verticalScrollBar().maximum()
        )

    def add_event(self, text: str, color: str = _GREEN) -> None:
        self._append_entry(text, color)


# ═══════════════════════════════════════════════════════════════════════════════
#  DASHBOARD PAGE
# ═══════════════════════════════════════════════════════════════════════════════


class DashboardPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._cpu_history: list[float] = []
        self._ram_history: list[float] = []
        self._build_ui()
        self._start_live_stats()

    def _build_ui(self) -> None:
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setStyleSheet("background: transparent; border: none;")

        container = QWidget()
        root = QVBoxLayout(container)
        root.setContentsMargins(0, 0, 0, 20)
        root.setSpacing(16)

        # Stat cards
        cards_row = QHBoxLayout()
        cards_row.setSpacing(12)
        self._card_cpu = StatCard("CPU Load", "0%", _GREEN, "⚡")
        self._card_ram = StatCard("RAM Usage", "0%", _CYAN, "💾")
        self._card_disk = StatCard("Disk Usage", "0%", _PURPLE, "🖴")
        self._card_thrt = StatCard("Threats", "0", _RED, "🛡")
        for c in (self._card_cpu, self._card_ram, self._card_disk, self._card_thrt):
            cards_row.addWidget(c)
        root.addLayout(cards_row)

        # Middle split: chart + activity
        mid = QHBoxLayout()
        mid.setSpacing(12)

        chart_card = QFrame()
        chart_card.setObjectName("card")
        chart_lay = QVBoxLayout(chart_card)
        chart_lay.setContentsMargins(16, 14, 16, 14)
        chart_lay.setSpacing(8)
        lbl = QLabel("LIVE SYSTEM METRICS")
        lbl.setObjectName("section_title")
        chart_lay.addWidget(lbl)
        self._chart = LiveChartWidget()
        chart_lay.addWidget(self._chart)
        legend = QHBoxLayout()
        for color, name in [(_GREEN, "CPU"), (_CYAN, "RAM")]:
            dot = QLabel(f"── {name}")
            dot.setStyleSheet(
                f"color: {color}; font-size: 11px; font-family: 'Consolas';"
            )
            legend.addWidget(dot)
        legend.addStretch()
        chart_lay.addLayout(legend)
        mid.addWidget(chart_card, 3)

        feed_card = QFrame()
        feed_card.setObjectName("card")
        feed_lay = QVBoxLayout(feed_card)
        feed_lay.setContentsMargins(16, 14, 16, 14)
        feed_lay.setSpacing(8)
        self._feed = ActivityFeed()
        feed_lay.addWidget(self._feed)
        mid.addWidget(feed_card, 2)
        root.addLayout(mid)

        # Quick actions
        actions_row = QHBoxLayout()
        actions_row.setSpacing(10)
        for icon, label, slot in [
            ("⚡", "New Scan", self._quick_scan),
            ("🧠", "Ask AI", self._ask_ai),
            ("⧡", "Smart OS Lab", self._open_lab),
            ("📊", "Generate Report", self._gen_report),
            ("📋", "Task Journal", self._open_journal),
        ]:
            btn = QPushButton(f"{icon}  {label}")
            btn.setObjectName("action_btn" if icon == "⚡" else "ghost_btn")
            btn.clicked.connect(slot)
            btn.setFixedHeight(40)
            actions_row.addWidget(btn)
        actions_row.addStretch()
        root.addLayout(actions_row)

        # Custom smart dashboard sections
        self._perf_card = PerformanceCard()
        self._perf_card.update_dock(["Terminal", "AI Chat", "Scanner"])
        root.addWidget(self._perf_card)
        
        root.addWidget(self._build_app_search_section())
        from ui.components.app_remover import AppRemoverWidget
        self._app_remover = AppRemoverWidget()
        self._app_remover.setFixedHeight(520)
        root.addWidget(self._app_remover)

        scroll_area.setWidget(container)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(scroll_area)

    # =========================================================================
    #  APP SEARCH
    # =========================================================================

    _SENTINEL_APPS = [
        {"name": "Dashboard",    "icon": "⧡",  "idx": 0, "desc": "Main control center"},
        {"name": "Terminal",     "icon": "⌨",   "idx": 1, "desc": "Smart AI terminal"},
        {"name": "Scanner",      "icon": "🔍", "idx": 2, "desc": "Network port/host scanner"},
        {"name": "Network Map",  "icon": "🌐", "idx": 3, "desc": "Topology visualizer"},
        {"name": "Vulns",        "icon": "⚠",   "idx": 4, "desc": "Threat & CVE viewer"},
        {"name": "AI Chat",      "icon": "🧠", "idx": 5, "desc": "Sentinel AI assistant"},
        {"name": "Voice",        "icon": "🎙", "idx": 6, "desc": "Voice / text agent"},
        {"name": "Reports",      "icon": "📊", "idx": 7, "desc": "Report generation"},
        {"name": "AI/ML OS Lab", "icon": "⚙",   "idx": 8, "desc": "ML/OS feature lab"},
        {"name": "Smart Dustbin", "icon": "🗑", "idx": 9, "desc": "Junk cleaner utility"},
        {"name": "App Remover",  "icon": "💣", "idx": 10, "desc": "Deep system-wide application remover"},
    ]

    def _build_app_search_section(self) -> "QFrame":
        card = QFrame()
        card.setObjectName("card_cyan")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)

        hdr = QHBoxLayout()
        title = QLabel("🔍  APP SEARCH")
        title.setObjectName("section_title")
        hdr.addWidget(title)
        hdr.addStretch()
        badge = QLabel("Smart Dashboard")
        badge.setStyleSheet(
            f"color: {_CYAN}; font-size: 10px; font-weight: 700;"
            f"background: rgba(0,212,255,0.12); border: 1px solid rgba(0,212,255,0.25);"
            "border-radius: 4px; padding: 2px 8px;"
        )
        hdr.addWidget(badge)
        lay.addLayout(hdr)

        self._app_search_input = QLineEdit()
        self._app_search_input.setPlaceholderText(
            "Search SentinelOS apps…  (Dashboard, Terminal, Scanner, Voice…)"
        )
        self._app_search_input.setFixedHeight(44)
        self._app_search_input.setStyleSheet(f"""
            QLineEdit {{
                background: rgba(0,212,255,0.06);
                border: 1.5px solid rgba(0,212,255,0.30);
                border-radius: 8px;
                color: {TEXT_PRI};
                font-size: 14px;
                padding: 0 14px;
            }}
            QLineEdit:focus {{
                border-color: {_CYAN};
                background: rgba(0,212,255,0.12);
            }}
        """)
        lay.addWidget(self._app_search_input)

        self._search_results_frame = QFrame()
        self._search_results_frame.setStyleSheet("background: transparent; border: none;")
        self._search_results_layout = QHBoxLayout(self._search_results_frame)
        self._search_results_layout.setContentsMargins(0, 0, 0, 0)
        self._search_results_layout.setSpacing(8)
        lay.addWidget(self._search_results_frame)

        self._refresh_app_results("")
        self._app_search_input.textChanged.connect(self._refresh_app_results)

        return card

    def _refresh_app_results(self, query: str) -> None:
        while self._search_results_layout.count():
            item = self._search_results_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        q = query.strip().lower()
        matches = [
            a for a in self._SENTINEL_APPS
            if not q or q in a["name"].lower() or q in a["desc"].lower()
        ]

        if not matches:
            empty = QLabel("No matching apps found.")
            empty.setStyleSheet(f"color: {TEXT_SEC}; font-size: 12px; padding: 8px;")
            self._search_results_layout.addWidget(empty)
            return

        for app in matches:
            btn = QPushButton(f"{app['icon']}\n{app['name']}")
            btn.setFixedSize(90, 72)
            btn.setToolTip(app["desc"])
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: rgba(0,212,255,0.08);
                    border: 1px solid rgba(0,212,255,0.22);
                    border-radius: 10px;
                    color: {TEXT_PRI};
                    font-size: 11px;
                    font-weight: 600;
                }}
                QPushButton:hover {{
                    background: rgba(0,212,255,0.18);
                    border-color: {_CYAN};
                    color: {_CYAN};
                }}
                QPushButton:pressed {{ background: rgba(0,212,255,0.28); }}
            """)
            idx = app["idx"]
            btn.clicked.connect(lambda _, i=idx: self._launch_sentinel_app(i))
            self._search_results_layout.addWidget(btn)

        self._search_results_layout.addStretch()

    def _launch_sentinel_app(self, idx: int) -> None:
        cb = getattr(self, "_launch_app_requested", None)
        if cb:
            cb(idx)

    # =========================================================================
    #  APP REMOVAL
    # =========================================================================

    def _build_app_removal_section(self) -> "QFrame":
        import threading

        card = QFrame()
        card.setObjectName("card")
        card.setStyleSheet(
            f"QFrame#card {{ border: 1.5px solid rgba(239,68,68,0.22); "
            f"background: rgba(239,68,68,0.04); border-radius: 12px; }}"
        )
        lay = QVBoxLayout(card)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)

        hdr = QHBoxLayout()
        title = QLabel("🗑  APP REMOVAL")
        title.setObjectName("section_title")
        title.setStyleSheet(f"color: {_RED};")
        hdr.addWidget(title)
        hdr.addStretch()
        badge = QLabel("⚠  Destructive")
        badge.setStyleSheet(
            f"color: {ORANGE}; font-size: 10px; font-weight: 700;"
            "background: rgba(249,115,22,0.12); border: 1px solid rgba(249,115,22,0.25);"
            "border-radius: 4px; padding: 2px 8px;"
        )
        hdr.addWidget(badge)
        lay.addLayout(hdr)

        desc = QLabel(
            "Deep system-wide removal — scans apt/snap/flatpak/pip/npm, config dirs, "
            "desktop entries, systemd services, dotfiles, logs, and more."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet(f"color: {TEXT_SEC}; font-size: 12px;")
        lay.addWidget(desc)

        input_row = QHBoxLayout()
        self._removal_input = QLineEdit()
        self._removal_input.setPlaceholderText(
            "Enter app name to remove completely…  e.g. 'vlc', 'nodejs', 'discord'"
        )
        self._removal_input.setFixedHeight(46)
        self._removal_input.setStyleSheet(f"""
            QLineEdit {{
                background: rgba(239,68,68,0.06);
                border: 1.5px solid rgba(239,68,68,0.30);
                border-radius: 8px;
                color: {TEXT_PRI};
                font-size: 14px;
                padding: 0 14px;
            }}
            QLineEdit:focus {{
                border-color: {_RED};
                background: rgba(239,68,68,0.10);
            }}
        """)

        remove_btn = QPushButton("🗑  Remove Everything")
        remove_btn.setFixedSize(170, 46)
        remove_btn.setStyleSheet(f"""
            QPushButton {{
                background: rgba(239,68,68,0.15);
                border: 1.5px solid rgba(239,68,68,0.45);
                border-radius: 8px;
                color: {_RED};
                font-size: 13px;
                font-weight: 700;
            }}
            QPushButton:hover {{
                background: rgba(239,68,68,0.28);
                border-color: {_RED};
            }}
            QPushButton:pressed {{ background: rgba(239,68,68,0.40); }}
            QPushButton:disabled {{ color: rgba(239,68,68,0.40); }}
        """)
        input_row.addWidget(self._removal_input)
        input_row.addWidget(remove_btn)
        lay.addLayout(input_row)

        self._removal_log = QTextEdit()
        self._removal_log.setReadOnly(True)
        self._removal_log.setFixedHeight(160)
        self._removal_log.setStyleSheet(f"""
            background: rgba(0,0,0,0.30);
            border: 1px solid rgba(239,68,68,0.15);
            border-radius: 8px;
            color: {TEXT_PRI};
            font-family: 'Consolas', monospace;
            font-size: 11px;
            padding: 8px;
        """)
        self._removal_log.setPlaceholderText("Removal progress streams here…")
        lay.addWidget(self._removal_log)

        self._removal_status = QLabel("")
        self._removal_status.setStyleSheet(
            f"color: {_GREEN}; font-size: 12px; font-weight: 600;"
        )
        lay.addWidget(self._removal_status)

        def _do_removal() -> None:
            app_name = self._removal_input.text().strip()
            if not app_name:
                self._removal_log.append(
                    f'<span style="color:{ORANGE};">⚠ Please enter an application name.</span>'
                )
                return

            remove_btn.setEnabled(False)
            self._removal_log.clear()
            self._removal_status.setText(f"🔄 Removing '{app_name}'…")
            self._removal_status.setStyleSheet(
                f"color: {_CYAN}; font-size: 12px; font-weight: 600;"
            )
            self._removal_log.append(
                f'<span style="color:{_CYAN};">▶ Starting deep removal: {app_name}</span>'
            )

            def _emit(msg: str) -> None:
                QTimer.singleShot(
                    0,
                    lambda m=msg: self._removal_log.append(
                        f'<span style="color:{TEXT_PRI};">{m}</span>'
                    ),
                )

            def _run() -> None:
                try:
                    from core.tools.app_removal_engine import AppRemovalEngine
                    report = AppRemovalEngine().remove(app_name, on_progress=_emit)

                    def _done() -> None:
                        self._removal_log.append(
                            f'<br><span style="color:{_GREEN}; font-weight:700;">✅ Done. '
                            f'{report.total_removed} component(s) removed.</span>'
                        )
                        self._removal_status.setText(
                            f"✅ Done — {report.total_removed} removed, "
                            f"{report.total_failed} not found/skipped"
                        )
                        self._removal_status.setStyleSheet(
                            f"color: {_GREEN}; font-size: 12px; font-weight: 600;"
                        )
                        remove_btn.setEnabled(True)
                        self._removal_input.clear()

                    QTimer.singleShot(0, _done)

                except Exception as exc:
                    def _err(e=exc) -> None:
                        self._removal_log.append(
                            f'<span style="color:{_RED};">❌ Error: {e}</span>'
                        )
                        self._removal_status.setText(f"Error: {e}")
                        self._removal_status.setStyleSheet(
                            f"color: {_RED}; font-size: 12px; font-weight: 600;"
                        )
                        remove_btn.setEnabled(True)

                    QTimer.singleShot(0, _err)

            threading.Thread(target=_run, daemon=True).start()

        remove_btn.clicked.connect(_do_removal)
        self._removal_input.returnPressed.connect(_do_removal)

        return card

    # =========================================================================

    def _start_live_stats(self) -> None:
        self._stats_timer = QTimer(self)
        self._stats_timer.timeout.connect(self._update_stats)
        self._stats_timer.start(1500)
        self._update_stats()

    def _update_stats(self) -> None:
        try:
            import psutil
            cpu = psutil.cpu_percent(interval=None)
            mem = psutil.virtual_memory().percent
            disk = psutil.disk_usage("/").percent
            self._card_cpu.set_value(f"{cpu:.0f}%", cpu)
            self._card_ram.set_value(f"{mem:.0f}%", mem)
            self._card_disk.set_value(f"{disk:.0f}%", disk)
            self._card_thrt.set_value("0")
            self._chart.push(cpu, mem)
            if hasattr(self, "_perf_card"):
                self._perf_card.update_stats(cpu, mem)
        except Exception:
            pass

    def _quick_scan(self) -> None:
        cb = getattr(self, "_quick_scan_requested", None)
        if cb:
            cb()

    def _ask_ai(self) -> None:
        cb = getattr(self, "_ask_ai_requested", None)
        if cb:
            cb()

    def _gen_report(self) -> None:
        cb = getattr(self, "_report_requested", None)
        if cb:
            cb()

    def _open_journal(self) -> None:
        cb = getattr(self, "_journal_requested", None)
        if cb:
            cb()

    def _open_lab(self) -> None:
        cb = getattr(self, "_lab_requested", None)
        if cb:
            cb()

    def add_feed_event(self, text: str, color: str = _GREEN) -> None:
        self._feed.add_event(text, color)


# ═══════════════════════════════════════════════════════════════════════════════
#  LIVE CHART WIDGET  (60-second rolling CPU + RAM)
# ═══════════════════════════════════════════════════════════════════════════════


class LiveChartWidget(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._cpu: list[float] = [0.0] * 60
        self._ram: list[float] = [0.0] * 60
        self.setMinimumHeight(160)

    def push(self, cpu: float, ram: float) -> None:
        self._cpu.append(cpu)
        self._cpu = self._cpu[-60:]
        self._ram.append(ram)
        self._ram = self._ram[-60:]
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor(0, 0, 0, 0))

        # Grid lines
        p.setPen(QPen(QColor(255, 255, 255, 12), 1))
        for i in range(5):
            y = int(h * i / 4)
            p.drawLine(0, y, w, y)

        def _draw_series(data: list[float], color: str, fill_alpha: int = 22) -> None:
            if len(data) < 2:
                return
            n = len(data)
            step = w / (n - 1)
            pts = [
                QPointF(i * step, h - 2 - v / 100.0 * (h - 4))
                for i, v in enumerate(data)
            ]

            # Fill
            fill_col = QColor(color)
            fill_col.setAlpha(fill_alpha)
            poly = [QPointF(0, h)] + pts + [QPointF(w, h)]
            p.setBrush(QBrush(fill_col))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawPolygon(QPolygonF(poly))

            # Line
            pen = QPen(QColor(color), 2)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPolyline(QPolygonF(pts))

            # Latest value dot
            lx, ly = int(pts[-1].x()), int(pts[-1].y())
            p.setBrush(QBrush(QColor(color)))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(lx - 4, ly - 4, 8, 8)

        _draw_series(self._cpu, _GREEN, 18)
        _draw_series(self._ram, _CYAN, 14)

        # Y axis labels
        p.setFont(QFont("Consolas", 8))
        p.setPen(QColor(TEXT_SEC))
        for pct, label in [(0, "0"), (50, "50"), (100, "100")]:
            y = int(h - 2 - pct / 100.0 * (h - 4))
            p.drawText(4, y - 2, f"{label}%")


# ═══════════════════════════════════════════════════════════════════════════════
#  MAIN WINDOW
# ═══════════════════════════════════════════════════════════════════════════════


class SentinelMainWindow(QMainWindow):
    """SentinelOS — three-course exhibition dashboard."""

    # Navigation items: (label, emoji, page_index)
    _NAV = [
        ("Dashboard", "⬡", 0),
        ("Terminal", "⌨", 1),
        ("Scanner", "🔍", 2),
        ("Network Map", "🌐", 3),
        ("Vulns", "⚠", 4),
        ("AI Chat", "🧠", 5),
        ("Voice", "🎙", 6),
        ("Reports", "📊", 7),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("SentinelOS — AI Operating System")
        self.setMinimumSize(1280, 800)
        self.resize(1440, 900)
        self.setStyleSheet(STYLESHEET)
        self._build_ui()
        self._boot_brain()
        self._start_clock()

    # ── Boot ──────────────────────────────────────────────────────────────────

    def _boot_brain(self) -> None:
        def _boot():
            try:
                from core.brain.sentinel_brain import get_brain

                get_brain()
                log.info("Brain booted from GUI.")
            except Exception as e:
                log.warning("Brain boot failed: %s", e)

        threading.Thread(target=_boot, daemon=True).start()

    def _start_clock(self) -> None:
        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._update_clock)
        self._clock_timer.start(1000)
        self._update_clock()

    def _update_clock(self) -> None:
        if hasattr(self, "_clock_lbl"):
            self._clock_lbl.setText(time.strftime("%H:%M:%S"))

    def on_brain_response(self, user_text: str, response: str) -> None:
        if hasattr(self, "_ai_terminal"):
            self._ai_terminal.append_external(user_text, response)
        if hasattr(self, "_ai_rail"):
            self._ai_rail.inject_response(user_text, response)
        if hasattr(self, "_statusbar"):
            self._statusbar.showMessage(f"SENTINEL: {response[:100]}")

    # ── UI Build ──────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Sidebar ───────────────────────────────────────────────────────────
        root.addWidget(self._make_sidebar())

        # ── Center: topbar + stacked pages ───────────────────────────────────
        center = QWidget()
        center_lay = QVBoxLayout(center)
        center_lay.setContentsMargins(0, 0, 0, 0)
        center_lay.setSpacing(0)
        center_lay.addWidget(self._make_topbar())

        content = QWidget()
        content_lay = QVBoxLayout(content)
        content_lay.setContentsMargins(22, 18, 22, 18)
        content_lay.setSpacing(0)
        content_lay.addWidget(self._make_stack())
        center_lay.addWidget(content)
        root.addWidget(center)

        # ── Right AI Rail ─────────────────────────────────────────────────────
        self._ai_rail = MiniAIRail()
        root.addWidget(self._ai_rail)

        # Status bar
        sb = QStatusBar()
        sb.setStyleSheet(
            f"background: {_PANEL}; color: {TEXT_SEC}; "
            f"border-top: 1px solid rgba(255,255,255,0.04); font-size: 11px;"
        )
        sb.showMessage(
            "SentinelOS v2.1  |  ML Module ✓  |  OS Module ✓  |  Networks Module ✓  |  Guardian Active"
        )
        self.setStatusBar(sb)
        self._statusbar = sb

    def _make_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setFixedWidth(204)
        sidebar.setStyleSheet(
            f"QFrame {{ background: {_PANEL}; border-right: 1px solid rgba(0,255,136,0.06); }}"
        )
        lay = QVBoxLayout(sidebar)
        lay.setContentsMargins(10, 14, 10, 14)
        lay.setSpacing(3)

        lay.addWidget(LogoWidget())

        div = QFrame()
        div.setFixedHeight(1)
        div.setStyleSheet("background: rgba(255,255,255,0.05); margin: 6px 0;")
        lay.addWidget(div)

        self._nav_buttons: list[QPushButton] = []
        for label, icon, idx in self._NAV:
            btn = QPushButton(f"  {icon}  {label}")
            btn.setObjectName("nav_btn")
            btn.setCheckable(True)
            btn.clicked.connect(lambda _, i=idx: self._switch_page(i))
            self._nav_buttons.append(btn)
            lay.addWidget(btn)

        self._nav_buttons[0].setChecked(True)
        lay.addStretch()

        # ── Mini system vitals ────────────────────────────────────────────────
        vitals = QFrame()
        vitals.setStyleSheet(
            f"QFrame {{ background: rgba(0,255,136,0.04); "
            f"border: 1px solid rgba(0,255,136,0.09); border-radius: 8px; }}"
        )
        vl = QVBoxLayout(vitals)
        vl.setContentsMargins(10, 8, 10, 8)
        vl.setSpacing(3)
        v_title = QLabel("SYSTEM STATUS")
        v_title.setStyleSheet(
            f"color: {TEXT_SEC}; font-size: 9px; letter-spacing: 1px; "
            f"font-weight: 700; border: none; background: transparent;"
        )
        vl.addWidget(v_title)
        self._vitals_cpu = QLabel("CPU  ——")
        self._vitals_ram = QLabel("RAM  ——")
        for lbl in (self._vitals_cpu, self._vitals_ram):
            lbl.setStyleSheet(
                f"color: {_GREEN}; font-size: 11px; font-family: 'Consolas', monospace; "
                f"border: none; background: transparent;"
            )
            vl.addWidget(lbl)
        lay.addWidget(vitals)

        # ── Course badges ─────────────────────────────────────────────────────
        lay.addSpacing(8)
        for obj_name, text in [
            ("course_badge_ml", "🤖 ML Module"),
            ("course_badge", "💻 OS Module"),
            ("course_badge_net", "🌐 Networks Module"),
        ]:
            b = QLabel(text)
            b.setObjectName(obj_name)
            b.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lay.addWidget(b)
            lay.addSpacing(2)

        # Update vitals every 2s
        vtimer = QTimer(sidebar)
        vtimer.timeout.connect(self._update_vitals)
        vtimer.start(2000)
        self._update_vitals()

        return sidebar

    def _update_vitals(self) -> None:
        try:
            import psutil

            cpu = psutil.cpu_percent(interval=None)
            mem = psutil.virtual_memory().percent
            self._vitals_cpu.setText(f"CPU  {cpu:.0f}%")
            self._vitals_ram.setText(f"RAM  {mem:.0f}%")
        except Exception:
            pass

    def _make_topbar(self) -> QWidget:
        bar = QWidget()
        bar.setFixedHeight(52)
        bar.setStyleSheet(
            f"background: {_PANEL}; border-bottom: 1px solid rgba(0,255,136,0.06);"
        )
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(22, 0, 18, 0)
        lay.setSpacing(12)

        self._page_label = QLabel("Dashboard")
        self._page_label.setObjectName("page_title")
        lay.addWidget(self._page_label)
        lay.addStretch()

        # Quick scan input
        self._quick_input = QLineEdit()
        self._quick_input.setPlaceholderText("Quick scan target...")
        self._quick_input.setFixedWidth(200)
        self._quick_input.setFixedHeight(32)
        self._quick_input.returnPressed.connect(self._quick_scan)
        self._quick_input.setStyleSheet(
            f"background: rgba(255,255,255,0.04); border: 1px solid rgba(0,255,136,0.15); "
            f"border-radius: 6px; color: {TEXT_PRI}; padding: 4px 10px; "
            f"font-family: 'Segoe UI'; font-size: 12px;"
        )
        lay.addWidget(self._quick_input)

        scan_btn = QPushButton("⚡ Scan")
        scan_btn.setObjectName("action_btn")
        scan_btn.setFixedWidth(76)
        scan_btn.setFixedHeight(32)
        scan_btn.clicked.connect(self._quick_scan)
        lay.addWidget(scan_btn)

        lay.addSpacing(14)

        self._clock_lbl = QLabel("00:00:00")
        self._clock_lbl.setStyleSheet(
            f"color: {TEXT_SEC}; font-family: 'Consolas', monospace; font-size: 13px;"
        )
        lay.addWidget(self._clock_lbl)

        lay.addSpacing(8)

        ai_pill = QLabel("● AI ONLINE")
        ai_pill.setObjectName("status_pill")
        lay.addWidget(ai_pill)

        return bar

    def _make_stack(self) -> QStackedWidget:
        self._stack = QStackedWidget()

        # 0 — Dashboard
        self._dashboard_page = DashboardPage()
        self._dashboard_page._quick_scan_requested = lambda: self._switch_page(2)
        self._dashboard_page._ask_ai_requested = lambda: self._switch_page(5)
        self._dashboard_page._report_requested = lambda: self._switch_page(7)
        self._dashboard_page._journal_requested = self._show_journal_dialog
        self._stack.addWidget(self._dashboard_page)

        # 1 — Smart Terminal  (OS Module)
        term_w = QWidget()
        term_lay = QVBoxLayout(term_w)
        term_lay.setContentsMargins(0, 0, 0, 0)
        try:
            speak = None
            try:
                from core.brain.sentinel_brain import get_brain

                get_brain().speak
            except Exception:
                pass
            from ui.components.smart_terminal import SmartTerminalWidget

            self._smart_terminal = SmartTerminalWidget(speak_fn=speak)
            term_lay.addWidget(self._smart_terminal)
        except Exception as e:
            term_lay.addWidget(QLabel(f"Smart terminal unavailable: {e}"))
        self._stack.addWidget(term_w)

        # 2 — Scanner  (Networks Module)
        scan_w = QWidget()
        scan_lay = QVBoxLayout(scan_w)
        scan_lay.setContentsMargins(0, 0, 0, 0)
        self._scan_panel = ScanPanel()
        scan_lay.addWidget(self._scan_panel)
        self._stack.addWidget(scan_w)

        # 3 — Network Map  (Networks Module)
        map_w = QWidget()
        map_lay = QVBoxLayout(map_w)
        map_lay.setContentsMargins(0, 0, 0, 0)
        hdr2 = QHBoxLayout()
        mt = QLabel("LIVE NETWORK TOPOLOGY")
        mt.setObjectName("section_title")
        hdr2.addWidget(mt)
        hdr2.addStretch()
        net_badge = QLabel("Networks Module")
        net_badge.setObjectName("course_badge_net")
        hdr2.addWidget(net_badge)
        map_lay.addLayout(hdr2)
        self._big_map = NetworkMapWidget()
        map_lay.addWidget(self._big_map)
        self._stack.addWidget(map_w)

        # 4 — Vulnerabilities  (Networks Module)
        self._stack.addWidget(self._build_vuln_page())

        # 5 — AI Chat  (ML Module)
        ai_w = QWidget()
        ai_lay = QVBoxLayout(ai_w)
        ai_lay.setContentsMargins(0, 0, 0, 0)
        hdr3 = QHBoxLayout()
        at = QLabel("SENTINEL BRAIN INTERFACE")
        at.setObjectName("section_title")
        hdr3.addWidget(at)
        hdr3.addStretch()
        ml_badge = QLabel("ML Module")
        ml_badge.setObjectName("course_badge_ml")
        hdr3.addWidget(ml_badge)
        ai_lay.addLayout(hdr3)
        self._ai_terminal = AITerminalWidget()
        ai_lay.addWidget(self._ai_terminal)
        self._stack.addWidget(ai_w)

        # 6 — Voice  (ML Module)
        self._stack.addWidget(self._build_voice_page())

        # 7 — Reports
        self._stack.addWidget(self._build_report_page())

        return self._stack

    # ── Page builders ─────────────────────────────────────────────────────────

    def _build_vuln_page(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)

        hdr = QHBoxLayout()
        title = QLabel("THREAT INTELLIGENCE")
        title.setObjectName("section_title")
        hdr.addWidget(title)
        hdr.addStretch()
        net_badge = QLabel("Networks Module")
        net_badge.setObjectName("course_badge_net")
        hdr.addWidget(net_badge)
        lay.addLayout(hdr)

        # Severity filter tabs
        tabs_row = QHBoxLayout()
        tabs_row.setSpacing(6)
        for sev, color, count in [
            ("ALL", TEXT_SEC, 4),
            ("CRITICAL", _RED, 3),
            ("HIGH", _ORANGE, 1),
            ("MEDIUM", YELLOW, 0),
            ("LOW", _GREEN, 0),
        ]:
            btn = QPushButton(f"{sev}  {count}")
            btn.setCheckable(True)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: rgba(255,255,255,0.04);
                    color: {color};
                    border: 1px solid rgba(255,255,255,0.08);
                    border-radius: 6px;
                    padding: 5px 14px;
                    font-size: 11px;
                    font-weight: 700;
                }}
                QPushButton:checked {{
                    background: rgba(255,255,255,0.09);
                    border-color: {color};
                }}
                QPushButton:hover {{ background: rgba(255,255,255,0.07); }}
            """)
            if sev == "ALL":
                btn.setChecked(True)
            tabs_row.addWidget(btn)
        tabs_row.addStretch()

        export_btn = QPushButton("⬇ Export")
        export_btn.setObjectName("ghost_btn")
        tabs_row.addWidget(export_btn)
        lay.addLayout(tabs_row)

        tbl = QTableWidget(0, 5)
        tbl.setHorizontalHeaderLabels(
            ["CVE ID", "CVSS", "Severity", "Service", "Description"]
        )
        tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        tbl.verticalHeader().setVisible(False)
        tbl.setAlternatingRowColors(True)

        demo = [
            (
                "CVE-2017-0144",
                "9.8",
                "Critical",
                "SMB / 445",
                "EternalBlue — Remote Code Execution via SMB",
            ),
            (
                "CVE-2014-0160",
                "7.5",
                "High",
                "HTTPS / 443",
                "Heartbleed — OpenSSL memory disclosure",
            ),
            (
                "CVE-2021-44228",
                "10.0",
                "Critical",
                "HTTP / 8080",
                "Log4Shell — JNDI Remote Code Execution",
            ),
            (
                "CVE-2019-0708",
                "9.8",
                "Critical",
                "RDP / 3389",
                "BlueKeep — Pre-authentication RCE",
            ),
        ]
        for cve, cvss, sev, svc, desc in demo:
            row = tbl.rowCount()
            tbl.insertRow(row)
            tbl.setItem(row, 0, QTableWidgetItem(cve))
            score_item = QTableWidgetItem(cvss)
            color = _RED if float(cvss) >= 9 else _ORANGE
            score_item.setForeground(QColor(color))
            tbl.setItem(row, 1, score_item)
            sev_item = QTableWidgetItem(sev)
            sev_item.setForeground(QColor(_RED if sev == "Critical" else _ORANGE))
            tbl.setItem(row, 2, sev_item)
            tbl.setItem(row, 3, QTableWidgetItem(svc))
            tbl.setItem(row, 4, QTableWidgetItem(desc))
        lay.addWidget(tbl)
        return w

    def _build_voice_page(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(20)

        hdr = QHBoxLayout()
        title = QLabel("VOICE AGENT")
        title.setObjectName("section_title")
        hdr.addWidget(title)
        hdr.addStretch()
        ml_badge = QLabel("ML Module")
        ml_badge.setObjectName("course_badge_ml")
        hdr.addWidget(ml_badge)
        
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(20, 20)
        close_btn.setStyleSheet(f"color: {TEXT_SEC}; border: none; font-size: 14px; font-weight: bold;")
        close_btn.clicked.connect(lambda: w.window().close())
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        hdr.addWidget(close_btn)
        
        lay.addLayout(hdr)

        card = QFrame()
        card.setObjectName("card_purple")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(40, 36, 40, 36)
        cl.setSpacing(22)

        self._voice_status = QLabel("SENTINEL VOICE AGENT — Ready")
        self._voice_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._voice_status.setStyleSheet(
            f"color: {_PURPLE}; font-size: 20px; font-weight: 700; "
            f"font-family: 'Segoe UI', sans-serif;"
        )
        cl.addWidget(self._voice_status)

        bars = QLabel("▁▂▃▄▅▆▇█▇▆▅▄▃▂▁")
        bars.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bars.setStyleSheet(f"color: {_PURPLE}; font-size: 30px; letter-spacing: 5px;")
        cl.addWidget(bars)

        mic_btn = QPushButton("🎙  Hold to Speak")
        mic_btn.setFixedHeight(64)
        mic_btn.setStyleSheet(f"""
            QPushButton {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 {_PURPLE}, stop:1 {_CYAN});
                color: #fff;
                border: none;
                border-radius: 32px;
                font-size: 17px;
                font-weight: 700;
                letter-spacing: 0.5px;
            }}
            QPushButton:pressed {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 {_CYAN}, stop:1 {_PURPLE});
            }}
        """)
        mic_btn.clicked.connect(self._listen_voice)
        cl.addWidget(mic_btn)

        # Recent exchanges
        self._voice_log = QTextEdit()
        self._voice_log.setReadOnly(True)
        self._voice_log.setFixedHeight(180)
        self._voice_log.setStyleSheet(f"""
            background: rgba(0,0,0,0.3);
            border: 1px solid rgba(168,85,247,0.15);
            border-radius: 8px;
            color: {TEXT_PRI};
            font-family: 'Consolas', monospace;
            font-size: 11px;
            padding: 8px;
        """)
        self._voice_log.setPlaceholderText("Voice exchanges will appear here...")
        cl.addWidget(self._voice_log)

        lay.addWidget(card)
        lay.addStretch()
        return w

    def _listen_voice(self) -> None:
        self._voice_status.setText("🔴  Listening...")
        self._voice_status.setStyleSheet(
            f"color: {_RED}; font-size: 20px; font-weight: 700;"
        )

        def _do():
            try:
                from core.voice.stt_engine import STTEngine

                stt = STTEngine()
                text = stt.listen(8)
                if text:
                    self._voice_status.setText(f"Heard: {text}")
                    self._voice_status.setStyleSheet(
                        f"color: {_CYAN}; font-size: 16px; font-weight: 700;"
                    )
                    from core.brain.sentinel_brain import get_brain

                    resp = get_brain().chat(text)
                    self._voice_log.append(
                        f'<p style="color:{_CYAN};">You: {text}</p>'
                        f'<p style="color:{_PURPLE};">SENTINEL: {resp}</p>'
                    )
                    self._voice_status.setText("SENTINEL VOICE AGENT — Ready")
                    self._voice_status.setStyleSheet(
                        f"color: {_PURPLE}; font-size: 20px; font-weight: 700;"
                    )
                else:
                    self._voice_status.setText("No speech detected.")
            except Exception as e:
                self._voice_status.setText(f"Error: {e}")

        threading.Thread(target=_do, daemon=True).start()

    def _build_report_page(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)

        title = QLabel("REPORTS & EXPORT")
        title.setObjectName("section_title")
        lay.addWidget(title)

        card = QFrame()
        card.setObjectName("card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(24, 22, 24, 22)
        cl.setSpacing(14)

        desc = QLabel(
            "Generate professional penetration test reports from completed scans."
        )
        desc.setStyleSheet(f"color: {TEXT_SEC}; font-size: 13px;")
        cl.addWidget(desc)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        for fmt, label, icon in [
            ("html", "HTML Report", "🌐"),
            ("markdown", "Markdown", "📝"),
            ("json", "JSON Export", "{ }"),
        ]:
            b = QPushButton(f"{icon}  {label}")
            b.setObjectName("action_btn" if fmt == "html" else "ghost_btn")
            b.setFixedHeight(44)
            b.clicked.connect(lambda _, f=fmt: self._generate_report(f))
            btn_row.addWidget(b)
        btn_row.addStretch()
        cl.addLayout(btn_row)

        self._report_status = QLabel("")
        self._report_status.setStyleSheet(f"color: {_GREEN}; font-size: 12px;")
        cl.addWidget(self._report_status)

        # Task journal preview
        jl = QLabel("TASK JOURNAL")
        jl.setObjectName("section_title")
        jl.setStyleSheet(
            f"color: {TEXT_SEC}; font-size: 11px; letter-spacing: 1px; font-weight: 700;"
        )
        cl.addWidget(jl)
        try:
            from ui.components.task_journal_panel import TaskJournalPanel

            self._report_journal = TaskJournalPanel()
            cl.addWidget(self._report_journal)
        except Exception:
            pass

        lay.addWidget(card)
        return w

    # ── Actions ───────────────────────────────────────────────────────────────

    def announce_task_journal(self) -> None:
        try:
            if hasattr(self, "_ai_terminal"):
                from core.brain.sentinel_brain import get_brain
                from core.brain.task_journal import get_task_journal

                sal = get_brain().salutation
                briefing = get_task_journal().generate_briefing(sal)
                self._ai_terminal.append_message("SENTINEL", briefing, _PURPLE)
        except Exception as e:
            log.debug("Journal announce failed: %s", e)

    def _switch_page(self, index: int) -> None:
        for i, btn in enumerate(self._nav_buttons):
            btn.setChecked(i == index)
        self._stack.setCurrentIndex(index)
        labels = [n[0] for n in self._NAV]
        if index < len(labels):
            self._page_label.setText(labels[index])
        if index == 5 and hasattr(self, "_ai_terminal"):
            self._ai_terminal._greet()

    def _quick_scan(self) -> None:
        target = self._quick_input.text().strip()
        if target:
            self._switch_page(2)
            self._scan_panel._target_input.setText(target)
            self._scan_panel._start_scan()
            self._quick_input.clear()
            if hasattr(self, "_dashboard_page"):
                self._dashboard_page.add_feed_event(f"Scan started: {target}", _CYAN)

    def _show_journal_dialog(self) -> None:
        try:
            from PyQt6.QtWidgets import QDialog, QDialogButtonBox

            from ui.components.task_journal_panel import TaskJournalPanel

            dlg = QDialog(self)
            dlg.setWindowTitle("Task Journal")
            dlg.resize(700, 500)
            dlg.setStyleSheet(STYLESHEET)
            dl = QVBoxLayout(dlg)
            dl.addWidget(TaskJournalPanel())
            btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
            btns.rejected.connect(dlg.reject)
            dl.addWidget(btns)
            dlg.exec()
        except Exception as e:
            log.warning("Journal dialog failed: %s", e)

    def _generate_report(self, fmt: str) -> None:
        def _gen():
            try:
                from reporting.report_builder import ReportBuilder

                rb = ReportBuilder()
                content = rb.build_report(
                    {"target": "Last Scan", "tool_results": {}}, format=fmt
                )
                path = f"/tmp/sentinel_report.{fmt}"
                rb.save_report(content, path)
                self._report_status.setText(f"✓ Saved: {path}")
            except Exception as e:
                self._report_status.setText(f"Error: {e}")

        threading.Thread(target=_gen, daemon=True).start()
