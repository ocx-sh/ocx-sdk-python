<!-- doc_type: how-to -->
<!-- doc_tier: everyday -->

# Publish a package

This page bundles a directory into a package and pushes it to a registry.
Then it shows how to sign what you pushed.
The example needs a local registry at `localhost:5000`.
`OCX_INSECURE_REGISTRIES=localhost:5000` allows plain HTTP to it.

## Create and push a package

`package_create` bundles a directory and writes the `metadata` file you give
beside the bundle.
`package_push` reads that file, so you pass only the bundle.
A push is a registry write, so it returns an `Outcome`.
`Success` carries the `PushReport`.

```python-run
# doc: publish-push
import tempfile
from pathlib import Path

from ocx_sdk import Ocx, PackageCreateArgs, PackagePushArgs, Success

ocx = Ocx.discover()
identifier = "localhost:5000/docs/greeting:1.0.0"

work = Path(tempfile.mkdtemp())
(work / "pkg" / "bin").mkdir(parents=True)
(work / "pkg" / "bin" / "greet").write_text("#!/bin/sh\necho hello\n")
(work / "pkg" / "bin" / "greet").chmod(0o755)
(work / "metadata.json").write_text('{"type": "bundle", "version": 1}')

bundle = work / "greeting.tar.gz"
ocx.package_create(
    PackageCreateArgs(
        work / "pkg",
        identifier=identifier,
        platform="any",
        output=bundle,
        metadata=work / "metadata.json",
    )
)

outcome = ocx.package_push(PackagePushArgs(layers=[str(bundle)]))
assert isinstance(outcome, Success)
print(outcome.report.identifier)
```

<!-- output: publish-push -->
```text
localhost:5000/docs/greeting:1.0.0
```

The identifier is the one you gave to `package_create`.
The SDK does not retry a push by default, because a second send after a
timeout can publish twice.

## Sign the package

Keyless signing needs an OIDC identity token and the Sigstore services.
Pass the token as a file and turn off the browser fallback for CI.

<!-- doc-norun: needs an OIDC identity token and the Sigstore services -->
```python-norun
from ocx_sdk import Ocx, PackageSignArgs

ocx = Ocx.discover()
ocx.package_sign(
    PackageSignArgs(
        "ghcr.io/me/greeting:1.0.0",
        identity_token_file="oidc-token.jwt",
        no_tty=True,
    )
)
```
<!-- /doc-norun -->

A consumer verifies the signature with `package_verify`.

## Next reading

- [Run pinned tools](run-pinned-tools.md): install and run the package you
  pushed.
- [Handle errors](handle-errors.md): branch on the exit code and the detail
  slug.
- [Command map](../reference/command-map.md): the method for every `ocx`
  command.
