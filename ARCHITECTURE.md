# Kiến trúc hệ thống BattleShip

BattleShip là trò chơi hai người qua mạng. Mỗi người dùng một client để đặt tàu, bắn và xem kết quả. Server điều hành trận đấu và lưu diễn biến để hai người có thể xem lại sau khi trận kết thúc. Tài liệu này mô tả hệ thống trên nhánh `integration/final-demo`.

## 1. Toàn cảnh hệ thống

```mermaid
flowchart TB
    A["Người chơi A<br/>GUI Python hoặc client dòng lệnh C"]
    B["Người chơi B<br/>GUI Python hoặc client dòng lệnh C"]
    S["Server BattleShip<br/>C trên Linux hoặc WSL"]
    DB[("Tệp SQLite<br/>Tài khoản, trận đấu, sự kiện")]

    A <-->|"Kết nối TCP của A"| S
    B <-->|"Kết nối TCP của B"| S
    S <-->|"Đọc và ghi qua thư viện SQLite"| DB
```

| Thành phần | Vai trò |
| --- | --- |
| **Client** | Nhận thao tác của người chơi, gửi yêu cầu và trình bày dữ liệu server trả về. Cả hai loại client dùng cùng giao thức. |
| **Server C** | Quản lý tài khoản đang online, ghép trận, giữ trạng thái chính thức của hai bàn cờ và kiểm tra mỗi hành động. Server cũng là tiến trình mở tệp SQLite của ứng dụng. |
| **SQLite** | Lưu dữ liệu trên máy chạy server. Khi client muốn xem lịch sử hoặc replay, nó gửi yêu cầu cho server. Server đọc dữ liệu trong tệp rồi trả bản tin qua TCP. |

**TCP** chuyển một luồng byte có thứ tự giữa hai đầu kết nối. **Giao thức BattleShip** quy định cách hiểu các byte đó. Ví dụ, `SHOOT A1` là yêu cầu bắn ô A1 và `SHOT_RESULT A1 HIT` là kết quả trúng tàu. Mỗi bản tin là một dòng văn bản kết thúc bằng `\n`. Một lần đọc TCP có thể nhận `SHO` và lần sau mới nhận `OT A1\n`, hoặc nhận nhiều dòng trong cùng một lần đọc. Mỗi phía dựa vào dấu xuống dòng để lấy bản tin hoàn chỉnh. [Đặc tả giao thức](PROTOCOL.md)

