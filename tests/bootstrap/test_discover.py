"""`bootstrap.discover`: the pin, `PATH` and cache candidates, acceptance, and the cache trust checks.

The candidates are small Python scripts with a shebang that print a version document, so every test runs without
a network connection and without a real `ocx`.
"""

from __future__ import annotations

import errno
import hashlib
import json
import os
import socket
import stat
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from _fakes import installed, matching_contract, needs_posix_script, options, plant_marker, posix_only, write_script

from ocx_sdk import bootstrap
from ocx_sdk._generated import Ocx, SpawnError
from ocx_sdk._provision.cache import Cache, Trusted, executable_name
from ocx_sdk._provision.errors import CacheError, IncompatibleError, ManifestError
from ocx_sdk._provision.target import host
from ocx_sdk.bootstrap import Found, NoCandidateError, Options, PinRejectedError, Source, discover


@needs_posix_script
def test_prefers_the_pin_over_path_over_the_cache(tmp_path: Path) -> None:
    pin = write_script(tmp_path / "pin" / "ocx", "0.7.0")
    write_script(tmp_path / "bin" / "ocx", "0.7.1")
    installed(tmp_path / "cache", "0.7.2")
    path = str(tmp_path / "bin")

    found = discover(options(tmp_path / "cache", {"OCX_BINARY_PIN": str(pin), "PATH": path}))
    assert (found.source, found.version) == (Source.PIN, "0.7.0")
    found = discover(options(tmp_path / "cache", {"PATH": path}))
    assert (found.source, found.version) == (Source.PATH, "0.7.1")
    found = discover(options(tmp_path / "cache"))
    assert (found.source, found.version) == (Source.CACHE, "0.7.2")


@needs_posix_script
def test_cache_entries_newest_version_first(tmp_path: Path) -> None:
    for version in ["0.7.0", "0.7.10", "0.7.2"]:
        installed(tmp_path / "cache", version)
    assert discover(options(tmp_path / "cache")).version == "0.7.10"


@needs_posix_script
def test_cache_skips_entries_that_are_not_versions(tmp_path: Path) -> None:
    cache = tmp_path / "cache"
    installed(cache, "0.7.0")
    versions = Cache(cache).versions_dir()
    (versions / "not-a-version" / host()).mkdir(parents=True)
    write_script(versions / "not-a-version" / host() / "ocx", "9.9.9")
    (versions / "0.8.0" / host()).mkdir(parents=True)  # no binary inside
    assert discover(options(cache)).version == "0.7.0"


@needs_posix_script
def test_returns_an_absolute_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_script(tmp_path / "ocx", "0.7.0")
    monkeypatch.chdir(tmp_path)
    found = discover(options(tmp_path / "cache", {"OCX_BINARY_PIN": "ocx"}))
    assert found.path.is_absolute()
    assert found.path == tmp_path / "ocx"


@needs_posix_script
def test_options_default_reads_the_process_environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pin = write_script(tmp_path / "ocx", "0.7.0")
    monkeypatch.setenv("OCX_BINARY_PIN", str(pin))
    assert discover().source is Source.PIN


@pytest.mark.parametrize("name", ["ocx.bat", "ocx.CMD", "ocx.Bat"])
def test_bat_or_cmd_pin_is_rejected_without_a_spawn(tmp_path: Path, name: str) -> None:
    pin = write_script(tmp_path / name, "0.7.0", marker=tmp_path / "spawned")
    with pytest.raises(PinRejectedError) as raised:
        discover(options(tmp_path / "cache", {"OCX_BINARY_PIN": str(pin)}))
    assert raised.value.path == pin
    assert "batch" in raised.value.reason
    assert not (tmp_path / "spawned").exists()


@needs_posix_script
def test_rejected_pin_returns_at_once(tmp_path: Path) -> None:
    pin = write_script(tmp_path / "pin" / "ocx", "0.8.0")
    write_script(tmp_path / "bin" / "ocx", "0.7.0")
    env = {"OCX_BINARY_PIN": str(pin), "PATH": str(tmp_path / "bin")}
    with pytest.raises(PinRejectedError, match=r"0\.8\.0"):
        discover(options(tmp_path / "cache", env, min_version="0.9.0"))


