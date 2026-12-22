<!-- doc_type: explanation -->

# Security

This page explains what the SDK does to keep secrets, downloads and spawned
processes safe, and where its protection ends.
Read it before you approve the SDK for a pipeline that holds registry
credentials.

## What the SDK trusts

The SDK trusts the `ocx` binary it runs.
It holds no registry client, no signature code and no identifier parser of its
own.
Signature checks, registry authentication and package resolution all happen
inside `ocx`.
A flaw in those areas is fixed in the binary, not in the SDK.

The SDK itself does three things that touch security.
It builds the environment of the child process, it passes secrets to the child,
and it downloads a binary when you ask it to.

## How the SDK starts a process

The SDK starts `ocx` directly.
It uses no shell, so a value in an argument cannot be read as a command.

The child gets an environment the SDK built, not a copy of your own.
The SDK takes a snapshot of the parent environment, adds the pairs you set, and
writes `OCX_BINARY_PIN` last.
The SDK owns that variable.
A call that tries to remove it has no effect.

Output is bounded.
Two reader threads drain stdout and stderr under size caps, so a child that
prints without end cannot fill memory.
A timeout or a cancel token covers the whole call.

## How secrets travel

A secret never goes into the argument list, because other users on the same host
can read arguments.
The SDK sends a secret to the child on standard input.
`Ocx.login` passes `LoginArgs.password_stdin`, a `Secret`, this way.

A secret that you set in the environment goes through `Session.secret`.
A name marked as secret in the generated environment manifest prints as
`<redacted>` in the repr of a session.
`Ocx.with_secret_env` hides a value in the repr of a client in the same way.
A `Secret` refuses `pickle` and `copy` with a `TypeError`, so a plaintext value
never leaves your process by that route.

The SDK hides a secret only in the repr of a session, a client and a `Secret`.
It does not scrub child output.
The bytes that a stderr handler or a `Raw` result hands you are the child's own.
At the trace log level, `ocx` may print secrets that it read from its own
sources.
Treat that output like any log that can hold a credential.

### What a child process inherits

`ocx` does not strip variables from a tool that it starts.
A tool run through `Ocx.exec` or `Ocx.package_exec` inherits every `OCX_AUTH_*`
variable that was set for the call.
The next step in a pipeline can read a token that an earlier step needed.

Authenticate for the pull, then run the build with the credentials cleared.
[Hermetic CI](../hermetic-ci.md) shows how to remove a variable from the
child's environment.

## How a binary is downloaded

The SDK adopts a binary that already exists before it downloads anything.
A download happens only when you call `bootstrap.ensure` and no candidate is
found, or when you force it.

The rules for a download are fixed.

| Rule | What it protects |
| --- | --- |
| Only `https` is accepted, including every redirect | A downgrade to plain text, and credentials inside a URL |
| The archive must match the sha256 in `dist.json` | A corrupted or truncated download |
| Only the single `ocx` member is read, with a size cap | An archive that writes files elsewhere or expands without limit |
| The install is written to a temporary sibling, then renamed | A half-written binary that a later run would start |
| A cache hit is hashed again before it runs | A binary changed on disk after install |

The checksum has a limit.
`dist.json` and the archive come from one origin, so the checksum detects
corruption and does not detect a hostile origin.
The `https` connection to that origin is the trust anchor.
If you do not trust the origin, mirror the archive and point the SDK at your
mirror, as [Provide ocx](../provide-ocx.md) describes.

The SDK writes only below its cache root.
It sets no variable in your process.
It never runs `ocx self setup` and never edits `PATH` or a shell profile.

## How errors reach you

The SDK branches on the exit code and on the detail slug of an error, never on
its message.
A message can change wording between releases.
Treat the message as text for people only.

Retry follows the same rule.
An error retries only when `ocx` marks it as retryable, and a command that
changes state does not retry by default.
[Handle errors](../handle-errors.md) shows how to catch each class, and [Exit
codes](../../reference/exit-codes.md) lists every code.

## Signature verification

`ocx` decides whether it verifies the signature of a package before it installs
the package.
The publishers that the index lists, the registry settings and the trust
policies in the host `config.toml` all count.
The SDK reads none of them, so it cannot tell you in advance whether the check
applies.
Run the call and catch the error.

`PackageInstallArgs` and `PackagePullArgs` carry one optional boolean, `verify`.
Left unset, it sends no flag, and `ocx` keeps its own default, which is on.
`verify=False` skips the check, and so does the `OCX_NO_VERIFY` variable.
`verify=True` asks for the check even when `OCX_NO_VERIFY` is set.
It adds no rule of its own, so the same settings still decide which packages
`ocx` checks.

The SDK passes `OCX_NO_VERIFY` through like any variable.
To keep a distant CI layer from opting out, call
`ocx.without_env(OCX_NO_VERIFY.name)`.

## What the SDK does not cover

- It does not protect a secret from a tool that you run through `exec`.
  That tool inherits the environment.
- It does not hide a secret that `ocx` prints on its own at trace level.
- It does not check the origin of a download beyond `https` and the checksum.
- It does not keep the credential store on disk safe.
  Keep the directory that holds it at mode `0700`.

[Check the ocx version](../check-ocx-version.md) explains how the SDK refuses a
binary that it does not support.
