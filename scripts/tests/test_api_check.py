import contextlib
import io
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import api_check as ac

BREAK = "src/ocx_sdk/a.py:3: f(b): Parameter was added as required"
GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false"]


def git(root: Path, *args: str) -> None:
    subprocess.run([*GIT, *args], cwd=root, check=True, capture_output=True)


class Repo(unittest.TestCase):
    def repo(self, version: str = "0.3.0") -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        git(root, "init", "-q")
        (root / "pyproject.toml").write_text(f'[project]\nname = "x"\nversion = "{version}"\n')
        return root

    def tag(self, root: Path, name: str, generated: bool) -> None:
        if generated:
            (root / "src/ocx_sdk/_generated").mkdir(parents=True, exist_ok=True)
            (root / "src/ocx_sdk/_generated/__init__.py").write_text(f"# {name}\n")
        else:
            shutil.rmtree(root / "src", ignore_errors=True)
            (root / "marker").write_text(name)
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", name)
        git(root, "tag", name)

    def advance(self, root: Path) -> None:
        """Move HEAD past every tag, as the commits after a release do."""
        git(root, "commit", "-q", "--allow-empty", "-m", "next")

    def run_main(self, root: Path, runner, advance: bool = True) -> tuple[int, str, str]:
        if advance:
            self.advance(root)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ac.main(root, runner)
        return code, out.getvalue(), err.getvalue()


class Baseline(Repo):
    def test_no_tag_with_generated_tree_prints_skipped(self):
        root = self.repo()
        self.tag(root, "v0.1.0", generated=False)
        calls = []
        code, out, _ = self.run_main(root, lambda cmd, cwd: calls.append(cmd) or (0, ""))
        self.assertEqual((code, calls), (0, []))
        self.assertEqual(out.strip().splitlines(), [out.strip()])
        self.assertTrue(out.startswith("api-check: SKIPPED"), out)

    def test_newest_qualifying_tag_is_the_baseline(self):
        root = self.repo()
        self.tag(root, "v0.2.0", generated=False)
        self.tag(root, "v0.3.0", generated=True)
        self.tag(root, "v0.10.0", generated=True)
        self.tag(root, "v0.11.0", generated=False)
        self.tag(root, "v0.12.0-rc.1", generated=True)
        self.assertEqual(ac.baseline(root), "v0.10.0")

    def test_a_tag_on_head_is_not_the_baseline(self):
        root = self.repo()
        self.tag(root, "v0.3.0", generated=True)
        self.advance(root)
        self.tag(root, "v0.4.0", generated=True)
        self.assertEqual(ac.baseline(root), "v0.3.0")

    def test_only_a_tag_on_head_means_no_baseline(self):
        root = self.repo()
        self.tag(root, "v0.3.0", generated=True)
        self.assertIsNone(ac.baseline(root))

    def test_release_run_compares_against_the_previous_tag_not_itself(self):
        root = self.repo("0.4.0")
        self.tag(root, "v0.3.2", generated=True)
        self.advance(root)
        self.tag(root, "v0.4.0", generated=True)
        calls = []
        code, out, _ = self.run_main(root, lambda cmd, cwd: calls.append(cmd) or (0, ""), advance=False)
        self.assertEqual(code, 0)
        self.assertEqual(calls[0][-1], "v0.3.2")
        self.assertIn("v0.3.2", out)

    def test_break_passes_when_minor_increased(self):
        root = self.repo("0.4.0")
        self.tag(root, "v0.3.2", generated=True)
        code, out, _ = self.run_main(root, lambda cmd, cwd: (1, BREAK))
        self.assertEqual(code, 0)
        self.assertIn("v0.3.2", out)

    def test_break_fails_within_the_same_minor(self):
        root = self.repo("0.3.3")
        self.tag(root, "v0.3.2", generated=True)
        code, _, err = self.run_main(root, lambda cmd, cwd: (1, BREAK))
        self.assertEqual(code, 1)
        self.assertIn("Parameter was added as required", err)

    def test_a_crash_is_not_a_break_even_with_a_minor_bump(self):
        root = self.repo("0.4.0")
        self.tag(root, "v0.3.2", generated=True)
        for output in ("Traceback (most recent call last):\n  File x:1: boom: bad", "error: could not load"):
            code, _, err = self.run_main(root, lambda cmd, cwd, output=output: (1, output))
            self.assertEqual(code, 1)
            self.assertIn("did not report", err)

    def test_clean_run_passes_and_names_the_command(self):
        root = self.repo("0.3.3")
        self.tag(root, "v0.3.2", generated=True)
        calls = []
        code, _, _ = self.run_main(root, lambda cmd, cwd: calls.append(cmd) or (0, ""))
        self.assertEqual(code, 0)
        self.assertEqual(calls, [[sys.executable, "-m", "griffe", "check", "ocx_sdk", "-s", "src", "-a", "v0.3.2"]])

    def test_griffe_missing_names_the_install_command(self):
        root = self.repo("0.3.3")
        self.tag(root, "v0.3.2", generated=True)
        for runner in (
            lambda cmd, cwd: (1, "/venv/bin/python: No module named griffe"),
            lambda cmd, cwd: (_ for _ in ()).throw(FileNotFoundError("python")),
        ):
            code, _, err = self.run_main(root, runner)
            self.assertEqual(code, 1)
            self.assertIn("ocx exec -- uv sync", err)


if __name__ == "__main__":
    unittest.main()
