# Làm quen với code GUI BattleShip

Nếu mới vào nhóm, hãy mở hai cửa sổ BattleShip và thử đi từ đăng nhập đến bắn một phát. Sau đó quay lại tài liệu này, chọn đúng thao tác vừa thử và mở các dòng code được dẫn bên dưới. Bạn sẽ dễ hiểu hơn khi đã thấy màn hình đổi như thế nào. Xem [cách cài và chạy GUI](README.md#1-chạy-thử) hoặc [cách tìm địa chỉ server WSL](README.md#2-tìm-địa-chỉ-server-wsl) nếu chưa kết nối được.

## 1. GUI làm gì trong hệ thống?

GUI là ứng dụng người chơi mở trên máy mình. Bạn dùng nó để đăng nhập, tìm trận xếp hạng hoặc thách đấu, đặt tàu trên bàn 10×10, bắn và xem lại những trận đã chơi. PySide6 dựng cửa sổ, nút bấm và bàn cờ. Mô-đun `socket` của Python giữ kết nối TCP trực tiếp tới server C.

Server giữ trạng thái thật của trận, kiểm tra lượt và nước bắn, quyết định thắng thua, tính Elo và lưu lịch sử. GUI giữ một bản trạng thái để hiển thị. Ví dụ, bạn có thể đặt thử tàu và thấy nó trên bàn ngay, nhưng đội tàu chỉ được chấp nhận khi server gửi `FLEET_READY`. Khi bắn, GUI đợi kết quả từ server rồi mới tô ô.

```text
Chuột / bàn phím → màn hình trong views/ → MainWindow → Connection → server C
server C → Connection → đọc bản tin → Session / Match → render() → màn hình
```

**Bản tin** là một dòng mà client và server hiểu theo quy ước chung, chẳng hạn `SHOOT A1` hoặc `SHOT_RESULT A1 HIT`. **Trạng thái** là dữ liệu đang có, chẳng hạn ai đang đăng nhập, tới lượt ai và ô A1 đã bắn chưa. **Render** là đưa dữ liệu đó lên màn hình. Xem [đặc tả giao thức BattleShip](../PROTOCOL.md) khi cần tra tên lệnh hoặc dạng phản hồi chính xác.

## 2. Nên mở file nào trước?

| Bạn muốn hiểu gì? | Chỗ bắt đầu |
| --- | --- |
| Lệnh `python -m battleship_gui` mở cửa sổ thế nào? | [`__main__.py`, hàm `main()`](battleship_gui/__main__.py#L8) tạo ứng dụng Qt và `MainWindow`. |
| Nút bấm gọi hàm ở đâu, màn hình đổi lúc nào? | [`window.py`, lớp `MainWindow`](battleship_gui/window.py#L25) nối thao tác, phản hồi server và các màn hình. |
| Lượt hiện tại, bàn cờ và lời mời được giữ ở đâu? | [`state.py`, lớp `Session`](battleship_gui/state.py#L180) giữ phiên đăng nhập, sảnh và trận. [`Match`](battleship_gui/state.py#L37) giữ dữ liệu riêng của trận đang xem. |
| Một lệnh thực sự đi qua mạng ra sao? | [`connection.py`, lớp `Connection`](battleship_gui/connection.py#L13) quản lý socket. [`protocol.py`, hàm `encode_command()`](battleship_gui/protocol.py#L31) biến lệnh thành byte để gửi. |
| Chữ, nút và màu ô nằm ở đâu? | [`views/`](battleship_gui/views/) chứa các màn hình. [`board.py`, `BoardView.render()`](battleship_gui/views/board.py#L113) gán ký hiệu cho ô và chuyển các tàu đã biết sang lớp vẽ thân tàu. [`style.py`](battleship_gui/style.py) đặt màu và kiểu hiển thị. |

Nếu chỉ có ít thời gian, hãy đọc một luồng bên dưới trước rồi mới quay lại bảng. Các liên kết `#L...` mở đúng dòng trên GitHub. Khi file thay đổi, dùng tên hàm ghi kèm để tìm lại.

## 3. Từ nút Đăng nhập đến sảnh

1. Trong [`LoginView.__init__()`](battleship_gui/views/login.py#L42), nút **Đăng nhập** gọi `app.authenticate("LOGIN")`. Ở đây `app` là `MainWindow`, tức đối tượng điều phối cửa sổ.
2. [`MainWindow.authenticate()`](battleship_gui/window.py#L125) đọc hai ô tài khoản và mật khẩu, kiểm tra định dạng rồi gọi `command()`. Nút chỉ được bật khi đã nhận lời chào `CONNECTED` và client không bận xử lý lệnh. Xem [`LoginView.render()`](battleship_gui/views/login.py#L56).
3. [`MainWindow._send()`](battleship_gui/window.py#L141) chuyển lệnh cho [`Connection.send()`](battleship_gui/connection.py#L34). Hàm `send()` của lớp này đưa lệnh vào hàng đợi. [`Connection._run()`](battleship_gui/connection.py#L47) chạy trên luồng mạng riêng và thực sự gửi byte qua socket, để cửa sổ vẫn phản hồi khi mạng chậm.
4. Khi server trả `LOGIN_OK <username>`, [`MainWindow.on_line()`](battleship_gui/window.py#L288) đọc dòng bằng [`parse_line()`](battleship_gui/protocol.py#L84) và chuyển sự kiện cho `Session.apply()`. [`Session.apply()` ở nhánh `LOGIN_OK`](battleship_gui/state.py#L241) lưu tên người chơi. [`MainWindow.handle_event()` ở nhánh `LOGIN_OK`](battleship_gui/window.py#L317) chuyển sang sảnh và bắt đầu tải danh sách. Nếu server trả `ERROR`, thông báo hiện ở dưới cửa sổ.

TCP có thể đưa một dòng tới thành hai phần, hoặc đưa nhiều dòng cùng lúc. [`LineBuffer.feed()`](battleship_gui/protocol.py#L17) giữ phần chưa đủ dòng và tách bản tin theo `\n`. Server cũng có thể chủ động gửi lời mời hoặc thông báo lượt. Vì vậy, [`MainWindow.is_reply()`](battleship_gui/window.py#L269) kiểm tra loại bản tin để xác định lệnh đang chờ đã có phản hồi chưa. Chẳng hạn `CHALLENGE_FROM` vẫn được xử lý khi client đang tải danh sách online.

## 4. Từ sảnh đến lúc đặt đủ năm tàu

- Nút **Tìm trận xếp hạng** gửi `READY`. Khi nhận `READY_OK`, GUI ghi mốc bắt đầu và cập nhật đồng hồ chờ trong sảnh. Bấm hủy gửi `UNREADY`, và GUI ẩn đồng hồ khi server xác nhận đã rời hàng đợi. Thách đấu một người chơi dùng `CHALLENGE` và người nhận có thể chấp nhận hoặc từ chối. Elo chỉ thay đổi ở trận ghép xếp hạng. Xem [`LobbyView.toggle_ready()`, `invite()` và `respond()`](battleship_gui/views/lobby.py#L81).
- Khi server gửi `MATCH_START`, [`Session.apply()`](battleship_gui/state.py#L273) tạo `Match` mới. [`MainWindow.handle_event()`](battleship_gui/window.py#L330) mở màn hình trận. Danh sách tàu và thời gian đặt đến từ các bản tin `FLEET_BEGIN`, `FLEET_SHIP` và `FLEET_END`.
- Khi bạn chọn tàu, chọn ngang hoặc dọc rồi bấm một ô, [`MatchView.place_ship()`](battleship_gui/views/match.py#L98) chuyển lựa chọn cho [`MainWindow.place_ship()`](battleship_gui/window.py#L214). [`FleetDraft.place()`](battleship_gui/boards.py#L60) kiểm tra bố trí nháp có vượt biên hay chồng tàu không. Bấm **Gửi đội tàu** gọi [`MainWindow.submit_fleet()`](battleship_gui/window.py#L235) để gửi cả năm tàu trong một lệnh `PLACE_FLEET`.
- Nếu hết 120 giây mà bạn chưa gửi bố trí hợp lệ, server cấp đội tàu bằng `AUTO_FLEET` và `OWN_SHIP`. Khi thấy `FLEET_READY`, đội tàu của bạn đã được chấp nhận. GUI đợi `GAME_READY` và thông báo `YOUR_TURN` trước khi cho bắn. Xem [`Match.apply()`](battleship_gui/state.py#L67).

## 5. Lần theo một phát bắn vào A1

1. Trong [`MatchView.__init__()`](battleship_gui/views/match.py#L65), bàn đối phương được tạo bằng `BoardView(app.shoot)`. Khi bạn bấm A1 trên bàn ấy, [`BoardView.clicked()`](battleship_gui/views/board.py#L110) gọi `MainWindow.shoot("A1")`.
2. [`MainWindow.shoot()`](battleship_gui/window.py#L239) kiểm tra có thể bắn lúc này và ô còn chưa bắn. Client gửi `SHOOT A1` qua cùng đường gửi với lệnh đăng nhập. Nếu muốn theo sang phía C, mở [`shoot_command()` trong `server_game.c`](../src/server/server_game.c#L188) để xem nơi server kiểm tra lượt, cập nhật trận và gửi kết quả.
3. Nếu trúng, người bắn nhận `SHOT_RESULT A1 HIT`. Người kia nhận `OPPONENT_SHOT A1 HIT`. [`Match.apply()` ở nhánh xử lý phát bắn](battleship_gui/state.py#L109) cập nhật bàn **đối phương** cho `SHOT_RESULT`, hoặc bàn **của mình** cho `OPPONENT_SHOT`. [`Board.shot()`](battleship_gui/boards.py#L42) ghi `X` nếu trúng, `O` nếu trượt. [`BoardView.render()`](battleship_gui/views/board.py#L113) hiển thị dấu phát bắn trên ô A1.

Sau phát bắn hợp lệ, GUI chờ server báo lượt tiếp theo hoặc kết quả trận. Bắn trúng thì giữ lượt, bắn trượt thì chuyển lượt. Mỗi lượt bắn có 30 giây. [`Match.apply()` ở phần cập nhật lượt và đồng hồ](battleship_gui/state.py#L96) nhận thời gian còn lại từ server, còn [`MainWindow.tick()`](battleship_gui/window.py#L375) cập nhật phần hiển thị theo thời gian. Tạm dừng và chờ trả lời đề nghị hòa là hai trạng thái riêng, nên đồng hồ chỉ chạy lại khi server gửi thông báo lượt mới.

## 6. Từ lịch sử đến replay

**Replay** là xem lại một trận theo từng bước. Từ sảnh, mở **Xếp hạng & lịch sử**. [`MainWindow.open_records()`](battleship_gui/window.py#L175) lên lịch lấy thống kê, bảng xếp hạng và trang lịch sử đầu tiên. [`RecordsView.render()`](battleship_gui/views/records.py#L79) đưa dữ liệu lên bảng. Lịch sử và bảng xếp hạng dùng số thứ tự bắt đầu của trang do server trả về để tải trang tiếp.

Khi chọn một trận và bấm **Xem lại trận đã chọn**, [`RecordsView.open_selected()`](battleship_gui/views/records.py#L75) lấy mã trận đưa cho [`MainWindow.open_replay()`](battleship_gui/window.py#L195). Client gửi `REPLAY <match_id>`. Server chỉ trả dữ liệu replay cho người tham gia trận đã hoàn thành.

1. [`Session.apply()` ở nhánh `REPLAY_*`](battleship_gui/state.py#L290) đưa phần mở đầu, từng sự kiện và dấu hết trang vào đối tượng `Replay`. Nếu còn trang, [`MainWindow.handle_event()` ở nhánh `REPLAY_END`](battleship_gui/window.py#L365) dùng số thứ tự sự kiện cuối mà server trả để tải phần tiếp theo. Giá trị `-1` báo đã nhận hết.
2. [`replay.apply()`](battleship_gui/replay.py#L31) dựng lại diễn biến từ bản ghi của server. Ví dụ, `SHIP` đặt tàu lên bàn của người sở hữu, còn `SHOT` đánh dấu ô trên bàn người bị bắn. Mỗi 64 sự kiện, [`Replay.add()`](battleship_gui/replay.py#L88) lưu một bản sao trạng thái để khi nhảy tới một bước chỉ cần đọc lại từ mốc gần nhất.
3. Bấm **Bước trước** hoặc **Bước tiếp** gọi [`ReplayView.seek()`](battleship_gui/views/records.py#L142). Hàm lấy trạng thái tại bước đó bằng [`Replay.at()`](battleship_gui/replay.py#L107) rồi vẽ lại hai bàn. Bàn trong replay thuộc một trạng thái riêng, nên tua lại không làm thay đổi bàn đã chơi.

## 7. Khi cần sửa hoặc tìm lỗi

| Triệu chứng hoặc việc cần làm | Kiểm tra ở đâu |
| --- | --- |
| Kết nối mở nhưng vẫn báo hết thời gian chờ | Kiểm tra GUI đã nhận `CONNECTED` hay chưa. Trạng thái chỉ đổi khi lời chào BattleShip đến. Với WSL, xem [hướng dẫn kiểm tra địa chỉ và cổng](README.md#2-tìm-địa-chỉ-server-wsl) và [`MainWindow.handle_event()`](battleship_gui/window.py#L308). |
| Nút bắn bị khóa hoặc một phát bắn không đổi ô | Xem [`Match.can_shoot`](battleship_gui/state.py#L63) để kiểm tra lượt, đồng hồ, tạm dừng và đề nghị hòa. Sau đó đi theo [`MainWindow.shoot()`](battleship_gui/window.py#L239) đến bản tin `SHOT_RESULT`. |
| Đổi ký hiệu hoặc màu của ô trúng | Ký hiệu và cách đưa lên ô nằm ở [`views/board.py`](battleship_gui/views/board.py). Màu theo trạng thái ô nằm ở [`style.py`](battleship_gui/style.py). |
| Thêm hỗ trợ một lệnh server | Tra dạng lệnh trong [đặc tả](../PROTOCOL.md), cập nhật [`protocol.py`](battleship_gui/protocol.py) nếu có kiểu bản tin mới, rồi nối cách cập nhật dữ liệu trong [`state.py`](battleship_gui/state.py) và nút bấm hoặc màn hình tương ứng. |

Từ thư mục `gui_client`, chạy `python -m unittest discover -s tests -v` bằng Python của môi trường ảo. [`tests/test_client.py`](tests/test_client.py) là chỗ đọc các ví dụ ngắn về tách bản tin, đặt tàu, đổi lượt và replay. [`tests/test_gui_integration.py`](tests/test_gui_integration.py#L92) có một kịch bản hai cửa sổ GUI đấu qua server C, rồi xem lịch sử và replay. Muốn chạy kịch bản này với server thử riêng, làm theo [mục Kiểm thử trong README](README.md#4-kiểm-thử).
