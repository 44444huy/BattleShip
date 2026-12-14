# BattleShip · Checkpoint 2 · Group 08

Bản lưu Checkpoint 2. Khi chuẩn bị demo bản tích hợp, xem [hướng dẫn chạy GUI](README.md) và [giao thức hiện tại](../PROTOCOL.md).

Bản nội dung cho 9 slide. **On slide** là phần đưa lên PowerPoint. **Lời nói mẫu** là phần để tập trình bày bằng tiếng Anh. Có thể diễn đạt lại theo cách của mình miễn giữ đúng thứ tự và ý kỹ thuật. Ghi chú tiếng Việt giúp cả nhóm tập demo và chuẩn bị trả lời câu hỏi.

Bản này bám theo `feature/gui` tại commit `c1ffdb9`. Thời lượng tập thử khoảng **8 phút 20 giây**, gồm gần 2 phút demo. Lịch và thời lượng chính thức của Checkpoint 2 vẫn cần xác nhận trên Teams.

## 1. Slide 1 · BattleShip Online | 0:35

**On slide**

- Group 08 · Network Programming · Checkpoint 2
- Two desktop clients play one turn-based match through a C server
- Today’s focus is how one shot travels between the two clients and the server

**Lời nói mẫu**

> Good morning. We are Group 08, and our project is an online version of BattleShip. Each player places five ships and tries to sink the other player’s fleet. Today we’ll show what has changed since Checkpoint 1, then follow one click on the board. You’ll see the line sent by the client, how the server reads it, and why both screens update from the same shot.

## 2. Slide 2 · Progress Since Checkpoint 1 | 0:45

**On slide**

| Area | Current implementation |
| --- | --- |
| Desktop client | Python/PySide6 screens for login, lobby, placement, play and replay |
| Match flow | Ranked matchmaking, ship placement, server-controlled turns and results |
| Persistence | SQLite stores accounts, ratings, match results and replay events |

**Lời nói mẫu**

> At Checkpoint 1, we showed a C terminal client and proposed JavaFX for the graphical client. The current desktop client is written in Python with PySide6. The C terminal client is still available. We now have a flow from joining a ranked match to seeing its result and opening the replay. Before I demo it, I’ll show how the desktop clients and the server exchange messages.

## 3. Slide 3 · Client–Server Architecture | 0:55

**On slide**

```text
Player A desktop client ── TCP ──┐
                                 ├── C server on Linux/WSL ── SQLite
Player B desktop client ── TCP ──┘
```

- **Client** — PySide6 draws the screens. Python’s `socket` module connects directly to the C server.
- **Server** — `select()` monitors the listening socket and active client sockets. The server owns both boards and decides which moves are valid.
- **Protocol** — BattleShip defines the meaning and format of the lines sent over TCP.

**Lời nói mẫu**

> Each desktop client has its own TCP connection to the C server. PySide6 draws the interface, and Python’s standard socket API sends and receives bytes. On the server, `select()` tells us which sockets are ready to read or write, so the server can serve both players while keeping track of deadlines. The server holds both boards. A client sends the cell the player clicked, and the server checks whether the shot is allowed and decides the result.

**Ghi chú tập nói** — Khi chỉ vào sơ đồ, lần lượt chỉ vào GUI, đường TCP và server. Câu dễ nhớ là *PySide6 draws the board. TCP carries bytes. BattleShip defines what those bytes mean.*

## 4. Slide 4 · Protocol 1 of 4 — Transport & Message Format | 0:45

**On slide**

```text
One command line on the wire

 ┌─────────┬─────────┬────────────┬──────────────┐
 │ SHOOT   │  space  │ A1         │ LF (\n)      │
 │ command │         │ coordinate │ end of line  │
 └─────────┴─────────┴────────────┴──────────────┘
```

- One ASCII text line per message. LF ends the line. CRLF is also accepted.
- Fields are separated by whitespace. Command names are case-sensitive.
- A request can have up to 255 bytes before LF.

**Lời nói mẫu**

