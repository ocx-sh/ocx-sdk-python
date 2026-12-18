"""Single-member extraction of the `ocx` binary from a release archive.

The archive comes from the network, so no entry path is ever joined to a directory and `extractall` is never called:
entries are iterated, one regular file is matched by its exact name, and only its bytes are copied, through a bound,
to the destination. Symlinks, hard links, directories and every other entry are ignored and never extracted.
"""

from __future__ import annotations

import gzip
import io
import os
import stat
import tarfile
import zipfile
import zlib
from pathlib import Path, PurePosixPath
from typing import IO, Final, cast

from .errors import ArchiveError, CacheError
from .files import create_new
from .manifest import ArchiveKind

MEMBER_CAP: Final = 512 * 1024 * 1024
"""The most decompressed bytes accepted from the `ocx` member."""

STREAM_CAP: Final = MEMBER_CAP + 64 * 1024 * 1024
"""The most decompressed bytes read from a whole tar stream: the member plus headers, padding and other members."""

METADATA_CAP: Final = 1024 * 1024
"""The most bytes one tar header body (extended attributes, a long name) may declare; the reader holds it in memory."""

_METADATA_TYPES: Final = (
    tarfile.XHDTYPE,
    tarfile.XGLTYPE,
    tarfile.SOLARIS_XHDTYPE,
    tarfile.GNUTYPE_LONGNAME,
    tarfile.GNUTYPE_LONGLINK,
)

TAR_MEMBER: Final = "ocx"
ZIP_MEMBER: Final = "ocx.exe"
_CHUNK: Final = 64 * 1024


class _BoundedTarInfo(tarfile.TarInfo):
    """A tar header that refuses a metadata body past `METADATA_CAP` before `tarfile` reads it into memory."""

    # `_proc_member` is the step of `tarfile` that reads a header body, in every supported Python; no public hook
    # sees the declared size first.
    def _proc_member(self, archive: tarfile.TarFile) -> object:
        if self.type in _METADATA_TYPES and self.size > METADATA_CAP:
            raise ArchiveError.too_large("a tar header", METADATA_CAP)
        return super()._proc_member(archive)  # pyright: ignore[reportAttributeAccessIssue, reportUnknownMemberType, reportUnknownVariableType]


class _CappedReader:
    """Passes at most `cap` bytes through, then raises `ArchiveError`; the bound counts decompressed bytes."""

    def __init__(self, source: io.BufferedIOBase, cap: int) -> None:
        self._source = source
        self._left = cap
        self._cap = cap

    def read(self, size: int = -1) -> bytes:
        data = self._source.read(size)
        self._left -= len(data)
        if self._left < 0:
            raise ArchiveError.too_large("the decompressed archive", self._cap)
        return data


def extract_binary(
    archive: Path,
    kind: ArchiveKind,
    destination: Path,
    *,
    member_cap: int = MEMBER_CAP,
    stream_cap: int = STREAM_CAP,
) -> None:
    """Write the one `ocx` (`.tar.gz`) or `ocx.exe` (`.zip`) regular file of `archive` to `destination`, mode 0755.

    A failure of any kind leaves no file at `destination`.

    Args:
        archive: The downloaded archive.
        kind: The archive format.
        destination: Where the binary is written.
        member_cap: The most decompressed bytes accepted from the member.
        stream_cap: The most decompressed bytes read from a `.tar.gz` stream as a whole.

    Raises:
        ArchiveError: The archive is unreadable, holds no such member or more than one, or passes a cap.
        CacheError: The archive cannot be opened or the destination cannot be written.
    """
    try:
        source = archive.open("rb")
    except OSError as error:
        raise CacheError.io(archive, error) from error
    try:
        with source:
            if kind is ArchiveKind.TAR_GZ:
                _from_tar_gz(source, destination, member_cap, stream_cap)
            else:
                _from_zip(source, destination, member_cap)
    except BaseException as error:
        # A file that was there before this call is not ours to delete.
        if not isinstance(error, FileExistsError):
            destination.unlink(missing_ok=True)
        if isinstance(error, OSError):
            raise CacheError.io(destination, error) from error
        raise


def _from_tar_gz(source: IO[bytes], destination: Path, member_cap: int, stream_cap: int) -> None:
    stream = cast("IO[bytes]", _CappedReader(gzip.GzipFile(fileobj=source), stream_cap))
    matched = False
    try:
        with tarfile.open(fileobj=stream, mode="r|", tarinfo=_BoundedTarInfo) as tar:
            for info in tar:
                # A leading `.` is dropped by `PurePosixPath`: `./ocx` matches; `bin/ocx`, `../ocx` and `/ocx` do not.
                if not info.isreg() or PurePosixPath(info.name).parts != (TAR_MEMBER,):
                    continue
                if matched:
                    raise ArchiveError.invalid(f"the archive holds more than one `{TAR_MEMBER}` file")
                matched = True
                _write_member(cast("IO[bytes]", tar.extractfile(info)), TAR_MEMBER, destination, member_cap)
    except (tarfile.TarError, gzip.BadGzipFile, EOFError, zlib.error) as error:
        raise ArchiveError.invalid(f"the archive cannot be read as tar.gz: {error}") from error
    if not matched:
        raise ArchiveError.invalid(f"the archive holds no `{TAR_MEMBER}` file")


def _from_zip(source: IO[bytes], destination: Path, member_cap: int) -> None:
    try:
        with zipfile.ZipFile(source) as archive:
            # `infolist` keeps every entry, so a repeated name is seen; `namelist` dedupes by name.
            matches = [
                info
                for info in archive.infolist()
                if info.filename == ZIP_MEMBER and not info.is_dir() and not stat.S_ISLNK(info.external_attr >> 16)
            ]
            if len(matches) > 1:
                raise ArchiveError.invalid(f"the archive holds more than one `{ZIP_MEMBER}` file")
            if not matches:
                raise ArchiveError.invalid(f"the archive holds no `{ZIP_MEMBER}` file")
            with archive.open(matches[0]) as member:
                _write_member(member, ZIP_MEMBER, destination, member_cap)
    except (zipfile.BadZipFile, EOFError, zlib.error, NotImplementedError, RuntimeError) as error:
        raise ArchiveError.invalid(f"the archive cannot be read as zip: {error}") from error


def _write_member(member: IO[bytes], name: str, destination: Path, cap: int) -> None:
    """Copy at most `cap` bytes of `member` to `destination`; one more byte raises `ArchiveError`."""
    written = 0
    with create_new(destination) as out:
        while chunk := member.read(_CHUNK):
            written += len(chunk)
            if written > cap:
                raise ArchiveError.too_large(f"the `{name}` archive member", cap)
            out.write(chunk)
    # The umask and the mode of a file that already existed decide the mode `open` gives.
    os.chmod(destination, 0o755)
