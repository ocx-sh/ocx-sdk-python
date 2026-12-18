"""The https-only download client: explicit CA bundle, proxy from the snapshot, retries, size caps and timeouts."""

from __future__ import annotations

import base64
import hashlib
import http.client
import importlib.metadata
import io
import re
import socket
import ssl
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator, Mapping
from functools import partial
from pathlib import Path
from typing import IO, Final, cast
from urllib.parse import SplitResult, unquote, urlsplit

from .errors import (
    ArchiveError,
    CaBundleError,
    CacheError,
    ChecksumMismatchError,
    DownloadError,
    display_url,
    require_https,
)
from .files import create_new
from .manifest import ARCHIVE_CAP, MANIFEST_CAP, Row, select_row, verify_snapshot
from .options import Resolved

ATTEMPTS: Final = 3
"""Attempts per request: the first plus two retries."""

RETRY_DELAYS: Final = (1.0, 2.0)
"""Seconds to wait before the second and the third attempt."""

MAX_REDIRECTS: Final = 5

PROXY_VARIABLES: Final = ("https_proxy", "HTTPS_PROXY", "all_proxy", "ALL_PROXY")
"""In precedence order. `HTTP_PROXY` is absent on purpose: every request is https."""

NO_PROXY_VARIABLES: Final = ("no_proxy", "NO_PROXY")
_CHUNK: Final = 64 * 1024
_CONNECT_HEAD_CAP: Final = 16 * 1024
_TUNNEL_REFUSED: Final = re.compile(r"Tunnel connection failed: (\d{3})")


