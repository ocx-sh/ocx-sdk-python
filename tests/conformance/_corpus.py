"""Shared reading of the corpus for the conformance tests."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

VENDORED = Path(__file__).resolve().parent
SPAWN_CASES = "spawn/cases.json"
EXPECT_KEYS = frozenset({"root", "exit_code", "decode", "error", "outcome", "unknown", "fields", "absent"})


def corpus_root() -> Path:
    """`$SDKGEN_CORPUS` when set, else the vendored copy beside this file."""
    return Path(os.environ.get("SDKGEN_CORPUS") or VENDORED)


def case_names() -> list[str]:
    """Every directory holding an `instance.json` or an `expect.json`, so a half-vendored case fails."""
    return sorted(
        p.name for p in corpus_root().iterdir() if (p / "instance.json").is_file() or (p / "expect.json").is_file()
    )


def spawn_cases() -> list[dict[str, Any]]:
    return json.loads((corpus_root() / SPAWN_CASES).read_text(encoding="utf-8"))["cases"]


def compared(pairs: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Pairs sorted for an order-free compare; Windows ignores the letter case of a name, so keys fold there."""
    return sorted((k.lower() if sys.platform == "win32" else k, v) for k, v in pairs)
