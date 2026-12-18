# registry: true
# doc: env-entries

# doc-begin
from ocx_sdk import AddArgs, EnvArgs, InitArgs, Ocx
from ocx_sdk.types import EnvVars

ocx = Ocx.discover()
ocx.init(InitArgs())
ocx.add(AddArgs(identifiers=["localhost:5000/docs/hello:1.0.0"]))

report = ocx.env(EnvArgs()).decode(EnvVars)
for row in report.items:
    print(f"{row.key} ({row.kind.value}) from {row.package}")
# doc-end

assert [row.key for row in report.items] == ["PATH"]