> TCP carries a stream of bytes. We need a rule for finding where each BattleShip message ends. Our rule is one message per line, marked by a newline byte called LF. In this example, `SHOOT` is the command and `A1` is its coordinate. When the receiver sees LF, it has the full line and can read those fields. This rule is called framing.

**Ghi chú khi làm slide** — Cho chữ `SHOOT`, `A1` và `LF` đủ lớn để nhìn rõ khi chiếu. `\n` là ký hiệu minh họa cho **một byte xuống dòng**. Nếu cần giải thích tọa độ, `A` là hàng và `1` là cột.

## 5. Slide 5 · Protocol 2 of 4 — Requests, Replies & Events | 0:40

**On slide**

| Direction | Role | Example line |
| --- | --- | --- |
| Client A → Server | Request | `SHOOT A1` |
| Server → Client A | Reply to the shooter | `SHOT_RESULT A1 HIT` |
| Server → Client B | Event sent to the defender | `OPPONENT_SHOT A1 HIT` |
| Server → Requesting client | Error for an invalid action | `ERROR Not your turn` |

**Lời nói mẫu**

> The client that fires gets a reply, `SHOT_RESULT`. The other client gets `OPPONENT_SHOT` even though that player didn’t send a request. We call that a server event. A client can receive events while waiting for a reply, so it looks at the message name to decide how to handle each line. An attempt to shoot out of turn gets an error.

**Ghi chú tập nói** — Bảng đang minh họa một thao tác. Lệnh liệt kê như `LIST_READY` có thể trả nhiều dòng, bắt đầu với `READY_LIST <count>` và kết thúc bằng `READY_LIST_END`.

## 6. Slide 6 · Protocol 3 of 4 — Reading the TCP Stream | 0:55

**On slide**

| Situation | Example bytes returned by `recv()` | Receiver action |
| --- | --- | --- |
| One line split across reads | Read 1 `SHO` → Read 2 `OT A1\n` | Keep `SHO`, then join and process `SHOOT A1` |
| Two lines returned in one read | `PING\nHELLO\n` | Extract both lines in order, handle `PING` then `HELLO` |

- Each connection has its own receive buffer for bytes waiting to form a complete line.
- An overlong line or a line with invalid control bytes is discarded through the next LF.

**Lời nói mẫu**

> `recv()` is the call we use to read bytes from a socket. In the first row, it returns only `SHO`, so we keep those bytes. After the next read, we find a newline and pass the complete `SHOOT A1` line to the game logic. In the second row, one read returns two commands. We find two newlines and handle both commands in order. This is why both the server and the client keep a receive buffer.

