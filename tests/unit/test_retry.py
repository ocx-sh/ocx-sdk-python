"""The retry policy and `retry.run`. Every command comes from the error, never from the caller."""

import threading
import time
from collections.abc import Callable

import pytest

from ocx_sdk import contract, retry
from ocx_sdk._generated.runtime import (
    BinaryNotFoundError,
    CallCancelledError,
    CancelToken,
    CommandError,
    ContractMismatchError,
    ExitedError,
    Failed,
    Raw,
    SpawnError,
    TimedOutError,
    command_error,
)
from ocx_sdk._generated.types import ErrorDocument, ExitCode
from ocx_sdk.retry import RetryPolicy, is_retryable

PULL = "package pull"
PUSH = "package push"


def document(command: str, exit_code: int, kind: str, retryable: bool, message: str = "msg") -> Exception:
    return command_error(
        ErrorDocument.from_json(
            {
                "command": command,
                "exit_code": exit_code,
                "error": {"kind": kind, "message": message, "retryable": retryable, "context": {}},
            }
        )
    )


def transient(command: str, message: str = "try again") -> Exception:
    return document(command, 75, "temp_fail", True, message)


def permanent(command: str) -> Exception:
    return document(command, 69, "unavailable", False, "gone")


def fast(**changes: object) -> tuple[RetryPolicy, list[float]]:
    waits: list[float] = []
    return RetryPolicy(jitter=False, sleep=waits.append, **changes), waits  # type: ignore[arg-type]


def calls_until(policy: RetryPolicy, failures: int, fail: Callable[[], Exception]) -> tuple[int | None, int]:
    calls = 0

    def call() -> int:
        nonlocal calls
        calls += 1
        if calls <= failures:
            raise fail()
        return calls

    try:
        return retry.run(policy, call), calls
    except Exception:
        return None, calls


def test_retries_retryable_until_success() -> None:
    policy, waits = fast()
    assert calls_until(policy, 2, lambda: transient(PULL)) == (3, 3)
    assert len(waits) == 2


def test_returns_a_non_retryable_error_at_once() -> None:
    policy, waits = fast()
    error = permanent(PULL)
    with pytest.raises(type(error)) as caught:
        retry.run(policy, lambda: (_ for _ in ()).throw(error))
    assert caught.value is error
    assert calls_until(policy, 5, lambda: permanent(PULL)) == (None, 1)
    assert waits == []


def test_returns_the_last_error_unchanged_when_attempts_run_out() -> None:
    policy, _ = fast()
    raised: list[Exception] = []

    def call() -> None:
        raised.append(transient(PULL, f"attempt {len(raised) + 1}"))
        raise raised[-1]

    with pytest.raises(CommandError) as caught:
        retry.run(policy, call)
    assert len(raised) == 3
    assert caught.value.document.error.message == "attempt 3"
    assert caught.value is raised[-1]


@pytest.mark.parametrize(("attempts", "expected"), [(0, 1), (-4, 1), (1, 1), (2, 2), (5, 5)])
def test_attempts_are_the_total_and_below_one_counts_as_one(attempts: int, expected: int) -> None:
    policy, _ = fast(attempts=attempts)
    assert calls_until(policy, 99, lambda: transient(PULL)) == (None, expected)


def test_a_value_returns_at_once() -> None:
    policy, waits = fast()
    assert calls_until(policy, 0, lambda: transient(PULL)) == (1, 1)
    assert waits == []


def test_mutating_needs_opt_in() -> None:
    policy, _ = fast()
    assert calls_until(policy, 99, lambda: transient(PUSH))[1] == 1
    assert calls_until(policy, 99, lambda: ExitedError(75, b"", PUSH))[1] == 1
    opted_in, _ = fast(mutating=True)
    assert calls_until(opted_in, 99, lambda: transient(PUSH))[1] == 3
    assert calls_until(opted_in, 99, lambda: ExitedError(75, b"", PUSH))[1] == 3


