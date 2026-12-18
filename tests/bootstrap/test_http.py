"""The https-only download client: URL rules, CA bundle, retries, size caps and timeouts, against a local TLS server."""

from __future__ import annotations

import base64
import hashlib
import importlib.metadata
import json
import os
import socket
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path

import pytest
from conftest import ConnectProxy, Route, TlsServer

from ocx_sdk._provision.errors import (
    ArchiveError,
    CaBundleError,
    CacheError,
    ChecksumMismatchError,
    DownloadError,
    InsecureUrlError,
    ManifestError,
)
from ocx_sdk._provision.http import Client, _proxy_handler, bypassed, no_proxy_entries, proxy_setting
from ocx_sdk._provision.manifest import MANIFEST_CAP
from ocx_sdk._provision.options import Options

TARGET = "x86_64-unknown-linux-gnu"
ARCHIVE = "/ocx-0.7.0.tar.gz"
PAYLOAD = b"archive-bytes" * 100
SHORT = 0.2

Serve = Callable[[dict[str, Route]], TlsServer]


def _dist(*rows: tuple[str, str, str]) -> bytes:
    """A schema 1 manifest from (version, filename, sha256) rows for `TARGET`."""
    releases = [
        {
            "version": version,
            "tag": f"v{version}",
            "target": TARGET,
            "filename": filename,
            "sha256": sha,
            "url": f"https://dist.invalid/v{version}/{filename}",
        }
        for version, filename, sha in rows
    ]
    return json.dumps(
        {"schema": 1, "latest": {"version": rows[0][0]}, "latest_next": None, "releases": releases}
    ).encode()


def _client(
    server: TlsServer,
    *,
    dist_path: str = "/dist.json",
    ca_bundle: Path | None = None,
    environment: dict[str, str] | None = None,
    timeout: float = 30.0,
    total: float = 900.0,
    on_sleep: Callable[[], None] = lambda: None,
    mirror_url: str | None = None,
) -> tuple[Client, list[float]]:
    sleeps: list[float] = []

    def sleep(seconds: float) -> None:
        sleeps.append(seconds)
        on_sleep()

    resolved = Options(
        dist_url=server.url(dist_path),
        ca_bundle=ca_bundle,
        environment=environment or {},
        mirror_url=mirror_url,
    ).resolve()
    return Client(resolved, timeout=timeout, total=total, sleep=sleep), sleeps


def test_http_url_fails_before_any_connection(serve: Serve, ca_bundle: Path, tmp_path: Path) -> None:
    server = serve({"/dist.json": Route(body=_dist(("0.7.0", "ocx.tar.gz", "1" * 64)))})
    plain = server.url("/dist.json").replace("https://", "http://", 1)

    with pytest.raises(InsecureUrlError, match="not an https URL"):
        Client(Options(dist_url=plain, environment={}).resolve())
    with pytest.raises(InsecureUrlError, match="not an https URL"):
        _client(server, mirror_url=plain, ca_bundle=ca_bundle)
    client, _ = _client(server, ca_bundle=ca_bundle)
    with pytest.raises(InsecureUrlError, match="not an https URL"):
        client.download(plain, tmp_path / "out", sha256="0" * 64)

    assert server.requests("/dist.json") == 0


def test_redirect_to_http_is_refused(serve: Serve, ca_bundle: Path) -> None:
    server = serve({"/dist.json": Route(status=302, location="http://example.invalid/dist.json")})
    client, sleeps = _client(server, ca_bundle=ca_bundle)

    with pytest.raises(InsecureUrlError, match="not an https URL"):
        client.fetch_row(version="0.7.0", target=TARGET)

    assert server.requests("/dist.json") == 1
    assert sleeps == []


def test_redirect_with_credentials_is_refused(serve: Serve, ca_bundle: Path) -> None:
    server = serve({"/dist.json": Route(status=302, location="https://alice:hunter2@example.invalid/dist.json")})
    client, _ = _client(server, ca_bundle=ca_bundle)

    with pytest.raises(InsecureUrlError, match="user name or password") as raised:
        client.fetch_row(version="0.7.0", target=TARGET)

    assert "hunter2" not in str(raised.value) and "alice" not in str(raised.value)


