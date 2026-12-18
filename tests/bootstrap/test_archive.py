"""Single-member extraction of the `ocx` binary from a release archive."""

from __future__ import annotations

import gzip
import io
import stat
import sys
import tarfile
import zipfile
from collections.abc import Sequence
from pathlib import Path

import pytest

from ocx_sdk._provision.archive import METADATA_CAP, extract_binary
from ocx_sdk._provision.errors import ArchiveError, CacheError
from ocx_sdk._provision.manifest import ArchiveKind

BINARY = b"#!/bin/sh\nexit 0\n"


def tar_gz(path: Path, members: Sequence[tuple[str, bytes, bytes | str]]) -> Path:
    """Write a `.tar.gz`; a member is (name, type flag, content), and the content of a link is its target."""
    with tarfile.open(path, "w:gz") as archive:
        for name, kind, content in members:
            info = tarfile.TarInfo(name)
            info.type = kind
            if kind in (tarfile.SYMTYPE, tarfile.LNKTYPE):
                info.linkname = content.decode() if isinstance(content, bytes) else content
                archive.addfile(info)
            elif kind == tarfile.DIRTYPE:
                archive.addfile(info)
            else:
                data = content if isinstance(content, bytes) else content.encode()
                info.size = len(data)
                archive.addfile(info, io.BytesIO(data))
    return path


def regular(name: str, content: bytes = BINARY) -> tuple[str, bytes, bytes]:
    return name, tarfile.REGTYPE, content


def zip_file(path: Path, entries: Sequence[tuple[str, bytes]]) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        for name, content in entries:
            archive.writestr(name, content)
    return path


def extract(archive: Path, kind: ArchiveKind, tmp_path: Path, **limits: int) -> Path:
    destination = tmp_path / "out" / "ocx"
    destination.parent.mkdir(parents=True, exist_ok=True)
    extract_binary(archive, kind, destination, **limits)
    return destination


