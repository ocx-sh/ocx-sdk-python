"""The bootstrap cache: layout, directory trust checks, installs, lost races and leftovers. Nothing here spawns."""

from __future__ import annotations

import errno
import hashlib
import json
import os
import stat
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path

import pytest
from _fakes import posix_only, symlink

from ocx_sdk._provision import cache as cache_module
from ocx_sdk._provision.cache import Cache, Installed, default_root, executable_name, matches_source, root_problem
from ocx_sdk._provision.errors import ArchiveError, CacheError, IncompatibleError
from ocx_sdk._provision.options import Options

VERSION = "0.7.0"
TARGET = "x86_64-unknown-linux-gnu"
ARCHIVE_SHA = "a" * 64
URL = "https://dist.invalid/v0.7.0/ocx.tar.gz"


def accept(binary: Path) -> None:
    """A validation callback that accepts every binary."""


def reject(binary: Path) -> None:
    raise IncompatibleError(binary, "the handshake failed")


def writing(content: bytes) -> Callable[[Path], None]:
    def write(binary: Path) -> None:
        binary.write_bytes(content)

    return write


def install(
    cache: Cache,
    *,
    content: bytes = b"binary",
    write: Callable[[Path], None] | None = None,
    validate: Callable[[Path], None] = accept,
    force: bool = False,
    version: str = VERSION,
    url: str = URL,
) -> Installed:
    return cache.install(
        version=version,
        target=TARGET,
        archive_sha256=ARCHIVE_SHA,
        url=url,
        force=force,
        write=write or writing(content),
        validate=validate,
    )


@pytest.fixture
def cache(tmp_path: Path) -> Cache:
    return Cache(tmp_path / "cache", sleep=lambda _seconds: None)


def versions_of(cache: Cache) -> Path:
    return cache.root / "ocx-sdk" / "v1"


def names(directory: Path) -> list[str]:
    return sorted(path.name for path in directory.iterdir())


