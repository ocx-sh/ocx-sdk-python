# registry: true
# doc: pinned-exec

# doc-begin
from ocx_sdk import AddArgs, ExecArgs, InitArgs, Ocx

ocx = Ocx.discover()
ocx.init(InitArgs())
ocx.add(AddArgs(identifiers=["localhost:5000/docs/hello:1.0.0"]))

result = ocx.exec(ExecArgs(argv=["hello"]))
print(result.stdout.decode(), end="")
# doc-end

assert result.stdout == b"hello\n"
