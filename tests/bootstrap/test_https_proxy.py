"""An `https://` proxy: CONNECT over TLS to the proxy, then TLS to the origin inside the tunnel, both verified."""

from __future__ import annotations

import base64
import hashlib
import socket
import socketserver
import ssl
import threading
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Literal

import pytest
import trustme
from conftest import Route, TlsServer

from ocx_sdk._provision.errors import DownloadError
from ocx_sdk._provision.http import (  # pyright: ignore[reportPrivateUsage]
    Client,
    _HttpsProxy,
    _proxy_handler,
    _Tunnelled,
)
from ocx_sdk._provision.options import Options

PAYLOAD = b"archive-bytes" * 1000
DIGEST = hashlib.sha256(PAYLOAD).hexdigest()
SHORT = 3.0

Mode = Literal["tunnel", "refuse", "garbage", "eof", "oversize"]
Serve = Callable[[dict[str, Route]], TlsServer]


def _relay(source: socket.socket, sink: socket.socket) -> None:
    try:
        while data := source.recv(65536):
            sink.sendall(data)
    except OSError:
        pass
    finally:
        for sock in (source, sink):
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


class TlsProxy:
    """An https CONNECT proxy: TLS on loopback, then a byte relay to the target or a scripted answer."""

    def __init__(self, ca: trustme.CA, mode: Mode = "tunnel", status: int = 407) -> None:
        self.tunnels: list[str] = []
        self.headers: list[dict[str, str]] = []
        owner = self

        class Handler(socketserver.BaseRequestHandler):
            def handle(self) -> None:
                self.request.settimeout(SHORT)
                try:
                    self.request.do_handshake()
                    data = b""
                    while b"\r\n\r\n" not in data:
                        chunk = self.request.recv(4096)
                        if not chunk:
                            return
                        data += chunk
                    lines = data.split(b"\r\n\r\n", 1)[0].decode("latin-1").split("\r\n")
                    owner.tunnels.append(lines[0].split(" ")[1])
                    owner.headers.append(dict(line.split(": ", 1) for line in lines[1:]))
                    self.answer(lines[0].split(" ")[1])
                except OSError:
                    pass  # a client that rejects the certificate aborts the handshake

            def answer(self, target: str) -> None:
                if mode == "refuse":
                    self.request.sendall(f"HTTP/1.1 {status} Refused\r\nContent-Length: 0\r\n\r\n".encode())
                elif mode == "garbage":
                    self.request.sendall(b"this is not http\r\n\r\n")
                elif mode == "oversize":
                    self.request.sendall(b"HTTP/1.1 200 OK\r\nX: " + b"a" * 70000)
                elif mode == "tunnel":
                    host, port = target.rsplit(":", 1)
                    with socket.create_connection((host, int(port)), timeout=SHORT) as upstream:
                        upstream.settimeout(SHORT)
                        self.request.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
                        threading.Thread(target=_relay, args=(upstream, self.request), daemon=True).start()
                        _relay(self.request, upstream)

        class Server(socketserver.ThreadingTCPServer):
            daemon_threads = True
            allow_reuse_address = True

            def handle_error(self, request: object, client_address: object) -> None:
                pass

        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ca.issue_cert("127.0.0.1").configure_cert(context)
        self._server = Server(("127.0.0.1", 0), Handler)
        self._server.socket = context.wrap_socket(self._server.socket, server_side=True, do_handshake_on_connect=False)
        self.port: int = self._server.server_address[1]
        threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()

    def url(self, credentials: str = "") -> str:
        return f"https://{credentials}127.0.0.1:{self.port}"

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()


@pytest.fixture
def start_tls_proxy(ca: trustme.CA) -> Iterator[Callable[..., TlsProxy]]:
    proxies: list[TlsProxy] = []

    def start(mode: Mode = "tunnel", status: int = 407, signer: trustme.CA | None = None) -> TlsProxy:
        proxy = TlsProxy(signer or ca, mode, status)
        proxies.append(proxy)
        return proxy

    yield start
    for proxy in proxies:
        proxy.close()


def _download(
    server: TlsServer, ca_bundle: Path, tmp_path: Path, environment: dict[str, str]
) -> tuple[Path, list[float]]:
    sleeps: list[float] = []
    resolved = Options(dist_url=server.url("/dist.json"), ca_bundle=ca_bundle, environment=environment).resolve()
    client = Client(resolved, timeout=SHORT, sleep=sleeps.append)
    destination = tmp_path / "ocx.tar.gz"
    client.download(server.url("/ocx.tar.gz"), destination, sha256=DIGEST)
    return destination, sleeps


