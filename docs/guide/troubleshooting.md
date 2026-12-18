<!-- doc_type: troubleshooting -->

# Troubleshoot an error message

Find the message you saw, learn the cause and apply the fix.
Each entry quotes the text the SDK prints.
To branch on an error in code, read [Handle errors](handle-errors.md).
The [exit codes](../reference/exit-codes.md) page lists every code.

```python-run
# doc: trouble-messages
import os

from ocx_sdk import BinaryNotFoundError, CommandError, GlobalOptions, Ocx, PackagePullArgs

ocx = Ocx.discover().with_globals(GlobalOptions(offline=True))
try:
    ocx.package_pull(PackagePullArgs(packages=["ocx.sh/nope/x:1"]))
except CommandError as error:
    print(str(error))

# Hide every binary from discovery to see the second message.
os.environ.pop("OCX_BINARY_PIN", None)
os.environ["PATH"] = ""
try:
    Ocx.discover()
except BinaryNotFoundError as error:
    print(str(error))
```

The program above prints both messages that follow.

<!-- output: trouble-messages -->
```text
ocx package pull failed with exit code 81 (index_resolution_blocked); stderr: pulling count=1
error: failed to install package: ocx.sh/nope/x:1 — offline mode refused to resolve unpinned reference 'ocx.sh/nope/x:1'; run `ocx index update` or pin a digest; fix the cause the detail names
no ocx binary found in OCX_BINARY_PIN or on PATH; set OCX_BINARY_PIN to the binary or put ocx on PATH
```

## Error: no ocx binary found in OCX_BINARY_PIN or on PATH

This issue occurs when `Ocx.discover()` finds no file.
`OCX_BINARY_PIN` is unset or empty, and no absolute `PATH` entry holds `ocx`.
The SDK raises `BinaryNotFoundError`.

Install `ocx` from <https://ocx.sh>, or put its directory on `PATH`.
To use a specific binary, set `OCX_BINARY_PIN` to its path.
[Provide an ocx binary](provide-ocx.md) shows how to adopt or download one
from Python.

## Error: ocx package pull failed with exit code 81 (index_resolution_blocked)

This issue occurs when the network is off and the reference names a tag that
the local index does not pin.
`ocx` refuses to guess which digest the tag means.
The SDK raises `PolicyBlockedError`, a `CommandError` for exit 81.

Pin the reference by digest, or refresh the index with the network on:

<!-- doc-norun: refreshes the index over the network -->
```bash-norun
ocx index update
```
<!-- /doc-norun -->

To handle this case in code, branch on
`ErrorDetail.INDEX_RESOLUTION_BLOCKED`, as [Handle errors](handle-errors.md)
shows.
