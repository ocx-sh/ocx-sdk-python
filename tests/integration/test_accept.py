"""The accepted binding: discovery, a command, the child's exit, the pin rule and session variables."""

import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from ocx_sdk import (
    BinaryNotFoundError,
    ExecArgs,
    LockArgs,
    LoginArgs,
    Ocx,
    Secret,
    SpawnError,
    env,
)
from ocx_sdk.bootstrap import Options, Source, discover
from ocx_sdk.session import Session

if TYPE_CHECKING:
    from conftest import Shim

PASSWORD = "fake-password-for-tests-only"
PROBE = (
    "from ocx_sdk import BinaryNotFoundError, Ocx\n"
    "try:\n    print('found', Ocx.discover().binary)\n"
    "except BinaryNotFoundError:\n    print('binary-not-found')\n"
)


def test_missing_variable_fails_naming_the_task(require: Callable[[str], str]) -> None:
    with pytest.raises(pytest.fail.Exception, match="task test:integration"):
        require("OCX_SDK_TEST_NO_SUCH_VARIABLE")


def test_discover_runs_a_command(accepted: None, binary: Path, tested_core: str, tmp_path: Path) -> None:
    options = Options(cache_dir=tmp_path, environment={"OCX_BINARY_PIN": str(binary), "OCX_HOME": str(tmp_path)})
    found = discover(options)
    assert found.source is Source.PIN
    assert found.version.startswith(tested_core), found.version
    ocx = found.into_ocx()
    about = ocx.about()
    assert about.version.startswith(tested_core), about.version
    assert ocx.handshake().version.startswith(tested_core)


def test_child_exit_is_reported(accepted: None, binary: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "ocx.toml").write_text("[tools]\n")
    monkeypatch.chdir(tmp_path)
    ocx = Session().var(env.OCX_HOME, str(tmp_path / "home")).apply(Ocx(binary))
    ocx.lock(LockArgs())
    done = ocx.exec(ExecArgs([sys.executable, "-c", "raise SystemExit(3)"]))
    assert done.exit_code.value == 3


def _probe(pin: Path | None) -> str:
    """Runs `Ocx.discover()` in a child whose `PATH` is empty, so only the pin can find a binary."""
    child = {"PATH": ""}
    if "SYSTEMROOT" in os.environ:
        child["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
    if pin is not None:
        child["OCX_BINARY_PIN"] = str(pin)
    done = subprocess.run([sys.executable, "-I", "-c", PROBE], env=child, capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def test_an_empty_path_and_no_pin_is_binary_not_found() -> None:
    assert _probe(None) == "binary-not-found"


def test_pin_wins_over_an_empty_path(accepted: None, binary: Path) -> None:
    assert _probe(binary) == f"found {binary}"


def test_missing_binary_is_a_spawn_error(tmp_path: Path) -> None:
    with pytest.raises(SpawnError) as error:
        Ocx(tmp_path / "no-such-ocx")
    assert isinstance(error.value.__cause__, OSError)
    assert not issubclass(SpawnError, BinaryNotFoundError)


def test_session_apply_sets_offline_and_frozen(accepted: None, shim: "Shim") -> None:
    ocx = Session().var(env.OCX_OFFLINE, "1").var(env.OCX_FROZEN, "1").apply(shim.ocx())
    ocx.about()
    environments = shim.calls("ENV")
    assert environments, shim.log.read_text()
    assert set(environments) == {"ENV OCX_OFFLINE=1 OCX_FROZEN=1"}


def test_session_secret_reaches_the_child_and_stays_out_of_repr(accepted: None, shim: "Shim") -> None:
    ocx = Session().secret(env.OCX_OFFLINE, "1").apply(shim.ocx())
    assert "'1'" not in repr(ocx), repr(ocx)
    ocx.about()
    environments = shim.calls("ENV")
    assert environments
    assert all(line.startswith("ENV OCX_OFFLINE=1 ") for line in environments), environments


def test_one_version_call_serves_every_copy(accepted: None, shim: "Shim") -> None:
    ocx = shim.ocx()
    early = ocx.with_env("SDK_TEST_MARK", "early")
    ocx.handshake()
    late = ocx.with_env("SDK_TEST_MARK", "late")
    ocx.about()
    early.about()
    late.handshake()
    late.with_env("SDK_TEST_MARK", "later").handshake()
    calls = shim.calls("ARGV")
    assert [call for call in calls if "[version]" in call] == calls[:1], calls
    assert len(calls) == 3, calls


def test_stdin_secret_never_reaches_argv(accepted: None, shim: "Shim") -> None:
    shim.ocx().login(
        LoginArgs(
            username="sdk-test",
            password_stdin=Secret(PASSWORD),
            allow_insecure_store=True,
            probe=False,
            registry="registry.invalid",
        )
    )
    invocation = next(call for call in shim.calls("ARGV") if "[login]" in call)
    assert "[--password-stdin]" in invocation, invocation
    assert "[--no-probe]" in invocation, invocation
    assert PASSWORD not in invocation
    assert any(PASSWORD in line for line in shim.calls("STDIN"))
