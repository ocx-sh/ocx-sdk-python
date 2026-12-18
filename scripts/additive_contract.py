#!/usr/bin/env python3
"""Prove an additive contract change regenerates to a non-breaking release.

Two contract dirs are written from the vendored base (tests/fixtures/contract):
  additive  `ocx clean` gains an optional `--quiet` switch and the `Clean` report gains an optional `note` string
  negative  `ocx clean` gains a required positional `target` (a break by any reading)
Each is regenerated with `--contract` into a copy of `src/`, which sits in a throwaway git repo whose only commit
is the committed tree. `griffe check ocx_sdk -s src -a HEAD` then runs on the copy. The additive case must be
green and the negative control must be red.
`SDKGEN_SOURCE=<ocx checkout>` overrides the generator record. With `CI=true` and a git record the proof prints
one SKIPPED line and exits 0, as for sdkgen_check.py.
"""

from __future__ import annotations

import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Callable, Mapping
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "tests" / "fixtures" / "contract"
INSTALL_ROOT = ROOT / "target" / "sdkgen"
GIT_RE = re.compile(r"git\+(https://\S+?)@([0-9a-f]{40})")
OCI_RE = re.compile(r"([^\s@]+:[^\s@:/]+@sha256:[0-9a-f]{64})")
GIT = [
    "git",
    "-c",
    "user.name=additive-proof",
    "-c",
    "user.email=additive-proof@localhost",
    "-c",
    "commit.gpgsign=false",
]

Runner = Callable[..., None]
CaseRunner = Callable[[Callable[[Path, Path], None]], tuple[int, str]]


class ProofError(Exception):
    """The additive-contract proof failed."""

    pass


def _args(document: dict, command: str) -> list:
    return next(c for c in document["root"]["commands"] if c["path"] == [command])["args"]


def additive(base: Path, dest: Path) -> None:
    """Copy `base` to `dest` with one optional report field and one optional flag added."""
    shutil.copytree(base, dest)
    cli = json.loads((dest / "cli.json").read_text(encoding="utf-8"))
    flag = copy.deepcopy(next(a for a in _args(cli, "clean") if a["id"] == "force"))
    flag.update(id="quiet", long="quiet", help="Print nothing but the report")
    _args(cli, "clean").append(flag)
    (dest / "cli.json").write_text(json.dumps(cli, indent=2) + "\n", encoding="utf-8")
    reports = json.loads((dest / "reports.json").read_text(encoding="utf-8"))
    reports["$defs"]["Clean"]["properties"]["note"] = {"type": "string", "description": "Free text the clean attached."}
    (dest / "reports.json").write_text(json.dumps(reports, indent=2) + "\n", encoding="utf-8")


def negative(base: Path, dest: Path) -> None:
    """Copy `base` to `dest` with one required positional added to `ocx clean`."""
    shutil.copytree(base, dest)
    cli = json.loads((dest / "cli.json").read_text(encoding="utf-8"))
    positional = copy.deepcopy(next(a for a in _args(cli, "remove") if a["id"] == "identifiers"))
    positional.update(id="target", position=1, repeatable=False, value_name="TARGET", help="What to clean")
    positional["num_args"] = {"min": 1, "max": 1}
    _args(cli, "clean").append(positional)
    (dest / "cli.json").write_text(json.dumps(cli, indent=2) + "\n", encoding="utf-8")


def run(cmd: list[str], cwd: Path | None = None) -> None:
    """Run a command, raising ProofError when it cannot start or fails."""
    try:
        subprocess.run(cmd, cwd=cwd, check=True)
    except (OSError, subprocess.CalledProcessError) as error:
        raise ProofError(f"{' '.join(cmd[:3])} failed: {error}") from error


def names_required_parameter(output: str) -> bool:
    """True when a griffe report line names the required `target` parameter the negative contract adds."""
    return any("target" in line and "added as required" in line for line in output.splitlines())


def git(args: list[str], cwd: Path) -> None:
    """Run git in `cwd`; a failure becomes a ProofError that names the command."""
    cmd = [*GIT, *args]
    try:
        subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, encoding="utf-8")
    except (OSError, subprocess.CalledProcessError) as error:
        detail = getattr(error, "stderr", "") or error
        raise ProofError(f"{' '.join(['git', *args])} failed in {cwd}: {str(detail).strip()}") from error


