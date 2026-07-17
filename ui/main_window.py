import sys

from PyQt6.QtWidgets import (
    QApplication,
    QWidget,
    QLabel,
    QPushButton,
    QTextEdit,
    QFrame,
    QVBoxLayout,
    QHBoxLayout,
)

from ui.dashboard.live_dashboard import LiveDashboard


class MainWindow(QWidget):

    def __init__(self):
        super().__init__()

        self.resize(1500,900)

        self.setWindowTitle("SentinelOS AI")

        self.setStyleSheet("""

        QWidget{

            background:#0F172A;
            color:white;
            font-family:Arial;
        }

        QPushButton{

            background:#111827;
            padding:14px;
            border:none;
            color:white;
            text-align:left;
            border-radius:8px;
        }

        QPushButton:hover{

            background:#1E293B;
        }

        QLabel{

            color:white;
        }

        QTextEdit{

            background:#111827;
            border-radius:10px;
            border:1px solid #374151;
            color:white;
        }

        """)

        sidebar = QFrame()

        sidebar.setFixedWidth(220)

        side = QVBoxLayout()

        logo = QLabel("🤖 SentinelOS")

        logo.setStyleSheet("""
        font-size:22px;
        font-weight:bold;
        """)

        side.addWidget(logo)

        side.addSpacing(30)

        pages = [

            "🏠 Dashboard",
            "🤖 AI",
            "🛡 Security",
            "🌐 Network",
            "📂 Files",
            "💻 Terminal",
            "⚙ Settings"

        ]

        for page in pages:

            side.addWidget(QPushButton(page))

        side.addStretch()

        sidebar.setLayout(side)

        dashboard = LiveDashboard()

        ai = QTextEdit()

        ai.setPlainText("""

Welcome to SentinelOS AI

Future AI Features

• Explain why PC is slow

• Detect malware

• Predict failures

• AI Assistant

• Voice Control

• Automation

• AI Memory

• Security Scanner

""")

        right = QVBoxLayout()

        title = QLabel("SentinelOS Dashboard")

        title.setStyleSheet("""

font-size:28px;
font-weight:bold;

""")

        right.addWidget(title)

        right.addWidget(dashboard,3)

        right.addWidget(ai,2)

        root = QHBoxLayout()

        root.addWidget(sidebar)

        root.addLayout(right)

        self.setLayout(root)


if __name__=="__main__":

    app=QApplication(sys.argv)

    w=MainWindow()

    w.show()

    sys.exit(app.exec())
