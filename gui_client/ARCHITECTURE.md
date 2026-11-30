# Kiến trúc GUI BattleShip

Mỗi người chơi mở một ứng dụng BattleShip trên máy mình. Ứng dụng nhận thao tác, gửi lệnh cho server và vẽ lại màn hình khi nhận dữ liệu mới. Tài liệu này đi từ vị trí của GUI trong hệ thống đến cách các phần trong một client phối hợp để xử lý một phát bắn.

Xem [kiến trúc toàn hệ thống BattleShip](../ARCHITECTURE.md) để theo dõi vai trò của cả hai loại client, server C và SQLite.

## 1. Vị trí của GUI trong hệ thống

```mermaid
flowchart LR
    A["Người chơi A<br/>GUI Python và PySide6"] <-->|"TCP trực tiếp"| Server["Server BattleShip<br/>C trên Linux hoặc WSL"]
    B["Người chơi B<br/>GUI Python và PySide6"] <-->|"TCP trực tiếp"| Server
    Server <-->|"Đọc và lưu dữ liệu"| DB[("SQLite")]
```

**PySide6** dựng cửa sổ, nút bấm và bàn cờ. **`socket`** là mô-đun Python dùng để mở một kết nối TCP trực tiếp từ mỗi client đến server C. **Giao thức BattleShip** là quy ước do nhóm định nghĩa cho các dòng gửi qua TCP, chẳng hạn `SHOOT A1` và `SHOT_RESULT A1 HIT`. TCP chuyển byte giữa hai đầu kết nối, còn giao thức quy định ý nghĩa của các byte đó.

Server giữ trạng thái chính thức của hai bàn cờ, kiểm tra lượt và nước đi, tính kết quả rồi lưu dữ liệu vào SQLite. Mỗi GUI giữ dữ liệu cần cho màn hình của người chơi đó. Chẳng hạn, khi người chơi chọn hướng và bấm ô để đặt tàu, bố trí đó vẫn là bản nháp trên client. Server xác nhận bố trí sau khi nhận `PLACE_FLEET` và trả `FLEET_READY`. [Đặc tả giao thức BattleShip](../PROTOCOL.md)

## 2. Bên trong một client GUI

### 2.1. Các thành phần

