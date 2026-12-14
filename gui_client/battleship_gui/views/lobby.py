from time import monotonic

from PySide6.QtWidgets import QAbstractItemView, QFrame, QHBoxLayout, QListWidget, QTableWidget, QVBoxLayout, QWidget

from .common import button, fill_table, label, section

STATUS = {"ONLINE": "Online", "READY": "Sẵn sàng xếp hạng", "IN_GAME": "Đang trong trận"}


class LobbyView(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        root = section(self, "Sảnh người chơi", "Ghép trận theo Elo hoặc mời một người chơi đang rảnh.")
        bar = QHBoxLayout()
        self.ready_button = button("Tìm trận xếp hạng", self.toggle_ready, True)
        self.queue_timer = label("")
        self.queue_timer.setObjectName("queueTimer")
        self.queue_timer.setWordWrap(False)
        self.queue_timer.hide()
        self.refresh = button("Làm mới", app.refresh_lobby)
        self.records = button("Xếp hạng & lịch sử", app.open_records)
        self.logout = button("Đăng xuất", lambda: app.command("LOGOUT"))
        for widget in (self.ready_button, self.queue_timer, self.refresh, self.records, self.logout):
            bar.addWidget(widget)
        bar.addStretch()
        root.addLayout(bar)
        self.summary = label("", "heading")
        status = QHBoxLayout()
        status.addWidget(self.summary, 1)
        self.withdraw = button("Rút lời mời", self.withdraw_offer)
        self.withdraw.hide()
        status.addWidget(self.withdraw)
        root.addLayout(status)
        columns = QHBoxLayout()
        players = QVBoxLayout()
        players.addWidget(label("Người chơi online", "heading"))
        self.people = QTableWidget(0, 2)
        self.people.setHorizontalHeaderLabels(["Người chơi", "Trạng thái"])
        self.people.horizontalHeader().setStretchLastSection(True)
        self.people.setColumnWidth(0, 160)
        self.people.verticalHeader().hide()
        self.people.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.people.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.people.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.people.itemSelectionChanged.connect(self.update_actions)
        players.addWidget(self.people)
        self.challenge = button("Mời thách đấu", self.invite, True)
        players.addWidget(self.challenge)
        offers = QVBoxLayout()
        self.invitation_card = QFrame()
        self.invitation_card.setObjectName("invitationCard")
        self.invitation_card.setProperty("incoming", False)
        invitations = QVBoxLayout(self.invitation_card)
        invitations.setContentsMargins(12, 10, 12, 10)
        self.invitation_heading = label("Lời mời thách đấu", "heading")
        invitations.addWidget(self.invitation_heading)
        self.invitations = QListWidget()
        self.invitations.setAccessibleName("Lời mời thách đấu")
        self.invitations.currentItemChanged.connect(self.update_actions)
        invitations.addWidget(self.invitations, 1)
        decision = QHBoxLayout()
        self.accept = button("Chấp nhận", lambda: self.respond("ACCEPT_CHALLENGE"), True)
        self.decline = button("Từ chối", lambda: self.respond("DECLINE_CHALLENGE"))
        decision.addWidget(self.accept)
        decision.addWidget(self.decline)
        invitations.addLayout(decision)
        offers.addWidget(self.invitation_card, 1)
        self.rematch_message = label("")
        offers.addWidget(self.rematch_message)
        decision = QHBoxLayout()
        self.accept_rematch = button("Đồng ý tái đấu", lambda: app.command("ACCEPT_REMATCH"))
        self.decline_rematch = button("Từ chối tái đấu", lambda: app.command("DECLINE_REMATCH"))
        decision.addWidget(self.accept_rematch)
        decision.addWidget(self.decline_rematch)
        offers.addLayout(decision)
        columns.addLayout(players, 3)
        columns.addLayout(offers, 2)
        root.addLayout(columns, 1)

    def toggle_ready(self):
        self.app.command("UNREADY" if self.app.session.queued else "READY")

    def update_queue_timer(self, queued_at):
        if queued_at is None:
            self.queue_timer.hide()
            return
        minutes, seconds = divmod(int(monotonic() - queued_at), 60)
        text = f"Đang tìm trận xếp hạng · {minutes:02d}:{seconds:02d}"
        if self.queue_timer.text() != text:
            self.queue_timer.setText(text)
        if self.queue_timer.isHidden():
            self.queue_timer.show()

    def invite(self):
        row = self.people.currentRow()
        if self.challenge.isEnabled() and self.people.item(row, 0):
            self.app.command("CHALLENGE", self.people.item(row, 0).text())

    def withdraw_offer(self):
        session = self.app.session
        if session.outgoing:
            self.app.command("WITHDRAW_CHALLENGE", session.outgoing)
        elif session.rematch_out:
            self.app.command("WITHDRAW_REMATCH")

    def respond(self, name):
        item = self.invitations.currentItem()
        if item:
            self.app.command(name, item.text())

    def update_actions(self, *_):
        session = self.app.session
        free = bool(session.username and not self.app.busy and not session.active_match)
        selected = self.people.currentRow()
        row = self.people.item(selected, 0) if selected >= 0 and self.people.selectedItems() else None
        target = next((state for name, state in session.online if row and name == row.text()), None)
        no_outgoing = not (session.outgoing or session.rematch_out)
        self.challenge.setEnabled(bool(free and row and target in {"ONLINE", "READY"} and no_outgoing))
        incoming = bool(self.invitations.currentItem())
        self.accept.setEnabled(free and incoming and no_outgoing)
        self.decline.setEnabled(free and incoming)
        self.accept_rematch.setEnabled(free and bool(session.rematch_in) and no_outgoing)
        self.decline_rematch.setEnabled(free and bool(session.rematch_in))

    def render(self, session, busy):
        self.ready_button.setText("Hủy tìm trận" if session.queued else "Tìm trận xếp hạng")
        self.ready_button.setEnabled(not busy and (session.queued or not (session.outgoing or session.rematch_out)))
        self.update_queue_timer(session.queued_at)
        self.withdraw.setVisible(bool(session.outgoing or session.rematch_out))
        self.withdraw.setEnabled(not busy and not session.active_match)
        self.refresh.setEnabled(not busy)
        self.logout.setEnabled(not busy)
        score = f" · Elo {session.stats[0]}" if session.stats else ""
        summary = f"{session.username}{score}"
        if session.rematch_out:
            summary += f"   |   Đang chờ {session.rematch_out} trả lời tái đấu"
        elif session.outgoing:
            summary += f"   |   Đã gửi lời mời cho {session.outgoing}"
        other_ready = sum(name != session.username for (name,) in session.ready)
        self.summary.setText(f"{summary}   |   {other_ready} đối thủ đang tìm trận")
        fill_table(self.people, [(name, STATUS.get(status, status))
                                for name, status in session.online if name != session.username])
        invites = sorted(session.incoming)
        if [self.invitations.item(i).text() for i in range(self.invitations.count())] != invites:
            self.invitations.clear()
            self.invitations.addItems(invites)
            for row in range(self.invitations.count()):
                item = self.invitations.item(row)
                font = item.font()
                font.setBold(True)
                item.setFont(font)
            if invites:
                self.invitations.setCurrentRow(0)
            self.invitation_heading.setText(f"Lời mời thách đấu · {len(invites)} đang chờ" if invites
                                            else "Lời mời thách đấu")
            self.invitation_card.setProperty("incoming", bool(invites))
            self.invitation_card.style().unpolish(self.invitation_card)
            self.invitation_card.style().polish(self.invitation_card)
        self.rematch_message.setText(f"{session.rematch_in} muốn tái đấu." if session.rematch_in else "")
        for widget in (self.rematch_message, self.accept_rematch, self.decline_rematch):
            widget.setVisible(bool(session.rematch_in))
        self.update_actions()
