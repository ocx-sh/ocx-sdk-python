# doc: async-gather

# doc-begin
import asyncio

from ocx_sdk import Ocx, VersionArgs
from ocx_sdk.types import ExitCode


async def main() -> None:
    ocx = Ocx.discover()
    async with asyncio.TaskGroup() as group:
        about = group.create_task(asyncio.to_thread(ocx.about))
        version = group.create_task(asyncio.to_thread(ocx.version, VersionArgs()))
    print(f"about: ocx {about.result().version}")
    print(f"version succeeded: {version.result().exit_code is ExitCode.SUCCESS}")


asyncio.run(main())
# doc-end
