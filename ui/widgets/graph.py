from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QWidget, QVBoxLayout
import pyqtgraph as pg


class LiveGraph(QWidget):

    def __init__(self, title):

        super().__init__()

        layout = QVBoxLayout(self)

        self.graph = pg.PlotWidget()

        self.graph.setBackground("#0a1723")

        self.graph.setTitle(title)

        self.graph.showGrid(x=True, y=True)

        self.graph.setYRange(0, 100)

        self.curve = self.graph.plot([], [])

        self.data = [0] * 60

        layout.addWidget(self.graph)

        self.timer = QTimer()

        self.timer.timeout.connect(self.update_graph)

        self.timer.start(1000)

    def update_value(self, value):

        self.data.append(value)

        self.data = self.data[-60:]

    def update_graph(self):

        self.curve.setData(self.data)
