"""Contract tests for scripts/doc_capture.py."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import doc_capture as dc

FENCE = '```text title="Output"'


def page_text(*bodies: tuple[str, str]) -> str:
    parts = ["# Title", ""]
    for slug, body in bodies:
        parts += [f"<!-- output: {slug} -->", FENCE, body, "```", "", "Prose between.", ""]
    return "\n".join(parts)


def setup(tmp_path: Path, page: str, captures: dict[str, str]) -> tuple[Path, Path]:
    p = tmp_path / "page.md"
    p.write_text(page)
    cdir = tmp_path / "captures"
    cdir.mkdir()
    for slug, text in captures.items():
        (cdir / f"{slug}.txt").write_text(text)
    return p, cdir


# --- normalizer: one case per rule ------------------------------------------


def test_normalize_tmp_root() -> None:
    assert dc.normalize("/tmp/pytest-of-u/p0/x", "/tmp/pytest-of-u/p0") == "<tmp>/x"


def test_normalize_sha256() -> None:
    assert dc.normalize(f"sha256:{'ab' * 32}", "/nowhere") == "sha256:<digest>"


def test_normalize_duration() -> None:
    assert dc.normalize("took 1.42s", "/nowhere") == "took <duration>"
    assert dc.normalize("took 12 ms", "/nowhere") == "took <duration>"


def test_normalize_canary_version() -> None:
    out = dc.normalize("ocx 0.7.0-canary_20261215193821", "/nowhere")
    assert out == "ocx 0.7.0"


def test_normalize_canary_version_with_build_metadata() -> None:
    # The tested binding reports `0.7.0-canary+<timestamp>`: the `+` build suffix goes too.
    assert dc.normalize("ocx 0.7.0-canary+20261215193821.", "/nowhere") == "ocx 0.7.0."


def test_normalize_localhost_port() -> None:
    assert dc.normalize("localhost:49321/x", "/nowhere") == "localhost:5000/x"
    assert dc.normalize("127.0.0.1:8080/x", "/nowhere") == "localhost:5000/x"


def test_normalize_rule_order() -> None:
    # Rule 1 runs before rule 3: a duration-looking directory name inside the
    # temp root is consumed with the root, not rewritten on its own.
    assert dc.normalize("/tmp/run-5s/x took 5s", "/tmp/run-5s") == "<tmp>/x took <duration>"


# --- markers ----------------------------------------------------------------


def test_markers_positions() -> None:
    text = page_text(("one", "alpha\nbeta"), ("two", "gamma"))
    found = dc.markers(text)
    assert found == [
        dc.Marker("one", 3, 4, 7, "alpha\nbeta"),
        dc.Marker("two", 11, 12, 14, "gamma"),
    ]


# --- check ------------------------------------------------------------------


def test_check_green_when_equal(tmp_path: Path) -> None:
    page, cdir = setup(tmp_path, page_text(("one", "alpha")), {"one": "alpha\n"})
    assert dc.main(["--check", "--captures", str(cdir), str(page)]) == 0


def test_check_red_on_planted_change(tmp_path: Path, capsys) -> None:
    page, cdir = setup(tmp_path, page_text(("one", "alpha\nbeta")), {"one": "alpha\nBETA\n"})
    assert dc.main(["--check", "--captures", str(cdir), str(page)]) == 1
    out = capsys.readouterr().out
    assert f"{page}:3" in out
    assert "one" in out
    assert "-beta" in out and "+BETA" in out


def test_check_red_on_marker_without_capture(tmp_path: Path, capsys) -> None:
    page, cdir = setup(tmp_path, page_text(("one", "alpha")), {})
    assert dc.main(["--check", "--captures", str(cdir), str(page)]) == 1
    assert "one" in capsys.readouterr().out


def test_check_normalizes_capture(tmp_path: Path) -> None:
    page, cdir = setup(tmp_path, page_text(("one", "took <duration>")), {"one": "took 1.42s\n"})
    assert dc.main(["--check", "--captures", str(cdir), str(page)]) == 0


# --- write ------------------------------------------------------------------


def test_write_replaces_fence_body(tmp_path: Path) -> None:
    page, cdir = setup(tmp_path, page_text(("one", "old")), {"one": "new line\n"})
    assert dc.main(["--write", "--captures", str(cdir), str(page)]) == 0
    assert dc.markers(page.read_text())[0].body == "new line"


def test_write_is_idempotent(tmp_path: Path) -> None:
    page, cdir = setup(tmp_path, page_text(("one", "old")), {"one": "new\n"})
    args = ["--write", "--captures", str(cdir), str(page)]
    assert dc.main(args) == 0
    first = page.read_text()
    assert dc.main(args) == 0
    assert page.read_text() == first


def test_write_touches_only_marked_fences(tmp_path: Path) -> None:
    text = "\n".join(
        [
            "# Title",
            "",
            "```text",
            "unmarked",
            "```",
            "",
            "<!-- output: one -->",
            FENCE,
            "old",
            "```",
            "",
            "```python",
            "print('keep')",
            "```",
            "",
        ]
    )
    page, cdir = setup(tmp_path, text, {"one": "new\n"})
    assert dc.main(["--write", "--captures", str(cdir), str(page)]) == 0
    assert page.read_text() == text.replace("\nold\n", "\nnew\n")


# --- exit 2 -----------------------------------------------------------------


def test_exit_2_on_missing_page(tmp_path: Path) -> None:
    cdir = tmp_path / "captures"
    cdir.mkdir()
    missing = tmp_path / "nope.md"
    assert dc.main(["--check", "--captures", str(cdir), str(missing)]) == 2


def test_exit_2_on_usage_error(tmp_path: Path) -> None:
    page, cdir = setup(tmp_path, page_text(("one", "alpha")), {"one": "alpha\n"})
    assert dc.main(["--captures", str(cdir), str(page)]) == 2


# --- round 1 fixes ----------------------------------------------------------

BASETEMP = "/tmp/pytest-of-u/pytest-3/docs-examples0"


def test_normalize_real_basetemp_shape_without_root_file(tmp_path: Path) -> None:
    page, cdir = setup(tmp_path, page_text(("one", "<tmp>/x")), {"one": f"{BASETEMP}/x\n"})
    assert dc.main(["--check", "--captures", str(cdir), str(page)]) == 0


def test_tmp_root_file_wins(tmp_path: Path) -> None:
    page, cdir = setup(tmp_path, page_text(("one", "<tmp>/x")), {"one": "/elsewhere/root/x\n"})
    (cdir / "one.root").write_text("/elsewhere/root\n")
    assert dc.main(["--check", "--captures", str(cdir), str(page)]) == 0


def test_normalize_root_only_at_path_boundary() -> None:
    assert dc.normalize("/tmp/rootx/a /tmp/root/a", "/tmp/root") == "/tmp/rootx/a <tmp>/a"


def test_normalize_root_with_trailing_slash() -> None:
    assert dc.normalize("/tmp/root/a", "/tmp/root/") == "<tmp>/a"


def test_unpaired_marker_fails_check_and_write(tmp_path: Path, capsys) -> None:
    page, cdir = setup(tmp_path, "<!-- output: one -->\nprose\n", {"one": "a\n"})
    for mode in ("--check", "--write"):
        assert dc.main([mode, "--captures", str(cdir), str(page)]) == 1
        assert f"{page}:1: marker one has no closed text fence" in capsys.readouterr().out


def test_unclosed_fence_fails(tmp_path: Path, capsys) -> None:
    page, cdir = setup(tmp_path, f"<!-- output: one -->\n{FENCE}\nbody\n", {"one": "a\n"})
    assert dc.main(["--check", "--captures", str(cdir), str(page)]) == 1
    assert "no closed text fence" in capsys.readouterr().out


def test_marker_inside_open_fence_is_skipped(tmp_path: Path) -> None:
    text = "````markdown\n<!-- output: one -->\n```text\nx\n```\n````\n"
    assert dc.markers(text) == []
    page, cdir = setup(tmp_path, text, {})
    assert dc.main(["--check", "--captures", str(cdir), str(page)]) == 0


def test_root_file_is_per_slug(tmp_path: Path) -> None:
    page, cdir = setup(
        tmp_path, page_text(("one", "<tmp>/x"), ("two", "<tmp>/y")), {"one": "/r1/x\n", "two": "/r2/y\n"}
    )
    (cdir / "one.root").write_text("/r1")
    (cdir / "two.root").write_text("/r2")
    assert dc.main(["--check", "--captures", str(cdir), str(page)]) == 0


def test_basetemp_applies_after_root(tmp_path: Path) -> None:
    capture = f"/other/root/a {BASETEMP}/b\n"
    page, cdir = setup(tmp_path, page_text(("one", "<tmp>/a <tmp>/b")), {"one": capture})
    (cdir / "one.root").write_text("/other/root")
    assert dc.main(["--check", "--captures", str(cdir), str(page)]) == 0


def test_write_leaves_unchanged_page_untouched(tmp_path: Path) -> None:
    page, cdir = setup(tmp_path, page_text(("one", "alpha")), {"one": "alpha\n"})
    before = page.stat().st_mtime_ns
    assert dc.main(["--write", "--captures", str(cdir), str(page)]) == 0
    assert page.stat().st_mtime_ns == before
