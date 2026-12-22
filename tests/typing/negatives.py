# pyright: strict, reportUnnecessaryTypeIgnoreComment=true
"""Five calls the types must refuse. Each ignore names its rule; an ignore that suppresses nothing is an error."""

from ocx_sdk import EnvArgs, LockArgs, Ocx
from ocx_sdk.session import Session
from ocx_sdk.types import About


def missing_required_argument() -> Ocx:
    return Ocx()  # pyright: ignore[reportCallIssue]


def assign_to_frozen_field(report: About) -> None:
    report.version = "0"  # pyright: ignore[reportAttributeAccessIssue]


def session_name_is_not_a_string() -> Session:
    return Session().var("OCX_OFFLINE", "1")  # pyright: ignore[reportArgumentType]


def value_outside_the_choice_set() -> EnvArgs:
    return EnvArgs(lazy_mode="nevr")  # pyright: ignore[reportArgumentType]


def removed_negative_field() -> LockArgs:
    return LockArgs(no_pull=True)  # pyright: ignore[reportCallIssue]
