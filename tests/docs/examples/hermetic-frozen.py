# doc: hermetic-frozen

# doc-begin
from pathlib import Path

from ocx_sdk import GlobalOptions, LockArgs, Ocx, StatusArgs

ocx = Ocx.discover()
Path("ocx.toml").write_text("[tools]\n")
ocx.lock(LockArgs(no_pull=True))

hermetic = ocx.with_globals(GlobalOptions(frozen=True, offline=True))
print(f"by option: {hermetic.status(StatusArgs()).lock.current.value}")

by_name = ocx.with_env("OCX_FROZEN", "true").with_env("OCX_OFFLINE", "true")
print(f"by name:   {by_name.status(StatusArgs()).lock.current.value}")
# doc-end
