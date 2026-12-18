import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import additive_contract as ac

CLI = {
    "root": {
        "commands": [
            {"path": ["clean"], "args": [{"id": "force", "long": "force", "required": False, "position": None}]},
            {
                "path": ["remove"],
                "args": [
                    {
                        "id": "identifiers",
                        "required": True,
                        "position": 1,
                        "repeatable": True,
                        "value_name": "IDENTIFIERS",
                        "num_args": {"min": 1, "max": None},
                    }
                ],
            },
        ]
    }
}
BREAK = "src/ocx_sdk/_generated/commands.py:9: clean(target): Parameter was added as required"
REPORTS = {"$defs": {"Clean": {"properties": {"items": {"type": "array"}}, "required": ["items"]}}}


def write_base(directory: Path) -> Path:
    directory.mkdir(parents=True)
    (directory / "cli.json").write_text(json.dumps(CLI))
    (directory / "reports.json").write_text(json.dumps(REPORTS))
    (directory / "errors.json").write_text('{"errors": []}')
    return directory


def load(directory: Path, name: str) -> dict:
    return json.loads((directory / name).read_text())


class Build(unittest.TestCase):
    def build(self, builder) -> tuple[Path, Path]:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = write_base(Path(tmp.name) / "base")
        dest = Path(tmp.name) / "contract"
        builder(base, dest)
        return base, dest

    def test_additive_contract_adds_an_optional_flag_and_field(self):
        base, dest = self.build(ac.additive)
        added = [a for a in ac._args(load(dest, "cli.json"), "clean") if a["id"] != "force"]
        self.assertEqual([(a["id"], a["required"]) for a in added], [("quiet", False)])
        clean = load(dest, "reports.json")["$defs"]["Clean"]
        self.assertEqual(sorted(clean["properties"]), ["items", "note"])
        self.assertEqual(clean["required"], ["items"])
        self.assertEqual(load(dest, "errors.json"), load(base, "errors.json"))

    def test_negative_contract_adds_a_required_positional(self):
        base, dest = self.build(ac.negative)
        added = [a for a in ac._args(load(dest, "cli.json"), "clean") if a["id"] != "force"]
        self.assertEqual([(a["id"], a["required"], a["position"]) for a in added], [("target", True, 1)])
        self.assertEqual(load(dest, "reports.json"), load(base, "reports.json"))

    def test_builders_leave_the_base_untouched(self):
        base, _ = self.build(ac.additive)
        before = (base / "cli.json").read_bytes()
        ac.negative(base, base.parent / "other")
        self.assertEqual((base / "cli.json").read_bytes(), before)


class Main(unittest.TestCase):
    def main_with(self, additive_result, negative_result, env=None):
        results = iter([additive_result, negative_result])
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ac.main(env or {}, lambda build: next(results), "git+https://github.com/ocx-sh/ocx@" + "a" * 40)
        return code, out.getvalue(), err.getvalue()

    def test_additive_case_must_be_green(self):
        self.assertEqual(self.main_with((0, ""), (1, BREAK))[0], 0)
        code, _, err = self.main_with((1, BREAK), (1, BREAK))
        self.assertEqual(code, 1)
        self.assertIn("additive case", err)

    def test_negative_case_must_be_red(self):
        code, _, err = self.main_with((0, ""), (0, ""))
        self.assertEqual(code, 1)
        self.assertIn("negative control", err)
        for output in (
            "  ",
            "Traceback (most recent call last):\nboom",
            "src/x.py:1: other(flag): Parameter was added as required",
        ):
            code, _, err = self.main_with((0, ""), (1, output))
            self.assertEqual(code, 1, output)
            self.assertIn("negative control", err)

    def test_ci_git_record_prints_skipped(self):
        def fail(build):
            raise AssertionError("must not run")

        out = io.StringIO()
        record = "git+https://github.com/ocx-sh/ocx@" + "a" * 40
        with contextlib.redirect_stdout(out):
            self.assertEqual(ac.main({"CI": "true"}, fail, record), 0)
        self.assertTrue(out.getvalue().startswith("additive-proof: SKIPPED"), out.getvalue())
        self.assertIn(record, out.getvalue())
        self.assertEqual(len(out.getvalue().splitlines()), 1)

    def test_ci_flag_is_read_case_insensitively_and_only_when_true(self):
        record = "git+https://github.com/ocx-sh/ocx@" + "a" * 40
        for value, skipped in (("TRUE", True), ("True", True), ("false", False), ("1", False)):
            out = io.StringIO()
            runs: list[int] = []
            with contextlib.redirect_stdout(out):
                ac.main({"CI": value}, lambda build, runs=runs: runs.append(1) or (0, ""), record)
            self.assertEqual(out.getvalue().startswith("additive-proof: SKIPPED"), skipped, value)

    def test_a_failing_git_command_becomes_a_proof_error(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ac.ProofError) as caught:
            ac.git(["definitely-not-a-git-command"], Path(tmp))
        self.assertIn("definitely-not-a-git-command", str(caught.exception))

    def test_the_generator_binary_carries_the_platform_suffix(self):
        self.assertEqual(ac.generator_binary(Path("/r"), "win32"), Path("/r/bin/ocx-sdkgen.exe"))
        self.assertEqual(ac.generator_binary(Path("/r"), "linux"), Path("/r/bin/ocx-sdkgen"))

    def test_ci_with_a_local_checkout_still_runs(self):
        code, _, _ = self.main_with((0, ""), (1, BREAK), {"CI": "true", "SDKGEN_SOURCE": "/x"})
        self.assertEqual(code, 0)


class Generator(unittest.TestCase):
    def test_commands_name_the_python_backend_and_the_contract(self):
        calls = []
        contract, out = Path("/c"), Path("/o")
        ac.generate(
            "git+https://h/r@" + "b" * 40,
            out,
            contract,
            {"SDKGEN_SOURCE": "/src"},
            lambda cmd, cwd=None: calls.append((cmd, cwd)),
        )
        self.assertEqual(calls[0][1], Path("/src"))
        self.assertEqual(calls[0][0][-6:], ["--lang", "python", "--out", "/o", "--contract", "/c"])
        calls.clear()
        ac.generate(
            "ocx.sh/x/sdkgen:1@sha256:" + "c" * 64, out, contract, {}, lambda cmd, cwd=None: calls.append((cmd, cwd))
        )
        self.assertEqual(calls[0][0][:4], ["ocx", "package", "exec", "ocx.sh/x/sdkgen:1@sha256:" + "c" * 64])
        self.assertEqual(calls[0][0][-6:], ["--lang", "python", "--out", "/o", "--contract", "/c"])
        with self.assertRaises(ac.ProofError):
            ac.generate("nonsense", out, contract, {}, lambda *a, **k: None)


if __name__ == "__main__":
    unittest.main()
