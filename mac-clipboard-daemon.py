#!/usr/bin/env python3
"""Serve this Mac's clipboard over a loopback socket.

The Linux box reaches it through an SSH reverse tunnel (-R 2489:localhost:2489),
so `pbcopy` / `pbpaste` there act on this Mac's clipboard directly -- no X
forwarding, no VNC, so it works from a plain mosh/tmux shell.

Protocol (one command per connection, first line):
    COPY\\n<bytes...>   -> everything after the newline goes to pbcopy
    PASTE\\n            -> pbpaste output is written back, then the socket closes

Binds 127.0.0.1 only; the reverse tunnel is the only thing that exposes it.
"""

import socket
import subprocess
import threading

HOST = "127.0.0.1"
PORT = 2489
MAX_BYTES = 32 * 1024 * 1024


def handle(conn):
    try:
        conn.settimeout(15)
        buf = b""
        while b"\n" not in buf:
            chunk = conn.recv(4096)
            if not chunk:
                return
            buf += chunk
            if len(buf) > 4096:
                return

        cmd, _, rest = buf.partition(b"\n")
        cmd = cmd.strip().upper()

        if cmd == b"PASTE":
            conn.sendall(subprocess.run(["pbpaste"], capture_output=True).stdout)
        elif cmd == b"COPY":
            data = bytearray(rest)
            while len(data) < MAX_BYTES:
                chunk = conn.recv(65536)
                if not chunk:
                    break
                data += chunk
            subprocess.run(["pbcopy"], input=bytes(data))
    except (socket.timeout, OSError):
        pass
    finally:
        try:
            conn.close()
        except OSError:
            pass


def main():
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((HOST, PORT))
    srv.listen(16)
    while True:
        conn, _ = srv.accept()
        threading.Thread(target=handle, args=(conn,), daemon=True).start()


if __name__ == "__main__":
    main()
