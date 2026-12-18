"""Session configuration over the public `OCX_*` names, applied to an `Ocx` as environment."""

import re
from typing import Self

from ocx_sdk import env
from ocx_sdk._generated import Ocx
from ocx_sdk.env import EnvName

__all__ = ["Session", "registry_slug"]


def registry_slug(registry: str) -> str:
    """Each character outside `[A-Za-z0-9]` becomes `_`, as `ocx` spells a registry inside `OCX_AUTH_<registry>_*`."""
    return re.sub(r"[^a-zA-Z0-9]", "_", registry)


class Session:
    """Typed session variables for one `Ocx`; values pass through unparsed.

    One pair per name. A later write replaces the earlier one whole, so `var` after `secret` on one name
    drops the secret mark.
    """

    def __init__(self) -> None:
        self._pairs: list[tuple[str, str, bool]] = []

    def var(self, name: EnvName, value: str) -> Self:
        """Records a variable; `repr` hides its value only when `name` is a secret public variable."""
        return self._set(name, value, False)

    def secret(self, name: EnvName, value: str) -> Self:
        """Records a variable whose value `repr` hides under any name."""
        return self._set(name, value, True)

    def _set(self, name: EnvName, value: str, secret: bool) -> Self:
        self._pairs = [pair for pair in self._pairs if pair[0] != name.name]
        self._pairs.append((name.name, value, secret))
        return self

    def apply(self, ocx: Ocx) -> Ocx:
        """Sets every pair on `ocx` in order.

        One pair per name: a later write replaces the earlier and moves it to the end, so the last write wins.
        """
        for name, value, secret in self._pairs:
            ocx = ocx.with_secret_env(name, value) if secret else ocx.with_env(name, value)
        return ocx

    def __repr__(self) -> str:
        shown = [(n, "<redacted>" if secret or env.is_secret(n) else v) for n, v, secret in self._pairs]
        return f"Session(environment={shown!r})"
