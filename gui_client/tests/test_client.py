import unittest
from unittest.mock import patch

from battleship_gui.boards import FleetDraft
from battleship_gui.protocol import LineBuffer, ProtocolError, credentials, encode_command, parse_line
from battleship_gui.replay import Replay
from battleship_gui.state import Session


class ProtocolTests(unittest.TestCase):
    def test_stream_framing(self):
        reader = LineBuffer()
        self.assertEqual(list(reader.feed(b"CONNEC")), [])
        self.assertEqual(list(reader.feed(b"TED\r\nPONG\nYOUR_")), ["CONNECTED", "PONG"])
        self.assertEqual(list(reader.feed(b"TURN 30000\n")), ["YOUR_TURN 30000"])
        self.assertEqual(list(reader.feed(b"x" * 255 + b"\r")), [])
        self.assertEqual(list(reader.feed(b"\n")), ["x" * 255])
        for bad in (b"x" * 256, b"PONG\x00\n", b"\xff\n"):
            with self.subTest(bad=bad), self.assertRaises(ProtocolError):
                list(LineBuffer().feed(bad))

    def test_commands_and_error_fields(self):
        self.assertEqual(encode_command("SHOOT", "A1"), b"SHOOT A1\n")
        self.assertEqual(parse_line("ERROR Not your turn").args, ("Not", "your", "turn"))
        for arg in ("a b", "a\nQUIT", "mật_khẩu"):
            with self.subTest(arg=arg), self.assertRaises(ProtocolError):
                encode_command("LOGIN", "a", arg)
        with self.assertRaises(ProtocolError):
            credentials("a-b", "secret")


