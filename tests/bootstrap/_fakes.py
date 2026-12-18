"""Fake `ocx` binaries, and the release archives and manifests that serve them, shared by the bootstrap tests.

A fake is a `#!/usr/bin/env python3` script that prints a version document, so it runs without a real `ocx`.
"""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import sys
import tarfile
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Protocol

import pytest

from ocx_sdk._provision.cache import Cache
from ocx_sdk._provision.target import host
from ocx_sdk.bootstrap import Options
from ocx_sdk.contract import COMMANDS, ERRORS, REPORTS

needs_posix_script = pytest.mark.skipif(
    sys.platform == "win32", reason="the fake candidates are POSIX scripts with a shebang, which Windows cannot run"
)
posix_only = pytest.mark.skipif(sys.platform == "win32", reason="ownership, mode bits and symlinks are POSIX facts")


def symlink(link: Path, target: Path, *, directory: bool = False) -> None:
    """Create `link` to `target`; skip only where the OS refuses (Windows without the privilege)."""
    try:
        link.symlink_to(target, target_is_directory=directory)
    except OSError as error:
        if sys.platform != "win32":
            raise
        pytest.skip(f"this Windows host refuses to create symbolic links: {error}")


CAPTURED = Path(__file__).resolve().parents[1] / "conformance" / "captured_version" / "instance.json"


class Server(Protocol):
    """What `publish` needs of the TLS fixture server: its route table and its URLs."""

    routes: dict[str, Any]

    def url(self, path: str) -> str: ...

    def requests(self, path: str) -> int: ...


def matching_contract() -> dict[str, Any]:
    """The contract map this SDK was generated for."""
    return {"errors": ERRORS, "commands": dict(COMMANDS), "reports": dict(REPORTS)}


def script_source(
    version: str,
    contract: Mapping[str, Any] | None = None,
    *,
    calls: Path | None = None,
    marker: Path | None = None,
    extra_ca: Path | None = None,
    garbage_once: Path | None = None,
) -> str:
    """The text of an executable that answers every command with the version document of `version`.

    `calls` collects the arguments of each run, one line per run; `marker` is created by each run; `extra_ca`
    collects the `OCX_EXTRA_CA_CERTS` each run saw, as a repr. The first run prints `not-json` instead and creates
    `garbage_once`, so a run that finds it already there answers properly.
    """
    document = json.loads(CAPTURED.read_text())
    document["version"] = version
    document["contract"] = matching_contract() if contract is None else contract
    return (
        "#!/usr/bin/env python3\n"
        "import os, pathlib, sys\n"
        f"calls = {None if calls is None else str(calls)!r}\n"
        f"marker = {None if marker is None else str(marker)!r}\n"
        f"extra_ca = {None if extra_ca is None else str(extra_ca)!r}\n"
        "if calls:\n"
        "    with open(calls, 'a') as log:\n"
        "        log.write(' '.join(sys.argv[1:]) + '\\n')\n"
        "if marker:\n"
        "    pathlib.Path(marker).touch()\n"
        f"garbage_once = {None if garbage_once is None else str(garbage_once)!r}\n"
        "if garbage_once and not os.path.exists(garbage_once):\n"
        "    pathlib.Path(garbage_once).touch()\n"
        "    sys.stdout.write('not-json')\n"
        "    sys.exit(0)\n"
        "if extra_ca:\n"
        "    with open(extra_ca, 'a') as log:\n"
        "        log.write(repr(os.environ.get('OCX_EXTRA_CA_CERTS')) + '\\n')\n"
        f"sys.stdout.write({json.dumps(document)!r})\n"
    )


