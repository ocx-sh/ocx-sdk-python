"""Shared table reader for the bound reference-page tests (C-009)."""

from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
DELIMITER = re.compile(r"^\|(\s*:?-+:?\s*\|)+\s*$")


def page_rows(name: str) -> list[list[str]]:
    """Body rows of every table on `docs/reference/<name>`, cells stripped of backticks."""
    lines = (REPO / "docs" / "reference" / name).read_text(encoding="utf-8").splitlines()
    rows: list[list[str]] = []
    for i, line in enumerate(lines):
        if not DELIMITER.match(line) or i == 0:
            continue
        for body in lines[i + 1 :]:
            if not body.startswith("|"):
                break
            cells = [c.strip().replace("`", "") for c in body.strip().strip("|").split("|")]
            rows.append(cells)
    return rows
