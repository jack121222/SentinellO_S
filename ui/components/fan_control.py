# ui/components/fan_control.py

"""Fan control widget for SentinelOS taskbar.

Provides a small slider (0‑100 %) and an "Auto" checkbox. It communicates with
:class:`core.hardware.fan_controller.FanController` via signals.
"""

from PyQt6.QtCore import pyqtSignal, Qt
from PyQt6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QSlider,
    QWidget,
)


class FanControlWidget(QWidget):
    """Compact widget placed in the bottom taskbar.

    Emits ``speed_requested(int)`` and ``auto_requested(bool)`` which should be
    connected to a :class:`FanController` instance.
    """

    speed_requested = pyqtSignal(int)  # percent
    auto_requested = pyqtSignal(bool)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("fan_control")
        self.setFixedHeight(34)
        self.setFixedWidth(180)  # width enough for slider & checkbox

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        # Fan icon label (Unicode fan)
        icon = QLabel("🔧")
        icon.setStyleSheet("font-size: 16px; margin-right: 2px;")
        layout.addWidget(icon)

        # Slider (0‑100)
        self.slider = QSlider()
        self.slider.setOrientation(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 100)
        self.slider.setValue(0)
        self.slider.setFixedHeight(24)
        self.slider.setFixedWidth(80)
        self.slider.valueChanged.connect(self._on_slider_changed)
        layout.addWidget(self.slider)

        # Auto mode checkbox
        self.auto_cb = QCheckBox("Auto")
        self.auto_cb.stateChanged.connect(self._on_auto_toggled)
        layout.addWidget(self.auto_cb)

        # Speed label (optional, shows percent)
        self.speed_label = QLabel("0%")
        self.speed_label.setStyleSheet("font-size: 12px; margin-left: 2px;")
        layout.addWidget(self.speed_label)

    # ------------------------------------------------------------------
    # Slots called from UI interactions
    # ------------------------------------------------------------------
    def _on_slider_changed(self, value: int) -> None:
        self.speed_label.setText(f"{value}%")
        if not self.auto_cb.isChecked():
            self.speed_requested.emit(value)

    def _on_auto_toggled(self, state: int) -> None:
        enabled = bool(state)
        self.auto_requested.emit(enabled)
        # When auto is enabled, we let the controller drive the slider.
        self.slider.setEnabled(not enabled)

    # ------------------------------------------------------------------
    # Public API used by the controller to reflect hardware state
    # ------------------------------------------------------------------
    def update_speed(self, percent: int) -> None:
        """Update UI to reflect the current fan speed.

        Called from ``FanController.speed_changed``.
        """
        self.speed_label.setText(f"{percent}%")
        if not self.auto_cb.isChecked():
            self.slider.blockSignals(True)
            self.slider.setValue(percent)
            self.slider.blockSignals(False)

    def show_error(self, msg: str) -> None:
        # Simple visual cue – change label color briefly.
        self.speed_label.setStyleSheet("color: red; font-size: 12px;")
        self.speed_label.setText("Err")
        # Restore after a short timeout using QTimer.
        from PyQt6.QtCore import QTimer
        QTimer.singleShot(3000, lambda: self.speed_label.setStyleSheet(""))

