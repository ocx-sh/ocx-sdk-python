#!/usr/bin/env python3
# shortcut: capture is manual, rerun it when the tested binding moves
"""Capture the env compose fixture from the tested `ocx` binding.

Per case: publish packages that declare an `env` section to a throwaway local
registry, record `ocx --format json package env` (the rows) and the output of
`ocx package exec -- env` over a fixed base environment (the result).

    python3 scripts/capture_env_cases.py --dry-run      # print the case plan
    python3 scripts/capture_env_cases.py                # needs docker
    python3 scripts/capture_env_cases.py --binary PATH  # skip binding lookup

The binary comes from `--binary`, else from the `ocx` binding of `[group.test.tools]` in
`ocx.toml`, resolved through `ocx package exec <ref> -- which ocx`.
"""

from __future__ import annotations

import argparse
import json
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import tomllib
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tests" / "fixtures" / "envmodel" / "cases.json"
REGISTRY = "registry@sha256:a3d8aaa63ed8681a604f1dea0aa03f100d5895b6a58ace528858a7b332415373"
PLATFORM = "any"
# Only these reach the child besides the case's base; they are plumbing, never recorded.
PLUMBING_PATH = "/usr/bin:/bin"


def var(kind: str, key: str, value: str, separator: str | None = None) -> dict[str, str]:
    """One manifest variable entry."""
    entry = {"key": key, "type": kind, "value": value, "visibility": "public"}
    if separator is not None:
        entry["separator"] = separator
    return entry


# name, base environment, one variable list per package (composition order)
CASES: list[tuple[str, dict[str, str], list[list[dict[str, str]]]]] = [
    ("path-alone", {"K_PATH": "/base"}, [[var("path", "K_PATH", "/opt/a/bin")]]),
    (
        "path-two-packages",
        {"K_PATH": "/base"},
        [[var("path", "K_PATH", "/opt/a/bin")], [var("path", "K_PATH", "/opt/b/bin")]],
    ),
    ("path-moves-equal", {"K_PATH": "/opt/x:/opt/y"}, [[var("path", "K_PATH", "/opt/y")]]),
    ("constant-alone", {"K_CONST": "old"}, [[var("constant", "K_CONST", "new")]]),
    (
        "constant-two-packages",
        {"K_CONST": "old"},
        [[var("constant", "K_CONST", "first")], [var("constant", "K_CONST", "second")]],
    ),
    ("list-alone", {"K_LIST": "a"}, [[var("list", "K_LIST", "b", ",")]]),
    (
        "list-two-packages",
        {"K_LIST": "a"},
        [[var("list", "K_LIST", "b", ",")], [var("list", "K_LIST", "c", ",")]],
    ),
    ("list-moves-equal", {"K_LIST": "a,b,c"}, [[var("list", "K_LIST", "a", ",")]]),
    ("list-space-separator", {"K_FLAGS": "-a"}, [[var("list", "K_FLAGS", "-b", " ")]]),
    ("default-unset", {}, [[var("default", "K_DEF", "d")]]),
    ("default-set", {"K_DEF": "base"}, [[var("default", "K_DEF", "d")]]),
    (
        "default-two-packages",
        {},
        [[var("default", "K_DEF", "x")], [var("default", "K_DEF", "y")]],
    ),
    (
        "default-after-constant",
        {"K_MIX": "old"},
        [[var("constant", "K_MIX", "c"), var("default", "K_MIX", "d")]],
    ),
    (
        "mixed-kinds",
        {"K_PATH": "/base", "K_LIST": "a", "K_CONST": "old"},
        [
            [
                var("path", "K_PATH", "/opt/m/bin"),
                var("list", "K_LIST", "m", ":"),
                var("constant", "K_CONST", "m"),
            ]
        ],
    ),
]


def binding_ref() -> str:
    """The ocx tool reference pinned in the test group of ocx.toml."""
    with (ROOT / "ocx.toml").open("rb") as handle:
        return tomllib.load(handle)["group"]["test"]["tools"]["ocx"]


def resolve_binary(explicit: str | None) -> str:
    """The ocx binary: the explicit path, else the pinned tool."""
    if explicit:
        return explicit
    ref = binding_ref()
    done = subprocess.run(
        ["ocx", "package", "exec", ref, "--", "which", "ocx"],
        capture_output=True,
        text=True,
        check=True,
    )
    return done.stdout.strip()


