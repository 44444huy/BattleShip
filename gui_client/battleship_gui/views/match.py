from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ..state import MODES, REASONS, RESULTS
from .board import BoardView
from .common import button, label, section


def time_text(ms):
    seconds = (ms + 999) // 1000
    return f"{seconds // 60:02}:{seconds % 60:02}"


class MatchView(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self._match = None
        self._ship_rows = None
        root = section(self, "Trận BattleShip", "Mỗi người bảo vệ đội tàu của mình và bắn vào bàn đối phương.")
        head = QHBoxLayout()
        self.heading = label("", "heading")
        self.timer = QLabel("00:00")
        self.timer.setObjectName("clock")
        head.addWidget(self.heading, 1)
        head.addWidget(self.timer)
        root.addLayout(head)

        self.place_panel = QWidget()
        row = QHBoxLayout(self.place_panel)
        row.setContentsMargins(0, 0, 0, 0)
        self.ship = QComboBox()
        self.ship.setAccessibleName("Tàu cần đặt")
        self.ship.setMinimumWidth(200)
        self.direction = QComboBox()
        self.direction.setAccessibleName("Hướng đặt tàu")
        self.direction.setMinimumWidth(105)
        self.direction.addItem("Ngang →", "H")
        self.direction.addItem("Dọc ↓", "V")
        self.undo = button("Gỡ tàu đang chọn", self.remove_ship)
        self.submit = button("Gửi đội tàu", app.submit_fleet, True)
        for widget in (self.ship, self.direction, self.undo, self.submit):
            row.addWidget(widget)
        row.addStretch(1)
        self.ship.currentIndexChanged.connect(lambda _: self.update_clock())
        root.addWidget(self.place_panel)

        boards = QHBoxLayout()
        self.own = BoardView(self.place_ship)
        self.enemy = BoardView(app.shoot)
        for title, widget in (("Bàn của bạn", self.own), ("Bàn đối phương", self.enemy)):
            column = QVBoxLayout()
            column.addWidget(label(title, "heading"))
            column.addWidget(widget, 1)
            boards.addLayout(column, 1)
        root.addLayout(boards, 1)
        root.addWidget(label("■ Tàu của bạn       × Trúng       ○ Trượt       × ô đậm: tàu đã chìm", "muted"))
        self.message = label("")
        root.addWidget(self.message)

        row = QHBoxLayout()
        self.pause = button("Tạm dừng", lambda: app.command("PAUSE"))
        self.resume = button("Tiếp tục", lambda: app.command("RESUME"))
        self.draw = button("Đề nghị hòa", lambda: app.command("DRAW"))
        self.accept_draw = button("Đồng ý hòa", lambda: app.command("ACCEPT_DRAW"), True)
        self.decline_draw = button("Từ chối hòa", lambda: app.command("DECLINE_DRAW"))
        self.resign = button("Đầu hàng", app.confirm_resign)
        self.rematch = button("Mời tái đấu", lambda: app.command("REMATCH"), True)
        self.withdraw_rematch = button("Rút lời mời tái đấu", lambda: app.command("WITHDRAW_REMATCH"))
        self.accept_rematch = button("Đồng ý tái đấu", lambda: app.command("ACCEPT_REMATCH"), True)
        self.decline_rematch = button("Từ chối tái đấu", lambda: app.command("DECLINE_REMATCH"))
        self.lobby = button("Về sảnh", app.return_lobby)
        self.replay = button("Xem lại trận", app.replay_finished_match)
        for widget in (self.pause, self.resume, self.draw, self.accept_draw, self.decline_draw, self.resign,
                       self.rematch, self.withdraw_rematch, self.accept_rematch, self.decline_rematch, self.lobby, self.replay):
            row.addWidget(widget)
        row.addStretch()
        root.addLayout(row)

    def place_ship(self, cell):
        self.app.place_ship(self.ship.currentData(), cell, self.direction.currentData())

    def remove_ship(self):
        self.app.remove_ship(self.ship.currentData())

    def _render_choices(self, match):
        rows = [(n, f"{name} · {length} ô{' · đã đặt' if n in match.draft.ships else ''}")
                for n, (name, length) in sorted(match.draft.specs.items())]
        if rows == self._ship_rows and match is self._match:
            return
        previous = self.ship.currentData()
        self._ship_rows = rows
        self._match = match
        self.ship.blockSignals(True)
        self.ship.clear()
        for number, text in rows:
            self.ship.addItem(text, number)
        target = self.ship.findData(previous)
        if target >= 0:
            self.ship.setCurrentIndex(target)
        self.ship.blockSignals(False)

    @staticmethod
    def control(widget, show, enabled):
        widget.setVisible(bool(show))
        widget.setEnabled(bool(enabled))

    def render(self, session, busy):
        match = session.match
        if match is None:
            return
        self._render_choices(match)
        self.place_panel.setVisible(match.phase == "placement")
        playing = match.phase == "battle"
        active = match.phase != "finished"
        self.control(self.pause, playing and not match.paused_by, not busy and not match.draw)
        self.control(self.resume, playing and match.paused_by, not busy and match.paused_by == session.username)
        self.control(self.draw, playing and not match.draw, not busy)
        self.control(self.accept_draw, playing and match.draw == "received", not busy)
        self.control(self.decline_draw, playing and match.draw == "received", not busy)
        self.control(self.resign, active, not busy)
        self.control(self.rematch, not active and not session.rematch_in and match.result[0] != "ABORTED",
                     not busy and not session.rematch_out)
        self.control(self.withdraw_rematch, not active and session.rematch_out, not busy)
        self.control(self.accept_rematch, not active and session.rematch_in, not busy)
        self.control(self.decline_rematch, not active and session.rematch_in, not busy)
        self.control(self.lobby, not active, True)
        self.control(self.replay, not active and match.result[0] != "ABORTED", not busy)
        description = match.message
        if not active:
            outcome, reason, number, rating, change = match.result
            explanation = REASONS.get(reason, reason)
            description = f"{RESULTS.get(outcome, 'Trận đã hủy')} · {explanation} · Trận #{number}"
            if rating is not None:
                description += f" · Elo {rating} ({change:+d})"
            if session.rematch_in:
                description += f" · {session.rematch_in} muốn tái đấu."
            elif session.rematch_out:
                description += f" · Đang chờ {session.rematch_out} trả lời."
        self.message.setText(description)
        self.timer.setVisible(active)
        self.update_clock()

    def update_clock(self):
        match = self.app.session.match
        if match is None:
            return
        busy = self.app.busy
        remaining = match.clock.remaining()
        state = "Kết thúc"
        placing = (match.phase == "placement" and match.fleet_spec_ready and not match.fleet_ready
                   and not match.automatic and remaining > 0 and not busy)
        if match.phase == "placement":
            state = ("Chờ đối thủ" if match.fleet_ready else "Đặt tàu" if remaining else "Chờ server")
        elif match.phase == "battle":
            if match.draw:
                state = "Đối thủ đề nghị hòa" if match.draw == "received" else "Đã gửi đề nghị hòa"
            elif match.paused_by:
                state = "Đang tạm dừng"
            elif match.waiting_turn or not remaining:
                state = "Chờ server báo lượt"
            else:
                state = "Lượt của bạn" if match.my_turn else "Lượt đối thủ"
        mode = MODES.get(match.mode, "")
        self.heading.setText(f"{state}   ·   {match.opponent or 'Đối thủ'}" + (f"   ·   {mode}" if mode else ""))
        self.timer.setText(time_text(remaining))
        for control in (self.ship, self.direction):
            control.setEnabled(placing)
        self.undo.setEnabled(placing and self.ship.currentData() in match.draft.ships)
        self.submit.setEnabled(placing and match.draft.complete)
        board = match.draft.board() if match.phase == "placement" and not match.fleet_ready else match.own
        self.own.render(board, match.own_sunk, placing)
        self.enemy.render(match.enemy, match.enemy_sunk, match.can_shoot and not busy, unshot_only=True)
