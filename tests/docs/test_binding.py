"""Unit-tier binding between published pages and tested examples (C-003).

Reads pages from the filesystem, so untracked pages count. Needs no binary.
"""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

# Same fence rule as .claude/skills/docs-quality-reference/checks/doc_examples.py.
FENCE_RE = re.compile(r"^(\s*)(`{3,}|~{3,})[ \t]*(.*)$")
OUTPUT_RE = re.compile(r"^\s*<!--\s*output:\s*(\S+)\s*-->\s*$")
REF_PAGE_RE = re.compile(r"^\s*<!--\s*doc:\s*(ref-\S+?)\s*-->\s*$")
DOC_KEY_RE = re.compile(r"^#\s*doc:\s*(\S+)\s*$")


def published_pages(root: Path) -> list[Path]:
    pages = sorted((root / "docs").glob("**/*.md"))
    pages += [p for p in (root / "README.md", root / "CHANGELOG.md") if p.is_file()]
    return pages


def example_files(root: Path) -> list[Path]:
    return sorted(p for p in (root / "tests/docs/examples").glob("*.py") if not p.name.startswith("_"))


def header_key(lines: list[str]) -> str | None:
    for line in lines[:10]:
        m = DOC_KEY_RE.match(line)
        if m:
            return m.group(1)
    return None


def region(lines: list[str]) -> str | None:
    """Text between `# doc-begin` and `# doc-end`, trimmed; None when absent."""
    stripped = [ln.strip() for ln in lines]
    if "# doc-begin" not in stripped or "# doc-end" not in stripped:
        return None
    begin, end = stripped.index("# doc-begin"), stripped.index("# doc-end")
    return "\n".join(lines[begin + 1 : end]).strip()


def scan_fences(lines: list[str]):
    """Yield ('fence', line_no, info, body_lines) and ('marker', line_no, slug) in order."""
    i = 0
    while i < len(lines):
        line = lines[i]
        om = OUTPUT_RE.match(line)
        if om:
            yield ("marker", i + 1, om.group(1))
            i += 1
            continue
        m = FENCE_RE.match(line)
        if not m:
            i += 1
            continue
        marker, info = m.group(2), m.group(3).strip()
        start = i + 1
        body: list[str] = []
        i += 1
        while i < len(lines):
            close = FENCE_RE.match(lines[i])
            if (
                close
                and close.group(2)[0] == marker[0]
                and len(close.group(2)) >= len(marker)
                and not close.group(3).strip()
            ):
                break
            body.append(lines[i])
            i += 1
        i += 1
        yield ("fence", start, info, body)


def violations(root: Path) -> list[str]:
    out: list[str] = []
    examples: dict[str, tuple[Path, list[str]]] = {}
    for path in example_files(root):
        lines = path.read_text().splitlines()
        rel = path.relative_to(root).as_posix()
        key = header_key(lines)
        if key is None:
            out.append(f"{rel}:1: no `# doc: <slug>` line in lines 1 to 10")
            continue
        if key != path.stem:
            out.append(f"{rel}:1: slug {key!r} does not equal the file name {path.stem!r}")
        examples[key] = (path, lines)
        stripped = [ln.strip() for ln in lines]
        if "# doc-begin" not in stripped or "# doc-end" not in stripped:
            out.append(f"{rel}:1: missing `# doc-begin` or `# doc-end`")
            continue
        for n, ln in enumerate(stripped[: stripped.index("# doc-begin")], start=1):
            if ln and not ln.startswith("#"):
                out.append(f"{rel}:{n}: code above `# doc-begin`")

    cited: set[str] = set()
    page_refs: dict[str, str] = {}
    for page in published_pages(root):
        rel = page.relative_to(root).as_posix()
        lines = page.read_text().splitlines()
        for n, line in enumerate(lines, start=1):
            rm = REF_PAGE_RE.match(line)
            if rm:
                page_refs.setdefault(rm.group(1), f"{rel}:{n}")
        events = list(scan_fences(lines))
        after_run = False
        for idx, ev in enumerate(events):
            if ev[0] == "marker":
                _, n, slug = ev
                after_run = False
                if slug not in examples:
                    out.append(f"{rel}:{n}: output marker {slug!r} has no example file")
                nxt = events[idx + 1] if idx + 1 < len(events) else None
                nxt_line = n + 1
                while nxt_line <= len(lines) and not lines[nxt_line - 1].strip():
                    nxt_line += 1
                if not (nxt and nxt[0] == "fence" and nxt[1] == nxt_line and nxt[2].split()[:1] == ["text"]):
                    out.append(f"{rel}:{n}: output marker {slug!r} has no `text` fence right after it")
                continue
            _, n, info, body = ev
            kind = info.split()[0] if info.split() else ""
            if kind == "text" and after_run:
                out.append(f"{rel}:{n}: `text` fence after a `python-run` fence has no output marker")
            after_run = kind == "python-run"
            if not after_run:
                continue
            first = body[0].strip() if body else ""
            km = DOC_KEY_RE.match(first)
            if not km:
                out.append(f"{rel}:{n}: `python-run` fence has no `# doc: <slug>` first line")
                continue
            slug = km.group(1)
            cited.add(slug)
            if slug not in examples:
                out.append(f"{rel}:{n}: `python-run` fence names {slug!r}, which has no example file")
                continue
            expected = region(examples[slug][1])
            if expected is not None and "\n".join(body[1:]).strip() != expected:
                out.append(f"{rel}:{n}: fence body differs from the region of example {slug!r}")

    for slug, (path, _) in examples.items():
        if slug not in cited:
            out.append(f"{path.relative_to(root).as_posix()}:1: example {slug!r} is cited by no page")

    ref_tests: dict[str, str] = {}
    for path in sorted((root / "tests/docs/reference").glob("*.py")):
        key = header_key(path.read_text().splitlines())
        if key and key.startswith("ref-"):
            ref_tests.setdefault(key, f"{path.relative_to(root).as_posix()}:1")
    for key, where in page_refs.items():
        if key not in ref_tests:
            out.append(f"{where}: reference key {key!r} has no test in tests/docs/reference")
    for key, where in ref_tests.items():
        if key not in page_refs:
            out.append(f"{where}: reference test {key!r} is cited by no page")
    return out