class TestTarGz:
    def test_single_ocx_member_is_written_with_mode_0755(self, tmp_path: Path):
        archive = tar_gz(tmp_path / "a.tar.gz", [regular("ocx")])
        destination = extract(archive, ArchiveKind.TAR_GZ, tmp_path)
        assert destination.read_bytes() == BINARY
        if sys.platform != "win32":
            assert stat.S_IMODE(destination.stat().st_mode) == 0o755

    def test_a_leading_dot_slash_still_names_the_member(self, tmp_path: Path):
        archive = tar_gz(tmp_path / "a.tar.gz", [regular("./ocx")])
        assert extract(archive, ArchiveKind.TAR_GZ, tmp_path).read_bytes() == BINARY

    def test_symlinks_and_other_members_are_ignored(self, tmp_path: Path):
        archive = tar_gz(
            tmp_path / "a.tar.gz",
            [
                ("ocx-dir", tarfile.DIRTYPE, b""),
                ("link", tarfile.SYMTYPE, "/etc/passwd"),
                ("hard", tarfile.LNKTYPE, "ocx"),
                regular("README", b"readme"),
                regular("ocx"),
            ],
        )
        destination = extract(archive, ArchiveKind.TAR_GZ, tmp_path)
        assert destination.read_bytes() == BINARY
        assert [p.name for p in destination.parent.iterdir()] == ["ocx"]

    @pytest.mark.parametrize("name", ["bin/ocx", "../ocx", "/ocx", "ocx.exe", "OCX"])
    def test_nested_and_traversal_names_do_not_match(self, tmp_path: Path, name: str):
        archive = tar_gz(tmp_path / "a.tar.gz", [regular(name)])
        with pytest.raises(ArchiveError, match="no `ocx` file"):
            extract(archive, ArchiveKind.TAR_GZ, tmp_path)

    def test_a_symlink_named_ocx_is_not_a_regular_member(self, tmp_path: Path):
        archive = tar_gz(tmp_path / "a.tar.gz", [("ocx", tarfile.SYMTYPE, "/bin/sh")])
        with pytest.raises(ArchiveError, match="no `ocx` file"):
            extract(archive, ArchiveKind.TAR_GZ, tmp_path)
        assert not (tmp_path / "out" / "ocx").exists()

    def test_no_regular_ocx_member_is_an_archive_error(self, tmp_path: Path):
        archive = tar_gz(tmp_path / "a.tar.gz", [regular("README")])
        with pytest.raises(ArchiveError, match="no `ocx` file"):
            extract(archive, ArchiveKind.TAR_GZ, tmp_path)

    def test_two_matching_members_is_an_archive_error_and_leaves_no_file(self, tmp_path: Path):
        archive = tar_gz(tmp_path / "a.tar.gz", [regular("ocx"), regular("./ocx", b"other")])
        with pytest.raises(ArchiveError, match="more than one `ocx` file"):
            extract(archive, ArchiveKind.TAR_GZ, tmp_path)
        assert not (tmp_path / "out" / "ocx").exists()

    def test_member_past_the_cap_is_refused_and_leaves_no_file(self, tmp_path: Path):
        archive = tar_gz(tmp_path / "a.tar.gz", [regular("ocx", b"x" * 33)])
        with pytest.raises(ArchiveError, match="larger than the limit of 32 bytes") as caught:
            extract(archive, ArchiveKind.TAR_GZ, tmp_path, member_cap=32)
        assert caught.value.limit == 32
        assert not (tmp_path / "out" / "ocx").exists()

    def test_a_member_at_the_cap_is_written(self, tmp_path: Path):
        archive = tar_gz(tmp_path / "a.tar.gz", [regular("ocx", b"x" * 32)])
        assert len(extract(archive, ArchiveKind.TAR_GZ, tmp_path, member_cap=32).read_bytes()) == 32

    def test_decompressed_bytes_of_other_members_count_toward_the_stream_cap(self, tmp_path: Path):
        archive = tar_gz(tmp_path / "a.tar.gz", [regular("padding", b"\0" * 4096), regular("ocx")])
        with pytest.raises(ArchiveError, match="decompressed archive is larger than the limit of 2048 bytes") as caught:
            extract(archive, ArchiveKind.TAR_GZ, tmp_path, stream_cap=2048)
        assert caught.value.limit == 2048
        assert not (tmp_path / "out" / "ocx").exists()

    def test_a_file_that_is_not_gzip_is_an_archive_error(self, tmp_path: Path):
        path = tmp_path / "a.tar.gz"
        path.write_bytes(b"this is not gzip")
        with pytest.raises(ArchiveError, match=r"cannot be read as tar\.gz"):
            extract(path, ArchiveKind.TAR_GZ, tmp_path)

    def test_gzip_that_is_not_tar_is_an_archive_error(self, tmp_path: Path):
        path = tmp_path / "a.tar.gz"
        path.write_bytes(gzip.compress(b"plain text, not a tar stream" * 40))
        with pytest.raises(ArchiveError, match=r"cannot be read as tar\.gz"):
            extract(path, ArchiveKind.TAR_GZ, tmp_path)

    def test_a_truncated_archive_is_an_archive_error_and_leaves_no_file(self, tmp_path: Path):
        whole = tar_gz(tmp_path / "whole.tar.gz", [regular("ocx", b"x" * 20000)]).read_bytes()
        path = tmp_path / "a.tar.gz"
        path.write_bytes(whole[: len(whole) // 2])
        with pytest.raises(ArchiveError, match=r"cannot be read as tar\.gz"):
            extract(path, ArchiveKind.TAR_GZ, tmp_path)
        assert not (tmp_path / "out" / "ocx").exists()

    def test_a_tar_header_past_the_metadata_cap_is_refused_before_it_is_read(self, tmp_path: Path):
        path = tmp_path / "a.tar.gz"
        with tarfile.open(path, "w:gz", format=tarfile.PAX_FORMAT) as archive:
            info = tarfile.TarInfo("ocx")
            info.size = len(BINARY)
            info.pax_headers = {"comment": "x" * (METADATA_CAP + 1)}
            archive.addfile(info, io.BytesIO(BINARY))
        with pytest.raises(ArchiveError, match=f"larger than the limit of {METADATA_CAP} bytes") as caught:
            extract(path, ArchiveKind.TAR_GZ, tmp_path)
        assert caught.value.limit == METADATA_CAP
        assert not (tmp_path / "out" / "ocx").exists()

    def test_a_gnu_long_name_past_the_metadata_cap_is_refused(self, tmp_path: Path):
        path = tmp_path / "a.tar.gz"
        with tarfile.open(path, "w:gz", format=tarfile.GNU_FORMAT) as archive:
            info = tarfile.TarInfo("d" * (METADATA_CAP + 1))
            info.size = len(BINARY)
            archive.addfile(info, io.BytesIO(BINARY))
        with pytest.raises(ArchiveError, match=f"larger than the limit of {METADATA_CAP} bytes"):
            extract(path, ArchiveKind.TAR_GZ, tmp_path)

    def test_small_long_name_headers_are_read_and_their_members_skipped(self, tmp_path: Path):
        path = tmp_path / "a.tar.gz"
        with tarfile.open(path, "w:gz", format=tarfile.GNU_FORMAT) as archive:
            for name, content in (("d/" * 150 + "file", b"x"), ("ocx", BINARY)):
                info = tarfile.TarInfo(name)
                info.size = len(content)
                archive.addfile(info, io.BytesIO(content))
        assert extract(path, ArchiveKind.TAR_GZ, tmp_path).read_bytes() == BINARY

    def test_extractall_is_never_called(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
        def forbidden(*args: object, **kwargs: object) -> None:
            raise AssertionError("extraction through the archive library is forbidden")

        for owner, names in (
            (tarfile.TarFile, ("extractall", "extract")),
            (zipfile.ZipFile, ("extractall", "extract")),
        ):
            for name in names:
                monkeypatch.setattr(owner, name, forbidden)
        tar = tar_gz(tmp_path / "a.tar.gz", [regular("ocx")])
        zipped = zip_file(tmp_path / "a.zip", [("ocx.exe", BINARY)])
        assert extract(tar, ArchiveKind.TAR_GZ, tmp_path).read_bytes() == BINARY
        assert extract(zipped, ArchiveKind.ZIP, tmp_path / "second").read_bytes() == BINARY


class TestZip:
    def test_zip_member_is_ocx_exe(self, tmp_path: Path):
        archive = zip_file(tmp_path / "a.zip", [("ocx.exe", BINARY)])
        destination = extract(archive, ArchiveKind.ZIP, tmp_path)
        assert destination.read_bytes() == BINARY

    def test_a_member_named_ocx_is_not_the_zip_member(self, tmp_path: Path):
        archive = zip_file(tmp_path / "a.zip", [("ocx", BINARY)])
        with pytest.raises(ArchiveError, match=r"no `ocx\.exe` file"):
            extract(archive, ArchiveKind.ZIP, tmp_path)

    def test_a_duplicate_ocx_exe_is_an_archive_error_and_leaves_no_file(self, tmp_path: Path):
        archive = tmp_path / "a.zip"
        with pytest.warns(UserWarning, match="Duplicate name"), zipfile.ZipFile(archive, "w") as zf:
            zf.writestr("ocx.exe", BINARY)
            zf.writestr("ocx.exe", b"other")
        with pytest.raises(ArchiveError, match=r"more than one `ocx\.exe` file"):
            extract(archive, ArchiveKind.ZIP, tmp_path)
        assert not (tmp_path / "out" / "ocx").exists()

    @pytest.mark.parametrize("name", ["bin/ocx.exe", "../ocx.exe", "/ocx.exe", "ocx.exe/"])
    def test_traversal_nested_and_directory_names_never_match(self, tmp_path: Path, name: str):
        archive = zip_file(tmp_path / "a.zip", [(name, BINARY)])
        with pytest.raises(ArchiveError, match=r"no `ocx\.exe` file"):
            extract(archive, ArchiveKind.ZIP, tmp_path)

    def test_a_symlink_named_ocx_exe_is_ignored(self, tmp_path: Path):
        archive = tmp_path / "a.zip"
        link = zipfile.ZipInfo("ocx.exe")
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        with zipfile.ZipFile(archive, "w") as zf:
            zf.writestr(link, "C:/Windows/System32/cmd.exe")
        with pytest.raises(ArchiveError, match=r"no `ocx\.exe` file"):
            extract(archive, ArchiveKind.ZIP, tmp_path)

    def test_member_past_the_cap_is_refused_and_leaves_no_file(self, tmp_path: Path):
        archive = zip_file(tmp_path / "a.zip", [("ocx.exe", b"x" * 33)])
        with pytest.raises(ArchiveError, match="larger than the limit of 32 bytes"):
            extract(archive, ArchiveKind.ZIP, tmp_path, member_cap=32)
        assert not (tmp_path / "out" / "ocx").exists()

    def test_a_file_that_is_not_a_zip_is_an_archive_error(self, tmp_path: Path):
        path = tmp_path / "a.zip"
        path.write_bytes(b"this is not a zip")
        with pytest.raises(ArchiveError, match="cannot be read as zip"):
            extract(path, ArchiveKind.ZIP, tmp_path)

    def test_a_member_with_a_bad_checksum_is_an_archive_error_and_leaves_no_file(self, tmp_path: Path):
        path = tmp_path / "a.zip"
        zip_file(path, [("ocx.exe", b"payload" * 100)])
        raw = bytearray(path.read_bytes())
        raw[raw.index(b"payload") + 3] ^= 0xFF
        path.write_bytes(raw)
        with pytest.raises(ArchiveError, match="cannot be read as zip"):
            extract(path, ArchiveKind.ZIP, tmp_path)
        assert not (tmp_path / "out" / "ocx").exists()


class TestIo:
    @pytest.mark.parametrize("kind", list(ArchiveKind))
    def test_an_existing_destination_is_refused_and_left_as_it_was(self, tmp_path: Path, kind: ArchiveKind):
        archive = (
            tar_gz(tmp_path / "a.tar.gz", [regular("ocx")])
            if kind is ArchiveKind.TAR_GZ
            else zip_file(tmp_path / "a.zip", [("ocx.exe", BINARY)])
        )
        destination = tmp_path / "out" / "ocx"
        destination.parent.mkdir()
        destination.write_bytes(b"precious")
        with pytest.raises(CacheError) as caught:
            extract_binary(archive, kind, destination)
        assert caught.value.path == destination
        assert destination.read_bytes() == b"precious"

    @pytest.mark.skipif(sys.platform == "win32", reason="creating a symlink needs a privilege on Windows")
    def test_a_destination_that_is_a_symlink_is_never_written_through(self, tmp_path: Path):
        archive = tar_gz(tmp_path / "a.tar.gz", [regular("ocx")])
        target = tmp_path / "victim"
        destination = tmp_path / "out" / "ocx"
        destination.parent.mkdir()
        destination.symlink_to(target)
        with pytest.raises(CacheError):
            extract_binary(archive, ArchiveKind.TAR_GZ, destination)
        assert not target.exists()
        assert destination.is_symlink()

    @pytest.mark.parametrize("kind", list(ArchiveKind))
    def test_a_missing_archive_is_a_cache_error_naming_it(self, tmp_path: Path, kind: ArchiveKind):
        with pytest.raises(CacheError) as caught:
            extract(tmp_path / "absent", kind, tmp_path)
        assert caught.value.path == tmp_path / "absent"

    def test_an_unwritable_destination_is_a_cache_error_naming_it(self, tmp_path: Path):
        archive = tar_gz(tmp_path / "a.tar.gz", [regular("ocx")])
        destination = tmp_path / "missing-directory" / "ocx"
        with pytest.raises(CacheError) as caught:
            extract_binary(archive, ArchiveKind.TAR_GZ, destination)
        assert caught.value.path == destination