@needs_posix_script
def test_rejected_path_candidate_is_skipped_for_the_cache(tmp_path: Path) -> None:
    write_script(tmp_path / "bin" / "ocx", "0.8.0")
    installed(tmp_path / "cache", "0.9.0")
    found = discover(options(tmp_path / "cache", {"PATH": str(tmp_path / "bin")}, min_version="0.9.0"))
    assert found.source is Source.CACHE


@needs_posix_script
def test_no_candidate_lists_each_reason(tmp_path: Path) -> None:
    rejected = write_script(tmp_path / "bin" / "ocx", "0.8.0")
    with pytest.raises(NoCandidateError) as raised:
        discover(options(tmp_path / "cache", {"PATH": str(tmp_path / "bin")}, min_version="0.9.0"))
    [(path, reason)] = raised.value.rejected
    assert path == rejected
    assert "0.8.0" in reason
    assert str(rejected) in str(raised.value)
    assert "bootstrap.ensure" in str(raised.value)


@needs_posix_script
def test_core_version_ignores_pre_release_and_build(tmp_path: Path) -> None:
    pin = write_script(tmp_path / "ocx", "0.7.0-canary_20261214191621+build5")
    base = {"OCX_BINARY_PIN": str(pin)}
    cache = tmp_path / "cache"
    assert discover(options(cache, base, min_version="0.7.0")).version == "0.7.0-canary_20261214191621+build5"
    assert discover(options(cache, base, version="0.7.0"))
    for wrong in [{"version": "0.7.1"}, {"min_version": "0.7.1"}]:
        with pytest.raises(PinRejectedError):
            discover(options(cache, base, **wrong))


@needs_posix_script
def test_environment_version_is_the_requested_version(tmp_path: Path) -> None:
    pin = write_script(tmp_path / "ocx", "0.7.0")
    env = {"OCX_BINARY_PIN": str(pin), "OCX_INSTALL_VERSION": "0.7.1"}
    with pytest.raises(PinRejectedError, match=r"not the requested 0\.7\.1"):
        discover(options(tmp_path / "cache", env))


@needs_posix_script
@pytest.mark.parametrize("requested", ["latest", "latest-next"])
def test_a_channel_head_is_not_a_version_a_candidate_can_match(tmp_path: Path, requested: str) -> None:
    pin = write_script(tmp_path / "ocx", "0.7.0")
    with pytest.raises(PinRejectedError, match="only a download can resolve"):
        discover(options(tmp_path / "cache", {"OCX_BINARY_PIN": str(pin)}, version=requested))


@needs_posix_script
@pytest.mark.parametrize(
    ("fields", "needle"),
    [({}, "the reported version `not-a-version`"), ({"version": "x.y"}, "the requested version `x.y`")],
)
def test_unparsable_version_rejects_the_candidate_with_a_reason(
    tmp_path: Path, fields: dict[str, str], needle: str
) -> None:
    pin = write_script(tmp_path / "ocx", "not-a-version" if not fields else "0.7.0")
    with pytest.raises(PinRejectedError) as raised:
        discover(options(tmp_path / "cache", {"OCX_BINARY_PIN": str(pin)}, **fields))
    assert needle in raised.value.reason
    assert "`X.Y.Z`" in raised.value.reason


@needs_posix_script
def test_unparsable_minimum_rejects_the_candidate(tmp_path: Path) -> None:
    pin = write_script(tmp_path / "ocx", "0.7.0")
    with pytest.raises(PinRejectedError, match="the minimum version `seven`"):
        discover(options(tmp_path / "cache", {"OCX_BINARY_PIN": str(pin)}, min_version="seven"))


