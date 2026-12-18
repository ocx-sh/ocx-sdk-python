"""The task graph: which targets exist and how the entry points compose."""

import json
import re
import socket
import subprocess
import sys
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def task(*args: str) -> str:
    # `--color=false`: CI forces color, and an escape code before `task: [` hides every line from the parser.
    result = subprocess.run(["task", "--color=false", *args], cwd=ROOT, capture_output=True, text=True, check=False)
    if result.returncode:
        raise AssertionError(f"task {' '.join(args)} exited {result.returncode}\n{result.stderr}")
    return result.stdout + result.stderr


def target_names() -> set[str]:
    return {entry["name"] for entry in json.loads(task("--list-all", "--json"))["tasks"]}


def dry_run_order(target: str) -> list[str]:
    """Task names in the order `task --dry` runs them, without the target itself or repeats."""
    names: list[str] = []
    for name in re.findall(r"^task: \[([^\]]+)\]", task("--dry", target), re.MULTILINE):
        if name != target and (not names or names[-1] != name):
            names.append(name)
    return names


class TargetsExist(unittest.TestCase):
    def test_sdkgen_family_scripts_and_api_targets_exist(self) -> None:
        expected = {
            "sdkgen:generate",
            "sdkgen:check",
            "sdkgen:digest-check",
            "sdkgen:repin",
            "sdkgen:corpus-check",
            "sdkgen:additive-proof",
            "family:check",
            "api:check",
            "scripts:test",
            "scripts:records",
        }
        self.assertLessEqual(expected, target_names())

    def test_repin_takes_sha_or_image(self) -> None:
        self.assertIn("--sha", task("--dry", "sdkgen:repin", "SHA=" + "a" * 40))
        self.assertIn("--image", task("--dry", "sdkgen:repin", "IMAGE=ref:tag@sha256:" + "b" * 64))


class TestNamespace(unittest.TestCase):
    def test_test_targets_exist(self) -> None:
        expected = {
            "test:unit",
            "test:conformance",
            "test:bootstrap",
            "test:integration",
            "test:integration-free",
            "test:binary",
        }
        self.assertLessEqual(expected, target_names())

    def test_integration_task_pins_the_registry(self) -> None:
        text = (ROOT / "taskfiles" / "test.taskfile.yml").read_text(encoding="utf-8")
        self.assertIn("registry@sha256:a3d8aaa63ed8681a604f1dea0aa03f100d5895b6a58ace528858a7b332415373", text)
        self.assertIn("OCX_SDK_TEST_REGISTRY", text)
        self.assertIn("OCX_INSECURE_REGISTRIES", text)
        self.assertIn('-p "127.0.0.1:$port:5000"', text)
        self.assertIn('REGISTRY_PORT | default "5000"', text)
        self.assertRegex(text, r"trap '.*docker rm -f .*' EXIT")

    def test_integration_delegates_to_registry_run(self) -> None:
        out = task("--dry", "test:integration")
        self.assertIn("task: [test:registry-run]", out)
        self.assertIn("scripts/run_bindings.py", out)

    def test_port_probe_ignores_time_wait(self) -> None:
        # A previous run leaves the port's sockets in TIME_WAIT; only a listener means busy.
        text = (ROOT / "taskfiles" / "test.taskfile.yml").read_text(encoding="utf-8")
        heredocs = re.findall(r"<<'PY'\n(.*?)\n\s*PY\n", text, re.S)
        probe = textwrap.dedent(next(body for body in heredocs if "is busy" in body))
        with socket.socket() as listener:
            # As docker's port proxy does: Linux lets a later bind reuse a TIME_WAIT port only then.
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            port = listener.getsockname()[1]
            with socket.create_connection(("127.0.0.1", port)):
                served, _ = listener.accept()
                served.close()  # the side that closes first holds TIME_WAIT on the port
        done = subprocess.run([sys.executable, "-c", probe, str(port)], capture_output=True, text=True, check=False)
        self.assertEqual(0, done.returncode, done.stderr)

    def test_registry_digest_appears_once(self) -> None:
        text = (ROOT / "taskfiles" / "test.taskfile.yml").read_text(encoding="utf-8")
        self.assertEqual(1, text.count("sha256:a3d8aaa6"))
        self.assertNotIn("shortcut:", text)


