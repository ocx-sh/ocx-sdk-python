import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import family_check as fc

PYPROJECT = '[project]\nname = "ocx-sdk"\ndependencies = []\n'
FACADE = (
    '"""Facade."""\n'
    "from ocx_sdk._generated import types as _types\n"
    "from ocx_sdk._generated.types import *  # noqa: F403\n"
    "__all__: list[str] = []\n"
    "__all__ += _types.__all__\n"
)


class Tree(unittest.TestCase):
    def tree(self, files: dict[str, str], pyproject: str = PYPROJECT) -> list[str]:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "pyproject.toml").write_text(pyproject)
        for rel, text in files.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        return fc.scan(root)

    def assertFinding(self, findings: list[str], where: str, why: str) -> None:
        self.assertTrue(any(f.startswith(where) and why in f for f in findings), findings)


class Rules(Tree):
    def test_clean_tree_passes(self):
        files = {
            "src/ocx_sdk/__init__.py": "import os\nfrom ocx_sdk import types\n",
            "src/ocx_sdk/types.py": FACADE,
            "src/ocx_sdk/env.py": FACADE.replace("types", "env"),
            "src/ocx_sdk/contract.py": FACADE.replace("types", "contract"),
            "src/ocx_sdk/envmodel.py": (
                "class ComposeError(Exception):\n    pass\n\n"
                "def compose(a, b):\n    return {}\n\ndef _helper():\n    pass\n"
            ),
            "src/ocx_sdk/session.py": (
                "class Session:\n    def var(self, n, v):\n        pass\n\ndef registry_slug(s):\n    return s\n"
            ),
            "src/ocx_sdk/retry.py": "def run(f):\n    return f()\n",
            "src/ocx_sdk/bootstrap.py": (
                '"""Never runs `ocx self setup` and never edits ~/.bashrc."""\n'
                "import os\n\nTESTED_OCX = '0.7.0'\n\nclass Found:\n    pass\n\nclass Source:\n    pass\n\n"
                "def discover(env):\n    child = dict(env)\n    child['PATH'] = 'x'\n    return env['PATH'], child\n\n"
                "def ensure(options):\n    return os.environ.get('PATH')\n"
            ),
            "src/ocx_sdk/_generated/spawn.py": "import subprocess\nsubprocess.run([])\n",
        }
        self.assertEqual(self.tree(files), [])

    def test_subprocess_import_is_flagged(self):
        findings = self.tree({"src/ocx_sdk/a.py": "import subprocess\n"})
        self.assertFinding(findings, "src/ocx_sdk/a.py:1:", "subprocess")
        findings = self.tree({"src/ocx_sdk/a.py": "from subprocess import run\n"})
        self.assertFinding(findings, "src/ocx_sdk/a.py:1:", "subprocess")

    def test_os_process_calls_are_flagged(self):
        for call in ("os.system('x')", "os.popen('x')", "os.execv('x', [])", "os.spawnl(0, 'x')"):
            findings = self.tree({"src/ocx_sdk/a.py": f"import os\n{call}\n"})
            self.assertFinding(findings, "src/ocx_sdk/a.py:2:", "process")
        findings = self.tree({"src/ocx_sdk/a.py": "from os import system\n"})
        self.assertFinding(findings, "src/ocx_sdk/a.py:1:", "process")

    def test_aliased_process_access_is_flagged(self):
        cases = [
            "import os as o\no.system('x')\n",
            "import subprocess as sp\n",
            "from subprocess import run as r\n",
            "from os import system as s\n",
            "from os import *\n",
            "from subprocess import *\n",
            "import importlib\nimportlib.import_module('subprocess')\n",
            "__import__('subprocess')\n",
        ]
        for source in cases:
            with self.subTest(source=source):
                self.assertTrue(self.tree({"src/ocx_sdk/a.py": source}), source)

    def test_getattr_message_is_flagged(self):
        findings = self.tree({"src/ocx_sdk/a.py": "def f(e):\n    return getattr(e, 'message')\n"})
        self.assertFinding(findings, "src/ocx_sdk/a.py:2:", ".message")

    def test_dynamic_dependencies_and_missing_pyproject_are_findings(self):
        findings = self.tree({}, '[project]\ndynamic = ["dependencies"]\n')
        self.assertFinding(findings, "pyproject.toml:", "dynamic")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.assertFinding(fc.scan(Path(tmp.name)), "pyproject.toml:1:", "missing")

    def test_message_read_is_flagged(self):
        findings = self.tree({"src/ocx_sdk/a.py": "def f(e):\n    return e.message\n"})
        self.assertFinding(findings, "src/ocx_sdk/a.py:2:", ".message")

    def test_message_write_is_not_a_read(self):
        self.assertEqual(self.tree({"src/ocx_sdk/a.py": "def f(e):\n    e.message = 1\n"}), [])

    def test_third_party_import_is_flagged(self):
        findings = self.tree({"src/ocx_sdk/a.py": "import os\nimport requests\nfrom attrs import define\n"})
        self.assertFinding(findings, "src/ocx_sdk/a.py:2:", "requests")
        self.assertFinding(findings, "src/ocx_sdk/a.py:3:", "attrs")
        self.assertEqual(len(findings), 2)

    def test_relative_and_package_imports_pass(self):
        self.assertEqual(self.tree({"src/ocx_sdk/a.py": "from . import b\nfrom ocx_sdk.b import c\n"}), [])

    def test_dependencies_are_flagged(self):
        findings = self.tree({}, '[project]\ndependencies = ["x"]\n')
        self.assertFinding(findings, "pyproject.toml:", "dependencies")

    def test_optional_dependencies_are_flagged(self):
        findings = self.tree({}, '[project]\ndependencies = []\n[project.optional-dependencies]\ndev = ["x"]\n')
        self.assertFinding(findings, "pyproject.toml:3:", "optional-dependencies")

    def test_machine_writes_in_bootstrap_are_flagged(self):
        cases = {
            "x = ['ocx', 'self setup']\n": "self setup",
            "x = ['ocx', 'self', 'setup']\n": "self setup",
            "import os\nos.environ['PATH'] = 'x'\n": "PATH",
            "import os\nos.putenv('PATH', 'x')\n": "PATH",
            "import os\nos.environ.update(PATH='x')\n": "PATH",
            "import os\nos.environ.update({'PATH': 'x'})\n": "PATH",
            "import os\nos.environ.update([('PATH', 'x')])\n": "PATH",
            "import os\nos.environ |= {'PATH': 'x'}\n": "PATH",
            "import os as o\no.environ['PATH'] = 'x'\n": "PATH",
            "from os import environ as e\ne['PATH'] = 'x'\n": "PATH",
            "import os\nos.environ.setdefault('PATH', 'x')\n": "PATH",
            "x = 'setx PATH y'\n": "setx",
            "x = 'ocx self setup --yes'\n": "self setup",
            "p = '~/.bashrc'\n": "profile",
            "p = 'config.fish'\n": "profile",
        }
        for source, why in cases.items():
            for rel in ("src/ocx_sdk/bootstrap.py", "src/ocx_sdk/_provision/run.py"):
                with self.subTest(source=source, rel=rel):
                    self.assertFinding(self.tree({rel: source}), rel, why)

    def test_docstrings_and_prose_do_not_trip_the_machine_write_rule(self):
        source = (
            '"""Never runs ocx self setup, never writes ~/.bashrc."""\n'
            "def f():\n    'Does not touch config.fish.'\n"
            "MESSAGE = 'pass the pin; ocx self setup is the user job'\n"
        )
        self.assertEqual(self.tree({"src/ocx_sdk/bootstrap.py": source}), [])

    def test_child_env_dict_write_is_not_a_machine_write(self):
        source = "def f(env):\n    child = dict(env)\n    child['PATH'] = 'x'\n    child.update(PATH='y')\n"
        source += "    return child\n"
        self.assertEqual(self.tree({"src/ocx_sdk/bootstrap.py": source}), [])

    def test_a_path_value_is_not_a_path_key(self):
        source = (
            "import os\n"
            "os.environ.update({'X': 'path'})\n"
            "os.environ.update([('X', 'PATH')])\n"
            "os.environ.update(X='PATH')\n"
            "os.environ.setdefault('X', 'PATH')\n"
        )
        self.assertEqual(self.tree({"src/ocx_sdk/bootstrap.py": source}), [])

    def test_machine_writes_elsewhere_are_not_flagged(self):
        self.assertEqual(self.tree({"src/ocx_sdk/session.py": "p = '~/.bashrc'\n"}), [])

    def test_facade_holding_more_than_its_reexport_is_flagged(self):
        findings = self.tree({"src/ocx_sdk/types.py": FACADE + "def helper():\n    pass\n"})
        self.assertFinding(findings, "src/ocx_sdk/types.py:6:", "facade")
        findings = self.tree({"src/ocx_sdk/env.py": "from ocx_sdk._generated.types import *\n"})
        self.assertFinding(findings, "src/ocx_sdk/env.py:1:", "facade")

    def test_empty_or_partial_facade_is_flagged(self):
        self.assertFinding(
            self.tree({"src/ocx_sdk/types.py": '"""Only a docstring."""\n'}), "src/ocx_sdk/types.py:1:", "facade"
        )
        partial = "from ocx_sdk._generated.types import *\n__all__ = []\n"
        self.assertFinding(self.tree({"src/ocx_sdk/types.py": partial}), "src/ocx_sdk/types.py:1:", "facade")
        wrong = FACADE.replace("_types.__all__", "['x']")
        self.assertFinding(self.tree({"src/ocx_sdk/types.py": wrong}), "src/ocx_sdk/types.py:", "facade")

    def test_carve_out_function_beyond_the_two_is_flagged(self):
        findings = self.tree({"src/ocx_sdk/envmodel.py": "def compose():\n    pass\n\ndef merge():\n    pass\n"})
        self.assertFinding(findings, "src/ocx_sdk/envmodel.py:4:", "merge")
        findings = self.tree(
            {"src/ocx_sdk/session.py": "def registry_slug(s):\n    pass\n\ndef digest(s):\n    pass\n"}
        )
        self.assertFinding(findings, "src/ocx_sdk/session.py:4:", "digest")

    def test_carve_out_class_beyond_the_listed_is_flagged(self):
        findings = self.tree(
            {"src/ocx_sdk/envmodel.py": "class ComposeError(ValueError):\n    pass\n\nclass Merger:\n    pass\n"}
        )
        self.assertFinding(findings, "src/ocx_sdk/envmodel.py:4:", "class Merger")
        self.assertEqual(len(findings), 1, findings)
        findings = self.tree({"src/ocx_sdk/session.py": "class Session:\n    pass\n\nclass Other:\n    pass\n"})
        self.assertFinding(findings, "src/ocx_sdk/session.py:4:", "class Other")

    def test_import_os_path_still_binds_os(self):
        findings = self.tree({"src/ocx_sdk/a.py": "import os.path\nos.system('x')\n"})
        self.assertFinding(findings, "src/ocx_sdk/a.py:2:", "process")

    def test_import_os_path_as_alias_does_not_bind_os(self):
        self.assertEqual(self.tree({"src/ocx_sdk/a.py": "import os.path as p\np.join('a', 'b')\n"}), [])

    def test_generated_tree_is_exempt_from_process_and_message_rules(self):
        source = "import subprocess\nimport os\nos.system('x')\n\ndef f(e):\n    return e.message\n"
        self.assertEqual(self.tree({"src/ocx_sdk/_generated/spawn.py": source}), [])

    def test_generated_tree_still_obeys_the_import_rule(self):
        findings = self.tree({"src/ocx_sdk/_generated/spawn.py": "import requests\n"})
        self.assertFinding(findings, "src/ocx_sdk/_generated/spawn.py:1:", "requests")


class Cli(Tree):
    def test_main_prints_findings_and_exits_1(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "pyproject.toml").write_text(PYPROJECT)
        (root / "src" / "ocx_sdk").mkdir(parents=True)
        (root / "src" / "ocx_sdk" / "a.py").write_text("import subprocess\n")
        self.assertEqual(fc.main(root), 1)
        (root / "src" / "ocx_sdk" / "a.py").write_text("import os\n")
        self.assertEqual(fc.main(root), 0)


if __name__ == "__main__":
    unittest.main()
