<!-- doc_type: reference -->
<!-- doc: ref-command-map -->

# Command map

Every `ocx` command has one method on `Ocx`.
The method name is the command words joined by underscores.
The one exception is `import`, which is `Ocx.import_` because `import` is a
Python keyword.

Each method returns a result type, and the result type decides the support tier.
A test reads each table row against the generated `Ocx` method, so the tables
cannot drift from the code.

Tier legend:

| Tier | Meaning |
| --- | --- |
| typed | The method returns a result struct, or `None` for a command with no report. |
| outcome | The method returns `Outcome[...]`: a decoded report for a command that succeeded (`Success`) or for one that failed after it wrote a report (`Failed`). |
| raw | The method returns `Raw`: the captured stdout, with no decoded report. |
| passthrough | The command hands stdio to a child program. The method returns `Raw`, and the SDK never retries it. |

## Top-level commands

| Command | `Ocx` method | Result type | Tier |
| --- | --- | --- | --- |
| `ocx about` | `Ocx.about` | `About` | typed |
| `ocx add` | `Ocx.add` | `LockReport` | typed |
| `ocx clean` | `Ocx.clean` | `Clean` | typed |
| `ocx env` | `Ocx.env` | `Raw` | raw |
| `ocx exec` | `Ocx.exec` | `Raw` | passthrough |
| `ocx export` | `Ocx.export` | `ExportReport` | typed |
| `ocx import` | `Ocx.import_` | `ImportReport` | typed |
| `ocx init` | `Ocx.init` | `None` | typed |
| `ocx inspect` | `Ocx.inspect` | `Outcome[InspectReport]` | outcome |
| `ocx lock` | `Ocx.lock` | `Raw` | raw |
| `ocx login` | `Ocx.login` | `LoginResult` | typed |
| `ocx logout` | `Ocx.logout` | `LogoutResult` | typed |
| `ocx pull` | `Ocx.pull` | `Raw` | raw |
| `ocx remove` | `Ocx.remove` | `LockReport` | typed |
| `ocx status` | `Ocx.status` | `StatusReport` | typed |
| `ocx update` | `Ocx.update` | `Raw` | raw |
| `ocx upgrade` | `Ocx.upgrade` | `Raw` | raw |
| `ocx vendor` | `Ocx.vendor` | `VendorReport` | typed |
| `ocx version` | `Ocx.version` | `Raw` | raw |

## Package commands

| Command | `Ocx` method | Result type | Tier |
| --- | --- | --- | --- |
| `ocx package announce` | `Ocx.package_announce` | `AnnounceReport` | typed |
| `ocx package attest` | `Ocx.package_attest` | `Raw` | raw |
| `ocx package cascade check` | `Ocx.package_cascade_check` | `Outcome[PackageCascadeCheck]` | outcome |
| `ocx package cascade repair` | `Ocx.package_cascade_repair` | `Outcome[PackageCascadeRepair]` | outcome |
| `ocx package claim` | `Ocx.package_claim` | `ClaimReport` | typed |
| `ocx package copy` | `Ocx.package_copy` | `Outcome[CopyReport]` | outcome |
| `ocx package create` | `Ocx.package_create` | `None` | typed |
| `ocx package deps` | `Ocx.package_deps` | `Raw` | raw |
| `ocx package description pull` | `Ocx.package_description_pull` | `PackageDescriptions` | typed |
| `ocx package description push` | `Ocx.package_description_push` | `None` | typed |
| `ocx package deselect` | `Ocx.package_deselect` | `Removed` | typed |
| `ocx package env` | `Ocx.package_env` | `Raw` | raw |
| `ocx package exec` | `Ocx.package_exec` | `Raw` | passthrough |
| `ocx package export` | `Ocx.package_export` | `ExportReport` | typed |
| `ocx package import` | `Ocx.package_import` | `ImportReport` | typed |
| `ocx package inspect` | `Ocx.package_inspect` | `Outcome[InspectReport]` | outcome |
| `ocx package install` | `Ocx.package_install` | `Installs` | typed |
| `ocx package prune` | `Ocx.package_prune` | `Outcome[PruneOutcome]` | outcome |
| `ocx package pull` | `Ocx.package_pull` | `Paths` | typed |
| `ocx package push` | `Ocx.package_push` | `Outcome[PushReport]` | outcome |
| `ocx package receipt` | `Ocx.package_receipt` | `PackageReceipt` | typed |
| `ocx package sbom` | `Ocx.package_sbom` | `Raw` | raw |
| `ocx package select` | `Ocx.package_select` | `Installs` | typed |
| `ocx package sign` | `Ocx.package_sign` | `Raw` | raw |
| `ocx package test` | `Ocx.package_test` | `Raw` | passthrough |
| `ocx package uninstall` | `Ocx.package_uninstall` | `Removed` | typed |
| `ocx package vendor` | `Ocx.package_vendor` | `VendorReport` | typed |
| `ocx package verify` | `Ocx.package_verify` | `VerificationReport` | typed |
| `ocx package which` | `Ocx.package_which` | `LocatedPaths` | typed |

