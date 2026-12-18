# doc: quickstart

# doc-begin
from ocx_sdk import Ocx

ocx = Ocx.discover()
about = ocx.about()
print(f"ocx {about.version}")
print(f"default registry: {about.default_registry}")
# doc-end

assert about.version.startswith("0.7.0"), about.version
assert about.default_registry == "ocx.sh", about.default_registry
