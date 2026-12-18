"""Parity with the `www-setup` installer's variable set, and what bootstrap may do to the machine.

`tests/fixtures/www-setup-knobs.toml` classes every knob. The scan reads the provision sources as syntax, so a
docstring or a comment that names a variable is no use of it.
"""

from __future__ import annotations

import ast
import dataclasses
import os
import sys
import tomllib
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

import pytest
from _fakes import Release, Server, options, publish, script_source

from ocx_sdk._provision.options import Resolved
from ocx_sdk.bootstrap import TESTED_OCX, Options, discover, ensure
from ocx_sdk.env import PUBLIC

ROOT = Path(__file__).resolve().parents[2]
KNOBS = ROOT / "tests" / "fixtures" / "www-setup-knobs.toml"
CLASSES = {"honoured", "ignored", "session"}
ORIGINS = {"www-setup", "python-sdk-gap", "sdk", "proxy"}
PROXIES = {"HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy", "NO_PROXY", "no_proxy"}
INSTALLER_KNOBS = {
    "OCX_INSTALL_VERSION",
    "OCX_INSTALL_REPO",
    "OCX_INSTALL_CA_BUNDLE",
    "OCX_INSTALL_DIST_URL",
    "OCX_INSTALL_MIRROR_URL",
    "OCX_INSTALL_NO_SETUP",
    "OCX_INSTALL_NO_SMOKETEST",
    "OCX_INSTALL_FORCE",
    "OCX_INSTALL_QUIET",
    "OCX_INSTALL_PRINT_PATH",
    "OCX_INSTALL_DOWNLOADER",
    "OCX_NO_MODIFY_PATH",
}
# What changes the process environment, runs a setup command or unpacks an archive by the standard library's own walk.
FORBIDDEN_NAMES = {"putenv", "unsetenv", "extractall", "unpack_archive"}
FORBIDDEN_TEXT = ("self setup", "config setup")
MUTATORS = {"update", "pop", "popitem", "setdefault", "clear"}
# The helpers the sources look a variable up with, on the snapshot or on a table of names.
READERS = {"get", "variable", "_variable", "absolute", "text"}

Serve = Callable[[dict[str, Any]], Server]


def sources(root: Path = ROOT) -> list[Path]:
    """The files that make up bootstrap: `bootstrap.py` and the modules below `_provision`."""
    package = root / "src" / "ocx_sdk"
    files = [package / "bootstrap.py", *sorted((package / "_provision").glob("*.py"))]
    assert all(file.is_file() for file in files), files
    return files


def trees(root: Path = ROOT) -> Iterable[tuple[Path, ast.Module]]:
    for file in sources(root):
        yield file, ast.parse(file.read_text(encoding="utf-8"), filename=str(file))


def docstrings(tree: ast.Module) -> set[int]:
    """The ids of the string nodes that are docstrings."""
    found: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
            first = node.body[0] if node.body else None
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                found.add(id(first.value))
    return found


