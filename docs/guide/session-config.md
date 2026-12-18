<!-- doc_type: how-to -->
<!-- doc_tier: everyday -->

# Configure a session

This page shows how to set `OCX_*` variables for one client and keep a secret
out of your logs.
A `Session` collects the variables and applies them to an `Ocx`.
You need an `ocx` binary, as [Make your first call](quickstart.md) shows.

## Set variables on a client

A `Session` takes a name from `ocx_sdk.env` and a string value.
The SDK checks the name and passes the value to `ocx` unparsed.
`apply` returns a new client that carries every variable.

```python-run
# doc: session-offline
from ocx_sdk import Ocx
from ocx_sdk.env import OCX_FROZEN, OCX_OFFLINE
from ocx_sdk.session import Session

session = Session().var(OCX_OFFLINE, "1").var(OCX_FROZEN, "1")
print(session)

ocx = session.apply(Ocx.discover())
print(f"ocx {ocx.about().version}")
```

<!-- output: session-offline -->
```text
Session(environment=[('OCX_OFFLINE', '1'), ('OCX_FROZEN', '1')])
ocx 0.7.0
```

Each name is one constant in `ocx_sdk.env`, so a typo fails at import.
Writing a name twice keeps the last value.
`ocx` itself reads the value, so it decides what `"1"` means.

## Hide a secret

`Session.secret` records a value that `repr` never shows.
Use it for a token or a password.
A name that `ocx` documents as secret, such as a registry token, is hidden even
when you set it with `var`.

```python-run
# doc: session-secret
from ocx_sdk.env import OCX_AUTH_REGISTRY_TOKEN, OCX_OFFLINE
from ocx_sdk.session import Session

token_name = OCX_AUTH_REGISTRY_TOKEN.fill("ghcr_io")
session = Session().var(OCX_OFFLINE, "1").secret(token_name, "s3cret")
print(session)
```

<!-- output: session-secret -->
```text
Session(environment=[('OCX_OFFLINE', '1'), ('OCX_AUTH_ghcr_io_TOKEN', '<redacted>')])
```

The hidden value still reaches `ocx` in the child environment.
Only the printed form of the session and the client hides it.

## Name a per-registry variable

Some variables carry a registry in the name, such as `OCX_AUTH_{REGISTRY}_TOKEN`.
These are patterns, and `fill` puts a segment into the placeholder.
The SDK never changes that segment.
`registry_slug` turns a registry name into the form `ocx` reads: every
character outside `A-Z`, `a-z` and `0-9` becomes `_`, and the case stays.

```python-run
# doc: session-slug
from ocx_sdk.env import OCX_AUTH_REGISTRY_TOKEN
from ocx_sdk.session import registry_slug

slug = registry_slug("ghcr.io")
print(slug)
print(OCX_AUTH_REGISTRY_TOKEN.fill(slug))
```

<!-- output: session-slug -->
```text
ghcr_io
OCX_AUTH_ghcr_io_TOKEN
```

Pass that name to `Session.secret` with the token as its value.

## Keep provision separate

A session configures a client that already has a binary.
Finding or downloading the binary is a separate step, which
[Provide an ocx binary](provide-ocx.md) covers.
Session variables never decide which binary runs.

## Next reading

- [Environment variables](../reference/environment.md): every public `OCX_*`
  name and what it does.
- [Handle errors](handle-errors.md): branch on the exit code and the detail
  slug.
- [Security](concepts/security.md): how the SDK treats secrets and input.
