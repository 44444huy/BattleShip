"""Drive two real Qt clients against a separately launched C server."""

import os
import time
import unittest
import uuid
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
PORT = os.environ.get("BATTLESHIP_TEST_PORT")
HOST = os.environ.get("BATTLESHIP_TEST_HOST", "127.0.0.1")


@unittest.skipUnless(PORT, "Set BATTLESHIP_TEST_PORT for the live C server test")
class GuiIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication, QMessageBox
        from battleship_gui.window import MainWindow

        cls.qt = QApplication.instance() or QApplication([])
        cls.qt.setQuitOnLastWindowClosed(False)
        cls.window = MainWindow
        cls.message_box = QMessageBox
        cls.offscreen_window = Qt.WidgetAttribute.WA_DontShowOnScreen

    def setUp(self):
        self.windows = [self.window(), self.window()]
        for window in self.windows:
            window.setAttribute(self.offscreen_window)
            window.show()

    def tearDown(self):
        for window in self.windows:
            window.finish_close()
        self.qt.processEvents()

    def until(self, condition, *, timeout=8):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.qt.processEvents()
            if condition():
                return
            time.sleep(0.005)
        state = [(w.pending, w.notice.text(), w.session.username,
                  w.session.match.phase if w.session.match else None) for w in self.windows]
        self.fail(f"Đợi trạng thái GUI quá hạn: {state}")

    def click(self, widget):
        self.assertTrue(widget.isEnabled(), f"Nút chưa được bật: {widget.text()}")
        widget.click()

    def sign_in(self, window, name):
        login = window.login_view
        login.host.setText(HOST)
        login.port.setValue(int(PORT))
        self.click(login.connect_button)
        self.until(lambda: window.connected)
        self.click(login.ping_button)
        self.until(lambda: "PONG" in window.notice.text())
        login.username.setText(name)
        login.password.setText("demo_secret")
        self.click(login.register)
        self.until(lambda: not window.busy and "Đã đăng ký" in window.notice.text())
        login.password.setText("incorrect")
        self.click(login.login)
        self.until(lambda: not window.busy and "Invalid username" in window.notice.text())
        login.password.setText("demo_secret")
        self.click(login.login)
        self.until(lambda: window.session.username == name and not window.busy)
        self.assertEqual(login.password.text(), "")

    def place_fleets(self, rows="ACEGI"):
        for window in self.windows:
            self.until(lambda: window.session.match.fleet_spec_ready and not window.busy)
            for row in rows:
                self.click(window.match_view.own.cells[f"{row}1"])
            self.click(window.match_view.submit)
            self.until(lambda: window.session.match.fleet_ready and not window.busy)
        self.until(lambda: all(w.session.match.phase == "battle" for w in self.windows))

    def screenshot(self, window, name):
        directory = os.environ.get("BATTLESHIP_TEST_SCREENSHOTS")
        if directory:
            from pathlib import Path
            target = Path(directory)
            target.mkdir(parents=True, exist_ok=True)
            self.qt.processEvents()
            self.assertTrue(window.grab().save(str(target / (name + ".png"))))

    def test_ranked_game_replay_controls_and_disconnect(self):
        a, b = self.windows
        suffix = uuid.uuid4().hex[:9]
        alice, bob = f"alice_{suffix}", f"bob_{suffix}"
        self.screenshot(a, "01-login")
        self.sign_in(a, alice)
        self.sign_in(b, bob)
        self.click(a.lobby.ready_button)
        self.until(lambda: a.session.queued and not a.busy)
        self.click(a.lobby.ready_button)
        self.until(lambda: not a.session.queued and not a.busy)
        self.click(a.lobby.ready_button)
        self.until(lambda: a.session.queued and not a.busy)
        self.click(b.lobby.ready_button)
        self.until(lambda: all(w.session.active_match and w.session.match.fleet_spec_ready for w in self.windows))
        self.assertEqual((a.session.match.opponent, a.session.match.mode), (bob, "MATCHMAKING"))
        original_size = a.size()
        a.resize(a.minimumSize())
        self.qt.processEvents()
        for coordinate in ("A1", "B1", "J10"):
            tile = a.match_view.own.cells[coordinate]
            self.assertIs(a.childAt(tile.mapTo(a, tile.rect().center())), tile)
        self.screenshot(a, "02-placement")
        rows = "ABCDE"  # Touching ships must be drawn as separate hulls.
        self.place_fleets(rows)
        a.resize(original_size)
        self.until(lambda: a.session.match.can_shoot)
        own = a.match_view.own
        enemy = a.match_view.enemy
        self.assertEqual(len(own.fleet_overlay.hulls), 5)
        self.assertIn("Tàu 1", own.cells["A1"].accessibleName())
        self.assertIn("Tàu 2", own.cells["B1"].accessibleName())
        self.assertFalse(enemy.fleet_overlay.hulls)
        self.click(a.match_view.pause)
        self.until(lambda: a.session.match.paused_by == alice and b.session.match.paused_by == alice)
        self.assertFalse(b.match_view.resume.isEnabled())
        self.click(b.match_view.draw)
        self.until(lambda: a.session.match.draw == "received" and b.session.match.draw == "sent")
        self.click(a.match_view.resume)
        self.until(lambda: not a.session.match.paused_by and not b.session.match.paused_by)
        self.assertFalse(a.session.match.can_shoot)
        self.click(a.match_view.decline_draw)
        self.until(lambda: not b.session.match.draw and a.session.match.can_shoot)
        self.assertTrue(all(cell != "S" for row in a.session.match.enemy.rows for cell in row))

        self.click(a.match_view.enemy.cells["J10"])
        self.until(lambda: b.session.match.can_shoot)
        self.assertEqual(a.session.match.enemy.cell("J10"), "O")
        self.assertEqual(b.session.match.own.cell("J10"), "O")
        self.click(b.match_view.enemy.cells["J10"])
        self.until(lambda: a.session.match.can_shoot)
        self.screenshot(a, "03-battle")
        # Create more than 100 recorded events to exercise real replay pagination.
        for row in "FGHI":
            for column in range(1, 10):
                target = f"{row}{column}"
                self.click(a.match_view.enemy.cells[target])
                self.until(lambda: b.session.match.can_shoot)
                self.click(b.match_view.enemy.cells[target])
                self.until(lambda: a.session.match.can_shoot)
        for row, length in zip(rows, (5, 4, 3, 3, 2)):
            for column in range(1, length + 1):
                target = f"{row}{column}"
                self.click(a.match_view.enemy.cells[target])
                final = row == rows[-1] and column == length
                self.until(lambda: (a.session.match.enemy.cell(target) == "X" and
                                    (a.session.match.result if final else a.session.match.can_shoot)))
                if target == "A1":
                    self.assertFalse(enemy.fleet_overlay.hulls)
                    self.assertEqual(enemy.cells[target].property("mark"), "X")
                elif target == "A5":
                    self.assertEqual(len(enemy.fleet_overlay.hulls), 1)
                    self.assertEqual(enemy.cells["A1"].property("mark"), "sunk")
                    self.assertFalse(enemy.cells["B1"].property("hasHull"))
        self.until(lambda: b.session.match.result is not None)
        self.assertEqual(a.session.match.result[:2], ("WIN", "ALL_SHIPS_SUNK"))
        self.assertEqual(a.session.match.result[-2:], (1016, 16))
        self.assertEqual(b.session.match.result[-2:], (984, -16))
        self.assertEqual(len(a.session.match.enemy_sunk), 17)
        match_id = a.session.match.result[2]
        self.screenshot(a, "04-result")

        self.click(a.match_view.lobby)
        self.until(lambda: not a.busy)
        self.click(a.lobby.records)
        self.until(lambda: not a.busy and a.session.history)
        self.assertEqual(a.session.stats, (1016, 1, 0, 0))
        self.assertTrue(any(row[1:] == (alice, "1016") for row in a.session.ranking)
                        or a.session.next_rank != -1)
        self.assertEqual(int(a.session.history[0][0]), match_id)
        a.records.tabs.setCurrentIndex(1)
        a.records.history.selectRow(0)
        self.screenshot(a, "05-history")
        self.click(a.records.replay)
        self.until(lambda: a.session.replay is not None and a.session.replay.complete)
        self.assertGreater(len(a.session.replay.events), 100)
        self.click(a.replay_view.last)
        self.assertEqual([len(board.fleet_overlay.hulls) for board in a.replay_view.boards], [5, 5])
        self.assertEqual(a.replay_view.boards[1].cells["A1"].property("mark"), "sunk")
        self.assertEqual(a.replay_view.boards[0].cells["J10"].property("mark"), "O")
        self.screenshot(a, "06-replay")
        self.click(a.replay_view.first)
        self.assertTrue(all(not board.fleet_overlay.hulls for board in a.replay_view.boards))
        self.assertEqual(a.replay_view.boards[1].cells["A1"].property("mark"), ".")
        a.exit_replay()
        a.return_lobby()
        self.until(lambda: not a.busy)

        self.click(b.match_view.rematch)
        self.until(lambda: a.session.rematch_in == bob and not b.busy)
        self.click(b.match_view.withdraw_rematch)
        self.until(lambda: not a.session.rematch_in and not b.session.rematch_out and not b.busy)
        self.click(b.match_view.rematch)
        self.until(lambda: a.session.rematch_in == bob and not b.busy)
        self.click(a.lobby.accept_rematch)
        self.until(lambda: all(w.session.active_match and w.session.match.fleet_spec_ready for w in self.windows))
        self.assertEqual(a.session.match.mode, "REMATCH")
        self.assertEqual(a.session.match.enemy.cell("A1"), ".")
        self.place_fleets()
        self.until(lambda: b.session.match.can_shoot)
        self.click(a.match_view.draw)
        self.until(lambda: b.session.match.draw == "received")
        self.click(b.match_view.accept_draw)
        self.until(lambda: all(w.session.match.result for w in self.windows))
        self.assertEqual(a.session.match.result[:2], ("DRAW", "DRAW_ACCEPTED"))
        self.assertEqual(a.session.match.result[-2:], (1016, 0))

        for window in self.windows:
            self.click(window.match_view.lobby)
        self.until(lambda: all(not w.busy for w in self.windows))
        picked = next(row for row in range(a.lobby.people.rowCount()) if a.lobby.people.item(row, 0).text() == bob)
        a.lobby.people.selectRow(picked)
        self.click(a.lobby.challenge)
        self.until(lambda: alice in b.session.incoming)
        self.click(b.lobby.decline)
        self.until(lambda: not a.session.outgoing and not b.busy)
        self.click(a.lobby.challenge)
        self.until(lambda: alice in b.session.incoming)
        self.click(b.lobby.accept)
        self.until(lambda: all(w.session.active_match for w in self.windows))
        self.assertEqual(a.session.match.mode, "CHALLENGE")
        self.assertEqual(b.session.match.opponent, alice)
        self.click(b.match_view.resign)
        self.until(lambda: b.dialog is not None)
        self.click(b.dialog.button(self.message_box.StandardButton.Yes))
        self.until(lambda: a.session.match.result is not None and b.session.match.result is not None)
        self.assertEqual(a.session.match.result[-2:], (1016, 0))

        for window in self.windows:
            self.click(window.match_view.lobby)
        self.until(lambda: all(not w.busy for w in self.windows))
        self.click(a.lobby.ready_button)
        self.until(lambda: a.session.queued)
        self.click(b.lobby.ready_button)
        self.until(lambda: all(w.session.active_match for w in self.windows))
        b.connection.disconnect()  # Simulate loss of transport, not a voluntary quit.
        self.until(lambda: not b.connected and a.session.match.result is not None)
        self.assertEqual(a.session.match.result[:2], ("WIN", "DISCONNECT"))
        self.click(a.match_view.lobby)
        self.until(lambda: not a.busy)
        self.click(a.lobby.logout)
        self.until(lambda: not a.session.username and a.stack.currentWidget() is a.login_view)
        self.assertTrue(a.connected)

    def test_lobby_challenge_highlight_and_ranked_timer(self):
        a, b = self.windows
        suffix = uuid.uuid4().hex[:9]
        alice, bob = f"lobby_a_{suffix}", f"lobby_b_{suffix}"
        self.sign_in(a, alice)
        self.sign_in(b, bob)
        for window in self.windows:
            window.resize(window.minimumSize())
        self.click(a.lobby.refresh)
        self.until(lambda: not a.busy and any(name == bob for name, _ in a.session.online))

        self.assertFalse(a.lobby.queue_timer.isVisible())
        self.click(a.lobby.ready_button)
        self.until(lambda: a.session.queued and not a.busy)
        self.assertTrue(a.lobby.queue_timer.isVisible())
        self.assertIn("0 đối thủ đang tìm trận", a.lobby.summary.text())
        self.until(lambda: not a.lobby.queue_timer.text().endswith("00:00"))
        self.screenshot(a, "01-lobby-queue-time")
        self.click(a.lobby.ready_button)
        self.until(lambda: not a.session.queued and not a.busy)
        self.assertFalse(a.lobby.queue_timer.isVisible())
        self.click(a.lobby.ready_button)
        self.until(lambda: a.session.queued and not a.busy)
        self.assertTrue(a.lobby.queue_timer.text().endswith("00:00"))

        picked = next(row for row in range(a.lobby.people.rowCount()) if a.lobby.people.item(row, 0).text() == bob)
        a.lobby.people.selectRow(picked)
        self.click(a.lobby.challenge)
        self.until(lambda: a.session.outgoing == bob and alice in b.session.incoming)
        self.assertFalse(a.lobby.queue_timer.isVisible())
        self.assertTrue(b.lobby.invitation_card.property("incoming"))
        self.assertIn("1 đang chờ", b.lobby.invitation_heading.text())
        self.assertEqual(b.lobby.invitations.currentItem().text(), alice)
        self.assertTrue(b.lobby.invitations.currentItem().font().bold())
        self.screenshot(b, "02-lobby-incoming-challenge")
        self.click(a.lobby.withdraw)
        self.until(lambda: not a.session.outgoing and not a.busy and alice not in b.session.incoming)
        self.assertFalse(b.lobby.invitation_card.property("incoming"))
        self.click(a.lobby.challenge)
        self.until(lambda: alice in b.session.incoming)
        self.click(b.lobby.decline)
        self.until(lambda: not a.session.outgoing and not b.busy)
        self.assertFalse(b.lobby.invitation_card.property("incoming"))

        self.click(a.lobby.ready_button)
        self.until(lambda: a.session.queued and not a.busy)
        self.click(b.lobby.ready_button)
        self.until(lambda: all(w.session.active_match for w in self.windows))
        self.assertTrue(all(not w.session.queued and not w.lobby.queue_timer.isVisible() for w in self.windows))

    @unittest.skipUnless(os.environ.get("BATTLESHIP_TEST_HEARTBEAT") == "1", "Optional 45-second heartbeat test")
    def test_heartbeat_disconnects_silent_client_without_closing_socket(self):
        a, b = self.windows
        suffix = uuid.uuid4().hex[:9]
        self.sign_in(a, f"pulse_a_{suffix}")
        self.sign_in(b, f"pulse_b_{suffix}")
        pongs_a, pongs_b = [], []
        for window, pongs in ((a, pongs_a), (b, pongs_b)):
            window.connection.line.connect(
                lambda _generation, line, pongs=pongs: pongs.append(time.monotonic()) if line == "PONG" else None)

        self.click(a.lobby.ready_button)
        self.until(lambda: a.session.queued and not a.busy)
        self.click(b.lobby.ready_button)
        self.until(lambda: pongs_a and pongs_b)
        self.assertTrue(all(w.session.match.phase == "placement" for w in self.windows))
        self.assertTrue(all(not w.busy and "PONG" not in w.notice.text() for w in self.windows))

        send = b.connection.send

        def silence_heartbeat(name, *args):
            if (name, args) != ("PING", ("HEARTBEAT",)):
                send(name, *args)

        with patch.object(b.connection, "send", side_effect=silence_heartbeat):
            self.until(lambda: len(pongs_a) >= 2, timeout=20)
            self.assertTrue(b.connected and not b.session.match.result)
            self.assertEqual(len(pongs_b), 1)
            self.until(lambda: not b.connected and a.session.match.result is not None, timeout=37)

        self.assertGreaterEqual(time.monotonic() - pongs_b[0], 43)
        self.assertGreaterEqual(len(pongs_a), 3)
        self.assertTrue(a.connected)
        self.assertEqual(a.session.match.result[:2], ("WIN", "DISCONNECT"))
        with patch.object(a.connection, "send") as send_after_result:
            a.next_heartbeat_at = 0.0
            a.tick()
            send_after_result.assert_not_called()

    @unittest.skipUnless(os.environ.get("BATTLESHIP_TEST_DEADLINES") == "1", "Optional 150-second real deadline test")
    def test_server_deadlines_preserve_accepted_fleet(self):
        a, b = self.windows
        suffix = uuid.uuid4().hex[:9]
        self.sign_in(a, f"clock_a_{suffix}")
        self.sign_in(b, f"clock_b_{suffix}")
        self.click(a.lobby.ready_button)
        self.until(lambda: a.session.queued)
        self.click(b.lobby.ready_button)
        self.until(lambda: all(w.session.active_match and w.session.match.fleet_spec_ready for w in self.windows))

        for row in "ACEGI":
            self.click(b.match_view.own.cells[f"{row}1"])
        self.click(b.match_view.submit)
        self.until(lambda: b.session.match.fleet_ready)
        self.click(a.match_view.own.cells["J1"])  # Leave this draft unsubmitted.
        self.until(lambda: a.session.match.can_shoot, timeout=126)
        self.assertTrue(a.session.match.automatic)
        self.assertFalse(b.session.match.automatic)
        self.assertEqual(b.session.match.own.cell("I2"), "S")
        self.assertEqual(sum(mark == "S" for row in a.session.match.own.rows for mark in row), 17)
        self.assertTrue(a.match_view.enemy.cells["A1"].isEnabled())
        self.until(lambda: b.session.match.can_shoot, timeout=35)
        self.assertFalse(a.match_view.enemy.cells["A1"].isEnabled())
        self.assertTrue(b.match_view.enemy.cells["A1"].isEnabled())
        self.assertTrue(all(mark == "." for row in a.session.match.enemy.rows for mark in row))


if __name__ == "__main__":
    unittest.main()
