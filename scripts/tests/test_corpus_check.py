import contextlib
import hashlib
import io
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import corpus_check

SHA = "52c768ef073765f2412e347970d2b91c989d3a55"
DIRS = {
    "tests/conformance": {"a/expect.json": b'{"x":1}\n', "a/instance.json": b"{}\n"},
    "tests/fixtures/contract": {"cli.json": b"[]\n"},
}


def write_provenance(directory: Path, files: dict[str, bytes], commit: str = SHA, source: str = "up/stream") -> None:
    record = f"git+https://github.com/ocx-sh/ocx@{commit}"
    lines = [f"commit: {commit}", f"generator: {record}", "repo: https://github.com/ocx-sh/ocx", f"source: {source}"]
    lines += [f"{hashlib.sha256(data).hexdigest()}  {name}" for name, data in sorted(files.items())]
    (directory / "PROVENANCE").write_text("\n".join(lines) + "\n")


def make_root(tmp: str, sha: str = SHA) -> Path:
    root = Path(tmp)
    (root / "pyproject.toml").write_text(f'[tool.ocx-sdk]\nsdkgen = "git+https://github.com/ocx-sh/ocx@{sha}"\n')
    for rel, files in DIRS.items():
        directory = root / rel
        for name, data in files.items():
            (directory / name).parent.mkdir(parents=True, exist_ok=True)
            (directory / name).write_bytes(data)
        write_provenance(directory, files, sha, "up/stream/{cli,other}.json" if "contract" in rel else "up/stream")
    return root


def golden_repo(tmp: str) -> tuple[Path, str]:
    repo = Path(tmp) / "checkout"
    (repo / "up/stream").mkdir(parents=True)
    (repo / "up/stream/cli.json").write_bytes(b"[]\n")
    for cmd in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
        subprocess.run(["git", "-C", str(repo), *cmd], check=True, capture_output=True)
    head = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], check=True, capture_output=True, text=True)
    return repo, head.stdout.strip()


def reference(tmp: str, conformance: dict[str, bytes] | None = None) -> str:
    ref = Path(tmp) / "reference"
    for name, data in (DIRS["tests/conformance"] if conformance is None else conformance).items():
        (ref / name).parent.mkdir(parents=True, exist_ok=True)
        (ref / name).write_bytes(data)
    return str(ref)


def run_main(root: Path, env: dict[str, str]):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = corpus_check.main(root=root, env=env)
    return code, out.getvalue(), err.getvalue()


