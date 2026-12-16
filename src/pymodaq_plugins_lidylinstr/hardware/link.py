"""Text-line TCP link shared by every LIDYL instrument (see manual, chapter 4).

Replies are CR/LF terminated lines: a value, ``OK`` or ``ERR <code> <text>``.
Binary frames come as IEEE 488.2 blocks: ``#<n><length><payload>CRLF``.
"""
import socket


class LidylError(Exception):
    def __init__(self, code: int, text: str):
        super().__init__(f"ERR {code} {text}")
        self.code = code
        self.text = text


class LidylLink:
    def __init__(self, host: str = "127.0.0.1", port: int = 5001, timeout: float = 5.0):
        self.host, self.port, self.timeout = host, port, timeout
        self._sock = None
        self._buf = b""

    # -- connection
    def open(self):
        self._sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        self._sock.settimeout(self.timeout)
        self._buf = b""

    def close(self):
        if self._sock is not None:
            try:
                self._sock.close()
            finally:
                self._sock = None

    # -- low level reading
    def _recv_more(self):
        chunk = self._sock.recv(65536)
        if not chunk:
            raise ConnectionError("connection closed by the instrument")
        self._buf += chunk

    def _read_exact(self, n: int) -> bytes:
        while len(self._buf) < n:
            self._recv_more()
        data, self._buf = self._buf[:n], self._buf[n:]
        return data

    def read_line(self) -> str:
        while b"\r\n" not in self._buf:
            self._recv_more()
        line, self._buf = self._buf.split(b"\r\n", 1)
        return line.decode("ascii")

    def read_block(self) -> bytes:
        """Read '#<n><length><payload>CRLF'. An 'ERR ...' line is raised as LidylError."""
        head = self._read_exact(1)
        if head != b"#":
            line = (head + self._buf).split(b"\r\n", 1)[0] if self._buf else head
            self._buf = b""
            self._sock.settimeout(0.2)
            try:
                while b"\r\n" not in line:
                    line += self._sock.recv(1024)
            except socket.timeout:
                pass
            finally:
                self._sock.settimeout(self.timeout)
            self._raise_if_error(line.decode("ascii", "replace").strip())
            raise ConnectionError(f"unexpected reply {line!r}")
        ndigits = int(self._read_exact(1))
        length = int(self._read_exact(ndigits))
        payload = self._read_exact(length)
        self._read_exact(2)  # trailing CRLF
        return payload

    @staticmethod
    def _raise_if_error(line: str):
        if line.startswith("ERR"):
            parts = line.split(" ", 2)
            raise LidylError(int(parts[1]), parts[2] if len(parts) > 2 else "")

    # -- commands
    def send(self, command: str):
        self._sock.sendall(command.encode("ascii") + b"\r\n")

    def command(self, command: str) -> None:
        """Send a command that answers OK."""
        self.send(command)
        reply = self.read_line()
        self._raise_if_error(reply)
        if reply != "OK":
            raise ConnectionError(f"unexpected reply {reply!r} to {command!r}")

    def query(self, command: str, timeout: float = None) -> str:
        if timeout is not None:
            self._sock.settimeout(timeout)
        try:
            self.send(command)
            reply = self.read_line()
        finally:
            if timeout is not None:
                self._sock.settimeout(self.timeout)
        self._raise_if_error(reply)
        return reply

    def query_block(self, command: str, timeout: float = None) -> bytes:
        if timeout is not None:
            self._sock.settimeout(timeout)
        try:
            self.send(command)
            return self.read_block()
        finally:
            if timeout is not None:
                self._sock.settimeout(self.timeout)

    def identify(self) -> str:
        return self.query("*IDN?")


DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORTS = {"DL300": 5001, "VS400": 5002, "PS10": 5003, "PW10": 5004, "SM20": 5005}
