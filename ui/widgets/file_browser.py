import os
import time

from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QTreeWidget,
    QTreeWidgetItem,
)

from PyQt6.QtCore import Qt


class FileBrowser(QWidget):

    def __init__(self, path):

        super().__init__()

        self.path = path

        layout = QVBoxLayout()

        self.tree = QTreeWidget()

        self.tree.setColumnCount(4)

        self.tree.setHeaderLabels([
            "Name",
            "Size",
            "Type",
            "Modified"
        ])

        layout.addWidget(self.tree)

        self.setLayout(layout)

        self.load()

    def load(self):

        self.tree.clear()

        items = sorted(os.listdir(self.path))

        for name in items:

            full = os.path.join(self.path, name)

            if os.path.isdir(full):

                size = ""

                typ = "Folder"

            else:

                size = str(round(os.path.getsize(full)/1024,1))+" KB"

                typ = os.path.splitext(name)[1]

            modified = time.strftime(
                "%d %b %Y %H:%M",
                time.localtime(os.path.getmtime(full))
            )

            row = QTreeWidgetItem([
                name,
                size,
                typ,
                modified
            ])

            self.tree.addTopLevelItem(row)

        self.tree.header().setStretchLastSection(True)