class ModelTests(unittest.TestCase):
    def setUp(self):
        self.session = Session()

    def feed(self, *lines):
        for line in lines:
            self.session.apply(parse_line(line))

    def test_queue_time_starts_on_first_confirmation_and_resets_on_exit(self):
        with patch("battleship_gui.state.monotonic", return_value=100.0):
            self.feed("READY_OK")
        with patch("battleship_gui.state.monotonic", return_value=110.0):
            self.feed("READY_OK")
        self.assertTrue(self.session.queued)
        self.assertEqual(self.session.queued_at, 100.0)

        self.feed("UNREADY_OK")
        self.assertFalse(self.session.queued)
        self.assertIsNone(self.session.queued_at)
        with patch("battleship_gui.state.monotonic", return_value=120.0):
            self.feed("READY_OK")
        self.assertEqual(self.session.queued_at, 120.0)

        for exit_line in ("CHALLENGE_SENT B", "REMATCH_SENT B", "MATCH_START"):
            with self.subTest(exit_line=exit_line):
                self.session = Session()
                self.feed("READY_OK", exit_line)
                self.assertFalse(self.session.queued)
                self.assertIsNone(self.session.queued_at)

    def test_ranked_start_auto_placement_and_suspension(self):
        self.feed("LOGIN_OK A", "READY_OK", "MATCH_FOUND B", "MATCH_START", "FLEET_BEGIN 5 120000")
        match = self.session.match
        self.assertEqual((match.opponent, match.mode), ("B", "MATCHMAKING"))
        self.assertFalse(self.session.queued)
        specs = [5, 4, 3, 3, 2]
        self.feed(*(f"FLEET_SHIP {i} Ship{i} {length}" for i, length in enumerate(specs, 1)))
        self.feed("FLEET_END", "AUTO_FLEET")
        self.feed(*(f"OWN_SHIP {i} {row}1 H {length}"
                    for i, (row, length) in enumerate(zip("ACEGI", specs), 1)))
        self.feed("FLEET_READY", "GAME_READY", "YOUR_TURN 30000")
        self.assertEqual(match.own.cell("I2"), "S")
        self.assertTrue(match.can_shoot)
        self.feed("GAME_PAUSED A 24700", "DRAW_OFFER B", "GAME_RESUMED A")
        self.assertEqual(match.clock.remaining(), 24700)
        self.assertFalse(match.can_shoot)
        self.feed("DRAW_DECLINED A")
        self.assertFalse(match.can_shoot)
        self.feed("YOUR_TURN 24700", "SHOT_RESULT A1 HIT")
        self.assertEqual(match.enemy.cell("A1"), "X")
        self.assertFalse(match.can_shoot)
        self.feed("YOUR_TURN 30000", "TURN_TIMEOUT A", "OPPONENT_TURN 30000", "OPPONENT_SHOT A1 HIT")
        self.assertEqual(match.own.cell("A1"), "X")
        self.assertFalse(match.can_shoot)
        self.feed("GAME_RESULT WIN RESIGN 12 1016 16")
        self.assertEqual(match.result, ("WIN", "RESIGN", 12, 1016, 16))

    def test_pause_and_draw_expiry(self):
        self.feed("LOGIN_OK A", "MATCH_FOUND B", "MATCH_START", "GAME_READY", "YOUR_TURN 30000")
        match = self.session.match
        self.feed("GAME_PAUSED A 24700", "DRAW_OFFER B", "GAME_PAUSE_EXPIRED")
        self.assertFalse(match.paused_by)
        self.assertFalse(match.can_shoot)
        self.feed("DRAW_EXPIRED", "YOUR_TURN 24700")
        self.assertTrue(match.can_shoot)
        self.feed("GAME_RESULT DRAW MATCH_TIMEOUT 12 1000 0")
        self.assertEqual(match.result[:2], ("DRAW", "MATCH_TIMEOUT"))

    def test_withdrawing_offers_keeps_other_invitations(self):
        self.feed("CHALLENGE_FROM Eve", "CHALLENGE_SENT Bob", "WITHDRAW_CHALLENGE_OK Bob")
        self.assertFalse(self.session.outgoing)
        self.assertEqual(self.session.incoming, {"Eve"})
        self.feed("REMATCH_SENT Bob", "WITHDRAW_REMATCH_OK Bob")
        self.assertFalse(self.session.rematch_out)

    def test_invitation_events_and_counted_list(self):
        self.feed("CHALLENGE_LIST 1", "CHALLENGER Bob", "CHALLENGE_LIST_END", "CHALLENGE_FROM Eve")
        self.assertEqual(self.session.incoming, {"Bob", "Eve"})
        self.feed("CHALLENGE_CANCELLED Bob", "CHALLENGE_SENT Eve", "MATCH_START")
        self.assertEqual((self.session.match.opponent, self.session.match.mode), ("Eve", "CHALLENGE"))
        self.assertFalse(self.session.incoming)
        self.feed("LEADERBOARD_BEGIN 1", "RANK 21 Bob 1000", "LEADERBOARD_END 40")
        self.assertEqual(self.session.ranking, [("21", "Bob", "1000")])
        self.assertEqual(self.session.next_rank, 40)

    def test_opponent_snapshot_cannot_reveal_unhit_ships(self):
        self.feed("MATCH_START", "BOARD_BEGIN OPPONENT")
        with self.assertRaises(ProtocolError):
            self.feed("BOARD_ROW A S.........")

    def test_fleet_rejects_invalid_move_without_erasing_existing_ship(self):
        fleet = FleetDraft({i: ("Ship", n) for i, n in enumerate((5, 4, 3, 3, 2), 1)})
        fleet.place(1, "A1", "H")
        fleet.place(2, "B1", "H")
        with self.assertRaises(ValueError):
            fleet.place(2, "A2", "H")
        with self.assertRaises(ValueError):
            fleet.place(3, "I1", "V")
        self.assertEqual(fleet.ships[2].cell, "B1")
        for number, cell in ((3, "C1"), (4, "D1"), (5, "E1")):
            fleet.place(number, cell, "H")
        self.assertEqual(encode_command("PLACE_FLEET", *fleet.command_args()),
                         b"PLACE_FLEET 1 A1 H 2 B1 H 3 C1 H 4 D1 H 5 E1 H\n")

    def test_replay_seeks_across_pages_and_preserves_incomplete_fleets(self):
        replay = Replay(7)
        header = ("7", "alice", "bob", "CHALLENGE", "0", "RESIGN")
        replay.begin(header)
        replay.add(1, 0, ("MATCH_START",))
        replay.add(2, 100, ("SHIP", "1", "3", "A1", "H", "3", "MANUAL"))
        for i in range(3, 101):
            replay.add(i, i + 100, ("TIMEOUT", "0"))
        replay.end(100)
        replay.begin(header)
        replay.add(101, 201, ("SHOT", "0", "A1", "HIT"))
        replay.add(102, 202, ("RESULT", "0", "RESIGN", "0", "0"))
        replay.end(-1)
        self.assertTrue(replay.complete)
        self.assertEqual(replay.at(101).boards[1].cell("A1"), "X")
        self.assertEqual(replay.at(100).boards[1].cell("A1"), "S")
        self.assertEqual(replay.at(100).boards[0].cell("A1"), ".")
        self.assertEqual(replay.at(0).boards[1].cell("A1"), ".")


if __name__ == "__main__":
    unittest.main()
