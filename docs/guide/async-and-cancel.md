<!-- doc_type: how-to -->
<!-- doc_tier: everyday -->

# Run calls under asyncio and cancel them

This page shows how to call `ocx` from an `asyncio` program without blocking
the event loop.
It also shows how to end a call from outside and how to bound its run time.
You need an `ocx` binary, as [Make your first call](quickstart.md) shows.

## Run calls concurrently

Every call blocks until its `ocx` child exits.
Hand each call to `asyncio.to_thread`, and a `TaskGroup` runs them side by
side.
An `Ocx` client is immutable, so the tasks share it safely.

```python-run
# doc: async-gather
import asyncio

from ocx_sdk import Ocx, VersionArgs
from ocx_sdk.types import ExitCode


async def main() -> None:
    ocx = Ocx.discover()
    async with asyncio.TaskGroup() as group:
        about = group.create_task(asyncio.to_thread(ocx.about))
        version = group.create_task(asyncio.to_thread(ocx.version, VersionArgs()))
    print(f"about: ocx {about.result().version}")
    print(f"version succeeded: {version.result().exit_code is ExitCode.SUCCESS}")


asyncio.run(main())
```

<!-- output: async-gather -->
```text
about: ocx 0.7.0
version succeeded: True
```

Each running call holds one worker thread until its child exits.
If one task fails, the group cancels the others and raises an `ExceptionGroup`.

## Cancel a call

A `CancelToken` ends every call of the client that carries it.
`with_cancel` returns a new client bound to the token.
Call `cancel()` from any thread, and the call raises `CallCancelledError`.
A token that fired before the call ends the call at once.

```python-run
# doc: async-cancel
from ocx_sdk import CallCancelledError, CancelToken, Ocx

token = CancelToken()
ocx = Ocx.discover().with_cancel(token)

token.cancel()
try:
    ocx.about()
except CallCancelledError as error:
    print(f"cancelled: {error}")
```

<!-- output: async-cancel -->
```text
cancelled: the call was cancelled and the ocx process was ended
```

Cancel the token to stop a call.
Cancelling the awaiting asyncio task does not stop the child, because the
worker thread keeps running.
A cancelled child gets an interrupt first.
It is killed, with the processes it started, when it outlasts
`Limits.cancel_grace`.

## Set a deadline

`Limits.timeout` gives one call a deadline in seconds, counted from the process
start.
A call that runs past it is ended like a cancelled call and raises
`TimedOutError`.
The default is no deadline.

<!-- doc-norun: needs a child that outlives the deadline -->
```python-norun
from ocx_sdk import ExecArgs, Limits, Ocx, TimedOutError

ocx = Ocx.discover().with_limits(Limits(timeout=2.0))
try:
    ocx.exec(ExecArgs(["sleep", "30"]))
except TimedOutError as error:
    print(f"gave up after {error.timeout} seconds")
```
<!-- /doc-norun -->

The SDK never retries a call that runs a child program, so the deadline
applies once.

## Next reading

- [Concurrency and timeouts](concepts/concurrency.md): what you can share
  between threads and how the kill ladder works.
- [Retry calls](retry-calls.md): repeat a call that failed for a transient
  reason.
- [Handle errors](handle-errors.md): branch on the exit code and the detail
  slug.
