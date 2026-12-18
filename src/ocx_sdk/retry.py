"""Retry of calls that `ocx` marks retryable."""

import math
import random
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Final

from ocx_sdk._generated.runtime import CallCancelledError, CancelToken, CommandError, ExitedError
from ocx_sdk.contract import COMMANDS, MUTATING, PASSTHROUGH

__all__ = ["TEMP_FAIL", "RetryPolicy", "is_retryable", "run"]

TEMP_FAIL: Final = 75
"""The exit status `ocx` uses for a temporary failure."""

# A float doubled this often is past any finite `max_delay`; it also keeps `2.0 ** n` from overflowing.
_MAX_DOUBLINGS: Final = 1000


@dataclass(frozen=True, slots=True, kw_only=True)
class RetryPolicy:
    """How often, and how long to wait between attempts, a failed call is retried.

    `attempts` is the total, the first call included; `0` counts as `1`. A wait doubles from `initial_delay` up to
    `max_delay`; with `jitter` each wait is drawn from `[0, bound]`. `mutating` opts in to retrying commands that
    change state outside the local cache. A fired `cancel` ends a wait. `sleep` replaces the real wait, so a test runs
    without delay.
    """

    attempts: int = 3
    initial_delay: float = 1.0
    max_delay: float = 30.0
    jitter: bool = True
    mutating: bool = False
    cancel: CancelToken | None = None
    sleep: Callable[[float], None] | None = None

    def __post_init__(self) -> None:
        for name in ("initial_delay", "max_delay"):
            if not math.isfinite(getattr(self, name)) or getattr(self, name) < 0:
                raise ValueError(f"{name} must be a finite number of seconds, not below 0")

    def should_retry(self, error: BaseException) -> bool:
        """The exact decision `run` makes after a failed attempt.

        True only when `is_retryable` holds and the command the error itself names may be retried: a command outside
        `contract.COMMANDS`, or an empty one, never is; one in `contract.PASSTHROUGH` never is; one in
        `contract.MUTATING` only when `mutating` is set.
        """
        if not is_retryable(error):
            return False
        command = error.command  # type: ignore[attr-defined]  # is_retryable admits only errors that carry one
        return command in COMMANDS and command not in PASSTHROUGH and (self.mutating or command not in MUTATING)

    def delay(self, retry: int) -> float:
        """The wait in seconds before retry number `retry`, counted from 1; never raises `OverflowError`.

        The bound is `min(max_delay, initial_delay * 2 ** (retry - 1))`. With jitter the wait is drawn from
        `[0, bound]`; without, it is the bound.
        """
        bound = min(self.max_delay, self.initial_delay * 2.0 ** min(max(retry - 1, 0), _MAX_DOUBLINGS))
        return random.uniform(0.0, bound) if self.jitter else bound


def _wait(policy: RetryPolicy, seconds: float) -> None:
    """Waits `seconds`; raises `CallCancelledError` as soon as `cancel` fires."""
    cancel = policy.cancel
    if cancel is not None and cancel.is_cancelled:
        raise CallCancelledError
    if policy.sleep is not None:
        policy.sleep(seconds)
    elif cancel is not None:
        cancel.wait(seconds)
    else:
        time.sleep(seconds)
    if cancel is not None and cancel.is_cancelled:
        raise CallCancelledError


def is_retryable(error: BaseException) -> bool:
    """Whether `ocx` marked the failure retryable, whatever the command.

    True for a `CommandError` that says `retryable` and for an `ExitedError` with status 75; false for everything
    else. The message is never read, and the command is not looked at: `RetryPolicy.should_retry` is the decision
    `run` makes.
    """
    if isinstance(error, CommandError):
        return error.retryable
    return isinstance(error, ExitedError) and error.status == TEMP_FAIL


def run[T](policy: RetryPolicy, call: Callable[[], T]) -> T:
    """Calls `call` until it returns, fails for good, or the policy's attempts are spent.

    A failed attempt is retried exactly when `RetryPolicy.should_retry` says so, after `RetryPolicy.delay`.

    Raises:
        CallCancelledError: the policy's cancel token fired during a wait, before another call was made.
        BaseException: the error of the last attempt, unchanged.
    """
    attempts = max(policy.attempts, 1)
    attempt = 1
    while True:
        try:
            return call()
        except Exception as error:
            if attempt >= attempts or not policy.should_retry(error):
                raise
        _wait(policy, policy.delay(attempt))
        attempt += 1
