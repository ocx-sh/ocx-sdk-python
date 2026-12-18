import contextlib
import io
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import version_records

GEN = "git+https://github.com/ocx-sh/ocx@" + "a" * 40


def make_root(tmp: str, **over: str) -> Path:
    root = Path(tmp)
    files = {
        "pyproject.toml": f'[tool.ocx-sdk]\nsdkgen = "{GEN}"\nminimum-ocx = "0.7.0"\ntested-ocx = "0.7.0"\n',
        "src/ocx_sdk/bootstrap.py": 'TESTED_OCX = "0.7.0"\n',
        "ocx.toml": (
            '[group.test.tools]\nocx = "ocx.sh/ocx/cli:0.7.0-canary_20261215"\n'
            'ocx-previous = "ocx.sh/ocx/cli:0.6.8_1"\n'
        ),
        "README.md": "# sdk\n\nTested with ocx 0.7.0.\n",
        "docs/reference/api.md": "Tested ocx: 0.7.0\n\nMinimum ocx: 0.7.0\n",
        "tests/conformance/PROVENANCE": f"commit: x\ngenerator: {GEN}\n",
        "tests/fixtures/contract/PROVENANCE": f"commit: x\ngenerator: {GEN}\n",
    }
    files.update(over)
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    return root


def run_main(root: Path):
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        code = version_records.main(root)
    return code, err.getvalue().splitlines()


class VersionRecords(unittest.TestCase):
    def test_records_agree_passes(self):
        with TemporaryDirectory() as tmp:
            self.assertEqual(run_main(make_root(tmp)), (0, []))

    def test_tested_version_mismatch_in_readme_fails(self):
        with TemporaryDirectory() as tmp:
            code, lines = run_main(make_root(tmp, **{"README.md": "Tested with ocx 0.8.9.\n"}))
            self.assertEqual(code, 1)
            self.assertEqual(len(lines), 1)
            self.assertTrue(lines[0].startswith("version_records: README.md"))

    def test_bootstrap_constant_mismatch_fails(self):
        with TemporaryDirectory() as tmp:
            code, lines = run_main(make_root(tmp, **{"src/ocx_sdk/bootstrap.py": 'TESTED_OCX: str = "0.7.1"\n'}))
            self.assertEqual(code, 1)
            self.assertIn("bootstrap.py", lines[0])

    def test_provenance_generator_must_equal_record(self):
        other = GEN.replace("a" * 40, "b" * 40)
        with TemporaryDirectory() as tmp:
            code, lines = run_main(make_root(tmp, **{"tests/fixtures/contract/PROVENANCE": f"generator: {other}\n"}))
            self.assertEqual(code, 1)
            self.assertEqual(len(lines), 1)
            self.assertIn("tests/fixtures/contract/PROVENANCE", lines[0])

    def test_minimum_and_api_tested_and_binding_mismatches_each_get_a_line(self):
        with TemporaryDirectory() as tmp:
            code, lines = run_main(
                make_root(
                    tmp,
                    **{
                        "docs/reference/api.md": "Tested ocx: 0.8.0\n\nMinimum ocx: 0.9.0\n",
                        "ocx.toml": '[group.test.tools]\nocx = "ocx.sh/ocx/cli:0.9.0_1"\n',
                    },
                )
            )
            self.assertEqual(code, 1)
            self.assertEqual(len(lines), 3)
            self.assertTrue(all(line.startswith("version_records: ") for line in lines))

    def test_a_missing_record_line_fails(self):
        with TemporaryDirectory() as tmp:
            code, lines = run_main(make_root(tmp, **{"README.md": "nothing here\n"}))
            self.assertEqual(code, 1)
            self.assertIn("README.md", lines[0])

    def test_an_unreadable_file_or_table_is_a_line_not_a_traceback(self):
        with TemporaryDirectory() as tmp:
            root = make_root(tmp)
            (root / "README.md").unlink()
            (root / "pyproject.toml").write_text("[tool.other]\n")
            code, lines = run_main(root)
            self.assertEqual(code, 1)
            self.assertTrue(all(line.startswith("version_records: ") for line in lines))
            self.assertTrue(any("README.md" in line and "unreadable" in line for line in lines))
            (root / "pyproject.toml").write_text("not = [toml")
            self.assertEqual(run_main(root)[0], 1)

    def test_a_longer_version_does_not_pass_as_a_prefix(self):
        with TemporaryDirectory() as tmp:
            code, lines = run_main(
                make_root(
                    tmp,
                    **{
                        "README.md": "Tested with ocx 0.7.0.1.\n",
                        "docs/reference/api.md": "Tested ocx: 0.7.01\n\nMinimum ocx: 0.7.0\n",
                    },
                )
            )
            self.assertEqual(code, 1)
            self.assertEqual(len(lines), 2)


if __name__ == "__main__":
    unittest.main()