def test_https_redirect_is_followed(serve: Serve, ca_bundle: Path) -> None:
    server = serve(
        {
            "/dist.json": Route(status=302, location="/moved.json"),
            "/moved.json": Route(body=_dist(("0.7.0", "ocx.tar.gz", "1" * 64))),
        }
    )
    client, _ = _client(server, ca_bundle=ca_bundle)

    row = client.fetch_row(version="0.7.0", target=TARGET)

    assert row.version == "0.7.0"
    assert server.requests("/moved.json") == 1


def test_redirect_loop_ends_as_an_http_error_without_retry(serve: Serve, ca_bundle: Path) -> None:
    server = serve({"/dist.json": Route(status=302, location="/dist.json")})
    client, sleeps = _client(server, ca_bundle=ca_bundle)

    with pytest.raises(DownloadError, match="HTTP status 302") as raised:
        client.fetch_row(version="0.7.0", target=TARGET)

    assert raised.value.transient is False
    assert sleeps == []


def test_url_with_credentials_is_refused_and_never_echoed(serve: Serve, ca_bundle: Path, tmp_path: Path) -> None:
    server = serve({})
    secret_url = "https://alice:hunter2@example.invalid/dist.json?token=abc"

    with pytest.raises(InsecureUrlError) as dist:
        Client(Options(dist_url=secret_url, ca_bundle=ca_bundle, environment={}).resolve())
    with pytest.raises(InsecureUrlError) as mirror:
        _client(server, mirror_url="https://alice:hunter2@mirror.invalid/ocx", ca_bundle=ca_bundle)
    client, _ = _client(server, ca_bundle=ca_bundle)
    with pytest.raises(InsecureUrlError) as archive:
        client.download(secret_url, tmp_path / "out", sha256="0" * 64)

    for error in (dist.value, mirror.value, archive.value):
        text = f"{error} {error!r}"
        assert error.url.startswith("https://") and "@" not in error.url
        assert all(secret not in text for secret in ("hunter2", "alice", "token=abc"))


def test_query_and_fragment_never_reach_an_error(serve: Serve, ca_bundle: Path) -> None:
    server = serve({})
    client, _ = _client(server, dist_path="/missing.json?token=abc#frag", ca_bundle=ca_bundle)

    with pytest.raises(DownloadError, match="HTTP status 404") as raised:
        client.fetch_row(version="0.7.0", target=TARGET)

    text = f"{raised.value} {raised.value!r}"
    assert "/missing.json" in text and "token" not in text and "frag" not in text


@pytest.mark.parametrize(
    "path",
    [
        pytest.param("/di st.json?token=SECRETTOKEN#frag", id="space-in-path"),
        pytest.param("/dist.json?token=SECRETTOKEN&x=\x7f", id="control-character"),
    ],
)
def test_url_the_transport_rejects_reaches_no_error_text(serve: Serve, ca_bundle: Path, path: str) -> None:
    server = serve({})
    client, sleeps = _client(server, dist_path=path, ca_bundle=ca_bundle)

    with pytest.raises(DownloadError) as raised:
        client.fetch_row(version="0.7.0", target=TARGET)

    text = f"{raised.value} {raised.value!r}"
    assert "SECRETTOKEN" not in text and "frag" not in text
    assert raised.value.__cause__ is None and raised.value.transient is False
    assert sleeps == []


def test_url_without_a_host_is_final(ca_bundle: Path) -> None:
    resolved = Options(dist_url="https:///dist.json?token=SECRETTOKEN", ca_bundle=ca_bundle, environment={}).resolve()
    sleeps: list[float] = []

    with pytest.raises(DownloadError) as raised:
        Client(resolved, sleep=sleeps.append).fetch_row(version="0.7.0", target=TARGET)

    assert "SECRETTOKEN" not in f"{raised.value} {raised.value!r}"
    assert raised.value.transient is False and sleeps == []