@needs_posix_script
def test_contract_map_with_extra_entries_is_accepted(tmp_path: Path) -> None:
    contract = matching_contract()
    contract["commands"]["future command"] = 1
    contract["reports"]["FutureReport"] = 1
    contract["future"] = {"anything": 1}
    pin = write_script(tmp_path / "ocx", "0.7.0", contract)
    assert discover(options(tmp_path / "cache", {"OCX_BINARY_PIN": str(pin)}))


@needs_posix_script
def test_contract_mismatch_rejects_the_candidate_and_lists_each_mismatch(tmp_path: Path) -> None:
    contract = matching_contract()
    contract["errors"] = 99
    contract["commands"]["version"] = 99
    del contract["reports"]["VersionData"]
    pin = write_script(tmp_path / "ocx", "0.7.0", contract)
    with pytest.raises(PinRejectedError) as raised:
        discover(options(tmp_path / "cache", {"OCX_BINARY_PIN": str(pin)}))
    for needle in ["errors", "version", "VersionData", "missing"]:
        assert needle in raised.value.reason


@needs_posix_script
def test_contract_mismatch_names_subject_expected_and_found(tmp_path: Path) -> None:
    contract = matching_contract()
    contract["commands"]["version"] = 99
    pin = write_script(tmp_path / "ocx", "0.7.0", contract)
    with pytest.raises(PinRejectedError, match="command `version`: expected 1, found 99"):
        discover(options(tmp_path / "cache", {"OCX_BINARY_PIN": str(pin)}))


@needs_posix_script
def test_missing_command_rejects_the_candidate(tmp_path: Path) -> None:
    contract = matching_contract()
    del contract["commands"]["version"]
    pin = write_script(tmp_path / "ocx", "0.7.0", contract)
    with pytest.raises(PinRejectedError, match="command `version`: expected 1, found missing"):
        discover(options(tmp_path / "cache", {"OCX_BINARY_PIN": str(pin)}))


def test_files_that_are_not_ocx_binaries_are_rejected_with_a_reason(tmp_path: Path) -> None:
    plain = tmp_path / "plain"
    plain.write_text("not a program")
    garbage = tmp_path / "garbage"
    garbage.write_text("#!/bin/sh\necho hello\n")
    garbage.chmod(0o755)
    for pin in [tmp_path, tmp_path / "missing", plain, garbage]:
        with pytest.raises(PinRejectedError) as raised:
            discover(options(tmp_path / "cache", {"OCX_BINARY_PIN": str(pin)}))
        assert raised.value.path == pin
        assert raised.value.reason
        assert raised.value.__cause__ is not None


@pytest.mark.parametrize("path", ["", "bin", ":bin:"])
def test_empty_or_relative_path_entry_yields_no_candidate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, path: str
) -> None:
    write_script(tmp_path / "bin" / "ocx", "0.7.0")
    monkeypatch.chdir(tmp_path)
    with pytest.raises(NoCandidateError) as raised:
        discover(options(tmp_path / "cache", {"PATH": path}))
    assert raised.value.rejected == ()


def test_a_missing_path_variable_yields_no_candidate(tmp_path: Path) -> None:
    with pytest.raises(NoCandidateError):
        discover(options(tmp_path / "cache", {}))


@needs_posix_script
def test_the_first_ocx_on_path_wins(tmp_path: Path) -> None:
    write_script(tmp_path / "first" / "ocx", "0.7.1")
    write_script(tmp_path / "second" / "ocx", "0.7.2")
    (tmp_path / "empty").mkdir()
    path = os.pathsep.join(str(tmp_path / name) for name in ["empty", "first", "second"])
    assert discover(options(tmp_path / "cache", {"PATH": path})).version == "0.7.1"


