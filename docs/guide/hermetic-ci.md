<!-- doc_type: how-to -->
<!-- doc_tier: integration -->

# Run a hermetic job

This page shows how to keep a CI runner's ambient environment from changing
what an SDK call does.
You need an `ocx` binary and a job that you want to behave the same on every
runner.

## Why the environment matters

The SDK starts `ocx` with a copy of your process environment.
Only your own calls remove anything from it.
So a variable that the runner image exports reaches `ocx`.

Three variables show the effect.
`OCX_DEFAULT_REGISTRY` changes the registry a bare name resolves against.
`OCX_AUTH_<REGISTRY>_TOKEN` attaches credentials to registry calls.
`OCX_INSECURE_REGISTRIES` allows plain HTTP.
[Environment](../reference/environment.md) lists every variable.

## Remove or set a variable for the child

`without_env` removes a variable from what the child inherits.
`with_env` sets one, and replaces an inherited value of the same name.
Each call returns a new client, so the original stays unchanged.

```python-run
# doc: hermetic-env
import os

from ocx_sdk import Ocx

os.environ["OCX_DEFAULT_REGISTRY"] = "ci.example.com"  # what a runner image might export
ocx = Ocx.discover()

inherited = ocx.about().default_registry
removed = ocx.without_env("OCX_DEFAULT_REGISTRY").about().default_registry
replaced = ocx.with_env("OCX_DEFAULT_REGISTRY", "mirror.example.com").about().default_registry
print(f"inherited: {inherited}")
print(f"removed:   {removed}")
print(f"replaced:  {replaced}")
```

<!-- output: hermetic-env -->
```text
inherited: ci.example.com
removed:   ocx.sh
replaced:  mirror.example.com
```

Use `with_secret_env` for a value that must stay out of the client's `repr`.
[Security](concepts/security.md) explains how the SDK hides secrets.

## Stop lookups from reaching the network

`GlobalOptions` holds the options that `ocx` takes before its command.
`frozen=True` resolves tags from the local index only.
It never fetches a tag that the index does not know.
`offline=True` turns off all network access.
The variables `OCX_FROZEN` and `OCX_OFFLINE` do the same, and the example
shows both routes.

```python-run
# doc: hermetic-frozen
from pathlib import Path

from ocx_sdk import GlobalOptions, LockArgs, Ocx, StatusArgs

ocx = Ocx.discover()
Path("ocx.toml").write_text("[tools]\n")
ocx.lock(LockArgs(no_pull=True))

hermetic = ocx.with_globals(GlobalOptions(frozen=True, offline=True))
print(f"by option: {hermetic.status(StatusArgs()).lock.current.value}")

by_name = ocx.with_env("OCX_FROZEN", "true").with_env("OCX_OFFLINE", "true")
print(f"by name:   {by_name.status(StatusArgs()).lock.current.value}")
```

<!-- output: hermetic-frozen -->
```text
by option: current
by name:   current
```

Both routes report the same lock state.
A job that pulls its tools first can run every later step with both options.

## Choose the binary yourself

`Ocx.discover()` takes the binary that `OCX_BINARY_PIN` names, else the first
`ocx` on `PATH`.
Pass the path to `Ocx(...)` instead, to take that choice away from the
environment.
The child always receives `OCX_BINARY_PIN` naming the binary that runs it.

To stop ambient `OCX_INSTALL_*` variables from steering a download, pass
`bootstrap.Options(environment={})`.
The options then read an empty snapshot.
[Provide an ocx binary](provide-ocx.md) covers `discover` and `ensure`.

## Next reading

- [Reproduce a toolchain in CI](reproducible-ci.md): fail a job when the lock
  is stale.
- [Session config](session-config.md): set typed `OCX_*` variables on a
  client.
- [Security](concepts/security.md): what a tool started through `exec`
  inherits.
