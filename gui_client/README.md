# BattleShip — client GUI Python

Client desktop cho server BattleShip C. PySide6 dựng giao diện; phần mạng dùng
`socket` chuẩn của Python và kết nối TCP trực tiếp, theo [PROTOCOL.md](../PROTOCOL.md).
Client terminal hiện có vẫn dùng được và có thể chơi cùng client GUI.

## 1. Chạy thử

1. Trong Linux/WSL, ở thư mục gốc repo, build và chạy server. Khi demo nên dùng
   cơ sở dữ liệu riêng; `./server` sẽ tạo file nếu chưa có:

   ```sh
   make
   ./server 8080 /tmp/battleship-gui-demo.db
   ```

   Xem [README của server](../README.md) nếu thiếu thư viện phát triển SQLite/OpenSSL.
   Để bắt đầu một lượt thử với dữ liệu trống, xem [mục 1.1](#11-dùng-database-mới-cho-mỗi-lần-demo).

2. Trên Windows, mở PowerShell như bình thường (ví dụ từ menu Start),
   rồi chạy lần lượt các lệnh dưới đây. Lệnh đầu tiên chuyển vào thư mục `gui_client`.

   ```powershell
   cd "D:\Coding\NP20261\Project\BattleShip\gui_client"
   py -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe -m battleship_gui
   ```

   Chỉ cần tạo `.venv` và cài thư viện ở lần đầu. Khi mở thêm cửa sổ
   PowerShell để chạy GUI thứ hai, chỉ cần chạy lại lệnh `cd` và lệnh
   cuối (`-m battleship_gui`). Nếu repo nằm ở ổ hoặc thư mục khác, sửa
   đường dẫn trong lệnh `cd`.

   Trên Linux có môi trường desktop, dùng `python3 -m venv .venv`, rồi gọi
   `.venv/bin/python` thay cho đường dẫn Python trên Windows.

3. Mở hai cửa sổ GUI bằng lệnh ở bước 2. Nếu server và GUI chạy trên cùng máy,
   thử **Địa chỉ server** `127.0.0.1` và **Cổng TCP** `8080`, rồi bấm **Kết nối**.
   Nếu GUI trên Windows báo hết thời gian chờ, làm theo mục
   [Tìm địa chỉ server WSL](#2-tìm-địa-chỉ-server-wsl) bên dưới.
   Dùng hai tài khoản demo khác nhau. Đăng ký và đăng nhập là hai thao tác riêng.

4. Hai người cùng chọn **Tìm trận xếp hạng**, hoặc một bên **Mời thách đấu** và
   bên kia chấp nhận. Danh sách online là ảnh chụp theo lần **Làm mới**;
   lời mời và kết quả ghép trận hiện ngay khi server gửi.
   Khi đang tìm trận, đồng hồ ở sảnh hiển thị thời gian đã chờ. Với lời mời đã gửi,
   người gửi có thể bấm **Rút lời mời** trước khi đối phương chấp nhận.
   Khi đặt tàu, chọn tàu và hướng rồi bấm ô trên bàn của mình. Bấm **Gửi đội tàu**
   khi đã đặt đủ năm chiếc. Khi đến lượt, bấm một ô chưa bắn trên bàn đối phương.

5. Khi trận kết thúc, xem kết quả, mời tái đấu hoặc mở **Xem lại trận**. Ở sảnh,
   **Xếp hạng & lịch sử** hiển thị thống kê, bảng Elo và các trận của tài khoản.
   Trận xếp hạng thay đổi Elo; thách đấu và tái đấu chỉ cập nhật thống kê/lịch sử.

TCP hiện không mã hóa; dùng tài khoản thử trên mạng tin cậy. GUI không lưu mật
khẩu. Ngắt kết nối khi đang chơi có thể bị tính là bỏ cuộc; server không hỗ trợ
nối lại trận cũ. Đồng hồ trên GUI hiển thị thời hạn server gửi.

Khi demo heartbeat, build server và chạy GUI từ cùng nhánh `integration/final-demo`.
Trong trận, GUI gửi `PING HEARTBEAT` mỗi 15 giây trên kết nối đang chơi. Nếu
server không nhận lệnh nào từ client đó trong 45 giây, server xử lý mất kết nối.
Nút **Kiểm tra PING** ở màn đăng nhập vẫn dùng để thử kết nối thủ công.
[Đặc tả heartbeat](../PROTOCOL.md#match-heartbeat)

### 1.1. Dùng database mới cho mỗi lần demo

Mỗi lần thử demo, hãy chạy server với **một đường dẫn database mới**. Nếu chạy
lại `./server 8080 /tmp/battleship-gui-demo.db`, server sẽ mở lại file cũ và
dùng tiếp tài khoản, Elo và lịch sử đã lưu.

Trong **terminal Ubuntu/WSL đang chạy server**, bấm **Ctrl+C** để dừng lần
chạy cũ. Sau đó, ở thư mục có `./server`, chạy:

```bash
demo_dir=$(mktemp -d /tmp/battleship-demo.XXXXXX) &&
  ./server 8080 "$demo_dir/battleship.db"
```

Mỗi lần chạy đoạn lệnh này, `mktemp` tạo một thư mục riêng và server tạo file
`battleship.db` mới trong đó. **Database cũ vẫn còn.**

Trên hai cửa sổ GUI, kết nối lại tới cùng địa chỉ và cổng `8080`, rồi **đăng
ký lại hai tài khoản**. Bạn có thể dùng lại tên cũ. Cả hai tài khoản mới sẽ
bắt đầu ở **Elo 1000**.

## 2. Tìm địa chỉ server WSL

Ví dụ khi server chạy trong Ubuntu WSL và GUI chạy trên Windows:

1. **Xác định cổng TCP.** Trong lệnh `./server 8080 /tmp/battleship-gui-demo.db`,
   `8080` là cổng bạn chọn. Terminal chạy server phải hiện `Server is listening
   on port 8080 ...`. Giữ terminal đó mở. Trong một terminal Ubuntu khác, có thể
   kiểm tra cổng bằng `ss -ltnp 'sport = :8080'`. Nếu không có dòng `LISTEN`,
   quay lại terminal server để xem nó có báo lỗi hay đã dừng không.
2. **Lấy IPv4 của Ubuntu WSL.** Chạy trong terminal Ubuntu:

   ```sh
   hostname -I
   ```

   Hoặc chạy từ PowerShell trên Windows:

   ```powershell
   wsl -d Ubuntu -- hostname -I
   ```

   Dùng chữ `I` hoa. Nếu tên distro khác `Ubuntu`, chạy `wsl -l -v` rồi thay
   `Ubuntu` bằng tên distro đang chạy server. Ví dụ lệnh trả về `192.168.99.9`
   thì nhập số đó. Đây là ví dụ, không phải IP cố định; hãy chạy lại lệnh nếu IP đổi.
3. **Điền hai ô riêng trong GUI.** Với ví dụ trên: **Địa chỉ server** `192.168.99.9`,
   **Cổng TCP** `8080`. Bấm **Kết nối**, rồi **Kiểm tra PING**. Nếu BattleShip
   trả `PONG`, bạn có thể đăng ký hoặc đăng nhập. Nếu `127.0.0.1` hết thời gian
   chờ, dùng IPv4 WSL vừa tra thay cho `127.0.0.1`.

Nếu vẫn không kết nối được, thử `Test-NetConnection 192.168.99.9 -Port 8080`
trong PowerShell, thay IP và cổng bằng giá trị của bạn. `TcpTestSucceeded: True`
chỉ xác nhận có thể mở kết nối TCP; **Kiểm tra PING** trong GUI mới xác nhận
đúng server BattleShip trả lời.

Xem thêm [hướng dẫn mạng WSL của Microsoft](https://learn.microsoft.com/windows/wsl/networking).

## 3. Đọc mã

Xem [kiến trúc GUI](ARCHITECTURE.md) để hiểu các thành phần và đường đi của một bản tin.

Nếu mới làm quen với GUI, đọc [hướng dẫn codebase](CODEBASE_GUIDE.md) để lần theo các thao tác từ nút bấm đến phản hồi của server.

`connection.py` là nơi duy nhất tạo socket, nhận byte và chuyển dòng qua tín
hiệu Qt. `protocol.py` tự định nghĩa cách mã hóa lệnh và đọc bản tin BattleShip.
`state.py` cập nhật trạng thái từ phản hồi; `window.py` điều phối thao tác. `boards.py`
phục vụ đặt tàu và hiển thị, `replay.py` dựng lại từng bước từ log server.
Các phần giao diện nằm trong `views/`.

## 4. Kiểm thử

Từ `gui_client/`, chạy bằng Python trong môi trường ảo:

```sh
python -m unittest discover -s tests -v
```

Nếu đã chạy server riêng với cơ sở dữ liệu demo, đặt `BATTLESHIP_TEST_HOST`
và `BATTLESHIP_TEST_PORT` để bật bài kiểm thử hai cửa sổ Qt. Kịch bản tạo tài khoản
thử, chạy một trận xếp hạng và ghi lịch sử vào cơ sở dữ liệu của server đó.
Nó không chạy khi chưa đặt biến cổng. Ví dụ PowerShell:

```powershell
$env:BATTLESHIP_TEST_PORT = '8080'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Đặt thêm `BATTLESHIP_TEST_DEADLINES=1` nếu muốn thử cả 120 giây đặt tàu và 30 giây
hết lượt với server thật. Bài này chờ theo thời gian thực.

Đặt `BATTLESHIP_TEST_HEARTBEAT=1` để chạy bài kiểm tra mất liên lạc trong
trận. Bài giữ socket của một client mở, ngừng tín hiệu nền từ client đó và
kiểm tra kết quả mất kết nối sau khoảng 45 giây.
