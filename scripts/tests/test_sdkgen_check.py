import contextlib
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sdkgen_check

SHA = "52c768ef073765f2412e347970d2b91c989d3a55"
GIT = f"git+https://github.com/ocx-sh/ocx@{SHA}"
DIGEST = "sha256:" + "a" * 64
PLATFORM = "sha256:" + "1" * 64
OCI = f"ghcr.io/ocx-sh/ocx/sdkgen:0.7.0@{DIGEST}"
LOCK = f"""\
[metadata]
lock_version = 4

[[tool]]
name = "ocx-sdkgen"
declared = "ghcr.io/ocx-sh/ocx/sdkgen:0.7.0"

[tool.platforms]
"linux/amd64" = "{PLATFORM}"
"""
GEN = "src/ocx_sdk/_generated"


def make_root(tmp: str, record: str = GIT, files: dict[str, str] | None = None) -> Path:
    root = Path(tmp)
    files = {"__init__.py": "A = 1\n", "sub/b.py": "B = 2\n"} if files is None else files
    for name, text in files.items():
        (root / GEN / name).parent.mkdir(parents=True, exist_ok=True)
        (root / GEN / name).write_text(text)
    digest = sdkgen_check.tree_digest(root / GEN)
    (root / "pyproject.toml").write_text(
        f'[tool.ocx-sdk]\nsdkgen = "{record}"\ngenerated-sha256 = "{digest}"\nminimum-ocx = "0.7.0"\n'
    )
    return root


class FakeGenerator:
    """A runner that records its calls and writes the given files into the --out dir."""

    def __init__(self, files: dict[str, str]):
        self.files = files
        self.calls: list[tuple[list[str], Path | None]] = []

    def __call__(self, cmd, cwd=None):
        self.calls.append((cmd, cwd))
        if "--out" not in cmd:
            return
        out = Path(cmd[cmd.index("--out") + 1])
        assert out.is_dir(), "the generator gets an existing empty out dir"
        for name, text in self.files.items():
            (out / name).parent.mkdir(parents=True, exist_ok=True)
            (out / name).write_text(text)


def fake_generator(files: dict[str, str]) -> FakeGenerator:
    return FakeGenerator(files)


def oci_record(text: str) -> sdkgen_check.OciRecord:
    record = sdkgen_check.parse_record(text)
    assert isinstance(record, sdkgen_check.OciRecord)
    return record


def run_main(argv, root, env, runner):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = sdkgen_check.main(argv, root=root, env=env, runner=runner)
    return code, out.getvalue(), err.getvalue()