def test_never_retries_passthrough() -> None:
    policy, _ = fast(mutating=True)
    for command in sorted(contract.PASSTHROUGH):
        assert calls_until(policy, 99, lambda command=command: transient(command))[1] == 1, command
        assert calls_until(policy, 99, lambda command=command: ExitedError(75, b"", command))[1] == 1, command


@pytest.mark.parametrize("command", ["", "no such command", "Package Pull", "package pull "])
def test_never_retries_an_unknown_or_empty_command(command: str) -> None:
    policy, _ = fast(mutating=True)
    assert calls_until(policy, 99, lambda: transient(command))[1] == 1
    assert calls_until(policy, 99, lambda: ExitedError(75, b"", command))[1] == 1


def test_command_sets_are_inside_the_command_list() -> None:
    assert contract.PASSTHROUGH <= set(contract.COMMANDS)
    assert contract.MUTATING <= set(contract.COMMANDS)


def test_every_command_follows_its_set() -> None:
    default, _ = fast()
    opted_in, _ = fast(mutating=True)
    for command in contract.COMMANDS:
        error = transient(command)
        passthrough = command in contract.PASSTHROUGH
        mutating = command in contract.MUTATING
        assert default.should_retry(error) is (not passthrough and not mutating), command
        assert opted_in.should_retry(error) is (not passthrough), command


def test_should_retry_is_the_decision_run_makes() -> None:
    policy, _ = fast()
    for error in (
        transient(PULL),
        permanent(PULL),
        transient(PUSH),
        ExitedError(75, b"", PULL),
        ExitedError(1, b"", PULL),
    ):
        expected = 3 if policy.should_retry(error) else 1
        assert calls_until(policy, 99, lambda error=error: error)[1] == expected


def test_classification_is_true_for_a_retryable_document_and_exit_75() -> None:
    assert is_retryable(transient(PULL))
    assert is_retryable(ExitedError(75, b"", PULL))
    assert retry.TEMP_FAIL == 75


def test_classification_is_false_for_everything_else() -> None:
    others: list[BaseException] = [
        permanent(PULL),
        document(PULL, 75, "temp_fail", False),
        ExitedError(1, b"", PULL),
        ExitedError(None, b"", PULL),
        BinaryNotFoundError(),
        SpawnError(OSError("spawn")),
        ContractMismatchError(PULL, 1, 2),
        CallCancelledError(),
        TimedOutError(1.0, PULL),
        ValueError("temporary failure"),
    ]
    policy, _ = fast(mutating=True)
    for error in others:
        assert not is_retryable(error), error
        assert not policy.should_retry(error), error


def test_classification_never_reads_the_message() -> None:
    assert not is_retryable(document(PULL, 69, "unavailable", False, "retryable temp_fail exit 75 try again"))
    assert is_retryable(document(PULL, 75, "temp_fail", True, ""))
    assert is_retryable(ExitedError(75, b"not retryable", PULL))
    assert not is_retryable(ExitedError(1, b"temporary failure, try again, status 75", PULL))


def test_a_non_exception_raise_is_not_caught() -> None:
    policy, _ = fast()

    def call() -> None:
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        retry.run(policy, call)


@pytest.mark.parametrize("field", ["initial_delay", "max_delay"])
@pytest.mark.parametrize("value", [-1.0, float("nan"), float("inf"), float("-inf")])
def test_a_negative_or_non_finite_delay_is_refused(field: str, value: float) -> None:
    with pytest.raises(ValueError, match=field):
        RetryPolicy(**{field: value})  # type: ignore[arg-type]


def test_failed_outcome_and_raw_are_returned_not_retried() -> None:
    policy, waits = fast(mutating=True)
    failed = Failed(report="report", exit_code=ExitCode.TEMP_FAIL)
    raw = Raw(exit_code=ExitCode.TEMP_FAIL, stdout=b"", stderr=b"", command=PULL)
    for value in (failed, raw):
        calls = 0

        def call(value: object = value) -> object:
            nonlocal calls
            calls += 1
            return value

        assert retry.run(policy, call) is value
        assert calls == 1
    assert waits == []


