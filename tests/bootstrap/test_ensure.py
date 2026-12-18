"""`bootstrap.ensure`: discovery first, then a verified download into the cache, against a local TLS server.

The release archive holds a fake `ocx` (a script that prints a version document), so every test runs without a real
`ocx`. The server and the CA bundle come from the fixtures of `conftest.py`.
"""

from __future__ import annotations

import dataclasses
import os
import shutil
import threading
import time
import tomllib
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from _fakes import (
    Release,
    Server,
    matching_contract,
    needs_posix_script,
    options,
    publish,
    record_source,
    respond,
    script_source,
    write_script,
)

from ocx_sdk import bootstrap
from ocx_sdk._generated import OcxError
from ocx_sdk._provision.cache import Cache, Installed
from ocx_sdk._provision.errors import (
    ArchiveError,
    BootstrapError,
    CaBundleError,
    CacheError,
    ChecksumMismatchError,
    DownloadError,
    IncompatibleError,
    InsecureUrlError,
    ManifestError,
)
from ocx_sdk._provision.target import host
from ocx_sdk.bootstrap import TESTED_OCX, Channel, Found, Options, PinRejectedError, Source, ensure

Serve = Callable[[dict[str, Any]], Server]

DIST = "/dist.json"


def entries(cache: Path) -> list[str]:
    """The names directly below the version directory of the cache."""
    return sorted(os.listdir(Cache(cache).versions_dir()))


@needs_posix_script
def test_ensure_returns_a_discovered_binary_without_a_connection(serve: Serve, ca_bundle: Path, tmp_path: Path) -> None:
    server = serve({})
    publish(server, [Release(TESTED_OCX)])
    write_script(tmp_path / "bin" / "ocx", "0.7.1")

    found = ensure(
        options(tmp_path / "cache", {"PATH": str(tmp_path / "bin")}, dist_url=server.url(DIST), ca_bundle=ca_bundle)
    )

    assert (found.source, found.version) == (Source.PATH, "0.7.1")
    assert server.requests(DIST) == 0


@needs_posix_script
@pytest.mark.parametrize(
    ("fields", "environment", "expected"),
    [
        pytest.param({"version": "0.7.2"}, {}, "0.7.2", id="explicit-version"),
        pytest.param({}, {"OCX_INSTALL_VERSION": "0.7.2"}, "0.7.2", id="version-variable"),
        pytest.param({"version": "0.7.2", "channel": Channel.NEXT}, {}, "0.7.2", id="explicit-beats-channel"),
        pytest.param({"channel": Channel.STABLE}, {}, "0.7.5", id="stable-channel-latest"),
        pytest.param({"channel": Channel.NEXT}, {}, "0.8.0", id="next-channel-latest"),
        pytest.param({}, {}, TESTED_OCX, id="tested-version"),
    ],
)
def test_download_version_is_explicit_then_channel_then_tested(
    serve: Serve,
    ca_bundle: Path,
    tmp_path: Path,
    fields: dict[str, Any],
    environment: dict[str, str],
    expected: str,
) -> None:
    server = serve({})
    versions = [TESTED_OCX, "0.7.2", "0.7.5", "0.8.0"]
    publish(server, [Release(version) for version in versions], latest="0.7.5", latest_next="0.8.0")

    found = ensure(
        options(
            tmp_path / "cache",
            {"PATH": "", **environment},
            dist_url=server.url(DIST),
            ca_bundle=ca_bundle,
            **fields,
        )
    )

    assert (found.source, found.version) == (Source.DOWNLOAD, expected)
    assert [server.requests(f"/v{version}/ocx.tar.gz") for version in versions] == [
        int(version == expected) for version in versions
    ]


@needs_posix_script
def test_ensure_downloads_and_caches(serve: Serve, ca_bundle: Path, tmp_path: Path) -> None:
    server = serve({})
    publish(server, [Release(TESTED_OCX)])
    opts = options(tmp_path / "cache", dist_url=server.url(DIST), ca_bundle=ca_bundle)

    first = ensure(opts)
    second = ensure(opts)

    assert (first.source, first.version) == (Source.DOWNLOAD, TESTED_OCX)
    assert tmp_path / "cache" in first.path.parents
    assert (first.path.parent / "source.json").is_file()
    assert (second.source, second.path) == (Source.CACHE, first.path)
    assert server.requests(DIST) == 1
    assert server.requests(f"/v{TESTED_OCX}/ocx.tar.gz") == 1