class CorpusCheck(unittest.TestCase):
    def test_missing_record_is_named(self):
        with TemporaryDirectory() as tmp:
            root = make_root(tmp)
            (root / "pyproject.toml").write_text("[tool.ocx-sdk]\n")
            code, _, err = run_main(root, {})
            self.assertEqual(code, 1)
            self.assertIn("pyproject.toml has no [tool.ocx-sdk] sdkgen record", err)

    def test_provenance_lists_exactly_the_files_on_disk(self):
        with TemporaryDirectory() as tmp:
            root = make_root(tmp)
            (root / "tests/conformance/a/extra.json").write_text("{}")
            code, _, err = run_main(root, {"CI": "true"})
            self.assertEqual(code, 1)
            self.assertIn("a/extra.json: vendored, not listed in PROVENANCE", err)
            (root / "tests/conformance/a/extra.json").unlink()
            (root / "tests/fixtures/contract/cli.json").unlink()
            code, _, err = run_main(root, {"CI": "true"})
            self.assertIn("cli.json: listed in PROVENANCE, not vendored", err)

    def test_conformance_harness_files_are_not_vendored_but_case_files_are(self):
        with TemporaryDirectory() as tmp:
            root = make_root(tmp)
            conf = root / "tests/conformance"
            for name in ("conftest.py", "_corpus.py", "test_decode.py"):
                (conf / name).write_text("")
            (conf / "__pycache__").mkdir()
            (conf / "__pycache__/conftest.pyc").write_bytes(b"")
            code, _, err = run_main(root, {"CI": "true"})
            self.assertEqual(code, 0, err)
            (conf / "a/test_extra.py").write_text("")
            code, _, err = run_main(root, {"CI": "true"})
            self.assertEqual(code, 1)
            self.assertIn("a/test_extra.py: vendored, not listed in PROVENANCE", err)

    def test_a_changed_file_fails_its_digest(self):
        with TemporaryDirectory() as tmp:
            root = make_root(tmp)
            (root / "tests/fixtures/contract/cli.json").write_bytes(b"[1]\n")
            code, _, err = run_main(root, {"CI": "true"})
            self.assertEqual(code, 1)
            self.assertIn("cli.json: sha256 differs from PROVENANCE", err)

    def test_commit_must_be_forty_hex(self):
        with TemporaryDirectory() as tmp:
            root = make_root(tmp)
            write_provenance(root / "tests/conformance", DIRS["tests/conformance"], commit="main")
            code, _, err = run_main(root, {"CI": "true"})
            self.assertEqual(code, 1)
            self.assertIn("commit", err)

    def test_source_comparison_reports_a_byte_difference(self):
        with TemporaryDirectory() as tmp:
            changed = {**DIRS["tests/conformance"], "a/expect.json": b'{"x":2}\n', "new.json": b"1"}
            repo, head = golden_repo(tmp)
            root = make_root(tmp, head)
            code, _, err = run_main(root, {"SDKGEN_CORPUS": reference(tmp, changed), "SDKGEN_SOURCE": str(repo)})
            self.assertEqual(code, 1)
            self.assertIn("a/expect.json: differs from", err)
            self.assertIn("new.json: in", err)

    def test_sdkgen_corpus_env_is_the_reference_when_set(self):
        with TemporaryDirectory() as tmp:
            repo, head = golden_repo(tmp)
            root = make_root(tmp, head)
            env = {"SDKGEN_CORPUS": reference(tmp), "SDKGEN_SOURCE": str(repo)}
            code, out, err = run_main(root, env)
            self.assertEqual((code, err), (0, ""))
            self.assertEqual(out, "corpus-check: 3 vendored files match\n")

    def test_git_source_reads_the_recorded_commit_and_brace_sources(self):
        with TemporaryDirectory() as tmp:
            repo, head = golden_repo(tmp)
            self.assertEqual(corpus_check.reference_from_commit(repo, head, "up/stream"), {"cli.json": b"[]\n"})
            self.assertEqual(
                corpus_check.reference_from_commit(repo, head, "up/stream/{cli,other}.json"), {"cli.json": b"[]\n"}
            )
            root = make_root(tmp, head)
            (root / "tests/fixtures/contract/cli.json").write_bytes(b"[2]\n")
            write_provenance(
                root / "tests/fixtures/contract", {"cli.json": b"[2]\n"}, head, "up/stream/{cli,other}.json"
            )
            code, _, err = run_main(root, {"SDKGEN_CORPUS": reference(tmp), "SDKGEN_SOURCE": str(repo)})
            self.assertEqual(code, 1)
            self.assertIn("cli.json: differs from", err)

    def test_ci_git_record_skips_the_source_comparison_only(self):
        with TemporaryDirectory() as tmp:
            root = make_root(tmp)
            code, out, err = run_main(root, {"CI": "true"})
            self.assertEqual(code, 0, err)
            lines = out.splitlines()
            self.assertEqual(len(lines), 2)
            self.assertIn("SKIPPED", lines[0])
            self.assertEqual(lines[1], "corpus-check: 3 vendored files match their PROVENANCE digests")
            (root / "tests/conformance/a/expect.json").write_bytes(b"x")
            self.assertEqual(run_main(root, {"CI": "true"})[0], 1)

    def test_ci_skips_what_a_local_override_does_not_supply(self):
        with TemporaryDirectory() as tmp:
            root = make_root(tmp)
            code, out, err = run_main(root, {"CI": "true", "SDKGEN_CORPUS": reference(tmp)})
            self.assertEqual((code, err), (0, ""))
            self.assertEqual(sum("SKIPPED" in line for line in out.splitlines()), 1)
            self.assertIn("their PROVENANCE digests", out)
            (root / "tests/conformance/a/expect.json").write_bytes(b"x")
            write_provenance(root / "tests/conformance", {**DIRS["tests/conformance"], "a/expect.json": b"x"})
            self.assertEqual(run_main(root, {"CI": "true", "SDKGEN_CORPUS": reference(tmp)})[0], 1)

    def test_a_repo_that_is_not_an_https_url_never_reaches_git(self):
        files = {}
        for repo in ("--upload-pack=touch /tmp/x", "ext::sh -c id", "http://example.com/x", "file:///etc"):
            header = {"commit": SHA, "source": "up", "repo": repo}
            with self.assertRaisesRegex(corpus_check.CheckError, "https"):
                corpus_check.compare_git(header, files, {})

    def test_commit_need_not_equal_the_record(self):
        with TemporaryDirectory() as tmp:
            root = make_root(tmp)
            other = "b" * 40
            for rel, files in DIRS.items():
                write_provenance(root / rel, files, other)
            self.assertEqual(run_main(root, {"CI": "true"})[0], 0)

    def test_a_trailing_slash_source_is_read_like_the_plain_one(self):
        with TemporaryDirectory() as tmp:
            repo, head = golden_repo(tmp)
            self.assertEqual(corpus_check.reference_from_commit(repo, head, "up/stream/"), {"cli.json": b"[]\n"})

    def test_an_option_like_oci_ref_is_not_a_record(self):
        self.assertIsNone(corpus_check.OCI_RE.fullmatch("--help:1@sha256:" + "a" * 64))
        self.assertTrue(corpus_check.OCI_RE.fullmatch("ghcr.io/x/y:1@sha256:" + "a" * 64))


if __name__ == "__main__":
    unittest.main()
