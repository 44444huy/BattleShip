"""Framing and vocabulary shared by the client state and socket worker."""

import re
from dataclasses import dataclass

MAX_PAYLOAD = 255


class ProtocolError(ValueError):
    pass


class LineBuffer:
    def __init__(self):
        self.buffer = bytearray()

    def feed(self, chunk):
        self.buffer.extend(chunk)
        while (end := self.buffer.find(b"\n")) >= 0:
            payload = bytes(self.buffer[:end]).removesuffix(b"\r")
            del self.buffer[:end + 1]
            if len(payload) > MAX_PAYLOAD or not payload or any(
                value != 9 and not 32 <= value <= 126 for value in payload
            ):
                raise ProtocolError("Server gửi bản tin không hợp lệ.")
            yield payload.decode("ascii")
        if len(self.buffer) > MAX_PAYLOAD + int(self.buffer.endswith(b"\r")):
            raise ProtocolError("Server gửi bản tin quá dài.")


def encode_command(name, *args):
    fields = (name, *(str(arg) for arg in args))
    if not re.fullmatch(r"[A-Z_]+", name) or any(
        not re.fullmatch(r"[!-~]+", field) for field in fields
    ):
        raise ProtocolError("Lệnh chỉ được chứa đối số ASCII không có khoảng trắng.")
    payload = " ".join(fields).encode("ascii")
    if len(payload) > MAX_PAYLOAD:
        raise ProtocolError("Lệnh vượt giới hạn 255 byte.")
    return payload + b"\n"


def credentials(username, password):
    if not re.fullmatch(r"[A-Za-z0-9_]{1,31}", username):
        raise ProtocolError("Tên tài khoản phải có 1–31 chữ cái ASCII, số hoặc dấu gạch dưới.")
    if not re.fullmatch(r"[!-~]{1,63}", password):
        raise ProtocolError("Mật khẩu phải có 1–63 ký tự ASCII in được, không có dấu cách.")


# Known messages are checked here before the model interprets their fields.
FIELD_COUNTS = {
    "CONNECTED": 0, "WELCOME": 0, "PONG": 0, "BYE": 0,
    "REGISTER_OK": 0, "LOGIN_OK": 1, "LOGOUT_OK": 0,
    "READY_OK": 0, "UNREADY_OK": 0,
    "ONLINE_LIST": 1, "ONLINE_PLAYER": 2, "ONLINE_LIST_END": 0,
    "READY_LIST": 1, "READY_PLAYER": 1, "READY_LIST_END": 0,
    "CHALLENGE_LIST": 1, "CHALLENGER": 1, "CHALLENGE_LIST_END": 0,
    "CHALLENGE_SENT": 1, "CHALLENGE_FROM": 1, "CHALLENGE_DECLINED": 1,
    "CHALLENGE_CANCELLED": 1, "DECLINE_CHALLENGE_OK": 1, "WITHDRAW_CHALLENGE_OK": 1,
    "REMATCH_SENT": 1, "REMATCH_REQUEST": 1, "REMATCH_DECLINED": 1,
    "REMATCH_CANCELLED": 1, "DECLINE_REMATCH_OK": 1, "WITHDRAW_REMATCH_OK": 1,
    "MATCH_FOUND": 1, "MATCH_START": 0,
    "FLEET_BEGIN": 2, "FLEET_SHIP": 3, "FLEET_END": 0, "FLEET_READY": 0,
    "AUTO_FLEET": 0, "OWN_SHIP": 4, "GAME_READY": 0,
    "YOUR_TURN": 1, "OPPONENT_TURN": 1, "TURN_TIMEOUT": 1,
    "BOARD_BEGIN": 1, "BOARD_ROW": 2, "BOARD_END": 0,
    "SHOT_RESULT": 2, "OPPONENT_SHOT": 2, "SHIP_SUNK": 4, "YOUR_SHIP_SUNK": 1,
    "GAME_PAUSED": 2, "GAME_RESUMED": 1, "DRAW_OFFER": 1,
    "GAME_PAUSE_EXPIRED": 0, "DRAW_EXPIRED": 0,
    "DRAW_OFFER_SENT": 0, "DRAW_DECLINED": 1, "GAME_RESULT": 5,
    "MATCH_ABORTED": 2, "STATS": 4,
    "LEADERBOARD_BEGIN": 1, "RANK": 3, "LEADERBOARD_END": 1,
    "HISTORY_BEGIN": 1, "HISTORY_ITEM": 7, "HISTORY_END": 1,
    "REPLAY_BEGIN": 6, "REPLAY_END": 1,
}


@dataclass(frozen=True)
class Event:
    kind: str
    args: tuple[str, ...]


def parse_line(line):
    fields = line.split()
    if not fields:
        raise ProtocolError("Bản tin rỗng.")
    name, *args = fields
    if name in FIELD_COUNTS and len(args) != FIELD_COUNTS[name]:
        raise ProtocolError(f"Bản tin {name} thiếu hoặc thừa trường.")
    if name == "REPLAY_EVENT" and len(args) < 3:
        raise ProtocolError("Bản tin replay thiếu dữ liệu.")
    return Event(name, tuple(args))


REPLIES = {
    "PING": "PONG", "REGISTER": "REGISTER_OK", "LOGIN": "LOGIN_OK",
    "LOGOUT": "LOGOUT_OK", "QUIT": "BYE", "READY": "READY_OK", "UNREADY": "UNREADY_OK",
    "LIST_ONLINE": "ONLINE_LIST_END", "LIST_READY": "READY_LIST_END",
    "LIST_CHALLENGES": "CHALLENGE_LIST_END", "CHALLENGE": "CHALLENGE_SENT",
    "ACCEPT_CHALLENGE": "MATCH_START", "DECLINE_CHALLENGE": "DECLINE_CHALLENGE_OK",
    "WITHDRAW_CHALLENGE": "WITHDRAW_CHALLENGE_OK", "WITHDRAW_REMATCH": "WITHDRAW_REMATCH_OK",
    "REMATCH": "REMATCH_SENT", "ACCEPT_REMATCH": "MATCH_START",
    "DECLINE_REMATCH": "DECLINE_REMATCH_OK", "PLACE_FLEET": "FLEET_READY",
    "SHOOT": "SHOT_RESULT", "SHOW_BOARD": "BOARD_END", "SHOW_OPPONENT": "BOARD_END",
    "PAUSE": "GAME_PAUSED", "RESUME": "GAME_RESUMED", "DRAW": "DRAW_OFFER_SENT",
    "ACCEPT_DRAW": "GAME_RESULT", "DECLINE_DRAW": "DRAW_DECLINED", "RESIGN": "GAME_RESULT",
    "STATS": "STATS", "LEADERBOARD": "LEADERBOARD_END", "HISTORY": "HISTORY_END",
    "REPLAY": "REPLAY_END",
}
