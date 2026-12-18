"""Fold the rows `ocx env` reports onto a base environment, as `ocx exec` does for its child."""

from __future__ import annotations

import sys
from collections.abc import Iterable, Mapping, Sequence
from typing import Final

from ocx_sdk.types import EnvEntry, ModifierKind

__all__ = ["ComposeError", "compose"]

# Windows folds env keys and path elements the way upstream `ocx exec` does there.
_WINDOWS: Final = sys.platform == "win32"
# `ocx_package/src/metadata/env/list.rs:8` (DEFAULT_SEPARATOR).
_DEFAULT_LIST_SEPARATOR: Final = " "
_ASCII_UPPER: Final = str.maketrans("abcdefghijklmnopqrstuvwxyz", "ABCDEFGHIJKLMNOPQRSTUVWXYZ")
_ASCII_LOWER_AND_BACKSLASH: Final = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ/", "abcdefghijklmnopqrstuvwxyz\\")
_UNUSABLE_SEPARATOR_CHARS: Final = "=\n\r"


class ComposeError(ValueError):
    """The rows cannot be folded: an unsupported kind, conflicting separators or an unusable one."""


def compose(entries: Iterable[EnvEntry], base: Mapping[str, str]) -> dict[str, str]:
    """Apply `entries` in order onto a copy of `base`.

    A `path` row prepends, moving an equal segment to the front. A `list` row
    appends with its separator, moving an equal item to the back. A `constant`
    row replaces. The wire has no `default` row kind: ocx reports a default
    declaration as `constant`.

    Args:
        entries: The rows in application order.
        base: The environment the rows layer onto. Never mutated.

    Returns:
        The composed environment.

    Raises:
        ComposeError: A row has another kind, one key's list rows spell
            different separators, a separator is empty or holds `=`, a newline or
            a carriage return, or a list value starts or ends with its separator.
    """
    return _compose(list(entries), base, _WINDOWS)


def _fold_key(key: str, windows: bool) -> str:
    """Return the key as upstream stores it: ASCII-uppercased on Windows, exact elsewhere.

    The result keeps this spelling for every key, base keys included
    (`ocx_config/src/env.rs`, `EnvKey::new`).
    """
    return key.translate(_ASCII_UPPER) if windows else key


def _compose(rows: Sequence[EnvEntry], base: Mapping[str, str], windows: bool) -> dict[str, str]:
    separators = _reconcile_separators(rows, windows)
    merged = {_fold_key(key, windows): value for key, value in base.items()}
    for row in rows:
        key = _fold_key(row.key, windows)
        match row.kind:
            case ModifierKind.PATH:
                current = merged.get(key)
                merged[key] = row.value if current is None else _move_to_front(current, row.value, windows)
            case ModifierKind.LIST:
                if not row.value:
                    continue  # An empty contribution must not bring a variable into existence.
                separator = separators.get(key, _DEFAULT_LIST_SEPARATOR)
                merged[key] = _append_unique(merged.get(key, ""), row.value, separator)
            case ModifierKind.CONSTANT:
                merged[key] = row.value
            case _:
                kind = row.kind.value
                raise ComposeError(
                    f"env var {row.key!r} has row kind {kind!r}, which compose cannot apply. "
                    "Use a row of kind 'path', 'constant' or 'list'."
                )
    return merged


def _reconcile_separators(rows: Sequence[EnvEntry], windows: bool) -> dict[str, str]:
    """Return the separator each list key folds with: the first one spelled, inherited by later rows.

    A conforming binary already reconciles and checks these before it writes
    `ocx env` rows (`ocx_cli/src/command/env.rs:176`), so this guards rows built
    by hand.
    """
    settled: dict[str, str] = {}
    for row in rows:
        if row.kind is not ModifierKind.LIST or row.separator is None:
            continue
        # `list.rs:51` (separator_is_valid).
        if not row.separator or any(char in row.separator for char in _UNUSABLE_SEPARATOR_CHARS):
            raise ComposeError(
                f"env var {row.key!r} declares a list separator {row.separator!r} ocx cannot fold "
                "with: it must be non-empty and free of '=', newline and carriage return."
            )
        first = settled.setdefault(_fold_key(row.key, windows), row.separator)
        if first != row.separator:
            raise ComposeError(
                f"env var {row.key!r} is contributed as a list with conflicting separators "
                f"{first!r} and {row.separator!r}; every row of one key must spell the same separator."
            )
    for row in rows:
        if row.kind is not ModifierKind.LIST:
            continue
        separator = settled.get(_fold_key(row.key, windows), _DEFAULT_LIST_SEPARATOR)
        # `list.rs:60` (is_separator_edged).
        if row.value.startswith(separator) or row.value.endswith(separator):
            raise ComposeError(
                f"env var {row.key!r} contributes {row.value!r}, which starts or ends with the "
                f"separator {separator!r} it folds with. Trim the value."
            )
    return settled


def _element_form(element: str, windows: bool) -> str:
    """Return the form `_move_to_front` compares.

    On Windows: one `"` pair stripped, ASCII case folded, `/` read as a backslash.

    Ports `path_element_eq` and `strip_one_quote_pair` (`ocx_launch/src/lib.rs`).
    """
    if not windows:
        return element
    if len(element) >= 2 and element[0] == element[-1] == '"':
        element = element[1:-1]
    return element.translate(_ASCII_LOWER_AND_BACKSLASH)


def _split_windows_paths(existing: str) -> list[str]:
    """Split like Rust's Windows `std::env::split_paths`: `;` splits outside quotes, every `"` is dropped."""
    segments = [""]
    quoted = False
    for char in existing:
        if char == '"':
            quoted = not quoted
        elif char == ";" and not quoted:
            segments.append("")
        else:
            segments[-1] += char
    return segments


def _move_to_front(existing: str, value: str, windows: bool) -> str:
    """Return `existing` with `value` first and earlier occurrences and empty segments dropped.

    `value` is written as given; only the comparison folds. An empty `value` is not prepended.

    On Windows the survivors are split and re-joined like `std::env::split_paths` and
    `join_paths` (`ocx_launch/src/lib.rs:207-214`, `192-205`): a survivor holding `;` is
    re-quoted, so the next split does not yield a relative segment. Every `"` is gone after
    the split, so upstream's bare-join fallback for a `"`-bearing survivor never runs.
    """
    target = _element_form(value, windows)
    pathsep = ";" if windows else ":"
    segments = _split_windows_paths(existing) if windows else existing.split(pathsep)
    survivors = [s for s in segments if s and _element_form(s, windows) != target]
    if windows:
        survivors = [f'"{s}"' if ";" in s else s for s in survivors]
    return pathsep.join([value, *survivors] if value else survivors)


def _append_unique(existing: str, value: str, separator: str) -> str:
    """Return `existing` with `value` last and every earlier occurrence dropped."""
    wrapped = f"{separator}{existing}{separator}"
    occurrence = f"{separator}{value}{separator}"
    while occurrence in wrapped:
        wrapped = wrapped.replace(occurrence, separator)
    survivors = wrapped[len(separator) : -len(separator)]
    return f"{survivors}{separator}{value}" if survivors else value
