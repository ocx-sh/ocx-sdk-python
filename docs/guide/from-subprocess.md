<!-- doc_type: how-to -->
<!-- doc_tier: everyday -->

# Replace a hand-rolled subprocess wrapper

This page replaces a `subprocess.run(["ocx", ...])` wrapper with a typed
method.
You stop decoding JSON and mapping exit codes yourself.
You need Python 3.12 or later and an `ocx` binary.

## Start from the wrapper

A typical wrapper runs `ocx`, checks the exit code and decodes the JSON.

<!-- doc-norun: shown for contrast, it is the code this page replaces -->
```python-norun
import json
import subprocess

done = subprocess.run(
    ["ocx", "--format", "json", "about"],
    capture_output=True,
    text=True,
)
if done.returncode != 0:
    raise RuntimeError(done.stderr)
about = json.loads(done.stdout)
print(f"ocx {about['version']}")
```
<!-- /doc-norun -->

## Call the typed method

The SDK adds the flags, decodes the JSON into a frozen result and raises a
typed error on a failure.

```python-run
# doc: subprocess-after
from ocx_sdk import Ocx

about = Ocx.discover().about()
print(f"ocx {about.version}")
```

<!-- output: subprocess-after -->
```text
ocx 0.7.0
```

The output is the same fact the wrapper printed.
`about.version` is a typed attribute, so a misspelled name fails at the type
check and not at run time.

## Map the pieces

| Hand-rolled code | SDK |
| --- | --- |
| `["ocx", "--format", "json", ...]` | one method per command on `Ocx` |
| `json.loads(done.stdout)` | a frozen result such as `About` |
| `done.returncode == 65` | the exception class for that exit code |
| `env={**os.environ, ...}` | `Session` variables on the handle |

The [command map](../reference/command-map.md) lists the method for every
`ocx` command.

## Next reading

- [Command map](../reference/command-map.md): the method and result type for
  every `ocx` command.
- [Handle errors](handle-errors.md): branch on the exit code and the detail
  slug.
- [Why a wrapper](concepts/why-a-wrapper.md): what the SDK leaves to `ocx`.
