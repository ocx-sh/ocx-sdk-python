"""The integration tier runs the SDK against a real `ocx` named by `task test:integration`.

The task resolves one binary per `ocx.sh/ocx/cli` binding of `ocx.toml` and sets `OCX_SDK_TEST_BINARY`,
`OCX_SDK_TEST_EXPECT` (`accept` or `refuse`) and `OCX_SDK_TEST_CORE` (the tested core version). A test that needs
a missing one fails and names the task.
"""

import os
import stat
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import NoReturn

import pytest

from ocx_sdk import Limits, Ocx, env
from ocx_sdk.session import Session

TASK = "task test:integration"
TIMEOUT = 120.0
HERE = Path(__file__).parent
_collected: list[str] = []
_ran: set[str] = set()


def required(name: str) -> str:
    """The value of `name`, or a failure that names the task to run instead."""
    value = os.environ.get(name)
    if not value:
        pytest.fail(f"{name} is not set; run this suite through `{TASK}`", pytrace=False)
    return value


@pytest.fixture
def require() -> Callable[[str], str]:
    return required


@pytest.fixture
def binary() -> Path:
    return Path(required("OCX_SDK_TEST_BINARY"))


@pytest.fixture
def tested_core() -> str:
    return required("OCX_SDK_TEST_CORE")


@pytest.fixture
def expectation() -> str:
    expect = required("OCX_SDK_TEST_EXPECT")
    if expect not in ("accept", "refuse"):
        pytest.fail(f"OCX_SDK_TEST_EXPECT is `{expect}`; `{TASK}` sets `accept` or `refuse`", pytrace=False)
    return expect


@pytest.fixture
def accepted(expectation: str) -> None:
    """Leaves the test out when the binding is expected to be refused."""
    if expectation != "accept":
        _skip("binding expected to be refused")
    _ran.add("accept")


@pytest.fixture
def refused(expectation: str) -> None:
    """Leaves the test out when the binding is expected to be accepted."""
    if expectation != "refuse":
        _skip("binding expected to be accepted")
    _ran.add("refuse")


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    _collected.extend(item.nodeid for item in items if HERE in item.path.parents)


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """Fails a run in which no test of the binding's expected group ran: all of them skipped proves nothing."""
    expect = os.environ.get("OCX_SDK_TEST_EXPECT")
    if expect in ("accept", "refuse") and _collected and expect not in _ran and exitstatus == 0:
        print(f"\nno `{expect}` test ran for this binding; the whole group was skipped or deselected")
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


@pytest.fixture(autouse=True)
def sandbox(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Points every per-user directory a child could write (credentials, config, caches) into a temp dir."""
    home = tmp_path_factory.mktemp("sandbox-home")
    for name in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA"):
        monkeypatch.setenv(name, str(home))
    for name, sub in (("DOCKER_CONFIG", "docker"), ("XDG_CONFIG_HOME", "config"), ("XDG_CACHE_HOME", "cache")):
        monkeypatch.setenv(name, str(home / sub))
    monkeypatch.setenv("XDG_DATA_HOME", str(home / "data"))
    return home


@dataclass
class Shim:
    """A stand-in for `ocx` that logs each call, its environment and its stdin, then runs the real binary."""

    path: Path
    log: Path
    home: Path

    def ocx(self) -> Ocx:
        session = Session().var(env.OCX_HOME, str(self.home))
        return session.apply(Ocx(self.path)).with_limits(Limits(timeout=TIMEOUT))

    def calls(self, prefix: str) -> list[str]:
        text = self.log.read_text() if self.log.exists() else ""
        return [line for line in text.splitlines() if line.startswith(prefix)]


@pytest.fixture
def shim(binary: Path, tmp_path: Path) -> Shim:
    """A logging shim around `binary`; POSIX only, because it is a shell script."""
    if sys.platform == "win32":
        pytest.skip("the shim is a POSIX shell script")
    home = tmp_path / "ocx-home"
    home.mkdir()
    log = tmp_path / "log"
    path = tmp_path / "ocx"
    path.write_text(
        f"""#!/bin/sh
stdin="{tmp_path}/stdin.$$"
if [ -t 0 ]; then : > "$stdin"; else cat > "$stdin"; fi
{{
printf 'ARGV'; for a in "$@"; do printf ' [%s]' "$a"; done; printf '\\n'
printf 'ENV OCX_OFFLINE=%s OCX_FROZEN=%s\\n' "${{OCX_OFFLINE-unset}}" "${{OCX_FROZEN-unset}}"
printf 'STDIN %s\\n' "$(cat "$stdin")"
}} >> "{log}"
exec "{binary}" "$@" < "$stdin"
"""
    )
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return Shim(path, log, home)


@pytest.fixture
def registry() -> str:
    """The `host:port` of the local registry `task test:integration` starts."""
    return required("OCX_SDK_TEST_REGISTRY")


def _skip(reason: str) -> NoReturn:
    pytest.skip(reason)
