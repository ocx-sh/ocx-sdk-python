"""Provision options and their resolution: explicit field, then `OCX_INSTALL_*` from the snapshot, then default."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Final

from .errors import display_url

DEFAULT_DIST_URL: Final = "https://setup.ocx.sh/dist.json"
"""The manifest URL used when neither a field nor `OCX_INSTALL_DIST_URL` names one."""

_FORCE_TRUTHY: Final = frozenset({"1", "true", "yes", "TRUE", "YES", "True", "Yes"})
"""The values the installer reads as true for `OCX_INSTALL_FORCE`."""


class Channel(StrEnum):
    """The release stream `ensure` takes the latest version from."""

    STABLE = "stable"
    NEXT = "next"


def _redacted(environment: Mapping[str, str] | None) -> dict[str, str] | None:
    """The variable names of a snapshot, every value a fixed placeholder: values may be credentials."""
    return None if environment is None else dict.fromkeys(environment, "<redacted>")


def _shown(url: str | None) -> str | None:
    return None if url is None else display_url(url)


@dataclass(frozen=True, slots=True, kw_only=True, repr=False)
class Options:
    """What `discover` and `ensure` read besides the environment snapshot.

    Each value resolves as the explicit field, then its `OCX_INSTALL_*` variable from the snapshot, then the
    default. An empty variable counts as unset. `force` follows the same order: an explicit `True` or `False`
    wins, and `None` reads the variable, which is truthy for the values the installer reads as true.
    `repr` lists the snapshot by variable name only, because its values may be credentials.

    Attributes:
        version: The exact version to download and to accept. An existing binary is accepted when its core
            `X.Y.Z` equals this one's: a pre-release and a build part are ignored on both sides.
        channel: Takes the latest version of a channel when no exact version is set.
        dist_url: The `dist.json` manifest URL.
        mirror_url: A mirror that serves archives as `<mirror>/<tag>/<filename>`.
        ca_bundle: A PEM bundle that replaces the trust store for bootstrap downloads.
        min_version: The lowest acceptable core version `X.Y.Z`. A pre-release of that core meets it.
        cache_dir: The cache root, instead of the per-OS cache directory.
        force: Installs a fresh binary even when an acceptable one exists; `None` defers to `OCX_INSTALL_FORCE`.
        environment: The snapshot every variable is read from; `None` snapshots `os.environ` once per call.
    """

    version: str | None = None
    channel: Channel | None = None
    dist_url: str | None = None
    mirror_url: str | None = None
    ca_bundle: str | os.PathLike[str] | None = None
    min_version: str | None = None
    cache_dir: str | os.PathLike[str] | None = None
    force: bool | None = None
    environment: Mapping[str, str] | None = None

    def __repr__(self) -> str:
        return (
            f"Options(version={self.version!r}, channel={self.channel!r}, dist_url={_shown(self.dist_url)!r}, "
            f"mirror_url={_shown(self.mirror_url)!r}, ca_bundle={self.ca_bundle!r}, "
            f"min_version={self.min_version!r}, cache_dir={self.cache_dir!r}, force={self.force!r}, "
            f"environment={_redacted(self.environment)!r})"
        )

    def resolve(self) -> Resolved:
        """Resolve every value against one snapshot, taken now."""
        snapshot: dict[str, str] = {}
        for name, value in (os.environ if self.environment is None else self.environment).items():
            snapshot[name] = value

        def variable(name: str) -> str | None:
            return snapshot.get(name) or None

        def text(explicit: str | None, name: str) -> str | None:
            return explicit or variable(name)

        ca_bundle = (os.fspath(self.ca_bundle) if self.ca_bundle is not None else "") or variable(
            "OCX_INSTALL_CA_BUNDLE"
        )
        return Resolved(
            version=text(self.version, "OCX_INSTALL_VERSION"),
            channel=self.channel,
            dist_url=text(self.dist_url, "OCX_INSTALL_DIST_URL") or DEFAULT_DIST_URL,
            mirror_url=text(self.mirror_url, "OCX_INSTALL_MIRROR_URL"),
            ca_bundle=ca_bundle,
            min_version=self.min_version,
            cache_dir=None if self.cache_dir is None else Path(self.cache_dir),
            force=variable("OCX_INSTALL_FORCE") in _FORCE_TRUTHY if self.force is None else self.force,
            environment=snapshot,
        )


@dataclass(frozen=True, slots=True, kw_only=True, repr=False)
class Resolved:
    """Every option resolved to its final value, with the snapshot proxy variables are read from.

    Attributes:
        version: The exact version, or `None` when the channel or the pinned default decides.
        channel: The channel set by `Options.channel`; no variable names one.
        dist_url: The manifest URL.
        mirror_url: The mirror, or `None`.
        ca_bundle: The CA bundle path, or `None`.
        min_version: The version floor, or `None`.
        cache_dir: The cache root, or `None` for the per-OS default.
        force: Whether to install even when an acceptable binary exists.
        environment: The snapshot, taken once.
    """

    version: str | None
    channel: Channel | None
    dist_url: str
    mirror_url: str | None
    ca_bundle: str | None
    min_version: str | None
    cache_dir: Path | None
    force: bool
    environment: Mapping[str, str]

    def __repr__(self) -> str:
        return (
            f"Resolved(version={self.version!r}, channel={self.channel!r}, dist_url={display_url(self.dist_url)!r}, "
            f"mirror_url={_shown(self.mirror_url)!r}, ca_bundle={self.ca_bundle!r}, "
            f"min_version={self.min_version!r}, cache_dir={self.cache_dir!r}, force={self.force!r}, "
            f"environment={_redacted(self.environment)!r})"
        )
