<!-- doc_type: how-to -->
<!-- doc_tier: everyday -->

# Run pinned tools

This page shows how to pull a project's tools and run one of them at its locked
version. Nothing is installed on the host outside the `ocx` object store.
You need a local registry at `localhost:5000`, allowed over plain HTTP through
`OCX_INSECURE_REGISTRIES=localhost:5000`. The examples use the package
`localhost:5000/docs/hello:1.0.0`, a bundle whose `bin/hello` prints `hello`.
Each example builds the project from [Declare a toolchain](projects.md) first.

## Pull the toolchain

`Ocx.pull` downloads every locked tool into the object store.
It returns the raw result, and `decode(WarmedPaths)` types it.
Each row names the tool as you wrote it and the digest it is pinned to.

```python-run
# doc: pinned-pull
from ocx_sdk import AddArgs, InitArgs, Ocx, PullArgs
from ocx_sdk.types import WarmedPaths

ocx = Ocx.discover()
ocx.init(InitArgs())
ocx.add(AddArgs(identifiers=["localhost:5000/docs/hello:1.0.0"]))

warmed = ocx.pull(PullArgs()).decode(WarmedPaths)
for row in warmed.items:
    print(f"{row.identifier} at {row.digest}")
```

<!-- output: pinned-pull -->
```text
localhost:5000/docs/hello:1.0.0 at sha256:<digest>
```

`PullArgs(dry_run=True)` previews which tools are already present.

## Run a tool

`Ocx.exec` runs a command in the environment composed from the toolchain.
Name the command as the first item of `argv`.
The result holds the child's `stdout`, `stderr` and `exit_code`.

```python-run
# doc: pinned-exec
from ocx_sdk import AddArgs, ExecArgs, InitArgs, Ocx

ocx = Ocx.discover()
ocx.init(InitArgs())
ocx.add(AddArgs(identifiers=["localhost:5000/docs/hello:1.0.0"]))

result = ocx.exec(ExecArgs(argv=["hello"]))
print(result.stdout.decode(), end="")
```

<!-- output: pinned-exec -->
```text
hello
```

The SDK never retries `exec`, because a second run could repeat the side
effects of the first.
A nonzero exit of the child comes back as `exit_code`.
An error that `ocx` itself reports, such as an unknown tool, raises.
[Handle errors](handle-errors.md) shows how to branch on it.

## Next reading

- [Declare a toolchain](projects.md): create the project and lock it.
- [Read the project environment](project-environment.md): get the composed
  environment without running a command.
- [Handle errors](handle-errors.md): branch on the exit code and the detail
  slug.
