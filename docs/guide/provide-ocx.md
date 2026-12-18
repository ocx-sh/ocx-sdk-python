<!-- doc_type: how-to -->
<!-- doc_tier: first-steps -->

# Provide an ocx binary

This page shows how to get a usable `ocx` binary into your program.
You need Python 3.12 or later and the SDK installed.
The `ocx` binary is optional: the SDK can download one when you ask.

## Adopt a binary you already have

`bootstrap.discover()` looks for an `ocx` binary and never opens a connection.
It reports the first acceptable one.
The example needs an `ocx` binary from the pin, `PATH` or the SDK cache.

```python-run
# doc: provide-discover
from ocx_sdk import bootstrap

found = bootstrap.discover()
print(f"source: {found.source}")
print(f"version: {found.version}")
```

<!-- output: provide-discover -->
```text
source: pin
version: 0.7.0
```

`discover()` tries these sources in order:

1. The binary that `OCX_BINARY_PIN` names (`source` is `pin`).
   A pin that cannot be used raises `PinRejectedError`.
   The pin decides alone.
2. The first `ocx` on `PATH` (`path`).
3. The SDK cache, highest version first (`cache`).

A candidate is accepted when it answers the handshake and its contract
matches the one this SDK was generated for.
When none is acceptable, `discover()` raises `NoCandidateError`.
The error lists each rejected candidate and the reason.

`found.into_ocx()` returns an `Ocx` for the binary, with the handshake
reused.

## Download a binary on request

`bootstrap.ensure()` runs `discover()` first.
It downloads only when `discover()` finds nothing, or when forced.
Nothing downloads unless you call `ensure()`.

`force=True` forces a download.
An explicit `True` or `False` overrides `OCX_INSTALL_FORCE`.
The default, `None`, forces only when that variable is set to true.

<!-- doc-norun: downloads from the https dist origin -->
```python-norun
from ocx_sdk import bootstrap

found = bootstrap.ensure()
ocx = found.into_ocx()
```
<!-- /doc-norun -->

A download takes the version in `Options(version=...)`, else the highest
version of `Options(channel=...)`, else the version this SDK release was
tested with (`bootstrap.TESTED_OCX`).
The SDK checks the following before it keeps a download:

- Every URL is `https` and carries no credentials.
  A redirect to another scheme is refused.
- The archive hashes to the `sha256` of its manifest row.
  A mismatch raises `ChecksumMismatchError` and installs nothing.
- The binary answers the handshake and passes the same acceptance checks as
  `discover()`.

The SDK installs below its cache directory only.
It never runs `ocx self setup` and never edits `PATH` or a shell profile.
Put the binary on `PATH` yourself if other programs need it.

## Choose where the binary comes from

Pass a `bootstrap.Options` to `discover()` or `ensure()`.
Each field falls back to its `OCX_INSTALL_*` variable, then to a default.
An empty variable counts as unset.

| Field | Variable | Effect |
| --- | --- | --- |
| `version` | `OCX_INSTALL_VERSION` | Download and accept this exact version. |
| `dist_url` | `OCX_INSTALL_DIST_URL` | The `dist.json` manifest URL. |
| `mirror_url` | `OCX_INSTALL_MIRROR_URL` | Serve archives from a mirror. |
| `ca_bundle` | `OCX_INSTALL_CA_BUNDLE` | A PEM file trusted instead of the system store. |
| `force` | `OCX_INSTALL_FORCE` | `True` downloads even when a binary is acceptable. `None` reads the variable. |
| `channel` | none | `Channel.STABLE` or `Channel.NEXT`. |
| `min_version` | none | Reject a binary below this `X.Y.Z`. |
| `cache_dir` | none | The cache root, instead of the per-OS directory. |

Acceptance compares the core `X.Y.Z` only.
A pre-release and a build part are ignored on both sides.
So `0.7.0-canary_20261218035023` meets both `version="0.7.0"` and `min_version="0.7.0"`.
The contract check still applies to it.

`Options.environment` names the variable snapshot.
When it is unset, the SDK copies `os.environ` once per call.

## Next reading

- [Command map](../reference/command-map.md): the method and result type for
  every `ocx` command.
- [Make your first call](quickstart.md): call `ocx` through a typed method.
- [Run pinned tools](run-pinned-tools.md): pull a project's toolchain and run a
  tool from it.
- [Security](concepts/security.md): what the checksum protects and where it
  stops.
