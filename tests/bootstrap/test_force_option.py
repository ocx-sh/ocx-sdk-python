"""`Options.force` resolves as the explicit value, then `OCX_INSTALL_FORCE`, then false."""

from __future__ import annotations

import pytest

from ocx_sdk.bootstrap import Options


@pytest.mark.parametrize(
    ("explicit", "variable", "expected"),
    [
        pytest.param(False, "1", False, id="explicit-false-beats-env-true"),
        pytest.param(True, "0", True, id="explicit-true-beats-env-false"),
        pytest.param(None, "1", True, id="unset-follows-env-true"),
        pytest.param(None, "0", False, id="unset-follows-env-false"),
        pytest.param(None, None, False, id="unset-without-env-is-false"),
        pytest.param(True, None, True, id="explicit-true-without-env"),
    ],
)
def test_force_resolves_explicit_then_environment_then_default(
    explicit: bool | None, variable: str | None, expected: bool
) -> None:
    environment = {} if variable is None else {"OCX_INSTALL_FORCE": variable}

    assert Options(force=explicit, environment=environment).resolve().force is expected


def test_force_defaults_to_unset() -> None:
    assert Options().force is None
