"""SentinelOS — Desktop OS Shell.

Full frameless desktop experience:
  - Custom draggable OS top bar (clock, status, window controls)
  - QMdiArea desktop with wall.png wallpaper
  - Floating app windows with custom title bars
  - Bottom taskbar with app launcher + system tray
  - Persistent right AI rail
"""

from __future__ import annotations

import math
import os
from core.hardware.fan_controller import FanController
from ui.components.fan_control import FanControlWidget
import threading
import time
from typing import Callable, Dict, List, Optional

from PyQt6.QtCore import (  # added Qt for orientation
    QEasingCurve,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRect,
    QRectF,
    QSize,
    Qt,
    QThread,
    QTimer,
    pyqtProperty,
    pyqtSignal,
    QProcess,
)
from PyQt6.QtGui import (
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
    QResizeEvent,
    QWindow,
)
from PyQt6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMdiArea,
    QMdiSubWindow,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from core.logging.logger import get_logger
import json
from ui.styles.theme import (
    ACCENT1,
    ACCENT2,
    ACCENT3,
    BG_CARD,
    BG_DARK,
    BG_PANEL,
    ORANGE,
    RED,
    TEXT_PRI,
    TEXT_SEC,
    YELLOW,
)

log = get_logger(__name__)

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, ".."))
# Prefer a local asset as the default wallpaper; fallback to packaged path if present
_DEFAULT_WALL = os.path.join(_ROOT, "assets", "wallpapers", "calm.jpg")
_GEMINI_FALLBACK = "/home/sk/.gemini/antigravity/brain/dfc27855-1087-4d8e-a7dd-92c1541b474d/snow_owl_wallpaper_1783764764415.jpg"
WALL = _DEFAULT_WALL if os.path.exists(_DEFAULT_WALL) else _GEMINI_FALLBACK

_G = ACCENT1  # green
_C = ACCENT2  # cyan
_P = ACCENT3  # purple
_R = RED


# ═══════════════════════════════════════════════════════════════════════════════
#  STYLESHEET
# ═══════════════════════════════════════════════════════════════════════════════

OS_STYLESHEET = f"""
QWidget {{
    background-color: {BG_DARK};
    color: {TEXT_PRI};
    font-family: 'Segoe UI', 'Ubuntu', Arial, sans-serif;
    font-size: 13px;
}}
QScrollBar:vertical {{
    background: rgba(255,255,255,0.03); width: 5px; border-radius: 3px;
}}
QScrollBar::handle:vertical {{
    background: rgba(0,255,136,0.35); border-radius: 3px; min-height: 20px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}

/* ── OS Top Bar ── */
QWidget#os_topbar {{
    background: rgba(6, 10, 18, 0.97);
    border-bottom: 1px solid rgba(0,255,136,0.10);
}}

/* ── OS Taskbar ── */
QWidget#os_taskbar {{
    background: rgba(6, 10, 18, 0.97);
    border-top: 1px solid rgba(0,255,136,0.08);
}}

/* ── Taskbar app buttons ── */
QPushButton#taskbar_btn {{
    background: transparent;
    border: none;
    border-radius: 8px;
    color: {TEXT_SEC};
    font-size: 20px;
    padding: 6px 10px;
}}
QPushButton#taskbar_btn:hover {{
    background: rgba(0,255,136,0.10);
    color: {_G};
}}
QPushButton#taskbar_btn:checked {{
    background: rgba(0,255,136,0.14);
    color: {_G};
    border-bottom: 2px solid {_G};
}}

/* ── Window close/min/max ── */
QPushButton#wm_close {{
    background: rgba(239,68,68,0.15);
    color: {_R};
    border: none;
    border-radius: 7px;
    font-size: 11px;
    font-weight: 700;
}}
QPushButton#wm_close:hover {{ background: rgba(239,68,68,0.40); color: #fff; }}
QPushButton#wm_min {{
    background: rgba(255,255,255,0.06);
    color: {TEXT_SEC};
    border: none;
    border-radius: 7px;
    font-size: 11px;
}}
QPushButton#wm_min:hover {{ background: rgba(255,255,255,0.12); color: {TEXT_PRI}; }}
QPushButton#wm_max {{
    background: rgba(0,255,136,0.08);
    color: {_G};
    border: none;
    border-radius: 7px;
    font-size: 11px;
}}
QPushButton#wm_max:hover {{ background: rgba(0,255,136,0.18); }}

/* ── App window frame ── */
QFrame#app_window {{
    background: {BG_CARD};
    border: 1px solid rgba(0,255,136,0.15);
    border-radius: 10px;
}}
QFrame#app_titlebar {{
    background: rgba(8, 14, 26, 0.96);
    border-bottom: 1px solid rgba(0,255,136,0.12);
    border-top-left-radius: 10px;
    border-top-right-radius: 10px;
}}

/* ── Action / ghost buttons ── */
QPushButton#action_btn {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {_G}, stop:1 {_C});
    color: #000; border: none; border-radius: 7px;
    padding: 8px 18px; font-weight: 700;
}}
QPushButton#action_btn:hover {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {_C}, stop:1 {_G});
}}
QPushButton#ghost_btn {{
    background: rgba(255,255,255,0.04); color: {TEXT_SEC};
    border: 1px solid rgba(255,255,255,0.08); border-radius: 7px; padding: 8px 16px;
}}
QPushButton#ghost_btn:hover {{ background: rgba(255,255,255,0.08); color: {TEXT_PRI}; }}
QPushButton#danger_btn {{
    background: rgba(239,68,68,0.12); color: {_R};
    border: 1px solid rgba(239,68,68,0.28); border-radius: 7px; padding: 8px 16px;
}}
QPushButton#nav_btn {{
    background: transparent; color: {TEXT_SEC}; border: none;
    text-align: left; padding: 10px 14px; border-radius: 7px;
    font-size: 13px; font-weight: 500;
}}
QPushButton#nav_btn:hover {{ background: rgba(0,255,136,0.07); color: {_G}; }}
QPushButton#nav_btn:checked {{
    background: rgba(0,255,136,0.11); color: {_G};
    border-left: 3px solid {_G}; font-weight: 700;
}}
QFrame#card {{
    background: {BG_CARD};
    border: 1px solid rgba(0,255,136,0.09);
    border-radius: 10px;
}}
QFrame#card_cyan {{
    background: {BG_CARD};
    border: 1px solid rgba(0,212,255,0.12);
    border-radius: 10px;
}}
QFrame#card_purple {{
    background: {BG_CARD};
    border: 1px solid rgba(168,85,247,0.15);
    border-radius: 10px;
}}
QFrame#rail {{
    background: {BG_PANEL};
    border-left: 1px solid rgba(0,255,136,0.07);
}}
QLineEdit, QTextEdit {{
    background: rgba(255,255,255,0.035);
    border: 1px solid rgba(0,255,136,0.18);
    border-radius: 7px; color: {TEXT_PRI};
    padding: 8px 12px;
    font-family: 'Consolas','Courier New',monospace; font-size: 13px;
}}
QLineEdit:focus, QTextEdit:focus {{
    border-color: {_G}; background: rgba(0,255,136,0.035);
}}
QTableWidget {{
    background: transparent;
    gridline-color: rgba(255,255,255,0.03);
    border: none; color: {TEXT_PRI};
    selection-background-color: rgba(0,255,136,0.10);
    alternate-background-color: rgba(255,255,255,0.015);
}}
QTableWidget::item {{ padding: 9px 8px; border: none; }}
QTableWidget::item:selected {{ background: rgba(0,255,136,0.10); color: {_G}; }}
QHeaderView::section {{
    background: rgba(0,212,255,0.05); color: {_C};
    padding: 10px 8px; border: none;
    border-bottom: 1px solid rgba(0,212,255,0.12);
    font-weight: 700; font-size: 11px;
    text-transform: uppercase; letter-spacing: 0.8px;
}}
QProgressBar {{
    background: rgba(255,255,255,0.05); border-radius: 3px;
    height: 5px; color: transparent; border: none;
}}
QProgressBar::chunk {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {_G}, stop:1 {_C});
    border-radius: 3px;
}}
QLabel#section_title {{
    color: {_C}; font-size: 12px; font-weight: 700; letter-spacing: 1px;
}}
QLabel#stat_value {{
    color: {_G}; font-size: 28px; font-weight: 800;
    font-family: 'Consolas','JetBrains Mono',monospace;
}}
QLabel#stat_label {{ color: {TEXT_SEC}; font-size: 10px; letter-spacing: 1.2px; }}
QLabel#status_pill {{
    background: rgba(0,255,136,0.10); color: {_G};
    border: 1px solid rgba(0,255,136,0.20);
    border-radius: 10px; padding: 3px 10px;
    font-size: 11px; font-weight: 700;
}}
QLabel#course_badge {{
    background: rgba(0,255,136,0.06); color: {_G};
    border: 1px solid rgba(0,255,136,0.15);
    border-radius: 5px; padding: 3px 7px;
    font-size: 10px; font-weight: 600;
}}
QLabel#course_badge_ml {{
    background: rgba(168,85,247,0.08); color: {_P};
    border: 1px solid rgba(168,85,247,0.2);
    border-radius: 5px; padding: 3px 7px; font-size: 10px; font-weight: 600;
}}
QLabel#course_badge_net {{
    background: rgba(0,212,255,0.06); color: {_C};
    border: 1px solid rgba(0,212,255,0.18);
    border-radius: 5px; padding: 3px 7px; font-size: 10px; font-weight: 600;
}}
"""


