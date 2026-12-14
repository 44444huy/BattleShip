"""Route server events and connect the screens to the transport and model."""

from collections import deque
from time import monotonic

from PySide6.QtCore import Qt, QTimer, Slot
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMainWindow, QMessageBox, QStackedWidget, QVBoxLayout, QWidget

from .connection import Connection
from .protocol import ProtocolError, REPLIES, credentials, parse_line
from .replay import Replay
from .state import LISTS, Session
from .style import STYLE
from .views.lobby import LobbyView
from .views.login import LoginView
from .views.match import MatchView
from .views.records import RecordsView, ReplayView

LOBBY_QUERIES = (("LIST_ONLINE", ()), ("LIST_READY", ()), ("LIST_CHALLENGES", ()), ("STATS", ()))
RECORD_QUERIES = (("STATS", ()), ("LEADERBOARD", (0,)), ("HISTORY", (0,)))
PARTS = set(LISTS) | set(LISTS.values()) | {"BOARD_ROW", "REPLAY_EVENT", "FLEET_SHIP", "OWN_SHIP"}
HEARTBEAT_INTERVAL = 15


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("BattleShip")
        self.resize(1060, 740)
        self.setMinimumSize(820, 615)
        self.setStyleSheet(STYLE)
        self.session = Session()
        self.connection = Connection(self)
        self.connection.line.connect(self.on_line)
        self.connection.closed.connect(self.on_closed)
        self.connected = self.connecting = False
        self.generation = None
        self.pending = None
        self.timeout_at = 0
        self.next_heartbeat_at = 0.0
        self.jobs = deque()
        self.rank_offset = self.history_offset = 0
        self.replay_return = None
        self.dialog = None
        self.closing = self.close_allowed = False

        root = QWidget()
        self.setCentralWidget(root)
        entire = QVBoxLayout(root)
        entire.setContentsMargins(0, 0, 0, 0)
        entire.setSpacing(0)
        header = QWidget()
        header.setObjectName("masthead")
        bar = QHBoxLayout(header)
        bar.setContentsMargins(24, 8, 24, 8)
        name = QLabel("BATTLESHIP")
        name.setObjectName("brand")
        self.network = QLabel("Chưa kết nối")
        self.network.setObjectName("network")
        bar.addWidget(name)
        bar.addStretch()
        bar.addWidget(self.network)
        entire.addWidget(header)

        self.stack = QStackedWidget()
        self.login_view = LoginView(self)
        self.lobby = LobbyView(self)
        self.match_view = MatchView(self)
        self.records = RecordsView(self)
        self.replay_view = ReplayView(self)
        for page in (self.login_view, self.lobby, self.match_view, self.records, self.replay_view):
            self.stack.addWidget(page)
        entire.addWidget(self.stack, 1)
        self.notice = QLabel()
        self.notice.setWordWrap(True)
        self.notice.setTextFormat(Qt.TextFormat.PlainText)
        self.notice.setObjectName("notice")
        entire.addWidget(self.notice)
        self.inform("Nhập địa chỉ server rồi chọn Kết nối.")
        self.ticker = QTimer(self)
        self.ticker.timeout.connect(self.tick)
        self.ticker.start(150)
        self.render()

    @property
    def busy(self):
        return self.pending is not None or bool(self.jobs) or self.closing

    def page(self, widget):
        self.stack.setCurrentWidget(widget)
        self.render()

    def inform(self, text, error=False):
        self.notice.setText(text)
        self.notice.setProperty("error", error)
        self.notice.style().unpolish(self.notice)
        self.notice.style().polish(self.notice)

    def render(self):
        self.network.setText("Đang kết nối…" if self.connecting else
                             (f"TCP · {self.session.username}" if self.session.username else "TCP đã kết nối")
                             if self.connected else "Chưa kết nối")
        page = self.stack.currentWidget()
        if page is self.login_view:
            page.render(self.connected, self.connecting, self.busy)
        elif page is self.lobby:
            page.render(self.session, self.busy)
        elif page is self.match_view:
            page.render(self.session, self.busy)
        elif page is self.records:
            page.render(self.session, self.busy)
        elif page is self.replay_view and self.session.replay is not None:
            page.render(self.session.replay)

    def connect_to(self, host, port):
        if not host.strip():
            self.inform("Hãy nhập địa chỉ server.", True)
            return
        self.connecting = True
        self.generation = self.connection.connect_to(host.strip(), port)
        self.timeout_at = monotonic() + 8
        self.inform(f"Đang kết nối đến {host.strip()}:{port}…")
        self.render()

    def authenticate(self, name):
        user = self.login_view.username.text().strip()
        password = self.login_view.password.text()
        try:
            credentials(user, password)
        except ProtocolError as error:
            self.inform(str(error), True)
            return
        if self.command(name, user, password):
            self.login_view.password.clear()

    def command(self, name, *args):
        if self.busy:
            return False
        return self._send(name, args)

    def _send(self, name, args):
        if not self.connected or self.pending:
            return False
        try:
            self.connection.send(name, *args)
        except (OSError, ProtocolError) as error:
            self.inform(str(error), True)
            return False
        self.pending = name, (() if name in {"LOGIN", "REGISTER"} else args)
        self.timeout_at = monotonic() + 10
        self.render()
        return True

    def schedule(self, items):
        self.jobs.extend(items)
        self.render()
        QTimer.singleShot(0, self.pump)

    def pump(self):
        if self.pending is None and self.jobs and self.connected and not self.closing:
            name, args = self.jobs.popleft()
            if not self._send(name, args):
                self.jobs.clear()
                self.render()

    def refresh_lobby(self):
        if not self.busy and self.session.username and not self.session.active_match:
            self.schedule(LOBBY_QUERIES)

    def return_lobby(self):
        self.jobs.clear()
        self.page(self.lobby)
        self.schedule(LOBBY_QUERIES)

    def open_records(self):
        if self.session.active_match:
            return
        self.jobs.clear()
        self.page(self.records)
        self.schedule(RECORD_QUERIES)

    def refresh_records(self):
        if not self.busy:
            self.schedule(RECORD_QUERIES)

    def load_page(self, name, offset):
        if offset >= 0:
            self.command(name, offset)

    def replay_finished_match(self):
        match = self.session.match
        if match and match.result and match.result[0] != "ABORTED":
            self.open_replay(match.result[2])

    def open_replay(self, match_id):
        if self.busy or self.session.active_match:
            return
        self.session.replay = Replay(match_id)
        self.replay_return = self.stack.currentWidget()
        self.page(self.replay_view)
        if not self.command("REPLAY", match_id):
            self.exit_replay()

    def exit_replay(self):
        self.jobs.clear()
        self.page(self.replay_return or self.records)

    def placement_allowed(self):
        match = self.session.match
        return (not self.busy and match is not None and match.phase == "placement"
                and match.fleet_spec_ready and not match.fleet_ready and not match.automatic
                and match.clock.remaining() > 0)

    def place_ship(self, number, coordinate, direction):
        if not self.placement_allowed() or number is None:
            return
        draft = self.session.match.draft
        try:
            draft.place(number, coordinate, direction)
        except ValueError as error:
            self.inform(str(error), True)
            return
        self.inform(f"Đã đặt {draft.specs[number][0]} tại {coordinate}. Bố trí chưa gửi lên server.")
        for other in sorted(draft.specs):
            if other not in draft.ships:
                self.match_view.select_ship(other)
                break
        self.render()

    def remove_ship(self, number):
        if self.placement_allowed():
            self.session.match.draft.ships.pop(number, None)
            self.render()

    def submit_fleet(self):
        if self.placement_allowed() and self.session.match.draft.complete:
            self.command("PLACE_FLEET", *self.session.match.draft.command_args())

    def shoot(self, coordinate):
        match = self.session.match
        if match and match.can_shoot and match.enemy.cell(coordinate) == ".":
            self.command("SHOOT", coordinate)

    def confirm(self, text, callback):
        if self.dialog is not None:
            return
        dialog = QMessageBox(QMessageBox.Icon.Question, "BattleShip", text,
                             QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, self)
        dialog.setDefaultButton(QMessageBox.StandardButton.No)
        dialog.button(QMessageBox.StandardButton.Yes).setText("Đồng ý")
        dialog.button(QMessageBox.StandardButton.No).setText("Quay lại")
        self.dialog = dialog

        def finish(result):
            self.dialog = None
            dialog.deleteLater()
            if result == QMessageBox.StandardButton.Yes:
                callback()

        dialog.finished.connect(finish)
        dialog.open()

    def confirm_resign(self):
        match = self.session.match
        if self.session.active_match:
            self.confirm("Đầu hàng sẽ kết thúc trận và tính là một trận thua. Bạn muốn tiếp tục?",
                         lambda: self.command("RESIGN") if self.session.match is match and self.session.active_match else None)

    def is_reply(self, kind, args):
        if self.pending is None:
            return False
        name, requested = self.pending
        if kind == "ERROR":
            return True
        if kind != REPLIES[name]:
            return False
        if kind in ("GAME_PAUSED", "GAME_RESUMED", "DRAW_DECLINED"):
            return args[0] == self.session.username
        if kind == "MATCH_START" and self.session.matched_opponent:
            return False  # A ranked match can beat a pending ACCEPT to the server.
        if kind == "GAME_RESULT":
            return args[1] == ("DRAW_ACCEPTED" if name == "ACCEPT_DRAW" else "RESIGN")
        if kind == "SHOT_RESULT":
            return args[0] == requested[0]
        return True

    @Slot(int, str)
    def on_line(self, generation, line):
        if generation != self.generation:
            return
        try:
            event = parse_line(line)
            kind, args = event.kind, event.args
            pending = self.pending if self.is_reply(kind, args) else None
            if kind == "PONG" and pending is None:
                return  # Background heartbeat. A manual PING still gets a notice.
            self.session.apply(event, pending)
            if pending:
                self.pending = None
            self.handle_event(kind, args, pending)
            if kind not in PARTS:
                self.render()
            if self.pending is None and self.jobs:
                QTimer.singleShot(0, self.pump)
        except (ValueError, KeyError, IndexError, OverflowError, OSError) as error:
            self.disconnect_session(f"Không đọc được phản hồi BattleShip: {error}", True)

    def handle_event(self, kind, args, pending):
        if kind == "CONNECTED":
            self.connected = True
            self.connecting = False
            self.inform("Đã kết nối TCP. Bạn có thể kiểm tra PING hoặc đăng nhập.")
        elif kind == "PONG":
            self.inform("Server đã trả lời PONG.")
        elif kind == "REGISTER_OK":
            self.inform("Đã đăng ký. Nhập lại mật khẩu và chọn Đăng nhập.")
        elif kind == "LOGIN_OK":
            self.inform(f"Đã đăng nhập: {self.session.username}.")
            self.return_lobby()
        elif kind == "LOGOUT_OK":
            self.session = Session()
            self.jobs.clear()
            self.rank_offset = self.history_offset = 0
            self.page(self.login_view)
            self.inform("Đã đăng xuất.")
        elif kind == "ERROR":
            self.inform(f"Server từ chối: {' '.join(args)}", True)
            if pending and pending[0] == "REPLAY":
                self.exit_replay()
        elif kind == "MATCH_START":
            self.next_heartbeat_at = 0.0
            self.jobs.clear()
            self.page(self.match_view)
            self.inform("Đã vào trận. Chuẩn bị đội tàu.")
        elif kind == "AUTO_FLEET":
            self.inform("Đã hết giờ đặt tàu; server sẽ cấp đội tàu.")
        elif kind == "FLEET_READY":
            self.inform("Đội tàu đã được server chấp nhận.")
        elif kind == "GAME_READY":
            self.inform("Hai bên đã sẵn sàng. Chỉ bắn khi đến lượt bạn.")
        elif kind == "GAME_PAUSE_EXPIRED":
            self.inform("Đã hết thời gian tạm dừng.")
        elif kind == "DRAW_EXPIRED":
            self.inform("Đề nghị hòa đã hết hạn.")
        elif kind in ("WITHDRAW_CHALLENGE_OK", "WITHDRAW_REMATCH_OK"):
            self.inform("Đã rút lời mời.")
        elif kind in ("GAME_RESULT", "MATCH_ABORTED"):
            if self.dialog is not None:
                self.dialog.reject()
            self.inform("Trận đã kết thúc." if kind == "GAME_RESULT" else "Server đã hủy trận.", kind == "MATCH_ABORTED")
        elif kind in ("CHALLENGE_FROM", "REMATCH_REQUEST"):
            title = "thách đấu" if kind == "CHALLENGE_FROM" else "tái đấu"
            self.inform(f"{args[0]} vừa mời bạn {title}.")
        elif kind in ("READY_OK", "UNREADY_OK", "CHALLENGE_SENT", "CHALLENGE_DECLINED", "CHALLENGE_CANCELLED",
                      "REMATCH_SENT", "REMATCH_DECLINED", "REMATCH_CANCELLED"):
            descriptions = {"READY_OK": "Đã vào hàng đợi xếp hạng.", "UNREADY_OK": "Đã rời hàng đợi.",
                            "CHALLENGE_SENT": "Đã gửi lời thách đấu.", "CHALLENGE_DECLINED": "Lời mời bị từ chối.",
                            "CHALLENGE_CANCELLED": "Lời mời đã bị hủy.", "REMATCH_SENT": "Đã gửi lời mời tái đấu.",
                            "REMATCH_DECLINED": "Đối thủ từ chối tái đấu.", "REMATCH_CANCELLED": "Lời mời tái đấu đã bị hủy."}
            self.inform(descriptions[kind])
        elif kind == "LEADERBOARD_END" and pending:
            self.rank_offset = pending[1][0]
        elif kind == "HISTORY_END" and pending:
            self.history_offset = pending[1][0]
        elif kind == "REPLAY_END" and self.stack.currentWidget() is self.replay_view:
            replay = self.session.replay
            if not replay.complete:
                self.schedule((("REPLAY", (replay.match_id, replay.cursor)),))
        elif kind == "BYE":
            if self.closing:
                self.finish_close()
            else:
                self.disconnect_session("Đã đóng kết nối.")

    def tick(self):
        now = monotonic()
        if (self.pending or self.connecting) and now >= self.timeout_at:
            self.disconnect_session("Server không phản hồi đúng hạn. Hãy kết nối lại.", True)
        if self.connected and not self.closing and self.session.active_match and now >= self.next_heartbeat_at:
            try:
                # Use the socket queue without occupying the player's pending command.
                self.connection.send("PING", "HEARTBEAT")
            except ConnectionError:
                pass  # Retry on the next tick if the queue was full.
            else:
                self.next_heartbeat_at = now + HEARTBEAT_INTERVAL
        if self.stack.currentWidget() is self.match_view:
            self.match_view.update_clock()
        elif self.stack.currentWidget() is self.lobby:
            self.lobby.update_queue_timer(self.session.queued_at)

    @Slot(int, str)
    def on_closed(self, generation, reason):
        if generation == self.generation:
            if self.closing:
                self.finish_close()
            else:
                during_match = self.session.active_match
                detail = " Trận đang chơi không thể nối lại." if during_match else ""
                self.disconnect_session(reason + detail, True)

    def disconnect_session(self, message="Đã ngắt kết nối.", error=False):
        self.generation = None
        self.connection.disconnect()
        self.connected = self.connecting = False
        self.pending = None
        self.jobs.clear()
        self.rank_offset = self.history_offset = 0
        self.session = Session()
        if self.dialog is not None:
            self.dialog.reject()
        self.login_view.password.clear()
        self.page(self.login_view)
        self.inform(message, error)

    def start_close(self):
        self.jobs.clear()
        if self.connected and self.pending is None and self._send("QUIT", ()):
            self.closing = True
            QTimer.singleShot(1200, self.finish_close)
        else:
            self.finish_close()

    def finish_close(self):
        self.generation = None
        self.connection.disconnect()
        self.close_allowed = True
        self.close()

    def closeEvent(self, event):
        if self.close_allowed:
            event.accept()
            return
        event.ignore()
        if self.closing:
            return
        if self.session.active_match:
            self.confirm("Thoát khi đang chơi sẽ tính là thua do rời trận. Bạn muốn thoát?", self.start_close)
        else:
            QTimer.singleShot(0, self.start_close)
