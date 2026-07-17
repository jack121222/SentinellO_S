"""Live camera preview window — operator sees the camera during profile scan."""
from __future__ import annotations

import os
from typing import Optional

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFont, QImage, QPixmap
from PyQt6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget

from ui.styles.theme import ACCENT1, ACCENT2, BG_CARD, BG_DARK, TEXT_PRI, TEXT_SEC, YELLOW
from core.logging.logger import get_logger

log = get_logger(__name__)


class CameraPreviewWindow(QWidget):
    """Full-screen overlay showing live webcam feed during operator scan."""

    scan_finished = pyqtSignal(str)  # gender result

    def __init__(self, camera_index: int = 0, parent=None) -> None:
        super().__init__(parent)
        self._camera_index = camera_index
        self._cap = None
        self._cv2 = None
        self._frame_count = 0
        self._scan_result = "unknown"

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        self.showFullScreen()
        self.setStyleSheet(f"background-color: {BG_DARK};")

        self._build_ui()
        self._init_camera()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(40, 40, 40, 40)
        root.setSpacing(16)

        title = QLabel("SENTINEL — Operator Verification")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setFont(QFont("Segoe UI", 22, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {ACCENT1};")
        root.addWidget(title)

        subtitle = QLabel("Camera active — please look at the screen")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setFont(QFont("Segoe UI", 13))
        subtitle.setStyleSheet(f"color: {TEXT_SEC};")
        root.addWidget(subtitle)

        frame = QFrame()
        frame.setStyleSheet(
            f"QFrame {{ background: {BG_CARD}; border: 2px solid rgba(92,207,230,0.35); border-radius: 12px; }}"
        )
        fl = QVBoxLayout(frame)
        fl.setContentsMargins(8, 8, 8, 8)

        self._video = QLabel()
        self._video.setMinimumSize(640, 480)
        self._video.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._video.setStyleSheet("background: #000; border-radius: 8px;")
        self._video.setText("Initializing camera...")
        self._video.setStyleSheet(
            f"background: #000; color: {TEXT_SEC}; font-size: 14px; border-radius: 8px;"
        )
        fl.addWidget(self._video, alignment=Qt.AlignmentFlag.AlignCenter)
        root.addWidget(frame, stretch=1)

        self._status = QLabel("● LIVE — Scanning operator profile")
        self._status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status.setFont(QFont("Consolas", 12))
        self._status.setStyleSheet(f"color: {ACCENT2};")
        root.addWidget(self._status)

        self._hint = QLabel("Your image is used locally for greeting only — never uploaded.")
        self._hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._hint.setStyleSheet(f"color: {TEXT_SEC}; font-size: 11px;")
        root.addWidget(self._hint)

    def _init_camera(self) -> None:
        try:
            from core.brain.camera_scanner import camera_available, available_camera_indices
            if not camera_available(self._camera_index):
                indices = available_camera_indices()
                if indices:
                    self._camera_index = indices[0]
                else:
                    self._show_no_camera()
                    return
        except Exception:
            pass

        try:
            import cv2
            self._cv2 = cv2
            self._cap = cv2.VideoCapture(self._camera_index)
            if not self._cap.isOpened():
                self._show_no_camera()
                return
            self._timer = QTimer(self)
            self._timer.timeout.connect(self._update_frame)
            self._timer.start(33)
        except ImportError:
            self._show_no_camera()
        except Exception as e:
            log.warning("Camera preview init failed: %s", e)
            self._show_no_camera()

    def _show_no_camera(self) -> None:
        self._video.setText("No camera detected\nContinuing with voice profile...")
        self._status.setText("● OFFLINE — Using saved profile")
        self._status.setStyleSheet(f"color: {YELLOW};")
        QTimer.singleShot(2000, lambda: self._finish("unknown"))

    def _update_frame(self) -> None:
        if not self._cap or not self._cv2:
            return
        ret, frame = self._cap.read()
        if not ret or frame is None:
            return

        self._frame_count += 1
        rgb = self._cv2.cvtColor(frame, self._cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        img = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888)
        self._video.setPixmap(
            QPixmap.fromImage(img).scaled(
                self._video.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

        if self._frame_count == 45:
            self._status.setText("● ANALYZING — Building operator profile...")
        if self._frame_count >= 90:
            self._run_scan(frame)

    def _run_scan(self, frame) -> None:
        if hasattr(self, "_scan_done") and self._scan_done:
            return
        self._scan_done = True
        if hasattr(self, "_timer"):
            self._timer.stop()

        gender = "unknown"
        try:
            from core.brain.camera_scanner import CameraScanner
            scanner = CameraScanner(self._camera_index)
            if scanner._cv2 is not None:
                import tempfile
                fd, path = tempfile.mkstemp(suffix=".jpg")
                os.close(fd)
                scanner._cv2.imwrite(path, frame)
                gender, conf = scanner._analyze_image(path)
                os.unlink(path)
                self._status.setText(f"● COMPLETE — Profile scan done (confidence {conf:.0%})")
            else:
                gender, conf = scanner.scan()
                self._status.setText(
                    f"● COMPLETE — Profile scan done (confidence {conf:.0%})"
                    if conf > 0 else "● COMPLETE — Profile scan done"
                )
        except Exception as e:
            log.warning("Inline scan failed: %s", e)

        self._scan_result = gender
        self._status.setStyleSheet(f"color: {ACCENT1};")
        QTimer.singleShot(800, lambda: self._finish(gender))

    def _finish(self, gender: str) -> None:
        if self._cap:
            self._cap.release()
        self.scan_finished.emit(gender)
        self.close()

    def closeEvent(self, event) -> None:
        if self._cap:
            self._cap.release()
        super().closeEvent(event)
