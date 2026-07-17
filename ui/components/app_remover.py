"""AppRemoverWidget — Search, find, and deep-remove any application from SentinelOS.

Flow:
  1. User types in the search box  →  live search across all sources
  2. Results appear as checkable cards with source, location, and size
  3. User ticks what to remove  →  presses "Remove Selected"
  4. Live removal log streams as AppRemovalEngine works through each trace
  5. Completion summary shown
"""
from __future__ import annotations

import time
from typing import Dict, List, Optional

from PyQt6.QtCore import (
    QThread,
    Qt,
    QTimer,
    pyqtSignal,
)
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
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


# ── Helpers ───────────────────────────────────────────────────────────────────

def _fmt_size(b: int) -> str:
    val = float(b)
    for unit in ("B", "KB", "MB", "GB"):
        if val < 1024:
            return f"{val:.1f} {unit}"
        val /= 1024
    return f"{val:.1f} TB"


# ── Workers ───────────────────────────────────────────────────────────────────

class _SearchWorker(QThread):
    found      = pyqtSignal(object)   # AppEntry
    finished   = pyqtSignal(list)     # List[AppEntry]

    def __init__(self, query: str) -> None:
        super().__init__()
        self._query = query

    def run(self) -> None:
        from core.tools.app_finder import AppFinder
        finder = AppFinder()
        results = finder.search(
            self._query,
            on_result=lambda e: self.found.emit(e),
        )
        self.finished.emit(results)


class _RemoveWorker(QThread):
    log_line  = pyqtSignal(str)
    finished  = pyqtSignal(object)   # RemovalReport

    def __init__(self, app_name: str, entries: list) -> None:
        super().__init__()
        self._name    = app_name
        self._entries = entries

    def run(self) -> None:
        from core.tools.app_removal_engine import AppRemovalEngine
        engine = AppRemovalEngine()
        report = engine.remove(
            self._name,
            on_progress=lambda m: self.log_line.emit(m),
            entries=self._entries,
        )
        self.finished.emit(report)


# ── App result card ───────────────────────────────────────────────────────────

class _AppCard(QFrame):
    """Checkable card representing one found app entry."""

    toggled = pyqtSignal(object, bool)   # (AppEntry, checked)

    _SOURCE_COLORS = {
        "apt":     "#00d4ff",
        "snap":    "#f97316",
        "flatpak": "#a855f7",
        "pip":     "#00d4ff",
        "npm":     "#facc15",
        "opt":     "#00ff88",
        "wine":    "#ef4444",
        "appimage":"#facc15",
        "desktop": "#64748b",
        "binary":  "#64748b",
        "config":  "#64748b",
    }

    def __init__(self, entry, parent=None) -> None:
        super().__init__(parent)
        self._entry = entry
        color = self._SOURCE_COLORS.get(entry.source, "#00ff88")

        self.setFixedHeight(72)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setStyleSheet(
            f"_AppCard {{"
            f"  background: {BG_CARD};"
            f"  border-radius: 10px;"
            f"  border-left: 3px solid {color};"
            f"  border-top: 1px solid rgba(255,255,255,0.05);"
            f"}}"
            f"_AppCard:hover {{"
            f"  background: rgba(13,20,37,0.95);"
            f"  border-left: 3px solid {ACCENT1};"
            f"}}"
        )

        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 8, 14, 8)
        lay.setSpacing(10)

        # Checkbox
        self._chk = QCheckBox()
        self._chk.setStyleSheet(
            f"QCheckBox::indicator {{"
            f"  width: 20px; height: 20px;"
            f"  border-radius: 6px;"
            f"  border: 2px solid {color}55;"
            f"  background: {BG_DARK};"
            f"}}"
            f"QCheckBox::indicator:checked {{"
            f"  background: {color};"
            f"  border-color: {color};"
            f"}}"
        )
        self._chk.toggled.connect(lambda v: self.toggled.emit(entry, v))
        lay.addWidget(self._chk)

        # Source icon
        icon_lbl = QLabel(entry.source_icon)
        icon_lbl.setFixedWidth(26)
        icon_lbl.setStyleSheet("font-size: 18px; background: transparent;")
        lay.addWidget(icon_lbl)

        # Name + location
        txt = QVBoxLayout()
        txt.setSpacing(3)

        name_row = QHBoxLayout()
        name_lbl = QLabel(entry.name)
        name_lbl.setStyleSheet(
            f"color: {TEXT_PRI}; font-size: 13px; font-weight: 700; background: transparent;"
        )
        name_row.addWidget(name_lbl)

        # Source badge
        badge = QLabel(entry.source.upper())
        badge.setStyleSheet(
            f"color: {color}; font-size: 8px; font-weight: 700;"
            f"background: {color}22;"
            f"border-radius: 4px; padding: 1px 5px;"
        )
        name_row.addWidget(badge)

        if entry.version:
            ver_lbl = QLabel(f"v{entry.version}")
            ver_lbl.setStyleSheet(f"color: {TEXT_SEC}; font-size: 9px;")
            name_row.addWidget(ver_lbl)
        name_row.addStretch()
        txt.addLayout(name_row)

        loc_lbl = QLabel(entry.location)
        loc_lbl.setStyleSheet(f"color: {TEXT_SEC}; font-size: 9px; background: transparent;")
        loc_lbl.setWordWrap(False)
        txt.addWidget(loc_lbl)
        lay.addLayout(txt)

        lay.addStretch()

        # Size
        if entry.size_bytes > 0:
            size_lbl = QLabel(_fmt_size(entry.size_bytes))
            size_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            size_lbl.setStyleSheet(
                f"color: {ORANGE}; font-size: 12px; font-weight: 600; background: transparent;"
            )
            lay.addWidget(size_lbl)

    @property
    def is_checked(self) -> bool:
        return self._chk.isChecked()

    def check(self, v: bool) -> None:
        self._chk.blockSignals(True)
        self._chk.setChecked(v)
        self._chk.blockSignals(False)

    @property
    def entry(self):
        return self._entry


