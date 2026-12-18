"""Typed Python SDK for OCX."""

from importlib.metadata import PackageNotFoundError, version

from ocx_sdk import _generated, bootstrap, contract, env, envmodel, retry, session, types
from ocx_sdk._generated import *  # noqa: F403

try:
    __version__ = version("ocx-sdk")
except PackageNotFoundError as error:
    raise ImportError("the ocx-sdk distribution is not installed; run `uv sync` or `pip install ocx-sdk`") from error

__all__ = ["__version__", "bootstrap", "contract", "env", "envmodel", "retry", "session", "types"]
__all__ += _generated.__all__
