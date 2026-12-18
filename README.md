<!-- doc_type: readme -->

# ocx-sdk

[![PyPI](https://img.shields.io/pypi/v/ocx-sdk.svg)](https://pypi.org/project/ocx-sdk/)
[![Python versions](https://img.shields.io/pypi/pyversions/ocx-sdk.svg)](https://pypi.org/project/ocx-sdk/)
[![CI](https://github.com/ocx-sh/ocx-sdk-python/actions/workflows/verify-basic.yml/badge.svg)](https://github.com/ocx-sh/ocx-sdk-python/actions/workflows/verify-basic.yml)
[![Docs](https://github.com/ocx-sh/ocx-sdk-python/actions/workflows/deploy-site.yml/badge.svg)](https://ocx.sh/integrations/python/)
[![License](https://img.shields.io/github/license/ocx-sh/ocx-sdk-python.svg)](LICENSE)

`ocx-sdk` is the typed Python SDK for [ocx](https://ocx.sh), the binary package
manager that stores packages in OCI registries. It drives the `ocx` binary with
one typed method per command and reimplements none of it.

Tested with ocx 0.7.0.

## Install

The SDK needs Python 3.12 or later and has no third-party runtime
dependencies.

<!-- doc-norun: installs from a package index over the network -->
```bash-norun
uv add ocx-sdk
```
<!-- /doc-norun -->

## Quickstart

This program needs an `ocx` binary on your `PATH`. It asks the binary for its
version and its default registry.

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

## What you get

- One method per `ocx` command on `Ocx`. Most return a frozen, typed report,
  and the rest return `Raw`, the exit code and the output bytes.
- An exception tree that follows the exit code, with the error's detail slug to
  branch on.
- `bootstrap` adopts an `ocx` binary that is already installed and downloads one
  only when asked.
- `retry`, `session` and `envmodel` cover retries, typed session settings and
  environment composition.

## Documentation

The documentation lives at <https://ocx.sh/integrations/python/>.

- [Make your first call](https://ocx.sh/integrations/python/guide/quickstart/)
- [Provide an ocx binary](https://ocx.sh/integrations/python/guide/provide-ocx/)
- [Command map](https://ocx.sh/integrations/python/reference/command-map/)
- [API reference](https://ocx.sh/integrations/python/reference/api/)
- [Changelog](https://ocx.sh/integrations/python/changelog/)

## Development

The repository manages its own toolchain with `ocx`. Run the whole quality gate
with this command.

<!-- doc-norun: installs the project toolchain and runs the whole gate -->
```bash-norun
ocx exec -- task verify
```
<!-- /doc-norun -->

[Contributing](https://ocx.sh/integrations/python/contributing/) covers setup
and how the examples on this page are tested.

## Stability

The SDK is before 1.0. A breaking change ships without a migration shim, so pin
an exact version.

## License

Apache-2.0, see `LICENSE`.
