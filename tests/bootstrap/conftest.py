"""Fixtures for the download tests: a trustme CA per session and a threaded TLS server on loopback."""

from __future__ import annotations

import http.server
import select
import socket
import socketserver
import ssl
import threading
import time
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import pytest
import trustme

Stall = Literal["before_headers", "after_headers", "after_bytes", "trickle"]


@dataclass(frozen=True)
class Route:
    """What the server answers for one path; `stall` makes it stop and wait for the server to close."""

    status: int = 200
    body: bytes = b""
    location: str | None = None
    stall: Stall | None = None
    stall_after: int = 0


class TlsServer:
    """A TLS `http.server` on 127.0.0.1 that counts the requests of each path."""

    def __init__(self, ca: trustme.CA, routes: dict[str, Route]) -> None:
        self.routes = routes
        self.counts: Counter[str] = Counter()
        self.headers: dict[str, dict[str, str]] = {}
        self._stopped = threading.Event()
        owner = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def setup(self) -> None:
                # The handshake runs on the request thread, so a client that never finishes one blocks nobody else.
                self.request.do_handshake()
                super().setup()

            def log_message(self, format: str, *args: object) -> None:
                pass

            def do_GET(self) -> None:
                path = self.path.split("?", 1)[0]
                owner.counts[path] += 1
                owner.headers[path] = dict(self.headers.items())
                try:
                    owner._answer(self, owner.routes.get(path, Route(status=404)))
                except OSError:
                    pass  # the client gave up on a stalled transfer

        class Server(http.server.ThreadingHTTPServer):
            daemon_threads = True

            def handle_error(self, request: object, client_address: object) -> None:
                pass  # a client that rejects the certificate aborts the handshake

        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ca.issue_cert("127.0.0.1").configure_cert(context)
        self._server = Server(("127.0.0.1", 0), Handler)
        self._server.socket = context.wrap_socket(self._server.socket, server_side=True, do_handshake_on_connect=False)
        self.port: int = self._server.server_address[1]
        self._thread = threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        self._thread.start()

    def _answer(self, handler: http.server.BaseHTTPRequestHandler, route: Route) -> None:
        if route.stall == "before_headers":
            self._stopped.wait()
            return
        handler.send_response(route.status)
        handler.send_header("Content-Length", str(len(route.body)))
        if route.location is not None:
            handler.send_header("Location", route.location)
        handler.end_headers()
        handler.wfile.flush()
        if route.stall == "after_headers":
            self._stopped.wait()
        elif route.stall == "after_bytes":
            handler.wfile.write(route.body[: route.stall_after])
            handler.wfile.flush()
            self._stopped.wait()
        elif route.stall == "trickle":
            for index in range(len(route.body)):
                handler.wfile.write(route.body[index : index + 1])
                handler.wfile.flush()
                time.sleep(0.02)
        else:
            handler.wfile.write(route.body)

    def url(self, path: str) -> str:
        return f"https://127.0.0.1:{self.port}{path}"

    def requests(self, path: str) -> int:
        return self.counts[path]

    def close(self) -> None:
        self._stopped.set()
        self._server.shutdown()
        self._server.server_close()


class ConnectProxy:
    """An http proxy that answers CONNECT and records each tunnel target and the headers of its request."""

    def __init__(self, refuse: int | None = None) -> None:
        self.tunnels: list[str] = []
        self.headers: list[dict[str, str]] = []
        owner = self

        class Handler(socketserver.BaseRequestHandler):
            def handle(self) -> None:
                data = b""
                while b"\r\n\r\n" not in data:
                    chunk = self.request.recv(4096)
                    if not chunk:
                        return
                    data += chunk
                lines = data.split(b"\r\n\r\n", 1)[0].decode("latin-1").split("\r\n")
                target = lines[0].split(" ")[1]
                owner.headers.append(dict(line.split(": ", 1) for line in lines[1:]))
                owner.tunnels.append(target)
                if refuse is not None:
                    self.request.sendall(f"HTTP/1.1 {refuse} Refused\r\nContent-Length: 0\r\n\r\n".encode())
                    return
                host, port = target.rsplit(":", 1)
                with socket.create_connection((host, int(port))) as upstream:
                    self.request.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
                    _pipe(self.request, upstream)

        class Server(socketserver.ThreadingTCPServer):
            daemon_threads = True
            allow_reuse_address = True

        self._server = Server(("127.0.0.1", 0), Handler)
        self.port: int = self._server.server_address[1]
        threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()


def _pipe(client: socket.socket, upstream: socket.socket) -> None:
    """Copy bytes both ways until either side closes."""
    while True:
        readable, _, _ = select.select([client, upstream], [], [], 5)
        if not readable:
            return
        for source in readable:
            data = source.recv(65536)
            if not data:
                return
            (upstream if source is client else client).sendall(data)


@pytest.fixture
def start_proxy() -> Iterator[Callable[..., ConnectProxy]]:
    """Return `start(refuse=None)`, which starts a CONNECT proxy that is closed when the test ends.

    A proxy started with `refuse=<status>` answers every CONNECT with that status.
    """
    proxies: list[ConnectProxy] = []

    def start(refuse: int | None = None) -> ConnectProxy:
        proxy = ConnectProxy(refuse)
        proxies.append(proxy)
        return proxy

    yield start
    for proxy in proxies:
        proxy.close()


@pytest.fixture(scope="session")
def ca() -> trustme.CA:
    return trustme.CA()


@pytest.fixture(scope="session")
def other_ca() -> trustme.CA:
    return trustme.CA()


@pytest.fixture(scope="session")
def ca_bundle(ca: trustme.CA, tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("ca") / "ca.pem"
    ca.cert_pem.write_to_path(str(path))
    return path


@pytest.fixture(scope="session")
def other_ca_bundle(other_ca: trustme.CA, tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("other-ca") / "ca.pem"
    other_ca.cert_pem.write_to_path(str(path))
    return path


@pytest.fixture
def serve(ca: trustme.CA) -> Iterator[Callable[[dict[str, Route]], TlsServer]]:
    """Return `start(routes)`, which starts a server that is closed when the test ends."""
    servers: list[TlsServer] = []

    def start(routes: dict[str, Route]) -> TlsServer:
        server = TlsServer(ca, routes)
        servers.append(server)
        return server

    yield start
    for server in servers:
        server.close()