class TestRoot:
    def test_the_default_root_is_the_per_os_cache_directory(self, tmp_path: Path):
        home = tmp_path / "home"
        xdg = tmp_path / "xdg"
        assert default_root("win32", {"LOCALAPPDATA": str(tmp_path)}) == tmp_path
        assert default_root("darwin", {"HOME": str(home)}) == home / "Library" / "Caches"
        assert default_root("linux", {"XDG_CACHE_HOME": str(xdg), "HOME": str(home)}) == xdg
        assert default_root("linux", {"HOME": str(home)}) == home / ".cache"
        assert default_root("freebsd", {"HOME": str(home)}) == home / ".cache"

    def test_a_relative_or_empty_variable_counts_as_unset(self, tmp_path: Path):
        assert default_root("linux", {"XDG_CACHE_HOME": "relative", "HOME": str(tmp_path)}) == tmp_path / ".cache"
        assert default_root("linux", {"XDG_CACHE_HOME": "", "HOME": str(tmp_path)}) == tmp_path / ".cache"
        assert default_root("win32", {"LOCALAPPDATA": "relative"}) is None
        assert default_root("darwin", {"HOME": "relative"}) is None

    def test_no_known_root_is_a_cache_error(self):
        assert default_root("linux", {}) is None
        with pytest.raises(CacheError, match=r"no cache directory is known.*Options\.cache_dir"):
            Cache.resolve(Options(environment={}).resolve())

    def test_resolve_prefers_the_option_and_makes_it_absolute(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.chdir(tmp_path)
        assert Cache.resolve(Options(cache_dir="relative", environment={}).resolve()).root == Path(
            os.path.abspath("relative")
        )
        environment = {"XDG_CACHE_HOME": str(tmp_path / "x"), "HOME": str(tmp_path), "LOCALAPPDATA": str(tmp_path)}
        expected = default_root(sys.platform, environment)
        assert Cache.resolve(Options(environment=environment).resolve()).root == expected

    def test_resolving_touches_nothing(self, tmp_path: Path):
        resolved = Cache.resolve(Options(cache_dir=tmp_path / "absent", environment={}).resolve())
        assert not resolved.root.exists()
        assert resolved.versions_dir() == tmp_path / "absent" / "ocx-sdk" / "v1"

    @pytest.mark.parametrize("version", ["../x", "a/b", "a\\b", ".tmp-x", "", "..", "1.0 0", "v\u00e9", "-1"])
    def test_a_version_outside_the_charset_is_refused_before_anything_is_written(self, cache: Cache, version: str):
        with pytest.raises(CacheError, match="is not a version name"):
            install(cache, version=version)
        assert not cache.root.exists()

    @pytest.mark.parametrize("target", ["../x", "a/b", "a\\b", ".tmp-x", "", "..", "x y", "t\u00e9", "-x"])
    def test_a_target_outside_the_charset_is_refused_before_anything_is_written(self, cache: Cache, target: str):
        with pytest.raises(CacheError, match="is not a target name"):
            cache.install(
                version=VERSION,
                target=target,
                archive_sha256=ARCHIVE_SHA,
                url=URL,
                write=writing(b"x"),
                validate=accept,
            )
        assert not cache.root.exists()

    @pytest.mark.parametrize("target", [TARGET, "aarch64-apple-darwin", "x86_64-pc-windows-msvc"])
    def test_a_release_target_names_an_entry(self, cache: Cache, target: str):
        assert cache.entry(VERSION, target) == versions_of(cache) / VERSION / target

    @pytest.mark.parametrize("version", ["0.7.0", "0.7.0-canary", "1.2.3+build.5", "10"])
    def test_a_plain_version_names_an_entry(self, cache: Cache, version: str):
        assert cache.entry(version, TARGET) == versions_of(cache) / version / TARGET


class TestTrust:
    def test_a_symlinked_root_is_accepted_and_the_cache_lands_in_the_link_target(self, tmp_path: Path):
        real = tmp_path / "real"
        real.mkdir()
        link = tmp_path / "link"
        symlink(link, real, directory=True)
        installed = install(Cache(link))
        assert installed.binary == real / "ocx-sdk" / "v1" / VERSION / TARGET / executable_name()

    def test_a_dangling_root_symlink_is_a_cache_error_naming_the_root(self, tmp_path: Path):
        link = tmp_path / "link"
        symlink(link, tmp_path / "absent", directory=True)
        with pytest.raises(CacheError, match="cannot be resolved") as caught:
            Cache(link).prepare()
        assert caught.value.path == link

    def test_a_root_that_is_a_file_is_refused(self, tmp_path: Path):
        file = tmp_path / "file"
        file.write_text("x")
        link = tmp_path / "link"
        symlink(link, file)
        for root in (file, link):
            with pytest.raises(CacheError, match="not a directory"):
                Cache(root).prepare()

    def test_a_root_below_a_file_is_a_cache_error(self, tmp_path: Path):
        blocker = tmp_path / "blocker"
        blocker.write_text("x")
        with pytest.raises(CacheError, match="cannot access") as caught:
            Cache(blocker / "root").prepare()
        assert caught.value.path == blocker / "root"

    def test_a_symlinked_layout_directory_is_refused(self, cache: Cache, tmp_path: Path):
        cache.root.mkdir()
        elsewhere = tmp_path / "elsewhere"
        elsewhere.mkdir()
        symlink(cache.root / "ocx-sdk", elsewhere, directory=True)
        with pytest.raises(CacheError, match="symbolic link"):
            cache.prepare()
        assert names(elsewhere) == []

    def test_a_symlinked_versions_directory_is_refused(self, cache: Cache, tmp_path: Path):
        (cache.root / "ocx-sdk").mkdir(parents=True, mode=0o700)
        elsewhere = tmp_path / "elsewhere"
        elsewhere.mkdir()
        symlink(cache.root / "ocx-sdk" / "v1", elsewhere, directory=True)
        with pytest.raises(CacheError, match="symbolic link"):
            cache.prepare()

    def test_a_layout_path_that_is_a_file_is_refused(self, cache: Cache):
        (cache.root / "ocx-sdk").parent.mkdir()
        (cache.root / "ocx-sdk").write_text("x")
        with pytest.raises(CacheError, match="not a directory"):
            cache.prepare()

    @posix_only
    @pytest.mark.parametrize("mode", [0o770, 0o707, 0o777])
    def test_a_group_or_world_writable_sdk_directory_is_refused(self, cache: Cache, mode: int):
        cache.prepare()
        os.chmod(cache.root / "ocx-sdk", mode)
        with pytest.raises(CacheError, match="writable by its group or by everyone"):
            cache.prepare()
        with pytest.raises(CacheError, match="writable by its group or by everyone"):
            cache.trusted_versions()

    @posix_only
    def test_a_directory_owned_by_another_uid_is_refused(self, cache: Cache, monkeypatch: pytest.MonkeyPatch):
        cache.prepare()
        monkeypatch.setattr(os, "geteuid", lambda: os.stat(cache.root).st_uid + 1)
        monkeypatch.setattr(cache_module, "_check_root", lambda root: None)
        with pytest.raises(CacheError, match="cache directory belongs to another user"):
            cache.prepare()

    def test_a_layout_directory_that_vanishes_while_it_is_checked_is_a_cache_error(
        self, cache: Cache, monkeypatch: pytest.MonkeyPatch
    ):
        cache.prepare()
        real = Path.lstat
        sdk = cache.root.resolve() / "ocx-sdk"

        def vanishing(path: Path) -> os.stat_result:
            if path == sdk:
                raise FileNotFoundError(errno.ENOENT, "gone", str(path))
            return real(path)

        monkeypatch.setattr(Path, "lstat", vanishing)
        with pytest.raises(CacheError, match="cannot access") as caught:
            cache.prepare()
        assert caught.value.path == sdk

    @posix_only
    def test_a_world_writable_root_without_the_sticky_bit_is_refused_and_the_other_modes_are_accepted(
        self, cache: Cache
    ):
        cache.root.mkdir()
        os.chmod(cache.root, 0o777)
        with pytest.raises(CacheError, match="writable by everyone"):
            cache.prepare()
        for mode in (0o1777, 0o755, 0o775):
            os.chmod(cache.root, mode)
            assert cache.prepare().versions == versions_of(cache).resolve()

    @posix_only
    def test_a_root_owned_by_another_user_is_refused(self, cache: Cache, monkeypatch: pytest.MonkeyPatch):
        cache.root.mkdir()
        owner = cache.root.stat().st_uid
        monkeypatch.setattr(os, "geteuid", lambda: owner + 1)
        with pytest.raises(CacheError, match="cache root belongs to another user"):
            cache.prepare()

    @posix_only
    @pytest.mark.parametrize(
        ("owner", "mode", "caller", "refused"),
        [
            (1000, 0o755, 1000, False),
            (1000, 0o775, 1000, False),
            (1000, 0o777, 1000, True),
            (1000, 0o1777, 1000, False),
            (0, 0o755, 1000, False),
            (0, 0o775, 1000, True),
            (0, 0o1775, 1000, False),
            (0, 0o777, 1000, True),
            (2000, 0o755, 1000, True),
            (2000, 0o1777, 1000, True),
            (0, 0o1777, 1000, False),
        ],
    )
    def test_the_root_rule_by_owner_and_mode(self, owner: int, mode: int, caller: int, refused: bool):
        problem = root_problem(owner, mode, caller)
        assert (problem is not None) is refused

    @posix_only
    def test_a_root_the_sdk_creates_under_umask_002_is_private_and_installs(self, tmp_path: Path):
        root = tmp_path / "new" / "deep" / "root"
        previous = os.umask(0o002)
        try:
            installed = install(Cache(root))
        finally:
            os.umask(previous)
        assert installed.binary.is_file()
        for directory in (root, root / "ocx-sdk", root / "ocx-sdk" / "v1", installed.entry.parent, installed.entry):
            assert stat.S_IMODE(directory.stat().st_mode) == 0o700
        assert stat.S_IMODE((tmp_path / "new").stat().st_mode) == 0o700

    def test_a_cache_directory_swapped_between_the_check_and_the_use_is_refused(self, cache: Cache, tmp_path: Path):
        trusted = cache.prepare()
        trusted.recheck()
        sdk = cache.root.resolve() / "ocx-sdk"
        sdk.rename(tmp_path / "moved")
        with pytest.raises(CacheError, match="cannot access"):
            trusted.recheck()
        sdk.mkdir(mode=0o700)
        with pytest.raises(CacheError, match="replaced after it was checked"):
            trusted.recheck()
        sdk.rmdir()
        symlink(sdk, tmp_path / "moved", directory=True)
        with pytest.raises(CacheError, match="replaced after it was checked"):
            trusted.recheck()

    def test_the_read_path_finds_nothing_in_a_cache_that_is_not_there(self, cache: Cache, tmp_path: Path):
        assert cache.trusted_versions() is None
        cache.root.mkdir()
        assert cache.trusted_versions() is None
        (cache.root / "ocx-sdk").mkdir(mode=0o700)
        assert cache.trusted_versions() is None
        link = Cache(tmp_path / "dangling")
        symlink(tmp_path / "dangling", tmp_path / "absent")
        assert link.trusted_versions() is None
        file = tmp_path / "file"
        file.write_text("x")
        assert Cache(file).trusted_versions() is None
        assert not (tmp_path / "absent").exists()

    def test_the_read_path_returns_what_prepare_made_and_creates_nothing(self, cache: Cache):
        prepared = cache.prepare()
        assert cache.trusted_versions() == prepared
        before = names(versions_of(cache))
        cache.trusted_versions()
        assert names(versions_of(cache)) == before == []

    def test_a_symlinked_cache_directory_is_refused_on_the_read_path(self, cache: Cache, tmp_path: Path):
        cache.prepare()
        (cache.root / "ocx-sdk").rename(tmp_path / "moved")
        symlink(cache.root / "ocx-sdk", tmp_path / "moved", directory=True)
        with pytest.raises(CacheError, match="symbolic link"):
            cache.trusted_versions()


class TestInstall:
    def test_an_install_lands_the_binary_and_its_source_record_in_one_directory(self, cache: Cache):
        installed = install(cache, content=b"the binary")
        assert not installed.reused
        assert installed.entry == versions_of(cache).resolve() / VERSION / TARGET
        assert installed.binary == installed.entry / executable_name()
        assert names(installed.entry) == sorted([executable_name(), "source.json"])
        assert installed.binary.read_bytes() == b"the binary"
        record = json.loads((installed.entry / "source.json").read_bytes())
        assert record == {
            "archive_sha256": ARCHIVE_SHA,
            "binary_sha256": hashlib.sha256(b"the binary").hexdigest(),
            "url": URL,
        }
        assert names(versions_of(cache)) == [VERSION]
        assert matches_source(installed.entry)

    def test_source_json_records_the_url_without_userinfo_or_query(self, cache: Cache):
        installed = install(cache, url="https://user:hunter2@host.invalid/a/ocx.tar.gz?token=secret#frag")
        text = (installed.entry / "source.json").read_text()
        assert json.loads(text)["url"] == "https://host.invalid/a/ocx.tar.gz"
        assert "hunter2" not in text and "secret" not in text

    def test_the_binary_is_validated_before_it_is_placed(self, cache: Cache):
        seen: list[Path] = []

        def validate(binary: Path) -> None:
            seen.append(binary)
            assert binary.read_bytes() == b"binary"
            assert (binary.parent / "source.json").is_file()
            assert not (versions_of(cache) / VERSION / TARGET).exists()

        installed = install(cache, validate=validate)
        assert len(seen) == 1 and seen[0].parent.name.startswith(".tmp-")
        assert installed.binary.is_file()

    def test_an_existing_usable_entry_is_reused_without_writing(self, cache: Cache):
        first = install(cache)
        validated: list[Path] = []

        def write(binary: Path) -> None:
            raise AssertionError("an entry that is in place is not written again")

        second = install(cache, write=write, validate=validated.append)
        assert second.reused and second.entry == first.entry
        assert validated == [first.binary]

    def test_an_entry_whose_binary_differs_from_source_json_is_dropped(self, cache: Cache):
        first = install(cache, content=b"original")
        first.binary.write_bytes(b"tampered")
        second = install(cache, content=b"fresh")
        assert not second.reused
        assert second.binary.read_bytes() == b"fresh"
        assert names(versions_of(cache)) == [VERSION]

    def test_an_entry_without_source_json_is_not_adopted(self, cache: Cache):
        first = install(cache, content=b"original")
        (first.entry / "source.json").unlink()
        assert not matches_source(first.entry)
        second = install(cache, content=b"fresh")
        assert not second.reused and second.binary.read_bytes() == b"fresh"

    def test_an_os_error_from_the_callback_on_a_cache_hit_is_a_cache_error(self, cache: Cache):
        first = install(cache)

        def broken(binary: Path) -> None:
            raise OSError(errno.ENOEXEC, "exec format error")

        with pytest.raises(CacheError, match="exec format error") as caught:
            install(cache, validate=broken)
        assert caught.value.path == first.binary

    def test_an_entry_that_fails_validation_is_replaced(self, cache: Cache):
        install(cache, content=b"original")
        second = install(
            cache, content=b"fresh", validate=lambda binary: None if binary.read_bytes() == b"fresh" else reject(binary)
        )
        assert not second.reused and second.binary.read_bytes() == b"fresh"

    @pytest.mark.parametrize(
        "record",
        [b"", b"{", b"[]", b"{}", b'{"binary_sha256": 5}', b'{"binary_sha256": "0"}', b'"text"'],
    )
    def test_a_missing_or_malformed_source_record_never_matches(self, cache: Cache, record: bytes):
        installed = install(cache)
        (installed.entry / "source.json").write_bytes(record)
        assert not matches_source(installed.entry)

    def test_a_record_naming_the_hash_in_upper_case_matches(self, cache: Cache):
        installed = install(cache)
        digest = hashlib.sha256(b"binary").hexdigest().upper()
        (installed.entry / "source.json").write_text(json.dumps({"binary_sha256": digest}))
        assert matches_source(installed.entry)

    def test_a_missing_binary_never_matches(self, cache: Cache):
        installed = install(cache)
        installed.binary.unlink()
        assert not matches_source(installed.entry)

    def test_force_installs_beside_the_old_entry_and_swaps_them(self, cache: Cache):
        first = install(cache, content=b"old")
        second = install(cache, content=b"new", force=True)
        assert not second.reused and second.entry == first.entry
        assert second.binary.read_bytes() == b"new"
        assert names(versions_of(cache)) == [VERSION]
        assert names(first.entry.parent) == [TARGET]

    def test_force_on_an_absent_entry_installs_it(self, cache: Cache):
        assert not install(cache, force=True).reused

    def test_a_failing_validation_leaves_no_staging_directory_and_no_entry(self, cache: Cache):
        with pytest.raises(IncompatibleError):
            install(cache, validate=reject)
        assert names(versions_of(cache)) == []

    def test_a_failing_write_leaves_no_staging_directory(self, cache: Cache):
        def write(binary: Path) -> None:
            binary.write_bytes(b"partial")
            raise ArchiveError.invalid("broken")

        with pytest.raises(ArchiveError):
            install(cache, write=write)
        assert names(versions_of(cache)) == []

    def test_a_write_that_cannot_touch_the_disk_is_a_cache_error(self, cache: Cache):
        def write(binary: Path) -> None:
            raise OSError(errno.ENOSPC, "no space left on device", str(binary))

        with pytest.raises(CacheError, match="no space left") as caught:
            install(cache, write=write)
        assert caught.value.path is not None and caught.value.path.name == executable_name()
        assert names(versions_of(cache)) == []

    def test_an_oserror_without_a_filename_names_the_entry(self, cache: Cache):
        def write(binary: Path) -> None:
            raise OSError("odd")

        with pytest.raises(CacheError) as caught:
            install(cache, write=write)
        assert caught.value.path == versions_of(cache).resolve() / VERSION / TARGET


class TestRaces:
    def winner_then(self, cache: Cache, after: Callable[[Installed], None]) -> Callable[[Path], None]:
        def write(binary: Path) -> None:
            after(install(cache, content=b"winner"))
            binary.write_bytes(b"loser")

        return write

    def test_a_lost_race_reuses_the_winner_and_removes_its_own_staging(self, cache: Cache):
        validated: list[Path] = []
        installed = install(cache, write=self.winner_then(cache, lambda winner: None), validate=validated.append)
        assert installed.reused
        assert installed.binary.read_bytes() == b"winner"
        assert names(versions_of(cache)) == [VERSION]
        assert len(validated) == 2

    def test_a_lost_race_to_a_broken_winner_replaces_it(self, cache: Cache):
        def tamper(winner: Installed) -> None:
            winner.binary.write_bytes(b"tampered")

        installed = install(cache, write=self.winner_then(cache, tamper))
        assert not installed.reused
        assert installed.binary.read_bytes() == b"loser"
        assert names(versions_of(cache)) == [VERSION]

    def test_a_winner_that_stays_broken_is_reported(self, cache: Cache, monkeypatch: pytest.MonkeyPatch):
        real = os.rename
        entry = versions_of(cache).resolve() / VERSION / TARGET

        def racing(source: str | os.PathLike[str], destination: str | os.PathLike[str]) -> None:
            if Path(source).name.startswith(".tmp-"):
                entry.mkdir(parents=True, exist_ok=True)
                (entry / "junk").write_text("x")
                raise OSError(errno.ENOTEMPTY, "directory not empty")
            real(source, destination)

        monkeypatch.setattr(os, "rename", racing)
        with pytest.raises(CacheError, match="cannot move the new install into place") as caught:
            install(cache)
        assert caught.value.path == entry
        assert not [name for name in names(versions_of(cache)) if name.startswith(".tmp-")]

    def test_access_denied_on_the_rename_is_retried_five_times_then_reported(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        sleeps: list[float] = []
        cache = Cache(tmp_path / "cache", sleep=sleeps.append)
        real = os.rename
        attempts: list[str] = []

        def denied(source: str | os.PathLike[str], destination: str | os.PathLike[str]) -> None:
            if Path(source).name.startswith(".tmp-"):
                attempts.append(str(source))
                raise PermissionError(errno.EACCES, "access denied")
            real(source, destination)

        monkeypatch.setattr(os, "rename", denied)
        with pytest.raises(CacheError, match="access denied"):
            install(cache)
        assert len(attempts) == 6 and sleeps == [0.1] * 5
        assert not [name for name in names(versions_of(cache)) if name.startswith(".tmp-")]

    def test_access_denied_that_clears_is_retried_until_it_works(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        sleeps: list[float] = []
        cache = Cache(tmp_path / "cache", sleep=sleeps.append)
        real = os.rename
        denials = [2]

        def flaky(source: str | os.PathLike[str], destination: str | os.PathLike[str]) -> None:
            if Path(source).name.startswith(".tmp-") and denials[0]:
                denials[0] -= 1
                raise PermissionError(errno.EACCES, "access denied")
            real(source, destination)

        monkeypatch.setattr(os, "rename", flaky)
        assert not install(cache).reused
        assert sleeps == [0.1, 0.1]

    def test_the_windows_sharing_violation_counts_as_denied(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        sleeps: list[float] = []
        cache = Cache(tmp_path / "cache", sleep=sleeps.append)
        real = os.rename
        denials = [1]

        def sharing(source: str | os.PathLike[str], destination: str | os.PathLike[str]) -> None:
            if Path(source).name.startswith(".tmp-") and denials[0]:
                denials[0] -= 1
                error = OSError(errno.EIO, "sharing violation")
                error.winerror = 32  # pyright: ignore[reportAttributeAccessIssue]
                raise error
            real(source, destination)

        monkeypatch.setattr(os, "rename", sharing)
        assert not install(cache).reused
        assert sleeps == [0.1]

    def test_any_other_rename_failure_with_an_absent_target_is_not_retried(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        sleeps: list[float] = []
        cache = Cache(tmp_path / "cache", sleep=sleeps.append)
        attempts = [0]

        def failing(source: str | os.PathLike[str], destination: str | os.PathLike[str]) -> None:
            attempts[0] += 1
            raise OSError(errno.EIO, "input/output error")

        monkeypatch.setattr(os, "rename", failing)
        with pytest.raises(CacheError, match="input/output error"):
            install(cache)
        assert attempts == [1] and sleeps == []

    def test_a_move_aside_that_lost_to_another_installer_is_fine(self, cache: Cache, monkeypatch: pytest.MonkeyPatch):
        first = install(cache)
        real = os.rename

        def lost(source: str | os.PathLike[str], destination: str | os.PathLike[str]) -> None:
            real(source, destination)
            raise OSError(errno.EBUSY, "another installer was faster")

        monkeypatch.setattr(os, "rename", lost)
        cache.move_aside(first.entry)
        assert not first.entry.exists()

    def test_a_move_aside_that_fails_is_a_cache_error(self, cache: Cache, monkeypatch: pytest.MonkeyPatch):
        first = install(cache)
        first.binary.write_bytes(b"tampered")

        def failing(source: str | os.PathLike[str], destination: str | os.PathLike[str]) -> None:
            raise OSError(errno.EBUSY, "device or resource busy")

        monkeypatch.setattr(os, "rename", failing)
        with pytest.raises(CacheError, match="cannot be moved aside") as caught:
            install(cache)
        assert caught.value.path == first.entry

    def test_a_move_aside_retries_while_a_reader_holds_the_entry(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        sleeps: list[float] = []
        cache = Cache(tmp_path / "cache", sleep=sleeps.append)
        first = install(cache)
        real = os.rename
        refusals = [2]

        def held(source: str | os.PathLike[str], destination: str | os.PathLike[str]) -> None:
            if refusals[0]:
                refusals[0] -= 1
                raise PermissionError(errno.EACCES, "a reader holds the entry")
            real(source, destination)

        monkeypatch.setattr(os, "rename", held)
        cache.move_aside(first.entry)
        assert not first.entry.exists()
        assert sleeps == [cache_module.DENIED_PAUSE] * 2

    @posix_only
    def test_move_aside_frees_the_name_and_ignores_a_failed_delete(self, cache: Cache):
        installed = install(cache)
        stuck = installed.entry / "stuck"
        stuck.mkdir()
        (stuck / "file").write_text("x")
        os.chmod(stuck, 0o500)
        try:
            cache.move_aside(installed.entry)
            assert not installed.entry.exists()
        finally:
            for trash in versions_of(cache).resolve().glob(".trash-*"):
                os.chmod(trash / "stuck", 0o700)

    def test_eight_threads_installing_leave_one_directory(self, cache: Cache):
        start = threading.Barrier(8)
        results: list[Installed] = []
        failures: list[BaseException] = []

        def worker() -> None:
            try:
                start.wait(timeout=10)
                results.append(install(cache, content=b"same bytes"))
            except BaseException as error:
                failures.append(error)

        threads = [threading.Thread(target=worker) for _ in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
        assert failures == []
        assert len(results) == 8
        assert {result.binary for result in results} == {
            versions_of(cache).resolve() / VERSION / TARGET / executable_name()
        }
        assert any(not result.reused for result in results)
        assert names(versions_of(cache)) == [VERSION]
        assert names(versions_of(cache) / VERSION) == [TARGET]
        assert names(versions_of(cache) / VERSION / TARGET) == sorted([executable_name(), "source.json"])
        assert matches_source(results[0].entry)


class TestSweep:
    @staticmethod
    def age(path: Path, seconds: float) -> None:
        moment = time.time() - seconds
        # Windows has no `follow_symlinks=False` for `utime`: it ages the target of a link, never the link.
        os.utime(path, (moment, moment), follow_symlinks=os.utime not in os.supports_follow_symlinks)

    def test_leftover_staging_older_than_an_hour_is_swept_and_a_symlink_is_not_followed(
        self, cache: Cache, tmp_path: Path
    ):
        installed = install(cache)
        versions = versions_of(cache).resolve()
        outside = tmp_path / "outside"
        outside.mkdir()
        (outside / "keep").write_text("x")
        (versions / ".tmp-old").mkdir()
        (versions / ".tmp-old" / "ocx").write_text("x")
        (versions / ".tmp-young").mkdir()
        (versions / ".trash-old").write_text("x")
        symlink(versions / ".tmp-link", outside, directory=True)
        (versions / "unrelated").write_text("x")
        can_age_a_link = os.utime in os.supports_follow_symlinks
        for name in (".tmp-old", ".trash-old") + ((".tmp-link",) if can_age_a_link else ()):
            self.age(versions / name, 2 * 3600)
        self.age(versions / ".tmp-young", 3500)
        cache.sweep_leftovers()
        # Where a link cannot be aged it stays young, so only "not followed" is checked there.
        kept = [".tmp-young", "unrelated", VERSION] + ([] if can_age_a_link else [".tmp-link"])
        assert names(versions) == sorted(kept)
        assert (outside / "keep").read_text() == "x"
        assert installed.binary.is_file()

    def test_the_sweep_deletes_old_trash_files_inside_entries_and_keeps_young_ones_and_other_files(self, cache: Cache):
        entry = install(cache).entry
        for name, age in ((".trash-1-ocx", 3660), (".trash-2-ocx", 3540), ("notes", 3660)):
            (entry / name).write_text("x")
            self.age(entry / name, age)
        cache.sweep_leftovers()
        assert names(entry) == sorted([".trash-2-ocx", "notes", executable_name(), "source.json"])

    def test_the_sweep_tolerates_a_trash_file_that_is_still_in_use(self, cache: Cache, monkeypatch: pytest.MonkeyPatch):
        entry = install(cache).entry
        for name in (".trash-busy-ocx", ".trash-free-ocx"):
            (entry / name).write_text("x")
            self.age(entry / name, 2 * 3600)
        real = os.unlink

        def unlink(path: str | os.PathLike[str], *args: object, **kwargs: object) -> None:
            if Path(path).name == ".trash-busy-ocx":
                raise PermissionError(errno.EACCES, "in use")
            real(path, *args, **kwargs)  # type: ignore[arg-type]

        monkeypatch.setattr(os, "unlink", unlink)
        cache.sweep_leftovers()
        assert (entry / ".trash-busy-ocx").exists() and not (entry / ".trash-free-ocx").exists()

    def test_the_trash_sweep_touches_only_regular_files_in_real_directories(self, cache: Cache, tmp_path: Path):
        entry = install(cache).entry
        versions = versions_of(cache).resolve()
        outside = tmp_path / "outside"
        outside.mkdir()
        (outside / ".trash-x").write_text("x")
        self.age(outside / ".trash-x", 2 * 3600)
        symlink(versions / "linked", outside, directory=True)
        symlink(versions / VERSION / "linked", outside, directory=True)
        (entry / ".trash-dir").mkdir()
        (versions / "stray").write_text("x")
        cache.sweep_leftovers()
        assert (outside / ".trash-x").exists() and (entry / ".trash-dir").exists()

    def test_a_directory_that_vanishes_during_the_trash_sweep_is_skipped(
        self, cache: Cache, monkeypatch: pytest.MonkeyPatch
    ):
        entry = install(cache).entry
        versions = versions_of(cache).resolve()
        (versions / "gone").mkdir()
        (entry / ".trash-old").write_text("x")
        self.age(entry / ".trash-old", 2 * 3600)
        real = Path.lstat

        def vanishing(path: Path) -> os.stat_result:
            if path.name == "gone":
                raise FileNotFoundError(errno.ENOENT, "deleted by another process")
            return real(path)

        monkeypatch.setattr(Path, "lstat", vanishing)
        cache.sweep_leftovers()
        assert not (entry / ".trash-old").exists()

    def test_a_sweep_of_a_cache_that_is_not_there_does_nothing(self, cache: Cache):
        cache.sweep_leftovers()
        assert not cache.root.exists()

    @posix_only
    def test_a_sweep_leaves_an_untrusted_cache_alone(self, cache: Cache):
        versions = cache.prepare().versions
        (versions / ".tmp-old").mkdir()
        self.age(versions / ".tmp-old", 2 * 3600)
        os.chmod(cache.root / "ocx-sdk", 0o777)
        cache.sweep_leftovers()
        assert (versions / ".tmp-old").exists()

    def test_a_sweep_stops_when_the_cache_directory_was_swapped(self, cache: Cache, monkeypatch: pytest.MonkeyPatch):
        versions = cache.prepare().versions
        (versions / ".tmp-old").mkdir()
        self.age(versions / ".tmp-old", 2 * 3600)

        def swapped(_trusted: cache_module.Trusted) -> None:
            raise CacheError.unusable(versions, "the cache directory was replaced after it was checked; retry")

        monkeypatch.setattr(cache_module.Trusted, "recheck", swapped)
        cache.sweep_leftovers()
        assert (versions / ".tmp-old").exists()


class TestInPlace:
    """The install rule for a binary that cannot be replaced by renaming its directory (Windows while it runs)."""

    @staticmethod
    def blocking(entry: Path, calls: list[tuple[Path, Path]], *, fail: Callable[[Path, Path], bool] | None = None):
        real = os.rename

        def rename(source: str | os.PathLike[str], destination: str | os.PathLike[str]) -> None:
            calls.append((Path(source), Path(destination)))
            if Path(source) == entry:
                raise PermissionError(errno.EACCES, "the directory is in use")
            if fail is not None and fail(Path(source), Path(destination)):
                raise OSError(errno.EIO, "input/output error")
            real(source, destination)

        return rename

    def entry_of(self, cache: Cache) -> Path:
        return versions_of(cache).resolve() / VERSION / TARGET

    def test_a_forced_install_replaces_the_entry_in_place_when_its_directory_cannot_be_renamed(
        self, cache: Cache, monkeypatch: pytest.MonkeyPatch
    ):
        first = install(cache, content=b"old")
        calls: list[tuple[Path, Path]] = []
        monkeypatch.setattr(os, "rename", self.blocking(first.entry, calls))
        forced = cache.install(
            version=VERSION,
            target=TARGET,
            archive_sha256=ARCHIVE_SHA,
            url=URL,
            force=True,
            in_place_when_blocked=True,
            write=writing(b"new"),
            validate=accept,
        )
        assert not forced.reused and forced.entry == first.entry
        assert forced.binary.read_bytes() == b"new"
        assert matches_source(first.entry)
        assert any(
            (source == first.binary and destination.name.startswith(".trash-") and destination.name.endswith("ocx"))
            or (source == first.binary and destination.name.endswith("ocx.exe"))
            for source, destination in calls
        ), "the old binary went to a `.trash-` name"
        assert names(versions_of(cache)) == [VERSION], "no staging directory is left"
        assert names(first.entry) == sorted([executable_name(), "source.json"])

    def test_an_unusable_entry_that_cannot_be_renamed_is_replaced_in_place(
        self, cache: Cache, monkeypatch: pytest.MonkeyPatch
    ):
        first = install(cache, content=b"old")
        # The binary of one installer beside the record of another: what two replacements at once can leave.
        first.binary.write_bytes(b"other")
        monkeypatch.setattr(os, "rename", self.blocking(first.entry, []))
        with pytest.raises(CacheError, match="cannot be moved aside"):
            install(cache, content=b"new")
        assert first.binary.read_bytes() == b"other", "without the choice the entry is left as it was"
        repaired = cache.install(
            version=VERSION,
            target=TARGET,
            archive_sha256=ARCHIVE_SHA,
            url=URL,
            in_place_when_blocked=True,
            write=writing(b"new"),
            validate=accept,
        )
        assert not repaired.reused and repaired.entry == first.entry
        assert repaired.binary.read_bytes() == b"new"
        assert matches_source(first.entry)
        assert names(versions_of(cache)) == [VERSION], "no staging directory is left"
        assert names(first.entry) == sorted([executable_name(), "source.json"])

    def test_a_forced_install_without_the_choice_reports_the_blocked_directory(
        self, cache: Cache, monkeypatch: pytest.MonkeyPatch
    ):
        first = install(cache, content=b"old")
        monkeypatch.setattr(os, "rename", self.blocking(first.entry, []))
        with pytest.raises(CacheError, match="cannot be moved aside"):
            install(cache, content=b"new", force=True)
        assert first.binary.read_bytes() == b"old"

    @pytest.mark.parametrize("step", ["source.json", "binary", "new-binary", "new-record"])
    def test_a_failing_step_names_itself_and_leaves_the_entry_unusable_after_the_first(
        self, cache: Cache, monkeypatch: pytest.MonkeyPatch, step: str
    ):
        first = install(cache, content=b"old")
        entry = first.entry

        def fail(source: Path, destination: Path) -> bool:
            return {
                "source.json": source == entry / "source.json",
                "binary": source == entry / executable_name(),
                "new-binary": destination == entry / executable_name(),
                "new-record": destination == entry / "source.json" and source.parent != entry,
            }[step]

        calls: list[tuple[Path, Path]] = []
        monkeypatch.setattr(os, "rename", self.blocking(entry, calls, fail=fail))
        with pytest.raises(CacheError, match="cannot replace the install in place") as caught:
            cache.install(
                version=VERSION,
                target=TARGET,
                archive_sha256=ARCHIVE_SHA,
                url=URL,
                force=True,
                in_place_when_blocked=True,
                write=writing(b"new"),
                validate=accept,
            )
        assert caught.value.path == entry
        # A failure of the first step changed nothing; every later one leaves the entry without a valid record.
        assert matches_source(entry) == (step == "source.json")
        assert names(versions_of(cache)) == [VERSION], "no staging directory is left"

    def test_an_entry_already_missing_its_files_is_still_replaced(self, cache: Cache, monkeypatch: pytest.MonkeyPatch):
        first = install(cache, content=b"old")
        (first.entry / "source.json").unlink()
        first.binary.unlink()
        monkeypatch.setattr(os, "rename", self.blocking(first.entry, []))
        forced = cache.install(
            version=VERSION,
            target=TARGET,
            archive_sha256=ARCHIVE_SHA,
            url=URL,
            force=True,
            in_place_when_blocked=True,
            write=writing(b"new"),
            validate=accept,
        )
        assert forced.binary.read_bytes() == b"new" and matches_source(forced.entry)

    def test_the_new_binary_is_retried_while_another_process_holds_the_path(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        sleeps: list[float] = []
        cache = Cache(tmp_path / "cache", sleep=sleeps.append)
        first = install(cache, content=b"old")
        denied = [True] * 3
        real = self.blocking(first.entry, [])

        def rename(source: str | os.PathLike[str], destination: str | os.PathLike[str]) -> None:
            if Path(destination) == first.binary and Path(source).parent != first.entry and denied:
                denied.pop()
                raise PermissionError(errno.EACCES, "held")
            real(source, destination)

        monkeypatch.setattr(os, "rename", rename)
        forced = cache.install(
            version=VERSION,
            target=TARGET,
            archive_sha256=ARCHIVE_SHA,
            url=URL,
            force=True,
            in_place_when_blocked=True,
            write=writing(b"new"),
            validate=accept,
        )
        assert forced.binary.read_bytes() == b"new"
        # The blocked entry directory is retried first, then the new binary three times.
        assert sleeps == [cache_module.DENIED_PAUSE] * (cache_module.DENIED_RETRIES + 3)

    def test_two_forcing_installers_converge_on_one_final_binary(self, cache: Cache, monkeypatch: pytest.MonkeyPatch):
        first = install(cache, content=b"old")
        monkeypatch.setattr(os, "rename", self.blocking(first.entry, []))
        start = threading.Barrier(2)
        failures: list[BaseException] = []

        def worker(content: bytes) -> None:
            try:
                start.wait(timeout=10)
                cache.install(
                    version=VERSION,
                    target=TARGET,
                    archive_sha256=ARCHIVE_SHA,
                    url=URL,
                    force=True,
                    in_place_when_blocked=True,
                    write=writing(content),
                    validate=accept,
                )
            except CacheError:
                # The other installer renamed a file this one meant to move; the loser reports it, never corrupts.
                pass
            except BaseException as error:
                failures.append(error)

        threads = [threading.Thread(target=worker, args=(content,)) for content in (b"one", b"two")]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
        assert failures == []
        # Two replacements at once can leave the binary of one beside the record of the other. The next install
        # finds that entry unusable and replaces it in place, as `ensure` asks for on Windows.
        final = cache.install(
            version=VERSION,
            target=TARGET,
            archive_sha256=ARCHIVE_SHA,
            url=URL,
            in_place_when_blocked=True,
            write=writing(b"one"),
            validate=accept,
        )
        assert final.binary.read_bytes() in {b"old", b"one", b"two"}
        assert matches_source(final.entry)
        assert names(versions_of(cache)) == [VERSION]

    @pytest.mark.parametrize("in_place", [False, True])
    def test_no_partial_binary_is_ever_visible_at_the_final_path(
        self, cache: Cache, monkeypatch: pytest.MonkeyPatch, in_place: bool
    ):
        cache = Cache(cache.root)  # real pauses: on Windows a reader blocks a rename for an instant, then it retries
        first = install(cache, content=b"o" * 300_000)
        if in_place:
            monkeypatch.setattr(os, "rename", self.blocking(first.entry, []))
        new = b"n" * 300_000
        stop = threading.Event()
        seen: set[int] = set()

        def watch() -> None:
            while not stop.is_set():
                try:
                    seen.add(len(first.binary.read_bytes()))
                except OSError:
                    pass
                time.sleep(0.001)  # a reader that spins without a gap would starve every rename on Windows

        def slow(binary: Path) -> None:
            with binary.open("wb") as file:
                for start in range(0, len(new), 30_000):
                    file.write(new[start : start + 30_000])
                    time.sleep(0.005)

        watcher = threading.Thread(target=watch)
        watcher.start()
        try:
            cache.install(
                version=VERSION,
                target=TARGET,
                archive_sha256=ARCHIVE_SHA,
                url=URL,
                force=True,
                in_place_when_blocked=in_place,
                write=slow,
                validate=accept,
            )
        finally:
            stop.set()
            watcher.join(timeout=10)
        assert seen <= {0, 300_000}, f"a partial binary was visible: {sorted(seen)}"
        assert first.binary.read_bytes() == new


def test_executable_name_follows_the_platform():
    assert executable_name() == ("ocx.exe" if sys.platform == "win32" else "ocx")


def test_a_cache_hit_validates_through_the_callback_of_the_caller(cache: Cache):
    install(cache)
    with pytest.raises(IncompatibleError):
        cache.install(
            version=VERSION,
            target=TARGET,
            archive_sha256=ARCHIVE_SHA,
            url=URL,
            force=False,
            write=writing(b"binary"),
            validate=reject,
        )