def test_discover_never_opens_a_connection(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_script(tmp_path / "bin" / "ocx", "0.8.0")

    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("discover opened a connection")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        listener.setblocking(False)
        dist = f"https://127.0.0.1:{listener.getsockname()[1]}/dist.json"
        env = {"PATH": str(tmp_path / "bin"), "OCX_INSTALL_DIST_URL": dist}
        with pytest.raises(NoCandidateError):
            discover(options(tmp_path / "cache", env, min_version="0.9.0"))
        with pytest.raises(BlockingIOError):
            listener.accept()


@needs_posix_script
def test_discover_only_ever_runs_the_version_command_and_writes_nothing(tmp_path: Path) -> None:
    calls = tmp_path / "calls.log"
    write_script(tmp_path / "bin" / "ocx", "0.7.0", calls=calls)
    cache = tmp_path / "cache"
    discover(options(cache, {"PATH": str(tmp_path / "bin")}))
    assert set(calls.read_text().splitlines()) == {"--format=json version"}
    assert not cache.exists()


@needs_posix_script
def test_into_ocx_reuses_the_handshake_discover_ran(tmp_path: Path) -> None:
    calls = tmp_path / "calls.log"
    write_script(tmp_path / "bin" / "ocx", "0.7.0", calls=calls)
    ocx = discover(options(tmp_path / "cache", {"PATH": str(tmp_path / "bin")})).into_ocx()
    assert isinstance(ocx, Ocx)
    assert ocx.handshake().version == "0.7.0"
    assert len(calls.read_text().splitlines()) == 1


@needs_posix_script
def test_found_carries_the_absolute_path_the_version_and_the_source(tmp_path: Path) -> None:
    pin = write_script(tmp_path / "ocx", "0.7.0")
    found = discover(options(tmp_path / "cache", {"OCX_BINARY_PIN": str(pin)}))
    assert isinstance(found, Found)
    assert (found.path, found.version, found.source) == (pin, "0.7.0", Source.PIN)
    assert found.source == "pin"
    assert "_ocx" not in repr(found)


def test_cache_entry_whose_binary_differs_from_source_json_is_dropped(tmp_path: Path) -> None:
    cache = tmp_path / "cache"
    entry = installed(cache, "0.7.0").parent
    source = entry / "source.json"
    source.write_text(json.dumps({"archive_sha256": "0" * 64, "binary_sha256": "0" * 64}))
    with pytest.raises(NoCandidateError) as raised:
        discover(options(cache))
    [(path, reason)] = raised.value.rejected
    assert path == entry / executable_name()
    assert "moved aside" in reason
    assert not entry.exists()


def test_cache_entry_whose_check_fails_on_io_is_rejected_and_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cache = tmp_path / "cache"
    binary = installed(cache, "0.7.0")

    def unreadable(_binary: Path) -> None:
        raise OSError(errno.EIO, "input/output error")

    monkeypatch.setattr(bootstrap, "_validate", unreadable)
    with pytest.raises(NoCandidateError) as raised:
        discover(options(cache))
    [(path, reason)] = raised.value.rejected
    assert path == binary
    assert "input/output error" in reason
    assert binary.exists()


def test_cache_entry_without_source_json_is_not_adopted(tmp_path: Path) -> None:
    cache, marker = tmp_path / "cache", tmp_path / "ran"
    binary = installed(cache, "0.7.0")
    plant_marker(binary, marker)
    marker.unlink(missing_ok=True)
    (binary.parent / "source.json").unlink()
    with pytest.raises(NoCandidateError):
        discover(options(cache))
    assert not marker.exists()
    assert not binary.parent.exists()


def test_cache_entry_that_does_not_run_is_dropped(tmp_path: Path) -> None:
    cache = tmp_path / "cache"
    binary = installed(cache, "0.7.0")
    binary.write_text("#!/bin/sh\nexit 3\n")
    record = json.loads((binary.parent / "source.json").read_text())
    record["binary_sha256"] = hashlib.sha256(binary.read_bytes()).hexdigest()
    (binary.parent / "source.json").write_text(json.dumps(record))
    with pytest.raises(NoCandidateError, match="does not run"):
        discover(options(cache))
    assert not binary.parent.exists()


def test_an_entry_that_cannot_be_moved_aside_is_rejected_with_the_cache_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cache = tmp_path / "cache"
    entry = installed(cache, "0.7.0").parent
    (entry / "source.json").unlink()

    def stuck(self: Cache, entry: Path) -> None:
        raise CacheError.unusable(entry, "stuck")

    monkeypatch.setattr(Cache, "move_aside", stuck)
    with pytest.raises(NoCandidateError, match="stuck"):
        discover(options(cache))


@needs_posix_script
def test_discover_leaves_a_valid_cache_unchanged(tmp_path: Path) -> None:
    cache = tmp_path / "cache"
    installed(cache, "0.7.0")

    def snapshot() -> dict[Path, bytes | None]:
        return {path: None if path.is_dir() else path.read_bytes() for path in sorted(cache.rglob("*"))}

    before = snapshot()
    assert discover(options(cache)).source is Source.CACHE
    assert snapshot() == before


@posix_only
def test_a_symlinked_cache_directory_is_skipped_on_the_read_path(tmp_path: Path) -> None:
    cache, marker = tmp_path / "cache", tmp_path / "ran"
    plant_marker(installed(cache, "0.7.0"), marker)
    (tmp_path / "moved").mkdir()
    (cache / "ocx-sdk").rename(tmp_path / "moved" / "ocx-sdk")
    (cache / "ocx-sdk").symlink_to(tmp_path / "moved" / "ocx-sdk")
    with pytest.raises(NoCandidateError) as raised:
        discover(options(cache))
    assert raised.value.rejected == ()
    assert not marker.exists()


@needs_posix_script
@pytest.mark.parametrize(
    ("untrusted", "mode"),
    [("", 0o777), ("ocx-sdk", 0o770), ("ocx-sdk", 0o707), ("ocx-sdk/v1", 0o770), ("ocx-sdk/v1", 0o777)],
)
def test_a_planted_binary_is_run_only_when_the_cache_directories_are_trusted(
    tmp_path: Path, untrusted: str, mode: int
) -> None:
    control, planted = tmp_path / "control", tmp_path / "planted"
    plant_marker(installed(control, "0.7.0"), tmp_path / "control-ran")
    discover(options(control))
    assert (tmp_path / "control-ran").exists(), "the control run executes the binary"

    plant_marker(installed(planted, "0.7.0"), tmp_path / "ran")
    (planted / untrusted).chmod(mode)
    with pytest.raises(NoCandidateError) as raised:
        discover(options(planted))
    assert raised.value.rejected == ()
    assert not (tmp_path / "ran").exists(), "the planted binary never ran"


@needs_posix_script
def test_a_sticky_world_writable_cache_root_is_read(tmp_path: Path) -> None:
    cache, marker = tmp_path / "cache", tmp_path / "ran"
    plant_marker(installed(cache, "0.7.0"), marker)
    cache.chmod(0o1777)
    assert discover(options(cache)).source is Source.CACHE
    assert marker.exists(), "a sticky root such as /tmp is trusted"
    assert stat.S_ISVTX & cache.stat().st_mode


def swap_sdk_for_a_link(root: Path) -> None:
    """Replace `<root>/ocx-sdk` by a symbolic link to the real directory, as a user who can write the root could."""
    (root / "ocx-sdk").rename(root / "moved")
    (root / "ocx-sdk").symlink_to(root / "moved")


def swap_once(monkeypatch: pytest.MonkeyPatch, root: Path, *, on_call: int) -> Callable[[], int]:
    """Swap the cache directory at the `on_call`-th `Trusted.recheck`; return the number of calls so far."""
    original = Trusted.recheck
    calls = 0

    def recheck(self: Trusted) -> None:
        nonlocal calls
        calls += 1
        if calls == on_call:
            swap_sdk_for_a_link(root)
        original(self)

    monkeypatch.setattr(Trusted, "recheck", recheck)
    return lambda: calls


def test_a_cache_directory_swapped_before_a_candidate_is_checked_is_skipped_and_nothing_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cache, marker = tmp_path / "cache", tmp_path / "ran"
    plant_marker(installed(cache, "0.7.0"), marker)
    calls = swap_once(monkeypatch, cache, on_call=1)
    with pytest.raises(NoCandidateError) as raised:
        discover(options(cache))
    assert raised.value.rejected == ()
    assert calls() == 1
    assert not marker.exists()


@needs_posix_script
def test_a_cache_directory_swapped_during_the_handshake_is_skipped_and_the_binary_is_not_returned(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cache = tmp_path / "cache"
    installed(cache, "0.7.0")
    swapped = False
    original = Ocx.handshake

    def handshake(self: Ocx) -> Any:
        nonlocal swapped
        if not swapped:
            swapped = True
            swap_sdk_for_a_link(cache)
        return original(self)

    monkeypatch.setattr(Ocx, "handshake", handshake)
    with pytest.raises(NoCandidateError) as raised:
        discover(options(cache))
    assert raised.value.rejected == ()
    assert swapped


def test_an_unknown_cache_directory_yields_no_candidate(tmp_path: Path) -> None:
    with pytest.raises(NoCandidateError) as raised:
        discover(Options(environment={"PATH": ""}))
    assert raised.value.rejected == ()


def test_a_host_without_a_release_target_has_no_cache_candidate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    installed(tmp_path / "cache", "0.7.0")

    def unsupported() -> str:
        raise ManifestError.unsupported_platform("Plan9", "mips")

    monkeypatch.setattr(bootstrap, "host", unsupported)
    with pytest.raises(NoCandidateError):
        discover(options(tmp_path / "cache"))


def test_cache_candidates_of_a_missing_directory_are_empty(tmp_path: Path) -> None:
    assert bootstrap._cache_candidates(tmp_path / "missing") == []  # pyright: ignore[reportPrivateUsage]


class BusyOcx(Ocx):
    """An `Ocx` whose binary is `ETXTBSY` for the first `failures` handshakes."""

    failures = 0
    attempts = 0

    def handshake(self) -> Any:
        BusyOcx.attempts += 1
        if BusyOcx.attempts <= BusyOcx.failures:
            raise SpawnError(OSError(errno.ETXTBSY, "Text file busy"))
        return super().handshake()


@pytest.fixture
def busy(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Substitute `BusyOcx`, fail nothing yet, and record the pauses between attempts."""
    pauses: list[float] = []
    BusyOcx.failures, BusyOcx.attempts = 0, 0
    monkeypatch.setattr(bootstrap, "Ocx", BusyOcx)
    monkeypatch.setattr(bootstrap, "time", SimpleNamespace(sleep=pauses.append))
    return pauses


@needs_posix_script
def test_a_binary_that_is_busy_for_a_moment_is_tried_again(tmp_path: Path, busy: list[float]) -> None:
    pin = write_script(tmp_path / "ocx", "0.7.0")
    BusyOcx.failures = 3
    assert discover(options(tmp_path / "cache", {"OCX_BINARY_PIN": str(pin)})).version == "0.7.0"
    assert BusyOcx.attempts == 4
    assert busy == pytest.approx([0.025, 0.05, 0.075])


def test_a_binary_that_stays_busy_is_rejected_after_five_attempts(tmp_path: Path, busy: list[float]) -> None:
    pin = write_script(tmp_path / "ocx", "0.7.0")
    BusyOcx.failures = 99
    with pytest.raises(PinRejectedError, match="Text file busy"):
        discover(options(tmp_path / "cache", {"OCX_BINARY_PIN": str(pin)}))
    assert BusyOcx.attempts == 5
    assert len(busy) == 4


def test_another_spawn_failure_is_not_retried(tmp_path: Path, busy: list[float]) -> None:
    missing = tmp_path / "missing"
    with pytest.raises(PinRejectedError):
        discover(options(tmp_path / "cache", {"OCX_BINARY_PIN": str(missing)}))
    assert busy == []


def test_the_cache_validation_names_the_binary_and_chains_the_cause(tmp_path: Path) -> None:
    binary = tmp_path / "ocx"
    binary.write_text("#!/bin/sh\nexit 3\n")
    binary.chmod(0o755)
    with pytest.raises(IncompatibleError) as raised:
        bootstrap._validate(binary)  # pyright: ignore[reportPrivateUsage]
    assert raised.value.path == binary
    assert raised.value.__cause__ is not None