def test_checksum_mismatch_installs_nothing(serve: Serve, ca_bundle: Path, tmp_path: Path) -> None:
    server = serve({})
    publish(server, [Release(TESTED_OCX, sha256="0" * 64)])
    archive = server.url(f"/v{TESTED_OCX}/ocx.tar.gz")

    with pytest.raises(ChecksumMismatchError, match="nothing was installed") as raised:
        ensure(options(tmp_path / "cache", dist_url=server.url(DIST), ca_bundle=ca_bundle))

    assert raised.value.url == archive
    assert entries(tmp_path / "cache") == []


@needs_posix_script
def test_force_installs_beside_the_old_entry(serve: Serve, ca_bundle: Path, tmp_path: Path) -> None:
    server = serve({})
    publish(server, [Release(TESTED_OCX)])
    opts = options(tmp_path / "cache", dist_url=server.url(DIST), ca_bundle=ca_bundle)
    old = ensure(opts)
    replacement = script_source(TESTED_OCX, calls=tmp_path / "replacement.log")
    publish(server, [Release(TESTED_OCX, replacement)])

    kept = ensure(opts)
    forced = ensure(options(tmp_path / "cache", dist_url=server.url(DIST), ca_bundle=ca_bundle, force=True))

    assert (kept.source, kept.path) == (Source.CACHE, old.path)
    assert (forced.source, forced.path) == (Source.DOWNLOAD, old.path)
    assert forced.path.read_text() == replacement
    assert entries(tmp_path / "cache") == [TESTED_OCX]


@needs_posix_script
def test_force_variable_installs_even_when_a_binary_is_on_path(serve: Serve, ca_bundle: Path, tmp_path: Path) -> None:
    server = serve({})
    publish(server, [Release(TESTED_OCX)])
    write_script(tmp_path / "bin" / "ocx", "0.7.1")
    environment = {"PATH": str(tmp_path / "bin"), "OCX_INSTALL_FORCE": "1"}

    found = ensure(options(tmp_path / "cache", environment, dist_url=server.url(DIST), ca_bundle=ca_bundle))

    assert (found.source, found.version) == (Source.DOWNLOAD, TESTED_OCX)


@needs_posix_script
def test_concurrent_ensure_shares_one_install(serve: Serve, ca_bundle: Path, tmp_path: Path) -> None:
    threads = 6
    server = serve({})
    publish(server, [Release(TESTED_OCX)])
    opts = options(tmp_path / "cache", dist_url=server.url(DIST), ca_bundle=ca_bundle)
    start = threading.Barrier(threads, timeout=30)

    def run(_: int) -> Found:
        start.wait()
        return ensure(opts)

    with ThreadPoolExecutor(threads) as pool:
        found = list(pool.map(run, range(threads)))

    sources = [each.source for each in found]
    assert {each.path for each in found} == {found[0].path}
    # Without a lock every caller may fetch the archive, but only one rename places an entry; the rest adopt it.
    assert (sources.count(Source.DOWNLOAD), sources.count(Source.CACHE)) == (1, threads - 1)
    assert entries(tmp_path / "cache") == [TESTED_OCX]


@needs_posix_script
def test_ensure_never_downloads_past_a_bad_pin(serve: Serve, ca_bundle: Path, tmp_path: Path) -> None:
    server = serve({})
    publish(server, [Release(TESTED_OCX)])
    pin = write_script(tmp_path / "pin" / "ocx", "0.8.0")

    with pytest.raises(PinRejectedError, match=r"0\.8\.0"):
        ensure(
            options(
                tmp_path / "cache",
                {"OCX_BINARY_PIN": str(pin), "PATH": ""},
                dist_url=server.url(DIST),
                ca_bundle=ca_bundle,
                min_version="0.9.0",
            )
        )

    assert server.requests(DIST) == 0