def test_ca_bundle_replaces_the_trust_store(serve: Serve, ca_bundle: Path, other_ca_bundle: Path) -> None:
    server = serve({"/dist.json": Route(body=_dist(("0.7.0", "ocx.tar.gz", "1" * 64)))})

    trusted, _ = _client(server, ca_bundle=ca_bundle)
    assert trusted.fetch_row(version="0.7.0", target=TARGET).version == "0.7.0"

    for bundle in (None, other_ca_bundle):
        client, sleeps = _client(server, ca_bundle=bundle)
        with pytest.raises(DownloadError, match="cannot reach") as raised:
            client.fetch_row(version="0.7.0", target=TARGET)
        assert raised.value.transient is False and sleeps == []

    assert server.requests("/dist.json") == 1


def test_ca_bundle_from_the_snapshot_variable_is_used(serve: Serve, ca_bundle: Path) -> None:
    server = serve({"/dist.json": Route(body=_dist(("0.7.0", "ocx.tar.gz", "1" * 64)))})
    client, _ = _client(server, environment={"OCX_INSTALL_CA_BUNDLE": str(ca_bundle)})

    assert client.fetch_row(version="0.7.0", target=TARGET).version == "0.7.0"


def test_missing_or_non_pem_ca_bundle_has_its_own_error(serve: Serve, tmp_path: Path) -> None:
    server = serve({})
    garbage = tmp_path / "garbage.pem"
    garbage.write_text("-----BEGIN CERTIFICATE-----\n!!not base64!!\n-----END CERTIFICATE-----\n")
    empty = tmp_path / "empty.pem"
    empty.write_text("")
    prose = tmp_path / "prose.pem"
    prose.write_text("no certificate here\n")

    for bundle in (tmp_path / "missing.pem", garbage, empty, prose):
        with pytest.raises(CaBundleError, match="OCX_INSTALL_CA_BUNDLE") as raised:
            _client(server, ca_bundle=bundle)
        assert raised.value.path == str(bundle)


@pytest.mark.parametrize(
    "status",
    [pytest.param(408, id="request-timeout"), pytest.param(429, id="too-many"), pytest.param(503, id="unavailable")],
)
def test_server_errors_are_retried_three_times(serve: Serve, ca_bundle: Path, status: int) -> None:
    server = serve({"/dist.json": Route(status=status)})
    client, sleeps = _client(server, ca_bundle=ca_bundle)

    with pytest.raises(DownloadError, match=f"HTTP status {status}") as raised:
        client.fetch_row(version="0.7.0", target=TARGET)

    assert raised.value.status == status and raised.value.transient is True
    assert server.requests("/dist.json") == 3
    assert sleeps == [1.0, 2.0]


def test_client_error_other_than_408_and_429_is_not_retried(serve: Serve, ca_bundle: Path) -> None:
    server = serve({"/dist.json": Route(status=404)})
    client, sleeps = _client(server, ca_bundle=ca_bundle)

    with pytest.raises(DownloadError, match="HTTP status 404"):
        client.fetch_row(version="0.7.0", target=TARGET)

    assert server.requests("/dist.json") == 1
    assert sleeps == []


def test_a_retry_that_succeeds_returns_its_body(serve: Serve, ca_bundle: Path) -> None:
    healthy = Route(body=_dist(("0.7.0", "ocx.tar.gz", "1" * 64)))
    server = serve({"/dist.json": Route(status=503)})

    def heal() -> None:
        server.routes["/dist.json"] = healthy

    client, sleeps = _client(server, ca_bundle=ca_bundle, on_sleep=heal)

    assert client.fetch_row(version="0.7.0", target=TARGET).version == "0.7.0"
    assert server.requests("/dist.json") == 2
    assert sleeps == [1.0]


