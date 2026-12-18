"""Find an `ocx` binary, and download one when none is acceptable.

`discover` tries `OCX_BINARY_PIN`, then the first `ocx` on `PATH`, then the bootstrap cache, newest version first,
without a network connection. A candidate is accepted when its handshake succeeds and its contract map matches the
one this SDK was generated for. `ensure` runs `discover` and downloads only when it finds nothing, or when forced.
"""

from __future__ import annotations

import errno
import os
import sys
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from enum import StrEnum
from pathlib import Path
from typing import Final, Self

from ._generated import Handshake, Ocx, OcxError, SpawnError
from ._provision.archive import extract_binary
from ._provision.cache import Cache, Installed, Trusted, executable_name
from ._provision.errors import (
    ArchiveError,
    BootstrapError,
    CaBundleError,
    CacheError,
    ChecksumMismatchError,
    DownloadError,
    IncompatibleError,
    InsecureUrlError,
    ManifestError,
    NoCandidateError,
    PinRejectedError,
    display_url,
)
from ._provision.http import Client
from ._provision.manifest import LATEST, LATEST_NEXT, Row
from ._provision.options import Channel, Options, Resolved
from ._provision.target import host
from .contract import COMMANDS, ERRORS, REPORTS
from .types import ContractVersions

__all__ = [
    "TESTED_OCX",
    "ArchiveError",
    "BootstrapError",
    "CaBundleError",
    "CacheError",
    "Channel",
    "ChecksumMismatchError",
    "DownloadError",
    "Found",
    "IncompatibleError",
    "InsecureUrlError",
    "ManifestError",
    "NoCandidateError",
    "Options",
    "PinRejectedError",
    "Source",
    "discover",
    "ensure",
]

TESTED_OCX: Final = "0.7.0"
"""The `ocx` version this SDK release was tested against; a download without an explicit version takes it."""

_BUSY_ATTEMPTS: Final = 5
_ROUNDS: Final = 3
"""How often a download installs or adopts an entry that another installer keeps replacing before it gives up."""
_BATCH_SUFFIXES: Final = frozenset({".bat", ".cmd"})

type _Core = tuple[int, int, int]


class Source(StrEnum):
    """Where an accepted binary came from."""

    PIN = "pin"
    PATH = "path"
    CACHE = "cache"
    DOWNLOAD = "download"


@dataclass(frozen=True, slots=True)
class Found:
    """An `ocx` binary that passed the acceptance checks.

    Attributes:
        path: The absolute path of the binary.
        version: The version the binary reported.
        source: Where the binary came from.
    """

    path: Path
    version: str
    source: Source
    _ocx: Ocx = field(kw_only=True, repr=False, compare=False)
    _ca_bundle: str | None = field(default=None, kw_only=True, repr=False, compare=False)

    def into_ocx(self) -> Ocx:
        """Return an `Ocx` for the binary that reuses the handshake already run.

        When bootstrap trusted a CA bundle to download the binary, the child gets that bundle, as an absolute path,
        in `OCX_EXTRA_CA_CERTS`, unless the environment snapshot already set that variable. The child inherits the
        environment of this process, not the snapshot: a snapshot variable only stops the hand-off.
        """
        if self._ca_bundle is None:
            return self._ocx
        return self._ocx.with_env("OCX_EXTRA_CA_CERTS", self._ca_bundle)


