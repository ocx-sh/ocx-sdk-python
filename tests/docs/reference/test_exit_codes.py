# doc: ref-exit-codes
"""The exit-code page lists every `ExitCode` member with its number, category and error class."""

from __future__ import annotations

from _tables import page_rows

from ocx_sdk._generated import exit as generated_exit
from ocx_sdk.types import ErrorCategory, ExitCode

NO_CLASS = "none"


def page_by_member() -> dict[str, list[str]]:
    rows = page_rows("exit-codes.md")
    by_member = {row[0]: row for row in rows}
    assert len(by_member) == len(rows), "an exit code appears on two rows"
    return by_member


def expected_row(code: ExitCode) -> list[str]:
    category = generated_exit._CATEGORIES[code]
    assert isinstance(category, ErrorCategory)
    error_class = generated_exit._CLASSES.get(code)
    return [
        f"ExitCode.{code.name}",
        str(code.value),
        f"ErrorCategory.{category.name}",
        error_class.__name__ if error_class else NO_CLASS,
    ]


def test_rows_equal_exit_code_members() -> None:
    assert set(page_by_member()) == {f"ExitCode.{code.name}" for code in ExitCode}


def test_number_category_and_class_match_generated_table() -> None:
    page = page_by_member()
    for code in ExitCode:
        assert page[f"ExitCode.{code.name}"] == expected_row(code)


def test_rows_run_in_exit_code_order() -> None:
    numbers = [int(row[1]) for row in page_rows("exit-codes.md")]
    assert numbers == sorted(numbers)