# --- the real repository ------------------------------------------------------


def test_published_pages_bind() -> None:
    assert violations(REPO) == []


# --- planted violations ---------------------------------------------------------

EXAMPLE = "# doc: hello\n\n# doc-begin\nprint('hi')\n# doc-end\nassert True\n"
GOOD_PAGE = (
    "# Page\n\n```python-run\n# doc: hello\nprint('hi')\n```\n\n"
    '<!-- output: hello -->\n```text title="Output"\nhi\n```\n'
)


def build(
    tmp_path: Path,
    pages: dict[str, str],
    examples: dict[str, str] | None = None,
    refs: dict[str, str] | None = None,
) -> list[str]:
    for rel, text in pages.items():
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
    for subdir, files in (("examples", examples or {}), ("reference", refs or {})):
        d = tmp_path / "tests/docs" / subdir
        d.mkdir(parents=True, exist_ok=True)
        for name, text in files.items():
            (d / name).write_text(text)
    return violations(tmp_path)


def test_clean_case(tmp_path: Path) -> None:
    assert build(tmp_path, {"docs/a.md": GOOD_PAGE}, {"hello.py": EXAMPLE}) == []


def test_fence_without_example(tmp_path: Path) -> None:
    found = build(tmp_path, {"docs/a.md": GOOD_PAGE}, {})
    assert any(v.startswith("docs/a.md:3:") and "no example file" in v for v in found)


def test_fence_body_differs_from_region(tmp_path: Path) -> None:
    page = GOOD_PAGE.replace("print('hi')", "print('bye')")
    found = build(tmp_path, {"docs/a.md": page}, {"hello.py": EXAMPLE})
    assert any(v.startswith("docs/a.md:3:") and "differs" in v for v in found)


def test_example_cited_by_no_page(tmp_path: Path) -> None:
    found = build(tmp_path, {"docs/a.md": "# Page\n"}, {"hello.py": EXAMPLE})
    assert any(v.startswith("tests/docs/examples/hello.py:") and "cited by no page" in v for v in found)


def test_marker_without_example(tmp_path: Path) -> None:
    page = '# Page\n\n<!-- output: ghost -->\n```text title="Output"\nx\n```\n'
    found = build(tmp_path, {"docs/a.md": page}, {})
    assert any(v.startswith("docs/a.md:3:") and "no example file" in v for v in found)


def test_marker_without_text_fence(tmp_path: Path) -> None:
    page = GOOD_PAGE.replace('```text title="Output"\nhi\n```\n', "Just prose.\n")
    found = build(tmp_path, {"docs/a.md": page}, {"hello.py": EXAMPLE})
    assert any(v.startswith("docs/a.md:8:") and "no `text` fence" in v for v in found)


def test_text_fence_after_run_without_marker(tmp_path: Path) -> None:
    page = GOOD_PAGE.replace("<!-- output: hello -->\n", "")
    found = build(tmp_path, {"docs/a.md": page}, {"hello.py": EXAMPLE})
    assert any(v.startswith("docs/a.md:8:") and "no output marker" in v for v in found)


def test_code_above_doc_begin(tmp_path: Path) -> None:
    example = "# doc: hello\nimport os\n# doc-begin\nprint('hi')\n# doc-end\n"
    found = build(tmp_path, {"docs/a.md": GOOD_PAGE}, {"hello.py": example})
    assert any(v.startswith("tests/docs/examples/hello.py:2:") and "above" in v for v in found)


def test_ref_key_without_test(tmp_path: Path) -> None:
    page = "# Page\n\n<!-- doc: ref-page -->\n"
    found = build(tmp_path, {"docs/a.md": page}, {})
    assert any(v.startswith("docs/a.md:3:") and "ref-page" in v for v in found)


def test_ref_test_without_page_key(tmp_path: Path) -> None:
    found = build(tmp_path, {"docs/a.md": "# Page\n"}, {}, {"test_x.py": "# doc: ref-page\n"})
    assert any(v.startswith("tests/docs/reference/test_x.py:") and "ref-page" in v for v in found)


def test_ref_key_bound_both_ways(tmp_path: Path) -> None:
    page = "# Page\n\n<!-- doc: ref-page -->\n"
    assert build(tmp_path, {"docs/a.md": page}, {}, {"test_x.py": "# doc: ref-page\n"}) == []


def test_readme_and_changelog_are_scanned(tmp_path: Path) -> None:
    found = build(tmp_path, {"README.md": GOOD_PAGE, "CHANGELOG.md": GOOD_PAGE}, {})
    assert any(v.startswith("README.md:") for v in found)
    assert any(v.startswith("CHANGELOG.md:") for v in found)
