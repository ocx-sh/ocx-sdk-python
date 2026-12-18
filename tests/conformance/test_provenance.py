"""The vendored corpus names the commit it came from and hashes every file it holds."""

from __future__ import annotations

import hashlib
import re
import tomllib
from collections import Counter
from pathlib import Path

import pytest
from _corpus import VENDORED, corpus_root

SHA_LINE = re.compile(r"([0-9a-f]{64})  (\S.*)")
FIXTURES = VENDORED.parent / "fixtures" / "contract" / "PROVENANCE"


def read(path: Path) -> tuple[dict[str, str], list[tuple[str, str]]]:
    """The header and the `(path, sha256)` lines of a PROVENANCE file, in file order."""
    header: dict[str, str] = {}
    lines: list[tuple[str, str]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if match := SHA_LINE.fullmatch(line):
            lines.append((match[2], match[1]))
        elif ": " in line:
            key, _, value = line.partition(": ")
            header.setdefault(key, value)
    return header, lines


def provenance() -> tuple[dict[str, str], list[tuple[str, str]]]:
    """PROVENANCE of the corpus root, else of the vendored directory."""
    path = corpus_root() / "PROVENANCE"
    return read(path if path.is_file() else VENDORED / "PROVENANCE")


def corpus_files() -> dict[str, Path]:
    root = corpus_root()
    # The vendored directory also holds these tests and their caches; the corpus never has them.
    own = {"conftest.py", "_corpus.py"}

    def is_own(path: Path) -> bool:
        relative = path.relative_to(root)
        return "__pycache__" in relative.parts or (
            len(relative.parts) == 1 and (path.name in own or re.fullmatch(r"test_.*\.py", path.name) is not None)
        )

    return {
        p.relative_to(root).as_posix(): p
        for p in root.rglob("*")
        if p.is_file() and p.name != "PROVENANCE" and not is_own(p)
    }


def recorded() -> str:
    pyproject = tomllib.loads((VENDORED.parents[1] / "pyproject.toml").read_text(encoding="utf-8"))
    return pyproject["tool"]["ocx-sdk"]["sdkgen"]


def test_provenance_names_the_commit_and_a_digest_per_file() -> None:
    header, lines = provenance()
    # `commit:` names the corpus source, which a generator repin leaves in place; `corpus_check.py` compares the bytes.
    assert re.fullmatch(r"[0-9a-f]{40}", header["commit"])
    assert sorted(path for path, _ in lines) == sorted(corpus_files())


def test_provenance_lists_each_path_once() -> None:
    _, lines = provenance()
    assert [path for path, count in Counter(path for path, _ in lines).items() if count > 1] == []


def test_vendored_files_match_their_provenance_digests() -> None:
    _, lines = provenance()
    digests = dict(lines)
    differing = [
        name
        for name, path in corpus_files().items()
        if hashlib.sha256(path.read_bytes()).hexdigest() != digests.get(name)
    ]
    assert differing == []


@pytest.mark.parametrize("path", [VENDORED / "PROVENANCE", FIXTURES], ids=["conformance", "contract"])
def test_provenance_generator_equals_the_recorded_generator(path: Path) -> None:
    header, _ = read(path)
    assert header["generator"] == recorded()