def test_transport_failure_is_retried_three_times(ca_bundle: Path) -> None:
    connections: list[int] = []
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen()
    port = listener.getsockname()[1]

    def drop() -> None:
        while True:
            try:
                stream, _ = listener.accept()
            except OSError:
                return
            connections.append(1)
            stream.close()

    threading.Thread(target=drop, daemon=True).start()
    resolved = Options(dist_url=f"https://127.0.0.1:{port}/dist.json", ca_bundle=ca_bundle, environment={}).resolve()
    sleeps: list[float] = []

    try:
        with pytest.raises(DownloadError, match="cannot reach") as raised:
            Client(resolved, sleep=sleeps.append).fetch_row(version="0.7.0", target=TARGET)
    finally:
        listener.close()

    assert raised.value.transient is True
    assert len(connections) == 3 and sleeps == [1.0, 2.0]


def test_download_writes_the_archive_when_the_digest_matches(serve: Serve, ca_bundle: Path, tmp_path: Path) -> None:
    server = serve({ARCHIVE: Route(body=PAYLOAD)})
    client, _ = _client(server, ca_bundle=ca_bundle)
    destination = tmp_path / "out"

    client.download(server.url(ARCHIVE), destination, sha256=hashlib.sha256(PAYLOAD).hexdigest())

    assert destination.read_bytes() == PAYLOAD
    assert server.headers[ARCHIVE]["User-Agent"].startswith("ocx-sdk/")


def test_download_with_the_wrong_digest_fails_without_a_retry(serve: Serve, ca_bundle: Path, tmp_path: Path) -> None:
    server = serve({ARCHIVE: Route(body=PAYLOAD)})
    client, sleeps = _client(server, ca_bundle=ca_bundle)
    destination = tmp_path / "out"

    with pytest.raises(ChecksumMismatchError, match="nothing was installed"):
        client.download(server.url(ARCHIVE), destination, sha256="0" * 64)

    assert server.requests(ARCHIVE) == 1 and sleeps == []
    assert not destination.exists()


def test_archive_over_the_cap_is_refused_after_one_request(serve: Serve, ca_bundle: Path, tmp_path: Path) -> None:
    server = serve({ARCHIVE: Route(body=b"x" * 2001)})
    client, sleeps = _client(server, ca_bundle=ca_bundle)
    destination = tmp_path / "out"

    with pytest.raises(ArchiveError, match="larger than the limit of 2000 bytes"):
        client.download(server.url(ARCHIVE), destination, sha256="0" * 64, cap=2000)

    assert server.requests(ARCHIVE) == 1 and sleeps == []
    assert not destination.exists()


def test_manifest_over_one_mebibyte_is_refused(serve: Serve, ca_bundle: Path) -> None:
    server = serve({"/dist.json": Route(body=b" " * (MANIFEST_CAP + 1))})
    client, _ = _client(server, ca_bundle=ca_bundle)

    with pytest.raises(ArchiveError, match="the manifest is larger than the limit"):
        client.fetch_row(version="0.7.0", target=TARGET)

    assert server.requests("/dist.json") == 1


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(b"not json", id="not-json"),
        pytest.param(b'{"schema":2,"latest":null,"latest_next":null,"releases":[]}', id="other-schema"),
    ],
)
def test_malformed_manifest_is_final(serve: Serve, ca_bundle: Path, body: bytes) -> None:
    server = serve({"/dist.json": Route(body=body)})
    client, sleeps = _client(server, ca_bundle=ca_bundle)

    with pytest.raises(ManifestError, match="is not usable"):
        client.fetch_row(version="0.7.0", target=TARGET)

    assert server.requests("/dist.json") == 1 and sleeps == []


def test_fetch_row_selects_the_row_and_applies_the_mirror(serve: Serve, ca_bundle: Path) -> None:
    body = _dist(("0.7.0", "ocx.tar.gz", "a" * 64), ("0.3.0", "old.tar.gz", "b" * 64))
    server = serve({"/dist.json": Route(body=body)})
    client, _ = _client(server, ca_bundle=ca_bundle, mirror_url="https://mirror.invalid/ocx/")

    row = client.fetch_row(version="0.3.0", target=TARGET)

    assert (row.version, row.url, row.sha256) == ("0.3.0", "https://mirror.invalid/ocx/v0.3.0/old.tar.gz", "b" * 64)


