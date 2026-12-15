"""Project server events onto a client view; the server remains authoritative."""

from dataclasses import dataclass, field
from time import monotonic

from .boards import Board, FleetDraft, ROWS, Ship
from .protocol import ProtocolError
from .replay import Replay

RESULTS = {"WIN": "Thắng", "LOSE": "Thua", "DRAW": "Hòa"}
REASONS = {"MATCH_TIMEOUT": "Hết thời gian trận đấu",
           "ALL_SHIPS_SUNK": "Tất cả tàu của một bên đã chìm", "RESIGN": "Đầu hàng",
           "DRAW_ACCEPTED": "Hai bên đồng ý hòa", "DISCONNECT": "Mất kết nối",
           "LOGOUT": "Đăng xuất",
           "TURN_TIMEOUT_LIMIT": "Hết giờ lượt 3 lần",
           "SERVER_ERROR": "Lỗi server", "SERVER_SHUTDOWN": "Server đã dừng"}
MODES = {"MATCHMAKING": "Xếp hạng", "CHALLENGE": "Thách đấu", "REMATCH": "Tái đấu"}


@dataclass
class Clock:
    deadline: float | None = None
    frozen_ms: int = 0

    def start(self, ms):
        self.frozen_ms = max(0, ms)
        self.deadline = monotonic() + self.frozen_ms / 1000

    def remaining(self):
        return (max(0, round((self.deadline - monotonic()) * 1000))
                if self.deadline is not None else self.frozen_ms)

    def freeze(self, ms=None):
        self.frozen_ms = self.remaining() if ms is None else max(0, ms)
        self.deadline = None


