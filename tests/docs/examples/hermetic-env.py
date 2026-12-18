# doc: hermetic-env

# doc-begin
import os

from ocx_sdk import Ocx

os.environ["OCX_DEFAULT_REGISTRY"] = "ci.example.com"  # what a runner image might export
ocx = Ocx.discover()

inherited = ocx.about().default_registry
removed = ocx.without_env("OCX_DEFAULT_REGISTRY").about().default_registry
replaced = ocx.with_env("OCX_DEFAULT_REGISTRY", "mirror.example.com").about().default_registry
print(f"inherited: {inherited}")
print(f"removed:   {removed}")
print(f"replaced:  {replaced}")
# doc-end

assert (inherited, removed, replaced) == ("ci.example.com", "ocx.sh", "mirror.example.com")
