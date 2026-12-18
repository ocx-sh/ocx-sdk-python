"""`Found.into_ocx`: the handshake already run is reused, and the CA bundle a download trusted reaches the child."""

from __future__ import annotations

import ast
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from _fakes import Release, Server, needs_posix_script, options, publish, script_source, write_script

from ocx_sdk._generated import OcxError
from ocx_sdk.bootstrap import TESTED_OCX, Found, Options, Source, discover, ensure

Serve = Callable[[dict[str, Any]], Server]

DIST = "/dist.json"


def seen_by_the_child(found: Found, log: Path) -> str:
    """Run one command through `found.into_ocx()` and return the `OCX_EXTRA_CA_CERTS` its process saw, as a repr.

    The fake answers every command with a version document, which `about` cannot decode: the run still happened.
    """
    with pytest.raises(OcxError):
        found.into_ocx().about()
    return log.read_text().splitlines()[-1]


@needs_posix_script
def test_into_ocx_reuses_the_handshake(serve: Serve, ca_bundle: Path, tmp_path: Path) -> None:
    server = serve({})
    calls = tmp_path / "calls.log"
    publish(server, [Release(TESTED_OCX, script_source(TESTED_OCX, calls=calls))])
    found = ensure(options(tmp_path / "cache", dist_url=server.url(DIST), ca_bundle=ca_bundle))
    runs = len(calls.read_text().splitlines())

    handshake = found.into_ocx().handshake()

    assert handshake.version == TESTED_OCX
    assert len(calls.read_text().splitlines()) == runs


@needs_posix_script
def test_ca_bundle_reaches_the_child_unless_the_caller_set_one(
    serve: Serve, ca_bundle: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    server = serve({})
    log = tmp_path / "ca.log"
    publish(server, [Release(TESTED_OCX, script_source(TESTED_OCX, extra_ca=log))])
    monkeypatch.delenv("OCX_EXTRA_CA_CERTS", raising=False)

    found = ensure(options(tmp_path / "cache", dist_url=server.url(DIST), ca_bundle=ca_bundle))
    assert found.source is Source.DOWNLOAD
    assert seen_by_the_child(found, log) == repr(str(ca_bundle))

    # The process has no such variable; only the snapshot names it, so the snapshot alone stops the hand-off.
    caller = {"PATH": "", "OCX_EXTRA_CA_CERTS": "/the/callers.pem"}
    forced = ensure(options(tmp_path / "cache2", caller, dist_url=server.url(DIST), ca_bundle=ca_bundle))
    assert forced.source is Source.DOWNLOAD
    assert seen_by_the_child(forced, log) == "None"


@needs_posix_script
def test_a_relative_ca_bundle_is_made_absolute_for_the_child(
    serve: Serve, ca_bundle: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    server = serve({})
    log = tmp_path / "ca.log"
    publish(server, [Release(TESTED_OCX, script_source(TESTED_OCX, extra_ca=log))])
    relative = Path(os.path.relpath(ca_bundle, tmp_path))
    monkeypatch.chdir(tmp_path)

    found = ensure(options(tmp_path / "cache", dist_url=server.url(DIST), ca_bundle=relative))

    seen = Path(ast.literal_eval(seen_by_the_child(found, log)))
    assert seen.is_absolute()
    assert seen.samefile(ca_bundle)


@needs_posix_script
def test_a_binary_that_was_not_downloaded_gets_no_ca_bundle(serve: Serve, ca_bundle: Path, tmp_path: Path) -> None:
    log = tmp_path / "ca.log"
    write_script(tmp_path / "bin" / "ocx", "0.7.1", extra_ca=log)
    environment = {"PATH": str(tmp_path / "bin")}

    found = ensure(options(tmp_path / "cache", environment, ca_bundle=ca_bundle))

    assert found.source is Source.PATH
    assert seen_by_the_child(found, log) == "None"


@needs_posix_script
def test_a_download_without_a_ca_bundle_gives_the_child_none(
    serve: Serve, ca_bundle: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    server = serve({})
    log = tmp_path / "ca.log"
    publish(server, [Release(TESTED_OCX, script_source(TESTED_OCX, extra_ca=log))])
    monkeypatch.setenv("SSL_CERT_FILE", str(ca_bundle))

    found = ensure(options(tmp_path / "cache", dist_url=server.url(DIST)))

    assert (found.source, seen_by_the_child(found, log)) == (Source.DOWNLOAD, "None")


@needs_posix_script
def test_found_from_discover_has_no_ca_bundle_whatever_the_options_say(tmp_path: Path, ca_bundle: Path) -> None:
    log = tmp_path / "ca.log"
    pin = write_script(tmp_path / "ocx", "0.7.0", extra_ca=log)
    opts = Options(cache_dir=tmp_path / "cache", ca_bundle=ca_bundle, environment={"OCX_BINARY_PIN": str(pin)})

    assert seen_by_the_child(discover(opts), log) == "None"