@needs_posix_script
def test_a_download_without_a_ca_bundle_uses_the_platform_trust_store(
    serve: Serve, ca_bundle: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    server = serve({})
    publish(server, [Release(TESTED_OCX)])
    monkeypatch.setenv("SSL_CERT_FILE", str(ca_bundle))

    found = ensure(options(tmp_path / "cache", dist_url=server.url(DIST)))

    assert found.source is Source.DOWNLOAD


@needs_posix_script
def test_ensure_sweeps_leftover_staging_older_than_an_hour_and_keeps_younger_ones(
    serve: Serve, ca_bundle: Path, tmp_path: Path
) -> None:
    server = serve({})
    publish(server, [Release(TESTED_OCX)])
    opts = options(tmp_path / "cache", dist_url=server.url(DIST), ca_bundle=ca_bundle)
    ensure(opts)
    versions = Cache(tmp_path / "cache").versions_dir()
    old, young = versions / ".tmp-old", versions / ".trash-young"
    old.mkdir()
    young.mkdir()
    hours_ago = time.time() - 2 * 3600
    os.utime(old, (hours_ago, hours_ago))

    ensure(dataclasses.replace(opts, force=True))

    assert not old.exists()
    assert young.is_dir()


@needs_posix_script
def test_a_call_that_finds_a_binary_never_touches_the_cache_root(tmp_path: Path) -> None:
    pin = write_script(tmp_path / "pin" / "ocx", "0.7.0")

    found = ensure(options(tmp_path / "cache", {"OCX_BINARY_PIN": str(pin), "PATH": ""}))

    assert found.source is Source.PIN
    assert not (tmp_path / "cache").exists()


def test_a_version_that_is_not_a_name_is_refused_before_any_connection(
    serve: Serve, ca_bundle: Path, tmp_path: Path
) -> None:
    server = serve({})
    publish(server, [Release(TESTED_OCX)])

    with pytest.raises(CacheError, match="is not a version name"):
        ensure(options(tmp_path / "cache", dist_url=server.url(DIST), ca_bundle=ca_bundle, version="../escape"))

    assert server.requests(DIST) == 0


def test_an_unknown_cache_directory_is_named_with_the_way_to_set_one(serve: Serve, ca_bundle: Path) -> None:
    server = serve({})
    publish(server, [Release(TESTED_OCX)])

    with pytest.raises(CacheError, match=r"Options\.cache_dir"):
        ensure(Options(dist_url=server.url(DIST), ca_bundle=ca_bundle, environment={"PATH": ""}))

    assert server.requests(DIST) == 0


def unsupported() -> str:
    raise ManifestError.unsupported_platform("Plan9", "mips")


def test_a_host_without_a_release_target_has_no_download(
    serve: Serve, ca_bundle: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    server = serve({})
    publish(server, [Release(TESTED_OCX)])
    monkeypatch.setattr(bootstrap, "host", unsupported)

    with pytest.raises(ManifestError, match="no ocx release exists for Plan9"):
        ensure(options(tmp_path / "cache", dist_url=server.url(DIST), ca_bundle=ca_bundle))

    assert server.requests(DIST) == 0


@needs_posix_script
def test_a_downloaded_binary_with_another_contract_is_incompatible(
    serve: Serve, ca_bundle: Path, tmp_path: Path
) -> None:
    server = serve({})
    contract = {**matching_contract(), "errors": matching_contract()["errors"] + 1}
    publish(server, [Release(TESTED_OCX, script_source(TESTED_OCX, contract))])

    with pytest.raises(IncompatibleError, match="its contract differs") as raised:
        ensure(options(tmp_path / "cache", dist_url=server.url(DIST), ca_bundle=ca_bundle))

    assert tmp_path / "cache" in raised.value.path.parents


@needs_posix_script
def test_a_downloaded_binary_that_reports_another_version_is_incompatible(
    serve: Serve, ca_bundle: Path, tmp_path: Path
) -> None:
    server = serve({})
    publish(server, [Release(TESTED_OCX, script_source("0.9.9"))])

    with pytest.raises(IncompatibleError, match=r"0\.9\.9 is not the requested 0\.7\.0"):
        ensure(options(tmp_path / "cache", dist_url=server.url(DIST), ca_bundle=ca_bundle))


type Case = tuple[Options, type[BootstrapError], str, str]
"""The options of a failing call, the error it raises, a text that locates the failure and one that says what to do."""


def _case_http_manifest(serve: Serve, ca_bundle: Path, tmp_path: Path) -> Case:
    url = "http://dist.invalid/dist.json"
    return (
        Options(dist_url=url, cache_dir=tmp_path, environment={"PATH": ""}),
        InsecureUrlError,
        url,
        "use an https URL",
    )


def _case_credentials(serve: Serve, ca_bundle: Path, tmp_path: Path) -> Case:
    url = "https://user:hunter2@dist.invalid/dist.json"
    opts = Options(dist_url=url, cache_dir=tmp_path, environment={"PATH": ""})
    return opts, InsecureUrlError, "https://dist.invalid/dist.json", "remove them from the URL"


def _case_manifest_404(serve: Serve, ca_bundle: Path, tmp_path: Path) -> Case:
    server = serve({})
    opts = options(tmp_path / "cache", dist_url=server.url(DIST), ca_bundle=ca_bundle)
    return opts, DownloadError, server.url(DIST), "check the URL"


def _case_missing_ca_bundle(serve: Serve, ca_bundle: Path, tmp_path: Path) -> Case:
    server = serve({})
    missing = tmp_path / "missing.pem"
    opts = options(tmp_path / "cache", dist_url=server.url(DIST), ca_bundle=missing)
    return opts, CaBundleError, str(missing), "fix the file"


def _case_manifest_without_the_row(serve: Serve, ca_bundle: Path, tmp_path: Path) -> Case:
    server = serve({})
    publish(server, [Release("0.7.2")])
    opts = options(tmp_path / "cache", dist_url=server.url(DIST), ca_bundle=ca_bundle)
    return opts, ManifestError, server.url(DIST), "name another version"


def _case_manifest_not_an_object(serve: Serve, ca_bundle: Path, tmp_path: Path) -> Case:
    server = serve({})
    respond(server, DIST, b"[]")
    opts = options(tmp_path / "cache", dist_url=server.url(DIST), ca_bundle=ca_bundle)
    return opts, ManifestError, server.url(DIST), "check the dist URL"


def _case_archive_404(serve: Serve, ca_bundle: Path, tmp_path: Path) -> Case:
    server = serve({})
    publish(server, [Release(TESTED_OCX)])
    del server.routes[f"/v{TESTED_OCX}/ocx.tar.gz"]
    opts = options(tmp_path / "cache", dist_url=server.url(DIST), ca_bundle=ca_bundle)
    return opts, DownloadError, server.url(f"/v{TESTED_OCX}/ocx.tar.gz"), "check the URL"


def _case_checksum_mismatch(serve: Serve, ca_bundle: Path, tmp_path: Path) -> Case:
    server = serve({})
    publish(server, [Release(TESTED_OCX, sha256="0" * 64)])
    opts = options(tmp_path / "cache", dist_url=server.url(DIST), ca_bundle=ca_bundle)
    return opts, ChecksumMismatchError, server.url(f"/v{TESTED_OCX}/ocx.tar.gz"), "retry or check the mirror"


def _case_archive_is_not_an_archive(serve: Serve, ca_bundle: Path, tmp_path: Path) -> Case:
    server = serve({})
    publish(server, [Release(TESTED_OCX, archive=b"not a tar")])
    opts = options(tmp_path / "cache", dist_url=server.url(DIST), ca_bundle=ca_bundle)
    return opts, ArchiveError, server.url(f"/v{TESTED_OCX}/ocx.tar.gz"), "check the download source"


def _case_cache_root_is_a_file(serve: Serve, ca_bundle: Path, tmp_path: Path) -> Case:
    server = serve({})
    publish(server, [Release(TESTED_OCX)])
    root = tmp_path / "root"
    root.write_text("")
    opts = options(root, dist_url=server.url(DIST), ca_bundle=ca_bundle)
    return opts, CacheError, str(root), "name another directory"


def _case_binary_with_another_contract(serve: Serve, ca_bundle: Path, tmp_path: Path) -> Case:
    server = serve({})
    contract = {**matching_contract(), "errors": matching_contract()["errors"] + 1}
    publish(server, [Release(TESTED_OCX, script_source(TESTED_OCX, contract))])
    opts = options(tmp_path / "cache", dist_url=server.url(DIST), ca_bundle=ca_bundle)
    return opts, IncompatibleError, str(tmp_path / "cache"), "install an ocx release this SDK supports"


@pytest.mark.parametrize(
    "case",
    [
        pytest.param(_case_http_manifest, id="http-manifest-url"),
        pytest.param(_case_credentials, id="credentials-in-the-manifest-url"),
        pytest.param(_case_manifest_404, id="manifest-answers-404"),
        pytest.param(_case_missing_ca_bundle, id="ca-bundle-missing"),
        pytest.param(_case_manifest_without_the_row, id="manifest-without-the-row"),
        pytest.param(_case_manifest_not_an_object, id="manifest-not-an-object"),
        pytest.param(_case_archive_404, id="archive-answers-404"),
        pytest.param(_case_checksum_mismatch, id="checksum-mismatch"),
        pytest.param(_case_archive_is_not_an_archive, id="archive-is-not-an-archive"),
        pytest.param(_case_cache_root_is_a_file, id="cache-root-is-a-file"),
        pytest.param(_case_binary_with_another_contract, id="binary-with-another-contract"),
    ],
)
def test_every_error_names_its_url_or_path_and_a_next_action(
    serve: Serve, ca_bundle: Path, tmp_path: Path, case: Callable[[Serve, Path, Path], Case]
) -> None:
    opts, error, location, action = case(serve, ca_bundle, tmp_path)

    with pytest.raises(error) as raised:
        ensure(opts)

    message = str(raised.value)
    assert (location in message, action in message, "hunter2" in message) == (True, True, False), message


def _forcing(server: Server, ca_bundle: Path, cache: Path) -> Options:
    """The options of a caller that forces a download of the tested version."""
    return options(cache, dist_url=server.url(DIST), ca_bundle=ca_bundle, version=TESTED_OCX, force=True)


def _download(opts: Options, after_install: Callable[[Installed], None]) -> Found:
    """`ensure`'s download with a hook between an install and its acceptance, where a second installer acts."""
    return bootstrap._download(opts.resolve(), after_install)


@needs_posix_script
def test_an_entry_a_second_installer_moves_aside_after_the_rename_is_adopted_again(
    serve: Serve, ca_bundle: Path, tmp_path: Path
) -> None:
    server = serve({})
    publish(server, [Release(TESTED_OCX)])
    rounds: list[Installed] = []

    def once(installed: Installed) -> None:
        rounds.append(installed)
        if len(rounds) == 1:
            shutil.rmtree(installed.entry)

    found = _download(_forcing(server, ca_bundle, tmp_path / "cache"), once)

    assert (found.source, found.path.is_file(), len(rounds)) == (Source.DOWNLOAD, True, 2)
    assert found.into_ocx().handshake().version == TESTED_OCX


@needs_posix_script
def test_an_entry_replaced_by_another_installer_is_not_reported_as_incompatible(
    serve: Serve, ca_bundle: Path, tmp_path: Path
) -> None:
    server = serve({})
    publish(server, [Release(TESTED_OCX)])
    replaced: list[Installed] = []

    def swap(installed: Installed) -> None:
        if replaced:
            return
        replaced.append(installed)
        installed.entry.rename(tmp_path / "aside")
        installed.entry.mkdir()
        # The new directory has a source record too, so only its identity tells it from this call's entry.
        shutil.copy(tmp_path / "aside" / "source.json", installed.entry / "source.json")
        installed.binary.write_text("#!/usr/bin/env python3\nprint('not-json')\n")
        installed.binary.chmod(0o755)

    found = _download(_forcing(server, ca_bundle, tmp_path / "cache"), swap)

    assert found.source is Source.DOWNLOAD
    assert found.into_ocx().handshake().version == TESTED_OCX


@needs_posix_script
@pytest.mark.parametrize("lost", ["ocx", "source.json"])
def test_an_entry_that_lost_a_file_to_another_installer_is_installed_again(
    serve: Serve, ca_bundle: Path, tmp_path: Path, lost: str
) -> None:
    server = serve({})
    publish(server, [Release(TESTED_OCX)])
    rounds: list[Installed] = []

    def lose(installed: Installed) -> None:
        rounds.append(installed)
        if len(rounds) == 1:
            # Without its record the entry still runs, so the binary answers wrongly for the first round to fail.
            installed.binary.write_text("#!/usr/bin/env python3\nprint('not-json')\n")
            (installed.entry / lost).unlink()

    found = _download(_forcing(server, ca_bundle, tmp_path / "cache"), lose)

    assert (found.source, len(rounds)) == (Source.DOWNLOAD, 2)
    assert found.into_ocx().handshake().version == TESTED_OCX


@needs_posix_script
def test_an_entry_that_keeps_vanishing_ends_in_a_cache_error_after_three_rounds(
    serve: Serve, ca_bundle: Path, tmp_path: Path
) -> None:
    server = serve({})
    publish(server, [Release(TESTED_OCX)])
    rounds: list[Installed] = []

    def always(installed: Installed) -> None:
        rounds.append(installed)
        shutil.rmtree(installed.entry)

    with pytest.raises(CacheError) as raised:
        _download(_forcing(server, ca_bundle, tmp_path / "cache"), always)

    message = str(raised.value)
    assert len(rounds) == 3
    assert "the cache entry kept changing while it was checked (last handshake: " in message
    assert "retry the call. If it keeps happening, another process is rewriting the entry" in message
    assert message.endswith("fix it, or name another directory with `Options.cache_dir`")
    assert raised.value.path == rounds[0].entry


@needs_posix_script
def test_a_forcing_caller_adopts_a_valid_replacement_instead_of_forcing_again(
    serve: Serve, ca_bundle: Path, tmp_path: Path
) -> None:
    server = serve({})
    publish(server, [Release(TESTED_OCX)])
    ran = tmp_path / "ran"
    seen: list[tuple[int, int]] = []

    def replace(installed: Installed) -> None:
        if seen:
            return
        installed.entry.rename(tmp_path / "aside")
        installed.entry.mkdir()
        # The replacement answers wrongly on its first run only, so the first handshake of this call fails on it.
        write_script(installed.binary, TESTED_OCX, garbage_once=ran)
        record_source(installed.binary)
        seen.append((installed.entry.stat().st_ino, installed.binary.stat().st_ino))

    found = _download(_forcing(server, ca_bundle, tmp_path / "cache"), replace)

    entry = Cache(tmp_path / "cache").entry(TESTED_OCX, host())
    assert found.source is Source.CACHE
    assert [(entry.stat().st_ino, found.path.stat().st_ino)] == seen
    assert "not-json" in found.path.read_text()
    assert ran.exists()


@needs_posix_script
def test_a_binary_that_answers_wrongly_in_the_directory_this_call_placed_stays_refused(
    serve: Serve, ca_bundle: Path, tmp_path: Path
) -> None:
    server = serve({})
    contract = {**matching_contract(), "errors": matching_contract()["errors"] + 1}
    publish(server, [Release(TESTED_OCX, script_source(TESTED_OCX, contract))])
    rounds: list[Installed] = []

    with pytest.raises(IncompatibleError, match="its contract differs"):
        _download(_forcing(server, ca_bundle, tmp_path / "cache"), rounds.append)

    assert len(rounds) == 1


def test_the_tested_version_agrees_with_the_manifest_and_the_tool_pin() -> None:
    root = Path(__file__).resolve().parents[2]
    pyproject = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    tested = pyproject["tool"]["ocx-sdk"]["tested-ocx"]
    pin = tomllib.loads((root / "ocx.toml").read_text(encoding="utf-8"))["group"]["test"]["tools"]["ocx"]

    assert tested == TESTED_OCX, "`tested-ocx` in pyproject.toml and `TESTED_OCX`"
    assert pin.rsplit(":", 1)[-1].split("-")[0].split("_")[0] == tested, f"the `ocx` pin in ocx.toml: {pin}"


@needs_posix_script
def test_bootstrap_errors_chain_the_cause_that_made_them(serve: Serve, ca_bundle: Path, tmp_path: Path) -> None:
    server = serve({})
    contract = {**matching_contract(), "errors": matching_contract()["errors"] + 1}
    garbage = script_source(TESTED_OCX, garbage_once=tmp_path / "ran")
    publish(server, [Release(TESTED_OCX, garbage), Release("0.7.2", script_source("0.7.2", contract))])

    with pytest.raises(IncompatibleError) as handshake:
        ensure(options(tmp_path / "one", dist_url=server.url(DIST), ca_bundle=ca_bundle))
    with pytest.raises(IncompatibleError) as differs:
        ensure(options(tmp_path / "two", dist_url=server.url(DIST), ca_bundle=ca_bundle, version="0.7.2"))

    assert isinstance(handshake.value.__cause__, OcxError)
    assert differs.value.__cause__ is None


def test_an_archive_error_keeps_its_attributes_and_gains_the_url(
    serve: Serve, ca_bundle: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    server = serve({})
    publish(server, [Release(TESTED_OCX)])
    original = ArchiveError.too_large("the member", 5)

    def refuse(*args: object, **kwargs: object) -> None:
        raise original

    monkeypatch.setattr(bootstrap, "extract_binary", refuse)

    with pytest.raises(ArchiveError) as raised:
        ensure(options(tmp_path / "cache", dist_url=server.url(DIST), ca_bundle=ca_bundle))

    assert raised.value is original
    assert raised.value.limit == 5
    assert server.url(f"/v{TESTED_OCX}/ocx.tar.gz") in str(raised.value)
    assert str(raised.value).startswith("the member is larger than the limit of 5 bytes")