# ═══════════════════════════════════════════════════════════════════════════════
#  CUSTOM WIDGETS: TOGGLE SWITCH & ASSISTANT OVERLAY
# ═══════════════════════════════════════════════════════════════════════════════

class VoiceRippleCanvas(QWidget):
    """Draws active concentric audio ripple rings scaling to decibel level."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumSize(120, 120)
        self.db = 20.0
        self.pulse = 0.0
        from ui.styles.theme import ACCENT3
        self.color = QColor(ACCENT3)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._animate)
        self.timer.start(30)

    def set_db(self, db: float) -> None:
        self.db = db

    def set_color(self, color_hex: str) -> None:
        self.color = QColor(color_hex)

    def _animate(self) -> None:
        self.pulse += 0.04
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w / 2.0, h / 2.0
        base_radius = 24.0 + (self.db - 20.0) * 0.8
        pen = QPen(self.color)
        pen.setWidthF(1.5)

        for i in range(3):
            scale = 1.0 + (self.pulse + i * 0.5) % 1.5
            radius = base_radius * scale
            opacity = max(0.0, 1.0 - (scale - 1.0) / 1.5)
            c = QColor(self.color)
            c.setAlphaF(opacity * 0.35)
            pen.setColor(c)
            painter.setPen(pen)
            rect = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)
            painter.drawEllipse(rect)

        painter.setPen(Qt.PenStyle.NoPen)
        core_color = QColor(self.color)
        core_color.setAlphaF(0.85)
        painter.setBrush(QBrush(core_color))
        painter.drawEllipse(QPoint(int(cx), int(cy)), 18, 18)




class ToggleSwitch(QAbstractButton):
    """Sleek animated pill-shaped toggle switch for voice Assistant mode."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(68, 28)
        self._thumb_pos = 4.0
        self._anim = QPropertyAnimation(self, b"thumb_pos", self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutQuad)

    @pyqtProperty(float)
    def thumb_pos(self) -> float:
        return self._thumb_pos

    @thumb_pos.setter
    def thumb_pos(self, pos: float) -> None:
        self._thumb_pos = pos
        self.update()

    def setChecked(self, checked: bool) -> None:
        super().setChecked(checked)
        target = 44.0 if checked else 4.0
        if not self.isVisible():
            self.thumb_pos = target
        else:
            self._anim.stop()
            self._anim.setEndValue(target)
            self._anim.start()

    def nextCheckState(self) -> None:
        self.setChecked(not self.isChecked())

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Track
        track_rect = self.rect()
        if self.isChecked():
            track_color = QColor(0, 255, 136, 40)
            border_color = QColor(0, 255, 136, 120)
        else:
            track_color = QColor(168, 85, 247, 25)
            border_color = QColor(168, 85, 247, 60)

        painter.setBrush(QBrush(track_color))
        painter.setPen(QPen(border_color, 1.5))
        painter.drawRoundedRect(track_rect, 14, 14)

        # Thumb
        thumb_size = 20
        thumb_y = (self.height() - thumb_size) / 2.0
        thumb_rect = QRectF(self._thumb_pos, thumb_y, thumb_size, thumb_size)

        if self.isChecked():
            thumb_color = QColor(0, 255, 136)
            glow_pen = QPen(QColor(0, 255, 136, 100), 4)
            painter.setPen(glow_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(thumb_rect.adjusted(-2, -2, 2, 2))
        else:
            thumb_color = QColor(168, 85, 247)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(thumb_color))
        painter.drawEllipse(thumb_rect)


