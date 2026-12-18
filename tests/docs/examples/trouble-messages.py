# doc: trouble-messages

# doc-begin
import os

from ocx_sdk import BinaryNotFoundError, CommandError, GlobalOptions, Ocx, PackagePullArgs

ocx = Ocx.discover().with_globals(GlobalOptions(offline=True))
try:
    ocx.package_pull(PackagePullArgs(packages=["ocx.sh/nope/x:1"]))
except CommandError as error:
    print(str(error))

# Hide every binary from discovery to see the second message.
os.environ.pop("OCX_BINARY_PIN", None)
os.environ["PATH"] = ""
try:
    Ocx.discover()
except BinaryNotFoundError as error:
    print(str(error))
# doc-end
