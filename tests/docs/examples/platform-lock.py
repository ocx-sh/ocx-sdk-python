# registry: true
# doc: platform-lock

# doc-begin
from pathlib import Path

from ocx_sdk import LockArgs, Ocx
from ocx_sdk.types import LockReport

Path("ocx.toml").write_text('[tools]\nhello = "localhost:5000/docs/hello:1.0.0"\n')

ocx = Ocx.discover()
report = ocx.lock(LockArgs(platform="linux/arm64")).decode(LockReport)
for entry in report.items:
    for platform, digest in entry.platform_digests.items():
        print(f"{entry.name} on {platform}: {digest}")
# doc-end

assert Path("ocx.lock").is_file()