def test_digest_named_snapshot_must_hash_to_its_name(serve: Serve, ca_bundle: Path) -> None:
    path = f"/{'0' * 64}.json"
    server = serve({path: Route(body=_dist(("0.7.0", "ocx.tar.gz", "1" * 64)))})
    client, sleeps = _client(server, dist_path=path, ca_bundle=ca_bundle)

    with pytest.raises(ChecksumMismatchError, match="nothing was installed"):
        client.fetch_row(version="0.7.0", target=TARGET)

    assert server.requests(path) == 1 and sleeps == []


@pytest.mark.parametrize(
    "route",
    [
        pytest.param(Route(stall="before_headers"), id="no-answer"),
        pytest.param(Route(body=b"x" * 4096, stall="after_headers"), id="no-body"),
        pytest.param(Route(body=b"x" * 4096, stall="after_bytes", stall_after=1000), id="body-stops-midway"),
    ],
)
def test_every_request_has_a_timeout(serve: Serve, ca_bundle: Path, tmp_path: Path, route: Route) -> None:
    server = serve({ARCHIVE: route})
    client, sleeps = _client(server, ca_bundle=ca_bundle, timeout=SHORT)
    destination = tmp_path / "out"

    with pytest.raises(DownloadError, match="cannot reach") as raised:
        client.download(server.url(ARCHIVE), destination, sha256="0" * 64)

    assert raised.value.transient is True
    assert server.requests(ARCHIVE) == 3 and sleeps == [1.0, 2.0]
    assert not destination.exists()


def test_a_trickling_transfer_ends_at_the_wall_clock_cap_and_is_not_retried(
    serve: Serve, ca_bundle: Path, tmp_path: Path
) -> None:
    server = serve({ARCHIVE: Route(body=b"x" * 4096, stall="trickle")})
    client, sleeps = _client(server, ca_bundle=ca_bundle, total=SHORT)

    with pytest.raises(DownloadError, match="longer than") as raised:
        client.download(server.url(ARCHIVE), tmp_path / "out", sha256="0" * 64)

    assert raised.value.transient is False
    assert server.requests(ARCHIVE) == 1 and sleeps == []


def test_the_wall_clock_cap_is_one_deadline_for_all_attempts(serve: Serve, ca_bundle: Path, tmp_path: Path) -> None:
    server = serve({ARCHIVE: Route(status=503)})
    client, sleeps = _client(server, ca_bundle=ca_bundle, total=SHORT, on_sleep=lambda: time.sleep(SHORT * 2))

    with pytest.raises(DownloadError, match="longer than") as raised:
        client.download(server.url(ARCHIVE), tmp_path / "out", sha256="0" * 64)

    assert raised.value.transient is False
    assert server.requests(ARCHIVE) == 1 and sleeps == [1.0]


def test_the_user_agent_names_the_installed_version(serve: Serve, ca_bundle: Path) -> None:
    server = _manifest_server(serve)
    client, _ = _client(server, ca_bundle=ca_bundle)
    client.fetch_row(version="0.7.0", target=TARGET)
    assert server.headers["/dist.json"]["User-Agent"] == f"ocx-sdk/{importlib.metadata.version('ocx-sdk')}"