class _Rejected(Exception):
    """A candidate was turned down; `__cause__` is the `OcxError` of a failed handshake, when there was one."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def discover(options: Options | None = None) -> Found:
    """Return the first acceptable `ocx` without opening a connection.

    The order is `OCX_BINARY_PIN`, the first `ocx` on `PATH`, then the cache, newest version first. The pin decides
    alone. A rejected `PATH` or cache candidate is skipped. The cache is read only while its directories pass the
    trust checks. A cache entry that differs from its `source.json` or does not run is moved aside.

    Raises:
        PinRejectedError: `OCX_BINARY_PIN` names a binary that cannot be used.
        NoCandidateError: No candidate is acceptable; it lists each rejected one with its reason.
    """
    return _discover((Options() if options is None else options).resolve())


def ensure(options: Options | None = None) -> Found:
    """Return an acceptable `ocx`, downloading one when `discover` finds none or `force` is set.

    A rejected pin never reaches the network. A download takes the explicit version, else the latest of the channel,
    else `TESTED_OCX`. It verifies the sha256 of the manifest row, installs below the cache root only, and never runs
    `ocx self setup` or touches `PATH` or a profile.

    Raises:
        PinRejectedError: `OCX_BINARY_PIN` names a binary that cannot be used.
        InsecureUrlError: A URL is not https or carries credentials.
        CaBundleError: The CA bundle cannot be used.
        DownloadError: The manifest or the archive cannot be fetched.
        ManifestError: The manifest is unusable or has no row for this version and host.
        ChecksumMismatchError: A download does not hash to its digest; nothing was installed.
        ArchiveError: The archive is not usable.
        CacheError: The cache cannot be used.
        IncompatibleError: The installed binary fails its handshake, version or contract check.
    """
    resolved = (Options() if options is None else options).resolve()
    if not resolved.force:
        try:
            return _discover(resolved)
        except NoCandidateError:
            pass
    return _download(resolved)


def _selector(resolved: Resolved) -> str:
    """The version the manifest is asked for: the explicit one, else the channel's latest, else `TESTED_OCX`."""
    if resolved.version is not None:
        return resolved.version
    if resolved.channel is Channel.NEXT:
        return LATEST_NEXT
    return LATEST if resolved.channel is Channel.STABLE else TESTED_OCX


def _download(resolved: Resolved, after_install: Callable[[Installed], None] = lambda _: None) -> Found:
    """Install the release the manifest names and accept it.

    `after_install` runs between an install and its acceptance: the place where a test acts as a second installer.
    """
    cache = Cache.resolve(resolved)
    cache.sweep_leftovers()
    target = host()
    # Both checks run before the first connection, so a refused version or root costs no request.
    if resolved.version is not None:
        cache.entry(resolved.version, target)
    cache.prepare()
    client = Client(resolved)
    try:
        row = client.fetch_row(version=_selector(resolved), target=target)
    except (ManifestError, ArchiveError) as error:
        _name_url(error, resolved.dist_url)
        raise
    # A concurrent forcing installer can replace this call's entry between its install and the run. The call then
    # adopts the entry that is there now, or installs once more; it never forces again, so forcing callers converge.
    force = resolved.force
    last_handshake = ""
    for _ in range(_ROUNDS):
        installed = cache.install(
            version=row.version,
            target=target,
            archive_sha256=row.sha256,
            url=row.url,
            force=force,
            # Windows refuses to rename a directory while a file in it is open or running.
            in_place_when_blocked=sys.platform == "win32",
            write=lambda binary: _fetch(client, row, binary),
            validate=_validate,
        )
        stamp = _Stamp.of(installed)
        after_install(installed)
        installed.trusted.recheck()
        try:
            found = _accept_installed(installed, row, resolved)
        except IncompatibleError as error:
            # A binary that exists in the directory this call placed, and answers wrongly, stays refused.
            if not stamp.changed():
                raise
            force, last_handshake = False, error.reason
            continue
        # The handshake ran a binary below `<root>/ocx-sdk`; it must still be the directory that was checked.
        installed.trusted.recheck()
        return found
    raise CacheError.unusable(
        cache.entry(row.version, target),
        f"the cache entry kept changing while it was checked (last handshake: {last_handshake}); retry the call. "
        "If it keeps happening, another process is rewriting the entry",
    )


@dataclass(frozen=True, slots=True)
class _Stamp:
    """An entry as `Cache.install` left it, to tell whether another installer has replaced it since.

    A freed inode can name a later directory, so the `source.json` inode and modification time count too.
    """

    entry: Path
    binary: Path
    identity: tuple[int, int] | None
    record: tuple[int, int, bytes] | None

    @classmethod
    def of(cls, installed: Installed) -> Self:
        return cls(installed.entry, installed.binary, _identity(installed.entry), _record(installed.entry))

    def changed(self) -> bool:
        """Whether the binary is gone, or the entry directory or its `source.json` is another than at the install."""
        return _identity(self.entry) != self.identity or not self.binary.exists() or _record(self.entry) != self.record


def _identity(entry: Path) -> tuple[int, int] | None:
    try:
        info = os.lstat(entry)
    except OSError:
        return None
    return info.st_dev, info.st_ino