class AssistantOverlay(QWidget):
    """Full-screen interactive overlay for Voice Assistant Mode."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self.setStyleSheet("background: transparent; border: none;")
        
        # Overlay parameters
        self._rotation_angle = 0.0
        self._ripples = []
        self._core_glow = 0
        self._core_glow_dir = 1
        
        self._timer = QTimer(self)
        self._timer.setInterval(30)
        self._timer.timeout.connect(self._animate_step)

    def start_animation(self) -> None:
        self._timer.start()
        self._ripples = [
            {"radius": 100.0, "opacity": 0.8, "speed": 2.5, "color": QColor(168, 85, 247)},
            {"radius": 200.0, "opacity": 0.5, "speed": 2.0, "color": QColor(0, 212, 255)},
            {"radius": 300.0, "opacity": 0.2, "speed": 1.5, "color": QColor(0, 255, 136)},
        ]

    def stop_animation(self) -> None:
        self._timer.stop()

    def _animate_step(self) -> None:
        self._rotation_angle = (self._rotation_angle + 1.5) % 360.0
        
        self._core_glow += 4 * self._core_glow_dir
        if self._core_glow >= 80:
            self._core_glow = 80
            self._core_glow_dir = -1
        elif self._core_glow <= 0:
            self._core_glow = 0
            self._core_glow_dir = 1
            
        for ripple in self._ripples:
            ripple["radius"] += ripple["speed"]
            ripple["opacity"] = max(0.0, 1.0 - (ripple["radius"] / 500.0))
            if ripple["radius"] > 500.0:
                ripple["radius"] = 50.0
                ripple["opacity"] = 0.8
                
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # Backdrop
        painter.fillRect(self.rect(), QColor(8, 12, 24, 215))
        
        cx = self.width() / 2.0
        cy = self.height() / 2.0
        
        # Ripples
        for ripple in self._ripples:
            color = ripple["color"]
            opacity_val = int(ripple["opacity"] * 255)
            pen_color = QColor(color.red(), color.green(), color.blue(), opacity_val)
            
            pen = QPen(pen_color, 2)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(QPointF(cx, cy), ripple["radius"], ripple["radius"])
            
            pen_halo = QPen(QColor(color.red(), color.green(), color.blue(), int(opacity_val * 0.3)), 1)
            painter.setPen(pen_halo)
            painter.drawEllipse(QPointF(cx, cy), ripple["radius"] + 15, ripple["radius"] + 15)

        # Central Core
        core_radius = 65.0
        glow_alpha = 100 + self._core_glow
        core_glow_color = QColor(168, 85, 247, glow_alpha)
        
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(core_glow_color))
        painter.drawEllipse(QPointF(cx, cy), core_radius + 10, core_radius + 10)
        
        painter.setBrush(QBrush(QColor(13, 20, 37)))
        painter.setPen(QPen(QColor(0, 212, 255, 200), 3))
        painter.drawEllipse(QPointF(cx, cy), core_radius, core_radius)
        
        # Rotating Hexagon
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(self._rotation_angle)
        
        hex_pen = QPen(QColor(0, 255, 136), 2.5)
        painter.setPen(hex_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        
        points = []
        for i in range(6):
            angle = math.radians(i * 60)
            x = 35 * math.cos(angle)
            y = 35 * math.sin(angle)
            points.append(QPointF(x, y))
        painter.drawPolygon(QPolygonF(points))
        
        painter.setBrush(QBrush(QColor(0, 255, 136)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(0, 0), 4, 4)
        
        painter.restore()
        
        # Text
        painter.setPen(QColor(226, 232, 240))
        title_font = QFont("Segoe UI", 20, QFont.Weight.Bold)
        painter.setFont(title_font)
        title_rect = QRect(0, int(cy + core_radius + 40), self.width(), 40)
        painter.drawText(title_rect, Qt.AlignmentFlag.AlignCenter, "SENTINEL VOICE CORE")
        
        subtitle_font = QFont("Segoe UI", 13)
        painter.setFont(subtitle_font)
        painter.setPen(QColor(0, 212, 255))
        sub_rect = QRect(0, int(cy + core_radius + 85), self.width(), 30)
        painter.drawText(sub_rect, Qt.AlignmentFlag.AlignCenter, "🎙 LISTENING FOR 'SENTINEL' COMMANDS...")
        
        instruction_font = QFont("Segoe UI", 11)
        instruction_font.setItalic(True)
        painter.setFont(instruction_font)
        painter.setPen(QColor(100, 116, 139))
        inst_rect = QRect(0, int(cy + core_radius + 120), self.width(), 30)
        painter.drawText(inst_rect, Qt.AlignmentFlag.AlignCenter, 'Say "stop listening" to exit Assistant Mode')


# ═══════════════════════════════════════════════════════════════════════════════
#  WALLPAPER SEARCH ENGINES  (pluggable, tried in order until one hits)
# ═══════════════════════════════════════════════════════════════════════════════

_WALLPAPER_ENGINES: list[Callable[[str], str | None]] = []


def _register(name: str) -> Callable:
    def wrap(fn: Callable[[str], str | None]) -> Callable:
        fn._engine_name = name
        _WALLPAPER_ENGINES.append(fn)
        return fn
    return wrap


def _first_engine_result(query: str) -> str | None:
    for engine in _WALLPAPER_ENGINES:
        try:
            url = engine(query)
            if url:
                return url
        except Exception:
            continue
    return None


@_register("DuckDuckGo")
def _engine_ddg(search_query: str) -> str | None:
    from ddgs import DDGS
    results = DDGS().images(search_query, max_results=1)
    if results:
        return results[0]["image"]
    return None


@_register("Wallhaven")
def _engine_wallhaven(search_query: str) -> str | None:
    import requests
    q = requests.utils.quote(search_query)
    resp = requests.get(
        f"https://wallhaven.cc/api/v1/search?q={q}&ratios=16x9&categories=100&purity=100&sorting=relevance",
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=10,
    )
    if resp.status_code == 200:
        data = resp.json()
        if data.get("data"):
            return data["data"][0]["path"]
    return None


@_register("Picsum")
def _engine_picsum(_search_query: str) -> str | None:
    import requests
    resp = requests.get(
        "https://picsum.photos/1920/1080",
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=15,
    )
    if resp.status_code == 200:
        return str(resp.url)
    return None


class WallpaperDownloaderWorker(QThread):
    download_complete = pyqtSignal(str)
    download_error = pyqtSignal(str)

    def __init__(self, query: str) -> None:
        super().__init__()
        self.query = query

    @staticmethod
    def _download_image(url: str, path: str) -> None:
        import requests as req
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
        resp = req.get(url, stream=True, timeout=15, headers=headers)
        resp.raise_for_status()
        import shutil
        with open(path, 'wb') as f:
            resp.raw.decode_content = True
            shutil.copyfileobj(resp.raw, f)

    def run(self) -> None:
        from pathlib import Path as P
        import uuid
        wallpaper_dir = P(__file__).resolve().parent.parent / "assets" / "wallpapers"
        wallpaper_dir.mkdir(parents=True, exist_ok=True)
        filename = f"dynamic_{uuid.uuid4().hex[:8]}.jpg"
        file_path = wallpaper_dir / filename

        search_query = f"{self.query} wallpaper" if "wallpaper" not in self.query.lower() else self.query

        url = _first_engine_result(search_query)
        if url:
            try:
                self._download_image(url, str(file_path))
                self.download_complete.emit(str(file_path))
                return
            except Exception:
                pass

        self.download_error.emit(
            f"Could not fetch wallpaper for '{self.query}' — all engines failed"
        )



# ═══════════════════════════════════════════════════════════════════════════════
#  DESKTOP  (QMdiArea with wallpaper)
# ═══════════════════════════════════════════════════════════════════════════════


class DesktopArea(QWidget):
    """Desktop widget with layered wallpaper, QMdiArea for subwindows, and grid overlay."""

    def __init__(self) -> None:
        super().__init__()
        self._wall_label = QLabel(self)
        self._wall_label.setScaledContents(True)
        self._wall_label.lower()

        self._mdi = QMdiArea(self)
        self._mdi.setBackground(QBrush())
        self._mdi.setOption(QMdiArea.AreaOption.DontMaximizeSubWindowOnActivation, True)

        self.set_wallpaper(WALL)

    def set_wallpaper(self, image_path: str) -> None:
        from pathlib import Path
        pix = QPixmap(str(Path(image_path).resolve()))
        if not pix.isNull():
            self._wall_label.setPixmap(pix)
        else:
            print(f"[DesktopArea] Failed to load wallpaper: {Path(image_path).resolve()}")

    def tileSubWindows(self) -> None:
        self._mdi.tileSubWindows()

    def setActiveSubWindow(self, win: QWidget) -> None:
        self._mdi.setActiveSubWindow(win)

    def activeSubWindow(self) -> QWidget | None:
        return self._mdi.activeSubWindow()

    def addSubWindow(self, win: QWidget) -> QWidget:
        return self._mdi.addSubWindow(win)

    def resizeEvent(self, event: QResizeEvent) -> None:
        self._wall_label.setGeometry(0, 0, self.width(), self.height())
        self._mdi.setGeometry(0, 0, self.width(), self.height())
        super().resizeEvent(event)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h = self.width(), self.height()

        p.fillRect(0, 0, w, h, QColor(8, 12, 24, 160))

        p.setPen(QPen(QColor(20, 32, 52), 1))
        for x in range(0, w, 40):
            p.drawLine(x, 0, x, h)
        for y in range(0, h, 40):
            p.drawLine(0, y, w, y)


# ═══════════════════════════════════════════════════════════════════════════════
#  APP WINDOW  (styled QMdiSubWindow with custom title bar)
# ═══════════════════════════════════════════════════════════════════════════════


class AppTitleBar(QWidget):
    """Draggable title bar for an AppWindow."""

    def __init__(self, title: str, icon: str, win: "AppWindow") -> None:
        super().__init__()
        self._win = win
        self._drag_pos: Optional[QPoint] = None
        self.setFixedHeight(34)
        self.setObjectName("app_titlebar")
        self._build(title, icon)

    def _build(self, title: str, icon: str) -> None:
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 8, 0)
        lay.setSpacing(8)

        ico = QLabel(icon)
        ico.setStyleSheet(f"color: {_G}; font-size: 14px; background: transparent;")
        lay.addWidget(ico)

        ttl = QLabel(title)
        ttl.setStyleSheet(
            f"color: {TEXT_PRI}; font-size: 12px; font-weight: 600; background: transparent;"
        )
        lay.addWidget(ttl)
        lay.addStretch()

        for obj, sym, tip in [
            ("wm_min", "─", "Minimise"),
            ("wm_max", "□", "Maximise"),
            ("wm_close", "✕", "Close"),
        ]:
            btn = QPushButton(sym)
            btn.setObjectName(obj)
            btn.setFixedSize(24, 24)
            btn.setToolTip(tip)
            lay.addWidget(btn)
            if obj == "wm_min":
                btn.clicked.connect(self._win.showMinimized)
            elif obj == "wm_max":
                btn.clicked.connect(self._toggle_max)
            else:
                btn.clicked.connect(self._win.close)

    def _toggle_max(self) -> None:
        if self._win.isMaximized():
            self._win.showNormal()
        else:
            self._win.showMaximized()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            mdi = self._win.mdiArea()
            if mdi:
                gpos = event.globalPosition().toPoint()
                win_global = mdi.viewport().mapToGlobal(self._win.pos())
                self._drag_pos = gpos - win_global

    def mouseMoveEvent(self, event) -> None:
        if self._drag_pos and event.buttons() == Qt.MouseButton.LeftButton:
            mdi = self._win.mdiArea()
            if mdi:
                gpos = event.globalPosition().toPoint()
                new_pos = mdi.viewport().mapFromGlobal(gpos) - self._drag_pos
                self._win.move(new_pos)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_pos = None

    def mouseDoubleClickEvent(self, event) -> None:
        self._toggle_max()


class AppWindow(QMdiSubWindow):
    """Styled floating app window for the desktop."""

    def __init__(self, title: str, icon: str, content: QWidget) -> None:
        super().__init__()
        # Remove native title bar — we draw our own
        self.setWindowFlags(Qt.WindowType.SubWindow)
        self.setObjectName("app_window")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)

        self.setStyleSheet(f"""
            QMdiSubWindow {{
                background: {BG_CARD};
                border: 1px solid rgba(0,255,136,0.15);
                border-radius: 10px;
            }}
            QMdiSubWindow > QWidget {{
                background: {BG_CARD};
                border-radius: 10px;
            }}
        """)

        container = QFrame()
        container.setObjectName("app_window")
        lay = QVBoxLayout(container)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        self._title_text = title
        self._titlebar = AppTitleBar(title, icon, self)
        lay.addWidget(self._titlebar)

        content_wrap = QWidget()
        content_wrap.setStyleSheet(f"background: {BG_CARD};")
        cw_lay = QVBoxLayout(content_wrap)
        cw_lay.setContentsMargins(16, 14, 16, 14)
        cw_lay.setSpacing(0)
        cw_lay.addWidget(content)
        lay.addWidget(content_wrap)

        self.setWidget(container)

    @property
    def title(self) -> str:
        return self._title_text


# ═══════════════════════════════════════════════════════════════════════════════
#  OS TOP BAR
# ═══════════════════════════════════════════════════════════════════════════════


class OSTopBar(QWidget):
    """Draggable OS panel — logo, status, clock, window controls."""

    def __init__(self, parent_win: "SentinelOSShell") -> None:
        super().__init__()
        self._win = parent_win
        self._drag_pos: Optional[QPoint] = None
        self.setObjectName("os_topbar")
        self.setFixedHeight(36)
        self._build()

    def _build(self) -> None:
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 0, 10, 0)
        lay.setSpacing(0)

        # ── Left: logo + OS name ─────────────────────────────────────────────
        logo = QLabel("⬡")
        logo.setStyleSheet(f"color: {_G}; font-size: 18px; font-weight: 700;")
        lay.addWidget(logo)
        lay.addSpacing(6)

        name = QLabel("SENTINEL OS")
        name.setStyleSheet(
            f"color: {TEXT_PRI}; font-size: 13px; font-weight: 700; letter-spacing: 1.5px;"
        )
        lay.addWidget(name)

        ver = QLabel("  v2.1")
        ver.setStyleSheet(f"color: {TEXT_SEC}; font-size: 11px;")
        lay.addWidget(ver)

        lay.addSpacing(24)

        # Course badges
        for obj, text in [
            ("course_badge_ml", "🤖 ML"),
            ("course_badge", "💻 OS"),
            ("course_badge_net", "🌐 Networks"),
        ]:
            b = QLabel(text)
            b.setObjectName(obj)
            lay.addWidget(b)
            lay.addSpacing(6)

        lay.addStretch()

        # ── Center / right: status indicators ────────────────────────────────
        self._ai_dot = QLabel("● AI")
        self._ai_dot.setStyleSheet(f"color: {_G}; font-size: 11px; font-weight: 600;")
        lay.addWidget(self._ai_dot)
        lay.addSpacing(14)

        self._cpu_lbl = QLabel("CPU  —")
        self._cpu_lbl.setStyleSheet(
            f"color: {TEXT_SEC}; font-size: 11px; font-family: 'Consolas',monospace;"
        )
        lay.addWidget(self._cpu_lbl)
        lay.addSpacing(14)

        self._ram_lbl = QLabel("RAM  —")
        self._ram_lbl.setStyleSheet(
            f"color: {TEXT_SEC}; font-size: 11px; font-family: 'Consolas',monospace;"
        )
        lay.addWidget(self._ram_lbl)
        lay.addSpacing(20)

        self._clock = QLabel("00:00:00")
        self._clock.setStyleSheet(
            f"color: {TEXT_PRI}; font-size: 12px; font-weight: 600;"
            f" font-family: 'Consolas',monospace;"
        )
        lay.addWidget(self._clock)
        lay.addSpacing(20)

        # Window controls
        for obj, sym, slot in [
            ("wm_min", "─", self._win.showMinimized),
            ("wm_max", "□", self._toggle_max),
            ("wm_close", "✕", self._win.close),
        ]:
            btn = QPushButton(sym)
            btn.setObjectName(obj)
            btn.setFixedSize(28, 24)
            btn.clicked.connect(slot)
            lay.addWidget(btn)
            lay.addSpacing(2)

        # Live updates
        self._update_stats()
        t = QTimer(self)
        t.timeout.connect(self._update_stats)
        t.start(1500)

        ct = QTimer(self)
        ct.timeout.connect(self._tick_clock)
        ct.start(1000)

    def _toggle_max(self) -> None:
        if self._win.isMaximized():
            self._win.showNormal()
        else:
            self._win.showMaximized()

    def _tick_clock(self) -> None:
        self._clock.setText(time.strftime("%H:%M:%S"))

    def _update_stats(self) -> None:
        try:
            import psutil

            self._cpu_lbl.setText(f"CPU  {psutil.cpu_percent(interval=None):.0f}%")
            self._ram_lbl.setText(f"RAM  {psutil.virtual_memory().percent:.0f}%")
        except Exception:
            self._cpu_lbl.setText("CPU  —")
            self._ram_lbl.setText("RAM  —")

    # ── Drag to move ─────────────────────────────────────────────────────────
    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = (
                event.globalPosition().toPoint() - self._win.frameGeometry().topLeft()
            )

    def mouseMoveEvent(self, event) -> None:
        if self._drag_pos and event.buttons() == Qt.MouseButton.LeftButton:
            if not self._win.isMaximized():
                self._win.move(event.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_pos = None

    def mouseDoubleClickEvent(self, event) -> None:
        self._toggle_max()


# ═══════════════════════════════════════════════════════════════════════════════
#  OS TASKBAR
# ═══════════════════════════════════════════════════════════════════════════════


class OSTaskbar(QWidget):
    """Bottom taskbar — app launcher + active windows + system tray."""

    app_clicked = pyqtSignal(int)  # emits page index
    assistant_toggled = pyqtSignal(bool)
    startup_dialog_requested = pyqtSignal()
    mood_entered = pyqtSignal(str)


    _APPS = [
        ("⬡", "Dashboard", 0),
        ("⌨", "Terminal", 1),
        ("🔍", "Scanner", 2),
        ("🌐", "Network Map", 3),
        ("⚠", "Vulns", 4),
        ("🧠", "AI Chat", 5),
        ("🎙", "Voice", 6),
        ("📊", "Reports", 7),
        ("⚙", "AI/ML OS Lab", 8),
        ("🗑", "Smart Dustbin", 9),
        ("💣", "App Remover", 10),
        ("🛠", "System Manager", 11),
        ("📱", "Phone Tracker", 12),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("os_taskbar")
        self.setFixedHeight(56)
        self._btns: List[QPushButton] = []
        # Replace legacy button with a smooth pill‑shaped toggle switch
        self._assistant_toggle: Optional[ToggleSwitch] = None
        self._build()

    def _build(self) -> None:
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 12, 0)
        lay.setSpacing(2)

        # SENTINEL start button
        start = QPushButton("⬡")
        start.setObjectName("taskbar_btn")
        start.setFixedSize(48, 44)
        start.setStyleSheet(f"""
            QPushButton {{
                background: rgba(0,255,136,0.10);
                border: 1px solid rgba(0,255,136,0.20);
                border-radius: 8px;
                color: {_G};
                font-size: 22px;
                font-weight: 700;
            }}
            QPushButton:hover {{ background: rgba(0,255,136,0.20); }}
        """)
        lay.addWidget(start)
        lay.addWidget(start)
        # Launch Phone Tracker (safe) when clicking the home/start icon
        try:
            start.clicked.connect(lambda: QProcess.startDetached("python3", [os.path.join(_ROOT, 'phone_tracker_safe.py')]))
        except Exception:
            pass
        # Divider
        div = QFrame()
        div.setFrameShape(QFrame.Shape.VLine)
        div.setStyleSheet("background: rgba(255,255,255,0.07);")
        div.setFixedWidth(1)
        lay.addWidget(div)
        lay.addSpacing(4)

        # App launcher icons
        for icon, label, idx in self._APPS:
            btn = QPushButton(icon)
            btn.setObjectName("taskbar_btn")
            btn.setCheckable(True)
            btn.setFixedSize(44, 44)
            btn.setToolTip(label)
            btn.clicked.connect(lambda _, i=idx: self.app_clicked.emit(i))
            self._btns.append(btn)
            lay.addWidget(btn)

        lay.addStretch()
        # Startup apps configuration button
        self._startup_btn = QPushButton("🔧")
        self._startup_btn.setObjectName("taskbar_btn")
        self._startup_btn.setFixedSize(44, 44)
        self._startup_btn.setToolTip("Configure Startup Apps")
        self._startup_btn.clicked.connect(self.startup_dialog_requested.emit)
        lay.addWidget(self._startup_btn)

        # Add label for voice core toggle switch
        lbl = QLabel("🎙 VOICE CORE")
        lbl.setStyleSheet(f"color: {TEXT_SEC}; font-size: 11px; font-weight: bold; margin-right: 6px;")
        lay.addWidget(lbl)

        # Create the toggle switch and connect it to the existing signal
        self._assistant_toggle = ToggleSwitch()
        self._assistant_toggle.setToolTip("Toggle voice Assistant Mode")
        self._assistant_toggle.toggled.connect(self.assistant_toggled.emit)
        lay.addWidget(self._assistant_toggle)
        lay.addSpacing(8)

        from PyQt6.QtWidgets import QLineEdit

        # Add Mood Bar (Semantic Theme Input)
        self.mood_input = QLineEdit()
        self.mood_input.setObjectName("mood_input")
        self.mood_input.setPlaceholderText("Enter mood (focus, calm, energy)...")
        self.mood_input.setFixedWidth(220)
        self.mood_input.setFixedHeight(34)
        self.mood_input.setStyleSheet(f"""
            QLineEdit {{
                background: rgba(255,255,255,0.04);
                border: 1px solid rgba(168,85,247,0.15);
                border-radius: 6px;
                color: {TEXT_PRI};
                padding: 4px 10px;
                font-family: 'Segoe UI'; font-size: 12px;
            }}
            QLineEdit:focus {{ border-color: {_P}; background: rgba(168,85,247,0.08); }}
        """)
        self.mood_input.returnPressed.connect(lambda: self.mood_entered.emit(self.mood_input.text().strip().lower()))
        lay.addWidget(self.mood_input)
        lay.addSpacing(8)

        # Right: quick scan pill

        self._scan_input = QLineEdit()
        # Quick scan input next to fan control
        self._scan_input.setPlaceholderText("Quick scan target...")
        self._scan_input.setFixedWidth(180)
        self._scan_input.setFixedHeight(34)
        self._scan_input.setStyleSheet(f"""
            QLineEdit {{
                background: rgba(255,255,255,0.04);
                border: 1px solid rgba(0,255,136,0.15);
                border-radius: 6px;
                color: {TEXT_PRI};
                padding: 4px 10px;
                font-family: 'Segoe UI'; font-size: 12px;
            }}
            QLineEdit:focus {{ border-color: {_G}; }}
        """)
        self._scan_input.setPlaceholderText("Quick scan target...")
        self._scan_input.setFixedWidth(180)
        self._scan_input.setFixedHeight(34)
        
        lay.addWidget(self._scan_input)
        # Add fan control widget
        self.fan_control = FanControlWidget()
        lay.addWidget(self.fan_control)
        lay.addSpacing(4)
        lay.addSpacing(4)

    def set_active(self, idx: int) -> None:
        for i, btn in enumerate(self._btns):
            btn.setChecked(i == idx)

    def get_scan_target(self) -> str:
        return self._scan_input.text().strip()

    def clear_scan(self) -> None:
        self._scan_input.clear()

    def set_assistant_active(self, active: bool) -> None:
        if self._assistant_toggle:
            self._assistant_toggle.blockSignals(True)
            self._assistant_toggle.setChecked(active)
            self._assistant_toggle.blockSignals(False)


# ═══════════════════════════════════════════════════════════════════════════════
#  MAIN OS SHELL
# ═══════════════════════════════════════════════════════════════════════════════


class SentinelOSShell(QMainWindow):
    """Frameless full-desktop OS shell for SentinelOS."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("SentinelOS")
        # Frameless — we own the entire display
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setStyleSheet(OS_STYLESHEET)
        self._windows: Dict[int, AppWindow] = {}
        self._last_scan_hosts: List[dict] = []
        self._assistant_mode_active = False
        self._build_ui()
        # Initialise assistant mode tracking and the full‑screen overlay
        self._assistant_mode_active = False
        self._assistant_overlay = AssistantOverlay(self)
        # Initialise hardware fan controller
        self.fan_controller = FanController(pwm_path="/sys/class/hwmon/hwmon0/pwm1")
        self.fan_controller.start()
        # Connect fan controller signals to UI widget
        self.fan_controller.speed_changed.connect(self._taskbar.fan_control.update_speed)
        self.fan_controller.error.connect(self._taskbar.fan_control.show_error)
        self._taskbar.fan_control.speed_requested.connect(self.fan_controller.set_speed)
        self._taskbar.fan_control.auto_requested.connect(self.fan_controller.enable_auto)
        self._assistant_overlay.hide()
        self._assistant_state_timer = QTimer(self)
        self._assistant_state_timer.setInterval(1000)
        self._assistant_state_timer.timeout.connect(self._sync_assistant_mode_state)
        self._assistant_state_timer.start()
        self.showMaximized()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "_assistant_overlay") and self._assistant_overlay:
            self._assistant_overlay.setGeometry(self.rect())
            if self._assistant_mode_active:
                self._assistant_overlay.raise_()

    # ── Boot ──────────────────────────────────────────────────────────────────

    def _boot_brain(self) -> None:
        def _boot():
            try:
                from core.brain.sentinel_brain import get_brain

                get_brain()
            except Exception as e:
                log.warning("Brain boot: %s", e)

        threading.Thread(target=_boot, daemon=True).start()

    def on_brain_response(self, user_text: str, response: str) -> None:
        if hasattr(self, "_ai_rail"):
            self._ai_rail.inject_response(user_text, response)

    def _update_status(self, text: str) -> None:
        if hasattr(self, "_status_label"):
            self._status_label.setText(text)

    def announce_task_journal(self) -> None:
        pass  # handled by AI rail on first message

    # ── UI build ──────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # OS top bar
        self._topbar = OSTopBar(self)
        root.addWidget(self._topbar)

        # Middle: desktop + AI rail
        mid = QHBoxLayout()
        mid.setContentsMargins(0, 0, 0, 0)
        mid.setSpacing(0)

        self._desktop = DesktopArea()
        mid.addWidget(self._desktop)

        from ui.dashboard.main_window import MiniAIRail

        self._ai_rail = MiniAIRail()
        self._ai_rail.set_context_provider(self._build_screen_context)
        self._ai_rail.mood_command.connect(self._process_semantic_mood)
        mid.addWidget(self._ai_rail)

        mid_w = QWidget()
        mid_w.setLayout(mid)
        root.addWidget(mid_w)

        # OS taskbar
        self._taskbar = OSTaskbar()
        self._taskbar.startup_dialog_requested.connect(self._open_startup_dialog)
        self._taskbar.app_clicked.connect(self._launch_app)
        self._taskbar.assistant_toggled.connect(self._set_assistant_mode)
        self._taskbar._scan_input.returnPressed.connect(self._quick_scan)
        self._taskbar.mood_entered.connect(self._process_semantic_mood)
        root.addWidget(self._taskbar)

        self._status_bar = QFrame()
        self._status_bar.setObjectName("card")
        self._status_bar.setFixedHeight(34)
        status_lay = QHBoxLayout(self._status_bar)
        status_lay.setContentsMargins(12, 6, 12, 6)
        self._status_label = QLabel("System ready · Smart Terminal online · Agents active")
        self._status_label.setStyleSheet("color: #00ff88; font-size: 11px; font-weight: 700;")
        status_lay.addWidget(self._status_label)
        status_lay.addStretch()
        self._status_hint = QLabel("Try: show capabilities | run pwd | pip install requests")
        self._status_hint.setStyleSheet("color: #64748b; font-size: 11px;")
        status_lay.addWidget(self._status_hint)
        root.addWidget(self._status_bar)

        # Launch default windows
        self._launch_defaults()
        self._update_status("System ready · Smart Terminal online · Agents active")

        from core.engine.bus import EventBus
        self.bus = EventBus.get_instance()
        self.bus.event_emitted.connect(self.route_event)

    def route_event(self, topic: str, data: dict) -> None:
        if topic == "vision.data":
            if data.get("dim_screen"):
                try:
                    from core.system.backlight import LinuxBacklightManager
                    LinuxBacklightManager.set_brightness(15)
                except Exception: pass
            else:
                try:
                    from core.system.backlight import LinuxBacklightManager
                    LinuxBacklightManager.set_brightness(90)
                except Exception: pass
            
            if data.get("lock_trigger"):
                # Demo mode: ignore screen lock so it doesn't interrupt the presentation
                print("[SentinelOS] Simulated lock-session triggered.")

        elif topic == "voice.data":
            if hasattr(self, "_voice_ripple"):
                self._voice_ripple.set_db(data["db_level"])
            
            action = data.get("new_action")
            if action and hasattr(self, "_voice_log"):
                self._voice_log.append(f'<p style="color:#a855f7;">[ACTION] {action}</p>')

    def _launch_defaults(self) -> None:
        """Open Dashboard + AI Chat on startup, pre-arranged."""
        # Launch user‑selected startup apps (default: Dashboard + AI Chat)
        for idx in self._load_startup_config():
            self._launch_app(idx)
        QTimer.singleShot(200, self._tile_windows)

    def _tile_windows(self) -> None:
        self._desktop.tileSubWindows()

    def _set_assistant_mode(self, enabled: bool) -> None:
        """Enter or exit Assistant (full‑screen) mode.

        The toggle switch drives this slot. When *enabled* we show the overlay
        that contains the central core and ripple rings; when disabled we hide
        it and restore the normal UI layout.
        """
        self._assistant_mode_active = enabled
        self._taskbar.set_assistant_active(enabled)
        if enabled:
            self._assistant_overlay.setGeometry(self.rect())
            self._assistant_overlay.show()
            self._assistant_overlay.raise_()
            self._assistant_overlay.start_animation()
        else:
            self._assistant_overlay.stop_animation()
            self._assistant_overlay.hide()
        try:
            from core.brain.sentinel_brain import get_brain

            brain = get_brain()
            if enabled:
                mic_ok = getattr(getattr(brain, "_stt", None), "_available", False)
                if not mic_ok:
                    # ── Text-mode assistant — no mic needed ──────────────────
                    self._assistant_mode_active = True
                    self._taskbar.set_assistant_active(True)
                    self._launch_app(6)          # open Voice app window
                    if hasattr(self, "_ai_rail"):
                        self._ai_rail.show()
                        self._ai_rail.inject_response(
                            "Assistant Mode",
                            "🎙 Assistant Mode ON (text input). No microphone detected — "
                            "use the Voice panel to type commands. I'll respond instantly.",
                        )
                    return

                brain.start_voice_loop(on_response=self.on_brain_response)
                self._assistant_mode_active = True
                self._taskbar.set_assistant_active(True)
                brain.speak(
                    "Assistant Mode is on. Say Sentinel followed by your command. "
                    "Say stop listening to turn it off."
                )
                if hasattr(self, "_ai_rail"):
                    self._ai_rail.inject_response(
                        "Assistant Mode",
                        "🎙 Voice command mode is ACTIVE. Say 'Sentinel' before each command.",
                    )
            else:
                brain.stop_voice_loop()
                self._assistant_mode_active = False
                self._taskbar.set_assistant_active(False)
                brain.speak("Assistant Mode is off. You can keep using the terminal or AI chat.")
                if hasattr(self, "_ai_rail"):
                    self._ai_rail.show()
                    self._ai_rail.inject_response(
                        "Assistant Mode",
                        "Assistant Mode is off. Typed commands remain available.",
                    )
        except Exception as e:
            log.warning("Assistant mode toggle failed: %s", e)
            self._assistant_mode_active = False
            self._taskbar.set_assistant_active(False)
            if hasattr(self, "_ai_rail"):
                self._ai_rail.inject_response(
                    "Assistant Mode",
                    f"Could not start assistant mode: {e}",
                )

    def _sync_assistant_mode_state(self) -> None:
        try:
            from core.brain.sentinel_brain import get_brain

            active = bool(get_brain().voice_loop_active)
        except Exception:
            active = False
        if active != self._assistant_mode_active:
            self._set_assistant_mode(active)

    # ── App launcher ──────────────────────────────────────────────────────────

    _APP_DEFS = [
        ("Dashboard", "⬡", None),  # built dynamically
        ("Terminal", "⌨", None),
        ("Scanner", "🔍", None),
        ("Network Map", "🌐", None),
        ("Vulns", "⚠", None),
        ("AI Chat", "🧠", None),
        ("Voice", "🎙", None),
        ("Reports", "📊", None),
        ("AI/ML OS Lab", "⚙", None),
        ("Smart Dustbin", "🗑", None),
        ("App Remover", "💣", None),
        ("System Manager", "⚙", None),
        ("Phone Tracker", "📱", None),
    ]

    def _load_startup_config(self) -> List[int]:
        """Read `config/startup_apps.json` and return a list of app indices.
        If the file is missing or malformed, fall back to the default
        `[0, 5]` (Dashboard + AI Chat)."""
        cfg_path = os.path.join(_ROOT, "config", "startup_apps.json")
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return data
        except Exception:
            pass
        return [0, 5]

    def _open_startup_dialog(self) -> None:
        """Dialog to toggle which apps launch on startup and persist the selection."""
        dlg = QDialog(self)
        dlg.setWindowTitle("Configure Startup Apps")
        lay = QVBoxLayout(dlg)
        from PyQt6.QtWidgets import QCheckBox
        
        apps = self._APP_DEFS
        checks = []
        for i, (name, icon, _) in enumerate(apps):
            cb = QCheckBox(f"{icon} {name}")
            cb.setChecked(i in self._load_startup_config())
            lay.addWidget(cb)
            checks.append((i, cb))
        
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        lay.addWidget(btns)
        if dlg.exec():
            new_config = [i for i, cb in checks if cb.isChecked()]
            # Save to file
            cfg_path = os.path.join(_ROOT, "config", "startup_apps.json")
            os.makedirs(os.path.dirname(cfg_path), exist_ok=True)
            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump(new_config, f, indent=2)
            log.info("Startup config saved: %s", new_config)

    def _make_content(self, idx: int) -> QWidget:
        """Instantiate the content widget for a given app index."""
        from ui.dashboard.main_window import (
            _CYAN,
            _GREEN,
            _PURPLE,
            AITerminalWidget,
            DashboardPage,
            NetworkMapWidget,
            ScanPanel,
            SmartOSFeatureLab,
        )
        from ui.styles.theme import TEXT_SEC

        if idx == 0:
            page = DashboardPage()
            # DashboardPage._quick_scan / _ask_ai / _gen_report / _open_journal
            # each do getattr(self, "_*_requested", None) before calling — these
            # callbacks are the correct hook point. No bug here.
            page._quick_scan_requested = lambda: self._launch_app(2)
            page._ask_ai_requested = lambda: self._launch_app(5)
            page._lab_requested = lambda: self._launch_app(8)
            page._report_requested = lambda: self._launch_app(7)
            page._journal_requested = self._show_journal
            return page

        elif idx == 1:
            try:
                speak = None
                try:
                    from core.brain.sentinel_brain import get_brain

                    speak = get_brain().speak
                except Exception:
                    pass
                from ui.components.smart_terminal import SmartTerminalWidget

                return SmartTerminalWidget(speak_fn=speak)
            except Exception as e:
                from PyQt6.QtWidgets import QLabel

                return QLabel(f"Terminal unavailable: {e}")

        elif idx == 2:
            sp = ScanPanel()
            sp.scan_done.connect(self._on_scan_result)
            return sp

        elif idx == 3:
            w = QWidget()
            lay = QVBoxLayout(w)
            lay.setContentsMargins(0, 0, 0, 0)
            nm = NetworkMapWidget()
            lay.addWidget(nm)
            return w

        elif idx == 4:
            return self._build_vuln_widget()

        elif idx == 5:
            return AITerminalWidget()

        elif idx == 6:
            return self._build_voice_widget()

        elif idx == 7:
            return self._build_report_widget()

        elif idx == 8:
            return SmartOSFeatureLab()

        elif idx == 9:
            from ui.components.smart_dustbin import SmartDustbinWidget
            return SmartDustbinWidget()

        elif idx == 10:
            from ui.components.app_remover import AppRemoverWidget
            return AppRemoverWidget()

        elif idx == 11:
            from ui.widgets.process_manager import SmartProcessManagerWidget
            return SmartProcessManagerWidget()

        elif idx == 12:
            # Phone Tracker widget (safe, offline)
            from PyQt6.QtWidgets import (
                QTextEdit,
                QLineEdit,
                QPushButton,
                QHBoxLayout,
                QVBoxLayout,
                QLabel,
                QWidget,
            )
            import threading
            try:
                from phone_tracker_safe import SafeDB, PhoneTrackerSafe, generate_map
            except Exception:
                SafeDB = PhoneTrackerSafe = None

            class PhoneTrackerWidget(QWidget):
                def __init__(self, parent=None):
                    super().__init__(parent)
                    self.db = SafeDB(os.path.join(_ROOT, 'phone_intel_safe.db')) if SafeDB else None
                    self.engine = PhoneTrackerSafe(self.db) if PhoneTrackerSafe else None
                    lay = QVBoxLayout(self)
                    lay.setContentsMargins(0,0,0,0)
                    top = QHBoxLayout()
                    self.input = QLineEdit()
                    self.input.setPlaceholderText('+14155551234')
                    self.run_btn = QPushButton('Analyze')
                    self.map_btn = QPushButton('Open Map')
                    self.map_btn.setEnabled(False)
                    top.addWidget(QLabel('Phone:'))
                    top.addWidget(self.input)
                    top.addWidget(self.run_btn)
                    top.addWidget(self.map_btn)
                    lay.addLayout(top)
                    self.out = QTextEdit()
                    self.out.setReadOnly(True)
                    lay.addWidget(self.out)

                    self.run_btn.clicked.connect(self.on_run)
                    self.map_btn.clicked.connect(self.on_map)
                    self._last_map = None

                def on_run(self):
                    num = self.input.text().strip()
                    if not num or not self.engine:
                        self.out.append('Engine unavailable or empty input')
                        return
                    self.run_btn.setEnabled(False)
                    self.out.append(f'Analyzing {num}...')
                    threading.Thread(target=self._run_bg, args=(num,), daemon=True).start()

                def _run_bg(self, num):
                    try:
                        res = self.engine.analyze(num)
                        # update UI in main thread
                        from PyQt6.QtCore import QTimer
                        QTimer.singleShot(0, lambda: self._on_result(res))
                    except Exception as e:
                        from PyQt6.QtCore import QTimer
                        QTimer.singleShot(0, lambda: self.out.append(f'Error: {e}'))
                        QTimer.singleShot(0, lambda: self.run_btn.setEnabled(True))

                def _on_result(self, res):
                    import json
                    self.out.append(json.dumps(res, indent=2, ensure_ascii=False))
                    self._last_map = None
                    if res.get('coordinates'):
                        # generate map file
                        try:
                            path = generate_map(res)
                            self._last_map = path
                            self.map_btn.setEnabled(bool(path))
                        except Exception:
                            self.map_btn.setEnabled(False)
                    else:
                        self.map_btn.setEnabled(False)
                    self.run_btn.setEnabled(True)

                def on_map(self):
                    if self._last_map:
                        from PyQt6.QtGui import QDesktopServices
                        from PyQt6.QtCore import QUrl
                        QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.abspath(self._last_map)))

            return PhoneTrackerWidget()

        w = QWidget()
        QLabel("Coming soon", w)
        return w

    def _launch_app(self, idx: int) -> None:
        """Open app window or focus if already open."""
        self._taskbar.set_active(idx)

        if idx in self._windows:
            win = self._windows[idx]
            if win.isMinimized():
                win.showNormal()
            win.setFocus()
            self._desktop.setActiveSubWindow(win)
            return

        title, icon, _ = self._APP_DEFS[idx]
        content = self._make_content(idx)
        win = AppWindow(title, icon, content)
        self._desktop.addSubWindow(win)

        # Default size per app
        sizes = {
            0: (820, 560),
            1: (780, 520),
            2: (760, 500),
            3: (800, 480),
            4: (820, 440),
            5: (700, 520),
            6: (600, 460),
            7: (700, 480),
            8: (980, 620),
            9: (820, 560),
            10: (820, 560),
            11: (900, 620),
        }
        w, h = sizes.get(idx, (720, 480))
        win.resize(w, h)
        win.show()
        self._windows[idx] = win

        win.destroyed.connect(lambda _, i=idx: self._windows.pop(i, None))

    def _process_semantic_mood(self, mood: str) -> None:
        if not mood: return

        if hasattr(self, "_ai_rail"):
            self._ai_rail.inject_response(
                "Theme Engine",
                f"🌐 Searching for '{mood}' wallpaper…"
            )

        self._downloader = WallpaperDownloaderWorker(mood)
        self._downloader.download_complete.connect(self._on_dynamic_wallpaper_downloaded)
        self._downloader.download_error.connect(self._on_dynamic_wallpaper_error)
        self._downloader.start()
        self._taskbar.mood_input.clear()

    def _on_dynamic_wallpaper_downloaded(self, filepath: str) -> None:
        if hasattr(self, "_desktop"):
            self._desktop.set_wallpaper(filepath)
        if hasattr(self, "_ai_rail"):
            self._ai_rail.inject_response("Theme Engine", "✅ Dynamic wallpaper applied!")

    def _on_dynamic_wallpaper_error(self, error: str) -> None:
        if hasattr(self, "_ai_rail"):
            self._ai_rail.inject_response("Theme Engine", f"❌ Failed to download wallpaper: {error}")



    def _quick_scan(self) -> None:
        target = self._taskbar.get_scan_target()
        if not target:
            return
        self._taskbar.clear_scan()
        self._launch_app(2)
        QTimer.singleShot(300, lambda: self._inject_scan_target(target))

    def _on_scan_result(self, hosts: list) -> None:
        """Propagate scan results to NetworkMapWidget (idx=3) and vulns (idx=4)."""
        from ui.dashboard.main_window import NetworkMapWidget

        self._last_scan_hosts = list(hosts)
        nm_win = self._windows.get(3)
        if nm_win:
            nm = nm_win.findChild(NetworkMapWidget)
            if nm:
                for h in hosts:
                    nm.add_host(
                        h.get("ip", "?"),
                        h.get("hostname", ""),
                        float(len(h.get("ports", []))) * 0.5,  # rough risk score
                    )
        # Refresh vulns table if any host has open ports
        if any(h.get("ports") for h in hosts):
            self._launch_app(4)

    def _build_screen_context(self) -> str:
        active = self._desktop.activeSubWindow()
        open_windows = []
        for idx, win in sorted(self._windows.items()):
            state = "minimized" if win.isMinimized() else "open"
            marker = "active" if win is active else state
            open_windows.append(f"{idx}: {win.title} ({marker}, {win.width()}x{win.height()})")

        scan_summary = "No completed scan in this session."
        if self._last_scan_hosts:
            host_count = len(self._last_scan_hosts)
            port_count = sum(len(h.get("ports", [])) for h in self._last_scan_hosts)
            risky_hosts = [
                h.get("ip", "?")
                for h in self._last_scan_hosts
                if len(h.get("ports", [])) >= 3
            ][:5]
            scan_summary = (
                f"Last scan found {host_count} host(s), {port_count} open port(s)."
            )
            if risky_hosts:
                scan_summary += f" Higher-attention hosts: {', '.join(risky_hosts)}."

        try:
            import psutil

            system = (
                f"CPU {psutil.cpu_percent(interval=None):.0f}%, "
                f"RAM {psutil.virtual_memory().percent:.0f}%, "
                f"Disk {psutil.disk_usage('/').percent:.0f}%."
            )
        except Exception:
            system = "Live system metrics unavailable."

        return "\n".join(
            [
                "Open SentinelOS windows:",
                "\n".join(open_windows) if open_windows else "None.",
                f"Active window: {active.title if isinstance(active, AppWindow) else 'None'}.",
                f"Quick scan input: {self._taskbar.get_scan_target() or 'empty'}.",
                scan_summary,
                system,
            ]
        )

    def _inject_scan_target(self, target: str) -> None:
        from ui.dashboard.main_window import ScanPanel

        win = self._windows.get(2)
        if not win:
            return
        # Find ScanPanel inside the subwindow
        sp = win.findChild(ScanPanel)
        if sp:
            sp._target_input.setText(target)
            sp._start_scan()

    def _show_journal(self) -> None:
        try:
            from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QVBoxLayout

            from ui.components.task_journal_panel import TaskJournalPanel

            dlg = QDialog(self)
            dlg.setWindowTitle("Task Journal")
            dlg.resize(700, 500)
            dlg.setStyleSheet(OS_STYLESHEET)
            dl = QVBoxLayout(dlg)
            dl.addWidget(TaskJournalPanel())
            btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
            btns.rejected.connect(dlg.reject)
            dl.addWidget(btns)
            dlg.exec()
        except Exception as e:
            log.warning("Journal dialog: %s", e)

    # ── Page content builders ─────────────────────────────────────────────────

    def _build_vuln_widget(self) -> QWidget:
        from PyQt6.QtGui import QColor
        from PyQt6.QtWidgets import (
            QHBoxLayout,
            QHeaderView,
            QTableWidget,
            QTableWidgetItem,
            QVBoxLayout,
        )

        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(12)

        hdr = QHBoxLayout()
        t = QLabel("THREAT INTELLIGENCE")
        t.setObjectName("section_title")
        hdr.addWidget(t)
        hdr.addStretch()
        nb = QLabel("Networks Module")
        nb.setObjectName("course_badge_net")
        hdr.addWidget(nb)
        lay.addLayout(hdr)

        tbl = QTableWidget(0, 5)
        tbl.setHorizontalHeaderLabels(
            ["CVE ID", "CVSS", "Severity", "Service", "Description"]
        )
        tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        tbl.verticalHeader().setVisible(False)
        tbl.setAlternatingRowColors(True)
        for cve, cvss, sev, svc, desc in [
            (
                "CVE-2017-0144",
                "9.8",
                "Critical",
                "SMB/445",
                "EternalBlue — RCE via SMB",
            ),
            (
                "CVE-2014-0160",
                "7.5",
                "High",
                "HTTPS/443",
                "Heartbleed — OpenSSL memory leak",
            ),
            ("CVE-2021-44228", "10.0", "Critical", "HTTP/8080", "Log4Shell — JNDI RCE"),
            ("CVE-2019-0708", "9.8", "Critical", "RDP/3389", "BlueKeep — Pre-auth RCE"),
        ]:
            r = tbl.rowCount()
            tbl.insertRow(r)
            tbl.setItem(r, 0, QTableWidgetItem(cve))
            si = QTableWidgetItem(cvss)
            si.setForeground(QColor(_R if float(cvss) >= 9 else ORANGE))
            tbl.setItem(r, 1, si)
            sevi = QTableWidgetItem(sev)
            sevi.setForeground(QColor(_R if sev == "Critical" else ORANGE))
            tbl.setItem(r, 2, sevi)
            tbl.setItem(r, 3, QTableWidgetItem(svc))
            tbl.setItem(r, 4, QTableWidgetItem(desc))
        lay.addWidget(tbl)
        return w

    def _build_voice_widget(self) -> QWidget:
        import threading
        from PyQt6.QtWidgets import QTextEdit, QLineEdit

        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)

        # ── Header ───────────────────────────────────────────────────────────
        hdr = QHBoxLayout()
        t = QLabel("VOICE AGENT")
        t.setObjectName("section_title")
        hdr.addWidget(t)
        hdr.addStretch()
        mb = QLabel("ML Module")
        mb.setObjectName("course_badge_ml")
        hdr.addWidget(mb)
        lay.addLayout(hdr)

        # ── Check mic availability ────────────────────────────────────────────
        mic_available = False
        try:
            from core.brain.sentinel_brain import get_brain as _gb
            mic_available = getattr(getattr(_gb(), "_stt", None), "_available", False)
        except Exception:
            pass

        # ── Card ─────────────────────────────────────────────────────────────
        card = QFrame()
        card.setObjectName("card_purple")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(32, 28, 32, 28)
        cl.setSpacing(18)

        if mic_available:
            _status_text = "\U0001f399 SENTINEL VOICE AGENT \u2014 Microphone Ready"
            _status_color = _P
        else:
            _status_text = "\u2328  SENTINEL VOICE AGENT \u2014 Text Input Mode"
            _status_color = _C

        # Close button for the assistant panel
        close_btn = QPushButton("✖")
        close_btn.setObjectName("danger_btn")
        close_btn.setFixedSize(30, 30)
        close_btn.clicked.connect(lambda: w.window().close())
        header_layout = QHBoxLayout()
        header_layout.addStretch()
        header_layout.addWidget(close_btn)
        cl.addLayout(header_layout)

        status = QLabel(_status_text)
        status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        status.setStyleSheet(f"color: {_status_color}; font-size: 17px; font-weight: 700;")
        cl.addWidget(status)

        self._voice_ripple = VoiceRippleCanvas()
        # Startup apps button (opens config dialog)
        self._startup_btn = QPushButton()
        self._startup_btn.setObjectName("taskbar_btn")
        self._startup_btn.setToolTip("Configure startup apps")
        self._startup_btn.setIcon(QIcon(_ROOT + "/ui/assets/startup_icon.png"))
        self._startup_btn.setStyleSheet("border: none;")
        self._startup_btn.clicked.connect(self._open_startup_dialog)
        self._taskbar.layout().addWidget(self._startup_btn, alignment=Qt.AlignmentFlag.AlignRight)
        self._taskbar.layout().addWidget(self._taskbar.fan_control, alignment=Qt.AlignmentFlag.AlignRight)
        
        cl.addWidget(self._voice_ripple, alignment=Qt.AlignmentFlag.AlignCenter)
        
        self._voice_log = QTextEdit()
        self._voice_log.setReadOnly(True)
        self._voice_log.setFixedHeight(120)
        self._voice_log.setStyleSheet(f"""
            background: rgba(0,0,0,0.35);
            border: 1px solid rgba(168,85,247,0.20);
            border-radius: 8px; color: {TEXT_PRI};
            font-family: 'Consolas', monospace; font-size: 11px; padding: 10px;
        """)
        self._voice_log.setPlaceholderText("Whisper action to-dos appear here...")
        cl.addWidget(self._voice_log)

        # ── Conversation log ──────────────────────────────────────────────────
        log_view = QTextEdit()
        log_view.setReadOnly(True)
        log_view.setFixedHeight(200)
        log_view.setStyleSheet(f"""
            background: rgba(0,0,0,0.35);
            border: 1px solid rgba(168,85,247,0.20);
            border-radius: 8px; color: {TEXT_PRI};
            font-family: 'Consolas', monospace; font-size: 11px; padding: 10px;
        """)
        log_view.setPlaceholderText("Voice / text exchanges appear here\u2026")

        def _do_chat(text: str) -> None:
            if not text.strip():
                return
            status.setText(f"\U0001f9e0 Processing: {text[:40]}\u2026")
            status.setStyleSheet(f"color: {_C}; font-size: 15px; font-weight: 700;")
            log_view.append(f'<p style="color:{_C};">\u25b6 You: {text}</p>')

            def _bg() -> None:
                try:
                    from core.brain.sentinel_brain import get_brain
                    resp = get_brain().chat(text)
                    QTimer.singleShot(0, lambda: log_view.append(
                        f'<p style="color:{_P};">\U0001f916 SENTINEL: {resp[:300]}</p>'
                    ))
                    QTimer.singleShot(0, lambda: status.setText(_status_text))
                    QTimer.singleShot(0, lambda: status.setStyleSheet(
                        f"color: {_status_color}; font-size: 17px; font-weight: 700;"
                    ))
                except Exception as e:
                    QTimer.singleShot(0, lambda: status.setText(f"Error: {e}"))
                finally:
                    pass

            threading.Thread(target=_bg, daemon=True).start()

        # ── Input controls (mic or text) ──────────────────────────────────────
        if mic_available:
            mic_btn = QPushButton("\U0001f399  Click to Speak")
            mic_btn.setFixedHeight(58)
            mic_btn.setStyleSheet(f"""
                QPushButton {{
                    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                        stop:0 {_P}, stop:1 {_C});
                    color: #fff; border: none; border-radius: 29px;
                    font-size: 16px; font-weight: 700;
                }}
                QPushButton:pressed {{
                    background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                        stop:0 {_C}, stop:1 {_P});
                }}
            """)

            def _listen() -> None:
                status.setText("\U0001f534  Listening\u2026")
                status.setStyleSheet(f"color: {_R}; font-size: 18px; font-weight: 700;")

                def _do() -> None:
                    try:
                        from core.voice.stt_engine import STTEngine
                        heard = STTEngine().listen(8)
                        if heard:
                            QTimer.singleShot(0, lambda: _do_chat(heard))
                        else:
                            QTimer.singleShot(
                                0, lambda: status.setText("No speech detected \u2014 try again.")
                            )
                    except Exception as exc:
                        QTimer.singleShot(0, lambda: status.setText(f"Mic error: {exc}"))
                    finally:
                        pass

                threading.Thread(target=_do, daemon=True).start()

            mic_btn.clicked.connect(_listen)
            cl.addWidget(mic_btn)
        else:
            no_mic = QLabel("\U0001f4f5  No microphone detected \u2014 text input mode active")
            no_mic.setAlignment(Qt.AlignmentFlag.AlignCenter)
            no_mic.setStyleSheet(f"color: {ORANGE}; font-size: 12px;")
            cl.addWidget(no_mic)

            text_row = QHBoxLayout()
            text_in = QLineEdit()
            text_in.setPlaceholderText("Type a command to SENTINEL\u2026 (Enter to send)")
            text_in.setFixedHeight(46)
            text_in.setStyleSheet(f"""
                QLineEdit {{
                    background: rgba(0,212,255,0.08);
                    border: 1px solid rgba(0,212,255,0.35);
                    border-radius: 8px; color: {TEXT_PRI};
                    font-size: 14px; padding: 0 14px;
                }}
                QLineEdit:focus {{
                    border-color: rgba(0,212,255,0.70);
                    background: rgba(0,212,255,0.13);
                }}
            """)
            send_btn = QPushButton("Send \u25b6")
            send_btn.setFixedSize(88, 46)
            send_btn.setStyleSheet(f"""
                QPushButton {{
                    background: rgba(168,85,247,0.18);
                    border: 1px solid rgba(168,85,247,0.40);
                    border-radius: 8px; color: {_P};
                    font-size: 13px; font-weight: 700;
                }}
                QPushButton:hover {{ background: rgba(168,85,247,0.30); }}
            """)

            def _send_text() -> None:
                txt = text_in.text().strip()
                if txt:
                    text_in.clear()
                    _do_chat(txt)

            text_in.returnPressed.connect(_send_text)
            send_btn.clicked.connect(_send_text)
            text_row.addWidget(text_in)
            text_row.addWidget(send_btn)
            cl.addLayout(text_row)

        # ── Assistant mode toggle ─────────────────────────────────────────────
        mode_btn = QPushButton("\U0001f9e0  Toggle Assistant Mode")
        mode_btn.setFixedHeight(44)
        mode_btn.setStyleSheet(f"""
            QPushButton {{
                background: rgba(0,255,136,0.10);
                border: 1px solid rgba(0,255,136,0.25);
                border-radius: 8px; color: {_G};
                font-size: 13px; font-weight: 700;
            }}
            QPushButton:hover {{ background: rgba(0,255,136,0.18); }}
        """)
        mode_btn.clicked.connect(
            lambda: self._set_assistant_mode(not self._assistant_mode_active)
        )
        cl.addWidget(mode_btn)
        cl.addWidget(log_view)
        lay.addWidget(card)
        return w
    def _build_report_widget(self) -> QWidget:
        import threading

        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)

        t = QLabel("REPORTS & EXPORT")
        t.setObjectName("section_title")
        lay.addWidget(t)

        card = QFrame()
        card.setObjectName("card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(22, 20, 22, 20)
        cl.setSpacing(14)

        desc = QLabel(
            "Generate professional penetration test reports from completed scans."
        )
        desc.setStyleSheet(f"color: {TEXT_SEC};")
        cl.addWidget(desc)

        row = QHBoxLayout()
        row.setSpacing(10)
        status_lbl = QLabel("")
        status_lbl.setStyleSheet(f"color: {_G}; font-size: 12px;")
        for fmt, label, icon in [
            ("html", "HTML Report", "🌐"),
            ("markdown", "Markdown", "📝"),
            ("json", "JSON Export", "{ }"),
        ]:
            b = QPushButton(f"{icon}  {label}")
            b.setObjectName("action_btn" if fmt == "html" else "ghost_btn")
            b.setFixedHeight(40)

            def _gen(f=fmt):
                def _do():
                    try:
                        from reporting.report_builder import ReportBuilder

                        rb = ReportBuilder()
                        content = rb.build_report(
                            {"target": "Last Scan", "tool_results": {}}, format=f
                        )
                        path = f"/tmp/sentinel_report.{f}"
                        rb.save_report(content, path)
                        status_lbl.setText(f"✓ Saved: {path}")
                    except Exception as ex:
                        status_lbl.setText(f"Error: {ex}")

                threading.Thread(target=_do, daemon=True).start()

            # clicked emits checked:bool — swallow it; capture current _gen via default
            b.clicked.connect(lambda *_, fn=_gen: fn())
            row.addWidget(b)
        row.addStretch()
        cl.addLayout(row)
        cl.addWidget(status_lbl)
        lay.addWidget(card)
        return w