def test_the_user_agent_drops_the_version_when_the_package_is_not_installed(
    serve: Serve, ca_bundle: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def missing(name: str) -> str:
        raise importlib.metadata.PackageNotFoundError(name)

    monkeypatch.setattr(importlib.metadata, "version", missing)
    server = _manifest_server(serve)
    client, _ = _client(server, ca_bundle=ca_bundle)
    client.fetch_row(version="0.7.0", target=TARGET)
    assert server.headers["/dist.json"]["User-Agent"] == "ocx-sdk"


def test_an_existing_destination_is_refused_and_left_as_it_was(serve: Serve, ca_bundle: Path, tmp_path: Path) -> None:
    server = serve({ARCHIVE: Route(body=PAYLOAD)})
    client, _ = _client(server, ca_bundle=ca_bundle)
    destination = tmp_path / "out"
    destination.write_bytes(b"precious")

    with pytest.raises(CacheError) as raised:
        client.download(server.url(ARCHIVE), destination, sha256=hashlib.sha256(PAYLOAD).hexdigest())

    assert raised.value.path == destination
    assert destination.read_bytes() == b"precious" and server.requests(ARCHIVE) == 0


def test_a_missing_destination_directory_is_a_cache_error_naming_the_file(
    serve: Serve, ca_bundle: Path, tmp_path: Path
) -> None:
    server = serve({ARCHIVE: Route(body=PAYLOAD)})
    client, _ = _client(server, ca_bundle=ca_bundle)
    destination = tmp_path / "missing" / "out"

    with pytest.raises(CacheError) as raised:
        client.download(server.url(ARCHIVE), destination, sha256=hashlib.sha256(PAYLOAD).hexdigest())

    assert raised.value.path == destination and server.requests(ARCHIVE) == 0


@pytest.mark.skipif(sys.platform == "win32", reason="creating a symlink needs a privilege on Windows")
def test_a_destination_that_is_a_symlink_is_never_written_through(
    serve: Serve, ca_bundle: Path, tmp_path: Path
) -> None:
    server = serve({ARCHIVE: Route(body=PAYLOAD)})
    client, _ = _client(server, ca_bundle=ca_bundle)
    destination = tmp_path / "out"
    destination.symlink_to(tmp_path / "victim")

    with pytest.raises(CacheError):
        client.download(server.url(ARCHIVE), destination, sha256=hashlib.sha256(PAYLOAD).hexdigest())

    assert not (tmp_path / "victim").exists()


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX mode bits")
def test_the_download_is_created_private(serve: Serve, ca_bundle: Path, tmp_path: Path) -> None:
    server = serve({ARCHIVE: Route(body=PAYLOAD)})
    client, _ = _client(server, ca_bundle=ca_bundle)
    destination = tmp_path / "out"
    previous = os.umask(0)
    try:
        client.download(server.url(ARCHIVE), destination, sha256=hashlib.sha256(PAYLOAD).hexdigest())
    finally:
        os.umask(previous)
    assert destination.stat().st_mode & 0o777 == 0o600


def _through(server: TlsServer, ca_bundle: Path, environment: dict[str, str]) -> str:
    """Fetch the manifest with the given snapshot and return the version of the row."""
    client, _ = _client(server, ca_bundle=ca_bundle, environment=environment)
    return client.fetch_row(version="0.7.0", target=TARGET).version


def _manifest_server(serve: Serve) -> TlsServer:
    return serve({"/dist.json": Route(body=_dist(("0.7.0", "ocx.tar.gz", "1" * 64)))})


def test_https_proxy_routes_through_the_proxy(
    serve: Serve, ca_bundle: Path, start_proxy: Callable[[], ConnectProxy]
) -> None:
    server = _manifest_server(serve)
    proxy = start_proxy()

    assert _through(server, ca_bundle, {"HTTPS_PROXY": proxy.url}) == "0.7.0"

    assert proxy.tunnels == [f"127.0.0.1:{server.port}"]
    assert server.headers["/dist.json"]["Host"] == f"127.0.0.1:{server.port}"


def test_proxy_value_without_a_scheme_is_an_http_proxy(
    serve: Serve, ca_bundle: Path, start_proxy: Callable[[], ConnectProxy]
) -> None:
    server = _manifest_server(serve)
    proxy = start_proxy()

    assert _through(server, ca_bundle, {"https_proxy": f"127.0.0.1:{proxy.port}"}) == "0.7.0"

    assert len(proxy.tunnels) == 1


def test_proxy_credentials_go_to_the_proxy_only(
    serve: Serve, ca_bundle: Path, start_proxy: Callable[[], ConnectProxy]
) -> None:
    server = _manifest_server(serve)
    proxy = start_proxy()
    credentials = base64.b64encode(b"alice:p@ss").decode()

    assert _through(server, ca_bundle, {"HTTPS_PROXY": proxy.url.replace("//", "//alice:p%40ss@")}) == "0.7.0"

    assert proxy.headers[0]["Proxy-Authorization"] == f"Basic {credentials}"
    assert "Proxy-Authorization" not in server.headers["/dist.json"]


def test_lower_case_proxy_wins_and_https_beats_all(
    serve: Serve, ca_bundle: Path, start_proxy: Callable[[], ConnectProxy]
) -> None:
    server = _manifest_server(serve)
    lower, upper, everything = start_proxy(), start_proxy(), start_proxy()

    _through(server, ca_bundle, {"https_proxy": lower.url, "HTTPS_PROXY": upper.url, "ALL_PROXY": everything.url})
    assert [len(p.tunnels) for p in (lower, upper, everything)] == [1, 0, 0]

    _through(server, ca_bundle, {"HTTPS_PROXY": upper.url, "ALL_PROXY": everything.url})
    assert [len(p.tunnels) for p in (lower, upper, everything)] == [1, 1, 0]


def test_all_proxy_applies_when_https_proxy_is_unset(
    serve: Serve, ca_bundle: Path, start_proxy: Callable[[], ConnectProxy]
) -> None:
    server = _manifest_server(serve)
    proxy = start_proxy()

    _through(server, ca_bundle, {"all_proxy": proxy.url, "HTTPS_PROXY": "  "})

    assert len(proxy.tunnels) == 1


def test_http_proxy_is_not_read(serve: Serve, ca_bundle: Path, start_proxy: Callable[[], ConnectProxy]) -> None:
    server = _manifest_server(serve)
    proxy = start_proxy()

    _through(server, ca_bundle, {"HTTP_PROXY": proxy.url, "http_proxy": proxy.url})

    assert proxy.tunnels == []


def test_process_environment_is_not_read(
    serve: Serve, ca_bundle: Path, start_proxy: Callable[[], ConnectProxy], monkeypatch: pytest.MonkeyPatch
) -> None:
    server = _manifest_server(serve)
    ignored, used = start_proxy(), start_proxy()
    monkeypatch.setenv("HTTPS_PROXY", ignored.url)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")

    _through(server, ca_bundle, {"HTTPS_PROXY": used.url})
    _through(server, ca_bundle, {})

    assert (ignored.tunnels, len(used.tunnels)) == ([], 1)


@pytest.mark.parametrize(
    "no_proxy",
    [
        pytest.param("127.0.0.1", id="exact-host"),
        pytest.param("other.invalid, 127.0.0.1:443", id="list-and-port"),
        pytest.param("*", id="star"),
    ],
)
def test_no_proxy_entries_bypass_the_proxy(
    serve: Serve, ca_bundle: Path, start_proxy: Callable[[], ConnectProxy], no_proxy: str
) -> None:
    server = _manifest_server(serve)
    proxy = start_proxy()

    _through(server, ca_bundle, {"HTTPS_PROXY": proxy.url, "NO_PROXY": no_proxy})

    assert proxy.tunnels == []


def test_redirect_is_tunnelled_through_the_proxy_again(
    serve: Serve, ca_bundle: Path, start_proxy: Callable[[], ConnectProxy]
) -> None:
    server = serve({"/dist.json": Route(status=302, location="/moved.json")})
    server.routes["/moved.json"] = Route(body=_dist(("0.7.0", "ocx.tar.gz", "1" * 64)))
    proxy = start_proxy()

    _through(server, ca_bundle, {"https_proxy": proxy.url})

    assert proxy.tunnels == [f"127.0.0.1:{server.port}"] * 2


def test_no_proxy_matches_suffixes_only_on_label_boundaries() -> None:
    entries = no_proxy_entries({"NO_PROXY": ".a.invalid, B.invalid:443, *.c.invalid, ,."})

    assert entries == [".a.invalid", "b.invalid:443", "*.c.invalid", "."]
    assert bypassed(entries, "x.a.invalid") and bypassed(entries, "a.invalid")
    assert bypassed(entries, "b.invalid") and bypassed(entries, "X.C.invalid")
    assert not bypassed(entries, "xb.invalid") and not bypassed(entries, "other.invalid")
    assert no_proxy_entries({"no_proxy": "lower.invalid", "NO_PROXY": "upper.invalid"}) == ["lower.invalid"]
    assert no_proxy_entries({}) == []


def test_proxy_variable_precedence_is_lower_case_first_and_https_before_all() -> None:
    every = {
        "https_proxy": "http://https-lower:1",
        "HTTPS_PROXY": "http://https-upper:1",
        "all_proxy": "http://all-lower:1",
        "ALL_PROXY": "http://all-upper:1",
    }
    names = list(every)

    for kept, expected in zip(range(4), names, strict=True):
        assert proxy_setting({name: every[name] for name in names[kept:]}) == (expected, every[expected])
    assert proxy_setting({"HTTP_PROXY": "http://p:1", "http_proxy": "http://p:1", "PATH": "/bin"}) is None


@pytest.mark.parametrize("scheme", ["socks", "socks4", "socks5"])
def test_unsupported_proxy_scheme_is_refused_naming_the_variable(serve: Serve, ca_bundle: Path, scheme: str) -> None:
    server = _manifest_server(serve)

    with pytest.raises(DownloadError, match="ALL_PROXY is not a usable proxy") as raised:
        _client(server, ca_bundle=ca_bundle, environment={"ALL_PROXY": f"{scheme}://alice:hunter2@127.0.0.1:1080"})

    assert raised.value.variable == "ALL_PROXY"
    assert "hunter2" not in f"{raised.value} {raised.value!r}"
    assert server.requests("/dist.json") == 0


@pytest.mark.parametrize(
    "value",
    ["http://alice:hunter2@[bad", "http://alice:hunter2@host:notaport", "http://", "http://alice:hunter2@host:"],
)
def test_unparsable_proxy_is_reported_without_credentials(serve: Serve, ca_bundle: Path, value: str) -> None:
    server = _manifest_server(serve)

    with pytest.raises(DownloadError, match="HTTPS_PROXY is not a usable proxy") as raised:
        _client(server, ca_bundle=ca_bundle, environment={"HTTPS_PROXY": value})

    text = f"{raised.value} {raised.value!r}"
    assert "hunter2" not in text and "alice" not in text and raised.value.__cause__ is None


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("http://[::1]:3128", "[::1]:3128"),
        ("http://[::1]", "[::1]:80"),
        ("proxy.invalid", "proxy.invalid:80"),
        ("http://alice:hunter2@Proxy.invalid:8080", "proxy.invalid:8080"),
    ],
)
def test_the_proxy_address_is_rebuilt_from_its_host_and_port(value: str, expected: str) -> None:
    handler = _proxy_handler({"HTTPS_PROXY": value})

    assert handler is not None and handler._hostport == expected  # pyright: ignore[reportPrivateUsage, reportAttributeAccessIssue]


