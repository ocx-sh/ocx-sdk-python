# registry: true
# doc: project-init-add

# doc-begin
from ocx_sdk import AddArgs, InitArgs, Ocx

ocx = Ocx.discover()
ocx.init(InitArgs())
report = ocx.add(AddArgs(identifiers=["localhost:5000/docs/hello:1.0.0"]))
for entry in report.items:
    print(f"{entry.name} in group {entry.group}")
# doc-end

assert [entry.name for entry in report.items] == ["hello"]
assert "localhost:5000/docs/hello:1.0.0" in open("ocx.toml").read()
