# doc: ref-environment
"""The environment page lists every public `ocx` variable with its value kind and secret flag."""

from __future__ import annotations

from _tables import page_rows

from ocx_sdk import env


def page_by_name() -> dict[str, list[str]]:
    rows = page_rows("environment.md")
    by_name = {row[0]: row for row in rows}
    assert len(by_name) == len(rows), "a variable appears on two rows"
    return by_name


def test_rows_equal_public_names() -> None:
    assert set(page_by_name()) == {var.name for var in env.PUBLIC}


def test_value_kind_and_secret_flag_match() -> None:
    page = page_by_name()
    assert {name: (row[1], row[2]) for name, row in page.items()} == {
        var.name: (var.value, "yes" if var.secret else "no") for var in env.PUBLIC
    }


def test_secret_flag_agrees_with_is_secret() -> None:
    for name, row in page_by_name().items():
        concrete = name.replace("{REGISTRY}", "EXAMPLE")
        assert env.is_secret(concrete) is (row[2] == "yes"), name
