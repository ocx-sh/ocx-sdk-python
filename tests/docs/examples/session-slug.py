# doc: session-slug

# doc-begin
from ocx_sdk.env import OCX_AUTH_REGISTRY_TOKEN
from ocx_sdk.session import registry_slug

slug = registry_slug("ghcr.io")
print(slug)
print(OCX_AUTH_REGISTRY_TOKEN.fill(slug))
# doc-end

assert slug == "ghcr_io"
