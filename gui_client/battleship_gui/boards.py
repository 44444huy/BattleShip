"""Small, testable models for live boards and recorded matches."""

from dataclasses import dataclass, field
import re

ROWS = "ABCDEFGHIJ"
RESULT_MARK = {"HIT": "X", "MISS": "O"}


def position(cell):
    if not re.fullmatch(r"[A-J](?:10|[1-9])", cell):
        raise ValueError("Tọa độ không hợp lệ.")
    return ROWS.index(cell[0]), int(cell[1:]) - 1


@dataclass(frozen=True)
class Ship:
    cell: str
    direction: str
    length: int

    def squares(self):
        r, c = position(self.cell)
        if self.direction not in {"H", "V"} or not 1 <= self.length <= 10:
            raise ValueError("Hướng hoặc chiều dài tàu không hợp lệ.")
        end = (c if self.direction == "H" else r) + self.length
        if end > 10:
            raise ValueError("Tàu vượt khỏi bàn cờ.")
        return tuple(
            (r + (i if self.direction == "V" else 0), c + (i if self.direction == "H" else 0))
            for i in range(self.length)
        )


@dataclass
class Board:
    rows: list[list[str]] = field(default_factory=lambda: [list("." * 10) for _ in ROWS])

    def copy(self):
        return Board([row[:] for row in self.rows])

    def shot(self, cell, result):
        r, c = position(cell)
        self.rows[r][c] = RESULT_MARK[result]

    def ship(self, ship):
        for r, c in ship.squares():
            self.rows[r][c] = "S"

    def cell(self, cell):
        r, c = position(cell)
        return self.rows[r][c]


@dataclass
class FleetDraft:
    specs: dict[int, tuple[str, int]] = field(default_factory=dict)
    ships: dict[int, Ship] = field(default_factory=dict)

    def place(self, number, cell, direction):
        ship = Ship(cell, direction, self.specs[number][1])
        candidate = set(ship.squares())
        for other_id, other in self.ships.items():
            if other_id != number and candidate.intersection(other.squares()):
                raise ValueError("Tàu bị chồng lên tàu khác.")
        self.ships[number] = ship

    def board(self):
        board = Board()
        for ship in self.ships.values():
            board.ship(ship)
        return board

    @property
    def complete(self):
        return len(self.specs) == 5 and self.ships.keys() == self.specs.keys()

    def command_args(self):
        if not self.complete:
            raise ValueError("Hãy đặt đủ 5 tàu trước khi gửi.")
        return tuple(part for number, ship in sorted(self.ships.items())
                     for part in (number, ship.cell, ship.direction))
