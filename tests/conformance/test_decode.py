"""Every corpus case decodes to what its `expect.json` says."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from _corpus import EXPECT_KEYS, case_names

from ocx_sdk import types
from ocx_sdk._generated import (
    CommandError,
    ContractMismatchError,
    Failed,
    Raw,
    Success,
)
from ocx_sdk._generated import exit as exit_codes
from ocx_sdk.contract import decode_root

FLOOR = 35


MISSING = object()


def pointer(document: Any, path: str) -> Any:
    """RFC 6901 lookup; `MISSING` when the path leads nowhere."""
    for token in path.split("/")[1:]:
        token = token.replace("~1", "/").replace("~0", "~")
        try:
            document = document[int(token)] if isinstance(document, list) else document[token]
        except (KeyError, IndexError):
            return MISSING
    return document


def exit_code(number: int) -> types.ExitCode | types.Unknown[int]:
    try:
        return types.ExitCode(number)
    except ValueError:
        return types.Unknown(value=number)


def test_case_count_meets_the_floor() -> None:
    assert len(case_names()) >= FLOOR


def test_case_decodes_to_its_expectation(case: str, corpus: Path) -> None:
    stdout = (corpus / case / "instance.json").read_bytes()
    expect = json.loads((corpus / case / "expect.json").read_text(encoding="utf-8"))
    document = json.loads(stdout)
    assert set(expect) <= EXPECT_KEYS
    code = exit_code(expect["exit_code"])
    # Any report root serves to ask the question: an error document is raised, never decoded as the root.
    root = types.About if expect["root"] == "ErrorDocument" else getattr(types, expect["root"])
    raw = Raw(exit_code=code, stdout=stdout, stderr=b"", command="conformance")

    if expect["decode"] == "refused":
        assert expect["error"] == "contract_mismatch"
        with pytest.raises(ContractMismatchError, match="contract version"):
            decode_root(expect["root"], document)
        with pytest.raises(ContractMismatchError, match="contract version"):
            raw.outcome(root)
        return

    assert expect["decode"] == "ok"
    decoded = decode_root(expect["root"], document)
    assert decoded is not None
    assert decoded.unknowns() == expect["unknown"]
    emitted = decoded.to_json()
    for path, value in expect.get("fields", {}).items():
        assert pointer(emitted, path) == value
    for path in expect.get("absent", []):
        assert pointer(emitted, path) is MISSING

    match expect["outcome"]:
        case "success":
            assert raw.outcome(root) == Success(report=decoded)
        case "failed_with_report":
            assert raw.outcome(root) == Failed(report=decoded, exit_code=code)
        case "error_document":
            with pytest.raises(CommandError, match=f"failed with exit code {code.value}") as raised:
                raw.outcome(root)
            error = raised.value
            assert type(error) is exit_codes.error_class(code)
            assert error.exit_code == code
            body = document["error"]
            # An unregistered slug is kept verbatim, a registered one is the enum member.
            for field, attribute, enum in (
                ("kind", "category", types.ErrorCategory),
                ("detail", "detail", types.ErrorDetail),
            ):
                slug = body.get(field)
                known = f"/error/{field}" not in expect["unknown"]
                want = None if slug is None else enum(slug) if known else types.Unknown(value=slug)
                assert getattr(error, attribute) == want
        case other:
            pytest.fail(f"unknown outcome {other!r}")


def test_a_registered_exit_code_raises_its_own_error_class(corpus: Path) -> None:
    stdout = (corpus / "captured_error_not_found" / "instance.json").read_bytes()
    raw = Raw(exit_code=types.ExitCode.NOT_FOUND, stdout=stdout, stderr=b"", command="package receipt")
    with pytest.raises(exit_codes.NotFoundError, match="failed with exit code 79"):
        raw.outcome(types.About)