def test_a_refused_connect_with_a_client_error_status_is_final(
    serve: Serve, ca_bundle: Path, start_proxy: Callable[..., ConnectProxy]
) -> None:
    proxy = start_proxy(refuse=407)
    client, sleeps = _client(_manifest_server(serve), ca_bundle=ca_bundle, environment={"HTTPS_PROXY": proxy.url})

    with pytest.raises(DownloadError, match="407") as raised:
        client.fetch_row(version="0.7.0", target=TARGET)

    assert raised.value.transient is False
    assert len(proxy.tunnels) == 1 and sleeps == []


@pytest.mark.parametrize("status", [408, 429, 502, 503])
def test_a_refused_connect_with_a_retryable_status_is_tried_three_times(
    serve: Serve, ca_bundle: Path, start_proxy: Callable[..., ConnectProxy], status: int
) -> None:
    proxy = start_proxy(refuse=status)
    client, sleeps = _client(_manifest_server(serve), ca_bundle=ca_bundle, environment={"HTTPS_PROXY": proxy.url})

    with pytest.raises(DownloadError, match=str(status)) as raised:
        client.fetch_row(version="0.7.0", target=TARGET)

    assert raised.value.transient is True
    assert len(proxy.tunnels) == 3 and sleeps == [1.0, 2.0]
