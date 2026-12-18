# doc: session-secret

# doc-begin
from ocx_sdk.env import OCX_AUTH_REGISTRY_TOKEN, OCX_OFFLINE
from ocx_sdk.session import Session

token_name = OCX_AUTH_REGISTRY_TOKEN.fill("ghcr_io")
session = Session().var(OCX_OFFLINE, "1").secret(token_name, "s3cret")
print(session)
# doc-end

assert "s3cret" not in repr(session)
