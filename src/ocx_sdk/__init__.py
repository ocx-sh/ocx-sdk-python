"""Typed Python SDK for OCX."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("ocx-sdk")
except PackageNotFoundError as error:
    raise ImportError(
        "the ocx-sdk distribution is not installed; run `uv sync` or `pip install ocx-sdk`"
    ) from error

__all__ = ["__version__"]
