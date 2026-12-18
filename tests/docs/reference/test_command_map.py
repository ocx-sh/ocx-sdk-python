# doc: ref-command-map
"""The command map page lists every `ocx` command with the right method, result type and tier."""

from __future__ import annotations

import typing

import pytest
from _tables import page_rows

from ocx_sdk import Ocx, Outcome, Raw, contract

TIERS = {"typed", "outcome", "raw", "passthrough"}


def method_name(command: str) -> str:
    name = command.replace(" ", "_")
    return "import_" if name == "import" else name


def result_name(annotation: object) -> str:
    if annotation is None or annotation is type(None):
        return "None"
    if typing.get_origin(annotation) is Outcome:
        (inner,) = typing.get_args(annotation)
        return f"Outcome[{inner.__name__}]"
    return annotation.__name__  # type: ignore[attr-defined]


def tier_of(command: str, annotation: object) -> str:
    if command in contract.PASSTHROUGH:
        return "passthrough"
    if typing.get_origin(annotation) is Outcome:
        return "outcome"
    return "raw" if annotation is Raw else "typed"


def page_by_command() -> dict[str, list[str]]:
    rows = [row for row in page_rows("command-map.md") if row[0].startswith("ocx ")]
    by_command = {row[0].removeprefix("ocx ").strip(): row for row in rows}
    assert len(by_command) == len(rows), "a command appears on two rows"
    return by_command


def test_commands_equal_contract() -> None:
    assert set(page_by_command()) == set(contract.COMMANDS)


@pytest.mark.parametrize("command", sorted(contract.COMMANDS))
def test_row_matches_generated_method(command: str) -> None:
    row = page_by_command()[command]
    method = getattr(Ocx, method_name(command))
    annotation = typing.get_type_hints(method)["return"]
    assert row[1:] == [
        f"Ocx.{method_name(command)}",
        result_name(annotation),
        tier_of(command, annotation),
    ]
    assert row[3] in TIERS


def test_tier_derivation_covers_the_enum() -> None:
    tiers = {tier_of(c, typing.get_type_hints(getattr(Ocx, method_name(c)))["return"]) for c in contract.COMMANDS}
    assert tiers == TIERS