class DocsNamespace(unittest.TestCase):
    TEXT = (ROOT / "taskfiles" / "docs.taskfile.yml").read_text(encoding="utf-8")

    def test_docs_targets_exist_and_old_names_resolve(self) -> None:
        expected = {
            "docs:serve",
            "docs:build",
            "docs:clean",
            "docs:examples",
            "docs:capture",
            "docs:capture-check",
            "docs:check",
        }
        self.assertLessEqual(expected, target_names())

    def test_no_check_scans_the_whole_tree(self) -> None:
        self.assertIsNone(re.search(r"--root \.(\s|$)", self.TEXT, re.MULTILINE))

    def test_every_check_line_passes_the_page_list(self) -> None:
        checks = (
            "doc_declaration",
            "prose.py",
            "page_type",
            "landing_check",
            "doc_examples",
            "links_raw",
            "markdownlint",
            "doc_capture",
        )
        lines = [
            line for line in self.TEXT.splitlines() if line.lstrip().startswith("- ") and any(c in line for c in checks)
        ]
        self.assertGreaterEqual(len(lines), 8)
        for line in lines:
            self.assertRegex(line, r"\{\{\.(DOC_|HAND_)?PAGES\}\}", line)

    def test_examples_run_under_the_registry_with_the_ocx_binding(self) -> None:
        out = task("--dry", "docs:examples")
        self.assertIn("task: [test:registry-run]", out)
        self.assertIn("tests/docs/test_examples.py", out)
        self.assertIn("test:binary BINDING=ocx", out)

    def test_capture_tasks_run_the_examples_first(self) -> None:
        for name, flag in (("docs:capture", "--write"), ("docs:capture-check", "--check")):
            out = task("--dry", name, "PAGES=README.md")
            self.assertLess(out.index("tests/docs/test_examples.py"), out.index(f"doc_capture.py {flag}"), name)

    def test_explicit_pages_replace_the_default_list(self) -> None:
        out = task("--dry", "docs:check", "PAGES=docs/index.md")
        self.assertIn("prose.py docs/index.md", out)
        self.assertNotIn("CHANGELOG.md", out)

    def test_ci_entry_points_run_the_docs_gates(self) -> None:
        self.assertIn("docs:capture-check", dry_run_order("ci:test"))
        self.assertEqual(["docs:check", "docs:build", "site:test", "site:lighthouse"], dry_run_order("ci:docs"))

    def test_ci_test_runs_capture_check(self) -> None:
        order = dry_run_order("ci:test")
        self.assertLess(order.index("test:registry-run"), order.index("docs:capture-check"))
        self.assertLess(order.index("docs:capture-check"), order.index("cov:report"))

    def test_ci_docs_order(self) -> None:
        self.assertEqual(["docs:check", "docs:build", "site:test", "site:lighthouse"], dry_run_order("ci:docs"))

    def test_unit_collects_docs_binding(self) -> None:
        self.assertIn("tests/docs --ignore=tests/docs/test_examples.py", task("--dry", "test:unit"))

    def test_ci_docs_needs_no_binding(self) -> None:
        out = task("--dry", "ci:docs")
        for name in ("test:binary", "test:registry-run", "docs:examples"):
            self.assertNotIn(f"task: [{name}]", out)


LINT = [
    "format:check",
    "lint",
    "types",
    "scripts:test",
    "scripts:records",
    "family:check",
    "api:check",
    "sdkgen:digest-check",
    "sdkgen:check",
    "sdkgen:corpus-check",
    "sdkgen:additive-proof",
]
TEST = [
    "cov:erase",
    "test:unit",
    "test:conformance",
    "test:bootstrap",
    "test:registry-run",  # test:integration only delegates, so the dry run names the callee
    "docs:capture-check",
    "cov:combine",
    "cov:report",
]
DEEP = ["cov:erase", *["test:unit", "test:conformance", "test:bootstrap"] * 3, "test:integration-free"]
# baseline:check and lock:check run silent or through grim:check, so the dry run names grim:check for them.
VERIFY = [
    *LINT,
    "ci:test",
    *TEST,
    "docs:check",
    "docs:build",
    "site:test",
    "site:lighthouse",
    "lock:check",
    "grim:check",
    "secrets",
]


class Composition(unittest.TestCase):
    def test_ci_composition(self) -> None:
        self.assertEqual(LINT, dry_run_order("ci:lint"))
        self.assertEqual(TEST, dry_run_order("ci:test"))
        self.assertEqual(DEEP, dry_run_order("ci:deep"))
        self.assertEqual(VERIFY, dry_run_order("verify"))

    def test_verify_runs_baseline_check_between_lock_and_secrets(self) -> None:
        text = (ROOT / "taskfile.yml").read_text(encoding="utf-8")
        block = text[text.index("  verify:") : text.index("  # ---- CI entry points")]
        calls = re.findall(r"- task: (\S+)", block)
        self.assertEqual(["ci:lint", "ci:test", "ci:docs", "lock:check", "baseline:check", "secrets"], calls)

    def test_types_runs_three_platforms(self) -> None:
        text = (ROOT / "taskfile.yml").read_text(encoding="utf-8")
        for platform in ("Linux", "Windows", "Darwin"):
            self.assertIn(f"pyright --pythonplatform {platform}", text)

    def test_coverage_is_combined_before_it_is_reported(self) -> None:
        for target, command in (
            ("cov:report", "coverage report"),
            ("cov:xml", "coverage xml"),
            ("cov:html", "coverage html"),
        ):
            out = task("--dry", target)
            self.assertLess(out.index("coverage combine"), out.index(command), target)

    def test_tools_are_checked_with_an_install_hint(self) -> None:
        text = (ROOT / "taskfiles" / "test.taskfile.yml").read_text(encoding="utf-8")
        self.assertIn("curl -sSL https://setup.ocx.sh | sh", text)
        self.assertIn("docker info", text)
        for name in ("binary", "unit", "conformance", "bootstrap", "integration", "integration-free"):
            block = re.search(rf"^  {name}:\n(.*?)(?=^  \S|\Z)", text, re.MULTILINE | re.DOTALL)
            assert block is not None, name
            self.assertIn("deps: [tools]", block.group(1), name)

    def test_no_task_activates_the_test_group(self) -> None:
        # The test group binds two ocx versions, so `ocx exec -g test` always exits 65; uv comes from {{.UV}}.
        for path in [ROOT / "taskfile.yml", *(ROOT / "taskfiles").glob("*.taskfile.yml")]:
            self.assertNotIn("ocx exec -g test --", path.read_text(encoding="utf-8"), path.name)


if __name__ == "__main__":
    unittest.main()
