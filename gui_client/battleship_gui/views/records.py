from datetime import datetime

from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QTabWidget, QTableWidget,
                               QVBoxLayout, QWidget)

from ..state import MODES, REASONS, RESULTS
from .board import BoardView
from .common import button, fill_table, label, section


def table(headers):
    widget = QTableWidget(0, len(headers))
    widget.setHorizontalHeaderLabels(headers)
    widget.horizontalHeader().setStretchLastSection(True)
    widget.verticalHeader().hide()
    widget.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    widget.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    widget.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    return widget


class RecordsView(QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        root = section(self, "Hồ sơ người chơi", "Xem Elo, kết quả các trận đã chơi và phát lại từng bước.")
        nav = QHBoxLayout()
        nav.addWidget(button("Về sảnh", app.return_lobby))
        self.refresh = button("Làm mới", app.refresh_records)
        nav.addWidget(self.refresh)
        nav.addStretch()
        root.addLayout(nav)
        self.stats = label("", "heading")
        root.addWidget(self.stats)
        self.tabs = QTabWidget()
        rank_page = QWidget()
        rank = QVBoxLayout(rank_page)
        self.ranking = table(["Hạng", "Người chơi", "Elo"])
        rank.addWidget(self.ranking)
        self.rank_prev = button("Trang trước", lambda: app.load_page("LEADERBOARD", max(0, app.rank_offset - 20)))
        self.rank_next = button("Trang tiếp", lambda: app.load_page("LEADERBOARD", app.session.next_rank))
        self.rank_info = label("")
        rank.addLayout(self.pager(self.rank_prev, self.rank_info, self.rank_next))
        history_page = QWidget()
        history = QVBoxLayout(history_page)
        self.history = table(["Mã trận", "Thời gian", "Đối thủ", "Chế độ", "Kết quả", "Δ Elo", "Lý do"])
        for column, width in enumerate((70, 145, 112, 95, 75, 65)):
            self.history.setColumnWidth(column, width)
        self.history.itemSelectionChanged.connect(self.selection_changed)
        self.history.itemDoubleClicked.connect(lambda _: self.open_selected())
        history.addWidget(self.history)
        self.history_prev = button("Trang trước", lambda: app.load_page("HISTORY", max(0, app.history_offset - 20)))
        self.history_next = button("Trang tiếp", lambda: app.load_page("HISTORY", app.session.next_history))
        self.history_info = label("")
        bar = self.pager(self.history_prev, self.history_info, self.history_next)
        self.replay = button("Xem lại trận đã chọn", self.open_selected, True)
        bar.addWidget(self.replay)
        history.addLayout(bar)
        self.tabs.addTab(rank_page, "Bảng xếp hạng")
        self.tabs.addTab(history_page, "Lịch sử của bạn")
        root.addWidget(self.tabs, 1)

    @staticmethod
    def pager(previous, info, following):
        row = QHBoxLayout()
        row.addWidget(previous)
        row.addWidget(info)
        row.addWidget(following)
        row.addStretch()
        return row

    def selection_changed(self):
        self.replay.setEnabled(not self.app.busy and bool(self.history.selectedItems()))

    def open_selected(self):
        if self.replay.isEnabled():
            self.app.open_replay(int(self.history.item(self.history.currentRow(), 0).text()))

    def render(self, session, busy):
        if session.stats is None:
            self.stats.setText("Đang lấy thống kê…")
        else:
            rating, wins, losses, draws = session.stats
            self.stats.setText(f"{session.username}   ·   Elo {rating}   ·   {wins} thắng   ·   {losses} thua   ·   {draws} hòa")
        self.refresh.setEnabled(not busy)
        self.rank_prev.setEnabled(not busy and self.app.rank_offset > 0)
        self.rank_next.setEnabled(not busy and session.next_rank != -1)
        self.history_prev.setEnabled(not busy and self.app.history_offset > 0)
        self.history_next.setEnabled(not busy and session.next_history != -1)
        self.rank_info.setText(f"Trang {self.app.rank_offset // 20 + 1}")
        extra = " · Chưa có trận ở trang này" if not session.history and not busy else ""
        self.history_info.setText(f"Trang {self.app.history_offset // 20 + 1}{extra}")
        fill_table(self.ranking, session.ranking)
        fill_table(self.history, [(match, datetime.fromtimestamp(int(start)).strftime("%d/%m/%Y %H:%M"),
                                  opponent, MODES.get(mode, mode), RESULTS.get(result, result),
                                  f"{int(delta):+d}", REASONS.get(reason, reason))
                                 for match, start, opponent, mode, result, reason, delta in session.history])
        self.selection_changed()


class ReplayView(QWidget):
    def __init__(self, app):
        super().__init__()
        self.step = 0
        self.replay = None
        root = section(self, "Xem lại trận", "Theo dõi những gì server đã ghi, từ lúc đặt tàu đến kết quả.")
        bar = QHBoxLayout()
        bar.addWidget(button("Quay lại", app.exit_replay))
        self.summary = label("", "heading")
        bar.addWidget(self.summary, 1)
        root.addLayout(bar)
        boards = QHBoxLayout()
        self.names = [label("Người chơi 1", "heading"), label("Người chơi 2", "heading")]
        self.boards = [BoardView(), BoardView()]
        for title, board in zip(self.names, self.boards):
            column = QVBoxLayout()
            title.setProperty("role", "boardHeading")
            column.addWidget(title)
            column.addWidget(board, 1)
            boards.addLayout(column, 1)
        root.addLayout(boards, 1)
        bar = QHBoxLayout()
        self.first = button("Về đầu", lambda: self.seek(0))
        self.previous = button("Bước trước", lambda: self.seek(self.step - 1))
        self.next = button("Bước tiếp", lambda: self.seek(self.step + 1), True)
        self.last = button("Đến cuối", lambda: self.seek(len(self.replay.events)))
        self.progress = label("")
        self.progress.setWordWrap(False)
        for widget in (self.first, self.previous, self.progress, self.next, self.last):
            bar.addWidget(widget)
        bar.addStretch()
        root.addLayout(bar)
        self.event_text = label("")
        root.addWidget(self.event_text)

    def render(self, replay):
        if self.replay is not replay:
            self.step = 0
            self.replay = replay
        self.seek(self.step)

    def seek(self, step):
        replay = self.replay
        if replay is None:
            return
        self.step = max(0, min(step, len(replay.events)))
        frame = replay.at(self.step)
        names = replay.header[1:3] if replay.header else ("Người chơi 1", "Người chơi 2")
        self.summary.setText(f"Trận #{replay.match_id}" + ("" if replay.complete else " · Đang tải…"))
        for i, board in enumerate(self.boards):
            self.names[i].setText(f"{names[i]}" + (" · đang lượt" if frame.turn == i and not frame.paused and not frame.draw else ""))
            board.render(frame.boards[i], frame.sunk[i], ships=frame.ships[i])
        self.first.setEnabled(self.step > 0)
        self.previous.setEnabled(self.step > 0)
        self.next.setEnabled(self.step < len(replay.events))
        self.last.setEnabled(replay.complete and self.step < len(replay.events))
        self.progress.setText(f"Bước {self.step}/{len(replay.events)}")
        text = "Trước khi trận bắt đầu."
        if self.step:
            _, elapsed, (kind, *args) = replay.events[self.step - 1]
            timestamp = f"{elapsed / 1000:.1f} giây"
            if kind == "SHOT":
                text = f"{names[int(args[0])]} bắn {args[1]}: {'trúng' if args[2] == 'HIT' else 'trượt'}."
            elif kind == "SHIP":
                how = "server đặt tự động" if args[5] == "AUTO" else "đặt thủ công"
                text = f"{names[int(args[0])]}: tàu {args[1]}, ô {args[2]}, {'ngang' if args[3] == 'H' else 'dọc'}, {args[4]} ô ({how})."
            elif kind == "SUNK":
                text = f"Tàu {args[1]} của {names[int(args[0])]} đã chìm."
            elif kind == "RESULT":
                winner = "Hòa" if args[0] == "-1" else f"{names[int(args[0])]} thắng"
                text = f"{winner} · {REASONS.get(args[1], args[1])}."
            else:
                messages = {"MATCH_START": "Mở trận.", "GAME_READY": "Bắt đầu bắn.", "TIMEOUT": "Hết lượt bắn.",
                            "PAUSE": "Tạm dừng.", "RESUME": "Tiếp tục.", "DRAW_OFFER": "Đề nghị hòa.",
                            "DRAW_DECLINED": "Từ chối hòa.", "DRAW_EXPIRED": "Đề nghị hòa hết hạn."}
                text = messages[kind]
                if args:
                    text = f"{names[int(args[0])]} · {text}"
            text = f"{timestamp} · {text}"
        self.event_text.setText(text)
