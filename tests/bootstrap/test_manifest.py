"""Parsing and selecting rows of the `dist.json` manifest, over bytes, with no network."""

from __future__ import annotations

import hashlib
import json

import pytest

from ocx_sdk._provision.errors import (
    ArchiveError,
    ChecksumMismatchError,
    InsecureUrlError,
    ManifestError,
)
from ocx_sdk._provision.manifest import (
    LATEST,
    LATEST_NEXT,
    ArchiveKind,
    Row,
    select_row,
    verify_snapshot,
)

TARGET = "x86_64-unknown-linux-gnu"
DIST_URL = "https://dist.invalid/dist.json"
SHA = "a" * 64


def release(
    version: str, *, target: str = TARGET, filename: str = "ocx.tar.gz", sha: str = SHA, url: str | None = None
):
    return {
        "version": version,
        "channel": "x",
        "tag": f"v{version}",
        "target": target,
        "filename": filename,
        "sha256": sha,
        "url": url if url is not None else f"https://dl.invalid/v{version}/{filename}",
    }


def manifest(latest: str | None, latest_next: str | None, releases: list[dict[str, str]], *, schema: int = 1) -> bytes:
    return json.dumps(
        {
            "schema": schema,
            "latest": None if latest is None else {"version": latest, "channel": "stable"},
            "latest_next": None if latest_next is None else {"version": latest_next, "channel": "next"},
            "releases": releases,
        }
    ).encode()


def row(version: str, body: bytes, *, target: str = TARGET, mirror_url: str | None = None) -> Row:
    return select_row(body, dist_url=DIST_URL, version=version, target=target, mirror_url=mirror_url)


def test_fetch_row_selects_the_row_of_the_version_and_target():
    body = manifest(
        "0.7.0",
        None,
        [
            release("0.7.0", target="aarch64-apple-darwin", sha="b" * 64),
            release("0.3.0", sha="c" * 64),
            release("0.7.0", filename="ocx.zip", sha="D" * 64),
        ],
    )
    selected = row("0.7.0", body)
    assert selected == Row(
        version="0.7.0",
        tag="v0.7.0",
        filename="ocx.zip",
        url="https://dl.invalid/v0.7.0/ocx.zip",
        sha256="d" * 64,
        kind=ArchiveKind.ZIP,
    )
    assert row("0.7.0", body, target="aarch64-apple-darwin").sha256 == "b" * 64
    assert row("0.3.0", body).kind is ArchiveKind.TAR_GZ


def test_gnullvm_falls_back_to_msvc():
    windows = release("0.7.0", target="x86_64-pc-windows-msvc", filename="ocx.zip")
    body = manifest("0.7.0", None, [windows])
    assert row("0.7.0", body, target="x86_64-pc-windows-gnullvm").kind is ArchiveKind.ZIP
    exact = release("0.7.0", target="x86_64-pc-windows-gnullvm", filename="ocx.zip", sha="e" * 64)
    assert (
        row("0.7.0", manifest("0.7.0", None, [windows, exact]), target="x86_64-pc-windows-gnullvm").sha256 == "e" * 64
    )


def test_missing_row_is_a_manifest_error():
    body = manifest("0.7.0", None, [release("0.7.0")])
    with pytest.raises(ManifestError, match=r"no release `0.3.0` for `x86_64-unknown-linux-gnu`"):
        row("0.3.0", body)
    with pytest.raises(ManifestError, match=r"no release `0\.7\.0`"):
        row("0.7.0", body, target="aarch64-apple-darwin")


def test_pointer_to_a_version_without_a_row_is_a_manifest_error():
    with pytest.raises(ManifestError, match=r"`0\.9\.0`"):
        row(LATEST, manifest("0.9.0", None, [release("0.7.0")]))


def test_mirror_rewrites_the_url():
    body = manifest("0.7.0", None, [release("0.7.0")])
    assert (
        row("0.7.0", body, mirror_url="https://mirror.invalid/base/").url
        == "https://mirror.invalid/base/v0.7.0/ocx.tar.gz"
    )
    assert row("0.7.0", body, mirror_url="https://mirror.invalid").url == "https://mirror.invalid/v0.7.0/ocx.tar.gz"


def test_latest_sentinels_select_each_channels_newest_row():
    body = manifest("0.7.0", "0.8.0-rc.1", [release("0.8.0-rc.1"), release("0.7.0")])
    assert row(LATEST, body).version == "0.7.0"
    assert row(LATEST_NEXT, body).version == "0.8.0-rc.1"


def test_latest_next_without_a_next_release_is_a_manifest_error():
    body = manifest("0.7.0", None, [release("0.7.0")])
    with pytest.raises(ManifestError, match="no release `latest-next`"):
        row(LATEST_NEXT, body)
    with pytest.raises(ManifestError, match="no release `latest`"):
        row(LATEST, manifest(None, None, [release("0.7.0")]))


def test_unsupported_filename_is_an_archive_error():
    body = manifest("0.7.0", None, [release("0.7.0", filename="ocx.rar")])
    with pytest.raises(ArchiveError, match=r"ocx\.rar.*neither \.tar\.gz nor \.zip"):
        row("0.7.0", body)