**Ghi chú tập nói** — Đây là hai ví dụ về cách dữ liệu *có thể* đến. Khi gửi hai lần, TCP và hệ điều hành vẫn có thể đưa dữ liệu cho bên nhận trong một lần đọc. Bài [kiểm thử TCP](../tests/test_protocol.py#L88) thực tế gửi `PI` rồi `NG\r\nHELLO\n`, và kiểm tra nhận `PONG` rồi `WELCOME`.

## 7. Slide 7 · Protocol 4 of 4 — From Match Setup to a Shot | 1:10

**On slide**

```text
Connect → Log in → Lobby (both players queue with READY)
Lobby ──MATCH_START──▶ Placement ──GAME_READY──▶ Play ──GAME_RESULT──▶ Result
```

*Example when it is A’s turn and B has an unhit ship at A1*

```text
Player A                    C server                     Player B
   │── SHOOT A1 ───────────────▶│                            │
   │                            │ Check turn and coordinate  │
   │                            │ Record the valid shot      │
   │◀── SHOT_RESULT A1 HIT ──────│                            │
   │                            │── OPPONENT_SHOT A1 HIT ───▶│
```

- A valid hit keeps the turn. A miss passes the turn to the other player.
- A shot out of turn returns `ERROR Not your turn` to the sender. It leaves the board unchanged.

**Lời nói mẫu**

> Both players first log in and enter the lobby. Once they are matched, the server sends `MATCH_START` and they place their fleets. When both fleets are ready, the server sends `GAME_READY` and tells each player whose turn it is. In this example, A clicks `A1`. The server checks the current turn and whether the coordinate can be shot, records the valid move, then sends the result to both clients. A updates the opponent board, and B updates their own board. Both screens now show the same hit from different sides of the match.

**Ghi chú khi làm slide** — Hai mũi tên kết quả đi trên hai kết nối riêng. Sơ đồ lược bớt các bản tin đặt tàu và cập nhật lượt để giữ trọng tâm vào một phát bắn. Khi nói *hit keeps the turn*, đang minh họa một phát trúng chưa kết thúc trận. [Đặc tả đặt tàu](../PROTOCOL.md#L78) · [Xử lý phát bắn](../src/server/server_game.c#L188)

## 8. Slide 8 · Live Demo — Two Clients, One Match | 1:50

**On slide**

1. Start a ranked match with two accounts.
2. Submit both fleets and show one hit and one miss.
3. End the match, then open the leaderboard and the match replay.

**Lời nói mẫu theo từng thao tác**

> Both players are logged in. I’ll queue A first, then B. The C server pairs them and sends both windows into fleet placement.
>
> Now I’ll send both fleets. A has the first turn. Watch A’s opponent board and B’s own board when I click `A1`. Both show a hit, and A keeps the turn. I’ll now shoot at `J10`. It misses, and the turn passes to B.
>
> To finish the demo quickly, B resigns. Both clients receive the result. In the lobby we can see the updated ratings, and opening the match replay shows the moves the server recorded.

**Chuẩn bị và thao tác**

- Chạy server bằng cơ sở dữ liệu demo riêng theo [README GUI](README.md#1-chạy-thử). Mở sẵn hai cửa sổ cạnh nhau và đăng nhập hai tài khoản thử khác nhau. Bấm **Kiểm tra PING** trong buổi tập. Nếu GUI Windows không nhận `PONG` khi dùng `127.0.0.1`, kiểm tra lại IPv4 của WSL theo [hướng dẫn kết nối](README.md#2-tìm-địa-chỉ-server-wsl).
- Dùng hai tài khoản mới có cùng Elo `1000` để ghép ngay. Bấm **Tìm trận xếp hạng** trên A, đợi A hiện đang tìm trận, rồi bấm trên B. Giữ sẵn sơ đồ đội tàu mẫu cạnh màn hình để đặt nhanh trong lúc nói.
- Đội tàu mẫu cho cả hai bàn dùng các ô bắt đầu `A1`, `C1`, `E1`, `G1`, `I1` theo thứ tự năm tàu, tất cả theo chiều ngang. Bấm **Gửi đội tàu** ở cả hai cửa sổ. Với cách bố trí này A bắn `A1` chắc chắn trúng và bắn `J10` chắc chắn trượt. Tập trước để gửi đủ tàu trong 120 giây và thực hiện phát bắn trong 30 giây mỗi lượt.
- Trên B bấm **Đầu hàng** và xác nhận. Với hai tài khoản mới cùng điểm, A thắng lên `1016`, B thua còn `984`. Sau đó mở **Xếp hạng & lịch sử** và chọn **Xem lại trận đã chọn**, hoặc mở replay trực tiếp từ màn kết quả bằng **Xem lại trận**.
- Có thể chuẩn bị sẵn ảnh hoặc đoạn quay ngắn của đúng kịch bản phòng khi mất thời gian kết nối. Ưu tiên cảnh hai màn hình sau phát bắn `A1`, rồi cảnh kết quả hoặc replay.

## 9. Slide 9 · Verification & Current Limits | 0:45

**On slide**

- **`make test` passed** — game rules, account storage and match handling.
- **`make integration` passed** — split and combined commands, hidden ships, persistent replay and disconnects.
- **Current rating rule** — only ranked matchmaking changes Elo. Direct challenges and rematches still count in match statistics.

**Lời nói mẫu**

> We verify the game rules separately and also run integration tests that connect to the C server using real TCP sockets. Those tests check that split commands are handled correctly, unhit ships stay hidden from the opponent, and a finished match can still be replayed after a restart. One current design decision is that only ranked matchmaking changes Elo. Direct challenges and rematches still appear in statistics and history.

**Ghi chú tập nói** — Ngày 21/11/2026, `make all test integration` chạy thành công trong Ubuntu WSL trên bản sao tạm của `c1ffdb9`. Đây là kết quả của bộ kiểm thử máy chủ và TCP, còn phần thao tác hai cửa sổ ở slide 8 cần tập riêng trước buổi trình bày. Bảng tiêu chí Topic 4 dùng diễn đạt cập nhật điểm sau mỗi trận. Nếu thầy hỏi, nêu cách tính hiện tại và xác nhận cách chấm cho trận thách đấu và tái đấu. Đồng hồ đặt tàu và lượt bắn hiện dùng thời hạn cố định do server đặt. [Phạm vi kiểm thử](../README.md#L217) · [Ghi chú về Elo](../README.md#L183)

## 10. Câu hỏi có thể gặp

| Câu hỏi | Câu trả lời ngắn để tập | Chỗ mở khi cần minh họa |
| --- | --- | --- |
| Phần nào do nhóm tự thiết kế? | **We designed the text format, commands, arguments, error messages and server events.** Python’s standard socket API gives us access to TCP. Each client connects directly to the C server. | [Mở socket GUI](battleship_gui/connection.py#L47) · [Đặc tả bản tin](../PROTOCOL.md#L1) |
| Vì sao dùng dòng văn bản? | **Our game commands are short, and we can inspect them directly during debugging.** A newline marks the end of each message, and both sides buffer incoming bytes to find it. | [Định dạng và giới hạn bản tin](../PROTOCOL.md#L1) |
| Xử lý nhiều kết nối và dữ liệu nhận thiếu ở đâu? | **The server monitors sockets with `select()`.** Each client has separate input and output buffers. A partial line stays in its input buffer until LF arrives. | [Vòng lặp `select()`](../src/server/server.c#L90) · [`receive_client_data()`](../src/server/server_connection.c#L46) · [`LineBuffer.feed()`](battleship_gui/protocol.py#L17) |
| Bên B biết A vừa bắn bằng cách nào? | **The server sends `OPPONENT_SHOT` to B.** A gets `SHOT_RESULT`. The client routes each line by its message name and updates the corresponding board. | [`shoot_command()`](../src/server/server_game.c#L188) · [Cập nhật bàn cờ GUI](battleship_gui/state.py#L109) |
| Đối thủ có lấy được tọa độ tàu chưa trúng không? | **The live opponent board hides unhit ships.** The server can reveal the geometry of a sunk ship. Complete fleet data is available to participants in a replay after the match. | [Bàn cờ và phát bắn](../PROTOCOL.md#L109) · [Quyền xem replay](../PROTOCOL.md#L198) |
| Ai quyết định hết giờ? | **The C server owns the deadline.** The GUI displays the remaining time it receives. When a turn expires, the server passes the turn without firing a shot. | [Quy tắc đồng hồ](../PROTOCOL.md#L130) · [`process_deadlines()`](../src/server/server_game.c#L436) |
| Elo được cập nhật khi nào? | **We update ratings when a ranked matchmaking game finishes.** Challenges and rematches count in statistics and history with a zero rating change. | [Kết quả và Elo](../PROTOCOL.md#L157) · [Ghi chú đối chiếu tiêu chí Topic 4](../README.md#L183) |

Khi chuyển nội dung lên PowerPoint, có thể để bảng lệnh đầy đủ trong phụ lục và mở [đặc tả giao thức](../PROTOCOL.md) nếu thầy hỏi tới cú pháp chi tiết. Phần nói chính giữ một ví dụ `SHOOT A1` từ byte đầu tiên đến lúc cả hai bàn cờ cập nhật.