Lệnh `make` tạo `server` và `client` cho chế độ qua mạng. Chương trình `battleship` trong cùng bản build dùng `main.c` để chơi hai người trên một máy. [Hướng dẫn build và chạy](README.md#build)

## 2. Hai loại client

### 2.1. Client đồ họa Python và PySide6

PySide6 dựng cửa sổ, sảnh, bàn cờ và các nút thao tác. `MainWindow` chuyển thao tác thành lệnh, chẳng hạn `SHOOT A1`. `Connection` dùng mô-đun `socket` của Python để gửi lệnh trên một luồng mạng riêng. Khi nhận được một dòng hoàn chỉnh, luồng mạng báo cho cửa sổ bằng tín hiệu Qt. Cửa sổ đọc bản tin, cập nhật dữ liệu phiên hoặc trận rồi vẽ lại màn hình. [Kiến trúc GUI](gui_client/ARCHITECTURE.md#2-bên-trong-một-client-gui)

Client giữ dữ liệu phục vụ màn hình, chẳng hạn bàn của mình, các ô đã bắn trên bàn đối phương và đội tàu đang bố trí. Đội tàu đó là bản nháp cho đến khi server chấp nhận `PLACE_FLEET` và gửi `FLEET_READY`. Trong trận, GUI cập nhật các dấu trúng và trượt từ bản tin của server. [Codebase guide của GUI](gui_client/CODEBASE_GUIDE.md)

### 2.2. Client dòng lệnh C

Chương trình `client` mở socket TCP tới địa chỉ và cổng của server. Người chơi gõ lệnh như `LOGIN`, `READY` hoặc `SHOOT A1`. `client.c` theo dõi cả bàn phím và socket bằng `select()`, nên có thể in lời mời hoặc thông báo lượt do server gửi ngay khi người chơi đang ở dấu nhắc lệnh. `protocol.c` đóng dòng khi gửi và đọc đến dấu xuống dòng khi nhận. [Client dòng lệnh](src/client/client.c#L176) · [Hàm gửi và đọc dòng](src/client/protocol.c#L35)

## 3. Bên trong server C

```mermaid
flowchart TB
    NET["Socket của các client"]
    LOOP["Vòng lặp select()<br/>server.c"]
    IO["Nhận dòng và gửi dữ liệu chờ<br/>server_connection.c"]
    CMD["Phân loại yêu cầu<br/>server_commands.c"]
    LOBBY["Tài khoản, sảnh và ghép trận<br/>account.c, server_state.c"]
    GAME["Trạng thái trận và luật chơi<br/>server_game.c, game.c"]
    QUERY["Thống kê, xếp hạng, lịch sử, replay<br/>server_queries.c"]
    DB[("SQLite")]

    NET <--> LOOP
    LOOP <--> IO
    IO --> CMD
    CMD --> LOBBY
    CMD --> GAME
    CMD --> QUERY
    LOBBY -->|"Khi ghép được cặp"| GAME
    LOBBY <-->|"Tài khoản"| DB
    GAME -->|"Lưu diễn biến và kết quả"| DB
    QUERY <-->|"Đọc hồ sơ và trận"| DB
```

### 3.1. Một vòng lặp theo dõi nhiều kết nối

Socket lắng nghe nhận kết nối mới. Mỗi client đã kết nối có socket và vùng đệm riêng. **Vùng đệm** là nơi giữ tạm phần dữ liệu chưa xử lý hết. `select()` báo socket nào có thể đọc hoặc ghi. `receive_client_data()` ghép byte đến dấu xuống dòng rồi gọi `process_message()` với một lệnh hoàn chỉnh. Ở chiều ngược lại, `emit()` xếp phản hồi vào vùng đệm gửi của người nhận. `flush_client()` ghi dữ liệu ra socket và giữ lại phần chưa gửi được cho lần ghi sau. [Vòng lặp server](src/server/server.c#L90) · [Gửi nhận trên từng kết nối](src/server/server_connection.c#L46) · [Xếp bản tin đầu ra](src/server/server_state.c#L52)

Vòng lặp kiểm tra hàng đợi ghép trận và các thời hạn đặt tàu, lượt bắn, tạm dừng, đề nghị hòa và toàn trận. Vì vậy, server có thể chuyển lượt khi hết giờ ngay cả lúc cả hai người chơi đều không gửi lệnh. [Xử lý thời hạn](src/server/server_game.c#L436) · [Ghép trận theo Elo](src/server/server_state.c#L195)

### 3.2. Từ đăng nhập đến kết thúc trận

1. **Vào sảnh.** `process_message()` xử lý đăng ký, đăng nhập và các lệnh sảnh. Người chơi có thể tìm trận theo Elo hoặc gửi lời mời trực tiếp.
2. **Bắt đầu trận.** `start_match()` tạo mã trận, tạo trạng thái trận trên server và gửi `MATCH_START` cùng thông tin đội tàu. Hai người gửi `PLACE_FLEET`. Khi cả hai đội tàu sẵn sàng, server gửi `GAME_READY` và thông báo lượt.
3. **Chơi theo lượt.** `server_game.c` kiểm tra người gửi, lượt và trạng thái trận. `game.c` xử lý luật đặt tàu và phát bắn. Server chỉ gửi cho đối phương dữ liệu phù hợp với góc nhìn của họ, chẳng hạn ô đã bắn và thông tin tàu đã chìm.
4. **Chốt trận.** Khi đã có kết quả, `finish_match()` gọi `storage_finish()` để lưu kết quả và điểm, rồi thông báo `GAME_RESULT` riêng cho mỗi người chơi. Trận hoàn tất xuất hiện trong lịch sử của họ.

[Phân loại lệnh](src/server/server_commands.c#L51) · [Khởi tạo trận](src/server/server_match.c#L92) · [Luật xử lý lượt](src/game/game.c#L331) · [Chốt kết quả](src/server/server_match.c#L59)

## 4. SQLite, lịch sử và replay

### 4.1. Dữ liệu nằm ở đâu?

**Trong bộ nhớ server** có kết nối đang mở, trạng thái online, lời mời, hàng đợi ghép trận, hai bàn cờ và đồng hồ của trận đang diễn ra. **Trong tệp SQLite** có tài khoản, thông tin trận và nhật ký sự kiện. Khi server khởi động lại, các bản ghi trận còn `ACTIVE` được đánh dấu `ABORTED`. Lịch sử và replay truy vấn các trận `FINISHED`. [Cấu trúc trạng thái server](src/server/server.h) · [Mở SQLite và xử lý trận dang dở](src/storage/storage.c#L18) · [Truy vấn trận đã hoàn tất](src/server/server_queries.c#L80)

| Bảng | Dữ liệu chính |
| --- | --- |
| `users` | Mã người dùng, tên đăng nhập, dữ liệu băm mật khẩu và Elo hiện tại. |
| `matches` | Mã trận, hai mã người chơi, chế độ, trạng thái, thời gian, kết quả và Elo trước/sau. Hai cột `player0` và `player1` trỏ đến `users.id`. |
| `match_events` | Các sự kiện như đặt tàu, bắn và kết quả. `match_id` trỏ đến `matches.id`, `seq` là số thứ tự trong trận, `elapsed_ms` là số mili giây kể từ lúc bắt đầu, `payload` là nội dung sự kiện. |

Server tạo `battleship.db` trong thư mục đang chạy nếu dùng đường dẫn mặc định. Có thể chỉ định tệp khác bằng đối số thứ hai, chẳng hạn `./server 8080 /tmp/battleship-demo.db`. SQLite chạy trong tiến trình server thông qua thư viện. [Chọn tệp database khi khởi động](src/server/server.c#L21)

### 4.2. Theo một phát bắn từ client tới SQLite

Giả sử A là người chơi số `0`, đang đến lượt A và ô A1 có tàu của B. Sơ đồ tập trung vào phát bắn, lược bớt bản tin về lượt và đồng hồ.

```mermaid
sequenceDiagram
    participant A as Client A
    participant S as Server C
    participant DB as SQLite
    participant B as Client B

    A->>S: SHOOT A1
    Note over S: Kiểm tra lượt và thử nước đi trên bản sao trạng thái trận
    S->>DB: Ghi sự kiện SHOT 0 A1 HIT
    DB-->>S: Ghi thành công
    Note over S: Cập nhật trạng thái trận chính thức
    S-->>A: SHOT_RESULT A1 HIT
    S-->>B: OPPONENT_SHOT A1 HIT
```

`shoot_command()` chỉ áp dụng nước đi vào trạng thái chính thức và xếp hai bản tin kết quả sau khi ghi SQLite thành công. A đánh dấu A1 trên bàn **đối phương**, còn B đánh dấu A1 trên bàn **của mình**. Nếu ghi sự kiện thất bại, server hủy lần ghi và chuyển sang luồng hủy trận. [Xử lý `SHOOT`](src/server/server_game.c#L188) · [Cách GUI cập nhật bàn cờ](gui_client/ARCHITECTURE.md#3-một-phát-bắn-đi-qua-hệ-thống-thế-nào)

### 4.3. Từ kết quả trận đến bản xem lại

- **Kết quả và Elo.** `storage_finish()` lưu trạng thái `FINISHED`, kết quả, bản ghi sự kiện cuối và Elo hai người trong cùng một giao dịch SQLite. Một **giao dịch** gom các lần ghi để chúng cùng được xác nhận hoặc cùng bị hủy khi có lỗi. Trên nhánh này, trận ghép xếp hạng mới thay đổi Elo. Trận thách đấu và tái đấu vẫn vào lịch sử, với chênh lệch Elo bằng `0`. [Lưu kết quả và Elo](src/storage/storage.c#L135)
- **Thống kê và lịch sử.** `STATS` trả Elo và số trận thắng, thua, hòa. `LEADERBOARD` trả thứ hạng theo Elo. `HISTORY` trả các trận đã kết thúc của tài khoản đang đăng nhập. Các dòng lịch sử có mã trận để client biết cần yêu cầu replay nào. [Bản tin hồ sơ](PROTOCOL.md#statistics-leaderboard-and-history)
- **Replay.** Khi người chơi chọn một dòng lịch sử, GUI gửi `REPLAY <match_id>`. Server kiểm tra tài khoản có tham gia trận và trận đã hoàn tất, rồi đọc các sự kiện theo `seq`. Ví dụ, `REPLAY_EVENT 12 3800 SHOT 0 A1 HIT` là sự kiện số 12, xảy ra sau 3.800 mili giây, ghi nhận người chơi số `0` bắn trúng A1. GUI áp dụng lần lượt các sự kiện để dựng bàn cờ tại bước đang xem. Với trận dài, client tiếp tục lấy các trang sự kiện theo giá trị trả về trong `REPLAY_END`. [Truy vấn replay](src/server/server_queries.c#L80) · [Dựng lại bàn cờ](gui_client/battleship_gui/replay.py#L107)

## 5. Mở code từ một câu hỏi cụ thể

| Muốn lần theo | Bắt đầu từ |
| --- | --- |
| Bấm A1 rồi GUI gửi lệnh như thế nào? | [`MainWindow.shoot()`](gui_client/battleship_gui/window.py#L239) → [`Connection.send()`](gui_client/battleship_gui/connection.py#L34) |
| Server ghép dữ liệu TCP thành lệnh ở đâu? | [`receive_client_data()`](src/server/server_connection.c#L46) → [`process_message()`](src/server/server_commands.c#L51) |
| Ai xác nhận phát bắn hợp lệ và cập nhật bàn? | [`shoot_command()`](src/server/server_game.c#L188) → [`play_turn()`](src/game/game.c#L331) |
| Kết quả và lịch sử được ghi và đọc ở đâu? | [`finish_match()`](src/server/server_match.c#L59) → [`storage_finish()`](src/storage/storage.c#L135). Các yêu cầu đọc đi qua [`send_query()`](src/server/server_queries.c#L38). |
| Muốn chạy thử hệ thống hoặc đọc cấu trúc bản tin? | [README ở gốc](README.md) · [Hướng dẫn chạy GUI](gui_client/README.md) · [Đặc tả giao thức](PROTOCOL.md) |
