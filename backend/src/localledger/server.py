"""Run the API with uvicorn: in a background thread on 127.0.0.1, or as LAN server."""

import socket
import threading
import time

import uvicorn
from fastapi import FastAPI

LOCALHOST = "127.0.0.1"
# IPv4 only: home devices often have public IPv6 addresses (ADR 0013).
ALL_IPV4 = "0.0.0.0"


def bind_socket(port: int = 0, host: str = LOCALHOST) -> socket.socket:
    """Bind to the host (port 0 = random free port) before uvicorn starts.

    Binding first avoids a race between finding a free port and using it.
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if port:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((host, port))
    return sock


def make_server(app: FastAPI) -> uvicorn.Server:
    config = uvicorn.Config(
        app,
        log_level="warning",
        # No logging setup by uvicorn: its default handlers need a console,
        # which the packaged app on Windows does not have.
        log_config=None,
        # Access logs would contain search terms from bank data.
        access_log=False,
        server_header=False,
        date_header=False,
        # A proxy on the same device (nginx, ADR 0013) passes on the real client address.
        proxy_headers=True,
        forwarded_allow_ips=LOCALHOST,
    )
    return uvicorn.Server(config)


def serve_lan(app: FastAPI, port: int) -> None:
    """Serve on all IPv4 addresses until SIGTERM (systemd) or Ctrl+C."""
    sock = bind_socket(port, host=ALL_IPV4)
    try:
        make_server(app).run(sockets=[sock])
    finally:
        sock.close()


class BackgroundServer:
    """uvicorn on a pre-bound local socket, running in a daemon thread."""

    def __init__(self, app: FastAPI, port: int = 0) -> None:
        self._socket = bind_socket(port)
        self.port: int = self._socket.getsockname()[1]
        self._server = make_server(app)
        self._thread = threading.Thread(
            target=self._server.run, kwargs={"sockets": [self._socket]}, daemon=True
        )

    @property
    def url(self) -> str:
        return f"http://{LOCALHOST}:{self.port}/"

    def start(self, timeout: float = 10.0) -> None:
        self._thread.start()
        deadline = time.monotonic() + timeout
        while not self._server.started:
            if not self._thread.is_alive():
                raise RuntimeError("Der lokale Server konnte nicht gestartet werden.")
            if time.monotonic() > deadline:
                raise TimeoutError("Der lokale Server ist nicht rechtzeitig gestartet.")
            time.sleep(0.02)

    def join(self) -> None:
        """Block until the server stops (Ctrl+C raises KeyboardInterrupt here)."""
        while self._thread.is_alive():
            self._thread.join(0.5)

    def stop(self, timeout: float = 5.0) -> None:
        self._server.should_exit = True
        self._thread.join(timeout)
        self._socket.close()