| Thành phần | Vai trò |
| --- | --- |
| [`views/`](battleship_gui/views/) | Hiển thị các màn hình đăng nhập, sảnh, trận, lịch sử và xem lại. Khi người chơi bấm một nút hoặc một ô, màn hình gọi hàm tương ứng của `MainWindow`. |
| [`MainWindow`](battleship_gui/window.py#L24) | Điều phối màn hình và lệnh chờ phản hồi. Khi có bản tin về, nó đọc bản tin, chuyển dữ liệu cho `Session` rồi cập nhật màn hình. |
| [`Session`](battleship_gui/state.py#L172) và [`Match`](battleship_gui/state.py#L36) | `Session` giữ dữ liệu đăng nhập, sảnh, lịch sử và trận hiện tại. `Match` giữ bàn cờ, lượt và thời gian hiển thị của trận. |
| [`protocol.py`](battleship_gui/protocol.py) | `encode_command()` biến lệnh thành một dòng byte. `LineBuffer.feed()` tách các dòng hoàn chỉnh từ dữ liệu TCP. `parse_line()` đọc tên và các trường của bản tin nhận được. |
| [`Connection`](battleship_gui/connection.py#L13) | Đưa lệnh đã mã hóa vào hàng đợi gửi. Luồng mạng mở socket, gửi và nhận dữ liệu rồi báo lại cho cửa sổ bằng tín hiệu Qt. |

[`boards.py`](battleship_gui/boards.py) chứa bàn cờ và dữ liệu đặt tàu nháp. [`replay.py`](battleship_gui/replay.py) dựng lại một trận đã kết thúc từ các sự kiện server lưu. Khi người dùng tua replay, GUI dùng trạng thái bàn cờ riêng của bản xem lại.

### 2.2. Luồng giao diện và luồng mạng

```mermaid
flowchart TB
    subgraph UI["Luồng giao diện Qt"]
        View["Màn hình trong views/"]
        Window["MainWindow"]
        State["Session và Match"]
        View <-->|"Thao tác và vẽ lại"| Window
        Window <-->|"Đọc và cập nhật trạng thái"| State
    end

    Queue["Hàng đợi gửi"]
    subgraph Worker["Luồng mạng Python"]
        Connection["Connection._run()<br/>Socket TCP và LineBuffer"]
    end

    Window -->|"Connection.send() mã hóa lệnh"| Queue
    Queue -->|"Byte chờ gửi"| Connection
    Connection <-->|"Gửi và nhận byte"| Server["Server C"]
    Connection -->|"Tín hiệu Qt line hoặc closed"| Window
```

**Luồng** là một đường thực thi trong chương trình. Luồng giao diện chạy vòng lặp Qt để nhận thao tác và vẽ cửa sổ. Khi người chơi bấm nút, `Connection.send()` mã hóa lệnh và đưa vào hàng đợi ngay. Luồng mạng chạy `Connection._run()` để gửi byte từ hàng đợi và nhận byte từ server, nên giao diện vẫn phản hồi trong lúc chờ dữ liệu. [Hàm đưa lệnh vào hàng đợi](battleship_gui/connection.py#L34) · [Vòng lặp mạng](battleship_gui/connection.py#L47)

Một lần đọc TCP có thể trả nửa dòng hoặc nhiều dòng liền nhau. Luồng mạng giữ phần chưa đủ trong `LineBuffer`, rồi phát tín hiệu Qt `line` mỗi khi có một dòng hoàn chỉnh. **Tín hiệu Qt** là cách báo dữ liệu từ luồng mạng về luồng giao diện. `MainWindow.on_line()` đọc nội dung, xác định dòng nào là phản hồi của lệnh đang chờ, rồi chuyển dữ liệu cho `Session.apply()`. Sự kiện do server chủ động gửi, chẳng hạn lời thách đấu, cũng đi qua đường nhận này. [Tách dòng](battleship_gui/protocol.py#L17) · [Xử lý bản tin trên giao diện](battleship_gui/window.py#L284)

## 3. Một phát bắn đi qua hệ thống thế nào?

Giả sử đang tới lượt A và B có tàu ở ô A1. Sơ đồ chỉ các bản tin liên quan trực tiếp tới phát bắn, lược bớt thông báo đồng hồ và lượt kế tiếp.

```mermaid
sequenceDiagram
    participant A as GUI người chơi A
    participant S as Server C
    participant B as GUI người chơi B

    Note over A: Người chơi bấm A1 trên bàn đối phương
    A->>S: SHOOT A1
    Note over S: Kiểm tra lượt và tọa độ, ghi phát bắn hợp lệ
    S-->>A: SHOT_RESULT A1 HIT
    S-->>B: OPPONENT_SHOT A1 HIT
    Note over A: Tô A1 trên bàn đối phương
    Note over B: Tô A1 trên bàn của mình
```

1. Khi A bấm ô, `BoardView.clicked()` gọi `MainWindow.shoot("A1")`. Client kiểm tra ô có thể bấm theo trạng thái đang hiển thị, rồi gửi `SHOOT A1`.
2. Server kiểm tra lượt và ô bắn dựa trên trạng thái trận. Sau khi ghi phát bắn hợp lệ, server gửi `SHOT_RESULT` về A và chủ động gửi `OPPONENT_SHOT` cho B.
3. Hai GUI đi qua cùng đường nhận bản tin. `Match.apply()` chọn bàn đối phương khi nhận `SHOT_RESULT`, hoặc bàn của mình khi nhận `OPPONENT_SHOT`. Lần vẽ tiếp theo hiển thị dấu trúng ở A1 trên bàn tương ứng.

Để mở đúng hàm theo từng bước, xem [lần theo một phát bắn vào A1](CODEBASE_GUIDE.md#5-lần-theo-một-phát-bắn-vào-a1). Kịch bản dùng ví dụ này khi thuyết trình nằm trong [tài liệu Checkpoint 2](CHECKPOINT_2_SLIDES.md).
