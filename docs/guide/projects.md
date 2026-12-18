<!-- doc_type: how-to -->
<!-- doc_tier: everyday -->

# Declare a toolchain

This page shows how to create a project, add a tool to it and lock the tool to
a digest. A project is a directory with an `ocx.toml`.
You need a local registry at `localhost:5000`, allowed over plain HTTP through
`OCX_INSECURE_REGISTRIES=localhost:5000`. The examples use the package
`localhost:5000/docs/hello:1.0.0`, a bundle whose `bin/hello` prints `hello`.

## Create a project and add a tool

`Ocx.init` writes an `ocx.toml` in the working directory.
`Ocx.add` adds one binding for each identifier and returns the lock report.
The binding is named after the repository, so this one is `hello`.

```python-run
# doc: project-init-add
from ocx_sdk import AddArgs, InitArgs, Ocx

ocx = Ocx.discover()
ocx.init(InitArgs())
report = ocx.add(AddArgs(identifiers=["localhost:5000/docs/hello:1.0.0"]))
for entry in report.items:
    print(f"{entry.name} in group {entry.group}")
```

<!-- output: project-init-add -->
```text
hello in group default
```

To work on a project in another directory, give the client
`GlobalOptions(project=...)` through `Ocx.with_globals`.
Put a tool in a named group with `AddArgs(group=...)`.

## Lock the project

`Ocx.lock` resolves each tag in `ocx.toml` to a digest and writes `ocx.lock`.
The command prints a report, so the method returns the raw result.
`decode(LockReport)` turns it into the typed report.

```python-run
# doc: project-lock
from pathlib import Path

from ocx_sdk import LockArgs, Ocx
from ocx_sdk.types import LockReport

Path("ocx.toml").write_text('[tools]\nhello = "localhost:5000/docs/hello:1.0.0"\n')

ocx = Ocx.discover()
report = ocx.lock(LockArgs()).decode(LockReport)
for entry in report.items:
    print(f"{entry.name} pinned to {entry.digest}")
```

<!-- output: project-lock -->
```text
hello pinned to sha256:<digest>
```

Commit `ocx.toml` and `ocx.lock` together.
Another checkout then gets the same bytes for every tool.
`LockArgs(check=True)` verifies that the lock is current without writing it.

## Next reading

- [Run pinned tools](run-pinned-tools.md): pull the toolchain and run a tool
  from it.
- [Read the project environment](project-environment.md): turn the toolchain
  into an environment dict.
- [Lock for another platform](cross-platform.md): resolve for a platform other
  than the host.