def _record(entry: Path) -> tuple[int, int, bytes] | None:
    try:
        source = entry / "source.json"
        info = os.lstat(source)
        return info.st_ino, info.st_mtime_ns, source.read_bytes()
    except OSError:
        return None


def _fetch(client: Client, row: Row, binary: Path) -> None:
    """Download the archive beside `binary`, extract the binary and delete the archive."""
    archive = binary.with_name("ocx.download")
    client.download(row.url, archive, sha256=row.sha256)
    try:
        extract_binary(archive, row.kind, binary)
    except ArchiveError as error:
        _name_url(error, row.url)
        raise
    archive.unlink()


def _name_url(error: ManifestError | ArchiveError, url: str) -> None:
    """Append the URL an error concerns to its message unless it names it already; the error object stays the same."""
    shown = display_url(url)
    if shown not in str(error):
        error.args = (f"{error}; the URL concerned is `{shown}`",)


def _accept_installed(installed: Installed, row: Row, resolved: Resolved) -> Found:
    """Run the acceptance checks on an install; a request for the latest release is judged by the row it resolved to."""
    source = Source.CACHE if installed.reused else Source.DOWNLOAD
    try:
        found = _accept(installed.binary, source, replace(resolved, version=row.version))
    except _Rejected as rejected:
        raise IncompatibleError(installed.binary, rejected.reason) from rejected.__cause__
    # Bootstrap trusted this bundle for the download, so the child that runs the binary trusts it too.
    if resolved.ca_bundle is not None and _variable(resolved.environment, "OCX_EXTRA_CA_CERTS") is None:
        return replace(found, _ca_bundle=os.path.abspath(resolved.ca_bundle))
    return found


def _discover(resolved: Resolved) -> Found:
    pin = resolved.environment.get("OCX_BINARY_PIN")
    if pin:
        path = Path(os.path.abspath(pin))
        try:
            return _accept(path, Source.PIN, resolved)
        except _Rejected as rejected:
            raise PinRejectedError(path, rejected.reason) from rejected.__cause__
    rejected_candidates: list[tuple[Path, str]] = []
    on_path = _path_candidate(resolved.environment)
    if on_path is not None:
        try:
            return _accept(on_path, Source.PATH, resolved)
        except _Rejected as rejected:
            rejected_candidates.append((on_path, rejected.reason))
    cached = _trusted_cache(resolved)
    if cached is not None:
        cache, trusted = cached
        for binary in _cache_candidates(trusted.versions):
            try:
                found = _accept_cached(cache, trusted, binary, resolved)
            except _Rejected as rejected:
                rejected_candidates.append((binary, rejected.reason))
                continue
            if found is not None:
                return found
    raise NoCandidateError(rejected_candidates)


def _variable(environment: Mapping[str, str], name: str) -> str | None:
    if sys.platform == "win32":
        return next((value for key, value in environment.items() if key.upper() == name.upper()), None)
    return environment.get(name)


def _path_candidate(environment: Mapping[str, str]) -> Path | None:
    """The first absolute `PATH` entry holding an `ocx`: an empty or relative entry means the current directory."""
    for entry in (_variable(environment, "PATH") or "").split(os.pathsep):
        binary = Path(entry) / executable_name()
        if entry and binary.is_absolute() and binary.is_file():
            return binary
    return None


def _trusted_cache(resolved: Resolved) -> tuple[Cache, Trusted] | None:
    """The cache and its checked version directory, or `None` when it is absent, unknown or fails a check."""
    try:
        cache = Cache.resolve(resolved)
        trusted = cache.trusted_versions()
    except CacheError:
        return None
    return None if trusted is None else (cache, trusted)


def _cache_candidates(versions: Path) -> list[Path]:
    """The installed binaries below `versions` for this host, newest core version first. Reads only."""
    try:
        target = host()
        names = os.listdir(versions)
    except (ManifestError, OSError):
        return []
    found: list[tuple[_Core, str, Path]] = []
    for name in names:
        core = _core(name)
        binary = versions / name / target / executable_name()
        if core is not None and binary.is_file():
            found.append((core, name, binary))
    found.sort(reverse=True)
    return [binary for _, _, binary in found]


def _core(version: str) -> _Core | None:
    """The numeric `X.Y.Z` of `version`, a `-pre-release` and a `+build` part dropped; `None` when it is not one."""
    parts = version.replace("+", "-").split("-", 1)[0].split(".")
    if len(parts) != 3 or not all(part.isascii() and part.isdigit() for part in parts):
        return None
    return int(parts[0]), int(parts[1]), int(parts[2])


