# doc: session-offline

# doc-begin
from ocx_sdk import Ocx
from ocx_sdk.env import OCX_FROZEN, OCX_OFFLINE
from ocx_sdk.session import Session

session = Session().var(OCX_OFFLINE, "1").var(OCX_FROZEN, "1")
print(session)

ocx = session.apply(Ocx.discover())
print(f"ocx {ocx.about().version}")
# doc-end

assert ocx.about().version.startswith("0.7.0")