# ── Main widget ───────────────────────────────────────────────────────────────

class AppRemoverWidget(QWidget):
    """App Remover panel — search any app, tick what to nuke, press Remove."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._cards: List[_AppCard] = []
        self._selected: Dict[str, object] = {}    # location → AppEntry
        self._search_worker: Optional[_SearchWorker] = None
        self._remove_worker: Optional[_RemoveWorker] = None
        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(420)        # debounce 420 ms
        self._search_timer.timeout.connect(self._do_search)
        self._last_query = ""

        self._build_ui()

    # ── UI construction ───────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        self.setStyleSheet(self._stylesheet())
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._make_header())

        self._stack = QStackedWidget()
        self._stack.addWidget(self._page_search())    # 0 = search/results
        self._stack.addWidget(self._page_removing())  # 1 = live log
        self._stack.addWidget(self._page_done())      # 2 = done
        root.addWidget(self._stack, 1)

    # ── Header ────────────────────────────────────────────────────────────────

    def _make_header(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("ar_header")
        bar.setFixedHeight(52)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(18, 0, 18, 0)
        lay.setSpacing(10)

        title = QLabel("💣  App Remover")
        title.setStyleSheet(
            f"color: {RED}; font-size: 16px; font-weight: 700;"
        )
        lay.addWidget(title)

        sub = QLabel("— search any app, remove every trace")
        sub.setStyleSheet(f"color: {TEXT_SEC}; font-size: 11px;")
        lay.addWidget(sub)
        lay.addStretch()

        return bar

    # ── Page 0 — Search & Results ─────────────────────────────────────────────

    def _page_search(self) -> QWidget:
        page = QWidget()
        page.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(10)

        # ── Search bar ─────────────────────────────────────────────────────────
        search_card = QFrame()
        search_card.setObjectName("card")
        search_lay = QHBoxLayout(search_card)
        search_lay.setContentsMargins(12, 10, 12, 10)
        search_lay.setSpacing(10)

        search_icon = QLabel("🔍")
        search_icon.setStyleSheet("font-size: 16px;")
        search_lay.addWidget(search_icon)

        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText(
            "Search apps…  e.g. VeePN, chrome, discord, docker"
        )
        self._search_input.setStyleSheet(f"""
            QLineEdit {{
                background: transparent;
                border: none;
                color: {TEXT_PRI};
                font-size: 14px;
                font-weight: 500;
            }}
            QLineEdit::placeholder {{ color: {TEXT_SEC}; }}
        """)
        self._search_input.textChanged.connect(self._on_query_changed)
        self._search_input.returnPressed.connect(self._do_search)
        search_lay.addWidget(self._search_input, 1)

        self._clear_btn = QPushButton("✕")
        self._clear_btn.setFixedSize(28, 28)
        self._clear_btn.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {TEXT_SEC};"
            f"border: none; font-size: 14px; }}"
            f"QPushButton:hover {{ color: {TEXT_PRI}; }}"
        )
        self._clear_btn.clicked.connect(self._clear_search)
        self._clear_btn.hide()
        search_lay.addWidget(self._clear_btn)

        lay.addWidget(search_card)

        # ── Status row ─────────────────────────────────────────────────────────
        status_row = QHBoxLayout()
        self._status_lbl = QLabel(
            "Type to search • Finds apps across apt, snap, flatpak, Wine, "
            "/opt, AppImages, and config directories"
        )
        self._status_lbl.setStyleSheet(f"color: {TEXT_SEC}; font-size: 10px;")
        status_row.addWidget(self._status_lbl)
        status_row.addStretch()

        self._select_all_btn = QPushButton("Select All")
        self._select_all_btn.setObjectName("ghost_btn")
        self._select_all_btn.setFixedHeight(26)
        self._select_all_btn.clicked.connect(self._select_all)
        self._select_all_btn.hide()
        status_row.addWidget(self._select_all_btn)

        self._select_none_btn = QPushButton("None")
        self._select_none_btn.setObjectName("ghost_btn")
        self._select_none_btn.setFixedHeight(26)
        self._select_none_btn.clicked.connect(self._select_none)
        self._select_none_btn.hide()
        status_row.addWidget(self._select_none_btn)

        lay.addLayout(status_row)

        # ── Results scroll area ────────────────────────────────────────────────
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background: transparent;")

        self._results_w = QWidget()
        self._results_w.setStyleSheet("background: transparent;")
        self._results_lay = QVBoxLayout(self._results_w)
        self._results_lay.setContentsMargins(0, 0, 0, 0)
        self._results_lay.setSpacing(5)
        self._results_lay.addStretch()

        scroll.setWidget(self._results_w)
        lay.addWidget(scroll, 1)

        # ── Action bar ─────────────────────────────────────────────────────────
        action = QHBoxLayout()
        action.setSpacing(10)

        self._sel_count_lbl = QLabel("")
        self._sel_count_lbl.setStyleSheet(f"color: {TEXT_SEC}; font-size: 11px;")
        action.addWidget(self._sel_count_lbl)
        action.addStretch()

        self._remove_btn = QPushButton("💣  Remove Selected")
        self._remove_btn.setObjectName("danger_btn")
        self._remove_btn.setFixedHeight(44)
        self._remove_btn.setEnabled(False)
        self._remove_btn.clicked.connect(self._start_remove)
        action.addWidget(self._remove_btn)

        lay.addLayout(action)

        return page

    # ── Page 1 — Removing (live log) ─────────────────────────────────────────

    def _page_removing(self) -> QWidget:
        page = QWidget()
        page.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(10)

        hdr = QLabel("💣  Removing application…")
        hdr.setStyleSheet(
            f"color: {RED}; font-size: 16px; font-weight: 700;"
        )
        lay.addWidget(hdr)

        self._remove_target_lbl = QLabel("")
        self._remove_target_lbl.setStyleSheet(
            f"color: {TEXT_SEC}; font-size: 11px;"
        )
        lay.addWidget(self._remove_target_lbl)

        # Live log output
        self._log_view = QPlainTextEdit()
        self._log_view.setReadOnly(True)
        self._log_view.setStyleSheet(f"""
            QPlainTextEdit {{
                background: {BG_DARK};
                color: {ACCENT1};
                border: 1px solid rgba(0,255,136,0.15);
                border-radius: 8px;
                font-family: 'Courier New', monospace;
                font-size: 11px;
                padding: 10px;
            }}
        """)
        lay.addWidget(self._log_view, 1)

        # Spinner indicator
        self._remove_status_lbl = QLabel("⟳  Working…")
        self._remove_status_lbl.setStyleSheet(
            f"color: {ACCENT1}; font-size: 12px;"
        )
        self._remove_status_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self._remove_status_lbl)

        return page

    # ── Page 2 — Done ────────────────────────────────────────────────────────

    def _page_done(self) -> QWidget:
        page = QWidget()
        page.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(24, 24, 24, 24)
        lay.setSpacing(14)
        lay.addStretch()

        check = QLabel("✅")
        check.setStyleSheet("font-size: 52px;")
        check.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(check)

        self._done_title = QLabel("Removal Complete!")
        self._done_title.setStyleSheet(
            f"color: {ACCENT1}; font-size: 20px; font-weight: 700;"
        )
        self._done_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self._done_title)

        self._done_summary = QLabel("")
        self._done_summary.setStyleSheet(f"color: {TEXT_SEC}; font-size: 12px;")
        self._done_summary.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._done_summary.setWordWrap(True)
        lay.addWidget(self._done_summary)

        lay.addStretch()

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        btn_row.addStretch()

        again_btn = QPushButton("🔍  Search Again")
        again_btn.setObjectName("ghost_btn")
        again_btn.setFixedHeight(42)
        again_btn.clicked.connect(self._reset)
        btn_row.addWidget(again_btn)
        btn_row.addStretch()
        lay.addLayout(btn_row)

        return page

    # ── Search logic ──────────────────────────────────────────────────────────

    def _on_query_changed(self, text: str) -> None:
        self._clear_btn.setVisible(bool(text))
        if text.strip():
            self._search_timer.start()
        else:
            self._search_timer.stop()
            self._clear_results()

    def _clear_search(self) -> None:
        self._search_input.clear()
        self._clear_results()

    def _clear_results(self) -> None:
        self._cards.clear()
        self._selected.clear()
        while self._results_lay.count() > 1:
            item = self._results_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._status_lbl.setText(
            "Type to search • Finds apps across apt, snap, flatpak, Wine, "
            "/opt, AppImages, and config directories"
        )
        self._select_all_btn.hide()
        self._select_none_btn.hide()
        self._sel_count_lbl.setText("")
        self._remove_btn.setEnabled(False)

    def _do_search(self) -> None:
        query = self._search_input.text().strip()
        if not query or query == self._last_query:
            return
        self._last_query = query

        # Cancel any running search
        if self._search_worker and self._search_worker.isRunning():
            self._search_worker.terminate()

        self._clear_results()
        self._status_lbl.setText(f"🔍  Searching for '{query}'…")
        self._select_all_btn.hide()
        self._select_none_btn.hide()

        self._search_worker = _SearchWorker(query)
        self._search_worker.found.connect(self._on_entry_found)
        self._search_worker.finished.connect(lambda r: self._on_search_done(query, r))
        self._search_worker.start()

    def _on_entry_found(self, entry) -> None:
        """Add a result card to the UI as soon as it's found."""
        card = _AppCard(entry)
        card.toggled.connect(self._on_card_toggled)
        self._cards.append(card)
        # Insert before the stretch
        self._results_lay.insertWidget(self._results_lay.count() - 1, card)
        self._update_status_bar()

    def _on_search_done(self, query: str, results: list) -> None:
        if not results:
            self._status_lbl.setText(
                f"No apps found matching '{query}'.  "
                f"Try a shorter term or check if it's spelled correctly."
            )
        else:
            n = len(results)
            self._status_lbl.setText(
                f"Found {n} match{'es' if n != 1 else ''} for '{query}'"
            )
        self._select_all_btn.setVisible(bool(results))
        self._select_none_btn.setVisible(bool(results))

    # ── Card interaction ──────────────────────────────────────────────────────

    def _on_card_toggled(self, entry, checked: bool) -> None:
        key = entry.location
        if checked:
            self._selected[key] = entry
        else:
            self._selected.pop(key, None)
        self._update_status_bar()

    def _update_status_bar(self) -> None:
        n = len(self._selected)
        if n:
            total_size = sum(
                getattr(e, "size_bytes", 0)
                for e in self._selected.values()
            )
            size_str = f" — {_fmt_size(total_size)}" if total_size else ""
            self._sel_count_lbl.setText(
                f"☑  {n} item{'s' if n != 1 else ''} selected{size_str}"
            )
            self._remove_btn.setEnabled(True)
        else:
            self._sel_count_lbl.setText("")
            self._remove_btn.setEnabled(False)

    def _select_all(self) -> None:
        for card in self._cards:
            card.check(True)
            self._selected[card.entry.location] = card.entry
        self._update_status_bar()

    def _select_none(self) -> None:
        for card in self._cards:
            card.check(False)
        self._selected.clear()
        self._update_status_bar()

    # ── Removal logic ─────────────────────────────────────────────────────────

    def _start_remove(self) -> None:
        if not self._selected:
            return

        # Use the first selected entry's name as the "app name"
        # The AppRemovalEngine will do a full deep-scan by name
        entries = list(self._selected.values())
        # Pick the most canonical name: prefer apt/snap/flatpak over config
        best = next(
            (e for e in entries if e.source in ("apt", "snap", "flatpak", "opt", "wine")),
            entries[0],
        )
        app_name = best.package_id or best.name

        self._log_view.clear()
        self._remove_target_lbl.setText(f"Removing: {app_name}")
        self._stack.setCurrentIndex(1)

        self._remove_worker = _RemoveWorker(app_name, entries)
        self._remove_worker.log_line.connect(self._append_log)
        self._remove_worker.finished.connect(self._on_remove_done)
        self._remove_worker.start()

    def _append_log(self, msg: str) -> None:
        self._log_view.appendPlainText(msg)
        # Auto-scroll to bottom
        bar = self._log_view.verticalScrollBar()
        bar.setValue(bar.maximum())

    def _on_remove_done(self, report) -> None:
        self._remove_status_lbl.setText("✓  Done")
        # Build summary
        freed = report.bytes_freed if hasattr(report, "bytes_freed") else 0
        self._done_title.setText("Application Removed!")
        self._done_summary.setText(
            f"Removed {report.total_removed} component(s) — "
            f"{report.total_failed} skipped.\n"
            f"Space freed: {_fmt_size(freed)}"
        )
        QTimer.singleShot(600, lambda: self._stack.setCurrentIndex(2))

    # ── Reset ─────────────────────────────────────────────────────────────────

    def _reset(self) -> None:
        self._clear_results()
        self._search_input.clear()
        self._last_query = ""
        self._log_view.clear()
        self._stack.setCurrentIndex(0)

    # ── Stylesheet ─────────────────────────────────────────────────────────────

    @staticmethod
    def _stylesheet() -> str:
        return f"""
        AppRemoverWidget {{
            background: {BG_DARK};
            font-family: 'Segoe UI', 'Inter', sans-serif;
        }}
        QFrame#ar_header {{
            background: {BG_PANEL};
            border-bottom: 1px solid rgba(239,68,68,0.20);
        }}
        QFrame[objectName="card"] {{
            background: {BG_CARD};
            border-radius: 10px;
            border: 1px solid rgba(255,255,255,0.06);
        }}
        QPushButton[objectName="danger_btn"] {{
            background: {RED};
            color: #fff;
            border: none;
            border-radius: 8px;
            font-weight: 700;
            font-size: 13px;
            padding: 0 20px;
        }}
        QPushButton[objectName="danger_btn"]:hover {{
            background: #ff6666;
        }}
        QPushButton[objectName="danger_btn"]:disabled {{
            background: rgba(239,68,68,0.25);
            color: rgba(255,255,255,0.3);
        }}
        QPushButton[objectName="ghost_btn"] {{
            background: rgba(255,255,255,0.06);
            color: {TEXT_SEC};
            border: 1px solid rgba(255,255,255,0.10);
            border-radius: 7px;
            font-size: 11px;
            padding: 0 12px;
        }}
        QPushButton[objectName="ghost_btn"]:hover {{
            background: rgba(255,255,255,0.11);
            color: {TEXT_PRI};
        }}
        QScrollArea, QAbstractScrollArea {{
            background: transparent; border: none;
        }}
        QScrollBar:vertical {{
            background: transparent; width: 5px; border-radius: 3px;
        }}
        QScrollBar::handle:vertical {{
            background: rgba(255,255,255,0.15); border-radius: 3px; min-height: 18px;
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        QLabel {{ background: transparent; }}
        QLineEdit {{ background: transparent; }}
        """
