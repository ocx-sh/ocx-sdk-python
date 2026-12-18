#!/usr/bin/env python3
"""Check the vendored inputs (tests/conformance/, tests/fixtures/contract/) against their PROVENANCE files.

Always: PROVENANCE lists exactly the vendored files with their sha256, and
`commit:` is 40 hex. `commit:` names the corpus source commit and is independent
of the `sdkgen` generator record, so `sdkgen_check.py repin` leaves it alone.
The conformance harness (`conftest.py`, `_corpus.py`, `test_*.py` at the top
level of tests/conformance/) is not vendored.
Reference compare (vendored files byte-equal to upstream):
  tests/conformance     `SDKGEN_CORPUS` when set; else, with an OCI record, the `SDKGEN_CORPUS` directory of the
                        recorded package's environment (an inherited value is not read then); else the git source
  tests/fixtures/contract   the git source at the recorded commit: `$SDKGEN_SOURCE=<ocx checkout>`, or a shallow
                        fetch of the recorded repo
With CI=true and a git record every comparison that would need the network is skipped with one SKIPPED line, unless
SDKGEN_CORPUS or SDKGEN_SOURCE supplies the reference locally; the self-check still runs.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Mapping
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENDORED = ("tests/conformance", "tests/fixtures/contract")
GIT_RE = re.compile(r"git\+(https://\S+?)@([0-9a-f]{40})")
OCI_RE = re.compile(r"([^\s@-][^\s@]*:[^\s@:/]+)@(sha256:[0-9a-f]{64})")
SHA_LINE = re.compile(r"([0-9a-f]{64})  (\S.*)")
HTTPS_REPO = re.compile(r"https://[^\s@-][^\s@]*")
COMMIT_RE = re.compile(r"[0-9a-f]{40}")
HARNESS = ("conftest.py", "_corpus.py")
BRACES = re.compile(r"(.*)/\{([^{}]+)\}(\.\w+)$")


class CheckError(Exception):
    """A corpus check failed."""

    pass


def provenance(vendored: Path) -> tuple[dict[str, str], dict[str, str]]:
    """Return (header key -> value, relative path -> sha256)."""
    path = vendored / "PROVENANCE"
    if not path.is_file():
        raise CheckError(f"{path}: missing")
    header: dict[str, str] = {}
    digests: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if m := SHA_LINE.fullmatch(line):
            digests[m[2]] = m[1]
        elif ": " in line:
            key, _, value = line.partition(": ")
            header.setdefault(key, value)
    return header, digests


def is_harness(rel: Path) -> bool:
    """The conformance harness sits at the top of tests/conformance/; case directories hold only vendored files."""
    return len(rel.parts) == 1 and rel.suffix == ".py" and (rel.name in HARNESS or rel.name.startswith("test_"))


def vendored_files(vendored: Path) -> dict[str, Path]:
    """Vendored files by relative POSIX path."""
    return {
        p.relative_to(vendored).as_posix(): p
        for p in vendored.rglob("*")
        if p.is_file()
        and p.name != "PROVENANCE"
        and "__pycache__" not in p.parts
        and not (vendored.name == "conformance" and is_harness(p.relative_to(vendored)))
    }


def check_self(vendored: Path) -> tuple[dict[str, str], dict[str, Path]]:
    """Check the vendored corpus against its own PROVENANCE."""
    header, digests = provenance(vendored)
    files = vendored_files(vendored)
    problems = [
        f"{vendored.name}/{n}: listed in PROVENANCE, not vendored" for n in sorted(digests.keys() - files.keys())
    ]
    problems += [
        f"{vendored.name}/{n}: vendored, not listed in PROVENANCE" for n in sorted(files.keys() - digests.keys())
    ]
    problems += [
        f"{vendored.name}/{n}: sha256 differs from PROVENANCE"
        for n in sorted(digests.keys() & files.keys())
        if hashlib.sha256(files[n].read_bytes()).hexdigest() != digests[n]
    ]
    commit = header.get("commit", "")
    if not COMMIT_RE.fullmatch(commit):
        problems.append(f"{vendored.name}: PROVENANCE commit {commit!r} is not 40 lowercase hex")
    if problems:
        raise CheckError("\n".join(problems))
    return header, files


def reference_from_dir(directory: Path) -> dict[str, bytes]:
    """Reference files read from a directory."""
    if not directory.is_dir():
        raise CheckError(f"{directory}: not a directory")
    return {p.relative_to(directory).as_posix(): p.read_bytes() for p in directory.rglob("*") if p.is_file()}


def git(repo: Path, *args: str) -> bytes:
    """Run git in a repo; its stdout."""
    result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if result.returncode:
        raise CheckError(f"git {' '.join(args)}: {result.stderr.decode(errors='replace').strip()}")
    return result.stdout


def reference_from_commit(repo: Path, commit: str, source: str) -> dict[str, bytes]:
    """The files of `source` at `commit`, by path relative to it. `dir/{a,b}.json` names two files of `dir`."""
    source = source.rstrip("/")
    wanted: set[str] | None = None
    if m := BRACES.fullmatch(source):
        source = m[1].rstrip("/")
        wanted = {name + m[3] for name in m[2].split(",")}
    names = git(repo, "ls-tree", "-r", "-z", "--name-only", commit, "--", source).decode().split("\0")[:-1]
    return {
        name[len(source) + 1 :]: git(repo, "show", f"{commit}:{name}")
        for name in names
        if wanted is None or name[len(source) + 1 :] in wanted
    }


def package_corpus(record: str) -> Path:
    """The `SDKGEN_CORPUS` directory in the environment of the package an OCI record names."""
    done = subprocess.run(
        ["ocx", "--format", "json", "package", "env", "--", record], capture_output=True, encoding="utf-8"
    )
    if done.returncode:
        raise CheckError(f"ocx package env {record}: {done.stderr.strip()}")
    for item in json.loads(done.stdout)["items"]:
        if item["key"] == "SDKGEN_CORPUS":
            return Path(item["value"])
    raise CheckError(f"the environment of {record} has no SDKGEN_CORPUS")


def compare(files: dict[str, Path], reference: dict[str, bytes], where: str) -> None:
    """Raise CheckError when vendored files differ from the reference."""
    ref = {k: v for k, v in reference.items() if k != "PROVENANCE"}
    problems = [f"{n}: in {where}, not vendored" for n in sorted(ref.keys() - files.keys())]
    problems += [f"{n}: vendored, not in {where}" for n in sorted(files.keys() - ref.keys())]
    problems += [
        f"{n}: differs from {where}" for n in sorted(files.keys() & ref.keys()) if files[n].read_bytes() != ref[n]
    ]
    if problems:
        raise CheckError("\n".join(problems))


def compare_git(header: dict[str, str], files: dict[str, Path], env: Mapping[str, str]) -> None:
    """Compare the vendored files against the recorded git commit."""
    source, commit = header.get("source"), header["commit"]
    if not source:
        raise CheckError("PROVENANCE has no source line")
    if checkout := env.get("SDKGEN_SOURCE"):
        compare(files, reference_from_commit(Path(checkout), commit, source), f"{checkout}@{commit}")
        return
    repo = header.get("repo", "")
    if not HTTPS_REPO.fullmatch(repo):
        raise CheckError(f"PROVENANCE repo {repo!r} is not an https:// URL")
    with tempfile.TemporaryDirectory() as tmp:
        git(Path(tmp), "init", "-q")
        git(Path(tmp), "fetch", "-q", "--depth", "1", "--", repo, commit)
        compare(files, reference_from_commit(Path(tmp), commit, source), f"{repo}@{commit}")


def main(root: Path = ROOT, env: Mapping[str, str] = os.environ) -> int:
    """Run the corpus check; the exit code."""
    try:
        table = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["ocx-sdk"]
        record = table["sdkgen"]
        checked = [check_self(root / rel) for rel in VENDORED]
        if not (OCI_RE.fullmatch(record) or GIT_RE.fullmatch(record)):
            raise CheckError(f"unrecognised sdkgen record {record!r}")
        ci = bool(GIT_RE.fullmatch(record)) and env.get("CI") == "true"
        (conf_header, conf_files), (gold_header, gold_files) = checked
        skipped = []
        if ci and not (env.get("SDKGEN_CORPUS") or env.get("SDKGEN_SOURCE")):
            skipped.append(VENDORED[0])
        elif corpus := env.get("SDKGEN_CORPUS"):
            compare(conf_files, reference_from_dir(Path(corpus)), corpus)
        elif OCI_RE.fullmatch(record):
            compare(conf_files, reference_from_dir(package_corpus(record)), record)
        else:
            compare_git(conf_header, conf_files, env)
        if ci and not env.get("SDKGEN_SOURCE"):
            skipped.append(VENDORED[1])
        else:
            compare_git(gold_header, gold_files, env)
        if skipped:
            print(
                f"corpus-check: SKIPPED the source comparison of {', '.join(skipped)}: "
                f"the record {record} is a git commit and CI has no checkout"
            )
    except KeyError as error:
        print(f"corpus-check: pyproject.toml has no [tool.ocx-sdk] {error.args[0]} record", file=sys.stderr)
        return 1
    except (CheckError, OSError) as error:
        print(f"corpus-check: {error}", file=sys.stderr)
        return 1
    total = sum(len(files) for _, files in checked)
    print(f"corpus-check: {total} vendored files match" + (" their PROVENANCE digests" if skipped else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