def test_http_row_url_is_refused():
    body = manifest("0.7.0", None, [release("0.7.0", url="http://dl.invalid/x")])
    with pytest.raises(InsecureUrlError, match="not an https URL"):
        row("0.7.0", body)


def test_row_url_with_credentials_is_refused_and_never_echoed():
    body = manifest("0.7.0", None, [release("0.7.0", url="https://user:hunter2@dl.invalid/x?sig=abc")])
    with pytest.raises(InsecureUrlError) as raised:
        row("0.7.0", body)
    assert raised.value.url == "https://dl.invalid/x"
    assert "hunter2" not in str(raised.value) and "sig=abc" not in str(raised.value)


def test_malformed_digest_is_a_manifest_error():
    for bad in ("abc", "g" * 64, "a" * 63):
        with pytest.raises(ManifestError, match="not 64 hex characters"):
            row("0.7.0", manifest("0.7.0", None, [release("0.7.0", sha=bad)]))


def test_tag_or_filename_that_climbs_out_is_a_manifest_error():
    for filename in ("../ocx.tar.gz", "a/ocx.tar.gz", "a\\ocx.tar.gz", "", ".."):
        with pytest.raises(ManifestError, match="not a plain name"):
            row("0.7.0", manifest("0.7.0", None, [release("0.7.0", filename=filename)]))
    climbing_tag = release("0.7.0") | {"tag": "../v0.7.0"}
    with pytest.raises(ManifestError, match="not a plain name"):
        row("0.7.0", manifest("0.7.0", None, [climbing_tag]))


@pytest.mark.parametrize("name", [".hidden", "a b", "a?b", "a#b", "a%2fb", "a:b", "\u00e9", "a\nb", "a@b"])
def test_tag_and_filename_are_restricted_to_url_safe_characters(name: str):
    with pytest.raises(ManifestError, match="not a plain name"):
        row("0.7.0", manifest("0.7.0", None, [release("0.7.0", filename=f"{name}.tar.gz")]))
    with pytest.raises(ManifestError, match="not a plain name"):
        row("0.7.0", manifest("0.7.0", None, [release("0.7.0") | {"tag": name}]))


def test_tag_and_filename_may_hold_dots_underscores_plus_and_dashes():
    body = manifest("0.7.0", None, [release("0.7.0", filename="ocx_x86-64+1.2.tar.gz") | {"tag": "v0.7.0+b_1"}])
    assert row("0.7.0", body).tag == "v0.7.0+b_1"


def test_unknown_schema_or_garbage_is_a_manifest_error():
    with pytest.raises(ManifestError, match="schema 2 is not supported; expected 1"):
        row(LATEST, manifest("0.7.0", None, [], schema=2))
    bodies = (
        b"not json",
        b"[]",
        b"\xff\xfe",
        b'{"schema": true, "releases": []}',
        b'{"schema": 1.0, "releases": []}',
        b'{"schema": "1", "releases": []}',
        b'{"schema": 1}',
    )
    for body in bodies:
        with pytest.raises(ManifestError, match=r"https://dist\.invalid/dist\.json"):
            row(LATEST, body)


def test_a_deeply_nested_body_is_a_manifest_error_not_a_recursion_error():
    with pytest.raises(ManifestError, match=r"https://dist\.invalid/dist\.json"):
        row(LATEST, b"[" * 200_000)


def test_malformed_pointer_or_row_is_a_manifest_error():
    bodies = [
        {"schema": 1, "latest": "0.7.0", "latest_next": None, "releases": []},
        {"schema": 1, "latest": {"version": 7}, "latest_next": None, "releases": []},
        {"schema": 1, "latest": None, "latest_next": None, "releases": {}},
        {"schema": 1, "latest": None, "latest_next": None, "releases": ["x"]},
        {"schema": 1, "latest": None, "latest_next": None, "releases": [{"version": "0.7.0"}]},
    ]
    for body in bodies:
        with pytest.raises(ManifestError):
            row("0.7.0", json.dumps(body).encode())


def test_manifest_error_never_echoes_url_credentials():
    with pytest.raises(ManifestError) as raised:
        select_row(b"{", dist_url="https://u:hunter2@dist.invalid/d.json?k=v", version="0.7.0", target=TARGET)
    assert "hunter2" not in str(raised.value) and "k=v" not in str(raised.value)


def test_digest_named_snapshot_must_hash_to_its_name():
    body = b"{}"
    digest = hashlib.sha256(body).hexdigest()
    verify_snapshot(f"https://x.invalid/dist/{digest}.json", body)
    verify_snapshot(f"https://x.invalid/dist/{digest.upper()}.json?a=b#c", body)
    verify_snapshot("https://x.invalid/dist.json", body)
    verify_snapshot(f"https://x.invalid/dist/{digest}.json.txt", body)
    wrong = f"https://x.invalid/dist/{'0' * 64}.json"
    with pytest.raises(ChecksumMismatchError) as raised:
        verify_snapshot(wrong, body)
    assert (raised.value.expected, raised.value.found) == ("0" * 64, digest)