def write_script(
    path: Path,
    version: str,
    contract: Mapping[str, Any] | None = None,
    *,
    calls: Path | None = None,
    marker: Path | None = None,
    extra_ca: Path | None = None,
    garbage_once: Path | None = None,
) -> Path:
    """Write the executable `script_source` describes at `path`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        script_source(version, contract, calls=calls, marker=marker, extra_ca=extra_ca, garbage_once=garbage_once)
    )
    path.chmod(0o755)
    return path


def options(cache: Path, env: Mapping[str, str] | None = None, **fields: Any) -> Options:
    """Options over `cache` and a snapshot with an empty `PATH`, unless `env` names another."""
    return Options(cache_dir=cache, environment={"PATH": ""} if env is None else env, **fields)


def installed(cache: Path, version: str, contract: Mapping[str, Any] | None = None, **script: Path) -> Path:
    """Install a fake into the cache as a real install leaves it: the binary and its `source.json`."""

    def write(binary: Path) -> None:
        write_script(binary, version, contract, **script)

    return (
        Cache(cache)
        .install(
            version=version,
            target=host(),
            archive_sha256="0" * 64,
            url="https://dist.invalid/ocx.tar.gz",
            write=write,
            validate=lambda binary: None,
        )
        .binary
    )


def record_source(binary: Path) -> None:
    """Write the `source.json` a real install leaves beside `binary`, with the hash of the binary as it is now."""
    record = {"archive_sha256": "0" * 64, "binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest()}
    (binary.parent / "source.json").write_text(json.dumps({**record, "url": "https://dist.invalid/ocx.tar.gz"}))


def plant_marker(binary: Path, marker: Path) -> None:
    """Replace the binary of an entry by one that touches `marker` when run, and record its real hash."""
    write_script(binary, "0.7.0", marker=marker)
    source = binary.parent / "source.json"
    record = json.loads(source.read_text())
    record["binary_sha256"] = hashlib.sha256(binary.read_bytes()).hexdigest()
    source.write_text(json.dumps(record))


def archive_of(script: str) -> bytes:
    """A `.tar.gz` whose one member is the executable `ocx` holding `script`."""
    body = script.encode()
    buffer = io.BytesIO()
    with (
        gzip.GzipFile(fileobj=buffer, mode="wb", mtime=0) as compressed,
        tarfile.open(fileobj=compressed, mode="w") as tar,
    ):
        member = tarfile.TarInfo("ocx")
        member.size = len(body)
        member.mode = 0o755
        tar.addfile(member, io.BytesIO(body))
    return buffer.getvalue()


@dataclass(frozen=True)
class Release:
    """One manifest row of the host target.

    Attributes:
        version: The release version, which the fake in the archive reports unless `script` says otherwise.
        script: The text of the executable in the archive.
        archive: The bytes served as the archive, instead of one that holds `script`.
        sha256: The digest the manifest names, instead of the archive's own: a mismatch.
    """

    version: str
    script: str | None = None
    archive: bytes | None = None
    sha256: str | None = None


def respond(server: Server, path: str, body: bytes) -> None:
    """Answer 200 with `body` at `path`; the route has the fields of the fixture's `Route`."""
    server.routes[path] = SimpleNamespace(status=200, body=body, location=None, stall=None, stall_after=0)


def publish(
    server: Server,
    releases: Iterable[Release],
    *,
    latest: str | None = None,
    latest_next: str | None = None,
    dist_path: str = "/dist.json",
) -> None:
    """Serve each release archive at `/v<version>/ocx.tar.gz` and a manifest of them at `dist_path`.

    Publishing a version again replaces its archive, so a test can serve another binary under the same row.
    """
    rows = []
    for release in releases:
        archive = release.archive or archive_of(release.script or script_source(release.version))
        path = f"/v{release.version}/ocx.tar.gz"
        respond(server, path, archive)
        rows.append(
            {
                "version": release.version,
                "tag": f"v{release.version}",
                "target": host(),
                "filename": "ocx.tar.gz",
                "sha256": release.sha256 or hashlib.sha256(archive).hexdigest(),
                "url": server.url(path),
            }
        )
    document = {
        "schema": 1,
        "latest": None if latest is None else {"version": latest},
        "latest_next": None if latest_next is None else {"version": latest_next},
        "releases": rows,
    }
    respond(server, dist_path, json.dumps(document).encode())
