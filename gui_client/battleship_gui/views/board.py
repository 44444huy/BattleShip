from functools import partial

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QGridLayout, QLabel, QSizePolicy, QToolButton, QWidget

from ..boards import ROWS

SYMBOLS = {".": "", "S": "■", "X": "×", "O": "○", "sunk": "×"}
MEANINGS = {".": "chưa bắn", "S": "tàu", "X": "trúng", "O": "trượt", "sunk": "tàu đã chìm"}
HULL_COLORS = {
    1: ("#d0e8fa", "#30658f"),
    2: ("#c6ece5", "#237466"),
    3: ("#e1dcf8", "#635393"),
    4: ("#f4e2bb", "#8b611e"),
    5: ("#d8e9c6", "#536f37"),
}


class FleetOverlay(QWidget):
    """Paint each known ship across its cells without intercepting board input."""

    def __init__(self, parent, cells):
        super().__init__(parent)
        self.cells = cells
        self.hulls = ()
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)

    def render(self, hulls):
        if self.hulls != hulls:
            self.hulls = hulls
            self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        font = self.font()
        font.setPixelSize(14)
        font.setBold(True)
        painter.setFont(font)

        for number, squares, marks, selected in self.hulls:
            tiles = [QRectF(self.cells[f"{ROWS[r]}{c + 1}"].geometry()) for r, c in squares]
            hull = tiles[0].united(tiles[-1]).adjusted(3, 3, -3, -3)
            sunk = marks[0] == "sunk"
            fill, outline = HULL_COLORS.get(number, HULL_COLORS[1])
            if sunk:
                fill, outline = "#a63842", "#762532"
            elif selected:
                outline = "#043f69"
            painter.setBrush(QColor(fill))
            painter.setPen(QPen(QColor(outline), 3 if selected else 1.5))
            painter.drawRoundedRect(hull, 7, 7)

            for index, (tile, mark) in enumerate(zip(tiles, marks)):
                if mark == "X":
                    badge = QRectF(0, 0, 16, 16)
                    badge.moveCenter(tile.center())
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QColor("#983825"))
                    painter.drawEllipse(badge)
                if mark in {"X", "sunk"}:
                    painter.setPen(QColor("#ffffff"))
                    painter.drawText(tile, Qt.AlignmentFlag.AlignCenter, "×")
                elif index == 0:
                    painter.setPen(QColor("#173149"))
                    painter.drawText(tile, Qt.AlignmentFlag.AlignCenter, str(number))


class BoardView(QWidget):
    def __init__(self, on_cell=None):
        super().__init__()
        self.cells = {}
        self.last = {}
        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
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
                tile.setMinimumSize(24, 20)
                tile.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
                if on_cell:
                    tile.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
                    tile.clicked.connect(partial(self.clicked, on_cell, coordinate))
                else:
                    tile.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                    tile.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
                self.cells[coordinate] = tile
                layout.addWidget(tile, row + 1, column + 1)
        self.fleet_overlay = FleetOverlay(self, self.cells)
        self.setMinimumWidth(282)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fleet_overlay.setGeometry(self.rect())

    @staticmethod
    def clicked(callback, coordinate, _checked=False):
        callback(coordinate)

    def render(self, board, sunk=frozenset(), available=False, unshot_only=False, *, ships=None, selected_ship=None):
        ship_numbers = {}
        hulls = []
        for number, ship in (ships or {}).items():
            squares = ship.squares()
            ship_numbers.update((square, number) for square in squares)
            marks = tuple("sunk" if (r, c) in sunk else board.rows[r][c] for r, c in squares)
            hulls.append((number, squares, marks, number == selected_ship))
        self.fleet_overlay.render(tuple(hulls))

        for r, letter in enumerate(ROWS):
            for c in range(10):
                coordinate = f"{letter}{c + 1}"
                mark = "sunk" if (r, c) in sunk else board.rows[r][c]
                number = ship_numbers.get((r, c))
                enabled = bool(available and (not unshot_only or mark == "."))
                state = mark, number, enabled
                previous = self.last.get(coordinate)
                if previous == state:
                    continue
                tile = self.cells[coordinate]
                if previous is None or previous[:2] != state[:2]:
                    detail = f"Tàu {number} · {MEANINGS[mark]}" if number is not None else MEANINGS[mark]
                    description = f"{coordinate}: {detail}"
                    tile.setToolTip(description)
                    tile.setAccessibleName(description)
                    tile.setText("" if number is not None else SYMBOLS[mark])
                    tile.setProperty("mark", mark)
                    tile.setProperty("hasHull", number is not None)
                    tile.style().unpolish(tile)
                    tile.style().polish(tile)
                tile.setEnabled(enabled)
                self.last[coordinate] = state
