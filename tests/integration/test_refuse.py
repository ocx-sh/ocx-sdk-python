"""A binding older than the contract is refused before any command runs."""

import sys
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from ocx_sdk import (
    ContractMismatchError,
    IndexListArgs,
    Ocx,
    PackageInspectArgs,
    PackagePullArgs,
    UnsupportedBinaryError,
    contract,
)

if TYPE_CHECKING:
    from conftest import Shim

NEVER = "localhost:1/never:1"

PROBES: dict[str, Callable[[Ocx], object]] = {
    "handshake": lambda ocx: ocx.handshake(),
    "about": lambda ocx: ocx.about(),
    "index_list": lambda ocx: ocx.index_list(IndexListArgs([NEVER])),
    "package_pull": lambda ocx: ocx.package_pull(PackagePullArgs([NEVER])),
    "package_inspect": lambda ocx: ocx.package_inspect(PackageInspectArgs([NEVER])),
}


@pytest.mark.parametrize("probe", PROBES)
def test_older_binding_is_refused_before_any_command(
    refused: None, binary: Path, tested_core: str, probe: str, request: pytest.FixtureRequest
) -> None:
    # On POSIX the binding runs behind a logging shim, so the log shows what reached it.
    shim: Shim | None = request.getfixturevalue("shim") if sys.platform != "win32" else None
    ocx = shim.ocx() if shim is not None else Ocx(binary)
    with pytest.raises((ContractMismatchError, UnsupportedBinaryError)) as refusal:
        PROBES[probe](ocx)
    error = refusal.value
    if isinstance(error, UnsupportedBinaryError):
        assert not error.found.startswith(tested_core), error
        assert error.minimum == contract.MINIMUM_OCX, error
    else:
        # The message names the contract version the SDK expects, not a core version.
        assert error.expected == contract.report_version("VersionData"), error
        assert error.found != error.expected, error
    if shim is not None:
        calls = shim.calls("ARGV")
        assert len(calls) == 1 and "[version]" in calls[0], calls
