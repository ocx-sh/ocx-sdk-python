"""The bootstrap cache: `<root>/ocx-sdk/v1/<version>/<target>/` holding `ocx[.exe]` and `source.json`.

An install stages in a `.tmp-<random>` sibling, fsyncs, lets the caller validate the staged binary, then places the
staging directory with one rename. There is no lock: concurrent installers race on the rename and the loser reuses
the winner's entry. The module never spawns a process: validation is a callback of the caller.

Every directory below the root is created `0700`, must not be a symlink, must belong to the caller and must not be
group or world writable. A `Trusted` handle records the identity of `<root>/ocx-sdk` as it was checked, and `recheck`
confirms it right before a binary below it is run or returned.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import secrets
import shutil
import stat
import sys
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Self

from .errors import BootstrapError, CacheError, display_url
from .options import Resolved

LEFTOVER_AGE: Final = 60.0 * 60.0
"""Seconds after which a `.tmp-` or `.trash-` entry belongs to a run that died."""

DENIED_RETRIES: Final = 5
"""How often a rename refused with access denied or a sharing violation is tried again."""

DENIED_PAUSE: Final = 0.1
"""Seconds between those tries."""

_VERSION_NAME: Final = re.compile(r"[0-9A-Za-z][0-9A-Za-z.+-]*")
_TARGET_NAME: Final = re.compile(r"[0-9A-Za-z][0-9A-Za-z._+-]*")
_SHARING_VIOLATION: Final = 32
_CHUNK: Final = 64 * 1024

type Identity = tuple[int, int]
"""The device and inode numbers that name one directory for as long as it exists."""


def executable_name() -> str:
    """Return the file name of the binary inside an entry."""
    return "ocx.exe" if sys.platform == "win32" else "ocx"


def default_root(system: str, environment: Mapping[str, str]) -> Path | None:
    """Return the per-OS cache directory read from `environment`, or `None` when it names none.

    `system` is a `sys.platform` value: `LOCALAPPDATA` on `win32`, `$HOME/Library/Caches` on `darwin`,
    `$XDG_CACHE_HOME` or `$HOME/.cache` elsewhere. A relative value counts as unset.
    """

    def absolute(name: str) -> Path | None:
        path = Path(environment.get(name, ""))
        return path if path.is_absolute() else None

    if system == "win32":
        return absolute("LOCALAPPDATA")
    home = absolute("HOME")
    if system == "darwin":
        return None if home is None else home / "Library" / "Caches"
    xdg = absolute("XDG_CACHE_HOME")
    if xdg is not None:
        return xdg
    return None if home is None else home / ".cache"


def root_problem(owner: int, mode: int, caller: int) -> str | None:
    """Return why a cache root with this owner and mode is unsafe, or `None`.

    Refused: a world-writable root without the sticky bit, whoever owns it; a root owned by a user that is neither
    the caller nor root; a root of root's that its group can write without the sticky bit. Accepted: the rest, such
    as a caller-owned `0775` root like `~/.cache` with user-private groups and a sticky `/tmp`. Inside a caller-owned
    group-writable root only the checks of `<root>/ocx-sdk` protect the cache.
    """
    sticky = mode & stat.S_ISVTX != 0
    if mode & stat.S_IWOTH and not sticky:
        return "the cache root is writable by everyone and has no sticky bit, so another user could replace the cache"
    if owner not in (caller, 0):
        return "the cache root belongs to another user, who could replace the cache inside it"
    if owner != caller and mode & stat.S_IWGRP and not sticky:
        return "the cache root belongs to root and its group can write it, so another user could replace the cache"
    return None


def matches_source(entry: Path) -> bool:
    """Return whether `source.json` names the hash the binary of `entry` has.

    A record that is absent, unreadable or malformed counts as a mismatch, so deleting it never switches the hash
    check off.
    """
    try:
        recorded = json.loads((entry / "source.json").read_bytes())["binary_sha256"]
        return isinstance(recorded, str) and _hash_file(entry / executable_name()) == recorded.lower()
    except (OSError, ValueError, KeyError, TypeError):
        return False


@dataclass(frozen=True, slots=True)
class Trusted:
    """`<root>/ocx-sdk/v1` as it stood when it passed every check.

    Attributes:
        versions: The checked `<root>/ocx-sdk/v1`, below the resolved root.
        sdk: The checked `<root>/ocx-sdk`.
        identity: The identity of `sdk` when it was checked.
    """

    versions: Path
    sdk: Path
    identity: Identity

    def recheck(self) -> None:
        """Fail when `<root>/ocx-sdk` is not the directory that was checked.

        Run it right before a binary below `sdk` is run or returned: a user with write access to the root could
        swap the directory in between.

        Raises:
            CacheError: The directory is gone, is a symlink or a file now, or is another directory than checked.
        """
        try:
            info = self.sdk.lstat()
        except OSError as error:
            raise CacheError.io(self.sdk, error) from error
        if not stat.S_ISDIR(info.st_mode) or (info.st_dev, info.st_ino) != self.identity:
            raise CacheError.unusable(self.sdk, "the cache directory was replaced after it was checked; retry")


@dataclass(frozen=True, slots=True)
class Installed:
    """An entry that is in place and passed validation.

    Attributes:
        entry: The entry directory.
        binary: The binary inside it.
        reused: Whether an entry already in place was adopted, so nothing of this call's staging is in it.
        trusted: The checks the entry's directories passed.
    """

    entry: Path
    binary: Path
    reused: bool
    trusted: Trusted


class Cache:
    """A cache root that may not exist yet. Resolving reads the options only; `prepare` and `install` write."""

    def __init__(self, root: Path, *, sleep: Callable[[float], None] = time.sleep) -> None:
        """Name the cache at `root`; `sleep` waits between the retries of a refused rename."""
        self.root = root
        self._sleep = sleep

    @classmethod
    def resolve(cls, resolved: Resolved) -> Self:
        """Return the cache of `Options.cache_dir`, else of the per-OS directory. No filesystem access.

        Raises:
            CacheError: No cache directory is known for this user.
        """
        root = resolved.cache_dir or default_root(sys.platform, resolved.environment)
        if root is None:
            raise CacheError("no cache directory is known for this user; name one with `Options.cache_dir`")
        return cls(Path(os.path.abspath(root)))

    def versions_dir(self) -> Path:
        """Return `<root>/ocx-sdk/v1`."""
        return self.root / "ocx-sdk" / "v1"

    def entry(self, version: str, target: str) -> Path:
        """Return `<root>/ocx-sdk/v1/<version>/<target>`.

        Raises:
            CacheError: `version` is outside `[0-9A-Za-z.+-]`, `target` is outside `[0-9A-Za-z._+-]`, or either does
                not start with an alphanumeric: `..` and `.tmp-x` would escape or collide with the staging names.
        """
        if _VERSION_NAME.fullmatch(version) is None:
            raise CacheError.unusable(
                self.root,
                f"the version `{version}` is not a version name: use only 0-9, A-Z, a-z, `.`, `+` and `-`, "
                "starting with a letter or digit",
            )
        if _TARGET_NAME.fullmatch(target) is None:
            raise CacheError.unusable(
                self.root,
                f"the target `{target}` is not a target name: use only 0-9, A-Z, a-z, `.`, `_`, `+` and `-`, "
                "starting with a letter or digit",
            )
        return self.versions_dir() / version / target

    def prepare(self) -> Trusted:
        """Create the root and the layout directories as needed, and check them.

        The root may be a symlink to a directory; it is resolved once, and every later operation of the call uses the
        resolved path. On POSIX the root is refused when another user could rename entries in it, as `root_problem`
        says. `<root>/ocx-sdk` and below must not be a symlink, must belong to the caller and must be free of group
        and world write.

        Raises:
            CacheError: A directory cannot be created, or fails a check.
        """
        trusted = self._verify(create=True)
        assert trusted is not None  # `create=True` never answers `None`
        return trusted

    def trusted_versions(self) -> Trusted | None:
        """Return the checked `<root>/ocx-sdk/v1` without creating anything, or `None` when the cache is not there.

        Raises:
            CacheError: A directory that exists fails a check, so a caller never reads or runs anything from it.
        """
        return self._verify(create=False)

    def install(
        self,
        *,
        version: str,
        target: str,
        archive_sha256: str,
        url: str,
        force: bool = False,
        in_place_when_blocked: bool = False,
        write: Callable[[Path], None],
        validate: Callable[[Path], None],
    ) -> Installed:
        """Install a binary, or adopt the entry that is already in place.

        An entry in place is reused without calling `write`, unless `force` is set, once its binary hashes to its
        `source.json` and `validate` accepts it. An entry that fails either is renamed aside first. `write` puts the
        binary at the path it is given; the install then fsyncs and hashes it, records `source.json`, runs
        `validate` and places the staging directory with one rename. A lost race validates the winner by hash and by
        `validate` and reuses it; a winner that fails is replaced once.

        Args:
            version: The release version, a name of `[0-9A-Za-z.+-]`.
            target: The release target.
            archive_sha256: Lower-case hex sha256 of the archive, recorded in `source.json`.
            url: The archive URL, recorded in `source.json` without userinfo, query or fragment.
            force: Replace an existing entry.
            in_place_when_blocked: When the old entry cannot be renamed aside (Windows, while its binary runs), a
                forced install and the replacement of an unusable entry swap the entry's files in place instead of
                failing.
            write: Writes the binary at the path it gets; its errors reach the caller unchanged.
            validate: Accepts a binary by returning and refuses it by raising a `BootstrapError`.

        Raises:
            CacheError: The version is not a name, a directory fails a check, or a file operation failed.
            BootstrapError: `write` or `validate` refused the binary; nothing of this call stays in the cache.
        """
        self.entry(version, target)
        trusted = self.prepare()
        entry = trusted.versions / version / target
        binary = entry / executable_name()
        if os.path.lexists(entry) and not force:
            trusted.recheck()
            if self.usable(entry, validate):
                trusted.recheck()
                return Installed(entry, binary, True, trusted)
            try:
                self.move_aside(entry)
            except CacheError:
                if not in_place_when_blocked:
                    raise
                # The unusable entry cannot be renamed, so its files are replaced in place once the new one is staged.
                force = True
        staging = trusted.versions / f".tmp-{secrets.token_hex(8)}"
        try:
            reused = self._stage_and_place(
                trusted, staging, entry, archive_sha256, url, force, in_place_when_blocked, write, validate
            )
        except OSError as error:
            raise CacheError.io(Path(str(error.filename)) if error.filename else entry, error) from error
        finally:
            # After a successful rename `staging` is gone, so this only cleans up after a failure or a lost race.
            shutil.rmtree(staging, ignore_errors=True)
        trusted.recheck()
        return Installed(entry, binary, reused, trusted)

    def usable(self, entry: Path, validate: Callable[[Path], None]) -> bool:
        """Return whether the binary of `entry` hashes to its `source.json` and `validate` accepts it.

        Raises:
            CacheError: `validate` failed with an `OSError`, which says nothing about the binary.
        """
        if not matches_source(entry):
            return False
        binary = entry / executable_name()
        try:
            validate(binary)
        except BootstrapError:
            return False
        except OSError as error:
            raise CacheError.io(binary, error) from error
        return True

    def _rename(self, source: Path, destination: Path) -> None:
        """Rename, retrying a refusal another process causes: on Windows a reader holds the path for an instant."""
        denied = 0
        while True:
            try:
                os.rename(source, destination)
                return
            except OSError as error:
                if not _is_denied(error) or denied >= DENIED_RETRIES:
                    raise
                denied += 1
                self._sleep(DENIED_PAUSE)

    def move_aside(self, entry: Path) -> None:
        """Rename `entry` to `.trash-<random>` beside its version directory, then delete it best effort.

        A delete that fails is ignored: the rename already freed the name.

        Raises:
            CacheError: The entry cannot be renamed and is still there.
        """
        trash = entry.parent.parent / f".trash-{secrets.token_hex(8)}"
        try:
            self._rename(entry, trash)
        except OSError as error:
            if os.path.lexists(entry):
                raise CacheError.unusable(entry, f"the unusable install cannot be moved aside: {error}") from error
        shutil.rmtree(trash, ignore_errors=True)

    def sweep_leftovers(self) -> None:
        """Delete the `.tmp-` and `.trash-` entries older than an hour that dead runs left in the checked cache.

        Best effort: a cache that is absent or fails a check, and any error while deleting, end the sweep without a
        report. A symlink is removed, never followed, and `<root>/ocx-sdk` is rechecked before each delete.
        """
        try:
            trusted = self.trusted_versions()
            if trusted is None:
                return
            for path in list(trusted.versions.iterdir()):
                if not path.name.startswith((".tmp-", ".trash-")):
                    continue
                info = path.lstat()
                if time.time() - info.st_mtime < LEFTOVER_AGE:
                    continue
                trusted.recheck()
                if stat.S_ISDIR(info.st_mode):
                    shutil.rmtree(path)
                else:
                    path.unlink()
            trusted.recheck()
            _sweep_trash_files(trusted.versions)
        except (CacheError, OSError):
            return

    def _verify(self, *, create: bool) -> Trusted | None:
        if create and not os.path.lexists(self.root):
            _create_private(self.root)
        try:
            root = self.root.resolve(strict=True)
        except (OSError, RuntimeError) as error:
            if create:
                raise CacheError.unusable(
                    self.root,
                    f"the cache root cannot be resolved ({error}); a symbolic link there must point at a directory",
                ) from error
            return None
        if not root.is_dir():
            if create:
                raise CacheError.unusable(root, "the cache root is not a directory")
            return None
        sdk = root / "ocx-sdk"
        versions = sdk / "v1"
        if not create and not (os.path.lexists(sdk) and os.path.lexists(versions)):
            return None
        _check_root(root)
        identities: list[Identity] = []
        for directory in (sdk, versions):
            if create and not os.path.lexists(directory):
                _create_private(directory)
            identities.append(_check_directory(directory))
        return Trusted(versions=versions, sdk=sdk, identity=identities[0])

    def _stage_and_place(
        self,
        trusted: Trusted,
        staging: Path,
        entry: Path,
        archive_sha256: str,
        url: str,
        force: bool,
        in_place_when_blocked: bool,
        write: Callable[[Path], None],
        validate: Callable[[Path], None],
    ) -> bool:
        """Stage into `staging`, then place it at `entry`; `True` when a concurrent winner was adopted instead."""
        _create_private(staging)
        binary = staging / executable_name()
        write(binary)
        record = {
            "archive_sha256": archive_sha256,
            "binary_sha256": _sync_and_hash(binary),
            "url": display_url(url),
        }
        _write_synced(staging / "source.json", json.dumps(record).encode())
        trusted.recheck()
        validate(binary)
        _create_private(entry.parent)
        if force and os.path.lexists(entry):
            try:
                self.move_aside(entry)
            except CacheError:
                if not in_place_when_blocked:
                    raise
                self._replace_in_place(staging, entry)
                return False
        return self._place(trusted, staging, entry, validate)

    def _replace_in_place(self, staging: Path, entry: Path) -> None:
        """Swap the files of `entry` for those of `staging` without renaming `entry`, which a running binary blocks.

        The entry stays invalid for every reader until the last step: the source record goes first (an entry without
        one is never adopted), the old binary moves to `.trash-<unique>-<name>` (a running executable can be renamed,
        not deleted), the new binary takes its name, and the source record is written last. A failure leaves the entry
        without a source record, and two replacements at once can leave the binary of one beside the record of the
        other. Either entry is unusable, so no reader adopts it and the next install replaces it.

        Raises:
            CacheError: A step failed; the message names it.
        """

        def move(step: str, source: Path, destination: Path) -> None:
            try:
                self._rename(source, destination)
            except OSError as error:
                raise CacheError.unusable(
                    entry, f"cannot replace the install in place: failed to {step}: {error}"
                ) from error

        unique = secrets.token_hex(8)
        record, binary = entry / "source.json", entry / executable_name()
        for step, old in (("remove the source record", record), ("move the old binary aside", binary)):
            if os.path.lexists(old):
                trash = entry / f".trash-{unique}-{old.name}"
                move(step, old, trash)
                # A trash file that is still running stays for a later sweep.
                with contextlib.suppress(OSError):
                    trash.unlink()
        denied = 0
        while True:
            try:
                os.rename(staging / executable_name(), binary)
                break
            except OSError as error:
                if _is_denied(error) and denied < DENIED_RETRIES:
                    denied += 1
                    self._sleep(DENIED_PAUSE)
                else:
                    raise CacheError.unusable(
                        entry, f"cannot replace the install in place: failed to move the new binary into place: {error}"
                    ) from error
        move("write the source record", staging / "source.json", record)

    def _place(self, trusted: Trusted, staging: Path, entry: Path, validate: Callable[[Path], None]) -> bool:
        """The one rename that publishes an entry; a lost race adopts the winner, access denied is retried."""
        denied = 0
        dropped_winner = False
        while True:
            try:
                os.rename(staging, entry)
            except OSError as error:
                if os.path.lexists(entry):
                    # Lost the race: adopt the winner when it checks out, else clear it away once and try again.
                    trusted.recheck()
                    if self.usable(entry, validate):
                        return True
                    if dropped_winner:
                        raise _unplaceable(entry, error) from error
                    self.move_aside(entry)
                    dropped_winner = True
                elif _is_denied(error) and denied < DENIED_RETRIES:
                    denied += 1
                    self._sleep(DENIED_PAUSE)
                else:
                    raise _unplaceable(entry, error) from error
            else:
                return False


def _real_directories(parent: Path) -> list[Path]:
    """The real directories directly inside `parent`; an entry another process deletes meanwhile is skipped."""
    found: list[Path] = []
    for path in parent.iterdir():
        try:
            if stat.S_ISDIR(path.lstat().st_mode):
                found.append(path)
        except OSError:
            continue
    return found


def _sweep_trash_files(versions: Path) -> None:
    """Delete the old `.trash-*` files a replacement in place left inside the entries below `versions`.

    A file still in use cannot be deleted and stays for a later sweep. Only regular files in real directories are
    touched, so a symlink is never followed.
    """
    for version in _real_directories(versions):
        for entry in _real_directories(version):
            for file in entry.iterdir():
                if not file.name.startswith(".trash-"):
                    continue
                info = file.lstat()
                if stat.S_ISREG(info.st_mode) and time.time() - info.st_mtime >= LEFTOVER_AGE:
                    with contextlib.suppress(OSError):
                        file.unlink()


def _unplaceable(entry: Path, error: OSError) -> CacheError:
    return CacheError.unusable(entry, f"cannot move the new install into place: {error}")


def _is_denied(error: OSError) -> bool:
    """Access denied, or on Windows a sharing violation: another process holds the path."""
    return isinstance(error, PermissionError) or getattr(error, "winerror", None) == _SHARING_VIOLATION


def _create_private(directory: Path) -> None:
    """Create `directory` and its missing parents, each `0700`, whatever the umask."""
    try:
        _make_private(directory)
    except OSError as error:
        raise CacheError.io(directory, error) from error


def _make_private(directory: Path) -> None:
    if not directory.parent.exists():
        _make_private(directory.parent)
    directory.mkdir(mode=0o700, exist_ok=True)
    # `mkdir` applies the umask to the mode; `chmod` does not, so a umask of 0o277 cannot make the directory unusable.
    os.chmod(directory, 0o700)


def _check_root(root: Path) -> None:
    """Refuse a root another local user could rename entries in; `root` is resolved."""
    if sys.platform == "win32":
        return
    info = root.stat()
    problem = root_problem(info.st_uid, info.st_mode, os.geteuid())
    if problem is not None:
        raise CacheError.unusable(root, problem)


def _ownership_problem(info: os.stat_result) -> str | None:
    if sys.platform == "win32":
        return None
    if info.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
        return "the cache directory is writable by its group or by everyone; run `chmod go-w` on it"
    if info.st_uid != os.geteuid():
        return "the cache directory belongs to another user; remove it or choose another cache directory"
    return None


def _check_directory(directory: Path) -> Identity:
    """Refuse a symlink, a non-directory and, on POSIX, a group- or world-writable one or another user's."""
    try:
        info = directory.lstat()
    except OSError as error:
        raise CacheError.io(directory, error) from error
    if stat.S_ISLNK(info.st_mode):
        raise CacheError.unusable(directory, "the cache directory is a symbolic link; use a real directory")
    if not stat.S_ISDIR(info.st_mode):
        raise CacheError.unusable(directory, "the cache path is not a directory")
    problem = _ownership_problem(info)
    if problem is not None:
        raise CacheError.unusable(directory, problem)
    return info.st_dev, info.st_ino


def _hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def _sync_and_hash(path: Path) -> str:
    """Fsync and close the file, then return the lower-case hex sha256 of its content."""
    with path.open("r+b") as file:
        os.fsync(file.fileno())
    return _hash_file(path)


def _write_synced(path: Path, content: bytes) -> None:
    with path.open("wb") as file:
        file.write(content)
        file.flush()
        os.fsync(file.fileno())