@dataclass
class Match:
    opponent: str = ""
    mode: str = ""
    phase: str = "placement"
    draft: FleetDraft = field(default_factory=FleetDraft)
    fleet_spec_ready: bool = False
    own: Board = field(default_factory=Board)
    enemy: Board = field(default_factory=Board)
    own_sunk: set = field(default_factory=set)
    enemy_sunk_ships: dict[int, Ship] = field(default_factory=dict)
    automatic: bool = False
    fleet_ready: bool = False
    my_turn: bool | None = None
    waiting_turn: bool = True
    paused_by: str = ""
    draw: str = ""
    result: tuple | None = None
    clock: Clock = field(default_factory=Clock)
    snapshot: tuple | None = None
    message: str = "Đang nhận danh sách tàu…"

    @property
    def enemy_sunk(self):
        return {square for ship in self.enemy_sunk_ships.values() for square in ship.squares()}

    @property
    def can_shoot(self):
        return (self.phase == "battle" and self.my_turn and not self.waiting_turn
                and not self.paused_by and not self.draw and self.clock.remaining() > 0)

    def apply(self, kind, args):
        if kind == "FLEET_BEGIN":
            if int(args[0]) != 5:
                raise ProtocolError("Số tàu không được hỗ trợ.")
            self.clock.start(int(args[1]))
            self.message = "Chọn tàu, chọn hướng rồi bấm vào ô bắt đầu."
        elif kind == "FLEET_SHIP":
            number, length = int(args[0]), int(args[2])
            if number not in range(1, 6) or number in self.draft.specs or not 1 <= length <= 10:
                raise ProtocolError("Thông tin tàu không hợp lệ.")
            self.draft.specs[number] = (args[1], length)
        elif kind == "FLEET_END":
            if len(self.draft.specs) != 5:
                raise ProtocolError("Danh sách tàu chưa đầy đủ.")
            self.fleet_spec_ready = True
        elif kind == "AUTO_FLEET":
            self.automatic = True
            self.clock.freeze(0)
            self.draft.ships.clear()
            self.message = "Hết giờ đặt tàu. Server đang cấp đội tàu tự động."
        elif kind == "OWN_SHIP":
            number = int(args[0])
            if int(args[3]) != self.draft.specs[number][1]:
                raise ProtocolError("Chiều dài tàu không khớp.")
            self.draft.place(number, args[1], args[2])
        elif kind == "FLEET_READY":
            self.fleet_ready = True
            self.own = self.draft.board()
            self.message = ("Server đã đặt tàu tự động. " if self.automatic else "Đã chấp nhận đội tàu. ") + "Đang chờ bắt đầu."
        elif kind == "GAME_READY":
            self.phase = "battle"
            self.waiting_turn = True
            self.clock.freeze(0)
            self.message = "Trận đã bắt đầu."
        elif kind in ("YOUR_TURN", "OPPONENT_TURN"):
            self.my_turn = kind == "YOUR_TURN"
            self.waiting_turn = False
            self.clock.start(int(args[0]))
        elif kind == "TURN_TIMEOUT":
            self.waiting_turn = True
            self.clock.freeze(0)
            self.message = f"{args[0]} đã hết giờ bắn."
        elif kind in ("SHOT_RESULT", "OPPONENT_SHOT"):
            target = self.enemy if kind == "SHOT_RESULT" else self.own
            target.shot(*args)
            self.waiting_turn = True  # Each successful shot is followed by a turn or result.
            shot = "Bạn bắn" if kind == "SHOT_RESULT" else "Đối thủ bắn"
            self.message = f"{shot} {args[0]}: {'trúng' if args[1] == 'HIT' else 'trượt'}."
        elif kind == "SHIP_SUNK":
            ship = Ship(args[1], args[2], int(args[3]))
            ship.squares()
            self.enemy_sunk_ships[int(args[0])] = ship
            self.message = "Bạn đã đánh chìm một tàu đối thủ!"
        elif kind == "YOUR_SHIP_SUNK":
            self.own_sunk.update(self.draft.ships[int(args[0])].squares())
            self.message = "Đối thủ đã đánh chìm một tàu của bạn."
        elif kind == "GAME_PAUSED":
            self.paused_by = args[0]
            self.clock.freeze(int(args[1]))
        elif kind in ("GAME_RESUMED", "GAME_PAUSE_EXPIRED"):
            self.paused_by = ""
            self.waiting_turn = True
        elif kind in ("DRAW_OFFER_SENT", "DRAW_OFFER"):
            self.draw = "sent" if kind == "DRAW_OFFER_SENT" else "received"
            self.clock.freeze()
        elif kind in ("DRAW_DECLINED", "DRAW_EXPIRED"):
            self.draw = ""
            self.waiting_turn = True
            self.message = ("Đề nghị hòa đã hết hạn." if kind == "DRAW_EXPIRED"
                            else "Đề nghị hòa đã bị từ chối.")
        elif kind == "BOARD_BEGIN":
            if self.snapshot is not None or args[0] not in ("OWN", "OPPONENT"):
                raise ProtocolError("Bắt đầu ảnh bàn cờ không hợp lệ.")
            self.snapshot = (args[0], [])
        elif kind == "BOARD_ROW":
            if self.snapshot is None or len(self.snapshot[1]) >= 10:
                raise ProtocolError("Hàng bàn cờ không đúng thứ tự.")
            owner, rows = self.snapshot
            if (args[0] != ROWS[len(rows)] or len(args[1]) != 10
                    or not set(args[1]) <= set(".XO" if owner == "OPPONENT" else ".SXO")):
                raise ProtocolError("Hàng bàn cờ không hợp lệ.")
            rows.append(list(args[1]))
        elif kind == "BOARD_END":
            if self.snapshot is None or len(self.snapshot[1]) != 10:
                raise ProtocolError("Ảnh bàn cờ chưa đầy đủ.")
            owner, rows = self.snapshot
            if owner == "OWN":
                self.own = Board(rows)
            else:
                self.enemy = Board(rows)
            self.snapshot = None
        elif kind == "GAME_RESULT":
            self.finish((args[0], args[1], int(args[2]), int(args[3]), int(args[4])))
        elif kind == "MATCH_ABORTED":
            self.finish(("ABORTED", args[1], int(args[0]), None, None))

    def finish(self, result):
        self.phase = "finished"
        self.result = result
        self.snapshot = None
        self.draw = self.paused_by = ""
        self.clock.freeze(0)


# (prefix, member event) for lists whose first line declares their length.
LISTS = {"ONLINE_LIST": "ONLINE_PLAYER", "READY_LIST": "READY_PLAYER",
         "CHALLENGE_LIST": "CHALLENGER", "LEADERBOARD_BEGIN": "RANK", "HISTORY_BEGIN": "HISTORY_ITEM"}
ENDS = {"ONLINE_LIST_END": "ONLINE_LIST", "READY_LIST_END": "READY_LIST",
        "CHALLENGE_LIST_END": "CHALLENGE_LIST", "LEADERBOARD_END": "LEADERBOARD_BEGIN",
        "HISTORY_END": "HISTORY_BEGIN"}


