#!/usr/bin/env python3
"""Regenerate src/ocx_sdk/_generated/ from the generator pyproject.toml records and diff it against the committed tree.

The record is `[tool.ocx-sdk] sdkgen`, in one of two forms:
  git+<repo url>@<40-hex sha>                  built with `cargo install --git`
  <ref>:<tag>@sha256:<64-hex>                  run with `ocx package exec`; the digest names the image index, and the
                                               platform digests in it must equal those of the ocx.lock entry
`SDKGEN_SOURCE=<checkout of ocx>` overrides the record and builds the generator from that checkout.

Commands:
  generate  replace the generated tree and write `generated-sha256`
  check     regenerate into a temp dir, print one missing/extra/differs line per path, exit 1 on any
  digest    recompute the tree digest (no generator) and compare it with `generated-sha256`
  repin     `--sha <40 hex>` or `--image <ref>:<tag>@sha256:<64 hex>`: rewrite the record and both PROVENANCE
            generator lines, then run `check`
With CI=true and a git record, `check` prints one SKIPPED line and exits 0: CI has no ocx checkout to build from.
SDKGEN_SOURCE disables that skip, since it supplies a checkout.
"""

from __future__ import annotations

import argparse
import filecmp
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GENERATED = Path("src/ocx_sdk/_generated")
PROVENANCE = ("tests/conformance/PROVENANCE", "tests/fixtures/contract/PROVENANCE")
GIT_RE = re.compile(r"git\+(https://\S+?)@([0-9a-f]{40})")
OCI_RE = re.compile(r"([^\s@-][^\s@]*:[^\s@:/]+)@(sha256:[0-9a-f]{64})")
SHA_RE = re.compile(r"[0-9a-f]{40}")
GIT_URL = "https://github.com/ocx-sh/ocx"

Runner = Callable[..., None]


class CheckError(Exception):
    """A generator check failed."""

    pass


@dataclass(frozen=True)
class GitRecord:
    """A generator pinned to a git commit."""

    repo: str
    sha: str


@dataclass(frozen=True)
class OciRecord:
    """A generator pinned to an OCI image digest."""

    ref: str
    digest: str


def parse_record(text: str) -> GitRecord | OciRecord:
    """Parse the sdkgen record text."""
    if text.startswith("git+"):
        if m := GIT_RE.fullmatch(text):
            return GitRecord(m[1], m[2])
        raise CheckError(f"sdkgen record {text!r}: git form needs `git+<https url>@<40 lowercase hex sha>`")
    if m := OCI_RE.fullmatch(text):
        return OciRecord(m[1], m[2])
    raise CheckError(f"sdkgen record {text!r}: expected `git+<https url>@<40 hex>` or `<ref>:<tag>@sha256:<64 hex>`")


def index_digests(record: OciRecord) -> set[str]:
    """The platform manifest digests of the image index the record pins."""
    cmd = ["ocx", "--format", "json", "package", "inspect", "--", f"{record.ref}@{record.digest}"]
    done = subprocess.run(cmd, capture_output=True, encoding="utf-8")
    if done.returncode:
        raise CheckError(f"ocx package inspect {record.ref}: {done.stderr.strip()}")
    return {c["digest"] for c in json.loads(done.stdout)["packages"][0].get("candidates") or []}


def check_lock(record: OciRecord, lock_text: str, published: set[str]) -> None:
    """The index the record pins must hold exactly the platform digests ocx.lock has for the same declared ref."""
    for tool in tomllib.loads(lock_text).get("tool", []):
        if tool.get("declared") == record.ref:
            if published and published == set(tool.get("platforms", {}).values()):
                return
            raise CheckError(
                f"the platforms of sdkgen index {record.digest} are not the ocx.lock entry for {record.ref}"
            )
    raise CheckError(f"ocx.lock has no entry for {record.ref}")


def run(cmd: list[str], cwd: Path | None = None) -> None:
    """Run a command, raising CheckError when it cannot start or fails."""
    try:
        subprocess.run(cmd, cwd=cwd, check=True)
    except (OSError, subprocess.CalledProcessError) as error:
        raise CheckError(f"{' '.join(cmd[:3])} failed: {error}") from error


def tree_files(base: Path) -> dict[str, Path]:
    """Files under a directory by relative POSIX path."""
    if not base.is_dir():
        return {}
    return {
        p.relative_to(base).as_posix(): p
        for p in base.rglob("*")
        if p.is_file() and "__pycache__" not in p.relative_to(base).parts
    }


