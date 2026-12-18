"""`registry_slug` against the shared slug pairs."""

import json
from pathlib import Path

import pytest

from ocx_sdk import env
from ocx_sdk._generated import Ocx
from ocx_sdk.session import Session, registry_slug

_PAIRS = json.loads((Path(__file__).parent.parent / "fixtures" / "slug" / "pairs.json").read_text(encoding="utf-8"))
_CASES = [(group, text, slug) for group, pairs in _PAIRS.items() for text, slug in pairs.items()]


@pytest.mark.parametrize(("group", "text", "slug"), _CASES, ids=[f"{g}:{t!r}" for g, t, _ in _CASES])
def test_registry_slug_matches_the_shared_pairs(group: str, text: str, slug: str) -> None:
    assert registry_slug(text) == slug


def test_registry_slug_keeps_case() -> None:
    assert registry_slug("Docker.IO") == "Docker_IO"


def test_registry_slug_replaces_each_non_ascii_character_one_for_one() -> None:
    assert registry_slug("a\u00e9\u4e2db") == "a__b"


def test_fill_with_the_slug_names_the_auth_variable() -> None:
    assert env.OCX_AUTH_REGISTRY_TOKEN.fill(registry_slug("ghcr.io")).name == "OCX_AUTH_ghcr_io_TOKEN"


def test_slug_named_secret_is_redacted_in_session_and_applied_ocx(tmp_path: Path) -> None:
    binary = tmp_path / "ocx"
    binary.write_bytes(b"")
    session = Session().secret(env.OCX_AUTH_REGISTRY_TOKEN.fill(registry_slug("ghcr.io")), "tok")
    for shown in (repr(session), repr(session.apply(Ocx(binary)))):
        assert "OCX_AUTH_ghcr_io_TOKEN" in shown
        assert "<redacted>" in shown
        assert "tok'" not in shown
