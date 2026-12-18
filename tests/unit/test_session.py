"""A `Session` over the generated `env` names: what it hands to the `Ocx`, in which order, and what `repr` hides."""

from pathlib import Path

import pytest

from ocx_sdk import env
from ocx_sdk._generated import Ocx
from ocx_sdk.session import Session


@pytest.fixture
def ocx(tmp_path: Path) -> Ocx:
    binary = tmp_path / "ocx"
    binary.write_bytes(b"")
    return Ocx(binary)


def test_session_names_are_public_env_vars(ocx: Ocx) -> None:
    public = {var.name for var in env.PUBLIC}
    for name in [env.OCX_OFFLINE, env.OCX_FROZEN, env.OCX_HOME, env.OCX_IDENTITY_TOKEN, env.OCX_BINARY_PIN]:
        assert name.name in public
        assert name.name in repr(Session().var(name, "x").apply(ocx))
    filled = env.OCX_AUTH_REGISTRY_TOKEN.fill("docker_io")
    assert filled.name == "OCX_AUTH_docker_io_TOKEN"
    assert env.OCX_AUTH_REGISTRY_TOKEN.pattern in public


def test_session_apply_sets_offline_and_frozen(ocx: Ocx) -> None:
    shown = repr(Session().var(env.OCX_OFFLINE, "1").var(env.OCX_FROZEN, "1").apply(ocx))
    assert "('OCX_OFFLINE', '1'), ('OCX_FROZEN', '1')" in shown


def test_session_apply_keeps_insertion_order(ocx: Ocx) -> None:
    session = Session().var(env.OCX_HOME, "/a").var(env.OCX_OFFLINE, "1").var(env.OCX_FROZEN, "1")
    shown = repr(session.apply(ocx))
    positions = [shown.index(name) for name in ("OCX_HOME", "OCX_OFFLINE", "OCX_FROZEN")]
    assert positions == sorted(positions)


def test_session_later_pair_for_the_same_name_replaces_the_earlier_one(ocx: Ocx) -> None:
    shown = repr(Session().var(env.OCX_OFFLINE, "1").var(env.OCX_OFFLINE, "0").apply(ocx))
    assert "('OCX_OFFLINE', '0')" in shown
    assert shown.count("OCX_OFFLINE") == 1


def test_session_with_env_after_apply_replaces_the_session_value(ocx: Ocx) -> None:
    shown = repr(Session().var(env.OCX_OFFLINE, "1").apply(ocx).with_env("OCX_OFFLINE", "0"))
    assert "('OCX_OFFLINE', '0')" in shown
    assert shown.count("OCX_OFFLINE") == 1


def test_session_with_env_after_a_secret_pair_shows_the_new_value(ocx: Ocx) -> None:
    shown = repr(Session().secret(env.OCX_OFFLINE, "hunter2").apply(ocx).with_env("OCX_OFFLINE", "0"))
    assert "('OCX_OFFLINE', '0')" in shown
    assert "hunter2" not in shown


def test_session_apply_passes_values_unchanged(ocx: Ocx) -> None:
    text = "  a b=c;d  "
    assert repr(text) in repr(Session().var(env.OCX_HOME, text).apply(ocx))


def test_session_apply_leaves_the_session_reusable(ocx: Ocx) -> None:
    session = Session().var(env.OCX_OFFLINE, "1")
    assert repr(session.apply(ocx)) == repr(session.apply(ocx))


def test_session_secret_is_hidden_in_the_session_repr() -> None:
    shown = repr(Session().secret(env.OCX_OFFLINE, "hunter2"))
    assert "hunter2" not in shown
    assert "<redacted>" in shown
    assert "OCX_OFFLINE" in shown


def test_session_secret_is_hidden_in_the_applied_ocx_repr_under_an_ordinary_name(ocx: Ocx) -> None:
    shown = repr(Session().secret(env.OCX_OFFLINE, "hunter2").apply(ocx))
    assert "hunter2" not in shown
    assert "OCX_OFFLINE" in shown
    assert "<redacted>" in shown


def test_session_secret_is_hidden_in_the_applied_ocx_repr_under_a_registered_secret_name(ocx: Ocx) -> None:
    shown = repr(Session().secret(env.OCX_IDENTITY_TOKEN, "hunter2").apply(ocx))
    assert "hunter2" not in shown
    assert "OCX_IDENTITY_TOKEN" in shown


def test_session_plain_pair_stays_visible_in_the_applied_ocx_repr(ocx: Ocx) -> None:
    assert "('OCX_OFFLINE', 'visible')" in repr(Session().var(env.OCX_OFFLINE, "visible").apply(ocx))


def test_session_repr_redacts_secret_names_written_by_var() -> None:
    session = (
        Session()
        .var(env.OCX_IDENTITY_TOKEN, "tok-1")
        .var(env.OCX_AUTH_REGISTRY_TOKEN.fill("docker_io"), "tok-2")
        .var(env.OCX_OFFLINE, "visible")
    )
    shown = repr(session)
    assert "tok-1" not in shown
    assert "tok-2" not in shown
    assert "OCX_IDENTITY_TOKEN" in shown
    assert "OCX_AUTH_docker_io_TOKEN" in shown
    assert "visible" in shown


def test_session_secret_after_var_for_the_same_name_is_redacted() -> None:
    shown = repr(Session().var(env.OCX_OFFLINE, "plain").secret(env.OCX_OFFLINE, "hunter2"))
    assert "hunter2" not in shown
    assert "plain" not in shown


def test_session_repeated_name_moves_to_the_end_with_the_last_value(ocx: Ocx) -> None:
    session = Session().var(env.OCX_HOME, "1").var(env.OCX_OFFLINE, "2").var(env.OCX_HOME, "3")
    for shown in (repr(session), repr(session.apply(ocx))):
        assert shown.index("OCX_OFFLINE") < shown.index("OCX_HOME")
        assert shown.count("OCX_HOME") == 1
        assert "('OCX_HOME', '3')" in shown


def test_session_var_after_secret_for_the_same_name_shows_the_new_value() -> None:
    assert "('OCX_OFFLINE', 'y')" in repr(Session().secret(env.OCX_OFFLINE, "x").var(env.OCX_OFFLINE, "y"))
