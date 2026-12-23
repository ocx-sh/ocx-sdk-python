<!-- doc_type: how-to -->
<!-- doc_tier: integration -->

# Reproduce a toolchain in CI

This page shows how to make a CI job fail when `ocx.lock` is out of date
with `ocx.toml`.
It also shows how to install the pinned `ocx` binary on a GitHub runner.
You need a project with a committed `ocx.toml` and `ocx.lock`.

## Fail the job on a stale lock

`LockArgs(check=True)` runs `ocx lock --check`.
It reads the two files, compares them, and writes nothing.
A current lock returns normally.
Any other state raises an exception, so an unhandled call fails the job.

The example runs against a local registry at `localhost:5000`.
Allow plain HTTP for it with `OCX_INSECURE_REGISTRIES=localhost:5000`.
The package `localhost:5000/docs/hello:1.0.0` is a bundle that prints `hello`.

```python-run
# doc: ci-lock-check
from pathlib import Path

from ocx_sdk import ConfigError, ExitedError, LockArgs, Ocx

ocx = Ocx.discover()
Path("ocx.toml").write_text('[tools]\nhello = "localhost:5000/docs/hello:1.0.0"\n')

try:
    ocx.lock(LockArgs(check=True))
except ConfigError as error:
    print(f"no lock: exit {error.exit_code.value}, detail {error.detail.value if error.detail else None}")

ocx.lock(LockArgs(pull=False))
ocx.lock(LockArgs(check=True))
print("lock is current")

Path("ocx.toml").write_text(
    '[tools]\nhello = "localhost:5000/docs/hello:1.0.0"\nagain = "localhost:5000/docs/hello:1.0.0"\n'
)
try:
    ocx.lock(LockArgs(check=True))
except ExitedError as error:
    print(f"drift: exit {error.status}")
```

<!-- output: ci-lock-check -->
```text
no lock: exit 78, detail lock_missing
lock is current
drift: exit 88
```

The two failures differ.
A missing lock raises `ConfigError` with exit code 78 and the detail
`lock_missing`.
A lock that does not match `ocx.toml` makes `ocx` exit 88 without an error
document, so the SDK raises `ExitedError` and `status` holds the code.
Branch on the exit code and the detail, never on the message.
[Handle errors](handle-errors.md) shows the full pattern.

## Install the binary in a workflow

A GitHub Actions job installs the pinned `ocx` with `setup-ocx`.
Pin the action by its full commit SHA, as the example does.
Then the job runs your lock check and the toolchain commands.

<!-- doc-norun: a GitHub Actions workflow needs a GitHub runner -->
```yaml
steps:
  # after your checkout step
  - uses: ocx-sh/setup-ocx@808def05c25eb1e127026591d3dedcf104183821  # v1.4.2
  - name: Check the lock
    run: python scripts/check_lock.py
  - name: Build
    run: task build
```
<!-- /doc-norun -->

`scripts/check_lock.py` is the lock check from the first example.
The job exits non-zero when the script raises.

## Next reading

- [Run a hermetic job](hermetic-ci.md): remove the runner's ambient
  environment from the child.
- [Mirror and offline use](mirror-and-offline.md): install `ocx` without
  reaching the public network.
- [Command map](../reference/command-map.md): the method and result type for
  every `ocx` command.
