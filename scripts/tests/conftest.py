"""Fail the run when a collected test file yields no tests: it would pass the gate unseen."""

import pytest

_modules: set[str] = set()
_with_items: set[str] = set()


def pytest_collectreport(report: pytest.CollectReport) -> None:
    if report.nodeid.endswith(".py") and "test_" in report.nodeid.rsplit("/", 1)[-1]:
        _modules.add(report.nodeid)


def pytest_itemcollected(item: pytest.Item) -> None:
    _with_items.add(item.nodeid.split("::", 1)[0])


def pytest_collection_finish(session: pytest.Session) -> None:
    empty = sorted(_modules - _with_items)
    if empty:
        raise pytest.UsageError(f"test files that collect zero tests (wrong style or runner?): {', '.join(empty)}")
