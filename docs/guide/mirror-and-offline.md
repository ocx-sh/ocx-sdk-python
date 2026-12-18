<!-- doc_type: how-to -->
<!-- doc_tier: integration -->

# Install ocx from a mirror

This page shows how to download the `ocx` binary from your own servers, and
how to keep a build off the public network.
You need an internal HTTPS host for the files, and `bootstrap.ensure` from
[Provide an ocx binary](provide-ocx.md).

## What a download needs

`bootstrap.ensure` fetches a manifest called `dist.json`.
The manifest names a release archive and its sha256 digest.
The SDK then downloads the archive and checks the digest before it runs
anything.

Two options move those fetches to your servers.
`dist_url` is where the manifest comes from.
`mirror_url` is where the archives come from.
The archive URL becomes `<mirror_url>/<tag>/<filename>`.

Both URLs must use `https` and carry no user name or password.
A mirror moves bytes and never revalidates them.
The digest still comes from the manifest.

<!-- doc-norun: needs a mirror origin and a CA bundle -->
```python-norun
from ocx_sdk import bootstrap

found = bootstrap.ensure(
    bootstrap.Options(
        dist_url="https://mirror.example.com/ocx/dist.json",
        mirror_url="https://mirror.example.com/ocx",
        ca_bundle="/etc/ssl/corp/root.pem",
    )
)
ocx = found.into_ocx()
```
<!-- /doc-norun -->

`ca_bundle` names a PEM file that replaces the trust store for these
downloads.
It changes who may serve the bytes, never which bytes are accepted.
A file that is not valid PEM raises `CaBundleError`.

`ensure` reads `HTTPS_PROXY`, then `ALL_PROXY`, and `NO_PROXY` from the
environment.
It supports `http` and `https` proxy URLs.
An `https` proxy gets a TLS connection first, then a `CONNECT` tunnel.
Credentials in the proxy URL go to the proxy only.

## Vendor the manifest

A build with no route to `setup.ocx.sh` serves its own copy of the manifest.
Copy the file, then publish it under a name made from its digest.
When the URL ends in `<64 hex characters>.json`, the SDK hashes the body and
refuses it if the digest differs.
A stale or edited copy then fails at download time.

The manifest is a JSON object with `schema` set to 1.
`latest` names the current stable version.
Each row of `releases` names one archive for one platform.

<!-- doc-norun: a data shape, not code -->
```json
{
  "schema": 1,
  "latest": { "version": "0.7.0" },
  "releases": [
    {
      "version": "0.7.0",
      "tag": "v0.7.0",
      "target": "x86_64-unknown-linux-gnu",
      "filename": "ocx-x86_64-unknown-linux-gnu.tar.gz",
      "sha256": "<64 hex characters of the archive>",
      "url": "https://github.com/ocx-sh/ocx/releases/download/v0.7.0/ocx-x86_64-unknown-linux-gnu.tar.gz"
    }
  ]
}
```
<!-- /doc-norun -->

The manifest may be at most 1 MiB.
The `tag` and `filename` fields must be plain names.
Archives are `.tar.gz` or `.zip`.

## Set the options with variables

Each option reads its `OCX_INSTALL_*` variable when you pass no value.
An explicit value wins, and an empty variable counts as unset.

| Variable | Option | Effect |
| --- | --- | --- |
| `OCX_INSTALL_VERSION` | `version` | Download this exact release. |
| `OCX_INSTALL_DIST_URL` | `dist_url` | Fetch the manifest from this URL. |
| `OCX_INSTALL_MIRROR_URL` | `mirror_url` | Fetch archives from this mirror. |
| `OCX_INSTALL_CA_BUNDLE` | `ca_bundle` | Trust this PEM file. |
| `OCX_INSTALL_FORCE` | `force` | Install again when set to `1`, `true` or `yes`, unless `force` is set. |

A CI image that sets these variables points every build at the mirror with no
code change.

## Work offline

`bootstrap.discover` never opens a connection.
It tries `OCX_BINARY_PIN`, then `PATH`, then the bootstrap cache, highest
version first.
So a job that finds its binary there needs no network.
Seed the cache once with `ensure`, and name the directory with
`Options(cache_dir=...)` when the default is not writable.
Pass `GlobalOptions(offline=True)` to the `ocx` calls themselves, as
[Run a hermetic job](hermetic-ci.md) shows.

## Next reading

- [Provide an ocx binary](provide-ocx.md): adopt a binary first, download only
  on request.
- [Run a hermetic job](hermetic-ci.md): keep ambient variables from steering a
  download.
- [Security](concepts/security.md): the rules every download follows.