def _origin(serve: Serve) -> TlsServer:
    return serve({"/ocx.tar.gz": Route(body=PAYLOAD)})


def test_download_through_an_https_proxy_verifies_the_body_hash(
    serve: Serve, ca_bundle: Path, tmp_path: Path, start_tls_proxy: Callable[..., TlsProxy]
) -> None:
    server, proxy = _origin(serve), start_tls_proxy()

    destination, _ = _download(server, ca_bundle, tmp_path, {"HTTPS_PROXY": proxy.url()})

    assert destination.read_bytes() == PAYLOAD
    assert proxy.tunnels == [f"127.0.0.1:{server.port}"]
    assert "Proxy-Authorization" not in proxy.headers[0]


def test_uppercase_scheme_and_default_port_are_accepted() -> None:
    handler = _proxy_handler({"HTTPS_PROXY": "HTTPS://Proxy.invalid"})

    assert isinstance(handler, _HttpsProxy)
    assert (handler.host, handler.port) == ("proxy.invalid", 443)


def test_the_proxy_repr_names_the_address_only() -> None:
    handler = _proxy_handler({"HTTPS_PROXY": "https://alice:hunter2@[::1]:8443"})

    assert repr(handler) == "_HttpsProxy([::1]:8443)"


def test_proxy_credentials_become_proxy_authorization_for_the_proxy_only(
    serve: Serve, ca_bundle: Path, tmp_path: Path, start_tls_proxy: Callable[..., TlsProxy]
) -> None:
    server, proxy = _origin(serve), start_tls_proxy()

    _download(server, ca_bundle, tmp_path, {"HTTPS_PROXY": proxy.url("alice:hunter2@")})

    assert proxy.headers[0]["Proxy-Authorization"] == "Basic " + base64.b64encode(b"alice:hunter2").decode()
    assert "Proxy-Authorization" not in server.headers["/ocx.tar.gz"]


@pytest.mark.parametrize(("status", "final"), [(407, True), (502, False)])
def test_a_refused_connect_names_the_proxy_and_hides_the_credentials(
    serve: Serve,
    ca_bundle: Path,
    tmp_path: Path,
    start_tls_proxy: Callable[..., TlsProxy],
    status: int,
    final: bool,
) -> None:
    proxy = start_tls_proxy("refuse", status)
    server = _origin(serve)

    with pytest.raises(
        DownloadError, match=rf"https proxy 127\.0\.0\.1:{proxy.port} refused CONNECT.*{status}"
    ) as raised:
        _download(server, ca_bundle, tmp_path, {"HTTPS_PROXY": proxy.url("alice:hunter2@")})

    secret = base64.b64encode(b"alice:hunter2").decode()
    chain, error = [], raised.value
    while error is not None:
        chain.append(f"{error} {error!r} {error.args!r}")
        error = error.__cause__
    text = " ".join(chain)
    assert "hunter2" not in text and secret not in text and "alice" not in text
    assert raised.value.transient is not final
    assert len(proxy.tunnels) == (1 if final else 3)
    assert server.requests("/ocx.tar.gz") == 0


@pytest.mark.parametrize("mode", ["garbage", "eof", "oversize"])
def test_a_broken_connect_answer_names_the_proxy(
    serve: Serve, ca_bundle: Path, tmp_path: Path, start_tls_proxy: Callable[..., TlsProxy], mode: Mode
) -> None:
    proxy = start_tls_proxy(mode)

    with pytest.raises(DownloadError, match=r"https proxy 127\.0\.0\.1"):
        _download(_origin(serve), ca_bundle, tmp_path, {"HTTPS_PROXY": proxy.url()})


def test_an_untrusted_proxy_certificate_fails_naming_the_proxy(
    serve: Serve, ca_bundle: Path, tmp_path: Path, other_ca: trustme.CA, start_tls_proxy: Callable[..., TlsProxy]
) -> None:
    proxy = start_tls_proxy(signer=other_ca)

    with pytest.raises(DownloadError, match=r"TLS to the https proxy 127\.0\.0\.1.*certificate") as raised:
        _download(_origin(serve), ca_bundle, tmp_path, {"HTTPS_PROXY": proxy.url()})

    assert raised.value.transient is False
    assert proxy.tunnels == []


