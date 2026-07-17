"""Smart Process Manager — GUI for the Process Guardian."""
from __future__ import annotations

from typing import List, Optional

from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.process_guardian.intelligence import ProcessIntelligence
from core.process_guardian.models import ProcessInfo, ProcessSnapshot, RiskLevel
from core.process_guardian.optimizer import OptimizationAssistant
from core.process_guardian.safety_controller import SafetyController
from core.process_guardian.scanner import ProcessScanner
from ui.styles.theme import (
    ACCENT1,
    ACCENT2,
    BG_CARD,
    BG_DARK,
    BG_PANEL,
    ORANGE,
    RED,
    TEXT_PRI,
    TEXT_SEC,
    YELLOW,
)


def _risk_color(level: RiskLevel) -> str:
    return {
        RiskLevel.SAFE: ACCENT1,
        RiskLevel.WARN: YELLOW,
        RiskLevel.CRITICAL: ORANGE,
        RiskLevel.LOCKED: RED,
    }.get(level, TEXT_SEC)


class _ScanWorker(QThread):
    finished = pyqtSignal(object)

    def run(self) -> None:
        scanner = ProcessScanner()
        self.finished.emit(scanner.snapshot())


class SmartProcessManagerWidget(QWidget):
    """Smart Linux Process Guardian — live process table with explanations."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._scanner = ProcessScanner()
        self._intel = ProcessIntelligence()
        self._safety = SafetyController(self._intel)
        self._optimizer = OptimizationAssistant()
        self._snapshot: Optional[ProcessSnapshot] = None
        self._selected: Optional[ProcessInfo] = None
        self._worker: Optional[_ScanWorker] = None

        self._build_ui()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(2000)
        self.refresh()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        title = QLabel("SMART PROCESS MANAGER")
        title.setObjectName("section_title")
        title.setFont(QFont("monospace", 11, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {ACCENT1}; letter-spacing: 2px;")
        root.addWidget(title)

        self._stats_bar = QFrame()
        self._stats_bar.setStyleSheet(
            f"QFrame {{ background: {BG_CARD}; border: 1px solid rgba(92,207,230,0.15); border-radius: 8px; }}"
        )
        stats_lay = QHBoxLayout(self._stats_bar)
        stats_lay.setContentsMargins(14, 10, 14, 10)
        self._cpu_lbl = QLabel("CPU: --%")
        self._ram_lbl = QLabel("RAM: -- / --")
        self._battery_lbl = QLabel("Battery Impact: --")
        self._count_lbl = QLabel("Processes: --")
        for lbl in (self._cpu_lbl, self._ram_lbl, self._battery_lbl, self._count_lbl):
            lbl.setStyleSheet(f"color: {TEXT_PRI}; font-size: 12px;")
            stats_lay.addWidget(lbl)
        stats_lay.addStretch()
        root.addWidget(self._stats_bar)

        toolbar = QHBoxLayout()
        self._search = QLineEdit()
        self._search.setPlaceholderText("Search process...")
        self._search.setStyleSheet(
            f"QLineEdit {{ background: {BG_PANEL}; color: {TEXT_PRI}; border: 1px solid rgba(92,207,230,0.2); "
            f"border-radius: 6px; padding: 6px 10px; }}"
        )
        self._search.textChanged.connect(self._apply_filter)
        toolbar.addWidget(self._search, stretch=1)

        self._refresh_btn = QPushButton("Refresh")
        self._refresh_btn.setObjectName("ghost_btn")
        self._refresh_btn.clicked.connect(self.refresh)
        toolbar.addWidget(self._refresh_btn)

        self._optimize_btn = QPushButton("Analyze")
        self._optimize_btn.setObjectName("action_btn")
        self._optimize_btn.clicked.connect(self._show_optimization)
        toolbar.addWidget(self._optimize_btn)
        root.addLayout(toolbar)

        self._table = QTableWidget()
        self._table.setColumnCount(6)
        self._table.setHorizontalHeaderLabels(["PROCESS", "CPU", "RAM", "RISK", "USER", "STATUS"])
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        self._table.setAlternatingRowColors(True)
        self._table.setStyleSheet(
            f"QTableWidget {{ background: {BG_DARK}; color: {TEXT_PRI}; gridline-color: rgba(92,207,230,0.08); "
            f"border: 1px solid rgba(92,207,230,0.12); border-radius: 6px; }}"
            f"QHeaderView::section {{ background: {BG_PANEL}; color: {TEXT_SEC}; padding: 6px; border: none; }}"
            f"QTableWidget::item:selected {{ background: rgba(92,207,230,0.18); }}"
        )
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col in range(1, 6):
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        self._table.itemSelectionChanged.connect(self._on_select)
        root.addWidget(self._table, stretch=2)

        self._detail = QFrame()
        self._detail.setStyleSheet(
            f"QFrame {{ background: {BG_CARD}; border: 1px solid rgba(92,207,230,0.15); border-radius: 8px; }}"
        )
        detail_lay = QVBoxLayout(self._detail)
        detail_lay.setContentsMargins(14, 12, 14, 12)

        self._detail_title = QLabel("Selected Process")
        self._detail_title.setStyleSheet(f"color: {ACCENT2}; font-weight: bold; font-size: 13px;")
        detail_lay.addWidget(self._detail_title)

        self._detail_body = QLabel("Select a process to see what it does and whether it is safe to close.")
        self._detail_body.setWordWrap(True)
        self._detail_body.setStyleSheet(f"color: {TEXT_PRI}; font-size: 12px; line-height: 1.4;")
        detail_lay.addWidget(self._detail_body)

        btn_row = QHBoxLayout()
        self._close_btn = QPushButton("CLOSE PROCESS")
        self._close_btn.setObjectName("danger_btn")
        self._close_btn.setEnabled(False)
        self._close_btn.clicked.connect(self._close_selected)
        btn_row.addWidget(self._close_btn)
        btn_row.addStretch()
        detail_lay.addLayout(btn_row)
        root.addWidget(self._detail, stretch=1)

    def refresh(self) -> None:
        if self._worker and self._worker.isRunning():
            return
        self._worker = _ScanWorker()
        self._worker.finished.connect(self._on_snapshot)
        self._worker.start()

    def _on_snapshot(self, snapshot: ProcessSnapshot) -> None:
        self._snapshot = snapshot
        self._update_stats(snapshot)
        self._populate_table(snapshot.processes)

    def _update_stats(self, snapshot: ProcessSnapshot) -> None:
        s = snapshot.system
        self._cpu_lbl.setText(f"CPU: {s.cpu_percent:.0f}%")
        ram_gb = s.ram_used_mb / 1024
        total_gb = s.ram_total_mb / 1024
        self._ram_lbl.setText(f"RAM: {ram_gb:.1f}GB / {total_gb:.1f}GB")
        impact = s.battery_impact.replace("_", " ").title()
        if s.battery_percent is not None:
            impact += f" ({s.battery_percent:.0f}%)"
        self._battery_lbl.setText(f"Battery Impact: {impact}")
        self._count_lbl.setText(f"Processes: {s.process_count}")

    def _populate_table(self, processes: List[ProcessInfo]) -> None:
        filter_text = self._search.text().lower()
        rows = [p for p in processes if filter_text in p.name.lower()]

        self._table.setRowCount(len(rows))
        self._row_map: dict[int, ProcessInfo] = {}

        for r, proc in enumerate(rows):
            self._row_map[r] = proc
            items = [
                proc.name,
                f"{proc.cpu_percent:.1f}%",
                f"{proc.ram_mb:.0f} MB",
                f"{proc.risk_icon} {proc.risk_label}",
                proc.user,
                proc.status,
            ]
            for c, text in enumerate(items):
                item = QTableWidgetItem(text)
                if c == 3:
                    item.setForeground(QColor(_risk_color(proc.risk_level)))
                self._table.setItem(r, c, item)

        if self._selected:
            for r, proc in self._row_map.items():
                if proc.pid == self._selected.pid:
                    self._table.selectRow(r)
                    break

    def _apply_filter(self) -> None:
        if self._snapshot:
            self._populate_table(self._snapshot.processes)

    def _on_select(self) -> None:
        rows = self._table.selectionModel().selectedRows()
        if not rows:
            self._selected = None
            self._close_btn.setEnabled(False)
            self._detail_body.setText("Select a process to see what it does and whether it is safe to close.")
            return

        row = rows[0].row()
        proc = getattr(self, "_row_map", {}).get(row)
        if not proc:
            return
        self._selected = proc
        self._update_detail(proc)

    def _update_detail(self, proc: ProcessInfo) -> None:
        profile = self._intel.explain(proc)
        allowed, reason = self._safety.can_kill(proc)

        lines = [
            f"Name: {profile.display_name} (PID {proc.pid})",
            f"What it does: {profile.purpose}",
            f"Why running: {profile.why_running or 'Active on the system'}",
            f"If closed: {profile.close_effect}",
            f"If kept: {profile.keep_effect or 'Continues using resources'}",
        ]
        if proc.children:
            lines.append(f"Child processes: {len(proc.children)}")
        if reason:
            lines.append(f"Safety: {reason}")

        self._detail_title.setText(f"{proc.risk_icon} {profile.display_name}")
        self._detail_body.setText("\n".join(lines))

        can_close = allowed and proc.risk_level not in (RiskLevel.LOCKED, RiskLevel.CRITICAL)
        if proc.profile and proc.profile.kill_allowed == 0:
            can_close = False
        self._close_btn.setEnabled(can_close)
        if proc.risk_level == RiskLevel.WARN:
            self._close_btn.setText("CLOSE PROCESS (Confirm)")
        elif not can_close:
            self._close_btn.setText("LOCKED")
        else:
            self._close_btn.setText("CLOSE PROCESS")

    def _close_selected(self) -> None:
        if not self._selected:
            return
        proc = self._selected
        force = proc.risk_level == RiskLevel.WARN

        if force:
            reply = QMessageBox.question(
                self,
                "Confirm close",
                f"{proc.name} may affect system services.\n\nProceed with closing PID {proc.pid}?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
            force = True

        result = self._safety.kill(proc, force_confirm=force)
        if result.success:
            QMessageBox.information(self, "Process closed", result.message)
            self._selected = None
            self.refresh()
        else:
            QMessageBox.warning(self, "Cannot close", result.message)

    def _show_optimization(self) -> None:
        if not self._snapshot:
            self.refresh()
            return
        suggestions = self._optimizer.analyze(self._snapshot)
        if not suggestions:
            QMessageBox.information(
                self,
                "Optimization",
                "Analysis complete.\n\nNo safe background optimizations found right now.",
            )
            return

        best = suggestions[0]
        names = ", ".join(p.name for p in best.processes[:5])
        msg = (
            f"{best.title}\n\n{best.description}\n\n"
            f"Processes: {names}\n"
            f"Potential RAM gain: +{best.ram_gain_mb:.0f} MB\n"
            f"Estimated battery: +{best.battery_gain_min} min\n\n"
            "Select a process from the table and use CLOSE PROCESS to apply manually."
        )
        QMessageBox.information(self, "Optimization Assistant", msg)


# Backward-compatible alias
ProcessManager = SmartProcessManagerWidget
