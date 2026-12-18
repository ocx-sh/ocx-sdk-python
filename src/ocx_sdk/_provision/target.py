"""The release target of this host, and the gnullvm-to-msvc stand-in."""

from __future__ import annotations

import platform
from typing import Final

from .errors import ManifestError

RELEASE_TARGETS: Final = {
    ("linux", "x86_64"): "x86_64-unknown-linux-gnu",
    ("linux", "aarch64"): "aarch64-unknown-linux-gnu",
    ("darwin", "x86_64"): "x86_64-apple-darwin",
    ("darwin", "aarch64"): "aarch64-apple-darwin",
    ("windows", "x86_64"): "x86_64-pc-windows-msvc",
    ("windows", "aarch64"): "aarch64-pc-windows-msvc",
}
"""Release target by (`platform.system()` lowered, normalised machine). Windows maps to msvc: the gnullvm build is
published under that name."""

_MACHINE_ALIASES: Final = {"amd64": "x86_64", "x64": "x86_64", "arm64": "aarch64"}


def target_for(system: str, machine: str) -> str:
    """Return the release target for an operating system and machine, as `platform` names them.

    Raises:
        ManifestError: No release exists for the pair.
    """
    key = (system.lower(), _MACHINE_ALIASES.get(machine.lower(), machine.lower()))
    try:
        return RELEASE_TARGETS[key]
    except KeyError:
        raise ManifestError.unsupported_platform(system, machine) from None


def host() -> str:
    """Return the release target of the running host."""
    return target_for(platform.system(), platform.machine())


def canonical(target: str) -> str:
    """Return `target` with gnullvm replaced by msvc, so a gnullvm row matches the msvc target of `host`."""
    if target.endswith("-gnullvm"):
        return f"{target.removesuffix('-gnullvm')}-msvc"
    return target
