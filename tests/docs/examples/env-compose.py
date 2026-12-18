# registry: true
# doc: env-compose

# doc-begin
import os

from ocx_sdk import AddArgs, EnvArgs, InitArgs, Ocx, envmodel
from ocx_sdk.types import EnvVars

ocx = Ocx.discover()
ocx.init(InitArgs())
ocx.add(AddArgs(identifiers=["localhost:5000/docs/hello:1.0.0"]))

report = ocx.env(EnvArgs()).decode(EnvVars)
environment = envmodel.compose(report.items, {"PATH": "/usr/bin"})
directories = environment["PATH"].split(os.pathsep)
print(f"directories on PATH: {len(directories)}")
print(f"base kept last: {directories[-1]}")
# doc-end

assert len(directories) == 2
