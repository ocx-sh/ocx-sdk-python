<!-- doc_type: reference -->
<!-- doc: ref-exit-codes -->

# Exit codes

The process exit codes of `ocx`, and the exception class the SDK raises for each.
`ocx_sdk.types.ExitCode` lists the codes, and every row below is one member.
A test reads each row against the generated exit table, so a code and its class
cannot drift from the page.

A non-zero exit that carries an error document raises the subclass of
`CommandError` for its code.
Exit code 0 is success and raises nothing.
A code that `ExitCode` does not list raises `CommandError` itself, and its
`exit_code` is an `Unknown`.

The Category column is the `ErrorCategory` the exit table pairs with the code.
The error document of a failure names the category, and the exception carries it
as `category`.
Branch on the exit code or on the detail slug, never on the message text.

| Member | Number | Category | Error class |
| --- | --- | --- | --- |
| `ExitCode.SUCCESS` | 0 | `ErrorCategory.INTERNAL` | none |
| `ExitCode.FAILURE` | 1 | `ErrorCategory.INTERNAL` | `FailureError` |
| `ExitCode.USAGE_ERROR` | 64 | `ErrorCategory.USAGE_ERROR` | `UsageError` |
| `ExitCode.DATA_ERROR` | 65 | `ErrorCategory.DATA_ERROR` | `DataError` |
| `ExitCode.UNAVAILABLE` | 69 | `ErrorCategory.UNAVAILABLE` | `UnavailableError` |
| `ExitCode.IO_ERROR` | 74 | `ErrorCategory.IO_ERROR` | `IoError` |
| `ExitCode.TEMP_FAIL` | 75 | `ErrorCategory.TEMP_FAIL` | `TempFailError` |
| `ExitCode.PERMISSION_DENIED` | 77 | `ErrorCategory.PERMISSION_DENIED` | `PermissionDeniedError` |
| `ExitCode.CONFIG_ERROR` | 78 | `ErrorCategory.CONFIG_ERROR` | `ConfigError` |
| `ExitCode.NOT_FOUND` | 79 | `ErrorCategory.NOT_FOUND` | `NotFoundError` |
| `ExitCode.AUTH_ERROR` | 80 | `ErrorCategory.AUTH_ERROR` | `AuthError` |
| `ExitCode.POLICY_BLOCKED` | 81 | `ErrorCategory.PERMISSION_DENIED` | `PolicyBlockedError` |
| `ExitCode.UNSUPPORTED` | 82 | `ErrorCategory.UNSUPPORTED` | `UnsupportedError` |
| `ExitCode.PENDING_WORK` | 88 | `ErrorCategory.INTERNAL` | `PendingWorkError` |
