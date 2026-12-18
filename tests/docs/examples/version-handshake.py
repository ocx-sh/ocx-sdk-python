# doc: version-handshake

# doc-begin
from ocx_sdk import Ocx

ocx = Ocx.discover()
handshake = ocx.handshake()
print(f"found ocx {handshake.version}")
# doc-end

assert handshake.version.startswith("0.7.0"), handshake.version
