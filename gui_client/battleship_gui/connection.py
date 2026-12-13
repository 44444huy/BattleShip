"""One worker thread owns the persistent socket; Qt only delivers signals."""

import queue
import select
import socket
import threading

from PySide6.QtCore import QObject, Signal

from .protocol import LineBuffer, ProtocolError, encode_command


class Connection(QObject):
    line = Signal(int, str)
    closed = Signal(int, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.generation = 0
        self._stop = None
        self._outgoing = None

    def connect_to(self, host, port):
        self.disconnect()
        self.generation += 1
        self._stop = threading.Event()
        self._outgoing = queue.Queue(maxsize=32)
        threading.Thread(
            target=self._run, args=(self.generation, host, port, self._stop, self._outgoing),
            name="battleship-socket", daemon=True,
        ).start()
        return self.generation

    def send(self, name, *args):
        data = encode_command(name, *args)
        if self._stop is None or self._stop.is_set():
            raise ConnectionError("Chưa kết nối đến server.")
        try:
            self._outgoing.put_nowait(data)
        except queue.Full as error:
            raise ConnectionError("Đường truyền đang bận.") from error

    def disconnect(self):
        if self._stop is not None:
            self._stop.set()

    def _run(self, generation, host, port, stop, outgoing):
        reason = "Server đã đóng kết nối."
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.settimeout(4)
                sock.connect((host, port))
                sock.setblocking(False)
                reader = LineBuffer()
                remainder = b""
                while not stop.is_set():
                    if not remainder:
                        try:
                            remainder = outgoing.get_nowait()
                        except queue.Empty:
                            pass
                    readable, writable, _ = select.select([sock], [sock] if remainder else [], [], 0.05)
                    if readable:
                        try:
                            chunk = sock.recv(4096)
                        except BlockingIOError:
                            chunk = None
                        if chunk == b"":
                            break
                        if chunk:
                            for line in reader.feed(chunk):
                                self.line.emit(generation, line)
                    if writable:
                        try:
                            written = sock.send(remainder)
                        except BlockingIOError:
                            continue
                        if not written:
                            raise ConnectionError("Kết nối đã đóng trong khi gửi.")
                        remainder = remainder[written:]
        except (OSError, ProtocolError) as error:
            reason = f"Không thể kết nối hoặc truyền dữ liệu: {error}"
        finally:
            stop.set()
            try:
                self.closed.emit(generation, reason)
            except RuntimeError:
                # The application may be closing while connect() times out.
                pass
