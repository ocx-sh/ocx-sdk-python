"""Every spawn case: the child environment the SDK builds for the binary it runs."""

from __future__ import annotations

from typing import Any

import pytest
from _corpus import compared, spawn_cases

from ocx_sdk._generated.spawn import child_environment

FLOOR = 8


def test_child_environment_matches_the_case(spawn_case: dict[str, Any]) -> None:
    parent = [(k, v) for k, v in spawn_case["parent"]]
    caller = [(k, v) for k, v in spawn_case["caller"]]
    child = [(k, v) for k, v in spawn_case["child"]]
    got = child_environment(parent, caller, str(spawn_case["binary"]))
    assert compared(got) == compared(child)


def test_spawn_case_count_meets_the_floor() -> None:
    assert len(spawn_cases()) >= FLOOR


@pytest.mark.parametrize(("platform", "folded"), [("win32", True), ("linux", False)])
def test_key_comparison_folds_letter_case_only_on_windows(
    monkeypatch: pytest.MonkeyPatch, platform: str, folded: bool
) -> None:
    monkeypatch.setattr("sys.platform", platform)
    upper, lower = [("PATH", "x")], [("path", "x")]
    assert (compared(upper) == compared(lower)) is folded
