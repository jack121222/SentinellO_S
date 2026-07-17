"""SmartDustbinWidget — Premium junk-cleaner UI for SentinelOS.

States (QStackedWidget pages)
──────────────────────────────
  0 · IDLE     — disk-ring dashboard + health score + action buttons
  1 · SCANNING — live category list building as scan threads report
  2 · READY    — category list with sizes + total + "Clean Now"
  3 · CLEANING — progress bar + live counters
  4 · DONE     — completion summary with stats

Workers run in QThread so the GUI never blocks.
"""
from __future__ import annotations

import copy
import shutil
import time
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional

from PyQt6.QtCore import (
    QEasingCurve,
    QPropertyAnimation,
    QRectF,
    QThread,
    Qt,
    QTimer,
    pyqtProperty,
    pyqtSignal,
)
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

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


# ── Utilities ─────────────────────────────────────────────────────────────────

def _fmt_size(b: int) -> str:
    """Return a human-readable byte count (e.g. '3.2 GB')."""
    val = float(b)
    for unit in ("B", "KB", "MB", "GB"):
        if val < 1024:
            return f"{val:.1f} {unit}"
        val /= 1024
    return f"{val:.1f} TB"


def _fmt_count(n: int) -> str:
    """Return a compact integer representation (e.g. '18.2K')."""
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}K"
    return str(n)


# ── State enum ────────────────────────────────────────────────────────────────

class _State(Enum):
    IDLE     = 0
    SCANNING = 1
    READY    = 2
    CLEANING = 3
    DONE     = 4


# ── Background workers ────────────────────────────────────────────────────────

class _ScanWorker(QThread):
    """Runs DustbinScanner in a background thread."""

    category_done = pyqtSignal(object)   # CleanCategory after it finishes
    progress_msg  = pyqtSignal(str)
    finished      = pyqtSignal(list)     # List[CleanCategory]

    def __init__(self, categories: list) -> None:
        super().__init__()
        self._cats = categories

    def run(self) -> None:
        from core.tools.dustbin.scanner import DustbinScanner
        scanner = DustbinScanner(self._cats)
        result = scanner.scan_all(
            on_category_done=lambda c: self.category_done.emit(c),
            on_progress=lambda m: self.progress_msg.emit(m),
        )
        self.finished.emit(result)


class _CleanWorker(QThread):
    """Runs DustbinCleaner in a background thread."""

    progress     = pyqtSignal(str, int, int)   # (msg, files_removed, bytes_freed)
    current_file = pyqtSignal(str)
    finished     = pyqtSignal(object)          # CleanResult

    def __init__(self, categories: list) -> None:
        super().__init__()
        self._cats = categories
        self._cleaner = None

    def stop(self) -> None:
        if self._cleaner:
            self._cleaner.stop()

    def run(self) -> None:
        from core.tools.dustbin.cleaner import DustbinCleaner
        self._cleaner = DustbinCleaner(self._cats)
        result = self._cleaner.clean_all(
            on_progress=lambda m, f, b: self.progress.emit(m, f, b),
            on_file=lambda p: self.current_file.emit(p),
        )
        self.finished.emit(result)


# ── Disk-ring widget (QPainter) ───────────────────────────────────────────────

