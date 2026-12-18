"""The `dist.json` manifest: digest check, size cap and row selection, over bytes with no network."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Final, cast

from .errors import ArchiveError, ChecksumMismatchError, ManifestError, require_https
from .target import canonical

LATEST: Final = "latest"
"""The version text that asks the manifest for its newest stable row."""

LATEST_NEXT: Final = "latest-next"
"""The version text that asks the manifest for its newest row on the next track."""

MANIFEST_CAP: Final = 1024 * 1024
"""The manifest is a small index; anything larger is not one."""

ARCHIVE_CAP: Final = 256 * 1024 * 1024
"""The largest release archive accepted."""

_SHA256: Final = re.compile(r"[0-9a-fA-F]{64}")
_NAME: Final = re.compile(r"[0-9A-Za-z_+-][0-9A-Za-z._+-]*")
_SNAPSHOT_NAME: Final = re.compile(r"([0-9a-fA-F]{64})\.json")


class ArchiveKind(StrEnum):
    """The archive formats the release pipeline publishes."""

    TAR_GZ = "tar.gz"
    ZIP = "zip"


@dataclass(frozen=True, slots=True)
class Row:
    """One manifest row, chosen by version and target.

    Attributes:
        version: The release version.
        tag: The release tag, a plain name.
        filename: The archive file name, a plain name.
        url: The archive URL after the mirror rewrite.
        sha256: Lower-case hex SHA-256 of the archive.
        kind: The archive format `filename` names.
    """

    version: str
    tag: str
    filename: str
    url: str
    sha256: str
    kind: ArchiveKind


def verify_snapshot(url: str, body: bytes) -> None:
    """Require a body fetched from a URL named `<64 hex>.json` to hash to that name.

    Raises:
        ChecksumMismatchError: The body does not hash to the name.
    """
    name = url.split("?", 1)[0].split("#", 1)[0].rsplit("/", 1)[-1]
    named = _SNAPSHOT_NAME.fullmatch(name)
    if named is None:
        return
    found = hashlib.sha256(body).hexdigest()
    if found != named.group(1).lower():
        raise ChecksumMismatchError(url, named.group(1).lower(), found)


def select_row(body: bytes, *, dist_url: str, version: str, target: str, mirror_url: str | None = None) -> Row:
    """Return the row of `version` and `target` from a manifest body.

    `version` is an exact version, `LATEST` or `LATEST_NEXT`. A gnullvm `target` falls back to its msvc form. A
    `mirror_url` rewrites the archive URL to `<mirror>/<tag>/<filename>`.

    Raises:
        ManifestError: The body is not a schema 1 manifest, or has no row, or a field is unusable.
        InsecureUrlError: The row URL is not https or carries credentials.
        ArchiveError: The row names an archive format other than `.tar.gz` and `.zip`.
    """
    manifest = _load(body, dist_url)
    if version == LATEST:
        resolved = manifest.latest
    elif version == LATEST_NEXT:
        resolved = manifest.latest_next
    else:
        resolved = version
    if resolved is None:
        raise ManifestError.no_release(version, target)
    rows = {(release["version"], release["target"]): release for release in manifest.releases}
    release = rows.get((resolved, target)) or rows.get((resolved, canonical(target)))
    if release is None:
        raise ManifestError.no_release(resolved, target)
    return _row_from(release, dist_url, mirror_url)


@dataclass(frozen=True, slots=True)
class _Manifest:
    latest: str | None
    latest_next: str | None
    releases: list[dict[str, str]]


_ROW_FIELDS: Final = ("version", "tag", "target", "filename", "sha256", "url")


def _object(value: object) -> dict[str, object] | None:
    """`value` as a JSON object, or `None`; the `cast` is sound because JSON object keys are always text."""
    return cast("dict[str, object]", value) if isinstance(value, dict) else None


def _load(body: bytes, dist_url: str) -> _Manifest:
    def invalid(reason: str) -> ManifestError:
        return ManifestError.invalid(dist_url, reason)

    try:
        document = _object(json.loads(body))
    except (ValueError, RecursionError) as error:
        raise invalid(str(error) or type(error).__name__) from error
    if document is None:
        raise invalid("the document is not a JSON object")
    schema = document.get("schema")
    if type(schema) is not int or schema != 1:
        raise invalid(f"schema {schema} is not supported; expected 1")
    releases = document.get("releases")
    if not isinstance(releases, list):
        raise invalid("`releases` is not a list")
    rows: list[dict[str, str]] = []
    for item in cast("list[object]", releases):
        release = _object(item)
        if release is None:
            raise invalid("a release row is not an object")
        row: dict[str, str] = {}
        for name in _ROW_FIELDS:
            value = release.get(name)
            if not isinstance(value, str):
                raise invalid(f"a release row lacks `{name}` as text")
            row[name] = value
        rows.append(row)
    pointers: list[str | None] = []
    for name in ("latest", "latest_next"):
        pointer = document.get(name)
        if pointer is None:
            pointers.append(None)
            continue
        version = (_object(pointer) or {}).get("version")
        if not isinstance(version, str):
            raise invalid(f"`{name}` is not an object with a `version`")
        pointers.append(version)
    return _Manifest(latest=pointers[0], latest_next=pointers[1], releases=rows)


def _plain_name(segment: str) -> bool:
    """Whether a manifest segment is safe in a mirror URL and in the cache: URL-safe characters, no leading dot."""
    return _NAME.fullmatch(segment) is not None


def _row_from(release: dict[str, str], dist_url: str, mirror_url: str | None) -> Row:
    require_https(release["url"])
    if _SHA256.fullmatch(release["sha256"]) is None:
        raise ManifestError.invalid(dist_url, f"the digest of {release['filename']} is not 64 hex characters")
    tag, filename = release["tag"], release["filename"]
    if not (_plain_name(tag) and _plain_name(filename)):
        raise ManifestError.invalid(
            dist_url, f"the tag or filename of version {release['version']} is not a plain name"
        )
    if filename.endswith(".tar.gz"):
        kind = ArchiveKind.TAR_GZ
    elif filename.endswith(".zip"):
        kind = ArchiveKind.ZIP
    else:
        raise ArchiveError.unsupported_format(filename)
    url = release["url"] if mirror_url is None else f"{mirror_url.rstrip('/')}/{tag}/{filename}"
    return Row(
        version=release["version"],
        tag=tag,
        filename=filename,
        url=url,
        sha256=release["sha256"].lower(),
        kind=kind,
    )
