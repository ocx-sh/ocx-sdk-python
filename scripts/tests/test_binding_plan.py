import contextlib
import io
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import binding_plan


def make_root(tmp: str, tools: str) -> Path:
    root = Path(tmp)
    (root / "pyproject.toml").write_text('[tool.ocx-sdk]\ntested-ocx = "0.7.0"\n')
    (root / "ocx.toml").write_text(f'[group.test.tools]\nuv = "ocx.sh/astral-sh/uv:0.13.0"\n{tools}')
    return root


def run_main(root: Path):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = binding_plan.main(root)
    return code, out.getvalue().splitlines(), err.getvalue()


class BindingPlan(unittest.TestCase):
    def test_binding_with_tested_core_is_accept(self):
        with TemporaryDirectory() as tmp:
            root = make_root(tmp, 'ocx = "ocx.sh/ocx/cli:0.7.0-canary_20261215193821"\n')
            self.assertEqual(run_main(root), (0, ["ocx accept"], ""))

    def test_older_binding_is_refuse(self):
        with TemporaryDirectory() as tmp:
            root = make_root(
                tmp, 'ocx = "ocx.sh/ocx/cli:0.7.0_1"\nocx-previous = "ocx.sh/ocx/cli:0.6.8_20261115222333"\n'
            )
            self.assertEqual(run_main(root)[1], ["ocx accept", "ocx-previous refuse"])

    def test_no_binding_exits_one(self):
        with TemporaryDirectory() as tmp:
            code, out, err = run_main(make_root(tmp, ""))
            self.assertEqual((code, out), (1, []))
            self.assertIn("ocx.sh/ocx/cli", err)

    def test_a_tag_without_core_version_is_an_error(self):
        with self.assertRaises(ValueError):
            binding_plan.core_version("ocx.sh/ocx/cli:latest")

    def test_a_tag_without_core_version_is_a_line_and_exit_one(self):
        with TemporaryDirectory() as tmp:
            code, out, err = run_main(make_root(tmp, 'ocx = "ocx.sh/ocx/cli:latest"\n'))
            self.assertEqual((code, out), (1, []))
            self.assertTrue(err.startswith("binding_plan: "))


if __name__ == "__main__":
    unittest.main()
