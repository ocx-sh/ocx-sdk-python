#!/usr/bin/env python3
"""Check the public API against the newest release that already ships the generated layer.

Baseline: the highest `vX.Y.Z` tag whose tree holds `src/ocx_sdk/_generated/`. With none, print one
`api-check: SKIPPED` line and exit 0. Otherwise run `griffe check ocx_sdk -s src -a <tag>`; a reported
break passes only when the package's (major, minor) exceeds the baseline's, the pre-1.0 break window.
"""

from __future__ import annotations

import re
import subprocess
import sys
import tomllib
from collections.abc import Callable
from pathlib import Path

RELEASE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
GENERATED = "src/ocx_sdk/_generated"
INSTALL = "ocx exec -- uv sync"
BREAKAGE = re.compile(r"^\S.*:\d+: \S.*: \S", re.M)

Runner = Callable[[list[str], Path], tuple[int, str]]


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(["git", *args], cwd=root, capture_output=True, encoding="utf-8")
    except OSError as error:
        raise RuntimeError(f"git failed: {error}") from error


def baseline(root: Path) -> str | None:
    """The highest release tag off HEAD whose tree holds the generated layer, or None.

    On a release tag HEAD carries that tag itself; comparing the tree with itself would always pass.
    """
    done = _git(root, "tag", "--list", "v*")
    if done.returncode != 0:
        raise RuntimeError(done.stderr.strip() or "git tag failed")
    at_head = set(_git(root, "tag", "--points-at", "HEAD").stdout.split())
    found = [
        (tuple(map(int, m.groups())), tag)
        for tag in done.stdout.split()
        if tag not in at_head
        and (m := RELEASE.match(tag))
        and _git(root, "cat-file", "-e", f"{tag}:{GENERATED}").returncode == 0
    ]
    return max(found)[1] if found else None


def run(cmd: list[str], cwd: Path) -> tuple[int, str]:
    """Run a command; its exit code and combined output."""
    done = subprocess.run(cmd, cwd=cwd, capture_output=True, encoding="utf-8")
    return done.returncode, done.stdout + done.stderr


def main(root: Path | None = None, runner: Runner = run) -> int:
    """Compare the public API against the baseline release tag; the exit code."""
    root = root or Path(__file__).resolve().parents[1]
    try:
        tag = baseline(root)
    except RuntimeError as error:
        print(f"api-check: {error}", file=sys.stderr)
        return 1
    if tag is None:
        print("api-check: SKIPPED, no vX.Y.Z tag holds src/ocx_sdk/_generated/ yet")
        return 0
    try:
        code, output = runner([sys.executable, "-m", "griffe", "check", "ocx_sdk", "-s", "src", "-a", tag], root)
    except OSError as error:
        code, output = 1, f"{error}: No module named griffe"
    if code and "No module named griffe" in output:
        print(
            f"api-check: griffe did not start: run `{INSTALL}` (griffe is a dev dependency)\n{output}", file=sys.stderr
        )
        return 1
    if code == 0:
        print(f"api-check: no break against {tag}")
        return 0
    if code != 1 or "Traceback" in output or not BREAKAGE.search(output):
        print(f"api-check: griffe failed (exit {code}) and did not report a break:\n{output}", file=sys.stderr)
        return 1
    current = tuple(
        map(
            int,
            tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"].split(".")[:2],
        )
    )
    base = tuple(map(int, RELEASE.match(tag).groups()[:2]))  # type: ignore[union-attr]  # tag is from baseline(), which matched RELEASE
    if current > base:
        print(
            f"api-check: breaks against {tag} are allowed, "
            f"version {current[0]}.{current[1]} exceeds {base[0]}.{base[1]}\n{output}"
        )
        return 0
    print(
        f"api-check: breaks against {tag} within version {current[0]}.{current[1]}; bump the minor or fix:\n{output}",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
