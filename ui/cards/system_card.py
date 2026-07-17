from PyQt6.QtWidgets import QFrame, QLabel, QVBoxLayout
from PyQt6.QtCore import Qt
from ui.styles.theme import BG_CARD, ACCENT1, TEXT_PRI, TEXT_SEC, BORDER


class SystemCard(QFrame):
    def __init__(self, title):
        super().__init__()

        self.setFixedSize(220, 120)

        self.setStyleSheet(f"""
        QFrame{{
            background:{BG_CARD};
            border-radius:12px;
            border:1px solid rgba(92,207,230,0.18);
        }}

        QLabel{{
            color:{TEXT_PRI};
        }}
        """)

        layout = QVBoxLayout()

        self.title = QLabel(title)
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.title.setStyleSheet("""
        font-size:18px;
        font-weight:bold;
        """)

        self.value = QLabel("--")

        self.value.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.value.setStyleSheet(f"""
        font-size:30px;
        color:{ACCENT1};
        font-weight:bold;
        """)

        self.info = QLabel("")

        self.info.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.info.setStyleSheet(f"""
        color:{TEXT_SEC};
        font-size:12px;
        """)

        layout.addWidget(self.title)
        layout.addWidget(self.value)
        layout.addWidget(self.info)

        self.setLayout(layout)

    def update_card(self, value, info=""):
        self.value.setText(str(value))
        self.info.setText(info)