def generator_binary(install_root: Path, platform: str = sys.platform) -> Path:
    """Path of the generator binary under an install root for a platform."""
    return install_root / "bin" / ("ocx-sdkgen.exe" if platform == "win32" else "ocx-sdkgen")


def generate(record: str, out: Path, contract: Path, env: Mapping[str, str], runner: Runner = run) -> None:
    """Write the generator output for `contract` into `out` from the source `record` (or SDKGEN_SOURCE) names."""
    args = ["--lang", "python", "--out", str(out), "--contract", str(contract)]
    if source := env.get("SDKGEN_SOURCE"):
        runner(["cargo", "run", "--locked", "-p", "ocx_sdkgen", "--", *args], cwd=Path(source))
    elif m := GIT_RE.fullmatch(record):
        runner(
            ["cargo", "install", "--git", m[1], "--rev", m[2], "--locked", "--root", str(INSTALL_ROOT), "ocx_sdkgen"]
        )
        runner([str(generator_binary(INSTALL_ROOT)), *args])
    elif m := OCI_RE.fullmatch(record):
        runner(["ocx", "package", "exec", m[1], "--", "ocx-sdkgen", *args])
    else:
        raise ProofError(
            f"sdkgen record {record!r}: expected `git+<https url>@<40 hex>` or `<ref>:<tag>@sha256:<64 hex>`"
        )


def run_case(build: Callable[[Path, Path], None], env: Mapping[str, str], record: str) -> tuple[int, str]:
    """Regenerate a copy of `src/` from the built contract and `griffe check` it against the committed tree."""
    with tempfile.TemporaryDirectory() as tmp:
        contract, crate, out = Path(tmp) / "contract", Path(tmp) / "crate", Path(tmp) / "out"
        build(BASE, contract)
        shutil.copytree(ROOT / "src", crate / "src", ignore=shutil.ignore_patterns("__pycache__"))
        for cmd in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "committed tree"]):
            git(cmd, crate)
        generate(record, out, contract, env)
        shutil.rmtree(crate / "src" / "ocx_sdk" / "_generated")
        shutil.move(out, crate / "src" / "ocx_sdk" / "_generated")
        cmd = [sys.executable, "-m", "griffe", "check", "ocx_sdk", "-s", "src", "-a", "HEAD"]
        try:
            done = subprocess.run(cmd, cwd=crate, capture_output=True, encoding="utf-8")
        except OSError as error:
            raise ProofError(f"{' '.join(cmd[1:4])} failed to start: {error}") from error
        output = done.stdout + done.stderr
        if "No module named griffe" in output:
            raise ProofError("griffe is missing: run `ocx exec -- uv sync` (it is in the dev dependency group)")
        return done.returncode, output


def read_record() -> str:
    """The sdkgen record from pyproject.toml."""
    record = (
        tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        .get("tool", {})
        .get("ocx-sdk", {})
        .get("sdkgen")
    )
    if not record:
        raise ProofError("pyproject.toml [tool.ocx-sdk] has no sdkgen record")
    return record


def main(env: Mapping[str, str] = os.environ, case_runner: CaseRunner | None = None, record: str | None = None) -> int:
    """Run the additive-contract proof; the exit code."""
    try:
        record = record or read_record()
        if env.get("CI", "").lower() == "true" and record.startswith("git+") and not env.get("SDKGEN_SOURCE"):
            print(f"additive-proof: SKIPPED in CI for the git record {record}; a local run covers it")
            return 0
        case_runner = case_runner or (lambda build: run_case(build, env, record))
        status = 0
        code, output = case_runner(additive)
        if code == 0:
            print("additive-proof: additive case is non-breaking")
        else:
            print(f"additive-proof: additive case is not a non-breaking change:\n{output}", file=sys.stderr)
            status = 1
        code, output = case_runner(negative)
        if code == 0:
            print("additive-proof: negative control reported no break", file=sys.stderr)
            status = 1
        elif not names_required_parameter(output):
            print(
                f"additive-proof: negative control failed without reporting the added required parameter:\n{output}",
                file=sys.stderr,
            )
            status = 1
        else:
            print("additive-proof: negative control red, as required")
        return status
    except ProofError as error:
        print(f"additive-proof: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
