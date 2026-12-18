"""Seed the docs capture registry with the fixture package.

CLI calls (ocx 0.7, found through `ocx package --help`), run in a temp dir:

    ocx package create pkg -m metadata.json -p any -i <registry>/docs/hello:1.0.0 -o hello.tar.gz
    ocx package push hello.tar.gz

`create` writes `hello-metadata.json` (compiled sidecar) and a build receipt
beside the bundle; `push` reads both, so it needs no flags. Platform `any` is
the platform-neutral build and matches every host, so one push covers the host
platform too. The tarball carries timestamps, so two builds differ in digest.
`seed` is therefore idempotent by a pre-check: `ocx -r index list <id>` (found
through `ocx index list --help`) succeeding means the tag exists and no push
follows. Observed: `ocx -r index list <registry>/docs/missing:1.0.0` exits 79 with
`error: repository not found: ...` on stderr and empty stdout, so the pre-check falls
through to the push. The missing-tag-in-existing-repository case is not probed.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from collections.abc import Mapping
from pathlib import Path

METADATA = {
    "type": "bundle",
    "version": 1,
    "env": [{"key": "PATH", "type": "path", "required": True, "value": "${installPath}/bin", "visibility": "public"}],
}


def run(argv: list[str], cwd: Path, env: Mapping[str, str]) -> None:
    done = subprocess.run(argv, cwd=cwd, env=dict(env), capture_output=True, text=True, check=False)
    if done.returncode != 0:
        raise RuntimeError(f"seed command failed ({done.returncode}): {' '.join(argv)}\n{done.stderr.strip()}")


def seed(registry: str, binary: str, env: Mapping[str, str] | None = None) -> str:
    """Push a one-file package to `<registry>/docs/hello:1.0.0` with the `ocx` CLI.

    Idempotent: skips the push when the tag already resolves. Returns the identifier.
    Raises with the failing command and its stderr on any CLI error. `env` defaults to the process environment.
    """
    identifier = f"{registry}/docs/hello:1.0.0"
    env = os.environ if env is None else env
    probe = subprocess.run(
        [binary, "-r", "index", "list", identifier], env=dict(env), capture_output=True, text=True, check=False
    )
    if probe.returncode == 0 and "1.0.0" in probe.stdout.split():
        return identifier
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        script = work / "pkg/bin/hello"
        script.parent.mkdir(parents=True)
        script.write_text("#!/bin/sh\necho hello\n")
        script.chmod(0o755)
        (work / "metadata.json").write_text(json.dumps(METADATA))
        bundle = work / "hello.tar.gz"
        run(
            [
                binary,
                "package",
                "create",
                "pkg",
                "-m",
                "metadata.json",
                "-p",
                "any",
                "-i",
                identifier,
                "-o",
                str(bundle),
            ],
            work,
            env,
        )
        run([binary, "package", "push", str(bundle)], work, env)
    return identifier
