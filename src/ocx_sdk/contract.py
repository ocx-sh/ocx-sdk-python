"""Public re-export of the generated `contract` module."""

from ocx_sdk._generated import contract as _contract
from ocx_sdk._generated.contract import *  # noqa: F403

__all__: list[str] = []
__all__ += _contract.__all__