class SdkgenCheck(unittest.TestCase):
    def test_parse_record_accepts_git_and_oci_forms(self):
        self.assertEqual(sdkgen_check.parse_record(GIT), sdkgen_check.GitRecord("https://github.com/ocx-sh/ocx", SHA))
        self.assertEqual(
            sdkgen_check.parse_record(OCI), sdkgen_check.OciRecord("ghcr.io/ocx-sh/ocx/sdkgen:0.7.0", DIGEST)
        )

    def test_parse_record_rejects_other_forms(self):
        for bad in (
            GIT[:-1],
            "git+https://github.com/ocx-sh/ocx@main",
            GIT.upper(),
            "",
            "ghcr.io/x/y:1",
            "ghcr.io/x/y@" + DIGEST,
        ):
            with self.assertRaisesRegex(sdkgen_check.CheckError, "git\\+|sha256", msg=bad):
                sdkgen_check.parse_record(bad)

    def test_check_reports_a_changed_file(self):
        with TemporaryDirectory() as tmp:
            root = make_root(tmp)
            (root / GEN / "sub" / "b.py").write_text("B = 3\n")
            code, _, err = run_main(
                ["check"], root, {}, fake_generator({"__init__.py": "A = 1\n", "sub/b.py": "B = 2\n"})
            )
            self.assertEqual(code, 1)
            self.assertEqual(err.splitlines(), [f"sdkgen: {GEN}/sub/b.py differs"])

    def test_check_reports_missing_and_extra_files(self):
        with TemporaryDirectory() as tmp:
            root = make_root(tmp)
            (root / GEN / "hand.py").write_text("")
            (root / GEN / "__init__.py").unlink()
            code, _, err = run_main(
                ["check"], root, {}, fake_generator({"__init__.py": "A = 1\n", "sub/b.py": "B = 2\n"})
            )
            self.assertEqual(code, 1)
            self.assertEqual(
                sorted(err.splitlines()), [f"sdkgen: {GEN}/__init__.py missing", f"sdkgen: {GEN}/hand.py extra"]
            )

    def test_check_passes_on_a_clean_tree(self):
        with TemporaryDirectory() as tmp:
            root = make_root(tmp)
            code, _, err = run_main(
                ["check"], root, {}, fake_generator({"__init__.py": "A = 1\n", "sub/b.py": "B = 2\n"})
            )
            self.assertEqual((code, err), (0, ""))

    def test_digest_detects_a_hand_edit(self):
        with TemporaryDirectory() as tmp:
            root = make_root(tmp)
            self.assertEqual(run_main(["digest"], root, {}, None)[0], 0)
            (root / GEN / "__init__.py").write_text("A = 2\n")
            code, _, err = run_main(["digest"], root, {}, None)
            self.assertEqual(code, 1)
            self.assertIn("generated-sha256", err)

    def test_digest_ignores_pycache(self):
        with TemporaryDirectory() as tmp:
            root = make_root(tmp)
            (root / GEN / "__pycache__").mkdir()
            (root / GEN / "__pycache__" / "x.pyc").write_bytes(b"\0")
            self.assertEqual(run_main(["digest"], root, {}, None)[0], 0)

    def test_tree_digest_follows_the_documented_formula(self):
        import hashlib

        with TemporaryDirectory() as tmp:
            root = make_root(tmp)
            h = hashlib.sha256()
            for rel in ("__init__.py", "sub/b.py"):
                h.update(rel.encode() + b"\0" + hashlib.sha256((root / GEN / rel).read_bytes()).digest())
            self.assertEqual(sdkgen_check.tree_digest(root / GEN), h.hexdigest())

    def test_ci_git_record_check_prints_skipped_and_exits_zero(self):
        with TemporaryDirectory() as tmp:
            root = make_root(tmp)
            (root / GEN / "__init__.py").write_text("changed\n")
            runner = fake_generator({})
            code, out, _ = run_main(["check"], root, {"CI": "true"}, runner)
            self.assertEqual(code, 0)
            self.assertEqual(len(out.splitlines()), 1)
            self.assertTrue(out.startswith("sdkgen: SKIPPED"))
            self.assertIn(GIT, out)
            self.assertEqual(runner.calls, [])

    def test_oci_record_requires_matching_lock_digests(self):
        record = oci_record(OCI)
        sdkgen_check.check_lock(record, LOCK, {PLATFORM})
        for published in (set(), {DIGEST}, {PLATFORM, DIGEST}):
            with self.assertRaisesRegex(sdkgen_check.CheckError, "ocx.lock"):
                sdkgen_check.check_lock(record, LOCK, published)
        with self.assertRaisesRegex(sdkgen_check.CheckError, "no entry"):
            sdkgen_check.check_lock(oci_record(OCI.replace("0.7.0", "0.8.0")), LOCK, {PLATFORM})
        with TemporaryDirectory() as tmp:
            root = make_root(tmp, OCI)
            (root / "ocx.lock").write_text(LOCK)
            runner = fake_generator({"__init__.py": "A = 1\n", "sub/b.py": "B = 2\n"})
            with mock.patch.object(sdkgen_check, "index_digests", return_value={DIGEST}):
                code, _, err = run_main(["check"], root, {}, runner)
            self.assertEqual(code, 1)
            self.assertIn("ocx.lock", err)
            self.assertEqual(runner.calls, [])
            with mock.patch.object(sdkgen_check, "index_digests", return_value={PLATFORM}):
                self.assertEqual(run_main(["check"], root, {}, runner)[0], 0)
            self.assertEqual(
                runner.calls[0][0][:4], ["ocx", "package", "exec", f"ghcr.io/ocx-sh/ocx/sdkgen:0.7.0@{DIGEST}"]
            )

    def test_index_digests_reads_every_platform_of_the_index(self):
        record = oci_record(OCI)
        out = json.dumps({"packages": [{"candidates": [{"digest": PLATFORM}, {"digest": DIGEST}]}]})
        with mock.patch.object(
            sdkgen_check.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, out, "")
        ):
            self.assertEqual(sdkgen_check.index_digests(record), {PLATFORM, DIGEST})
        with mock.patch.object(
            sdkgen_check.subprocess, "run", return_value=subprocess.CompletedProcess([], 1, "", "boom")
        ):
            with self.assertRaisesRegex(sdkgen_check.CheckError, "boom"):
                sdkgen_check.index_digests(record)

    def test_sdkgen_source_overrides_the_record(self):
        with TemporaryDirectory() as tmp:
            root = make_root(tmp, OCI)
            runner = fake_generator({"__init__.py": "A = 1\n", "sub/b.py": "B = 2\n"})
            code, _, _ = run_main(["check"], root, {"SDKGEN_SOURCE": "/src/ocx", "CI": "true"}, runner)
            self.assertEqual(code, 0)
            cmd, cwd = runner.calls[0]
            self.assertEqual(cmd[:7], ["cargo", "run", "-p", "ocx_sdkgen", "--", "--lang", "python"])
            self.assertEqual(cwd, Path("/src/ocx"))

    def test_git_record_installs_into_target_sdkgen(self):
        with TemporaryDirectory() as tmp:
            root = make_root(tmp)
            runner = fake_generator({"__init__.py": "A = 1\n", "sub/b.py": "B = 2\n"})
            run_main(["check"], root, {}, runner)
            install = runner.calls[0][0]
            self.assertEqual(runner.calls[1][0][0], str(root / "target" / "sdkgen" / "bin" / "ocx-sdkgen"))
            self.assertEqual(install[:4], ["cargo", "install", "--git", "https://github.com/ocx-sh/ocx"])
            self.assertIn(str(root / "target" / "sdkgen"), install)

    def test_generate_replaces_the_tree_and_writes_the_digest(self):
        with TemporaryDirectory() as tmp:
            root = make_root(tmp)
            (root / GEN / "stale.py").write_text("")
            new = {"__init__.py": "A = 9\n"}
            code, _, _ = run_main(["generate"], root, {}, fake_generator(new))
            self.assertEqual(code, 0)
            self.assertEqual(sorted(p.name for p in (root / GEN).iterdir()), ["__init__.py"])
            self.assertIn(
                f'generated-sha256 = "{sdkgen_check.tree_digest(root / GEN)}"', (root / "pyproject.toml").read_text()
            )
            self.assertEqual(run_main(["digest"], root, {}, None)[0], 0)

    def test_repin_rewrites_record_and_both_provenance_lines(self):
        new = "f" * 40
        with TemporaryDirectory() as tmp:
            root = make_root(tmp)
            for name in sdkgen_check.PROVENANCE:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(f"generator: {GIT}\ncommit: {SHA}\n")
            code, _, _ = run_main(
                ["repin", "--sha", new], root, {}, fake_generator({"__init__.py": "A = 1\n", "sub/b.py": "B = 2\n"})
            )
            record = f"git+https://github.com/ocx-sh/ocx@{new}"
            self.assertEqual(code, 0)
            pyproject = (root / "pyproject.toml").read_text()
            self.assertIn(f'sdkgen = "{record}"', pyproject)
            self.assertIn('minimum-ocx = "0.7.0"', pyproject)
            for name in sdkgen_check.PROVENANCE:
                self.assertEqual((root / name).read_text(), f"generator: {record}\ncommit: {SHA}\n")
            code, _, _err = run_main(["repin", "--sha", "abc"], root, {}, None)
            self.assertEqual(code, 1)
            (root / "ocx.lock").write_text(LOCK)
            with mock.patch.object(sdkgen_check, "index_digests", return_value={PLATFORM}):
                code, _, _ = run_main(
                    ["repin", "--image", OCI],
                    root,
                    {},
                    fake_generator({"__init__.py": "A = 1\n", "sub/b.py": "B = 2\n"}),
                )
            self.assertEqual(code, 0)
            self.assertIn(f'sdkgen = "{OCI}"', (root / "pyproject.toml").read_text())

    def test_missing_record_fails(self):
        with TemporaryDirectory() as tmp:
            (Path(tmp) / "pyproject.toml").write_text("[tool.ocx-sdk]\n")
            code, _, err = run_main(["check"], Path(tmp), {}, None)
            self.assertEqual(code, 1)
            self.assertIn("sdkgen record", err)

    def test_rewrites_keep_crlf_line_endings(self):
        with TemporaryDirectory() as tmp:
            root = make_root(tmp)
            (root / "pyproject.toml").write_bytes((root / "pyproject.toml").read_bytes().replace(b"\n", b"\r\n"))
            for name in sdkgen_check.PROVENANCE:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_bytes(f"generator: {GIT}\r\ncommit: {SHA}\r\n".encode())
            new = "e" * 40
            run_main(["repin", "--sha", new], root, {"CI": "true"}, None)
            self.assertNotIn(b"\n", (root / "pyproject.toml").read_bytes().replace(b"\r\n", b""))
            self.assertIn(new.encode(), (root / "pyproject.toml").read_bytes())
            for name in sdkgen_check.PROVENANCE:
                self.assertEqual(
                    (root / name).read_bytes(),
                    f"generator: git+https://github.com/ocx-sh/ocx@{new}\r\ncommit: {SHA}\r\n".encode(),
                )

    def test_only_the_ocx_sdk_table_is_rewritten(self):
        with TemporaryDirectory() as tmp:
            root = make_root(tmp)
            text = (root / "pyproject.toml").read_text()
            (root / "pyproject.toml").write_text(
                '[tool.other]\nsdkgen = "keep"\n\n' + text + '\n[tool.later]\nsdkgen = "keep2"\n'
            )
            sdkgen_check.set_record(root, "sdkgen", "NEW")
            out = (root / "pyproject.toml").read_text()
            self.assertIn('[tool.other]\nsdkgen = "keep"', out)
            self.assertIn('sdkgen = "keep2"', out)
            self.assertEqual(out.count('sdkgen = "NEW"'), 1)

    def test_repin_image_must_be_the_oci_form_and_sha_forty_hex(self):
        with TemporaryDirectory() as tmp:
            root = make_root(tmp)
            before = (root / "pyproject.toml").read_text()
            for argv in (
                ["--image", GIT],
                ["--image", "ghcr.io/x/y:1"],
                ["--image=-" + OCI],
                ["--sha", "A" * 40],
                ["--sha", "a" * 39],
                [],
            ):
                code, _, _err = run_main(["repin", *argv], root, {}, None)
                self.assertEqual(code, 1, argv)
            self.assertEqual((root / "pyproject.toml").read_text(), before)

    def test_an_option_like_ref_is_rejected(self):
        with self.assertRaises(sdkgen_check.CheckError):
            sdkgen_check.parse_record("--help:1@" + DIGEST)

    def test_a_comment_after_the_table_header_is_allowed(self):
        with TemporaryDirectory() as tmp:
            root = make_root(tmp)
            path = root / "pyproject.toml"
            path.write_text(path.read_text().replace("[tool.ocx-sdk]", "[tool.ocx-sdk]  # records"))
            sdkgen_check.set_record(root, "sdkgen", "NEW")
            self.assertIn('sdkgen = "NEW"', path.read_text())


if __name__ == "__main__":
    unittest.main()
