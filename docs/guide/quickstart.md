<!-- doc_type: how-to -->
<!-- doc_tier: first-steps -->

# Make your first call

This page takes you from an empty environment to one typed call to `ocx`.
You need Python 3.12 or later and an `ocx` binary on your `PATH`.

## Install the SDK

<!-- doc-norun: installs from a package index over the network -->
```bash-norun
uv add ocx-sdk
```
<!-- /doc-norun -->

The wheel has no third-party runtime dependencies.

## Call ocx

The SDK drives the `ocx` binary and holds no package logic of its own.
`Ocx.discover()` takes the binary that `OCX_BINARY_PIN` names, else the first
`ocx` on `PATH`.

```python-run
# doc: quickstart
from ocx_sdk import Ocx

ocx = Ocx.discover()
about = ocx.about()
print(f"ocx {about.version}")
print(f"default registry: {about.default_registry}")
```

<!-- output: quickstart -->
```text
ocx 0.7.0
default registry: ocx.sh
```

`about()` runs `ocx about` and returns a frozen `About` report.
Every other command is one method too.
Most return a typed report, and the rest return `Raw`, the exit code and the
output bytes.
The [command map](../reference/command-map.md) lists what each returns.

## Check the result

The first line shows the version of the binary you called.
The SDK checks that version and the binary's contract before the first
command runs.

When no binary is found, `discover()` raises `BinaryNotFoundError`.
Install `ocx` from <https://ocx.sh>, or get one from Python as
[Provide an ocx binary](provide-ocx.md) shows.

## Next reading

- [Command map](../reference/command-map.md): the method and result type for
  every `ocx` command.
- [Provide an ocx binary](provide-ocx.md): adopt a pinned binary, or download
  one on request.
- [Run pinned tools](run-pinned-tools.md): pull a project's toolchain and run a
  tool from it.
- [Handle errors](handle-errors.md): branch on the exit code and the detail
  slug.