def test_policy_defaults() -> None:
    policy = RetryPolicy()
    assert (policy.attempts, policy.initial_delay, policy.max_delay) == (3, 1.0, 30.0)
    assert (policy.jitter, policy.mutating, policy.cancel, policy.sleep) == (True, False, None, None)


def test_delay_without_jitter_is_the_exact_bound() -> None:
    policy = RetryPolicy(jitter=False)
    assert [policy.delay(n) for n in range(1, 8)] == [1.0, 2.0, 4.0, 8.0, 16.0, 30.0, 30.0]
    assert policy.delay(0) == 1.0
    short = RetryPolicy(jitter=False, initial_delay=0.1, max_delay=0.5)
    assert [short.delay(n) for n in range(1, 6)] == pytest.approx([0.1, 0.2, 0.4, 0.5, 0.5])


@pytest.mark.parametrize("retry_number", [1, 63, 64, 1024, 1025, 10**6, 10**100])
def test_delay_never_overflows(retry_number: int) -> None:
    capped = RetryPolicy(jitter=False, initial_delay=1e308, max_delay=1e308)
    assert capped.delay(retry_number) == 1e308
    jittered = RetryPolicy()
    assert 0.0 <= jittered.delay(retry_number) <= 30.0


def test_delay_with_jitter_stays_inside_the_bound_and_varies() -> None:
    policy = RetryPolicy()
    draws = {policy.delay(3) for _ in range(200)}
    assert all(0.0 <= draw <= 4.0 for draw in draws)
    assert len(draws) > 1


def test_run_waits_the_policy_delay_between_attempts_only() -> None:
    policy, waits = fast(attempts=4, initial_delay=0.01)
    assert calls_until(policy, 99, lambda: transient(PULL))[1] == 4
    assert waits == pytest.approx([0.01, 0.02, 0.04])


def test_cancel_before_the_wait_stops_with_the_injected_sleep_unused() -> None:
    token = CancelToken()
    token.cancel()
    policy, waits = fast(cancel=token)
    calls = 0

    def call() -> None:
        nonlocal calls
        calls += 1
        raise transient(PULL)

    with pytest.raises(CallCancelledError):
        retry.run(policy, call)
    assert (calls, waits) == (1, [])


def test_cancel_during_an_injected_sleep_stops_before_the_next_call() -> None:
    token = CancelToken()
    policy = RetryPolicy(jitter=False, cancel=token, sleep=lambda _seconds: token.cancel())
    calls = 0

    def call() -> None:
        nonlocal calls
        calls += 1
        raise transient(PULL)

    with pytest.raises(CallCancelledError):
        retry.run(policy, call)
    assert calls == 1


def test_cancel_during_the_wait_ends_it_at_once() -> None:
    """The 50 ms wake-up contract rests on `Event.wait`; the test only proves the wait ends long before its delay."""
    token = CancelToken()
    policy = RetryPolicy(jitter=False, initial_delay=30.0, max_delay=30.0, cancel=token)
    waiting = threading.Event()
    calls = 0

    def call() -> None:
        nonlocal calls
        calls += 1
        waiting.set()
        raise transient(PULL)

    def fire() -> None:
        if waiting.wait(10.0):
            token.cancel()

    canceller = threading.Thread(target=fire)
    canceller.start()
    started = time.monotonic()
    with pytest.raises(CallCancelledError):
        retry.run(policy, call)
    elapsed = time.monotonic() - started
    canceller.join(10.0)
    assert not canceller.is_alive()
    assert calls == 1
    assert elapsed < 5.0


def test_an_unfired_token_lets_the_wait_run_out() -> None:
    policy = RetryPolicy(jitter=False, initial_delay=0.001, cancel=CancelToken())
    assert calls_until(policy, 1, lambda: transient(PULL)) == (2, 2)


def test_the_real_wait_runs_without_a_token() -> None:
    policy = RetryPolicy(jitter=False, initial_delay=0.001)
    assert calls_until(policy, 1, lambda: transient(PULL)) == (2, 2)
