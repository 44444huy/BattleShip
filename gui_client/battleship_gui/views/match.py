from PySide6.QtWidgets import QButtonGroup, QComboBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..state import MODES, REASONS, RESULTS
from .board import BoardView
from .common import button, label


def time_text(ms):
    seconds = (ms + 999) // 1000
    return f"{seconds // 60:02}:{seconds % 60:02}"


class MatchView(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self._match = None
        self._ship_rows = None
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 10, 20, 10)
        root.setSpacing(7)
        head = QHBoxLayout()
        self.heading = label("", "heading")
        self.timer = QLabel("00:00")
        self.timer.setObjectName("clock")
        head.addWidget(self.heading, 1)
        head.addWidget(self.timer)
        root.addLayout(head)

        self.place_panel = QWidget()
        panel = QVBoxLayout(self.place_panel)
        panel.setContentsMargins(0, 0, 0, 0)
        panel.setSpacing(5)
        fleet = QHBoxLayout()
        self.ship_group = QButtonGroup(self)
        self.ship_buttons = {}
        for number in range(1, 6):
            ship = QPushButton()
            ship.setObjectName("fleetShip")
            ship.setCheckable(True)
            self.ship_group.addButton(ship, number)
            self.ship_buttons[number] = ship
            fleet.addWidget(ship, 1)
        self.select_ship(1)
        self.ship_group.idClicked.connect(lambda _: self.update_clock())
        panel.addLayout(fleet)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        self.direction = QComboBox()
        self.direction.setAccessibleName("Hướng đặt tàu")
        self.direction.setMinimumWidth(105)
        self.direction.addItem("Ngang →", "H")
        self.direction.addItem("Dọc ↓", "V")
        self.undo = button("Gỡ tàu đang chọn", self.remove_ship)
        self.submit = button("Gửi đội tàu", app.submit_fleet, True)
        for widget in (self.direction, self.undo, self.submit):
            row.addWidget(widget)
        row.addStretch(1)
        panel.addLayout(row)
        root.addWidget(self.place_panel)

        boards = QHBoxLayout()
        self.own = BoardView(self.place_ship)
        self.enemy = BoardView(app.shoot)
        for title, widget in (("Bàn của bạn", self.own), ("Bàn đối phương", self.enemy)):
            column = QVBoxLayout()
            column.setSpacing(5)
            column.addWidget(label(title, "boardHeading"))
            column.addWidget(widget, 1)
            boards.addLayout(column, 1)
        root.addLayout(boards, 1)
        self.legend = label("Thân có số: tàu       × Trúng       ○ Trượt       Thân đỏ: tàu đã chìm", "muted")
        root.addWidget(self.legend)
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
                       self.rematch, self.withdraw_rematch, self.accept_rematch, self.decline_rematch,
                       self.lobby, self.replay):
            row.addWidget(widget)
        row.addStretch()
        root.addLayout(row)

    def place_ship(self, cell):
        self.app.place_ship(self.ship_group.checkedId(), cell, self.direction.currentData())

    def remove_ship(self):
        self.app.remove_ship(self.ship_group.checkedId())

    def select_ship(self, number):
        self.ship_buttons[number].setChecked(True)

    def _render_choices(self, match):
        rows = [(number, name, length, number in match.draft.ships)
                for number, (name, length) in sorted(match.draft.specs.items())]
        if rows == self._ship_rows and match is self._match:
            return
        if self._match is not match:
            self.select_ship(1)
        self._ship_rows = rows
        self._match = match
        for number, button in self.ship_buttons.items():
            button.setVisible(number in match.draft.specs)
        for number, name, length, placed in rows:
            button = self.ship_buttons[number]
            status = "Đã đặt" if placed else "Chưa đặt"
            button.setText(f"{number} · {name}\n{length} ô · {status}")
            button.setAccessibleName(f"Tàu {number}, {name}, {length} ô, {status}")
            button.setProperty("placed", placed)
            button.style().unpolish(button)
            button.style().polish(button)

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
        self.legend.setVisible(match.phase != "placement")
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
        self.control(self.accept_rematch, not active and session.rematch_in, not busy)
        self.control(self.withdraw_rematch, not active and session.rematch_out, not busy)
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
        for control in (*self.ship_buttons.values(), self.direction):
            control.setEnabled(placing)
        selected = self.ship_group.checkedId()
        self.undo.setEnabled(placing and selected in match.draft.ships)
        self.submit.setEnabled(placing and match.draft.complete)
        board = match.draft.board() if match.phase == "placement" and not match.fleet_ready else match.own
        self.own.render(board, match.own_sunk, placing, ships=match.draft.ships,
                        selected_ship=selected if placing else None)
        self.enemy.render(match.enemy, match.enemy_sunk, match.can_shoot and not busy,
                          unshot_only=True, ships=match.enemy_sunk_ships)
