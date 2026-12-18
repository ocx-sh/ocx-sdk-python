import contextlib
import io
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run_bindings


def make_root(tmp: str) -> Path:
    root = Path(tmp)
    (root / "pyproject.toml").write_text('[tool.ocx-sdk]\ntested-ocx = "0.7.0"\n')
    (root / "ocx.toml").write_text(
        '[group.test.tools]\nocx = "ocx.sh/ocx/cli:0.7.0_1"\nocx-previous = "ocx.sh/ocx/cli:0.6.8_1"\n'
    )
    return root


class Runner:
    def __init__(self, pytest_codes: dict[str, int] | None = None):
        self.pytest_codes = pytest_codes or {}
        self.noise = ""
        self.pytest: list[tuple[list[str], dict[str, str]]] = []

    def __call__(self, cmd, env=None, cwd=None, capture=False):
        if cmd[0] == "task":
            binding = cmd[2].removeprefix("BINDING=")
            return subprocess.CompletedProcess(cmd, 0, f"{self.noise}/bin/{binding}/ocx\n\n", "")
        assert env is not None
        self.pytest.append((cmd, env))
        binary = env["OCX_SDK_TEST_BINARY"]
        return subprocess.CompletedProcess(cmd, self.pytest_codes.get(binary.split("/")[2], 0), "", "")


def run_main(root: Path, argv: list[str], runner: run_bindings.Runner, path: str = "/usr/bin"):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
        code = run_bindings.main(argv, root=root, env={"PATH": path}, runner=runner)
    return code, err.getvalue()


class RunBindings(unittest.TestCase):
    def test_each_binding_runs_pytest_with_the_three_variables(self):
        with TemporaryDirectory() as tmp:
            runner = Runner()
            self.assertEqual(run_main(make_root(tmp), [], runner)[0], 0)
            self.assertEqual(len(runner.pytest), 2)
            cmd, env = runner.pytest[0]
            self.assertEqual(cmd[:4], ["uv", "run", "pytest", "tests/integration"])
            self.assertIn("target/reports/junit/integration-ocx.xml", cmd)
            self.assertEqual(
                (env["OCX_SDK_TEST_BINARY"], env["OCX_SDK_TEST_EXPECT"], env["OCX_SDK_TEST_CORE"]),
                ("/bin/ocx/ocx", "accept", "0.7.0"),
            )
            self.assertEqual(runner.pytest[1][1]["OCX_SDK_TEST_EXPECT"], "refuse")

    def test_accept_prepends_path_and_sets_the_pin(self):
        with TemporaryDirectory() as tmp:
            runner = Runner()
            run_main(make_root(tmp), [], runner)
            accept, refuse = runner.pytest[0][1], runner.pytest[1][1]
            self.assertEqual(accept["PATH"], os.pathsep.join(["/bin/ocx", "/usr/bin"]))
            self.assertEqual(accept["OCX_BINARY_PIN"], "/bin/ocx/ocx")
            self.assertNotIn("OCX_BINARY_PIN", refuse)
            self.assertEqual(refuse["PATH"], "/usr/bin")

    def test_registry_free_deselects_registry_tests(self):
        with TemporaryDirectory() as tmp:
            free, full = Runner(), Runner()
            run_main(make_root(tmp), ["--registry-free"], free)
            run_main(make_root(tmp), [], full)
            for cmd, _ in free.pytest:
                self.assertEqual(cmd[cmd.index("-m") + 1], "not registry")
            self.assertTrue(all("-m" not in cmd for cmd, _ in full.pytest))

    def test_any_failed_binding_exits_one_and_the_rest_still_run(self):
        with TemporaryDirectory() as tmp:
            runner = Runner({"ocx": 1})
            self.assertEqual(run_main(make_root(tmp), [], runner)[0], 1)
            self.assertEqual(len(runner.pytest), 2)

    def test_no_tests_selected_is_a_failure(self):
        with TemporaryDirectory() as tmp:
            code, _ = run_main(make_root(tmp), [], Runner({"ocx-previous": 5}))
            self.assertEqual(code, 1)

    def test_a_binary_that_cannot_be_resolved_fails(self):
        def broken(cmd, env=None, cwd=None, capture=False):
            return subprocess.CompletedProcess(cmd, 1, "", "no such group")

        with TemporaryDirectory() as tmp:
            code, err = run_main(make_root(tmp), [], broken)
            self.assertEqual(code, 1)
            self.assertIn("test:binary", err)

    def test_no_binding_exits_one(self):
        with TemporaryDirectory() as tmp:
            root = make_root(tmp)
            (root / "ocx.toml").write_text("[group.test.tools]\n")
            self.assertEqual(run_main(root, [], Runner())[0], 1)

    def test_the_binary_is_the_last_non_empty_stdout_line(self):
        class Noisy(Runner):
            def __call__(self, cmd, env=None, cwd=None, capture=False):
                done = super().__call__(cmd, env, cwd, capture)
                if cmd[0] == "task":
                    done.stdout = "task: [test:binary] resolving\n" + done.stdout
                return done

        with TemporaryDirectory() as tmp:
            runner = Noisy()
            self.assertEqual(run_main(make_root(tmp), [], runner)[0], 0)
            self.assertEqual(runner.pytest[0][1]["OCX_SDK_TEST_BINARY"], "/bin/ocx/ocx")

    def test_an_empty_path_adds_no_empty_entry(self):
        with TemporaryDirectory() as tmp:
            runner = Runner()
            run_main(make_root(tmp), [], runner, path="")
            self.assertEqual(runner.pytest[0][1]["PATH"], "/bin/ocx")


if __name__ == "__main__":
    unittest.main()
