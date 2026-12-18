"""`envmodel.compose` against the rows and results captured from `ocx exec -- env`."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import pytest

from ocx_sdk.envmodel import ComposeError, _compose, compose
from ocx_sdk.types import EnvEntry

CASES = json.loads((Path(__file__).parents[1] / "fixtures/envmodel/cases.json").read_text())["cases"]

# ocx reports a default declaration as a constant row, so these cases cannot reproduce the captured result.
DEFAULT_AS_CONSTANT = {"default-set"}


def _params() -> list:
    params = []
    for case in CASES:
        marks = []
        if case["name"] in DEFAULT_AS_CONSTANT:
            marks.append(
                pytest.mark.xfail(
                    raises=AssertionError,
                    strict=True,
                    reason=f"{case['name']}: ocx env reports a default declaration as a constant row; upstream finding",
                )
            )
        params.append(pytest.param(case, id=case["name"], marks=marks))
    return params


def _rows(*rows: Any) -> list[EnvEntry]:
    return [EnvEntry.from_json(row) for row in rows]


@pytest.mark.parametrize("case", _params())
def test_every_captured_case_matches_ocx_exec(case: dict) -> None:
    # The cases were captured from `ocx exec -- env` on Linux, so they hold on the non-Windows branch on any host.
    result = _compose(_rows(*case["rows"]), case["base"], windows=False)
    for key in case["result"]:
        assert key in result
    assert {key: result[key] for key in case["result"]} == case["result"]


def _path(*segments: str) -> str:
    return os.pathsep.join(segments)


def test_path_empty_segments_are_dropped() -> None:
    rows = _rows({"key": "P", "value": "/a", "kind": "path"})
    assert compose(rows, {"P": _path("", "/a", "", "/b", "/a")}) == {"P": _path("/a", "/b")}


def test_list_on_absent_key_gives_the_bare_value() -> None:
    rows = _rows({"key": "L", "value": "b", "kind": "list", "separator": ","})
    assert compose(rows, {}) == {"L": "b"}


def test_multi_character_separator() -> None:
    rows = _rows({"key": "L", "value": "a", "kind": "list", "separator": ", "})
    assert compose(rows, {"L": "a, x, a"}) == {"L": "x, a"}


def test_windows_folds_keys_to_ascii_upper_and_merges_them() -> None:
    rows = _rows({"key": "PATH", "value": "C:/a", "kind": "path"})
    assert _compose(rows, {"Path": "C:/b"}, windows=True) == {"PATH": "C:/a;C:/b"}
    assert _compose(rows, {"Path": "C:/b"}, windows=False) == {"Path": "C:/b", "PATH": "C:/a"}


def test_windows_path_elements_compare_folded_slash_and_quote_stripped() -> None:
    rows = _rows({"key": "P", "value": "/Prog Files/Bin", "kind": "path"})
    segments = ('"\\prog files\\bin"', "\\x")
    assert _compose(rows, {"P": ";".join(segments)}, windows=True) == {"P": "/Prog Files/Bin;\\x"}
    exact = _compose(rows, {"P": ":".join(segments)}, windows=False)["P"]
    assert exact == ":".join(("/Prog Files/Bin", *segments))


def test_windows_strips_only_one_quote_pair_and_ignores_a_lone_quote() -> None:
    rows = _rows({"key": "P", "value": '""a""', "kind": "path"})
    assert _compose(rows, {"P": '"a"'}, windows=True)["P"] == '""a"";a'
    rows = _rows({"key": "P", "value": '"', "kind": "path"})
    assert _compose(rows, {"P": '"'}, windows=True)["P"] == '"'


def test_windows_folds_list_separator_keys() -> None:
    rows = _rows(
        {"key": "l", "value": "b", "kind": "list", "separator": ","},
        {"key": "L", "value": "c", "kind": "list"},
    )
    assert _compose(rows, {"L": "a"}, windows=True) == {"L": "a,b,c"}


def test_base_is_not_mutated_and_untouched_keys_stay() -> None:
    base = {"A": "1"}
    result = compose(_rows({"key": "B", "value": "2", "kind": "constant"}), base)
    assert result == {"A": "1", "B": "2"}
    assert base == {"A": "1"}


def test_path_row_on_unset_key_sets_it_and_drops_empty_value() -> None:
    rows = _rows({"key": "P", "value": "/a", "kind": "path"}, {"key": "Q", "value": "", "kind": "path"})
    assert compose(rows, {"Q": "/x"}) == {"P": "/a", "Q": "/x"}


def test_empty_list_value_does_not_create_the_key() -> None:
    rows = _rows({"key": "L", "value": "", "kind": "list", "separator": ","})
    assert compose(rows, {}) == {}


def test_list_without_separator_folds_with_space() -> None:
    rows = _rows({"key": "L", "value": "b", "kind": "list"})
    assert compose(rows, {"L": "a"}) == {"L": "a b"}


def test_list_dedup_collapses_every_occurrence() -> None:
    rows = _rows({"key": "L", "value": "a", "kind": "list", "separator": ","})
    assert compose(rows, {"L": "a,x,a"}) == {"L": "x,a"}
    assert compose(rows, {"L": "a,a"}) == {"L": "a"}


def test_later_list_row_inherits_the_established_separator() -> None:
    rows = _rows(
        {"key": "L", "value": "b", "kind": "list", "separator": ","},
        {"key": "L", "value": "c", "kind": "list"},
    )
    assert compose(rows, {"L": "a"}) == {"L": "a,b,c"}


def test_unknown_kind_raises_compose_error() -> None:
    with pytest.raises(ComposeError, match=r"K.*mystery"):
        compose(_rows({"key": "K", "value": "v", "kind": "mystery"}), {})


def test_default_kind_raises_compose_error() -> None:
    with pytest.raises(ComposeError, match=r"K.*default"):
        compose(_rows({"key": "K", "value": "v", "kind": "default"}), {})


def test_separator_conflict_raises_compose_error() -> None:
    rows = _rows(
        {"key": "L", "value": "a", "kind": "list", "separator": ","},
        {"key": "L", "value": "b", "kind": "list", "separator": ":"},
    )
    with pytest.raises(ComposeError, match=r"'L'.*conflicting"):
        compose(rows, {})


@pytest.mark.parametrize("separator", ["", "=", "a\nb", "\r"])
def test_invalid_separator_raises_compose_error(separator: str) -> None:
    rows = _rows({"key": "L", "value": "a", "kind": "list", "separator": separator})
    with pytest.raises(ComposeError, match=r"'L'"):
        compose(rows, {})


@pytest.mark.parametrize(
    "rows",
    [
        [{"key": "L", "value": ",a", "kind": "list", "separator": ","}],
        [{"key": "L", "value": "a,", "kind": "list", "separator": ","}],
        [{"key": "L", "value": " a", "kind": "list"}],
        [
            {"key": "L", "value": "b", "kind": "list", "separator": ","},
            {"key": "L", "value": ",c", "kind": "list"},
        ],
    ],
    ids=["leading", "trailing", "default-space", "inherited"],
)
def test_value_edged_by_its_separator_raises_compose_error(rows: list[dict[str, str]]) -> None:
    with pytest.raises(ComposeError, match=r"'L'"):
        compose(_rows(*rows), {})


def test_windows_requotes_a_survivor_holding_the_path_separator() -> None:
    rows = _rows({"key": "P", "value": "C:\\new", "kind": "path"})
    assert _compose(rows, {"P": 'C:\\a;b";"c;d;C:\\new;e'}, windows=True) == {"P": 'C:\\new;C:\\a;"b;c";d;e'}
