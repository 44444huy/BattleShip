"""Rebuild two boards from server events; keep occasional seek checkpoints."""

from dataclasses import dataclass, field

from .boards import Board, Ship
from .protocol import ProtocolError


@dataclass
class Frame:
    boards: tuple[Board, Board] = field(default_factory=lambda: (Board(), Board()))
    sunk: tuple[set, set] = field(default_factory=lambda: (set(), set()))
    turn: int | None = None
    paused: bool = False
    draw: bool = False
    result: tuple | None = None
    ships: tuple[dict[int, Ship], dict[int, Ship]] = field(default_factory=lambda: ({}, {}))

    def copy(self):
        return Frame(tuple(board.copy() for board in self.boards),
                     tuple(set(cells) for cells in self.sunk), self.turn,
                     self.paused, self.draw, self.result, tuple(ships.copy() for ships in self.ships))


def player(value):
    if value not in ("0", "1"):
        raise ProtocolError("Chỉ số người chơi replay không hợp lệ.")
    return int(value)


def apply(frame, payload):
    kind, *args = payload
    expected = {"MATCH_START": 0, "SHIP": 6, "GAME_READY": 1, "SHOT": 3,
                "SUNK": 5, "TIMEOUT": 1, "PAUSE": 1, "RESUME": 1,
                "DRAW_OFFER": 1, "DRAW_DECLINED": 1, "DRAW_EXPIRED": 1, "RESULT": 4}
    if kind not in expected or len(args) != expected[kind]:
        raise ProtocolError("Sự kiện replay không hợp lệ.")
    if kind in ("SHIP", "SUNK"):
        owner = player(args[0])
        number = int(args[1])
        ship = Ship(args[2], args[3], int(args[4]))
        if kind == "SHIP":
            frame.boards[owner].ship(ship)
        else:
            frame.sunk[owner].update(ship.squares())
        frame.ships[owner][number] = ship
    elif kind == "GAME_READY":
        frame.turn = player(args[0])
    elif kind == "SHOT":
        shooter = player(args[0])
        frame.boards[1 - shooter].shot(args[1], args[2])
        frame.turn = shooter if args[2] == "HIT" else 1 - shooter
    elif kind == "TIMEOUT":
        frame.turn = 1 - player(args[0])
    elif kind in ("PAUSE", "RESUME"):
        frame.paused = kind == "PAUSE"
    elif kind in ("DRAW_OFFER", "DRAW_DECLINED", "DRAW_EXPIRED"):
        frame.draw = kind == "DRAW_OFFER"
    elif kind == "RESULT":
        if args[0] not in ("-1", "0", "1"):
            raise ProtocolError("Kết quả replay không hợp lệ.")
        frame.result = (int(args[0]), args[1], int(args[2]), int(args[3]))
        frame.turn = None
        frame.paused = frame.draw = False


class Replay:
    STEP = 64

    def __init__(self, match_id):
        self.match_id = match_id
        self.header = None
        self.events = []
        self.current = Frame()
        self.checkpoints = {0: self.current.copy()}
        self.cursor = 0
        self.page_open = False
        self.complete = False

    def begin(self, header):
        if self.page_open or self.complete or int(header[0]) != self.match_id or (
            self.header is not None and header != self.header
        ):
            raise ProtocolError("Thông tin replay không khớp.")
        self.header = header
        self.page_open = True

    def add(self, seq, elapsed, payload):
        if not self.page_open or seq != len(self.events) + 1 or elapsed < 0 or (
            self.events and elapsed < self.events[-1][1]
        ):
            raise ProtocolError("Thứ tự sự kiện replay không hợp lệ.")
        apply(self.current, payload)
        self.events.append((seq, elapsed, payload))
        if seq % self.STEP == 0:
            self.checkpoints[seq] = self.current.copy()

    def end(self, cursor):
        if not self.page_open or (cursor != -1 and (
            cursor <= self.cursor or cursor != len(self.events)
        )) or (cursor == -1 and not self.current.result):
            raise ProtocolError("Replay chưa đầy đủ hoặc con trỏ không hợp lệ.")
        self.page_open = False
        self.cursor = cursor
        self.complete = cursor == -1

    def at(self, step):
        if not 0 <= step <= len(self.events):
            raise ValueError("Bước replay không hợp lệ.")
        anchor = step // self.STEP * self.STEP
        frame = self.checkpoints[anchor].copy()
        for _, _, payload in self.events[anchor:step]:
            apply(frame, payload)
        return frame
