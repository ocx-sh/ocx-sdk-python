"""The scripts test run refuses a test file that collects no tests."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CONFTEST = Path(__file__).with_name("conftest.py")


def pytest_in(files: dict[str, str]) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copy(CONFTEST, tmp)
        for name, text in files.items():
            (Path(tmp) / name).write_text(text, encoding="utf-8")
        cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--rootdir", tmp, tmp]
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", check=False, cwd=tmp)


class CollectionGuard(unittest.TestCase):
    def test_a_test_file_without_tests_fails_the_run(self):
        done = pytest_in({"test_ok.py": "def test_a():\n    pass\n", "test_empty.py": "class Helper:\n    pass\n"})
        self.assertNotEqual(done.returncode, 0)
        self.assertIn("test_empty.py", done.stdout + done.stderr)

    def test_every_file_with_tests_passes(self):
        done = pytest_in({"test_ok.py": "def test_a():\n    pass\n"})
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
