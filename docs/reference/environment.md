<!-- doc_type: reference -->
<!-- doc: ref-environment -->

# Environment variables

The environment variables that `ocx` documents as public.
`ocx_sdk.env.PUBLIC` holds one `EnvVar` per variable, and this page lists the
same set.
A test reads every row against `env.PUBLIC`, so a variable cannot be added or
dropped without the page changing.

The Value column is the kind of value the variable takes.
The Secret column is `yes` when the value stays out of logs and `repr`.
`env.is_secret(name)` answers the same question for one name.
In a name such as `OCX_AUTH_{REGISTRY}_TOKEN`, `{REGISTRY}` stands for the slug
of one registry.

## Registry authentication

| Variable | Value | Secret |
| --- | --- | --- |
| `OCX_AUTH_{REGISTRY}_TOKEN` | string | yes |
| `OCX_AUTH_{REGISTRY}_TYPE` | choice | no |
| `OCX_AUTH_{REGISTRY}_USER` | string | no |

## Signing and forge credentials

| Variable | Value | Secret |
| --- | --- | --- |
| `OCX_ANNOUNCE_GIT_TOKEN` | string | yes |
| `OCX_ANNOUNCE_GIT_USERNAME` | string | no |
| `OCX_ANNOUNCE_TOKEN` | string | yes |
| `OCX_EXTRA_CA_CERTS` | path_or_pem | no |
| `OCX_IDENTITY_TOKEN` | string | yes |
| `OCX_KEY_PASSWORD` | string | yes |
| `OCX_SIGNING_KEY` | string | yes |
| `OCX_SIGSTORE_TRUSTED_ROOT` | path | no |

## Registries and indexes

| Variable | Value | Secret |
| --- | --- | --- |
| `OCX_ALLOW_YANKED` | bool | no |
| `OCX_DEFAULT_REGISTRY` | string | no |
| `OCX_FROZEN` | bool | no |
| `OCX_INDEX` | path | no |
| `OCX_INSECURE_REGISTRIES` | host_list | no |
| `OCX_JOBS` | integer | no |
| `OCX_MIRRORS` | json | no |
| `OCX_OFFLINE` | bool | no |
| `OCX_REMOTE` | bool | no |

## Paths and caches

| Variable | Value | Secret |
| --- | --- | --- |
| `OCX_BINARY_PIN` | path | no |
| `OCX_BLOB_CACHE_DIR` | path | no |
| `OCX_BLOB_DIR` | path_list | no |
| `OCX_HOME` | path | no |
| `OCX_LAZY_MODE` | choice | no |
| `OCX_LAZY_REPORT` | choice | no |
| `OCX_RECORDS_DIR` | path | no |
| `OCX_RECORDS_NAME` | string | no |

## Configuration and projects

| Variable | Value | Secret |
| --- | --- | --- |
| `OCX_CEILING_PATH` | path | no |
| `OCX_CONFIG` | path_list | no |
| `OCX_MANAGED_CONFIG` | string | no |
| `OCX_NO_CONFIG` | bool | no |
| `OCX_NO_CONFIG_REFRESH` | bool | no |
| `OCX_NO_PROJECT` | bool | no |
| `OCX_PATCHES` | json | no |
| `OCX_PATCH_SNAPSHOT` | path | no |
| `OCX_PROJECT` | path | no |
| `OCX_VENDOR_PATCHES` | bool | no |

## Toolchain, shell and updates

| Variable | Value | Secret |
| --- | --- | --- |
| `OCX_CONSENT_NAMESPACES` | string | no |
| `OCX_CONSENT_PATHS` | path_list | no |
| `OCX_NO_CODESIGN` | bool | no |
| `OCX_NO_COMPLETION` | bool | no |
| `OCX_NO_CONSENT` | bool | no |
| `OCX_NO_HOOK` | bool | no |
| `OCX_NO_MODIFY_PATH` | bool | no |
| `OCX_NO_UPDATE_CHECK` | bool | no |
| `OCX_NO_VERIFY` | bool | no |
| `OCX_SELF_UPDATE` | choice | no |
| `OCX_TOOLCHAIN_ACTIVATE` | choice | no |
| `OCX_TOOLCHAIN_DIR` | path | no |
| `OCX_TOOLCHAIN_PINNED` | tri_bool | no |
| `OCX_TOOLCHAIN_UPDATE` | choice | no |
| `OCX_UPDATE_CHECK_INTERVAL` | string | no |

## Output, logging and telemetry

| Variable | Value | Secret |
| --- | --- | --- |
| `OCX_LOG_CONSOLE` | string | no |
| `OCX_LOG_LEVEL` | string | no |
| `OCX_QUIET` | bool | no |
| `OCX_TELEMETRY` | choice | no |
| `OCX_TELEMETRY_HEADERS` | string | yes |