def free_port() -> int:
    """A free local TCP port."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_for_registry(port: int) -> None:
    """Block until the registry on the port answers."""
    url = f"http://127.0.0.1:{port}/v2/"
    last: Exception | None = None
    for _ in range(100):
        try:
            with urllib.request.urlopen(url, timeout=1):
                return
        except OSError as error:
            last = error
            time.sleep(0.2)
    raise SystemExit(f"capture: the registry on port {port} did not answer: {last}")


def run(binary: str, child_env: dict[str, str], *args: str, env: dict[str, str] | None = None) -> str:
    """Run the binary and return its stdout."""
    done = subprocess.run(
        [binary, *args],
        env=env if env is not None else child_env,
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        raise SystemExit(f"capture: `ocx {' '.join(args)}` exited {done.returncode}:\n{done.stderr}")
    return done.stdout


def capture_case(
    binary: str,
    base_env: dict[str, str],
    registry: str,
    content: Path,
    work: Path,
    name: str,
    base: dict[str, str],
    packages: list[list[dict[str, str]]],
) -> dict[str, object]:
    """Capture one environment case against the registry."""
    identifiers = []
    for index, variables in enumerate(packages):
        identifier = f"{registry}/sdk-envmodel/{name}-{index}:1.0.0"
        metadata = work / f"{name}-{index}.json"
        metadata.write_text(json.dumps({"type": "bundle", "version": 1, "env": variables}))
        bundle = work / f"{name}-{index}.tar.gz"
        run(
            binary, base_env, "package", "create", str(content), "-i", identifier,
            "-p", PLATFORM, "-o", str(bundle), "-m", str(metadata),
        )  # fmt: skip
        run(
            binary, base_env, "package", "push", "-i", identifier,
            "-p", PLATFORM, "-m", str(metadata), str(bundle),
        )  # fmt: skip
        identifiers.append(identifier)
    run(binary, base_env, "package", "pull", "-p", PLATFORM, *identifiers)
    report = json.loads(run(binary, base_env, "--format", "json", "package", "env", "-p", PLATFORM, *identifiers))
    # `package` carries the digest, which changes with every bundle: it is not part of the fixture.
    rows = [{k: v for k, v in item.items() if k != "package"} for item in report["items"]]
    keys = set(base) | {row["key"] for row in rows}
    # The exec child gets the full explicit env on purpose: rows and result share the home and registry settings.
    child = {**base_env, **base}
    out = run(binary, base_env, "package", "exec", "-p", PLATFORM, *identifiers, "--", "/usr/bin/env", "-0", env=child)
    seen = {}
    for entry in filter(None, out.split("\0")):
        if "=" not in entry:
            raise SystemExit(f"capture: `env -0` printed an entry without `=`: {entry!r}")
        key, value = entry.split("=", 1)
        seen[key] = value
    return {
        "name": name,
        "declares_default": any(v["type"] == "default" for p in packages for v in p),
        "base": base,
        "rows": rows,
        "result": {k: seen[k] for k in sorted(keys) if k in seen},
    }


def plan() -> None:
    """Print the case plan."""
    for name, base, packages in CASES:
        kinds = sorted({v["type"] for p in packages for v in p})
        print(f"case {name}: {len(packages)} package(s), kinds {','.join(kinds)}, base {sorted(base)}")


def start_registry() -> tuple[int, str]:
    """Start the registry container, retrying with a fresh port when the bind fails."""
    for attempt in range(3):
        port = free_port()
        container = f"ocx-sdk-capture-{port}"
        started = subprocess.run(
            ["docker", "run", "-d", "--rm", "--name", container, "-p", f"127.0.0.1:{port}:5000", REGISTRY],
            capture_output=True,
            text=True,
            check=False,
        )
        if started.returncode == 0:
            return port, container
        if attempt == 2:
            raise SystemExit(f"capture: docker run failed 3 times:\n{started.stderr}")
    raise AssertionError("unreachable")


def capture(binary: str) -> None:
    """Capture every case with a local registry."""
    port, container = start_registry()
    registry = f"127.0.0.1:{port}"
    try:
        wait_for_registry(port)
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            content = work / "content"
            (content / "share").mkdir(parents=True)
            (content / "share" / "hello.txt").write_text("hello\n")
            base_env = {
                "PATH": PLUMBING_PATH,
                "OCX_HOME": str(work / "home"),
                "OCX_INSECURE_REGISTRIES": registry,
            }
            cases = [
                capture_case(binary, base_env, registry, content, work, name, base, packages)
                for name, base, packages in CASES
            ]
    finally:
        subprocess.run(["docker", "rm", "-f", container], check=False, capture_output=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"cases": cases}, indent=2, ensure_ascii=False) + "\n")
    print(f"capture: wrote {len(cases)} cases to {OUT.relative_to(ROOT)}")


def main() -> int:
    """Entry point; the exit code."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="print the case plan and exit")
    parser.add_argument("--binary", help="path of the tested ocx binary")
    args = parser.parse_args()
    if args.dry_run:
        plan()
        return 0
    if shutil.which("docker") is None:
        raise SystemExit("capture: docker is required; install it from https://docs.docker.com/get-docker/")
    capture(resolve_binary(args.binary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
