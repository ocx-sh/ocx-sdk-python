<!-- doc_type: how-to -->
<!-- doc_tier: everyday -->

# Handle errors

This page shows how to catch a failed call and decide what to do next.
You branch on the exit code and the detail slug, never on the message text.
You also read the report of a command that fails after it printed one.
You need an `ocx` binary, as [Make your first call](quickstart.md) shows.

## Catch a failed command

When `ocx` exits non-zero and prints an error document, the call raises a
`CommandError`.
The SDK raises one subclass for each exit code, such as `PolicyBlockedError`
for exit 81 and `TempFailError` for exit 75.
Catch `CommandError` to cover all of them.

The error carries four typed fields:

- `command` names the command that failed, as `contract.COMMANDS` spells it.
- `exit_code` is an `ExitCode` member, or an `Unknown` for a code the SDK
  has no name for.
- `category` is an `ErrorCategory` member, or an `Unknown` in the same way.
- `detail` is an `ErrorDetail` member, an `Unknown`, or `None` when `ocx`
  names none.

This example pulls a reference that no index pins, with the network off.

```python-run
# doc: errors-branch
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
```

<!-- output: errors-branch -->
```text
command: package pull
exit code: 81
category: permission_denied
detail: index_resolution_blocked
branch: pin the reference by digest
```

The detail slug names the specific failure, and `ocx` keeps it stable.
The exit code names the class of failure.
Compare the slug and the code against the enum members, as the example does.
The message text is for people and for logs.
It can change between releases, so no branch should read it.

The [exit codes](../reference/exit-codes.md) page lists every code with its
error class.

## Read the report of a failed command

Some commands print a report and still exit non-zero.
They return an `Outcome`, which is a `Success` or a `Failed`.
Both carry the decoded `report`.
`Failed` also carries the `exit_code`.

A command that fails without a report raises a `CommandError` as before.
So `Outcome` covers the one case where the report is worth reading.

`config_update` is such a command.
This example asks it for the state of the managed configuration:

```python-run
# doc: errors-outcome
from ocx_sdk import ConfigUpdateArgs, Failed, Ocx, Success

ocx = Ocx.discover()
outcome = ocx.config_update(ConfigUpdateArgs(check=True))

match outcome:
    case Success(report=report):
        print(f"exit code 0, status: {report.status.value}")
    case Failed(report=report, exit_code=code):
        print(f"exit code {code.value}, status: {report.status.value}")
```

<!-- output: errors-outcome -->
```text
exit code 0, status: not_configured
```

This host has no managed configuration, so the run succeeds and the status
says so.
When a run ends with a report and a non-zero exit, the `Failed` arm holds both.

## Keep a branch working when ocx adds a slug

An `ocx` release can add a detail slug that your SDK has no name for.
The SDK does not fail on it.
The field holds an `Unknown` from `ocx_sdk.types` that keeps the slug as its
`value`.
The exit code still picks the error class, so a branch on the code or the
category keeps working.

This example decodes an error document with a slug the SDK does not know:

```python-run
# doc: errors-unknown-detail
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
```

<!-- output: errors-unknown-detail -->
```text
error class: DataError
detail is unknown: True
detail slug: a_slug_from_a_newer_ocx
branch: the input failed verification
```

Treat an `Unknown` detail as "a failure I do not handle by name".
Fall back to the exit code, and log the slug so you can add a branch later.

## Catch errors that are not command failures

Every error a client call raises derives from `OcxError`.
`CommandError` is the branch for a command that ran and failed.
These siblings cover the other failures you meet most often:

| Error | Raised when |
| --- | --- |
| `BinaryNotFoundError` | No `ocx` binary is named by `OCX_BINARY_PIN` or found on `PATH`. |
| `ExitedError` | `ocx` failed and printed no error document, or a signal ended it. |
| `TimedOutError` | A call ran past `Limits.timeout`. |
| `CallCancelledError` | A `CancelToken` ended the call. |
| `ContractMismatchError` | A document or the binary is at another contract version. |
| `DecodeError` | The output is not the document the contract describes. |

`SpawnError`, `InvalidArgumentError`, `OutputTooLargeError` and
`UnsupportedBinaryError` are siblings too.
[Troubleshoot an error message](troubleshooting.md) shows the text of the
two most common errors.

Errors from `bootstrap` are a separate tree.
`bootstrap.BootstrapError` and its subclasses, such as `NoCandidateError` and
`ChecksumMismatchError`, do not derive from `OcxError`.
Catch them apart from the client errors.
Every SDK error survives `pickle`, so a worker process can send one back to its
parent.

## Next reading

- [Retry calls](retry-calls.md): repeat a call that `ocx` marks retryable.
- [Troubleshoot an error message](troubleshooting.md): find the cause of a
  message you pasted into search.
- [Exit codes](../reference/exit-codes.md): every code and its error class.
