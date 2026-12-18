"""Run every docs example and capture its stdout (C-004).

Each example runs in a fresh directory under a session temp root. Needs the
`ocx` binary named by OCX_SDK_TEST_BINARY, except the static and self tests.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from seed import seed

REPO = Path(__file__).resolve().parents[2]
EXAMPLES = REPO / "tests/docs/examples"
CAPTURES = REPO / "target/docs/captures"
TIMEOUT = 120


HEADER_RE = re.compile(r"^#\s*(doc|registry|runner):\s*(\S+)\s*$")


def header(path: Path) -> dict[str, str]:
    """`# key: value` lines among the first ten lines of an example."""
    found = (HEADER_RE.match(line) for line in path.read_text().splitlines()[:10])
    return {m.group(1): m.group(2) for m in found if m}


def citing_pages(repo: Path, slug: str) -> list[str]:
    """Pages whose text names the slug in a `# doc:` fence line or an output marker."""
    pattern = re.compile(rf"^\s*(#\s*doc:\s*{re.escape(slug)}|<!--\s*output:\s*{re.escape(slug)}\s*-->)\s*$", re.M)
    pages = [*sorted((repo / "docs").glob("**/*.md")), repo / "README.md", repo / "CHANGELOG.md"]
    return [str(p.relative_to(repo)) for p in pages if p.is_file() and pattern.search(p.read_text())]


def run_example(
    path: Path, *, env: dict[str, str], root: Path, captures: Path, repo: Path, timeout: float = TIMEOUT
) -> None:
    """Run one example in `<root>/<slug>`; write stdout to `<captures>/<slug>.txt` on exit 0."""
    slug = path.stem
    cwd = root / slug
    shutil.rmtree(cwd, ignore_errors=True)
    cwd.mkdir(parents=True)
    captures.mkdir(parents=True, exist_ok=True)
    (captures / f"{slug}.txt").unlink(missing_ok=True)
    (captures / f"{slug}.root").write_text(str(root))  # doc_capture normalizes this path to <tmp>
    argv = (
        [sys.executable, "-m", "pytest", "-q", str(path)]
        if header(path).get("runner") == "pytest"
        else [sys.executable, str(path)]
    )
    try:
        done = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout, check=False)
        code, stderr, stdout = done.returncode, done.stderr, done.stdout
    except subprocess.TimeoutExpired as exc:
        raw = exc.stderr or ""
        code, stderr, stdout = f"timeout after {timeout}s", raw.decode() if isinstance(raw, bytes) else raw, ""
    if code != 0:
        last = (stderr.strip().splitlines() or ["(empty)"])[-1]
        pages = ", ".join(citing_pages(repo, slug)) or "no page"
        raise AssertionError(f"example {slug} exited {code}; cited by: {pages}; last stderr line: {last}")
    (captures / f"{slug}.txt").write_text(stdout)


def example_files() -> list[Path]:
    return sorted(p for p in EXAMPLES.glob("*.py") if not p.name.startswith("_"))


def test_example_headers_match_file_names():
    """Static: every example's `# doc:` header names its own file stem."""
    for path in example_files():
        assert path.stem != "ocx-home", f"{path}: `ocx-home` is the reserved OCX_HOME directory name"
        assert header(path).get("doc") == path.stem, f"{path}: `# doc:` header must equal the file name"


@pytest.mark.parametrize(
    "path",
    [
        pytest.param(p, id=p.stem, marks=[pytest.mark.registry] if header(p).get("registry") == "true" else [])
        for p in example_files()
    ],
)
def test_example(path: Path, example_env: dict[str, str], example_root: Path):
    run_example(path, env=example_env, root=example_root, captures=CAPTURES, repo=REPO)


# Self-tests with fake examples: no binary, no registry.


def fake(tmp_path: Path, slug: str, body: str, *extra: str) -> Path:
    path = tmp_path / f"{slug}.py"
    path.write_text("\n".join([f"# doc: {slug}", *extra, "", body, ""]))
    return path


