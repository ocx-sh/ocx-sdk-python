#!/usr/bin/env python3
"""Compare or rewrite the captured-output fences of docs pages.

Usage:
  doc_capture.py (--check | --write) [--captures DIR] PAGE...

A page marks a captured output with the line `<!-- output: <slug> -->`
followed by a ```text fence. The capture for a slug is
`<DIR>/<slug>.txt`, default DIR `target/docs/captures`.

  --check  exit 1 when a marked fence body differs from the normalized
           capture. Prints `page:line`, the slug and a unified diff. A marker
           without a capture file also exits 1.
  --write  replace only the fence body after each marker. A second run
           changes nothing.

Exit codes: 0 clean, 1 findings, 2 usage error or a missing page.
Standard library only.
"""

from __future__ import annotations

import argparse
import difflib
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import NamedTuple

MARKER_RE = re.compile(r"^\s*<!--\s*output:\s*(\S+?)\s*-->\s*$")
# Copied fence grammar; keep in sync with tests/docs/test_binding.py and the docs-quality checks/ scripts.
FENCE_RE = re.compile(r"^(\s*)(`{3,}|~{3,})[ \t]*(.*)$")
SHA_RE = re.compile(r"sha256:[0-9a-f]{64}")
DURATION_RE = re.compile(r"\b\d+(\.\d+)?\s?(ms|s)\b")
CANARY_RE = re.compile(r"\b(\d+\.\d+\.\d+)-canary(?:[+.]?\w+)*")
LOCAL_RE = re.compile(r"(?:localhost|127\.0\.0\.1):\d+")


class Marker(NamedTuple):
    """One `<!-- output: slug -->` marker with its fence."""

    slug: str
    marker_line: int  # 1-based line of the `<!-- output: slug -->` comment
    fence_start: int  # 1-based line of the opening fence
    fence_end: int  # 1-based line of the closing fence
    body: str  # text between the fence lines


def normalize(text: str, tmp_root: str) -> str:
    """Apply the five normalizer rules, in order."""
    root = tmp_root.rstrip("/")
    if root:
        text = re.sub(re.escape(root) + r"(?![\w.-])", "<tmp>", text)
    text = SHA_RE.sub("sha256:<digest>", text)
    text = DURATION_RE.sub("<duration>", text)
    text = CANARY_RE.sub(r"\1", text)
    return LOCAL_RE.sub("localhost:5000", text)


def _closes(line: str, mark: str) -> bool:
    close = FENCE_RE.match(line)
    return bool(close and close.group(2)[0] == mark[0] and len(close.group(2)) >= len(mark) and not close.group(3))


def scan(page_text: str) -> tuple[list[Marker], list[tuple[str, int]]]:
    """Return (paired markers, (slug, line) of markers lacking a closed fence).

    Marker lines inside an open fence are page markup examples and are skipped.
    """
    lines = page_text.split("\n")
    found: list[Marker] = []
    unpaired: list[tuple[str, int]] = []
    i = 0
    while i < len(lines):
        opening = FENCE_RE.match(lines[i])
        if opening:  # a fence that is not a marker's: skip to its close
            mark = opening.group(2)
            i = next((j for j in range(i + 1, len(lines)) if _closes(lines[j], mark)), len(lines)) + 1
            continue
        m = MARKER_RE.match(lines[i])
        if m:
            fence = FENCE_RE.match(lines[i + 1]) if i + 1 < len(lines) else None
            end = None
            if fence:
                mark = fence.group(2)
                end = next((j for j in range(i + 2, len(lines)) if _closes(lines[j], mark)), None)
            if end is None:
                unpaired.append((m.group(1), i + 1))
            else:
                found.append(Marker(m.group(1), i + 1, i + 2, end + 1, "\n".join(lines[i + 2 : end])))
                i = end
        i += 1
    return found, unpaired


def markers(page_text: str) -> list[Marker]:
    """Return one Marker per output marker line that has a closed fence."""
    return scan(page_text)[0]


BASETEMP_RE = re.compile(r"\S*/pytest-of-[^/]+/pytest-\d+/docs-examples\d*")


def _capture(captures: Path, slug: str) -> str | None:
    """Normalized capture body for a slug, or None when the file is missing."""
    path = captures / f"{slug}.txt"
    if not path.is_file():
        return None
    text = path.read_text()
    root_file = captures / f"{slug}.root"
    root = root_file.read_text().strip() if root_file.is_file() else ""
    text = normalize(text, root)
    text = BASETEMP_RE.sub("<tmp>", text)  # fallback for a missing root file, and any leftover basetemp
    return text.rstrip("\n")


def _report_unpaired(page: Path, unpaired: Sequence[tuple[str, int]]) -> int:
    for slug, line in unpaired:
        print(f"{page}:{line}: marker {slug} has no closed text fence")
    return 1 if unpaired else 0


def check(pages: Sequence[Path], captures: Path) -> int:
    """Exit 1 when a marked fence differs from its normalized capture."""
    status = 0
    for page in pages:
        found, unpaired = scan(page.read_text())
        status |= _report_unpaired(page, unpaired)
        for mk in found:
            want = _capture(captures, mk.slug)
            where = f"{page}:{mk.marker_line}"
            if want is None:
                print(f"{where}: {mk.slug}: no capture file {captures / (mk.slug + '.txt')}")
                status = 1
            elif want != mk.body:
                print(f"{where}: {mk.slug}: fence differs from capture")
                diff = difflib.unified_diff(mk.body.split("\n"), want.split("\n"), "page", "capture", lineterm="")
                print("\n".join(diff))
                status = 1
    return status


def write(pages: Sequence[Path], captures: Path) -> int:
    """Rewrite only the fence body after each marker."""
    status = 0
    for page in pages:
        original = page.read_text()
        lines = original.split("\n")
        found, unpaired = scan(original)
        status |= _report_unpaired(page, unpaired)
        # Splice from the bottom so earlier line numbers stay valid.
        for mk in reversed(found):
            want = _capture(captures, mk.slug)
            if want is None:
                print(f"{page}:{mk.marker_line}: {mk.slug}: no capture file")
                status = 1
                continue
            lines[mk.fence_start : mk.fence_end - 1] = want.split("\n") if want else []
        new_text = "\n".join(lines)
        if new_text != original:
            page.write_text(new_text)
    return status


def main(argv: Sequence[str]) -> int:
    """CLI entry; returns the exit code."""
    parser = argparse.ArgumentParser(prog="doc_capture.py", description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write", action="store_true")
    parser.add_argument("--captures", type=Path, default=Path("target/docs/captures"))
    parser.add_argument("pages", nargs="+", type=Path, metavar="PAGE")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    for page in args.pages:
        if not page.is_file():
            print(f"doc_capture.py: no such page: {page}", file=sys.stderr)
            return 2
    return check(args.pages, args.captures) if args.check else write(args.pages, args.captures)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
