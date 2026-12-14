# BattleShip · Checkpoint 2 · Group 08 · Version 3

Bản lưu Checkpoint 2. Khi chuẩn bị demo bản tích hợp, xem [hướng dẫn chạy GUI](README.md) và [giao thức hiện tại](../PROTOCOL.md).

Bản nội dung cho **15 slide chính**. **On slide** là nội dung tiếng Anh đưa lên màn chiếu, gồm cả sơ đồ và phần giải thích cần để đọc hiểu từng slide. **Lời nói mẫu** là kịch bản tập nói bằng tiếng Anh. Ghi chú tiếng Việt giúp nhóm chuẩn bị demo và mở đúng chỗ trong code khi cần.

Nội dung bám theo GUI ở `feature/gui` (commit `adb8e08`) và server ở `namnguyen` (commit `01ca0e9`, đã có `messages.h`, mã lỗi đánh số và cấu trúc `src/`). Trước buổi demo cần ghép `namnguyen` vào `feature/gui`, hoặc chạy server build từ `namnguyen` cùng GUI từ `feature/gui`, rồi chạy lại bài kiểm thử hai GUI (xem slide 15). Thời lượng dự kiến **10:00**, gồm **2:30 demo**. Bản này cập nhật [Version 2](CHECKPOINT_2_SLIDES_V2.md) theo server hiện tại trên `namnguyen`. Xem [bản Checkpoint 2 ban đầu](CHECKPOINT_2_SLIDES.md), [kiến trúc toàn hệ thống](../ARCHITECTURE.md) và [đặc tả giao thức](../PROTOCOL.md).

## 1. Slide 1 · BattleShip Online and Our Progress | 0:25

**On slide**

- **Group 08 · Network Programming · Checkpoint 2**
- Two players place five ships each and take turns firing. A C server runs the match.
- Since Checkpoint 1:
  - a Python/PySide6 desktop client connects login, matchmaking, gameplay, results and replay in one flow;
  - the server protocol is defined in one shared header: every request, reply and event name, plus numbered error codes.
- Today’s example follows one shot at `A1` from a mouse click to the other player’s screen and the saved replay.

**Lời nói mẫu**

> Good morning. We are Group 08. BattleShip is a two-player game in which each player places five ships and tries to sink the other fleet. Since Checkpoint 1, we have connected the gameplay and account features to a desktop GUI, and we have collected the whole protocol into one header that the server and the terminal client share, with numbered error codes. We will follow one shot through the system, then play the same sequence live and open its replay.

**Ghi chú tập nói** — Ý thứ hai trả lời nhận xét ở Checkpoint 1 rằng nhóm chưa trình bày protocol design và code chưa cho thấy protocol nằm ở đâu. Slide 9 trình bày chi tiết.

## 2. Slide 2 · Topic 4 Requirements Coverage | 0:35

**On slide**

**7 of 9 feature groups implemented · 2 partly implemented**

| Status | Topic 4 feature groups | Evidence in this version |
| --- | --- | --- |
| Implemented | User management, 1-to-1 gameplay, outcome detection and matchmaking | Accounts and online status, server-validated shots, win/draw/loss, Elo-based pairing |
| Implemented | Game controls, game history and GUI | Pause, resign, draw and rematch. Statistics, selectable history and step-by-step replay. Interactive desktop screens. |
| Partial | Ranking system | Elo and leaderboard work. Only ranked matchmaking games change Elo. |
| Partial | Advanced features | Manual fleet layouts and automatic placement on timeout. Fixed board and timers. AI opponents are pending. |

**Lời nói mẫu**

> We count nine feature groups in the Topic 4 description. Seven are implemented, including the match controls and replay. Two are partial. We calculate Elo for ranked matchmaking games, and direct challenges and rematches still appear in history. For advanced features, players can arrange their fleets, and the server can fill in a missing fleet at timeout. The timer settings are fixed, and AI opponents are still pending.