def _accept_cached(cache: Cache, trusted: Trusted, binary: Path, resolved: Resolved) -> Found | None:
    """Accept a cache binary, or `None` when `<root>/ocx-sdk` was swapped for another directory meanwhile."""
    try:
        trusted.recheck()
    except CacheError:
        return None
    _drop_unusable(cache, binary)
    found = _accept(binary, Source.CACHE, resolved)
    try:
        trusted.recheck()
    except CacheError:
        return None
    return found


def _drop_unusable(cache: Cache, binary: Path) -> None:
    """Move an entry aside that has no matching `source.json` or does not run, and reject it.

    An entry whose check failed on an I/O error is rejected and kept: the error says nothing about the binary.
    """
    try:
        usable = cache.usable(binary.parent, _validate)
    except CacheError as error:
        raise _Rejected(str(error)) from error
    if usable:
        return
    try:
        cache.move_aside(binary.parent)
    except CacheError as error:
        raise _Rejected(str(error)) from error
    raise _Rejected("the cache entry does not match its source.json or does not run; it was moved aside")


def _validate(binary: Path) -> None:
    """The cache's validation callback: the binary must answer the handshake."""
    try:
        _handshake(Ocx(binary))
    except OcxError as error:
        raise IncompatibleError(binary, str(error)) from error


def _accept(path: Path, source: Source, resolved: Resolved) -> Found:
    """Accept a binary that runs, reports a fitting version and carries this SDK's contract map."""
    # `cmd.exe` would interpret the file, so a batch pin is refused before anything runs it.
    if path.suffix.lower() in _BATCH_SUFFIXES:
        raise _Rejected("a batch file is not an ocx binary; name the executable")
    try:
        ocx = Ocx(path)
        handshake = _handshake(ocx)
    except OcxError as error:
        raise _Rejected(str(error)) from error
    _check_version(handshake.version, resolved)
    _check_contract(handshake.contract)
    return Found(ocx.binary, handshake.version, source, _ocx=ocx)


def _handshake(ocx: Ocx) -> Handshake:
    """The handshake, tried again a few times while the binary is `ETXTBSY`.

    A binary a concurrent writer has only just closed can refuse to start for milliseconds; without the retry
    that candidate is rejected although it is fine.
    """
    attempt = 1
    while True:
        try:
            return ocx.handshake()
        except SpawnError as error:
            cause = error.__cause__
            busy = isinstance(cause, OSError) and cause.errno == errno.ETXTBSY
            if not busy or attempt == _BUSY_ATTEMPTS:
                raise
        time.sleep(0.025 * attempt)
        attempt += 1


def _core_of(what: str, version: str) -> _Core:
    core = _core(version)
    if core is None:
        raise _Rejected(f"{what} `{version}` is not a version `X.Y.Z`")
    return core


def _check_version(found: str, resolved: Resolved) -> None:
    core = _core_of("the reported version", found)
    wanted = resolved.version
    if wanted is not None:
        if wanted in (LATEST, LATEST_NEXT):
            raise _Rejected(
                f"the requested version `{wanted}` names a release channel, which only a download can resolve"
            )
        if core != _core_of("the requested version", wanted):
            raise _Rejected(f"version {found} is not the requested {wanted}")
    minimum = resolved.min_version
    if minimum is not None and core < _core_of("the minimum version", minimum):
        raise _Rejected(f"version {found} is below the minimum {minimum}")


def _check_contract(found: ContractVersions) -> None:
    """Every contract version this SDK was generated for must be present and equal; unknown entries are fine."""
    mismatches: list[str] = []

    def compare(subject: str, expected: int, actual: int | None) -> None:
        if actual != expected:
            mismatches.append(f"{subject}: expected {expected}, found {'missing' if actual is None else actual}")

    compare("errors", ERRORS, found.errors)
    for name, expected in COMMANDS.items():
        compare(f"command `{name}`", expected, found.commands.get(name))
    for name, expected in REPORTS.items():
        compare(f"report `{name}`", expected, found.reports.get(name))
    if mismatches:
        raise _Rejected(f"its contract differs from this SDK's: {'; '.join(mismatches)}")
