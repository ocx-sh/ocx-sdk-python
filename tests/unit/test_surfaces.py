"""Two surfaces: a `Session` takes only public `OCX_*` names, and provision reads only its own variables.

`OCX_BINARY_PIN` and `OCX_EXTRA_CA_CERTS` are both public variables a `Session` may set and variables provision reads
from its snapshot: the overlap is intended, the pin is how a caller steers `discover`.
"""

import importlib.util
import os
import re
import sys
import tomllib
from pathlib import Path
from types import ModuleType

import pytest

from ocx_sdk import bootstrap, env
from ocx_sdk._generated import Ocx
from ocx_sdk.session import Session

TESTS = Path(__file__).resolve().parents[1]
PROVISION_OWN = {"OCX_BINARY_PIN", "OCX_EXTRA_CA_CERTS"}
PLAN_NAMES = [env.OCX_OFFLINE, env.OCX_FROZEN, env.OCX_HOME, env.OCX_IDENTITY_TOKEN, env.OCX_BINARY_PIN]


def public_matchers() -> list[re.Pattern[str]]:
    """One matcher per declared public name, a `{...}` placeholder standing for one or more characters."""
    matchers: list[re.Pattern[str]] = []
    for var in env.PUBLIC:
        head, brace, rest = var.name.partition("{")
        tail = rest.partition("}")[2]
        body = f"{re.escape(head)}.+{re.escape(tail)}" if brace else re.escape(var.name)
        matchers.append(re.compile(body, re.DOTALL))
    return matchers


def applied(name: env.EnvName, tmp_path: Path) -> str:
    binary = tmp_path / "ocx"
    binary.write_bytes(b"")
    return repr(Session().var(name, "x").apply(Ocx(binary)))


def test_the_session_names_of_the_plan_are_public_variables(tmp_path: Path) -> None:
    public = {var.name for var in env.PUBLIC}
    for name in [*PLAN_NAMES, env.OCX_AUTH_REGISTRY_TOKEN.fill("docker_io")]:
        assert name.name in public or any(m.fullmatch(name.name) for m in public_matchers())
        assert name.name in applied(name, tmp_path)


def test_every_filled_pattern_is_a_public_variable(tmp_path: Path) -> None:
    patterns = [value for value in vars(env).values() if isinstance(value, env.EnvPattern)]
    assert patterns
    matchers = public_matchers()
    for pattern in patterns:
        assert pattern.pattern in {var.name for var in env.PUBLIC}
        filled = pattern.fill("docker_io")
        assert any(m.fullmatch(filled.name) for m in matchers), filled.name
        assert filled.name in applied(filled, tmp_path)


def test_every_name_constant_is_a_public_variable() -> None:
    public = {var.name for var in env.PUBLIC}
    names = [value for value in vars(env).values() if isinstance(value, env.EnvName)]
    assert names
    assert {name.name for name in names} <= public


def load_fakes() -> ModuleType:
    """The fake-binary helpers of the bootstrap tests, loaded by path: `tests/bootstrap` is not importable from here."""
    spec = importlib.util.spec_from_file_location("_fakes", TESTS / "bootstrap" / "_fakes.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("_fakes", module)
    spec.loader.exec_module(module)
    return module


@pytest.mark.skipif(sys.platform == "win32", reason="the fake candidate is a POSIX script with a shebang")
def test_provision_ignores_every_session_variable_and_leaves_the_process_environment(tmp_path: Path) -> None:
    """Snapshot values are read wholesale, so the probe is behaviour: `discover` and `ensure` over a snapshot full of
    session variables resolve and run exactly as over one without them, and `os.environ` is the same before and after.
    """
    fakes = load_fakes()
    honoured = {
        knob["name"]
        for knob in tomllib.loads((TESTS / "fixtures" / "www-setup-knobs.toml").read_text(encoding="utf-8"))["knob"]
        if knob["class"] == "honoured"
    }
    session_only = {var.name for var in env.PUBLIC if "{" not in var.name and var.name not in PROVISION_OWN | honoured}
    assert "OCX_OFFLINE" in session_only
    calls = tmp_path / "calls.log"
    pin = fakes.write_script(tmp_path / "pin" / "ocx", bootstrap.TESTED_OCX, calls=calls)
    quiet = {"PATH": "", "OCX_BINARY_PIN": str(pin)}
    noisy = {**quiet, **dict.fromkeys(session_only, "1"), "OCX_AUTH_docker_io_TOKEN": "secret"}
    before = dict(os.environ)

    outcomes = []
    for snapshot in (quiet, noisy):
        calls.write_text("")
        resolved = fakes.options(tmp_path / "cache", snapshot).resolve()
        found = bootstrap.discover(fakes.options(tmp_path / "cache", snapshot))
        installed = bootstrap.ensure(fakes.options(tmp_path / "cache", snapshot))
        outcomes.append(
            (
                (resolved.version, resolved.dist_url, resolved.mirror_url, resolved.ca_bundle, resolved.force),
                (found.source, found.version, installed.source, installed.version),
                calls.read_text().splitlines(),
            )
        )

    assert outcomes[0] == outcomes[1]
    assert dict(os.environ) == before
