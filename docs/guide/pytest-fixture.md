<!-- doc_type: how-to -->
<!-- doc_tier: everyday -->

# Test against a pinned tool in pytest

This page shows a pytest fixture that gives each test its own `ocx` store.
A test then pulls a pinned package from a registry and checks its content.
You need `pytest`, the SDK and an `ocx` binary.

The example needs a local registry at `localhost:5000`.
`OCX_INSECURE_REGISTRIES=localhost:5000` allows plain HTTP to it.
The registry holds the package `localhost:5000/docs/hello:1.0.0`.
It is a bundle with `bin/hello`, built for platform `any`.

## Write the fixture and the test

Put both in one test file.
The fixture builds an `Ocx` handle whose `OCX_HOME` sits in the test's
`tmp_path`, so no test sees the store of another.

```python-run
# doc: pytest-fixture
from pathlib import Path

import pytest

from ocx_sdk import Ocx, PackagePullArgs
from ocx_sdk.env import OCX_HOME
from ocx_sdk.session import Session


@pytest.fixture
def ocx(tmp_path: Path) -> Ocx:
    home = tmp_path / "ocx-home"
    home.mkdir()
    return Session().var(OCX_HOME, str(home)).apply(Ocx.discover())


def test_hello_comes_from_the_registry(ocx: Ocx) -> None:
    pulled = ocx.package_pull(PackagePullArgs(["localhost:5000/docs/hello:1.0.0"], platform="any"))
    package_root = Path(pulled.items[0].path)
    assert (package_root / "content" / "bin" / "hello").is_file()
```

Run the file with `pytest -q`.
The output is one passing test.

<!-- output: pytest-fixture -->
```text
.                                                                        [100%]
1 passed in <duration>
```

## Keep the test hermetic

`Session.var` records one `OCX_*` variable, and `apply` sets it on the handle.
The rest of the environment stays as it was.
`Ocx.discover()` takes the binary that `OCX_BINARY_PIN` names, else the first
`ocx` on `PATH`.
Every `with_` method of `Ocx` returns a new handle and leaves the old one
unchanged.
A session-scoped `Ocx` is therefore safe to share when tests only read from it.

## Next reading

- [Session configuration](session-config.md): every variable a `Session`
  sets.
- [Run pinned tools](run-pinned-tools.md): pull a project's toolchain and run
  a tool from it.
- [Hermetic CI](hermetic-ci.md): drop the ambient environment on a build
  machine.
