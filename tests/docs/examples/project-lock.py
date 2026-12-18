# registry: true
# doc: project-lock

# doc-begin
from pathlib import Path

from ocx_sdk import LockArgs, Ocx
from ocx_sdk.types import LockReport

Path("ocx.toml").write_text('[tools]\nhello = "localhost:5000/docs/hello:1.0.0"\n')

ocx = Ocx.discover()
report = ocx.lock(LockArgs()).decode(LockReport)
for entry in report.items:
    print(f"{entry.name} pinned to {entry.digest}")
# doc-end

assert Path("ocx.lock").is_file()
assert [entry.name for entry in report.items] == ["hello"]
