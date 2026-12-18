# registry: true
# doc: pinned-pull

# doc-begin
from ocx_sdk import AddArgs, InitArgs, Ocx, PullArgs
from ocx_sdk.types import WarmedPaths

ocx = Ocx.discover()
ocx.init(InitArgs())
ocx.add(AddArgs(identifiers=["localhost:5000/docs/hello:1.0.0"]))

warmed = ocx.pull(PullArgs()).decode(WarmedPaths)
for row in warmed.items:
    print(f"{row.identifier} at {row.digest}")
# doc-end

assert [row.identifier for row in warmed.items] == ["localhost:5000/docs/hello:1.0.0"]
