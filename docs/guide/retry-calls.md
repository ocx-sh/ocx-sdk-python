<!-- doc_type: how-to -->
<!-- doc_tier: everyday -->

# Retry calls

This page shows how to repeat a call that failed for a temporary reason.
A `RetryPolicy` sets the number of attempts and the wait between them.
The SDK retries only when `ocx` marks the failure as retryable.
You need an `ocx` binary, as [Make your first call](quickstart.md) shows.

## Set the wait between attempts

A wait doubles from `initial_delay` up to `max_delay`.
By default a policy makes 3 attempts, waits 1 second first and caps a wait at
30 seconds.
With `jitter` on, which is the default, each wait is a random time between 0
and that bound.

`delay(n)` returns the wait before retry number `n`.
This example turns jitter off to print the bound:

```python-run
# doc: retry-delays
from ocx_sdk.retry import RetryPolicy

policy = RetryPolicy(jitter=False)
for retry in range(1, 5):
    print(f"before retry {retry}: {policy.delay(retry)} seconds")
```

<!-- output: retry-delays -->
```text
before retry 1: 1.0 seconds
before retry 2: 2.0 seconds
before retry 3: 4.0 seconds
before retry 4: 8.0 seconds
```

## Run a call under the policy

`retry.run(policy, call)` calls `call` until it returns, fails for good, or
spends the attempts.
`attempts` counts the first call too.
The last error reaches you unchanged.

<!-- doc-norun: needs a real transient failure to retry -->
```python-norun
from ocx_sdk import Ocx, PackagePullArgs
from ocx_sdk.retry import RetryPolicy, run

ocx = Ocx.discover()
policy = RetryPolicy(attempts=4)
paths = run(policy, lambda: ocx.package_pull(PackagePullArgs(packages=["ocx.sh/tool:1"])))
```
<!-- /doc-norun -->

## Know what the SDK retries

`policy.should_retry(error)` is the exact decision `run` makes.
It says yes only when all of these hold:

- `ocx` marked the failure retryable.
  That means a `CommandError` with `retryable` set, or an `ExitedError` with
  status 75.
  The message text is never read.
- The command is one the SDK knows, and it is not a child run through `ocx`.
  A command in `contract.PASSTHROUGH` never retries, so a tool you run through
  `ocx exec` is never repeated.
- The command does not change state outside the local cache.
  A command in `contract.MUTATING` retries only when you pass
  `RetryPolicy(mutating=True)`.

The decision uses the command the error names, so it holds for any call you
wrap.
A cancel token on the policy, `RetryPolicy(cancel=token)`, ends a wait and
raises `CallCancelledError`.

## Next reading

- [Handle errors](handle-errors.md): branch on the exit code and the detail
  slug.
- [Cancel a call](async-and-cancel.md): end a call or a wait from another
  thread.
