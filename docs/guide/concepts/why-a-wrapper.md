<!-- doc_type: explanation -->

# Why a wrapper

This page explains why the SDK drives the `ocx` binary instead of reimplementing
it in Python.
It also shows how the package is layered.
Read it to judge whether the SDK fits your program.

## What ocx keeps

The `ocx` binary owns identifier resolution, signature verification, the
registry grammar and the object store.
The SDK passes identifiers through unchanged.
It decodes the JSON that `ocx` already validated.

When `ocx` fixes a verification bug or learns a registry quirk, you get the fix
with the next binary.
No SDK release is needed.

## How the package is layered

Three layers sit between your code and the binary.

- The generated layer holds the `Ocx` client, one typed method per command, the
  argument objects, the report types and the error classes.
  A generator in the `ocx` project writes it from the binary's own contract.
  Nobody edits it by hand.
- The hand layer is small and covers only cross-cutting behavior.
  It holds `bootstrap`, `retry`, `session` and `envmodel`.
  It calls the public API of the generated layer and nothing else.
- Three facades, `types`, `env` and `contract`, re-export generated modules
  under stable import paths.

Anything reached through an underscored path is private.
The root `ocx_sdk` package re-exports the public names.

This split keeps the SDK honest.
Every command method has the same shape because a program wrote it.
A new `ocx` command arrives by regenerating, not by writing Python.

## What the SDK adds

The SDK adds frozen, slotted result types and an exception tree that follows the
exit code.
Nothing classifies a failure by matching message text.
Unknown enum values and unknown fields decode without error, so a binary that
adds values does not break the SDK.

The wheel has no third-party runtime dependencies and ships a `py.typed` marker.
The tests run in four tiers.
The unit tier runs without a binary, and the conformance tier decodes a shared
corpus of cases.
The bootstrap tier tests provision against a local TLS server.
The integration tier runs the SDK against each pinned `ocx` binary.

## The two reimplemented algorithms

Two small pieces of `ocx` logic live in Python on purpose.

- `envmodel.compose` merges the entries that `ocx env` prints into a mapping.
  You can pass that mapping to your own subprocess without running a child.
- `session.registry_slug` turns a registry name into the slug that `ocx` uses in
  variable names.
  No command prints it.

Tests check both against shared cases. A divergence fails the build.

## The costs

- A call spawns a process, so it is slower than a library call.
- The API is blocking only.
  An async program calls it through `asyncio.to_thread`.
  See [Concurrency](concurrency.md).
- The SDK trails the binary.
  It refuses a binary whose contract differs.
  See [Check the ocx version](../check-ocx-version.md).
- A command with no decoded report returns `Raw`: its captured stdout and
  stderr, left for you to read.

## See also

- [Concurrency](concurrency.md): what is safe to share and how calls end.
- [Security](security.md): how secrets and credentials are handled.
- [Command map](../../reference/command-map.md): which commands are typed.
