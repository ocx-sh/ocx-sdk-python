# doc: ci-lock-check
# registry: true

# doc-begin
from pathlib import Path

from ocx_sdk import ConfigError, ExitedError, LockArgs, Ocx

ocx = Ocx.discover()
Path("ocx.toml").write_text('[tools]\nhello = "localhost:5000/docs/hello:1.0.0"\n')

try:
    ocx.lock(LockArgs(check=True))
except ConfigError as error:
    print(f"no lock: exit {error.exit_code.value}, detail {error.detail.value if error.detail else None}")

ocx.lock(LockArgs(no_pull=True))
ocx.lock(LockArgs(check=True))
print("lock is current")

Path("ocx.toml").write_text(
    '[tools]\nhello = "localhost:5000/docs/hello:1.0.0"\nagain = "localhost:5000/docs/hello:1.0.0"\n'
)
try:
    ocx.lock(LockArgs(check=True))
except ExitedError as error:
    print(f"drift: exit {error.status}")
# doc-end

assert Path("ocx.lock").is_file()
