<!-- doc_type: explanation -->

# Concurrency and timeouts

This page explains what you can share between threads, how a call ends early,
and when the SDK retries.
Read it before you use one client from many threads or from an `asyncio`
program.

## Clients are immutable

An `Ocx` client holds no mutable state of its own.
It stores the path of the binary, the environment overrides, the global options,
the limits and the cancel token.
Each `with_*` method returns a new client and leaves the first one unchanged.

Every call builds its own argument list and its own child environment.
The host environment is read at spawn time.
Nothing from one call survives into the next.

You can therefore share one client across threads without a lock.
There is no mutable state to protect.

One cell is shared on purpose.
A client and every client derived from it share one handshake cell, guarded by a
lock.
The first typed call runs `ocx version` and stores the answer.
Derived clients reuse it, so a `with_*` chain never reruns the check.
See [Check the ocx version](../check-ocx-version.md).

## Async programs

The API is blocking.
An `asyncio` program calls it through `asyncio.to_thread`.
Each call holds one worker thread until the child exits.

Pass a `CancelToken` to stop a call from outside.
Call `cancel()` on the token from any thread.
Cancelling the awaiting task alone does not stop the child, because the worker
thread keeps running.

## Stderr handlers

`with_stderr_handler` registers a function that receives the child's stderr.
It runs on the calling thread before the call returns, once for each process
that wrote stderr.
Calls on different threads run your handler on those threads, so it must be
thread-safe.
A handler built on the standard `logging` module qualifies.
The bytes are the child's own, and nothing in them is redacted.

## Timeouts and cancellation

`Limits.timeout` sets a deadline for one call.
It counts from the process start.
It is unset by default.

When the deadline passes, or the cancel token fires, the SDK interrupts the
child.
It waits `Limits.cancel_grace` seconds, then kills the child and its whole
process tree.
The call raises `TimedOutError` or `CallCancelledError`.

Two reader threads drain stdout and stderr under the `Limits` size caps.
A child that writes more than a cap raises `OutputTooLargeError`.
The SDK does not hold unbounded output in memory.

On Windows the interrupt is `CTRL_BREAK_EVENT`, and the tree kill uses a Job
Object that closes with the call.
On POSIX the SDK signals the child's process group.

## Retries

`RetryPolicy` retries only what the wire marks as transient.
`is_retryable` is true for a `CommandError` whose `retryable` flag is set, and
for an exit with status 75.
It never reads the message text.

Four rules hold whatever the policy says.

- **The policy bounds attempts, not time.** A `Limits.timeout` applies to each
  attempt.
  The worst case is the attempts times the timeout, plus the waits.
- **Mutating commands are not retried.** A command in `contract.MUTATING`
  retries only when you set `mutating=True`.
  A retried push could publish twice.
- **Child runs are never retried.** A command in `contract.PASSTHROUGH` runs
  your own program.
  Retrying it could repeat side effects.
- **Unknown commands are never retried.** The SDK classifies a retry by the
  failing command's own name.

The wait before retry `n` is drawn uniformly from zero up to the smaller of
`max_delay` and `initial_delay * 2 ** (n - 1)`.
A fired cancel token ends a wait at once, and the call raises
`CallCancelledError`.

`retry.run` returns the first value it gets, even a failed outcome.
It re-raises the last error unchanged when the attempts run out.

## Output encoding

A call that runs a child returns the child's output as bytes in `Raw`.
The SDK does not decode it for you.
Decode it with the encoding your child writes.

## Orphaned children

On POSIX, a child can outlive your process.
If your process dies by `SIGKILL`, a child it started can keep running.
Nothing sets a parent-death signal.
On Windows the Job Object ends the child when your process exits.

## See also

- [Why a wrapper](why-a-wrapper.md): the layers behind these types.
- [Check the ocx version](../check-ocx-version.md): the version handshake.
- [Security](security.md): secrets and credentials.