## Config commands

| Command | `Ocx` method | Result type | Tier |
| --- | --- | --- | --- |
| `ocx config push` | `Ocx.config_push` | `PushReport` | typed |
| `ocx config setup` | `Ocx.config_setup` | `ConfigSetupData` | typed |
| `ocx config test` | `Ocx.config_test` | `ConfigTestData` | typed |
| `ocx config update` | `Ocx.config_update` | `Outcome[ConfigUpdateData]` | outcome |
| `ocx config upgrade` | `Ocx.config_upgrade` | `Outcome[ConfigUpgradeReport]` | outcome |
| `ocx config why` | `Ocx.config_why` | `ConfigWhyReport` | typed |

## Index commands

| Command | `Ocx` method | Result type | Tier |
| --- | --- | --- | --- |
| `ocx index catalog` | `Ocx.index_catalog` | `Catalog` | typed |
| `ocx index list` | `Ocx.index_list` | `Tags` | typed |
| `ocx index regenerate` | `Ocx.index_regenerate` | `RegenerateReport` | typed |
| `ocx index sign` | `Ocx.index_sign` | `IndexSignReport` | typed |
| `ocx index sync` | `Ocx.index_sync` | `Raw` | raw |
| `ocx index update` | `Ocx.index_update` | `None` | typed |

## Patch commands

| Command | `Ocx` method | Result type | Tier |
| --- | --- | --- | --- |
| `ocx patch freeze` | `Ocx.patch_freeze` | `PatchFreezeReport` | typed |
| `ocx patch publish` | `Ocx.patch_publish` | `PatchPublishReport` | typed |
| `ocx patch push` | `Ocx.patch_push` | `PushReport` | typed |
| `ocx patch sync` | `Ocx.patch_sync` | `Outcome[PatchSyncReport]` | outcome |
| `ocx patch test` | `Ocx.patch_test` | `Raw` | passthrough |
| `ocx patch why` | `Ocx.patch_why` | `PatchWhyReport` | typed |

## Self commands

| Command | `Ocx` method | Result type | Tier |
| --- | --- | --- | --- |
| `ocx self activate` | `Ocx.self_activate` | `Raw` | raw |
| `ocx self setup` | `Ocx.self_setup` | `SelfSetupData` | typed |
| `ocx self update` | `Ocx.self_update` | `Raw` | raw |

## Shell commands

| Command | `Ocx` method | Result type | Tier |
| --- | --- | --- | --- |
| `ocx shell` | `Ocx.shell` | `Raw` | passthrough |
| `ocx shell allow` | `Ocx.shell_allow` | `None` | typed |
| `ocx shell completion` | `Ocx.shell_completion` | `Raw` | raw |
| `ocx shell revoke` | `Ocx.shell_revoke` | `None` | typed |
| `ocx shell state` | `Ocx.shell_state` | `Raw` | raw |

## Launcher commands

| Command | `Ocx` method | Result type | Tier |
| --- | --- | --- | --- |
| `ocx launcher exec` | `Ocx.launcher_exec` | `Raw` | passthrough |
| `ocx launcher shim` | `Ocx.launcher_shim` | `Raw` | passthrough |

## Direnv commands

| Command | `Ocx` method | Result type | Tier |
| --- | --- | --- | --- |
| `ocx direnv export` | `Ocx.direnv_export` | `Raw` | raw |
| `ocx direnv init` | `Ocx.direnv_init` | `None` | typed |
