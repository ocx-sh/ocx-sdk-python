# doc: publish-push
# registry: true

# doc-begin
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
# doc-end

assert str(outcome.report.identifier) == identifier
