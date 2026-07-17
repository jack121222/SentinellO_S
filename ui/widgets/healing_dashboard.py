import json
import socket
from PyQt6.QtCore import QThread, pyqtSignal, Qt, QTimer
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
    QPlainTextEdit, QProgressBar, QListWidget, QListWidgetItem, QFrame
)
from ui.styles.theme import (
    BG_DARK, BG_CARD, BG_PANEL, ACCENT1, ACCENT2, ACCENT3, 
    TEXT_PRI, TEXT_SEC, RED, ORANGE, YELLOW
)

class HealingListenerThread(QThread):
    """
    Asynchronous TCP Socket Server listening on local port 50007
    for real-time status updates from the smart runner.
    """
    event_received = pyqtSignal(dict)

    def __init__(self, host="127.0.0.1", port=50007, parent=None):
        super().__init__(parent)
        self.host = host
        self.port = port
        self.running = False
        self.server_socket = None

    def run(self):
        self.running = True
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self.server_socket.bind((self.host, self.port))
            self.server_socket.listen(5)
            self.server_socket.settimeout(1.0)
        except Exception as e:
            print(f"[HealingListener] Bind error: {e}")
            return

        while self.running:
            try:
                client_conn, addr = self.server_socket.accept()
                client_conn.settimeout(1.0)
                data_buffer = b""
                while self.running:
                    chunk = client_conn.recv(4096)
                    if not chunk:
                        break
                    data_buffer += chunk
                    if b"\n" in data_buffer:
                        break
                
                if data_buffer:
                    lines = data_buffer.decode('utf-8', errors='replace').strip().split('\n')
                    for line in lines:
                        if line:
                            try:
                                payload = json.loads(line)
                                self.event_received.emit(payload)
                            except json.JSONDecodeError:
                                pass
                client_conn.close()
            except socket.timeout:
                continue
            except Exception:
                break

    def stop(self):
        self.running = False
        if self.server_socket:
            try:
                self.server_socket.close()
            except Exception:
                pass