class _DiskRingWidget(QWidget):
    """Animated circular disk-usage ring chart painted with QPainter."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFixedSize(168, 168)
        self._used: float = 0.0       # fraction of disk that is used (0-1)
        self._junk: float = 0.0       # fraction of disk that is junk (0-1)
        self._anim_prog: float = 0.0  # 0→1 animation progress
        self._label: str = "—"
        self._sublabel: str = "loading…"

        self._anim = QPropertyAnimation(self, b"_prog")
        self._anim.setDuration(1100)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

    # ── Public ────────────────────────────────────────────────────────────────

    def load(self, used: float, junk: float, label: str, sublabel: str) -> None:
        self._used     = max(0.0, min(1.0, used))
        self._junk     = max(0.0, min(1.0, junk))
        self._label    = label
        self._sublabel = sublabel
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.start()

    # ── Qt animatable property ────────────────────────────────────────────────

    def _get_prog(self) -> float:
        return self._anim_prog

    def _set_prog(self, v: float) -> None:
        self._anim_prog = v
        self.update()

    _prog = pyqtProperty(float, _get_prog, _set_prog)

    # ── Paint ─────────────────────────────────────────────────────────────────

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        margin = 18
        rect = QRectF(margin, margin, w - 2 * margin, h - 2 * margin)
        v = self._anim_prog

        def _arc_pen(color: str, width: int) -> QPen:
            pen = QPen(QColor(color), width)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            return pen

        # Background track
        p.setPen(_arc_pen("#0f2240", 14))
        p.drawEllipse(rect)

        # Total used arc — cyan
        if self._used > 0.001:
            p.setPen(_arc_pen("#00d4ff", 14))
            p.drawArc(rect, 90 * 16, -int(self._used * v * 360 * 16))

        # Junk arc — orange (overlaid on top of used arc)
        if self._junk > 0.001:
            p.setPen(_arc_pen("#f97316", 14))
            p.drawArc(rect, 90 * 16, -int(self._junk * v * 360 * 16))

        # Free space arc — subtle green tint
        free = 1.0 - self._used
        if free > 0.02:
            free_start = 90 - int(self._used * v * 360)
            p.setPen(QPen(QColor(0, 255, 136, 45), 14))
            p.drawArc(rect, free_start * 16, -int(free * v * 360 * 16))

        # Center main text
        p.setPen(QColor(226, 232, 240))
        p.setFont(QFont("Segoe UI", 20, QFont.Weight.Bold))
        p.drawText(
            QRectF(margin, margin + 16, w - 2 * margin, h / 2 - 16),
            Qt.AlignmentFlag.AlignCenter,
            self._label,
        )

        # Center sub-text
        p.setPen(QColor(100, 116, 139))
        p.setFont(QFont("Segoe UI", 8))
        p.drawText(
            QRectF(margin, h / 2 + 14, w - 2 * margin, 22),
            Qt.AlignmentFlag.AlignCenter,
            self._sublabel,
        )

        p.end()


# ── Category row ─────────────────────────────────────────────────────────────

class _CategoryRow(QFrame):
    """Card widget for one CleanCategory: checkbox · icon · name · size."""

    toggled = pyqtSignal(str, bool)   # (category_id, enabled)

    def __init__(self, cat, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._cat = cat
        self.setFixedHeight(62)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )
        self.setStyleSheet(
            f"_CategoryRow {{"
            f"  background: {BG_CARD};"
            f"  border-radius: 10px;"
            f"  border-left: 3px solid {cat.color};"
            f"  border-top: 1px solid rgba(255,255,255,0.04);"
            f"}}"
        )

        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 8, 14, 8)
        lay.setSpacing(10)

        # Checkbox
        self._chk = QCheckBox()
        self._chk.setChecked(cat.enabled)
        self._chk.setStyleSheet(
            f"QCheckBox::indicator {{"
            f"  width: 18px; height: 18px;"
            f"  border-radius: 5px;"
            f"  border: 2px solid {cat.color}55;"
            f"  background: {BG_DARK};"
            f"}}"
            f"QCheckBox::indicator:checked {{"
            f"  background: {cat.color};"
            f"  border-color: {cat.color};"
            f"}}"
        )
        self._chk.toggled.connect(lambda v: self.toggled.emit(cat.id, v))
        lay.addWidget(self._chk)

        # Category icon
        icon_lbl = QLabel(cat.icon)
        icon_lbl.setFixedWidth(26)
        icon_lbl.setStyleSheet("font-size: 18px; background: transparent;")
        lay.addWidget(icon_lbl)

        # Name + description
        txt = QVBoxLayout()
        txt.setSpacing(2)
        name_lbl = QLabel(cat.name)
        name_lbl.setStyleSheet(
            f"color: {TEXT_PRI}; font-size: 12px; font-weight: 600; background: transparent;"
        )
        txt.addWidget(name_lbl)
        desc_lbl = QLabel(cat.description)
        desc_lbl.setStyleSheet(
            f"color: {TEXT_SEC}; font-size: 9px; background: transparent;"
        )
        txt.addWidget(desc_lbl)
        lay.addLayout(txt)

        lay.addStretch()

        # Size + file count (right side)
        right = QVBoxLayout()
        right.setSpacing(2)
        right.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )

        self._size_lbl = QLabel("—")
        self._size_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        self._size_lbl.setStyleSheet(
            f"color: {cat.color}; font-size: 13px; font-weight: 700; background: transparent;"
        )
        right.addWidget(self._size_lbl)

        self._files_lbl = QLabel("")
        self._files_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        self._files_lbl.setStyleSheet(
            f"color: {TEXT_SEC}; font-size: 9px; background: transparent;"
        )
        right.addWidget(self._files_lbl)
        lay.addLayout(right)

        # sudo badge
        if cat.needs_sudo:
            badge = QLabel("⚡ sudo")
            badge.setStyleSheet(
                f"color: {YELLOW}; font-size: 8px;"
                f"background: rgba(250,204,21,0.12);"
                f"border-radius: 4px; padding: 1px 5px;"
            )
            lay.addWidget(badge)

        # Populate now if already scanned
        if cat.scan_done:
            self.refresh(cat)

    # ── Update helpers ────────────────────────────────────────────────────────

    def refresh(self, cat) -> None:
        """Update size / file-count from a freshly scanned category."""
        if cat.error and cat.size_bytes == 0:
            self._size_lbl.setText("—")
            self._files_lbl.setText("error")
        else:
            self._size_lbl.setText(_fmt_size(cat.size_bytes))
            if cat.file_count:
                self._files_lbl.setText(f"{_fmt_count(cat.file_count)} files")

    def set_scanning(self) -> None:
        self._size_lbl.setText("…")
        self._files_lbl.setText("scanning")


# ── Mini stat card ────────────────────────────────────────────────────────────

class _StatCard(QFrame):
    """Small metric card with icon, value, and label."""

    def __init__(
        self,
        icon: str,
        label: str,
        value: str,
        color: str = ACCENT1,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("card")
        self.setFixedHeight(70)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        v_lay = QVBoxLayout(self)
        v_lay.setContentsMargins(12, 8, 12, 8)
        v_lay.setSpacing(3)

        top = QHBoxLayout()
        icon_l = QLabel(icon)
        icon_l.setStyleSheet(f"color: {color}; font-size: 14px;")
        top.addWidget(icon_l)
        top.addStretch()
        v_lay.addLayout(top)

        self.value_lbl = QLabel(value)
        self.value_lbl.setStyleSheet(
            f"color: {TEXT_PRI}; font-size: 13px; font-weight: 700;"
        )
        v_lay.addWidget(self.value_lbl)

        lbl_l = QLabel(label)
        lbl_l.setStyleSheet(f"color: {TEXT_SEC}; font-size: 9px;")
        v_lay.addWidget(lbl_l)

    def set_value(self, v: str) -> None:
        self.value_lbl.setText(v)


# ── Main widget ───────────────────────────────────────────────────────────────

class SmartDustbinWidget(QWidget):
    """Full Smart Dustbin UI — integrates as an AppWindow in SentinelOS.

    Call it exactly like any other content widget; no extra setup needed.
    """

    # ── Init ─────────────────────────────────────────────────────────────────

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._state = _State.IDLE
        self._categories = self._fresh_categories()
        self._rows: Dict[str, _CategoryRow] = {}
        self._scan_worker: Optional[_ScanWorker] = None
        self._clean_worker: Optional[_CleanWorker] = None
        self._mode: str = "quick"          # "quick" | "deep"
        self._spin_idx: int = 0
        self._spin_timer: Optional[QTimer] = None

        from core.tools.dustbin.history import CleanHistory
        self._history = CleanHistory()

        self._build_ui()
        self._refresh_idle_stats()

    # ── Category helpers ──────────────────────────────────────────────────────

    @staticmethod
    def _fresh_categories() -> list:
        from core.tools.dustbin.categories import CATEGORIES
        return copy.deepcopy(CATEGORIES)

    def _active_categories(self) -> list:
        """Return categories selected for the current mode."""
        if self._mode == "quick":
            return [c for c in self._categories if c.enabled and c.safe]
        return [c for c in self._categories if c.enabled]

    # ── UI construction ───────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        self.setStyleSheet(self._stylesheet())
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._make_header())

        self._stack = QStackedWidget()
        self._stack.addWidget(self._page_idle())       # 0
        self._stack.addWidget(self._page_scanning())   # 1
        self._stack.addWidget(self._page_ready())      # 2
        self._stack.addWidget(self._page_cleaning())   # 3
        self._stack.addWidget(self._page_done())       # 4
        root.addWidget(self._stack, 1)

        root.addWidget(self._make_status_bar())

    # ── Header ────────────────────────────────────────────────────────────────

    def _make_header(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("db_header")
        bar.setFixedHeight(52)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(18, 0, 18, 0)
        lay.setSpacing(10)

        title = QLabel("🗑  Smart Dustbin")
        title.setStyleSheet(
            f"color: {ACCENT1}; font-size: 16px; font-weight: 700;"
        )
        lay.addWidget(title)
        lay.addStretch()

        # Mode pills
        self._btn_quick = QPushButton("⚡ Quick")
        self._btn_quick.setCheckable(True)
        self._btn_quick.setChecked(True)
        self._btn_quick.setFixedHeight(28)
        self._btn_quick.clicked.connect(lambda: self._set_mode("quick"))

        self._btn_deep = QPushButton("🔬 Deep")
        self._btn_deep.setCheckable(True)
        self._btn_deep.setFixedHeight(28)
        self._btn_deep.clicked.connect(lambda: self._set_mode("deep"))

        self._apply_mode_styles()
        lay.addWidget(self._btn_quick)
        lay.addWidget(self._btn_deep)
        lay.addSpacing(8)

        hist_btn = QPushButton("📋 History")
        hist_btn.setObjectName("ghost_btn")
        hist_btn.setFixedHeight(28)
        hist_btn.clicked.connect(self._show_history_dialog)
        lay.addWidget(hist_btn)

        return bar

    # ── Page 0 — Idle ─────────────────────────────────────────────────────────

    def _page_idle(self) -> QWidget:
        page = QWidget()
        page.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(14)

        # Disk ring + stat cards
        top = QHBoxLayout()
        top.setSpacing(18)

        self._ring = _DiskRingWidget()
        top.addWidget(self._ring, 0, Qt.AlignmentFlag.AlignTop)

        # Stat grid
        stats = QVBoxLayout()
        stats.setSpacing(8)

        self._s_used   = _StatCard("💾", "Disk Used",    "—",     ACCENT2)
        self._s_free   = _StatCard("✅", "Disk Free",    "—",     ACCENT1)
        self._s_health = _StatCard("❤", "Health Score", "—",     ACCENT1)
        self._s_last   = _StatCard("🕘", "Last Cleaned", "Never", TEXT_SEC)

        stats.addWidget(self._s_used)
        stats.addWidget(self._s_free)
        row2 = QHBoxLayout()
        row2.setSpacing(8)
        row2.addWidget(self._s_health)
        row2.addWidget(self._s_last)
        stats.addLayout(row2)
        stats.addStretch()

        top.addLayout(stats, 1)
        lay.addLayout(top)

        # Divider
        div = QFrame()
        div.setFrameShape(QFrame.Shape.HLine)
        div.setFixedHeight(1)
        div.setStyleSheet("background: rgba(255,255,255,0.06);")
        lay.addWidget(div)

        # Action buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        self._btn_scan = QPushButton("🔍  Scan for Junk")
        self._btn_scan.setObjectName("ghost_btn")
        self._btn_scan.setFixedHeight(44)
        self._btn_scan.clicked.connect(self._start_scan)
        btn_row.addWidget(self._btn_scan)

        self._btn_quick_clean = QPushButton("⚡  Quick Clean")
        self._btn_quick_clean.setObjectName("action_btn")
        self._btn_quick_clean.setFixedHeight(44)
        self._btn_quick_clean.clicked.connect(self._one_click_clean)
        btn_row.addWidget(self._btn_quick_clean)

        lay.addLayout(btn_row)

        tip = QLabel(
            "Scan shows a detailed breakdown. Quick Clean skips the preview and cleans immediately."
        )
        tip.setStyleSheet(f"color: {TEXT_SEC}; font-size: 10px;")
        tip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(tip)

        return page

    # ── Page 1 — Scanning ─────────────────────────────────────────────────────

    def _page_scanning(self) -> QWidget:
        page = QWidget()
        page.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(10)

        # Status card
        status_card = QFrame()
        status_card.setObjectName("card")
        status_card.setFixedHeight(66)
        sc_lay = QHBoxLayout(status_card)
        sc_lay.setContentsMargins(16, 12, 16, 12)

        self._spin_lbl = QLabel("⟳")
        self._spin_lbl.setStyleSheet(f"color: {ACCENT1}; font-size: 22px;")
        sc_lay.addWidget(self._spin_lbl)
        sc_lay.addSpacing(10)

        msg_col = QVBoxLayout()
        msg_col.setSpacing(2)
        self._scan_title = QLabel("Scanning for junk files…")
        self._scan_title.setStyleSheet(
            f"color: {TEXT_PRI}; font-size: 13px; font-weight: 600;"
        )
        msg_col.addWidget(self._scan_title)
        self._scan_sub = QLabel("Starting…")
        self._scan_sub.setStyleSheet(f"color: {TEXT_SEC}; font-size: 10px;")
        msg_col.addWidget(self._scan_sub)
        sc_lay.addLayout(msg_col)
        sc_lay.addStretch()

        self._scan_count_lbl = QLabel("0 / 0")
        self._scan_count_lbl.setStyleSheet(
            f"color: {ACCENT2}; font-size: 12px; font-weight: 600;"
        )
        sc_lay.addWidget(self._scan_count_lbl)
        lay.addWidget(status_card)

        # Thin progress bar
        self._scan_bar = QProgressBar()
        self._scan_bar.setRange(0, 0)
        self._scan_bar.setFixedHeight(4)
        self._scan_bar.setTextVisible(False)
        self._scan_bar.setStyleSheet(f"""
            QProgressBar {{
                background: {BG_CARD}; border-radius: 2px; border: none;
            }}
            QProgressBar::chunk {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 {ACCENT2}, stop:1 {ACCENT1});
                border-radius: 2px;
            }}
        """)
        lay.addWidget(self._scan_bar)

        # Scrollable category list (rows appear as categories finish)
        self._scan_scroll = QScrollArea()
        self._scan_scroll.setWidgetResizable(True)
        self._scan_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scan_scroll.setStyleSheet("background: transparent;")

        self._scan_list_w = QWidget()
        self._scan_list_w.setStyleSheet("background: transparent;")
        self._scan_list_lay = QVBoxLayout(self._scan_list_w)
        self._scan_list_lay.setContentsMargins(0, 0, 0, 0)
        self._scan_list_lay.setSpacing(4)
        self._scan_list_lay.addStretch()

        self._scan_scroll.setWidget(self._scan_list_w)
        lay.addWidget(self._scan_scroll, 1)

        cancel_lay = QHBoxLayout()
        cancel_lay.addStretch()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setObjectName("ghost_btn")
        cancel_btn.setFixedHeight(34)
        cancel_btn.clicked.connect(self._cancel_scan)
        cancel_lay.addWidget(cancel_btn)
        lay.addLayout(cancel_lay)

        return page

    # ── Page 2 — Ready ────────────────────────────────────────────────────────

    def _page_ready(self) -> QWidget:
        page = QWidget()
        page.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(10)

        # Summary header
        summary = QFrame()
        summary.setObjectName("card")
        summary_lay = QHBoxLayout(summary)
        summary_lay.setContentsMargins(16, 12, 16, 12)

        icon_l = QLabel("🗑")
        icon_l.setStyleSheet("font-size: 32px;")
        summary_lay.addWidget(icon_l)
        summary_lay.addSpacing(10)

        txt_col = QVBoxLayout()
        txt_col.setSpacing(2)
        self._total_size_lbl = QLabel("0 B")
        self._total_size_lbl.setStyleSheet(
            f"color: {ACCENT1}; font-size: 24px; font-weight: 700;"
        )
        txt_col.addWidget(self._total_size_lbl)
        self._total_desc_lbl = QLabel("recoverable in 0 files")
        self._total_desc_lbl.setStyleSheet(
            f"color: {TEXT_SEC}; font-size: 11px;"
        )
        txt_col.addWidget(self._total_desc_lbl)
        summary_lay.addLayout(txt_col)

        summary_lay.addStretch()

        # Select all / none
        sel_col = QVBoxLayout()
        sel_col.setSpacing(4)
        all_btn = QPushButton("Select All")
        all_btn.setObjectName("ghost_btn")
        all_btn.setFixedHeight(26)
        all_btn.clicked.connect(self._select_all)
        none_btn = QPushButton("None")
        none_btn.setObjectName("ghost_btn")
        none_btn.setFixedHeight(26)
        none_btn.clicked.connect(self._select_none)
        sel_col.addWidget(all_btn)
        sel_col.addWidget(none_btn)
        summary_lay.addLayout(sel_col)
        lay.addWidget(summary)

        # Scrollable category list
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background: transparent;")

        self._ready_list_w = QWidget()
        self._ready_list_w.setStyleSheet("background: transparent;")
        self._ready_list_lay = QVBoxLayout(self._ready_list_w)
        self._ready_list_lay.setContentsMargins(0, 0, 0, 0)
        self._ready_list_lay.setSpacing(4)
        self._ready_list_lay.addStretch()

        scroll.setWidget(self._ready_list_w)
        lay.addWidget(scroll, 1)

        # Action bar
        act = QHBoxLayout()
        act.setSpacing(10)

        rescan_btn = QPushButton("🔄  Re-scan")
        rescan_btn.setObjectName("ghost_btn")
        rescan_btn.setFixedHeight(42)
        rescan_btn.clicked.connect(self._start_scan)
        act.addWidget(rescan_btn)
        act.addStretch()

        self._clean_now_btn = QPushButton("🗑  Clean Now")
        self._clean_now_btn.setObjectName("action_btn")
        self._clean_now_btn.setFixedHeight(42)
        self._clean_now_btn.clicked.connect(self._start_clean)
        act.addWidget(self._clean_now_btn)
        lay.addLayout(act)

        return page

    # ── Page 3 — Cleaning ─────────────────────────────────────────────────────

    def _page_cleaning(self) -> QWidget:
        page = QWidget()
        page.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(24, 24, 24, 24)
        lay.setSpacing(14)
        lay.addStretch()

        self._clean_title_lbl = QLabel("🗑  Cleaning your system…")
        self._clean_title_lbl.setStyleSheet(
            f"color: {ACCENT1}; font-size: 18px; font-weight: 700;"
        )
        self._clean_title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self._clean_title_lbl)

        self._clean_cat_lbl = QLabel("Starting…")
        self._clean_cat_lbl.setStyleSheet(f"color: {TEXT_SEC}; font-size: 11px;")
        self._clean_cat_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self._clean_cat_lbl)

        lay.addSpacing(8)

        # Animated progress bar
        self._clean_bar = QProgressBar()
        self._clean_bar.setRange(0, 0)   # indeterminate
        self._clean_bar.setFixedHeight(10)
        self._clean_bar.setTextVisible(False)
        self._clean_bar.setStyleSheet(f"""
            QProgressBar {{
                background: {BG_CARD}; border-radius: 5px; border: none;
            }}
            QProgressBar::chunk {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 {ACCENT1}, stop:0.5 {ACCENT2}, stop:1 {ACCENT1});
                border-radius: 5px;
            }}
        """)
        lay.addWidget(self._clean_bar)

        # Current file path
        self._clean_file_lbl = QLabel("")
        self._clean_file_lbl.setStyleSheet(f"color: {TEXT_SEC}; font-size: 9px;")
        self._clean_file_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._clean_file_lbl.setWordWrap(True)
        lay.addWidget(self._clean_file_lbl)

        lay.addSpacing(6)

        # Live counters
        ctr_row = QHBoxLayout()
        ctr_row.setSpacing(10)
        self._ctr_files  = _StatCard("📄", "Files Removed",  "0",   ACCENT1)
        self._ctr_bytes  = _StatCard("💾", "Space Freed",    "0 B", ACCENT2)
        self._ctr_skip   = _StatCard("⏭",  "Skipped",        "0",   TEXT_SEC)
        ctr_row.addWidget(self._ctr_files)
        ctr_row.addWidget(self._ctr_bytes)
        ctr_row.addWidget(self._ctr_skip)
        lay.addLayout(ctr_row)

        lay.addStretch()

        stop_row = QHBoxLayout()
        stop_row.addStretch()
        self._stop_btn = QPushButton("⏹  Stop")
        self._stop_btn.setObjectName("ghost_btn")
        self._stop_btn.setFixedHeight(34)
        self._stop_btn.clicked.connect(self._cancel_clean)
        stop_row.addWidget(self._stop_btn)
        stop_row.addStretch()
        lay.addLayout(stop_row)

        return page

    # ── Page 4 — Done ─────────────────────────────────────────────────────────

    def _page_done(self) -> QWidget:
        page = QWidget()
        page.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(14)
        lay.addStretch()

        check_lbl = QLabel("✅")
        check_lbl.setStyleSheet("font-size: 52px;")
        check_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(check_lbl)

        done_lbl = QLabel("Cleaning Complete!")
        done_lbl.setStyleSheet(
            f"color: {ACCENT1}; font-size: 22px; font-weight: 700;"
        )
        done_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(done_lbl)

        lay.addSpacing(6)

        # Results grid
        grid = QHBoxLayout()
        grid.setSpacing(8)
        self._d_files   = _StatCard("📄", "Files Removed",  "—", ACCENT1)
        self._d_folders = _StatCard("📁", "Folders Cleaned","—", ACCENT2)
        self._d_space   = _StatCard("💾", "Space Freed",    "—", ACCENT1)
        self._d_time    = _StatCard("⏱",  "Time Taken",     "—", TEXT_SEC)
        for card in (self._d_files, self._d_folders, self._d_space, self._d_time):
            grid.addWidget(card)
        lay.addLayout(grid)

        # Error/skip notice
        self._done_err_lbl = QLabel("")
        self._done_err_lbl.setStyleSheet(
            f"color: {ORANGE}; font-size: 10px;"
        )
        self._done_err_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._done_err_lbl.setWordWrap(True)
        self._done_err_lbl.hide()
        lay.addWidget(self._done_err_lbl)

        lay.addStretch()

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        again_btn = QPushButton("🔍  Scan Again")
        again_btn.setObjectName("ghost_btn")
        again_btn.setFixedHeight(42)
        again_btn.clicked.connect(self._start_scan)
        btn_row.addWidget(again_btn)

        back_btn = QPushButton("🏠  Back to Dashboard")
        back_btn.setObjectName("action_btn")
        back_btn.setFixedHeight(42)
        back_btn.clicked.connect(self._go_idle)
        btn_row.addWidget(back_btn)
        lay.addLayout(btn_row)

        return page

    # ── Status bar ────────────────────────────────────────────────────────────

    def _make_status_bar(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("db_status")
        bar.setFixedHeight(26)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(16, 0, 16, 0)
        lay.setSpacing(0)

        self._status_last = QLabel("Last cleaned: Never")
        self._status_last.setStyleSheet(f"color: {TEXT_SEC}; font-size: 10px;")
        lay.addWidget(self._status_last)
        lay.addStretch()
        self._status_total = QLabel("Total freed all-time: 0 B")
        self._status_total.setStyleSheet(f"color: {TEXT_SEC}; font-size: 10px;")
        lay.addWidget(self._status_total)

        return bar

    # ── Mode toggle ───────────────────────────────────────────────────────────

    def _set_mode(self, mode: str) -> None:
        self._mode = mode
        self._apply_mode_styles()
        # Refresh enabled flags
        from core.tools.dustbin.categories import CATEGORIES
        master = {c.id: c for c in CATEGORIES}
        for cat in self._categories:
            if mode == "quick":
                cat.enabled = cat.safe and master.get(cat.id, cat).enabled
            else:
                cat.enabled = master.get(cat.id, cat).enabled or cat.enabled

    def _apply_mode_styles(self) -> None:
        pill_active = (
            f"QPushButton {{ "
            f"background: {ACCENT1}22; border: 1px solid {ACCENT1}66; "
            f"color: {ACCENT1}; border-radius: 6px; font-size: 11px; padding: 2px 10px; }}"
        )
        pill_inactive = (
            f"QPushButton {{ "
            f"background: transparent; border: 1px solid rgba(255,255,255,0.12); "
            f"color: {TEXT_SEC}; border-radius: 6px; font-size: 11px; padding: 2px 10px; }}"
            f"QPushButton:hover {{ background: rgba(255,255,255,0.07); color: {TEXT_PRI}; }}"
        )
        if hasattr(self, "_btn_quick"):
            self._btn_quick.setStyleSheet(
                pill_active if self._mode == "quick" else pill_inactive
            )
            self._btn_deep.setStyleSheet(
                pill_active if self._mode == "deep" else pill_inactive
            )

    # ── State helpers ─────────────────────────────────────────────────────────

    def _go_idle(self) -> None:
        self._state = _State.IDLE
        self._categories = self._fresh_categories()
        self._rows.clear()
        self._stack.setCurrentIndex(0)
        self._refresh_idle_stats()

    def _go_ready(self) -> None:
        self._state = _State.READY
        self._populate_ready_list()
        self._update_total_summary()
        self._stack.setCurrentIndex(2)

    def _go_done(self, result) -> None:
        self._state = _State.DONE
        self._d_files.set_value(_fmt_count(result.files_removed))
        self._d_folders.set_value(_fmt_count(result.folders_cleaned))
        self._d_space.set_value(result.human_size())
        self._d_time.set_value(result.human_time())

        if result.errors:
            n = len(result.errors)
            self._done_err_lbl.setText(
                f"⚠  {n} file{'s' if n != 1 else ''} skipped "
                f"(locked or permission denied)"
            )
            self._done_err_lbl.show()
        else:
            self._done_err_lbl.hide()

        self._stack.setCurrentIndex(4)

        # Persist session
        from core.tools.dustbin.history import CleanSession
        self._history.add(
            CleanSession(
                timestamp=time.time(),
                files_removed=result.files_removed,
                folders_cleaned=result.folders_cleaned,
                bytes_freed=result.bytes_freed,
                time_taken=result.time_taken,
                mode=self._mode,
                errors=len(result.errors),
            )
        )
        self._refresh_status_bar()

    # ── Scan flow ─────────────────────────────────────────────────────────────

    def _start_scan(self) -> None:
        self._categories = self._fresh_categories()
        self._rows.clear()
        self._state = _State.SCANNING
        self._stack.setCurrentIndex(1)

        # Clear scan list
        while self._scan_list_lay.count() > 1:
            item = self._scan_list_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        enabled = self._active_categories()
        total = len(enabled)
        self._scan_bar.setRange(0, max(1, total))
        self._scan_bar.setValue(0)
        self._scan_count_lbl.setText(f"0 / {total}")
        self._scan_title.setText("Scanning for junk files…")
        self._scan_sub.setText("Starting…")

        # Pre-create category rows in "scanning" state
        for cat in enabled:
            row = _CategoryRow(cat)
            row.set_scanning()
            row.toggled.connect(self._on_cat_toggle)
            self._rows[cat.id] = row
            self._scan_list_lay.insertWidget(
                self._scan_list_lay.count() - 1, row
            )

        # Spinner timer
        self._spin_idx = 0
        if self._spin_timer:
            self._spin_timer.stop()
        self._spin_timer = QTimer(self)
        self._spin_timer.timeout.connect(self._tick_spinner)
        self._spin_timer.start(180)

        # Launch worker
        self._scan_worker = _ScanWorker(enabled)
        self._scan_worker.category_done.connect(self._on_scan_cat_done)
        self._scan_worker.progress_msg.connect(self._on_scan_progress)
        self._scan_worker.finished.connect(self._on_scan_finished)
        self._scan_worker.start()

    def _tick_spinner(self) -> None:
        frames = ["⟳", "⟲", "◌", "◍"]
        try:
            self._spin_lbl.setText(frames[self._spin_idx % len(frames)])
            self._spin_idx += 1
        except RuntimeError:
            pass

    def _on_scan_progress(self, msg: str) -> None:
        self._scan_sub.setText(msg)

    def _on_scan_cat_done(self, cat) -> None:
        total = len(self._active_categories())
        done = sum(
            1 for c in self._categories
            if c.scan_done and c.id in self._rows
        ) + 1   # +1 for this one
        self._scan_bar.setValue(done)
        self._scan_count_lbl.setText(f"{done} / {total}")

        # Merge scanned data back into our category list
        for c in self._categories:
            if c.id == cat.id:
                c.file_count   = cat.file_count
                c.folder_count = cat.folder_count
                c.size_bytes   = cat.size_bytes
                c.scan_done    = cat.scan_done
                c.error        = cat.error
                break

        # Update the row
        if cat.id in self._rows:
            self._rows[cat.id].refresh(cat)

    def _on_scan_finished(self, _cats: list) -> None:
        if self._spin_timer:
            self._spin_timer.stop()
        self._spin_lbl.setText("✓")
        self._scan_title.setText("Scan complete — ready to clean")
        QTimer.singleShot(500, self._go_ready)

    def _cancel_scan(self) -> None:
        if self._scan_worker and self._scan_worker.isRunning():
            self._scan_worker.terminate()
        if self._spin_timer:
            self._spin_timer.stop()
        self._go_idle()

    # ── Clean flow ────────────────────────────────────────────────────────────

    def _one_click_clean(self) -> None:
        """Quick path: silent scan → immediate clean without Ready page."""
        self._categories = self._fresh_categories()
        self._state = _State.CLEANING
        self._stack.setCurrentIndex(3)
        self._reset_clean_counters("Scanning for junk…")

        enabled = self._active_categories()

        # Silent scan first
        sw = _ScanWorker(enabled)
        sw.finished.connect(lambda _: self._launch_clean(enabled))
        sw.progress_msg.connect(self._clean_cat_lbl.setText)
        self._scan_worker = sw
        sw.start()

    def _start_clean(self) -> None:
        """Start cleaning from the Ready page."""
        self._state = _State.CLEANING
        self._stack.setCurrentIndex(3)
        self._reset_clean_counters("Starting…")
        self._launch_clean(self._active_categories())

    def _launch_clean(self, cats: list) -> None:
        self._clean_worker = _CleanWorker(cats)
        self._clean_worker.progress.connect(self._on_clean_progress)
        self._clean_worker.current_file.connect(self._on_clean_file)
        self._clean_worker.finished.connect(self._go_done)
        self._clean_worker.start()

    def _reset_clean_counters(self, msg: str) -> None:
        self._clean_cat_lbl.setText(msg)
        self._clean_file_lbl.setText("")
        self._ctr_files.set_value("0")
        self._ctr_bytes.set_value("0 B")
        self._ctr_skip.set_value("0")

    def _on_clean_progress(self, msg: str, files: int, freed: int) -> None:
        self._clean_cat_lbl.setText(msg)
        self._ctr_files.set_value(_fmt_count(files))
        self._ctr_bytes.set_value(_fmt_size(freed))

    def _on_clean_file(self, path: str) -> None:
        short = path if len(path) <= 72 else "…" + path[-70:]
        self._clean_file_lbl.setText(short)

    def _cancel_clean(self) -> None:
        if self._clean_worker:
            self._clean_worker.stop()
        self._go_idle()

    # ── Ready page helpers ────────────────────────────────────────────────────

    def _populate_ready_list(self) -> None:
        # Clear existing rows
        while self._ready_list_lay.count() > 1:
            item = self._ready_list_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._rows.clear()

        for cat in self._categories:
            if not cat.scan_done:
                continue
            row = _CategoryRow(cat)
            row.toggled.connect(self._on_cat_toggle)
            self._rows[cat.id] = row
            self._ready_list_lay.insertWidget(
                self._ready_list_lay.count() - 1, row
            )

    def _update_total_summary(self) -> None:
        total_b = sum(
            c.size_bytes for c in self._categories
            if c.enabled and c.scan_done
        )
        total_f = sum(
            c.file_count for c in self._categories
            if c.enabled and c.scan_done
        )
        self._total_size_lbl.setText(_fmt_size(total_b))
        self._total_desc_lbl.setText(
            f"recoverable in {_fmt_count(total_f)} files"
        )

    def _on_cat_toggle(self, cat_id: str, enabled: bool) -> None:
        for c in self._categories:
            if c.id == cat_id:
                c.enabled = enabled
                break
        if self._state == _State.READY:
            self._update_total_summary()

    def _select_all(self) -> None:
        for c in self._categories:
            c.enabled = True
            if c.id in self._rows:
                self._rows[c.id]._chk.blockSignals(True)
                self._rows[c.id]._chk.setChecked(True)
                self._rows[c.id]._chk.blockSignals(False)
        self._update_total_summary()

    def _select_none(self) -> None:
        for c in self._categories:
            c.enabled = False
            if c.id in self._rows:
                self._rows[c.id]._chk.blockSignals(True)
                self._rows[c.id]._chk.setChecked(False)
                self._rows[c.id]._chk.blockSignals(False)
        self._update_total_summary()

    # ── Idle stats ────────────────────────────────────────────────────────────

    def _refresh_idle_stats(self) -> None:
        try:
            usage = shutil.disk_usage(str(Path.home()))
            used_r = usage.used / usage.total
            pct = int(used_r * 100)
            health = max(0, 100 - int(used_r * 90))
            if health >= 80:
                health_str = f"{health}% — Excellent"
                health_color = ACCENT1
            elif health >= 60:
                health_str = f"{health}% — Good"
                health_color = ACCENT2
            elif health >= 40:
                health_str = f"{health}% — Fair"
                health_color = YELLOW
            else:
                health_str = f"{health}% — Low"
                health_color = ORANGE

            self._s_used.set_value(_fmt_size(usage.used))
            self._s_free.set_value(_fmt_size(usage.free))
            self._s_health.value_lbl.setStyleSheet(
                f"color: {health_color}; font-size: 13px; font-weight: 700;"
            )
            self._s_health.set_value(health_str)
            self._ring.load(used_r, 0.0, f"{pct}%", "disk used")
        except Exception:
            pass

        self._refresh_status_bar()

    def _refresh_status_bar(self) -> None:
        last = self._history.last_session()
        if last:
            days = last.days_ago()
            if days == 0:
                when = "Today"
            elif days == 1:
                when = "Yesterday"
            else:
                when = f"{days} days ago"
            self._s_last.set_value(when)
            self._status_last.setText(
                f"Last cleaned: {when} — {last.human_size()} freed"
            )
        self._status_total.setText(
            f"Total freed all-time: {_fmt_size(self._history.total_freed())}"
        )

    # ── History dialog ────────────────────────────────────────────────────────

    def _show_history_dialog(self) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("Smart Dustbin — Cleanup History")
        dlg.setMinimumSize(520, 360)
        dlg.setStyleSheet(
            f"QDialog {{ background: {BG_DARK}; }}"
            f"QLabel {{ background: transparent; color: {TEXT_PRI}; }}"
        )
        v = QVBoxLayout(dlg)
        v.setContentsMargins(18, 18, 18, 18)
        v.setSpacing(12)

        hdr = QLabel("📋  Cleanup History  (last 50 sessions)")
        hdr.setStyleSheet(
            f"color: {ACCENT1}; font-size: 14px; font-weight: 700;"
        )
        v.addWidget(hdr)

        tbl = QTableWidget(0, 5)
        tbl.setHorizontalHeaderLabels(
            ["Date", "Files", "Folders", "Freed", "Mode"]
        )
        tbl.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        tbl.verticalHeader().setVisible(False)
        tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        tbl.setStyleSheet(f"""
            QTableWidget {{
                background: {BG_CARD}; color: {TEXT_PRI};
                border: none; gridline-color: rgba(255,255,255,0.06);
                font-size: 11px;
            }}
            QHeaderView::section {{
                background: {BG_PANEL}; color: {TEXT_SEC};
                font-size: 10px; border: none; padding: 4px;
            }}
        """)

        for sess in self._history.sessions():
            r = tbl.rowCount()
            tbl.insertRow(r)
            tbl.setItem(r, 0, QTableWidgetItem(sess.datetime_str()))
            tbl.setItem(r, 1, QTableWidgetItem(f"{sess.files_removed:,}"))
            tbl.setItem(r, 2, QTableWidgetItem(f"{sess.folders_cleaned:,}"))
            tbl.setItem(r, 3, QTableWidgetItem(sess.human_size()))
            tbl.setItem(r, 4, QTableWidgetItem(sess.mode.capitalize()))

        v.addWidget(tbl, 1)

        close_btn = QPushButton("Close")
        close_btn.setObjectName("ghost_btn")
        close_btn.clicked.connect(dlg.accept)
        v.addWidget(close_btn, 0, Qt.AlignmentFlag.AlignRight)

        dlg.exec()

    # ── Stylesheet ─────────────────────────────────────────────────────────────

    @staticmethod
    def _stylesheet() -> str:
        return f"""
        SmartDustbinWidget {{
            background: {BG_DARK};
            font-family: 'Segoe UI', 'Inter', sans-serif;
        }}
        QFrame#db_header {{
            background: {BG_PANEL};
            border-bottom: 1px solid rgba(0,255,136,0.13);
        }}
        QFrame#db_status {{
            background: {BG_PANEL};
            border-top: 1px solid rgba(255,255,255,0.06);
        }}
        QFrame[objectName="card"] {{
            background: {BG_CARD};
            border-radius: 10px;
            border: 1px solid rgba(255,255,255,0.06);
        }}
        QPushButton[objectName="action_btn"] {{
            background: {ACCENT1};
            color: #000;
            border: none;
            border-radius: 8px;
            font-weight: 700;
            font-size: 13px;
            padding: 0 18px;
        }}
        QPushButton[objectName="action_btn"]:hover {{
            background: #00ffaa;
        }}
        QPushButton[objectName="action_btn"]:pressed {{
            background: #00cc66;
        }}
        QPushButton[objectName="ghost_btn"] {{
            background: rgba(255,255,255,0.06);
            color: {TEXT_SEC};
            border: 1px solid rgba(255,255,255,0.10);
            border-radius: 8px;
            font-size: 11px;
            padding: 0 14px;
        }}
        QPushButton[objectName="ghost_btn"]:hover {{
            background: rgba(255,255,255,0.11);
            color: {TEXT_PRI};
        }}
        QScrollArea, QAbstractScrollArea {{
            background: transparent;
            border: none;
        }}
        QScrollBar:vertical {{
            background: transparent;
            width: 5px;
            border-radius: 3px;
        }}
        QScrollBar::handle:vertical {{
            background: rgba(255,255,255,0.15);
            border-radius: 3px;
            min-height: 18px;
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0;
        }}
        QLabel {{
            background: transparent;
        }}
        """
