<!-- doc_type: how-to -->
<!-- doc_tier: everyday -->

# Lock for another platform

This page shows how to lock a project for a platform other than the one you
run on.
An example is a build on Linux amd64 for a Linux arm64 target.
You need a local registry at `localhost:5000`, allowed over plain HTTP through
`OCX_INSECURE_REGISTRIES=localhost:5000`. The examples use the package
`localhost:5000/docs/hello:1.0.0`, a bundle whose `bin/hello` prints `hello`.

## Lock a platform

Pass the platform to `LockArgs`.
It is spelled `os/arch`, with an optional variant and `+feature` suffix.
Each lock entry maps every platform it records to the leaf digest for it.
The package here is platform neutral, so its one digest is keyed `any`.

```python-run
# doc: platform-lock
from pathlib import Path

from ocx_sdk import LockArgs, Ocx
from ocx_sdk.types import LockReport

Path("ocx.toml").write_text('[tools]\nhello = "localhost:5000/docs/hello:1.0.0"\n')

ocx = Ocx.discover()
report = ocx.lock(LockArgs(platform="linux/arm64")).decode(LockReport)
for entry in report.items:
    for platform, digest in entry.platform_digests.items():
        print(f"{entry.name} on {platform}: {digest}")
```

<!-- output: platform-lock -->
```text
hello on any: sha256:<digest>
```

`AddArgs`, `PullArgs`, `EnvArgs` and `InspectArgs` take the same `platform`.
A package that ships one build for each platform records one digest for each.

## Next reading

- [Declare a toolchain](projects.md): create the project and lock it.
- [Run pinned tools](run-pinned-tools.md): pull and run the locked tools.