class _HttpsOnlyRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Follows a redirect only to an https URL without userinfo; urllib's default also follows http and ftp."""

    max_redirections = MAX_REDIRECTS

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: http.client.HTTPMessage,
        newurl: str,
    ) -> urllib.request.Request | None:
        require_https(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _variable(environment: Mapping[str, str], name: str) -> str | None:
    return environment.get(name, "").strip() or None


def proxy_setting(environment: Mapping[str, str]) -> tuple[str, str] | None:
    """The proxy variable that applies to https requests and its value, or `None`."""
    for name in PROXY_VARIABLES:
        value = _variable(environment, name)
        if value is not None:
            return name, value
    return None


def no_proxy_entries(environment: Mapping[str, str]) -> list[str]:
    """The lower-cased `NO_PROXY` entries of the first of `no_proxy` and `NO_PROXY` that is set."""
    for name in NO_PROXY_VARIABLES:
        value = _variable(environment, name)
        if value is not None:
            return [entry for entry in (part.strip().lower() for part in value.split(",")) if entry]
    return []


def bypassed(entries: list[str], host: str) -> bool:
    """Whether `host` is a listed host or a subdomain of one, on label boundaries; `*` matches every host.

    A port in an entry is ignored. shortcut: IPv6 entries and CIDR ranges are not understood, add them when a
    caller needs one.
    """
    host = host.lower()
    for entry in entries:
        if entry == "*":
            return True
        name = entry.split(":", 1)[0].lstrip("*").lstrip(".")
        if name and (host == name or host.endswith(f".{name}")):
            return True
    return False


def _split_proxy(value: str) -> SplitResult | None:
    """`value` as a URL with a host and a valid port, or `None`."""
    try:
        parts = urlsplit(value)
        _ = parts.port
    except ValueError:
        return None
    # `port` reads an empty port as unset, so `host:` needs its own refusal.
    if parts.netloc.rpartition("@")[2].endswith(":"):
        return None
    return parts if parts.hostname else None


class _ProxyHandler(urllib.request.BaseHandler):
    """Sends each https request through an http proxy with CONNECT, unless `NO_PROXY` lists its host.

    The stock `ProxyHandler` reads the process environment for `no_proxy`, so the snapshot cannot rule it.
    """

    # After the `https_request` of `HTTPSHandler`, which sets `Host` from the real host before it is replaced.
    handler_order = 501

    def __init__(self, hostport: str, authorization: str | None, bypass: list[str]) -> None:
        self._hostport = hostport
        self._authorization = authorization
        self._bypass = bypass

    def https_request(self, request: urllib.request.Request) -> urllib.request.Request:
        if not bypassed(self._bypass, urlsplit(request.full_url).hostname or ""):
            request.set_proxy(self._hostport, "http")
            if self._authorization is not None:
                request.add_unredirected_header("Proxy-Authorization", self._authorization)
        return request


class _HopError(OSError):
    """A failure of one hop of an https proxy tunnel; the message names the hop and holds no credential."""

    def __init__(self, message: str, *, transient: bool) -> None:
        super().__init__(message)
        self.transient = transient


class _HttpsProxy:
    """An `https://` proxy: where it listens and the `Proxy-Authorization` value, never shown in a repr."""

    def __init__(self, host: str, port: int, authorization: str | None, bypass: list[str]) -> None:
        self.host = host
        self.port = port
        self.authorization = authorization
        self.bypass = bypass

    @property
    def hostport(self) -> str:
        return f"[{self.host}]:{self.port}" if ":" in self.host else f"{self.host}:{self.port}"

    def __repr__(self) -> str:
        return f"_HttpsProxy({self.hostport})"


class _Tunnelled:
    """The socket-like end of TLS inside an established stream: `ssl.MemoryBIO` pairs carry the inner records.

    It offers what `http.client` uses of a socket: `sendall`, `recv`, `recv_into`, `makefile` and `close`; the
    timeouts stay on the outer stream. The outer stream closes with the last reader, as a socket does.
    """

    def __init__(self, outer: socket.socket, context: ssl.SSLContext, hostname: str) -> None:
        self._outer = outer
        self._incoming = ssl.MemoryBIO()
        self._outgoing = ssl.MemoryBIO()
        self._tls = context.wrap_bio(self._incoming, self._outgoing, server_hostname=hostname)
        self._readers = 0
        self._closed = False
        self._run(self._tls.do_handshake)

    def _run[T](self, operation: Callable[[], T]) -> T:
        """Run a TLS operation, moving records between the memory buffers and the outer stream as it asks."""
        while True:
            try:
                result = operation()
            except ssl.SSLWantReadError:
                self._flush()
                data = self._outer.recv(_CHUNK)
                if data:
                    self._incoming.write(data)
                else:
                    self._incoming.write_eof()
            else:
                self._flush()
                return result

    def _flush(self) -> None:
        data = self._outgoing.read()
        if data:
            self._outer.sendall(data)

    def sendall(self, data: bytes) -> None:
        self._run(lambda: self._tls.write(data))

    def recv_into(self, buffer: bytearray | memoryview) -> int:
        try:
            return cast(
                int, self._run(lambda: self._tls.read(len(buffer), buffer))
            )  # typeshed types a read into a buffer as bytes
        except ssl.SSLEOFError:
            return 0  # the peer closed without close_notify; `ssl.SSLSocket` reads this as end of file too

    def recv(self, size: int) -> bytes:
        buffer = bytearray(size)
        return bytes(buffer[: self.recv_into(buffer)])

    def makefile(self, mode: str = "rb") -> io.BufferedReader:
        self._readers += 1
        return io.BufferedReader(_TunnelReader(self))

    def _release(self) -> None:
        self._readers -= 1
        if self._closed and self._readers == 0:
            self._outer.close()

    def close(self) -> None:
        self._closed = True
        if self._readers == 0:
            self._outer.close()


class _TunnelReader(io.RawIOBase):
    def __init__(self, tunnel: _Tunnelled) -> None:
        self._tunnel = tunnel

    def readable(self) -> bool:
        return True

    def readinto(self, buffer: bytearray | memoryview) -> int:  # pyright: ignore[reportIncompatibleMethodOverride]
        return self._tunnel.recv_into(buffer)

    def close(self) -> None:
        if not self.closed:
            super().close()
            self._tunnel._release()  # pyright: ignore[reportPrivateUsage]


def _connect_through(outer: ssl.SSLSocket, proxy: _HttpsProxy, target: str) -> None:
    """Send CONNECT for `target` over `outer` and require a 2xx answer; the message never quotes the answer."""
    request = f"CONNECT {target} HTTP/1.1\r\nHost: {target}\r\n"
    if proxy.authorization is not None:
        request += f"Proxy-Authorization: {proxy.authorization}\r\n"
    outer.sendall(f"{request}\r\n".encode())
    head = b""
    while not head.endswith(b"\r\n\r\n"):
        # One byte at a time, so nothing of the tunnel behind the answer is consumed.
        byte = outer.recv(1)
        if not byte or len(head) > _CONNECT_HEAD_CAP:
            raise _HopError(
                f"the https proxy {proxy.hostport} did not answer CONNECT with an HTTP response", transient=True
            )
        head += byte
    fields = head.split(b"\r\n", 1)[0].split(b" ")
    status = int(fields[1]) if len(fields) > 1 and fields[1].isdigit() else 0
    if not 200 <= status < 300:
        refused = f"the https proxy {proxy.hostport} refused CONNECT" + (f" with status {status}" if status else "")
        raise _HopError(refused, transient=not (400 <= status < 500 and status not in (408, 429)))


class _ViaHttpsProxy(http.client.HTTPSConnection):
    """An https connection that reaches its origin through a CONNECT tunnel inside TLS to an https proxy."""

    def __init__(self, host: str, *, proxy: _HttpsProxy, tls: ssl.SSLContext, **kwargs: object) -> None:
        super().__init__(host, **kwargs)  # pyright: ignore[reportArgumentType]
        self._proxy = proxy
        self._tls = tls

    def connect(self) -> None:
        proxy = self._proxy
        raw = socket.create_connection((proxy.host, proxy.port), self.timeout)
        try:
            outer = self._tls.wrap_socket(raw, server_hostname=proxy.host)
        except ssl.SSLError as error:
            raw.close()
            raise _HopError(
                f"TLS to the https proxy {proxy.hostport} failed: {error}",
                transient=not isinstance(error, ssl.SSLCertVerificationError),
            ) from None
        try:
            _connect_through(
                outer, proxy, f"[{self.host}]:{self.port}" if ":" in self.host else f"{self.host}:{self.port}"
            )
            try:
                self.sock = _Tunnelled(outer, self._tls, self.host)  # pyright: ignore[reportAttributeAccessIssue]
            except ssl.SSLError as error:
                raise _HopError(
                    f"TLS to the origin {self.host} through the https proxy failed: {error}",
                    transient=not isinstance(error, ssl.SSLCertVerificationError),
                ) from None
        except BaseException:
            outer.close()
            raise


class _HttpsHandler(urllib.request.HTTPSHandler):
    """The stock https handler, but through an https proxy unless `NO_PROXY` lists the host."""

    def __init__(self, context: ssl.SSLContext, proxy: _HttpsProxy | None) -> None:
        super().__init__(context=context)
        self._tls = context
        self._proxy = proxy

    def https_open(self, req: urllib.request.Request) -> http.client.HTTPResponse:
        proxy = self._proxy
        if proxy is None or bypassed(proxy.bypass, urlsplit(req.full_url).hostname or ""):
            return super().https_open(req)
        return self.do_open(partial(_ViaHttpsProxy, proxy=proxy, tls=self._tls), req)


def _proxy_handler(environment: Mapping[str, str]) -> _ProxyHandler | _HttpsProxy | None:
    """The proxy the snapshot names, `None` for none, `DownloadError` for one that cannot be used."""
    setting = proxy_setting(environment)
    if setting is None:
        return None
    variable, value = setting
    parts = _split_proxy(value if "://" in value else f"http://{value}")
    # The reasons never quote the value: it may hold a password.
    if parts is None:
        raise DownloadError.proxy(variable, "the value is not a proxy URL such as http://host:port")
    if parts.scheme not in ("http", "https"):
        raise DownloadError.proxy(
            variable, "only http and https proxies are supported; use a URL such as http://host:port"
        )
    host = parts.hostname or ""
    secure = parts.scheme == "https"
    port = (443 if secure else 80) if parts.port is None else parts.port
    authorization = None
    if parts.username is not None:
        login = f"{unquote(parts.username)}:{unquote(parts.password or '')}"
        authorization = f"Basic {base64.b64encode(login.encode()).decode()}"
    bypass = no_proxy_entries(environment)
    if secure:
        return _HttpsProxy(host, port, authorization, bypass)
    hostport = f"[{host}]" if ":" in host else host
    return _ProxyHandler(f"{hostport}:{port}", authorization, bypass)


def _tls_context(ca_bundle: str | None) -> ssl.SSLContext:
    """The default trust store, or only the certificates of `ca_bundle` when one is named."""
    if ca_bundle is None:
        # The platform trust store; OpenSSL itself may read `SSL_CERT_FILE` and `SSL_CERT_DIR` from the process.
        return ssl.create_default_context()
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    try:
        context.load_verify_locations(cafile=ca_bundle)
    except ssl.SSLError as error:
        raise CaBundleError(ca_bundle, f"it is not valid PEM or holds no certificate ({error.strerror})") from error
    except OSError as error:
        raise CaBundleError(ca_bundle, str(error)) from error
    return context


def _build_opener(context: ssl.SSLContext, proxy: _ProxyHandler | _HttpsProxy | None) -> urllib.request.OpenerDirector:
    """An opener without a stock `ProxyHandler`, which `build_opener` would fill from the process environment."""
    opener = urllib.request.OpenerDirector()
    for handler in (
        _HttpsHandler(context, proxy if isinstance(proxy, _HttpsProxy) else None),
        _HttpsOnlyRedirectHandler(),
        urllib.request.HTTPErrorProcessor(),
        urllib.request.HTTPDefaultErrorHandler(),
    ):
        opener.add_handler(handler)
    if isinstance(proxy, _ProxyHandler):
        opener.add_handler(proxy)
    return opener


def _network_failure(url: str, error: Exception) -> DownloadError:
    """A transport fault is transient; a certificate failure and a proxy that refuses CONNECT with 4xx are not."""
    if isinstance(error, _HopError):
        return DownloadError.network(url, str(error), transient=error.transient)
    tunnel = _TUNNEL_REFUSED.match(str(error))
    status = 0 if tunnel is None else int(tunnel[1])
    final = isinstance(error, ssl.SSLCertVerificationError) or (400 <= status < 500 and status not in (408, 429))
    return DownloadError.network(url, str(error), transient=not final)


def _user_agent() -> str:
    try:
        return f"ocx-sdk/{importlib.metadata.version('ocx-sdk')}"
    except importlib.metadata.PackageNotFoundError:
        return "ocx-sdk"


class Client:
    """Fetches the manifest and downloads archives; every URL must be https and carry no credentials.

    Each request has a timeout for the connection and for each read, and a wall-clock cap for the transfer. A
    transport fault, 408, 429 and 5xx are tried three times, waiting 1 s then 2 s. Every other failure is final.
    """

    def __init__(
        self,
        resolved: Resolved,
        *,
        timeout: float = 30.0,
        total: float = 15 * 60.0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        """Check the URLs, build the TLS context and read the proxy from `resolved.environment`.

        Args:
            resolved: The resolved options; its CA bundle, `dist_url` and `mirror_url` are used.
            timeout: Seconds a connect or a single read may take.
            total: Seconds all attempts of one request may take together, from the first request to the last byte.
            sleep: Waits between attempts; tests replace it.

        Raises:
            InsecureUrlError: The manifest or mirror URL is not https or carries credentials.
            CaBundleError: The CA bundle cannot be read or holds no certificate.
            DownloadError: A proxy variable holds a value that is not an http or https proxy URL.
        """
        require_https(resolved.dist_url)
        if resolved.mirror_url is not None:
            require_https(resolved.mirror_url)
        self._resolved = resolved
        self._opener = _build_opener(_tls_context(resolved.ca_bundle), _proxy_handler(resolved.environment))
        self._user_agent = _user_agent()
        self._timeout = timeout
        self._total = total
        self._sleep = sleep

    def fetch_row(self, *, version: str, target: str) -> Row:
        """Fetch the manifest and select the row of `version` and `target`.

        `version` is an exact version, `latest` or `latest-next`.

        Raises:
            DownloadError: The manifest cannot be fetched.
            ArchiveError: The manifest is larger than one mebibyte, or the row names an unsupported format.
            ChecksumMismatchError: A manifest named `<sha256>.json` does not hash to its name.
            ManifestError: The manifest is not usable or has no row.
            InsecureUrlError: The row URL is not https or carries credentials.
        """
        url = self._resolved.dist_url
        body = self._get(url, MANIFEST_CAP, "the manifest", b"".join)
        verify_snapshot(url, body)
        return select_row(body, dist_url=url, version=version, target=target, mirror_url=self._resolved.mirror_url)

    def download(self, url: str, destination: Path, *, sha256: str, cap: int = ARCHIVE_CAP) -> None:
        """Download `url` to `destination` and require it to hash to `sha256`.

        `destination` must not exist and is created `0600`. A failure of any kind leaves no file there, except that
        an existing file is left as it was.

        Raises:
            CacheError: Something exists at `destination`, a symlink included, or the file cannot be created.
            InsecureUrlError: `url` is not https or carries credentials.
            DownloadError: The transfer failed on every attempt, or the server answered with an error status.
            ArchiveError: The body is larger than `cap` bytes.
            ChecksumMismatchError: The body does not hash to `sha256`; this is never retried.
        """
        try:
            out = create_new(destination)
        except OSError as error:
            raise CacheError.io(destination, error) from error

        def write(chunks: Iterator[bytes]) -> str:
            out.seek(0)
            out.truncate()
            digest = hashlib.sha256()
            for chunk in chunks:
                out.write(chunk)
                digest.update(chunk)
            return digest.hexdigest()

        try:
            try:
                found = self._get(url, cap, f"the download from `{display_url(url)}`", write)
            finally:
                out.close()
            if found != sha256:
                raise ChecksumMismatchError(url, sha256, found)
        except BaseException:
            destination.unlink(missing_ok=True)
            raise

    def _get[T](self, url: str, cap: int, what: str, consume: Callable[[Iterator[bytes]], T]) -> T:
        """GET `url` and hand the body chunks to `consume`, trying again on a transient failure."""
        require_https(url)
        deadline = time.monotonic() + self._total
        attempt = 0
        while True:
            if time.monotonic() > deadline:
                raise self._too_slow(url)
            try:
                return self._once(url, cap, what, consume, deadline)
            except DownloadError as error:
                if not error.transient or attempt == ATTEMPTS - 1:
                    raise
                self._sleep(RETRY_DELAYS[attempt])
                attempt += 1

    def _once[T](self, url: str, cap: int, what: str, consume: Callable[[Iterator[bytes]], T], deadline: float) -> T:
        request = urllib.request.Request(url, headers={"User-Agent": self._user_agent})
        try:
            with self._opener.open(request, timeout=self._timeout) as response:
                return consume(self._chunks(response, url, cap, what, deadline))
        except urllib.error.HTTPError as error:
            error.close()
            raise DownloadError.http(url, error.code) from error
        except urllib.error.URLError as error:
            if isinstance(error.reason, OSError):
                raise _network_failure(url, error.reason) from error
            raise DownloadError.network(url, str(error.reason), transient=False) from error
        except http.client.InvalidURL:
            # The exception text quotes the whole URL, query included.
            raise DownloadError.network(url, "the URL is not valid", transient=False) from None
        except (OSError, http.client.HTTPException) as error:
            raise _network_failure(url, error) from error

    def _chunks(
        self, response: http.client.HTTPResponse, url: str, cap: int, what: str, deadline: float
    ) -> Iterator[bytes]:
        received = 0
        while chunk := response.read1(_CHUNK):
            received += len(chunk)
            if received > cap:
                raise ArchiveError.too_large(what, cap)
            if time.monotonic() > deadline:
                raise self._too_slow(url)
            yield chunk

    def _too_slow(self, url: str) -> DownloadError:
        """The wall-clock cap is final: another attempt would have only what is left of it."""
        return DownloadError.network(url, f"the transfer took longer than {self._total:g} seconds", transient=False)
