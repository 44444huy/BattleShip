from functools import partial

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QLabel, QSizePolicy, QToolButton, QWidget

from ..boards import ROWS

SYMBOLS = {".": "", "S": "■", "X": "×", "O": "○", "sunk": "×"}
MEANINGS = {".": "chưa bắn", "S": "tàu", "X": "trúng", "O": "trượt", "sunk": "tàu đã chìm"}


class BoardView(QWidget):
    def __init__(self, on_cell=None):
        super().__init__()
        self.cells = {}
        self.last = {}
        self.interactive = None
        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)
        for row, letter in enumerate(ROWS):
            axis = QLabel(letter, alignment=Qt.AlignmentFlag.AlignCenter)
            axis.setMinimumWidth(16)
            layout.addWidget(axis, row + 1, 0)
        for column in range(10):
            layout.addWidget(QLabel(str(column + 1), alignment=Qt.AlignmentFlag.AlignCenter), 0, column + 1)
            layout.setColumnStretch(column + 1, 1)
        for row, letter in enumerate(ROWS):
            layout.setRowStretch(row + 1, 1)
            for column in range(10):
                coordinate = f"{letter}{column + 1}"
                tile = QToolButton()
                tile.setObjectName("boardCell")
                tile.setMinimumSize(24, 23)
                tile.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
                if on_cell:
                    tile.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
                    tile.clicked.connect(partial(self.clicked, on_cell, coordinate))
                else:
                    tile.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                    tile.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
                self.cells[coordinate] = tile
                layout.addWidget(tile, row + 1, column + 1)
        self.setMinimumWidth(282)

    @staticmethod
    def clicked(callback, coordinate, _checked=False):
        callback(coordinate)

    def render(self, board, sunk=frozenset(), available=False, unshot_only=False):
        for r, letter in enumerate(ROWS):
            for c in range(10):
                coordinate = f"{letter}{c + 1}"
                mark = "sunk" if (r, c) in sunk else board.rows[r][c]
                enabled = bool(available and (not unshot_only or mark == "."))
                previous = self.last.get(coordinate)
                if previous == (mark, enabled):
                    continue
                tile = self.cells[coordinate]
                if previous is None or previous[0] != mark:
                    description = f"{coordinate}: {MEANINGS[mark]}"
                    tile.setToolTip(description)
                    tile.setAccessibleName(description)
                    tile.setText(SYMBOLS[mark])
                    tile.setProperty("mark", mark)
                    tile.style().unpolish(tile)
                    tile.style().polish(tile)
                tile.setEnabled(enabled)
                self.last[coordinate] = mark, enabled
