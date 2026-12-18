# doc: subprocess-after

# doc-begin
from ocx_sdk import Ocx

about = Ocx.discover().about()
print(f"ocx {about.version}")
# doc-end

assert about.version.startswith("0.7.0"), about.version