def tree_digest(base: Path) -> str:
    """sha256 over `relpath NUL sha256(bytes)` per file, sorted by POSIX relative path, `__pycache__` excluded."""
    outer = hashlib.sha256()
    for rel, path in sorted(tree_files(base).items()):
        outer.update(rel.encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    return outer.hexdigest()


def diff_trees(expected: Path, committed: Path) -> list[str]:
    """One line per file that differs, is missing from `committed`, or is extra in it."""
    want, have = tree_files(expected), tree_files(committed)
    problems = [f"missing: {f}" for f in want.keys() - have.keys()] + [f"extra: {f}" for f in have.keys() - want.keys()]
    problems += [f"differs: {f}" for f in want.keys() & have.keys() if not filecmp.cmp(want[f], have[f], shallow=False)]
    return sorted(problems, key=lambda line: line.split(": ", 1)[1])


def generate(root: Path, record_text: str, out: Path, env: Mapping[str, str], runner: Runner, lock_text: str) -> None:
    """Write the generator output into `out` from the source the record (or SDKGEN_SOURCE) names."""
    out_args = ["--lang", "python", "--out", str(out)]
    if source := env.get("SDKGEN_SOURCE"):
        runner(["cargo", "run", "-p", "ocx_sdkgen", "--", *out_args], cwd=Path(source))
        return
    record = parse_record(record_text)
    if isinstance(record, GitRecord):
        install = root / "target" / "sdkgen"
        runner(
            [
                "cargo",
                "install",
                "--git",
                record.repo,
                "--rev",
                record.sha,
                "--locked",
                "--root",
                str(install),
                "ocx_sdkgen",
            ]
        )
        runner([str(install / "bin" / "ocx-sdkgen"), *out_args])
    else:
        check_lock(record, lock_text, index_digests(record))
        runner(["ocx", "package", "exec", f"{record.ref}@{record.digest}", "--", "ocx-sdkgen", *out_args])


def read_records(root: Path) -> tuple[str, str]:
    """The `sdkgen` record and the ocx.lock text."""
    table = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8")).get("tool", {}).get("ocx-sdk", {})
    if not table.get("sdkgen"):
        raise CheckError("pyproject.toml has no [tool.ocx-sdk] sdkgen record")
    lock = root / "ocx.lock"
    return table["sdkgen"], lock.read_text(encoding="utf-8") if lock.exists() else ""


def set_record(root: Path, key: str, value: str) -> None:
    """Rewrite the one `key = "..."` line of [tool.ocx-sdk]; every other byte stays."""
    path = root / "pyproject.toml"
    text = path.read_bytes().decode("utf-8")  # bytes, not text IO: CRLF stays CRLF
    table = re.search(r"(?ms)^\[tool\.ocx-sdk\][ \t]*(?:#[^\r\n]*)?\r?$(.*?)(?=^\[|\Z)", text)
    if not table:
        raise CheckError("pyproject.toml has no [tool.ocx-sdk] table")
    body, count = re.subn(rf'(?m)^({re.escape(key)}\s*=\s*)"[^"\r\n]*"', lambda m: f'{m[1]}"{value}"', table[1])
    if count != 1:
        raise CheckError(f'pyproject.toml needs exactly one `{key} = "..."` line in [tool.ocx-sdk]')
    path.write_bytes((text[: table.start(1)] + body + text[table.end(1) :]).encode("utf-8"))


def set_provenance(root: Path, record: str) -> None:
    """Write the record into every PROVENANCE file."""
    for name in PROVENANCE:
        path = root / name
        text = path.read_bytes().decode("utf-8")
        new, count = re.subn(r"(?m)^generator: \S+(?=[ \t]*\r?$)", lambda _: f"generator: {record}", text)
        if count != 1:
            raise CheckError(f"{name} needs exactly one generator: line")
        path.write_bytes(new.encode("utf-8"))


def check(root: Path, env: Mapping[str, str], runner: Runner) -> int:
    """Check the generated tree against the record; the exit code."""
    record_text, lock_text = read_records(root)
    if env.get("CI") == "true" and not env.get("SDKGEN_SOURCE") and isinstance(parse_record(record_text), GitRecord):
        print(f"sdkgen: SKIPPED, the record {record_text} is a git commit and CI builds no generator from it")
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "generated"
        out.mkdir()
        generate(root, record_text, out, env, runner, lock_text)
        problems = diff_trees(out, root / GENERATED)
    for line in problems:
        kind, path = line.split(": ", 1)
        print(f"sdkgen: {GENERATED.as_posix()}/{path} {kind}", file=sys.stderr)
    return 1 if problems else 0


def main(argv: list[str], root: Path = ROOT, env: Mapping[str, str] = os.environ, runner: Runner = run) -> int:
    """Entry point; the exit code."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("command", choices=["generate", "check", "digest", "repin"])
    parser.add_argument("--sha")
    parser.add_argument("--image")
    args = parser.parse_args(argv)
    try:
        if args.command == "generate":
            record_text, lock_text = read_records(root)
            with tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp) / "generated"
                out.mkdir()
                generate(root, record_text, out, env, runner, lock_text)
                shutil.rmtree(root / GENERATED, ignore_errors=True)
                shutil.copytree(out, root / GENERATED)
            set_record(root, "generated-sha256", tree_digest(root / GENERATED))
            return 0
        if args.command == "digest":
            table = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["ocx-sdk"]
            actual = tree_digest(root / GENERATED)
            if table.get("generated-sha256") != actual:
                print(
                    f"sdkgen: {GENERATED.as_posix()} hashes to {actual}, "
                    f"generated-sha256 says {table.get('generated-sha256')}",
                    file=sys.stderr,
                )
                return 1
            return 0
        if args.command == "repin":
            if bool(args.sha) == bool(args.image):
                raise CheckError("repin needs exactly one of --sha <40 hex> or --image <ref>:<tag>@sha256:<64 hex>")
            if args.sha and not SHA_RE.fullmatch(args.sha):
                raise CheckError(f"--sha {args.sha!r}: expected 40 lowercase hex characters")
            if args.image and not OCI_RE.fullmatch(args.image):
                raise CheckError(f"--image {args.image!r}: expected `<ref>:<tag>@sha256:<64 hex>`")
            record = f"git+{GIT_URL}@{args.sha}" if args.sha else args.image
            set_record(root, "sdkgen", record)
            set_provenance(root, record)
        return check(root, env, runner)
    except (CheckError, OSError, KeyError) as error:
        print(f"sdkgen: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