class HealingDashboardWidget(QWidget):
    """
    SentinelOS Sleek UI widget displaying live self-healing operations,
    typewriter consoles, installation progress, and patch histories.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()
        self.start_listener()

    def init_ui(self):
        self.setObjectName("healing_dashboard")
        
        # Main Layout
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(12)

        # Header Area
        header_frame = QFrame()
        header_frame.setObjectName("header_frame")
        header_layout = QHBoxLayout(header_frame)
        header_layout.setContentsMargins(0, 0, 0, 0)

        title_label = QLabel("SYSTEM HEALING MONITOR")
        title_label.setObjectName("section_title")
        title_label.setStyleSheet(f"font-size: 14px; font-weight: bold; color: {TEXT_PRI}; letter-spacing: 1px;")

        self.status_pill = QLabel("SYSTEM ONLINE")
        self.status_pill.setObjectName("status_pill")
        self.status_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_pill.setStyleSheet(
            f"border-radius: 4px; padding: 4px 8px; font-size: 10px; font-weight: bold; "
            f"background-color: {BG_PANEL}; color: {ACCENT1}; border: 1px solid {ACCENT1};"
        )

        header_layout.addWidget(title_label)
        header_layout.addStretch()
        header_layout.addWidget(self.status_pill)
        layout.addWidget(header_frame)

        # Ghost Stream Console Panel
        log_label = QLabel("GHOST STREAM LOGS")
        log_label.setStyleSheet(f"color: {TEXT_SEC}; font-size: 10px; font-weight: bold; letter-spacing: 1px;")
        layout.addWidget(log_label)

        self.console = QPlainTextEdit()
        self.console.setReadOnly(True)
        self.console.setObjectName("ghost_console")
        self.console.setStyleSheet(
            f"background-color: {BG_DARK}; border: 1px solid {BG_CARD}; border-radius: 4px; "
            f"font-family: 'Monospace', 'Courier New'; font-size: 11px; color: {TEXT_PRI}; padding: 8px;"
        )
        layout.addWidget(self.console)

        # sleeker acquisition progress bar (hidden until INSTALLING state)
        self.progress_container = QWidget()
        progress_layout = QVBoxLayout(self.progress_container)
        progress_layout.setContentsMargins(0, 0, 0, 0)
        progress_layout.setSpacing(4)
        
        self.progress_label = QLabel("Acquiring background package...")
        self.progress_label.setStyleSheet(f"color: {TEXT_SEC}; font-size: 10px;")
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)  # Indeterminate pulsing/glowing loader
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setStyleSheet(
            f"QProgressBar {{ background-color: {BG_DARK}; border: 1px solid {BG_CARD}; border-radius: 3px; height: 6px; }}"
            f"QProgressBar::chunk {{ background-color: {ACCENT2}; }}"
        )
        
        progress_layout.addWidget(self.progress_label)
        progress_layout.addWidget(self.progress_bar)
        self.progress_container.setVisible(False)
        layout.addWidget(self.progress_container)

        # Healing Timeline List
        timeline_label = QLabel("HEALING TIMELINE")
        timeline_label.setStyleSheet(f"color: {TEXT_SEC}; font-size: 10px; font-weight: bold; letter-spacing: 1px;")
        layout.addWidget(timeline_label)

        self.timeline_list = QListWidget()
        self.timeline_list.setObjectName("timeline_list")
        self.timeline_list.setStyleSheet(
            f"background-color: {BG_CARD}; border: 1px solid {BG_PANEL}; border-radius: 4px; "
            f"color: {TEXT_PRI}; font-size: 11px; padding: 4px;"
        )
        layout.addWidget(self.timeline_list)

        # Style Dashboard Container
        self.setStyleSheet(f"background-color: {BG_PANEL}; border-radius: 6px;")

    def start_listener(self):
        self.listener = HealingListenerThread(parent=self)
        self.listener.event_received.connect(self.handle_ipc_event)
        self.listener.start()

    def handle_ipc_event(self, event: dict):
        status = event.get("status", "").upper()
        
        if status == "ANALYZING":
            target = event.get("target", "script")
            issue = event.get("issue", "")
            # Update status indicator
            self.status_pill.setText("ANALYZING ERROR")
            self.status_pill.setStyleSheet(
                f"border-radius: 4px; padding: 4px 8px; font-size: 10px; font-weight: bold; "
                f"background-color: {BG_PANEL}; color: {ORANGE}; border: 1px solid {ORANGE};"
            )
            # Write error to Ghost Stream
            self.append_log(f"\n[!] CRASH DETECTED ON '{target}'")
            self.append_log(f"[~] Running diagnostics...\n{issue}\n")
            self.progress_container.setVisible(False)

        elif status == "INSTALLING":
            pkg = event.get("package", "")
            cmd = event.get("command", "")
            # Update status indicator
            self.status_pill.setText("INSTALLING DEP")
            self.status_pill.setStyleSheet(
                f"border-radius: 4px; padding: 4px 8px; font-size: 10px; font-weight: bold; "
                f"background-color: {BG_PANEL}; color: {ACCENT2}; border: 1px solid {ACCENT2};"
            )
            # Log progress
            self.append_log(f"[*] Package acquisition: {pkg}")
            self.append_log(f"[$] Executing: {cmd}")
            self.progress_label.setText(f"Acquiring PyPI/NPM package: {pkg}...")
            self.progress_container.setVisible(True)

        elif status == "PATCHING":
            filename = event.get("file", "")
            reason = event.get("reason", "")
            # Update status indicator
            self.status_pill.setText("PATCHING SOURCE")
            self.status_pill.setStyleSheet(
                f"border-radius: 4px; padding: 4px 8px; font-size: 10px; font-weight: bold; "
                f"background-color: {BG_PANEL}; color: {ACCENT3}; border: 1px solid {ACCENT3};"
            )
            self.append_log(f"[*] Analyzing code structure: '{filename}'")
            self.append_log(f"[~] Code healing triggered: {reason}")
            self.progress_container.setVisible(False)

        elif status == "RESOLVED":
            summary = event.get("summary", "")
            self.status_pill.setText("SYSTEM ONLINE")
            self.status_pill.setStyleSheet(
                f"border-radius: 4px; padding: 4px 8px; font-size: 10px; font-weight: bold; "
                f"background-color: {BG_PANEL}; color: {ACCENT1}; border: 1px solid {ACCENT1};"
            )
            self.append_log(f"[✓] RESOLVED: {summary}\n")
            self.progress_container.setVisible(False)
            
            # Add permanent badge to timeline
            item = QListWidgetItem(f"✓ Resolved: {summary[:50]}")
            item.setForeground(Qt.GlobalColor.green)
            self.timeline_list.addItem(item)
            self.timeline_list.scrollToBottom()

        elif status == "FAILED":
            error_msg = event.get("error", "Unknown error")
            self.status_pill.setText("REPAIR FAILED")
            self.status_pill.setStyleSheet(
                f"border-radius: 4px; padding: 4px 8px; font-size: 10px; font-weight: bold; "
                f"background-color: {BG_PANEL}; color: {RED}; border: 1px solid {RED};"
            )
            self.append_log(f"[✗] FAILED: {error_msg}\n")
            self.progress_container.setVisible(False)

            item = QListWidgetItem(f"✗ Failed: {error_msg[:50]}")
            item.setForeground(Qt.GlobalColor.red)
            self.timeline_list.addItem(item)
            self.timeline_list.scrollToBottom()

    def append_log(self, text: str):
        # Typewriter-like streaming print simulator or direct log print
        self.console.appendPlainText(text)
        self.console.verticalScrollBar().setValue(self.console.verticalScrollBar().maximum())

    def closeEvent(self, event):
        self.listener.stop()
        self.listener.wait()
        event.accept()
