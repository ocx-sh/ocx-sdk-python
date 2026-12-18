# doc: provide-discover

# doc-begin
from ocx_sdk import bootstrap

found = bootstrap.discover()
print(f"source: {found.source}")
print(f"version: {found.version}")
# doc-end

assert found.source is bootstrap.Source.PIN, found.source
assert found.version.startswith("0.7.0"), found.version
