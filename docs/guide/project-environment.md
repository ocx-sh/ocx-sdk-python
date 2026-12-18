<!-- doc_type: how-to -->
<!-- doc_tier: everyday -->

# Read the project environment

This page shows how to read the environment of a project's tools and fold it
into a dict for a process you start yourself.
You need a local registry at `localhost:5000`, allowed over plain HTTP through
`OCX_INSECURE_REGISTRIES=localhost:5000`. The examples use the package
`localhost:5000/docs/hello:1.0.0`, a bundle whose `bin/hello` prints `hello`.
Each example builds the project from [Declare a toolchain](projects.md) first.

## Read the entry rows

`Ocx.env` prints the rows that the toolchain contributes, in the order ocx
applies them.
`decode(EnvVars)` types the result, and `items` holds one `EnvEntry` per row.
A row has a `key`, a `kind` and a `value`.
It also names the `package` that declared it.

```python-run
# doc: env-entries
from ocx_sdk import AddArgs, EnvArgs, InitArgs, Ocx
from ocx_sdk.types import EnvVars

ocx = Ocx.discover()
ocx.init(InitArgs())
ocx.add(AddArgs(identifiers=["localhost:5000/docs/hello:1.0.0"]))

report = ocx.env(EnvArgs()).decode(EnvVars)
for row in report.items:
    print(f"{row.key} ({row.kind.value}) from {row.package}")
```

<!-- output: env-entries -->
```text
PATH (path) from localhost:5000/docs/hello:1.0.0@sha256:<digest>
```

A `path` row prepends to the variable.
A `constant` row replaces it, and a `list` row appends with its separator.

## Fold the rows into a dict

`envmodel.compose(entries, base)` applies the rows to a copy of `base` and
returns a new dict.
It never changes `base`.
Pass the dict as `env` to `subprocess.run` or any API that takes a mapping.

```python-run
# doc: env-compose
import os

from ocx_sdk import AddArgs, EnvArgs, InitArgs, Ocx, envmodel
from ocx_sdk.types import EnvVars

ocx = Ocx.discover()
ocx.init(InitArgs())
ocx.add(AddArgs(identifiers=["localhost:5000/docs/hello:1.0.0"]))

report = ocx.env(EnvArgs()).decode(EnvVars)
environment = envmodel.compose(report.items, {"PATH": "/usr/bin"})
directories = environment["PATH"].split(os.pathsep)
print(f"directories on PATH: {len(directories)}")
print(f"base kept last: {directories[-1]}")
```

<!-- output: env-compose -->
```text
directories on PATH: 2
base kept last: /usr/bin
```

Use `dict(os.environ)` as `base` to layer the tools onto the current process
environment.
`compose` raises `ComposeError` when two `list` rows for one key use
different separators.

## Next reading

- [Run pinned tools](run-pinned-tools.md): let ocx run the command for you.
- [Declare a toolchain](projects.md): change what the environment holds.