@dataclass
class Session:
    username: str = ""
    registered: bool = False
    queued_at: float | None = None
    online: list = field(default_factory=list)
    ready: list = field(default_factory=list)
    incoming: set = field(default_factory=set)
    outgoing: str = ""
    rematch_in: str = ""
    rematch_out: str = ""
    last_opponent: str = ""
    matched_opponent: str = ""
    match: Match | None = None
    stats: tuple | None = None
    ranking: list = field(default_factory=list)
    history: list = field(default_factory=list)
    next_rank: int = -1
    next_history: int = -1
    replay: Replay | None = None
    lists: dict = field(default_factory=dict)

    @property
    def queued(self):
        return self.queued_at is not None

    @property
    def active_match(self):
        return self.match is not None and self.match.phase != "finished"

    def apply(self, event, pending=None):
        kind, args = event.kind, event.args
        command, requested = pending or ("", ())
        if kind in LISTS:
            count = int(args[0])
            if count < 0 or kind in self.lists:
                raise ProtocolError("Số dòng danh sách không hợp lệ.")
            self.lists[kind] = count, []
        elif kind in LISTS.values():
            key = next(key for key, value in LISTS.items() if value == kind)
            count, rows = self.lists[key]
            if len(rows) >= count:
                raise ProtocolError("Server gửi quá số dòng đã báo.")
            rows.append(args)
        elif kind in ENDS:
            count, rows = self.lists.pop(ENDS[kind])
            if count != len(rows):
                raise ProtocolError("Danh sách chưa đầy đủ.")
            if kind == "ONLINE_LIST_END":
                self.online = rows
            elif kind == "READY_LIST_END":
                self.ready = rows
            elif kind == "CHALLENGE_LIST_END":
                self.incoming = {row[0] for row in rows}
            elif kind == "LEADERBOARD_END":
                self.ranking = rows
                self.next_rank = int(args[0])
            else:
                self.history = rows
                self.next_history = int(args[0])
        elif kind == "REGISTER_OK":
            self.registered = True
        elif kind == "LOGIN_OK":
            self.username = args[0]
        elif kind == "READY_OK":
            if self.queued_at is None:
                self.queued_at = monotonic()
        elif kind == "UNREADY_OK":
            self.queued_at = None
        elif kind == "CHALLENGE_FROM":
            self.incoming.add(args[0])
        elif kind == "CHALLENGE_SENT":
            self.outgoing = args[0]
            self.queued_at = None
        elif kind in ("CHALLENGE_CANCELLED", "CHALLENGE_DECLINED", "DECLINE_CHALLENGE_OK"):
            self.incoming.discard(args[0])
            if self.outgoing == args[0]:
                self.outgoing = ""
        elif kind == "WITHDRAW_CHALLENGE_OK" and self.outgoing == args[0]:
            self.outgoing = ""
        elif kind == "REMATCH_REQUEST":
            self.rematch_in = args[0]
        elif kind == "REMATCH_SENT":
            self.rematch_out = args[0]
            self.queued_at = None
        elif kind in ("REMATCH_CANCELLED", "REMATCH_DECLINED", "DECLINE_REMATCH_OK"):
            if self.rematch_out == args[0]:
                self.rematch_out = ""
            if self.rematch_in == args[0]:
                self.rematch_in = ""
        elif kind == "WITHDRAW_REMATCH_OK" and self.rematch_out == args[0]:
            self.rematch_out = ""
        elif kind == "MATCH_FOUND":
            self.matched_opponent = args[0]
        elif kind == "MATCH_START":
            if self.matched_opponent:
                opponent, mode = self.matched_opponent, "MATCHMAKING"
            elif command == "ACCEPT_CHALLENGE":
                opponent, mode = requested[0], "CHALLENGE"
            elif command == "ACCEPT_REMATCH" or self.rematch_out:
                opponent, mode = self.rematch_in or self.rematch_out or self.last_opponent, "REMATCH"
            elif self.outgoing:
                opponent, mode = self.outgoing, "CHALLENGE"
            else:
                opponent, mode = "", ""
            self.match = Match(opponent, mode)
            self.matched_opponent = self.outgoing = self.rematch_in = self.rematch_out = self.last_opponent = ""
            self.incoming.clear()
            self.queued_at = None
        elif kind == "STATS":
            self.stats = tuple(map(int, args))
        elif kind.startswith("REPLAY_"):
            if self.replay is None:
                raise ProtocolError("Nhận replay ngoài yêu cầu.")
            if kind == "REPLAY_BEGIN":
                self.replay.begin(args)
            elif kind == "REPLAY_EVENT":
                self.replay.add(int(args[0]), int(args[1]), args[2:])
            elif kind == "REPLAY_END":
                self.replay.end(int(args[0]))
        elif self.match is not None:
            self.match.apply(kind, args)
            if kind == "GAME_RESULT":
                self.last_opponent = self.match.opponent
            elif kind == "MATCH_ABORTED":
                self.last_opponent = ""
