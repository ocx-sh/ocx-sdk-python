# doc: errors-unknown-detail

# doc-begin
import json

from ocx_sdk import CommandError, Raw
from ocx_sdk.types import About, ErrorCategory, ExitCode, Unknown

document = {
    "schema_version": 2,
    "command": "package pull",
    "exit_code": 65,
    "error": {
        "kind": "data_error",
        "detail": "a_slug_from_a_newer_ocx",
        "message": "a failure this SDK has no name for",
        "retryable": False,
        "context": {},
    },
}
done = Raw(
    exit_code=ExitCode.DATA_ERROR,
    stdout=json.dumps(document).encode(),
    stderr=b"",
    command="package pull",
)

try:
    done.outcome(About)
except CommandError as error:
    print(f"error class: {type(error).__name__}")
    if isinstance(error.detail, Unknown):
        print("detail is unknown: True")
        print(f"detail slug: {error.detail.value}")
    if error.category is ErrorCategory.DATA_ERROR:
        print("branch: the input failed verification")
# doc-end