def strings(root: Path = ROOT) -> Iterable[tuple[Path, str]]:
    """Every string constant of the sources that is not a docstring."""
    for file, tree in trees(root):
        skipped = docstrings(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in skipped:
                yield file, node.value


def mentions(name: str, root: Path = ROOT) -> bool:
    """Whether any string constant of the sources, a docstring excepted, is `name`, in any letter case."""
    return any(value.lower() == name.lower() for _, value in strings(root))


def callee(call: ast.Call) -> str:
    """The name a call goes by: `get` for `snapshot.get(...)`, `variable` for `variable(...)`."""
    func = call.func
    return func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else ""


def reads(name: str, root: Path = ROOT) -> bool:
    """Whether the sources read `name` from the snapshot, or have it as an `Options` field when it is `with_<field>`.

    A read is a string constant that is an argument of one of the lookup helpers `READERS`, or an element of a
    `*_VARIABLES` table the lookups iterate. A name in an error message is no read. Windows spells `PATH` as `Path`,
    so letter case does not matter.
    """
    wanted = name.lower()
    for _, tree in trees(root):
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and callee(node) in READERS:
                read = [arg.value for arg in node.args if isinstance(arg, ast.Constant) and isinstance(arg.value, str)]
            elif isinstance(node, ast.Assign | ast.AnnAssign) and _is_variable_table(node):
                read = [
                    item.value
                    for item in ast.walk(node)
                    if isinstance(item, ast.Constant) and isinstance(item.value, str)
                ]
            else:
                read = []
            if wanted in {value.lower() for value in read}:
                return True
            field = node.target if isinstance(node, ast.AnnAssign) else None
            if isinstance(field, ast.Name) and wanted == f"with_{field.id}":
                return True
    return False


def _is_variable_table(node: ast.Assign | ast.AnnAssign) -> bool:
    targets = node.targets if isinstance(node, ast.Assign) else [node.target]
    return any(isinstance(target, ast.Name) and target.id.endswith("_VARIABLES") for target in targets)


def forbidden(root: Path = ROOT) -> list[str]:
    """Each use of something bootstrap may not do, as `<file>: <what>`."""
    found: list[str] = []
    for file, tree in trees(root):
        skipped = docstrings(tree)
        aliases = _environ_aliases(tree)
        for node in ast.walk(tree):
            names = {node.attr} if isinstance(node, ast.Attribute) else set()
            names |= {node.id} if isinstance(node, ast.Name) else set()
            found += [f"{file.name}: `{name}`" for name in names & FORBIDDEN_NAMES]
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in skipped:
                found += [f"{file.name}: `{text}`" for text in FORBIDDEN_TEXT if text in node.value]
            if _writes_environ(node, aliases):
                found.append(f"{file.name}: a write to `os.environ`")
    return found


def _is_environ(node: ast.expr, aliases: set[str]) -> bool:
    """Whether `node` is `os.environ`, or a name bound to it."""
    return (isinstance(node, ast.Attribute) and node.attr == "environ") or (
        isinstance(node, ast.Name) and node.id in aliases
    )


def _environ_aliases(tree: ast.Module) -> set[str]:
    """The names bound to `os.environ`: `from os import environ [as x]` and `x = os.environ`, repeated to a fixpoint."""
    aliases: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "os":
            aliases |= {alias.asname or alias.name for alias in node.names if alias.name == "environ"}
    while True:
        before = len(aliases)
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and _is_environ(node.value, aliases):
                aliases |= {target.id for target in node.targets if isinstance(target, ast.Name)}
        if len(aliases) == before:
            return aliases


def _writes_environ(node: ast.AST, aliases: set[str]) -> bool:
    """Whether `node` assigns to or deletes from the environment, or calls a mutating method on it."""
    if isinstance(node, ast.Subscript):
        return _is_environ(node.value, aliases) and not isinstance(node.ctx, ast.Load)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        return _is_environ(node.func.value, aliases) and node.func.attr in MUTATORS
    return False


def knobs() -> list[dict[str, str]]:
    return tomllib.loads(KNOBS.read_text(encoding="utf-8"))["knob"]


def named(*classes: str) -> list[str]:
    return [knob["name"] for knob in knobs() if knob["class"] in classes]


def test_every_knob_maps_to_a_class_that_holds() -> None:
    public = {variable.name for variable in PUBLIC}
    seen: set[str] = set()
    for knob in knobs():
        name = knob["name"]
        assert set(knob) == {"name", "origin", "class", "note"}, f"{name} has other fields than the file defines"
        assert knob["class"] in CLASSES, f"{name} has the unknown class {knob['class']}"
        assert knob["origin"] in ORIGINS, f"{name} has the unknown origin {knob['origin']}"
        assert name not in seen, f"{name} is listed twice"
        seen.add(name)
        match knob["class"]:
            case "honoured":
                assert reads(name), f"{name} is honoured but bootstrap never reads it"
            case "ignored":
                assert not mentions(name), f"{name} is ignored but bootstrap reads it"
            case _:
                assert name in public, f"{name} is a session knob but not a public variable"
                assert not mentions(name), f"{name} is a session knob but bootstrap reads it"
    proxies = {knob["name"] for knob in knobs() if knob["origin"] == "proxy" and knob["class"] == "honoured"}
    assert proxies == PROXIES, "exactly these six proxy variables are honoured"


def test_every_installer_knob_is_listed() -> None:
    assert INSTALLER_KNOBS <= set(named(*CLASSES)), "a www-setup knob has no entry"


def test_honoured_dist_url_variable_reaches_the_download(tmp_path: Path) -> None:
    url = "http://dist.invalid/dist.json"

    with pytest.raises(Exception, match="is not an https URL") as raised:
        ensure(options(tmp_path / "cache", {"PATH": "", "OCX_INSTALL_DIST_URL": url}))

    assert getattr(raised.value, "url", None) == url


def test_ignored_knob_changes_nothing(tmp_path: Path) -> None:
    def outcome(extra: dict[str, str]) -> tuple[str, str]:
        pin = {"PATH": "", "OCX_BINARY_PIN": str(tmp_path / "missing" / "ocx"), **extra}
        with pytest.raises(Exception) as raised:
            discover(options(tmp_path / "cache", pin))
        return type(raised.value).__name__, str(raised.value)

    def resolved(extra: dict[str, str]) -> Resolved:
        return dataclasses.replace(
            Options(cache_dir=tmp_path, environment={"PATH": "", **extra}).resolve(), environment={}
        )

    ignored = {name: "1" for name in named("ignored")}

    assert "OCX_INSTALL_QUIET" in ignored
    assert outcome(ignored) == outcome({})
    assert outcome({})[0] == "PinRejectedError"
    assert resolved(ignored) == resolved({})


def plant(tmp_path: Path, source: str) -> Path:
    """A copy of the layout the scans read, with `source` as `bootstrap.py` and one harmless provision module."""
    package = tmp_path / "src" / "ocx_sdk"
    (package / "_provision").mkdir(parents=True)
    (package / "bootstrap.py").write_text(source)
    (package / "_provision" / "other.py").write_text(
        "import os\nSAFE = os.environ.get('HOME')\nCOPY = dict(os.environ)\n"
    )
    return tmp_path


def test_the_parity_scan_tells_a_read_from_a_mention(tmp_path: Path) -> None:
    root = plant(
        tmp_path,
        '"""Mentions OCX_IN_DOCSTRING."""\n'
        "class Options:\n"
        "    force: bool = False\n"
        'MESSAGE = "OCX_IN_MESSAGE"\n'
        'PROXY_VARIABLES = ("HTTPS_PROXY",)\n'
        'snapshot.get("OCX_READ")\n'
        'variable("OCX_READ_BY_HELPER")\n',
    )

    assert all(
        reads(name, root) for name in ["OCX_READ", "ocx_read", "OCX_READ_BY_HELPER", "HTTPS_PROXY", "with_force"]
    )
    assert not any(reads(name, root) for name in ["OCX_IN_MESSAGE", "OCX_IN_DOCSTRING", "OCX_UNKNOWN", "with_speed"])
    assert mentions("OCX_IN_MESSAGE", root)
    assert not mentions("OCX_IN_DOCSTRING", root)


def test_the_isolation_scan_finds_each_way_to_write_the_environment(tmp_path: Path) -> None:
    root = plant(
        tmp_path,
        '"""Mentions self setup in a docstring only."""\n'
        "import os\n"
        "from os import environ\n"
        "from os import environ as other\n"
        'os.environ["A"] = "1"\n'
        'os.environ.update({"B": "2"})\n'
        'environ["C"] = "3"\n'
        "env = os.environ\n"
        "again = env\n"
        'env["D"] = "4"\n'
        'del again["E"]\n'
        'other.pop("F")\n'
        'os.putenv("G", "7")\n'
        'COMMAND = ["ocx", "self setup"]\n'
        "tar.extractall()\n"
        'READ = os.environ.get("H")\n',
    )

    assert sorted(forbidden(root)) == [
        "bootstrap.py: `extractall`",
        "bootstrap.py: `putenv`",
        "bootstrap.py: `self setup`",
        *["bootstrap.py: a write to `os.environ`"] * 6,
    ]


def test_bootstrap_never_changes_the_process_environment_or_runs_setup(
    serve: Serve, ca_bundle: Path, tmp_path: Path
) -> None:
    assert forbidden() == []
    if sys.platform == "win32":
        pytest.skip("the fake candidates are POSIX scripts with a shebang")
    server = serve({})
    calls = tmp_path / "calls.log"
    publish(server, [Release(TESTED_OCX, script_source(TESTED_OCX, calls=calls))])
    before = dict(os.environ)

    ensure(
        options(
            tmp_path / "cache",
            {"PATH": "", "HOME": str(tmp_path)},
            dist_url=server.url("/dist.json"),
            ca_bundle=ca_bundle,
        )
    )

    assert dict(os.environ) == before
    assert set(calls.read_text().splitlines()) == {"--format=json version"}
    assert sorted(path.name for path in tmp_path.iterdir()) == ["cache", "calls.log"]
