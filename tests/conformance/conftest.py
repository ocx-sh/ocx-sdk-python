"""The corpus root and the case lists the conformance tests are parametrized over."""

from __future__ import annotations

from pathlib import Path

import pytest
from _corpus import case_names, corpus_root, spawn_cases

_collected = {"cases": 0}


@pytest.fixture(scope="session")
def corpus() -> Path:
    return corpus_root()


def pytest_generate_tests(metafunc: pytest.Metafunc) -> None:
    # An empty parametrization would skip silently; a run that selects no case has to fail.
    if "case" in metafunc.fixturenames:
        names = case_names()
        if not names:
            raise pytest.UsageError(f"no conformance case under {corpus_root()}")
        metafunc.parametrize("case", names)
    if "spawn_case" in metafunc.fixturenames:
        cases = spawn_cases()
        if not cases:
            raise pytest.UsageError(f"no spawn case in {corpus_root()}")
        metafunc.parametrize("spawn_case", cases, ids=[str(c["name"]) for c in cases])


def _is_case(item: pytest.Item) -> bool:
    return bool({"case", "spawn_case"} & set(getattr(item, "fixturenames", ())))


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    _collected["cases"] = sum(_is_case(item) for item in items)


@pytest.hookimpl(trylast=True)
def pytest_collection_finish(session: pytest.Session) -> None:
    # `-k` or a node id can deselect every case while the run stays green.
    if _collected["cases"] and not any(_is_case(item) for item in session.items):
        raise pytest.UsageError("the selection leaves no conformance case to run")
