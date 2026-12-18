#!/usr/bin/env python3
"""Fail unless every record of the tested `ocx` version and the generator agrees.

Tested version, all `X.Y.Z`, equal to pyproject.toml `[tool.ocx-sdk] tested-ocx`:
  src/ocx_sdk/bootstrap.py   the TESTED_OCX constant
  ocx.toml                   the core version of the `ocx` binding in [group.test.tools]
  README.md                  the line `Tested with ocx X.Y.Z.`
  docs/reference/api.md      the line `Tested ocx: X.Y.Z`
Minimum version: `minimum-ocx` equals the line `Minimum ocx: X.Y.Z` of docs/reference/api.md.
Generator: the `generator:` line of both PROVENANCE files equals the `sdkgen` record.
Exits 1 with one `version_records:` line per disagreement or unreadable record.
"""

from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROVENANCE = ("tests/conformance/PROVENANCE", "tests/fixtures/contract/PROVENANCE")
VERSION = r"(\d+\.\d+\.\d+)"


def _first(pattern: str, text: str) -> str | None:
    match = re.search(pattern, text, re.M)
    return match.group(1) if match else None


def findings(root: Path = ROOT) -> list[str]:
    """Disagreements between the version records."""
    out: list[str] = []

    def read(name: str) -> str | None:
        try:
            return (root / name).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            out.append(f"version_records: {name}: unreadable ({error})")
            return None

    def toml(name: str) -> dict:
        text = read(name)
        try:
            return tomllib.loads(text) if text is not None else {}
        except tomllib.TOMLDecodeError as error:
            out.append(f"version_records: {name}: unreadable ({error})")
            return {}

    def expect(name: str, text: str | None, pattern: str, want: str | None) -> None:
        if text is None:
            return
        found = _first(pattern, text)
        if found is None:
            out.append(f"version_records: {name}: no record found")
        elif found != want:
            out.append(f"version_records: {name} is {found}, the record says {want}")

    pyproject = toml("pyproject.toml")
    table = pyproject.get("tool", {}).get("ocx-sdk")
    if table is None:
        if pyproject:
            out.append("version_records: pyproject.toml: unreadable (no [tool.ocx-sdk] table)")
        table = {}
    tools = toml("ocx.toml").get("group", {}).get("test", {}).get("tools", {})
    tested, minimum = table.get("tested-ocx"), table.get("minimum-ocx")
    api = read("docs/reference/api.md")
    eol = r"[ \t\r]*$"
    expect(
        "src/ocx_sdk/bootstrap.py TESTED_OCX",
        read("src/ocx_sdk/bootstrap.py"),
        rf'^TESTED_OCX\b[^=\n]*=\s*"{VERSION}"[ \t]*(?:#.*)?$',
        tested,
    )
    expect("ocx.toml ocx binding", tools.get("ocx", ""), rf"^ocx\.sh/ocx/cli:{VERSION}(?![\d.])", tested)
    expect("README.md", read("README.md"), rf"^Tested with ocx {VERSION}\.{eol}", tested)
    expect("docs/reference/api.md Tested", api, rf"^Tested ocx: {VERSION}{eol}", tested)
    expect("docs/reference/api.md Minimum", api, rf"^Minimum ocx: {VERSION}{eol}", minimum)
    for name in PROVENANCE:
        expect(name, read(name), r"^generator: (\S+)[ \t\r]*$", table.get("sdkgen"))
    return out


def main(root: Path = ROOT) -> int:
    """Run the check; the exit code."""
    problems = findings(root)
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