**Ghi chú tập nói** — Số **7/9** đếm theo chín nhóm mô tả ở `New_template!C5` trong Excel. Cột `D5` dùng để chấm điểm theo từng tiêu chí. Phần này trình bày phạm vi đã làm để thầy có thể đối chiếu khi xem demo. [Các tính năng trong README](../README.md#selected-game-rules)

## 3. Slide 3 · System Architecture | 0:30

**On slide**

```mermaid
flowchart LR
    A["Player A<br/>Python GUI or C terminal"]
    B["Player B<br/>Python GUI or C terminal"]
    S["C server<br/>Linux or WSL"]
    DB[("SQLite file<br/>On the server machine")]
    A <-->|"TCP connection A"| S
    B <-->|"TCP connection B"| S
    S <-->|"Read and write through SQLite library"| DB
```

| Component | Responsibility |
| --- | --- |
| Client | Sends actions and presents the view for one player. Both client types speak the same BattleShip protocol. |
| C server | Serves both connections, owns the live match and decides which actions are valid. |
| SQLite | Stores accounts, match results and ordered events. Clients request saved data through the server. |

**Lời nói mẫu**

> Each player opens the desktop GUI or the C terminal client. Each client has its own direct TCP connection to the same C server. The client sends actions such as placing a fleet or firing at a cell. The server keeps the official match, checks the actions and sends the result to each player. When a player asks for history, the server reads the SQLite file on its machine and sends the result over TCP.

[Kiến trúc toàn hệ thống](../ARCHITECTURE.md#1-toàn-cảnh-hệ-thống)

## 4. Slide 4 · Inside the Two Clients | 0:35

**On slide**

```mermaid
flowchart LR
    UI["PySide6 screens<br/>Mouse and keyboard"]
    MW["MainWindow<br/>Session and the player's view"]
    W["Python network thread<br/>TCP socket and line buffer"]
    T["C terminal client<br/>Typed commands, replies shown by message name"]
    S["C server"]
    UI -->|"User action"| MW
    MW -->|"Queue a command"| W
    W -->|"Qt signal with a complete line"| MW
    MW -->|"Update and redraw"| UI
    W <--> S
    T <--> S
```

- **GUI path:** Click → `MainWindow` → network thread → server. A received line goes back to the UI through a Qt signal. The interface can keep responding while the network thread waits.
- **Terminal path:** Type a command such as `SHOOT A1`. The client watches keyboard and socket input, reads the message name of each reply or event, and prints it in readable form, for example boards as a grid and errors with their code.
- **Client versus server state:** A fleet layout is a local draft. `PLACE_FLEET` submits the five ships, and `FLEET_READY` confirms that the server accepted them.

**Lời nói mẫu**

> In the GUI, a click reaches MainWindow. It sends a command through a separate network thread. That thread reads complete lines and uses a Qt signal to hand them back to the interface. The interface then updates the player’s view. The terminal client gives users a typed entry point to the same commands, and it now reads each server line by its message name. For example, the GUI lets us move a draft fleet locally. The fleet becomes part of the match when the server checks the submitted layout and sends `FLEET_READY`.

[Luồng GUI và luồng mạng](ARCHITECTURE.md#22-luồng-giao-diện-và-luồng-mạng) · [Client dòng lệnh](../src/client/client.c#L176)

## 5. Slide 5 · How the C Server Handles Connections | 0:35

**On slide**

```text
TCP socket → per-client input buffer → complete line → command handler
                                                          │
                            account/lobby · match rules · records query
                                                          │
Client socket ← send when writable ← per-client output buffer
```

- **`select()`** reports which socket can be read or written. One server loop watches the listening socket and the active connections.
- **Input buffer:** A partial line stays with the correct client until LF arrives. The command handler receives complete lines.
- **Output buffer:** The server queues replies and events for their recipients. Any part still waiting to be sent stays in that client’s buffer.
- **Match checks:** The same loop checks matchmaking and deadlines so that a turn can expire while both players are silent.

**Lời nói mẫu**

> The server uses one loop to serve several sockets. `select()` tells the loop which socket can be read or written. Each client has its own temporary storage for incoming bytes and outgoing messages. Once a full line arrives, the server sends it to the right handler, for example gameplay for `SHOOT` or records for `HISTORY`. A reply or event is then queued for the appropriate connection. The loop also checks time limits, so the server can pass the turn while nobody sends a command.

**Ghi chú tập nói** — `select()` báo socket sẵn sàng. `receive_client_data()` tách dòng, `process_message()` phân loại lệnh, `emit()` xếp bản tin gửi và `flush_client()` ghi ra socket. Trên `namnguyen`, các hàm này nằm trong `src/server/`: lệnh sảnh tách sang `server_lobby.c`, vòng đời trận sang `server_match.c`. [Vòng lặp server](../src/server/server.c#L90) · [Gửi nhận trên từng kết nối](../src/server/server_connection.c#L46) · [Phân loại lệnh](../src/server/server_commands.c#L51)

## 6. Slide 6 · Live State and the SQLite Database | 0:30

**On slide**

| Server memory during play | SQLite file on the server machine |
| --- | --- |
| Connected users, invitations and matchmaking queue | `users`: account details and current Elo |
| Both boards, current turn, pause and deadlines | `matches`: players, match mode, status, result and Elo before/after |
| Active game state used to validate each move | `match_events`: match ID, event order, time from match start and event content |

```text
users.id ← matches.player0 / player1
matches.id ← match_events.match_id
One match → many ordered events, e.g. SHOT 0 A1 HIT
```

- The server uses memory to run the live match and SQLite to retain a record of it.
- On restart, leftover active matches are marked aborted. Finished matches stay available to their participants in history and replay.

**Lời nói mẫu**

> The live game needs the two boards, the current turn and deadlines. The server keeps that state in memory, together with the connections and the matchmaking queue. SQLite has three tables. A match links to the two user records. Each saved event links to a match and has a sequence number, so the server can return the events in order. On restart, the server marks unfinished active records as aborted. Completed matches remain available in history and replay.

**Ghi chú tập nói** — Khi Huy nói `select()` cần lưu nhiều trạng thái hơn, có thể chỉ vào các cột này. Vòng lặp theo dõi từng kết nối và vùng đệm trong RAM. SQLite phục vụ lưu dữ liệu trận và truy vấn lại về sau. [Trạng thái và ba bảng](../ARCHITECTURE.md#41-dữ-liệu-nằm-ở-đâu) · [Tạo bảng SQLite](../src/storage/storage.c#L18)

## 7. Slide 7 · Protocol 1 of 5 — Transport & Message Format | 0:25

**On slide**

```text
  SHOOT          space        A1           LF
  command                     coordinate   end of this line
```

- **TCP** carries an ordered stream of bytes. **BattleShip** defines what a line means.
- Each message is one ASCII text line. A newline byte, LF (`\n`), ends the line. CRLF is also accepted.
- A request can contain up to 255 bytes before LF. Fields are separated by whitespace.

**Lời nói mẫu**

> TCP gives us an ordered stream of bytes. We define a rule for telling where each BattleShip message ends. We use one text line per message, with a newline byte as the boundary. In this line, `SHOOT` names the action and `A1` names the cell. That boundary rule is called framing.

[Định dạng bản tin](../PROTOCOL.md#L1)

## 8. Slide 8 · Protocol 2 of 5 — Requests, Replies & Events | 0:30

**On slide**

| Direction | What the line does | Example |
| --- | --- | --- |
| A → Server | Request: fire at a cell | `SHOOT A1` |
| Server → A | Reply: return the result to the shooter | `SHOT_RESULT A1 HIT` |
| Server → B | Event: tell the defender about the same shot | `OPPONENT_SHOT A1 HIT` |
| Server → Requesting client | Error: reject an action, with a numeric code | `ERROR 405 Not your turn` |

The receiver dispatches each line by its message name. A server event can arrive while a client is waiting for a reply.

**Lời nói mẫu**

> When A fires, A gets a reply and B gets an event. B receives that event even though B did not ask for anything. The client reads the first word of each line to decide what to do. For example, `SHOT_RESULT` updates the shooter’s opponent board, and `OPPONENT_SHOT` updates the defender’s own board. If an action is not allowed, the sender gets an error line with a code, here 405 for “not your turn”, and nothing changes on the server.

**Ghi chú tập nói** — Định dạng lỗi `ERROR <code> <text>` theo `namnguyen` tại `01ca0e9`. [Đặc tả phản hồi và lỗi](../PROTOCOL.md#L9) · [Thông báo phát bắn](../PROTOCOL.md#boards-and-shots)

## 9. Slide 9 · Protocol 3 of 5 — Message Types & Error Codes | 0:40

**On slide**

**31 client requests · one header, `messages.h`, shared by the server and the terminal client**

| Group | Client requests | Server replies and events (examples) |
| --- | --- | --- |
| Connection & account | `HELLO` `PING` `REGISTER` `LOGIN` `LOGOUT` `QUIT` | `CONNECTED` `WELCOME` `PONG` `REGISTER_OK` `LOGIN_OK` `BYE` |
| Lobby & invitations | `READY` `UNREADY` `LIST_ONLINE` `LIST_READY` `LIST_CHALLENGES` `CHALLENGE` `ACCEPT_CHALLENGE` `DECLINE_CHALLENGE` `REMATCH` `ACCEPT_REMATCH` `DECLINE_REMATCH` | `READY_OK` `MATCH_FOUND` `CHALLENGE_FROM` `CHALLENGE_CANCELLED` `REMATCH_REQUEST` |
| Match | `PLACE_FLEET` `SHOOT` `SHOW_BOARD` `SHOW_OPPONENT` `PAUSE` `RESUME` `DRAW` `ACCEPT_DRAW` `DECLINE_DRAW` `RESIGN` | `MATCH_START` `FLEET_READY` `GAME_READY` `YOUR_TURN` `SHOT_RESULT` `OPPONENT_SHOT` `GAME_PAUSED` `DRAW_OFFER` `GAME_RESULT` |
| Records | `STATS` `LEADERBOARD` `HISTORY` `REPLAY` | `STATS` `LEADERBOARD_BEGIN … END` `HISTORY_BEGIN … END` `REPLAY_EVENT` |

**Errors: `ERROR <code> <text>` · 32 codes grouped by cause**

| 1xx | 2xx | 3xx | 4xx | 5xx | 6xx |
| --- | --- | --- | --- | --- | --- |
| Malformed line | Account & session | Lobby & invitations | Match state | Records | Server resources |
| `102` oversized | `203` bad login | `301` player unavailable | `405` not your turn | `500` replay unavailable | `601` no free match |

**Lời nói mẫu**

> This is the full vocabulary of our protocol. Requests fall into four groups: connection and account, lobby, match, and records. The server answers with replies to the sender and events to other players. All these names, and all error codes, are defined once in a shared header, so the server and the terminal client cannot disagree on spelling. An error line starts with a number. The first digit tells the client what kind of problem it is, and the text is for the player.

**Ghi chú tập nói** — Slide này trả lời trực tiếp nhận xét ở Checkpoint 1. Nếu thầy hỏi một mã cụ thể, bảng đủ 32 mã nằm ở cuối `PROTOCOL.md`. Client chỉ cần đọc chữ số đầu để biết nhóm lỗi. [Mã lỗi](../PROTOCOL.md#error-codes)

## 10. Slide 10 · Protocol 4 of 5 — Reading the TCP Stream | 0:35

**On slide**

| Bytes returned by the socket read | What the receiver does |
| --- | --- |
| Read 1: `SHO` · Read 2: `OT A1\n` | Keep `SHO` in the buffer. Append the second part, find LF and process one `SHOOT A1`. |
| One read: `PING\nHELLO\n` | Find two LFs and dispatch `PING` and `HELLO` in order. |

- The server keeps an input buffer per connection. The GUI uses a line buffer on its network thread.
- A malformed or overlong request line is discarded through the next LF, so a later valid line can still be read. The sender gets `ERROR 102`.

**Lời nói mẫu**

> A read call can give us only part of a line or several lines together. If the first read gives us `SHO`, we hold it until the rest and a newline arrive. If one read gives us both `PING` and `HELLO`, we take both complete lines in order. In our integration test we send a split `PING` and a following `HELLO`, then assert that the server returns `PONG` followed by `WELCOME`.

**Ghi chú tập nói** — Bảng mô tả hai cách byte **có thể** được trả về. Hai lần `send` cũng có thể được phía nhận đọc trong cùng một lần `recv`. [Bài kiểm thử TCP](../tests/test_protocol.py#L88) · [Bộ tách dòng GUI](battleship_gui/protocol.py#L17)

## 11. Slide 11 · Protocol 5 of 5 — Match Lifecycle | 0:30

**On slide**

```text
CONNECT → LOGIN → LOBBY → PLACEMENT → PLAY → RESULT
```

| Stage | Client action | Server state or response |
| --- | --- | --- |
| Connect and enter lobby | Open TCP and send `LOGIN` | `CONNECTED`, then `LOGIN_OK` after valid credentials |
| Start a ranked match | Both send `READY` | Pairs eligible players by Elo and sends `MATCH_FOUND` and `MATCH_START` |
| Place fleets | Each sends one `PLACE_FLEET` for all five ships | Checks each layout, confirms `FLEET_READY`, sends `GAME_READY` when both fleets are in place |
| Play and finish | Fire, use match controls or resign | Owns turn and deadlines. Sends `GAME_RESULT` with each player’s outcome and Elo. |

**Lời nói mẫu**

> After login, both players are in the lobby. In our demo they enter ranked matchmaking with `READY`, then the server pairs them and opens fleet placement. Each player submits five ships in one command. When both fleets are ready, the server starts play and announces whose turn it is. The server handles elapsed time, valid shots and the final result.

**Ghi chú tập nói** — Đây là đường đi của trận xếp hạng. Mời đấu và tái đấu cũng đi vào giai đoạn đặt tàu sau khi hai người đồng ý. [Bắt đầu trận và đặt tàu](../PROTOCOL.md#match-start-and-full-fleet-placement)

## 12. Slide 12 · How the Two Clients Stay in Sync | 0:40

**On slide**

```mermaid
sequenceDiagram
    participant A as Client A
    participant S as C server
    participant DB as SQLite
    participant B as Client B

    A->>S: SHOOT A1
    Note over S: Check turn and cell, then test the shot
    S->>DB: Save SHOT 0 A1 HIT
    DB-->>S: Commit succeeds
    Note over S: Update the live match state
    S-->>A: SHOT_RESULT A1 HIT
    S-->>B: OPPONENT_SHOT A1 HIT
```

- A marks `A1` on the **opponent board**. B marks it on the **own board**.
- Both updates use the same server result. Each client redraws when it handles its own message.
- A valid hit keeps the turn if play continues. A miss passes the turn.

**Lời nói mẫu**

> Here A is player zero and B has a ship on A1. The server checks the turn and the cell, tests the shot and saves the shot event. After the database commit succeeds it applies the result to the live match and queues two messages. A sees the hit on the opponent board. B sees the same hit on their own board. Each client draws when its message arrives, so the screens can update at slightly different times and still show the same outcome.

**Ghi chú tập nói** — Sơ đồ lược bớt các bản tin về đồng hồ và lượt tiếp theo. Đây là câu trả lời đầy đủ cho câu hỏi về đồng bộ. Luồng mạng của mỗi GUI chuyển bản tin về cửa sổ qua tín hiệu Qt, rồi cửa sổ cập nhật bàn tương ứng. [Luồng phát bắn và SQLite](../ARCHITECTURE.md#42-theo-một-phát-bắn-từ-client-tới-sqlite) · [`shoot_command()`](../src/server/server_game.c#L188)

## 13. Slide 13 · From the Final Result to Replay | 0:35

**On slide**

1. **Finish:** SQLite commits the match result, the final event and both Elo values together. The server sends `GAME_RESULT`. Elo changes for ranked matchmaking games.
2. **Find:** `HISTORY 0` returns a page of finished matches for the signed-in player. Each row includes a match ID.
3. **Replay:** The GUI sends `REPLAY <match_id>`. The server checks participation and returns events in sequence. The GUI applies them to rebuild the boards step by step.

```text
REPLAY_EVENT 12 3800 SHOT 0 A1 HIT
             │  │    └─ player 0 hit A1
             │  └─ 3,800 milliseconds from match start
             └─ event number 12
```

**Lời nói mẫu**

> When the match ends, one database transaction groups the result, the final event and both Elo values. The history screen gets a match ID for each saved game. Selecting a row lets the GUI ask for that game’s event log. The server checks that the signed-in user was in the finished match. The GUI uses the ordered events, including this shot at A1, to rebuild the boards at the step we choose.

**Ghi chú tập nói** — Dòng replay là ví dụ minh họa. Số thứ tự và thời gian trên demo phụ thuộc vào trận thực tế. Trận dài có thể trả nhiều trang sự kiện theo con trỏ trong `REPLAY_END`. [Kết quả, Elo và replay](../ARCHITECTURE.md#43-từ-kết-quả-trận-đến-bản-xem-lại) · [Đặc tả replay](../PROTOCOL.md#participant-only-replay)

## 14. Slide 14 · Live Demo — Two Clients, One Match | 2:30

**On slide**

**Ranked match → submit fleets → A1 hit / J10 miss → results and Elo → replay**

| Watch for | What you should see |
| --- | --- |
| A fires at `A1` | A’s opponent board and B’s own board show the hit. A keeps the turn. |
| A fires at `J10` | Both views show the miss and the turn passes to B. |
| B resigns | Both clients receive the result. With equal starting Elo of 1000, A shows 1016 and B shows 984. |
| A opens the same match in history | The replay header shows the same match ID. The final step includes both shots. |

**Lời nói mẫu theo thao tác**

> Both players are already signed in. I queue A first, then B. The server pairs them, and we submit the two fleets.
>
> On A, I fire at A1. Watch A’s opponent board and B’s own board. They show the same hit. A keeps the turn, so I fire at J10. It misses, and B now has the turn.
>
> B resigns so we can see the saved result without playing through the entire board. A wins, and both clients show the updated Elo. Now I’ll open A’s history, select this match ID and move to the final replay step. The replay shows the A1 hit and the J10 miss we just made.

### 14.1. Chuẩn bị trước khi chiếu

- Chạy **server build từ `namnguyen`** (hoặc từ `feature/gui` sau khi đã ghép `namnguyen`) với **một tệp database demo riêng cho buổi trình bày**. Chuẩn bị hai tài khoản chưa chơi xếp hạng và xác nhận mỗi người có Elo `1000`. Sau một lượt tập, dùng cặp tài khoản mới hoặc tệp demo khác để điểm bắt đầu vẫn đúng.
- Trước khi đăng nhập, bấm **Kiểm tra PING** ở cả hai client và kiểm tra có `PONG`. Nếu chạy GUI Windows với server WSL, lấy lại địa chỉ IPv4 đang dùng theo README GUI. Mở sẵn hai cửa sổ A và B ở sảnh, kiểm tra cả hai bàn đọc được trên màn chiếu.
- Cả hai đặt năm tàu theo thứ tự đang hiển thị, **chiều ngang**, bắt đầu từ `A1`, `C1`, `E1`, `G1`, `I1`. Với đội tàu B như vậy, `A1` trúng và `J10` trượt. Để sơ đồ này cạnh người thao tác.
- Chốt ai nói và ai thao tác từng cửa sổ. Tập một lượt đủ từ ghép trận đến replay, bấm giờ và lưu sẵn clip hoặc ảnh của hai bàn ngay sau phát bắn `A1` cùng ảnh màn kết quả hoặc replay của chính bản demo.

[Cách chạy GUI](README.md#1-chạy-thử) · [Tìm địa chỉ server WSL](README.md#2-tìm-địa-chỉ-server-wsl)

### 14.2. Thứ tự thao tác trên sân khấu

| Thời gian demo | Thao tác | Dấu hiệu để chuyển bước |
| --- | --- | --- |
| 0:00–0:20 | A bấm **Tìm trận xếp hạng**. Đợi A hiện đang tìm trận rồi mới bấm trên B. | Hai cửa sổ cùng vào đặt tàu. |
| 0:20–1:05 | Đặt năm tàu mỗi bên theo mẫu, bấm **Gửi đội tàu** ở cả hai cửa sổ. | Trận bắt đầu. A có lượt đầu vì A vào hàng đợi trước. |
| 1:05–1:30 | A bắn `A1`, chỉ hai vị trí cập nhật. A bắn `J10`. | `A1` trúng, `J10` trượt và B nhận lượt. |
| 1:30–1:50 | Trên B bấm **Đầu hàng** → **Đồng ý**. Đọc kết quả và ghi nhớ mã trận. | A thắng, B thua, Elo hiện trên màn kết quả. |
| 1:50–2:30 | Trên A bấm **Về sảnh** → **Xếp hạng & lịch sử** → **Lịch sử của bạn**. Bấm vào dòng có mã trận vừa thấy, bấm **Xem lại trận đã chọn** → **Đến cuối**. | Mã trận trên replay khớp. Chỉ lại `A1` và `J10` trên bàn của B. |

**Khi cần rút thao tác** — Mở **Xem lại trận** ngay từ màn kết quả. Nếu GUI chưa mở được kết nối lúc trình chiếu, chuyển sang clip hoặc ảnh đã chuẩn bị và tiếp tục phần giải thích A1, kết quả và replay. [Nút replay trong lịch sử](battleship_gui/views/records.py#L44) · [Nút xem lại ở màn kết quả](battleship_gui/views/match.py#L90)

## 15. Slide 15 · Verification & Current Limits | 0:25

**On slide**

| Check | Evidence |
| --- | --- |
| Game, account and server tests | `make test` passed on the current server, with numbered error codes and the new source layout. |
| TCP integration | `make integration` passed on the same server, including stream parsing, hidden boards, saved replay and disconnects. |
| Two GUI clients with the C server | Ranked match, result and history replay tested. Challenge accept/decline and rematch also tested. |

**Current limits:** Elo changes in ranked matchmaking games. The board and deadlines are fixed, and AI opponents are pending.

**Lời nói mẫu**

> We ran the rules and server tests, a TCP integration suite, and a two-client GUI test against the C server. That gives us separate checks for the game rules, the messages and the player flow. We still have fixed timer settings and a ranked-only Elo policy.

**Ghi chú tập nói** — `make test` và `make integration` đã chạy thành công trên `namnguyen` tại `01ca0e9` (WSL Ubuntu). Bài kiểm thử hai GUI mới chạy trên `adb8e08` với server cũ: **trước buổi báo cáo phải chạy lại với server mới**, nếu chưa kịp thì bỏ dòng thứ ba khỏi slide. GUI không kiểm tra số trường của `ERROR`, nên về lý thuyết không cần sửa, chỉ hiện thêm mã số trong thông báo lỗi. Bài GUI chờ hết thời hạn theo đồng hồ thật được bỏ qua ở lượt chạy mặc định. [Cách chạy kiểm thử](../README.md#verification) · [Bài kiểm thử hai GUI](tests/test_gui_integration.py#L91)

## 16. Câu hỏi có thể gặp

| Câu hỏi | Câu trả lời tiếng Anh để tập | Mở khi cần minh họa |
| --- | --- | --- |
| How do the two clients stay synchronized? | **The server owns the live match.** It validates and records a shot, then sends `SHOT_RESULT` to the shooter and `OPPONENT_SHOT` to the defender. Each GUI handles its message and redraws the corresponding board. Both views use the same server result. | [Luồng A1](../ARCHITECTURE.md#42-theo-một-phát-bắn-từ-client-tới-sqlite) |
| What does `select()` do in this design? | It tells the server which sockets are ready to read or write. The server loop also checks deadlines and matchmaking. The game handler decides what a shot does. | [Vòng lặp server](../src/server/server.c#L90) |
| What happens if two messages arrive together? | The receiver keeps a buffer, finds each LF and handles the complete lines in order. A partial line stays in the buffer until the next read supplies the rest. | [Xử lý dữ liệu đến](../src/server/server_connection.c#L46) |
| Which part of the network protocol did the group design? | We defined BattleShip’s line format, commands, fields, replies, events and numbered error codes. The GUI uses Python’s standard socket API to send and receive bytes over TCP. PySide6 handles the desktop interface. | [Đặc tả BattleShip](../PROTOCOL.md) |
| Where is the protocol in the code? | In `messages.h`: every request, reply and event name and every error code with its default text. The server and the terminal client include the same header. The GUI keeps a matching table in `protocol.py`. | `src/protocol/messages.h` trên `namnguyen` |
| Why numbered error codes? | The client can branch on the code instead of comparing text. The first digit gives the group, for example 4xx for match-state problems. The text stays for the player. | [Mã lỗi](../PROTOCOL.md#error-codes) |
| Why do you need SQLite if the server already has the board? | The board in memory lets the server run the current match. SQLite keeps accounts, results and event history for later queries. A finished match can be replayed after a server restart. | [RAM và SQLite](../ARCHITECTURE.md#41-dữ-liệu-nằm-ở-đâu) |
| Can a player see the opponent’s ships? | During play the opponent view shows shot information and revealed details of sunk ships. After the match, its participants can reconstruct submitted fleets in replay. | [Bàn đối phương](../PROTOCOL.md#boards-and-shots) · [Replay](../PROTOCOL.md#participant-only-replay) |
| What happens when turn time runs out? | The deadline is kept by the server. When the turn expires, the server passes the turn and announces the new one. | [Hết giờ](../src/server/server_game.c#L436) |
| Do all matches change Elo? | Ranked matchmaking changes Elo. Direct challenges and rematches still count in statistics and history, with zero Elo change. | [Cách tính và lưu Elo](../src/storage/storage.c#L135) |

## 17. Nhịp trình bày

Tổng **10:00**, đúng giới hạn thời gian của buổi checkpoint trước. Nếu bị dồn thời gian, rút ở slide 3–6 (chỉ vào sơ đồ và nói một ý chính), giữ nguyên slide 9 và phần demo.

| Slide | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | Tổng |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Thời lượng | 0:25 | 0:35 | 0:30 | 0:35 | 0:35 | 0:30 | 0:25 | 0:30 | 0:40 | 0:35 | 0:30 | 0:40 | 0:35 | 2:30 | 0:25 | **10:00** |