def test_failure_names_citing_pages_and_last_stderr_line(tmp_path: Path):
    repo = tmp_path / "repo"
    (repo / "docs").mkdir(parents=True)
    (repo / "docs/quickstart.md").write_text("```python-run\n# doc: boom\nx\n```\n")
    (repo / "README.md").write_text("<!-- output: boom -->\n")
    path = fake(tmp_path, "boom", "import sys\nprint('x', file=sys.stderr)\nraise SystemExit('final words')")
    with pytest.raises(AssertionError) as raised:
        run_example(path, env={}, root=tmp_path / "root", captures=tmp_path / "caps", repo=repo)
    message = str(raised.value)
    assert "docs/quickstart.md" in message and "README.md" in message
    assert "final words" in message


def test_stdout_is_captured_to_file(tmp_path: Path):
    path = fake(tmp_path, "hello", "print('hi')")
    run_example(path, env={}, root=tmp_path / "root", captures=tmp_path / "caps", repo=tmp_path)
    assert (tmp_path / "caps/hello.txt").read_text() == "hi\n"


def test_each_run_gets_a_fresh_directory(tmp_path: Path):
    path = fake(tmp_path, "cwd", "import os\nprint(os.getcwd())")
    run_example(path, env={}, root=tmp_path / "root", captures=tmp_path / "caps", repo=tmp_path)
    cwd = (tmp_path / "caps/cwd.txt").read_text().strip()
    assert Path(cwd).is_relative_to(tmp_path / "root")


def test_pytest_runner_runs_under_pytest(tmp_path: Path):
    path = fake(tmp_path, "tp", "def test_it():\n    assert True", "# runner: pytest")
    run_example(path, env={}, root=tmp_path / "root", captures=tmp_path / "caps", repo=tmp_path)
    assert "1 passed" in (tmp_path / "caps/tp.txt").read_text()


def test_timeout_fails_like_an_exit(tmp_path: Path):
    repo = tmp_path / "repo"
    (repo / "docs").mkdir(parents=True)
    (repo / "README.md").write_text("<!-- output: slow -->\n")
    path = fake(tmp_path, "slow", "import sys, time\nprint('warming', file=sys.stderr, flush=True)\ntime.sleep(30)")
    with pytest.raises(AssertionError) as raised:
        run_example(path, env={}, root=tmp_path / "root", captures=tmp_path / "caps", repo=repo, timeout=1)
    assert "timeout" in str(raised.value) and "README.md" in str(raised.value)


def test_stale_capture_is_removed_before_a_failing_run(tmp_path: Path):
    caps = tmp_path / "caps"
    caps.mkdir()
    (caps / "bad.txt").write_text("stale\n")
    path = fake(tmp_path, "bad", "raise SystemExit(3)")
    with pytest.raises(AssertionError):
        run_example(path, env={}, root=tmp_path / "root", captures=caps, repo=tmp_path)
    assert not (caps / "bad.txt").exists()


def test_existing_cwd_is_recreated_empty(tmp_path: Path):
    (tmp_path / "root/ls").mkdir(parents=True)
    (tmp_path / "root/ls/leftover").write_text("x")
    path = fake(tmp_path, "ls", "import os\nprint(os.listdir('.'))")
    run_example(path, env={}, root=tmp_path / "root", captures=tmp_path / "caps", repo=tmp_path)
    assert (tmp_path / "caps/ls.txt").read_text() == "[]\n"


def test_tmp_root_is_recorded_per_slug(tmp_path: Path):
    path = fake(tmp_path, "hello", "print('hi')")
    run_example(path, env={}, root=tmp_path / "root", captures=tmp_path / "caps", repo=tmp_path)
    assert (tmp_path / "caps/hello.root").read_text() == str(tmp_path / "root")


@pytest.mark.registry
def test_seed_is_idempotent(binding_binary: Path, example_env: dict[str, str]):
    registry = example_env["OCX_SDK_TEST_REGISTRY"]
    first = seed(registry, str(binding_binary), env=example_env)
    assert first == f"{registry}/docs/hello:1.0.0"
    assert seed(registry, str(binding_binary), env=example_env) == first