def test_an_untrusted_origin_certificate_through_a_trusted_proxy_fails_naming_the_origin(
    ca_bundle: Path, tmp_path: Path, other_ca: trustme.CA, start_tls_proxy: Callable[..., TlsProxy]
) -> None:
    origin = TlsServer(other_ca, {"/ocx.tar.gz": Route(body=PAYLOAD)})
    proxy = start_tls_proxy()
    try:
        with pytest.raises(DownloadError, match=r"TLS to the origin 127\.0\.0\.1.*certificate") as raised:
            _download(origin, ca_bundle, tmp_path, {"HTTPS_PROXY": proxy.url()})
    finally:
        origin.close()

    assert raised.value.transient is False
    assert len(proxy.tunnels) == 1


def test_no_proxy_bypasses_an_https_proxy(
    serve: Serve, ca_bundle: Path, tmp_path: Path, start_tls_proxy: Callable[..., TlsProxy]
) -> None:
    server, proxy = _origin(serve), start_tls_proxy()

    destination, _ = _download(server, ca_bundle, tmp_path, {"HTTPS_PROXY": proxy.url(), "NO_PROXY": "127.0.0.1"})

    assert destination.read_bytes() == PAYLOAD
    assert proxy.tunnels == []


def test_a_redirect_is_tunnelled_again(
    serve: Serve, ca_bundle: Path, tmp_path: Path, start_tls_proxy: Callable[..., TlsProxy]
) -> None:
    server = serve({"/ocx.tar.gz": Route(status=302, location="/moved.tar.gz"), "/moved.tar.gz": Route(body=PAYLOAD)})
    proxy = start_tls_proxy()

    _download(server, ca_bundle, tmp_path, {"HTTPS_PROXY": proxy.url()})

    assert len(proxy.tunnels) == 2


def test_an_http_proxy_keeps_working(
    serve: Serve, ca_bundle: Path, tmp_path: Path, start_proxy: Callable[..., object]
) -> None:
    proxy = start_proxy()

    destination, _ = _download(_origin(serve), ca_bundle, tmp_path, {"HTTPS_PROXY": proxy.url})  # pyright: ignore[reportAttributeAccessIssue]

    assert destination.read_bytes() == PAYLOAD


# `_Tunnelled` over a socket pair, against a TLS server that ends the stream in a chosen way.


def _tunnel(ca: trustme.CA, serve_side: Callable[[ssl.SSLSocket], None]) -> _Tunnelled:
    client, server = socket.socketpair()
    client.settimeout(SHORT)
    server.settimeout(SHORT)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ca.issue_cert("origin.invalid").configure_cert(context)

    def run() -> None:
        try:
            serve_side(context.wrap_socket(server, server_side=True))
        except OSError:
            server.close()

    threading.Thread(target=run, daemon=True).start()
    trust = ssl.create_default_context(cadata=ca.cert_pem.bytes().decode())
    return _Tunnelled(client, trust, "origin.invalid")


def test_the_tunnel_reads_what_the_origin_wrote_and_a_clean_close_is_end_of_file(ca: trustme.CA) -> None:
    def serve_side(tls: ssl.SSLSocket) -> None:
        tls.sendall(b"hello")
        tls.unwrap().close()

    tunnel = _tunnel(ca, serve_side)
    reader = tunnel.makefile("rb")

    assert reader.read() == b"hello"
    reader.close()
    tunnel.close()


def test_a_ragged_close_reads_as_end_of_file(ca: trustme.CA) -> None:
    def serve_side(tls: ssl.SSLSocket) -> None:
        tls.sendall(b"cut")
        socket.socket(fileno=tls.detach()).close()  # `detach` gives a handle on Windows, which `os.close` cannot close

    tunnel = _tunnel(ca, serve_side)

    assert tunnel.recv(16) == b"cut"
    assert tunnel.recv(16) == b""
    tunnel.close()


def test_a_stream_that_ends_inside_the_handshake_fails() -> None:
    client, server = socket.socketpair()
    client.settimeout(SHORT)

    def hang_up() -> None:
        server.recv(4096)  # the ClientHello
        server.close()

    threading.Thread(target=hang_up, daemon=True).start()

    with pytest.raises(ssl.SSLError):
        _Tunnelled(client, ssl.create_default_context(), "origin.invalid")


def test_the_tunnel_closes_its_stream_after_the_last_reader_and_the_close(ca: trustme.CA) -> None:
    tunnel = _tunnel(ca, lambda tls: tls.unwrap().close())
    reader = tunnel.makefile("rb")

    tunnel.close()
    assert tunnel._outer.fileno() != -1  # pyright: ignore[reportPrivateUsage]
    reader.close()
    reader.raw.close()  # a second close releases nothing twice

    assert tunnel._outer.fileno() == -1  # pyright: ignore[reportPrivateUsage]
