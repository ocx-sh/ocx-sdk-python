<!-- doc_type: landing -->
<!-- doc_tier: first-steps -->

# ocx-sdk

Call the `ocx` package manager from Python through typed, blocking methods,
with no runtime dependencies.

## Install

You need Python 3.12 or later and an `ocx` binary on your `PATH`.
The SDK can also download one for you.

<!-- doc-norun: installs from a package index over the network -->
```bash-norun
uv add ocx-sdk
```
<!-- /doc-norun -->

## Start here

- [Make your first call](guide/quickstart.md)
- [Provide an ocx binary](guide/provide-ocx.md)

## Run tools

- [Lock and pull a project](guide/projects.md)
- [Run pinned tools from a script](guide/run-pinned-tools.md)
- [Read a project's environment](guide/project-environment.md)
- [Test against a pinned tool in pytest](guide/pytest-fixture.md)
- [Resolve for another platform](guide/cross-platform.md)
- [Replace a hand-rolled subprocess wrapper](guide/from-subprocess.md)
- [Publish a package](guide/publish-a-package.md)

## Handle calls and errors

- [Handle errors](guide/handle-errors.md)
- [Retry calls](guide/retry-calls.md)
- [Configure a session](guide/session-config.md)
- [Run calls under asyncio and cancel them](guide/async-and-cancel.md)
- [Fix an error](guide/troubleshooting.md)

## Look something up

- [API reference](reference/api.md): every public symbol, generated from
  docstrings.
- [Command map](reference/command-map.md): every `ocx` command and its SDK
  method.
- [Environment](reference/environment.md): every variable the SDK reads or
  writes.
- [Exit codes](reference/exit-codes.md): every exit code and its exception.
- [Why a wrapper](guide/concepts/why-a-wrapper.md): why the SDK drives the CLI
  instead of reimplementing it.

:::warning[Pre-1.0: the API may change between minor versions]
Breaking changes ship without migration shims.
Pin the SDK version, and read the [changelog](changelog.md) before you
upgrade.
:::

## See also

- [Source on GitHub](https://github.com/ocx-sh/ocx-sdk-python)
- [ocx, the binary package manager](https://github.com/ocx-sh/ocx)
- [The OCX project portal](https://ocx.sh)
