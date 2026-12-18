# doc: errors-branch

# doc-begin
from ocx_sdk import CommandError, GlobalOptions, Ocx, PackagePullArgs
from ocx_sdk.types import ErrorDetail, ExitCode

ocx = Ocx.discover().with_globals(GlobalOptions(offline=True))

try:
    ocx.package_pull(PackagePullArgs(packages=["ocx.sh/nope/x:1"]))
except CommandError as error:
    print(f"command: {error.command}")
    print(f"exit code: {error.exit_code.value}")
    print(f"category: {error.category.value}")
    print(f"detail: {error.detail.value if error.detail else None}")
    if error.detail is ErrorDetail.INDEX_RESOLUTION_BLOCKED:
        print("branch: pin the reference by digest")
    elif error.exit_code is ExitCode.TEMP_FAIL:
        print("branch: run the command again")
    else:
        raise
# doc-end
