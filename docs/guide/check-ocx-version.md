<!-- doc_type: how-to -->
<!-- doc_tier: integration -->

# Check the ocx version

This page shows how to read the version of the `ocx` binary you run, and how
to refuse a binary the SDK does not support.
You need an `ocx` binary on your `PATH`.

## Read the version

`handshake()` runs `ocx version` once and keeps the answer.
It returns the binary's version and the contract versions of its machine
documents.
Every typed call runs it first, so you rarely call it yourself.
Call it to fail early, before the job does any work.

```python-run
# doc: version-handshake
from ocx_sdk import Ocx

ocx = Ocx.discover()
handshake = ocx.handshake()
print(f"found ocx {handshake.version}")
```

<!-- output: version-handshake -->
```text
found ocx 0.7.0
```

## Refuse an unsupported binary

The SDK accepts a binary only when its contract versions equal the ones the
SDK was generated for.
Before each command, it compares the versions of that command, its reports and
the error document.
A difference raises one of two errors, and the command does not run.

| Error | Meaning |
| --- | --- |
| `UnsupportedBinaryError` | `ocx version` names no contract. `found` holds the binary's version. `minimum` is `contract.MINIMUM_OCX`, the oldest release known to publish a contract. |
| `ContractMismatchError` | A document is at another contract version than the SDK expects. `subject`, `expected` and `found` name it. |

A release at or above `minimum` still fails when its contract versions differ.

`ContractMismatchError` says to update `ocx` or the SDK.
`UnsupportedBinaryError` says to update `ocx`.
Catch them where a job starts, so a wrong binary stops the job with one clear
line.

<!-- doc-norun: needs a binary below the supported contract -->
```python-norun
from ocx_sdk import ContractMismatchError, Ocx, UnsupportedBinaryError

ocx = Ocx("/opt/old/ocx")
try:
    ocx.handshake()
except UnsupportedBinaryError as error:
    raise SystemExit(f"ocx {error.found} is too old for this SDK")
except ContractMismatchError as error:
    raise SystemExit(f"{error.subject} is at contract {error.found}, expected {error.expected}")
```
<!-- /doc-norun -->

`bootstrap.discover` checks every contract version of each candidate.
A binary named by `OCX_BINARY_PIN` that fails raises `PinRejectedError`.
A failing binary on `PATH` or in the cache is skipped for the next candidate.
When none fits, `NoCandidateError` lists each rejected binary and why.

`Options(min_version=...)` adds a floor of your own.
[Provide an ocx binary](provide-ocx.md) covers both.

## Next reading

- [Provide an ocx binary](provide-ocx.md): find or download a binary the SDK
  accepts.
- [Handle errors](handle-errors.md): branch on exit codes and detail slugs.
- [Mirror and offline use](mirror-and-offline.md): install a binary from your
  own servers.
