# Research: Python rebuild residual map

Date: 2026-12-18
Expires: 2027-03-18
Triggered by: hex-architect, Python SDK rebuild

## Scope and method

The three earlier artifacts in `.agents/research/` are not repeated: the Rust reference map, the Python state inventory and the prior-art survey.
This file maps the residual ground only.
Every claim cites `path:line`. Paths without a prefix belong to this repository. `../ocx-sdk-rust/` is the Rust sibling.
"Read" means read in this session. "Ran" means a command was run in this session. Inferences are marked "inferred".
Nothing outside this file was changed.

## Direct answer

- The Rust SDK is blocking, sync only, and 75 of its command methods plus 280 report types are generated. Hand code is `session`, `retry` and `bootstrap`.
- Python must copy that split. The clause table below shows what each clause demands of Python and what has no gate yet.
- The Python repo is a hand-written wrapper today. Its taskfile has none of the Rust `sdkgen`, `family`, `scripts` or bindings namespaces. Its `ocx.toml` has no `ocx` or `sdkgen` binding.
- Published `ocx.sh/ocx/cli` has 0.7.0 only as canary tags. `ghcr.io/ocx-sh/ocx/sdkgen` has two canary tags. The local `ocx` is 0.6.8.
- A Python generator backend does not exist in any published sdkgen. The discussion makes building it part of this run.

## (a) The family contract as it binds Python

Sources: `.claude/rules/ocx-sdk.md:22-45`, `.claude/skills/ocx-sdk-reference/contract.md`, `.claude/skills/ocx-sdk-reference/languages.md:34-44`, `.claude/skills/ocx-sdk-reference/gates.md:45-47`.
The rule says each clause "either names a check you can run, or says `unverified: reading heuristic`" (`.claude/rules/ocx-sdk.md:5-6`).
An unverified row never blocks (`.claude/rules/ocx-sdk.md:75-78`).

| ID | What Python must do | Gate the contract names | Python state per `languages.md` |
|---|---|---|---|
| SDK-WRAP-01 | Drive the binary. No reference parsing, path, slug, digest or state merge of its own. | None. Unverified: reading heuristic (`contract.md:13`). | Allowed carve-outs: `[env]` merge and registry slug (`languages.md:44`). |
| SDK-GEN-01 | Never hand-edit the generated wire and process layer. | Regenerate and diff (`contract.md:21`). | Exempt until a Python backend exists (`ocx-sdk.md:21`, `languages.md:38`). |
| SDK-DEC-01 | Decode by the shared corpus: keep unknown enum values, ignore unknown properties, leave optionals unset, exact ints to 2^53-1, refuse schema mismatch. | Decode cases of the corpus (`contract.md:29`). | No harness. Unverified (`languages.md:39`). |
| SDK-SPAWN-01 | No shell, environment as the spawn cases say, secrets on stdin, bounded output, cancellation. | Spawn cases (`contract.md:37`). | No harness. Unverified (`languages.md:39`). |
| SDK-VER-01 | Refuse before spawn on a contract-version mismatch or a binary below the generated minimum. | Integration run against an older binary (`contract.md:45`). | Version floor only, no handshake, no older-binary test (`languages.md:40`). |
| SDK-SURF-01 | Two surfaces: provision and session config. Session names are typed over generated name constants, values pass through unparsed. | Test that every session name is a public variable of the generated manifest, and provision reads only its own variables (`contract.md:53`). | Not mentioned in the Python section. No check exists. |
| SDK-PROV-01 | Adopt an existing binary first. Download only on an explicit call. sha256, https only, `OCX_INSTALL_*` grammar. Never run `ocx self setup`, never edit PATH or a profile. | Provision tests and the parity test against the `www-setup` knob list (`contract.md:61`). | Not mentioned in the Python section. Provision tests exist in `tests/unit/test_bootstrap.py`. No parity test was found (inferred from the Rust file `../ocx-sdk-rust/tests/fixtures/www-setup-knobs.toml`, which has no Python twin). |
| SDK-ERR-01 | Branch on exit code and detail slug, never the message. Tolerate unknown values. | Corpus error cases plus a grep for message reads outside the generated layer (`contract.md:69`). | Corpus part unverified (`languages.md:39`). The grep is not wired. |
| SDK-RETRY-01 | Retry only `retryable` errors. No retry of mutating commands by default. No retry of exec or spawn children. Share the default schedule. | None shared. Each SDK has own unit tests. Schedule is unverified (`contract.md:77`). | Not mentioned. Own unit tests in `tests/unit/test_retry.py`. |
| SDK-IDIOM-01 | Thin hand layer. No third-party runtime dependency beyond the serialization libraries named in the repo's deviation rule. | Dependency gate on the default build (`contract.md:85`). | Check by reading `dependencies` in `pyproject.toml`. It is `[]` today (`pyproject.toml:22`). No task runs it (`languages.md:42`). |
| SDK-API-01 | Stable API. Additive contract change means non-breaking release. Required arguments are constructor parameters, optional ones are setters. | API-diff against the last release (`contract.md:93`). | No tool chosen. Unverified for Python (`languages.md:41`). The discussion recommends Griffe `check` (`.agents/discussions/sdk-family-rebuild.md:279-282`). |

Points that bind the architect:

- The two hand-written carve-outs named for Python are the `[env]` merge and the registry slug (`languages.md:44`). Today they live in `src/ocx_sdk/_envmodel.py` and in `_registry_slug` of `src/ocx_sdk/_env.py` (`.agents/discussions/sdk-family-rebuild.md:277-279`).
- The rule says a clause that cannot run in the language "says so in the repository's own rule. It does not drop the clause" (`.claude/rules/ocx-sdk.md:56-57`). So the Python deviation rule must list all eleven clauses with a check or an explicit unverified line.
- The deviation rule is referenced by SDK-IDIOM-01 (`.claude/rules/ocx-sdk.md:42`). It does not exist in this repo yet. `agent-config/` holds the old rules and has no deviation file.
- The `ocx` repo owns the gap list for retry: shared retry cases are "planned upstream" (`contract.md:77`).
- Rust is the only language with a gate for every row. Its table is `languages.md:11-23`. The gates block is `gates.md:9-37`.
- Gate names the Python deviation rule can reuse unchanged: regenerate-and-diff, conformance decode, conformance spawn, integration per binding, dependency gate, API diff (`.claude/rules/ocx-sdk.md:50-55`).
- `gates.md` for Python says "Not yet built" (`gates.md:47`). The rebuild should fill both `languages.md` and `gates.md` upstream in the bundle, not only locally. Installed copies are overwritten by grim (`../ocx-sdk-rust/scripts/doc_examples_rs.py:5-6` shows the same grim overwrite rule for an installed script).

## (b) Rust SDK public API surface

Crate `ocx-sdk` 0.1.1, edition 2024 (`../ocx-sdk-rust/Cargo.toml:2-4`).
Default build depends on `serde` and `serde_json` only (`../ocx-sdk-rust/Cargo.toml:30-31`).

### Layout and re-exports

- `../ocx-sdk-rust/src/lib.rs:5-8` mounts `src/generated/lib.rs` as a private module and glob re-exports it. The generator's own `lib.rs` decides the public surface.
- Hand modules sit at the root: `retry`, `session` (`lib.rs:14-15`) and `bootstrap` behind a feature (`lib.rs:17-18`).
- Hand types are not re-exported at the root. Callers write `ocx_sdk::session::Session` (ADR D1, `../ocx-sdk-rust/.agents/adrs/adr_ocx_sdk_rust_architecture.md:182-206`).
- The generated root has one public path per item (`../ocx-sdk-rust/src/generated/lib.rs:5-10`). Modules `contract`, `env`, `types` are public (`generated/lib.rs:11-12,16`). `commands`, `runtime`, `spawn`, `wire` are crate-private (`generated/lib.rs:10,14-15,17`).
- Root re-exports: `commands::*`, `CancelToken`, `Error`, `Handshake`, `Limits`, `Ocx`, `Outcome`, `Raw`, `Secret`, `Unknowns` (`generated/lib.rs:19-21`).

### API shape: sync, blocking

- Every `Ocx` method blocks. The spawn layer uses `std::process::Command` and OS threads (`../ocx-sdk-rust/src/generated/spawn.rs:10,13`). There is no `async` anywhere in `runtime.rs`.
- The ADR names async a non-goal. The first consumer on tokio is served by calling the blocking API from its own loop (ADR line 57 and D5 criterion "Reusable from an async loop", `adr_ocx_sdk_rust_architecture.md:57,341-352`).
- Timeout and cancel are generated: `Limits::timeout` and `CancelToken` (`generated/runtime.rs:231-270`).

### Generated (never hand-edited)

| Item | Role | Where |
|---|---|---|
| `Ocx` | One client per binary. `new(path)`, `discover()`, builders `with_env`, `with_secret_env`, `without_env`, `with_globals`, `with_limits`, `with_cancel`, `with_stderr_handler`, getter `binary()`, `handshake()`. | `generated/runtime.rs:290-448` |
| 75 command methods on `Ocx` | One per command, for example `about`, `add`, `env`, `exec`, `lock`, `package_install`, `package_push`, `pull`, `status`, `version`. Each takes `&self` and an `*Args` struct where the command has options, and returns `Result<Report, Error>`. | `generated/commands.rs:6817` onward |
| `GlobalOptions` | Options before the subcommand (`config`, `project`, `offline`, `frozen`, `jobs`, ...). Set through `Ocx::with_globals`. Fields private, setters `with_*`. | `generated/commands.rs:23-60` |
| About 77 `*Args` structs | Argument objects. Required values go in `new`, optional ones are `with_*` setters. | `generated/commands.rs:181` onward, ADR D2 (`adr_...:207-233`) |
| `Outcome<R>` | Result of a command that can print a report and still fail. `Success` or `Failed`. | `generated/runtime.rs:171` |
| `Raw` | Output of a command whose stdout is not one report: `exit_code`, `stdout`, `stderr`, `command`. Has `decode` and `into_outcome`. | `generated/runtime.rs:184-215` |
| `Error` | Enum: `BinaryNotFound`, `Spawn`, `Ocx(Box<ErrorDocument>)`, `Exited`, `ContractMismatch`, `Unsupported`, `InvalidArgument`, `Decode`, `OutputTooLarge`, `Cancelled`, `TimedOut`. Hand-written `Display` and `Error` impls. | `generated/runtime.rs:28-60,77,158` |
| `Limits`, `CancelToken`, `Handshake` | Output bounds and timeout, cooperative cancel, version plus contract numbers. | `generated/runtime.rs:231-300` |
| `Secret`, `Unknowns` | Secret bytes for stdin. Unknown-property bag, sealed. | `generated/wire.rs:118,121-127` |
| `types` | 280 public structs and enums, all `#[non_exhaustive]`, for example `About`, `LockReport`, `ErrorDocument` (`types.rs:6134`). | `generated/types.rs:14-18` |
| `env` | `EnvVar`, `EnvName`, `EnvPattern`, table `PUBLIC`, and 57 name constants such as `OCX_HOME`, `OCX_OFFLINE`. | `generated/env.rs:11,23,45,71,417` |
| `contract` | `MINIMUM_OCX = "0.6.4"`, `ERRORS`, `COMMANDS`, `PASSTHROUGH`, `MUTATING`, `REPORTS`, `command_version`, `report_version`, `decode_root`. | `generated/contract.rs:26-283` |
| `exit` (private) | Exit-code table and categories. | `generated/exit.rs` (681 lines) |

The ADR corrects one assumption. `MINIMUM_OCX` is "the oldest release that publishes the contract", not a floor the handshake enforces (`adr_...:28`). Treat a Python floor check as hand logic or a generator request.

### Hand-written

| Item | Role | Where |
|---|---|---|
| `session::Session` | Ordered env pairs. `new`, `var(EnvName, value)`, `secret(EnvName, value)`, `apply(Ocx) -> Ocx`. `Debug` redacts secrets. Infallible. | `../ocx-sdk-rust/src/session.rs:13-95` |
| `retry::RetryPolicy` | Builder: `with_attempts`, `with_initial_delay`, `with_max_delay`, `with_jitter`, `with_mutating`, `with_cancel`, `with_sleep`. Methods `should_retry`, `delay`. | `../ocx-sdk-rust/src/retry.rs:21-115` |
| `retry::is_retryable`, `retry::run` | Classify on the error's own command against generated command classes. `run(&policy, closure)` returns the last generated `Error`. | `retry.rs:176,192` |
| `bootstrap::discover`, `bootstrap::ensure` | Find an `ocx` from `OCX_BINARY_PIN`, `PATH` or cache. `ensure` downloads, verifies sha256 and installs on a miss or `force`. | `../ocx-sdk-rust/src/bootstrap/mod.rs:41,50` |
| `bootstrap::Options` | Builder: `with_version`, `with_channel`, `with_dist_url`, `with_mirror_url`, `with_ca_bundle`, `with_min_version`, `with_cache_dir`, `with_force`, `with_environment`. | `../ocx-sdk-rust/src/bootstrap/options.rs:60-122` |
| `bootstrap::Found`, `Source`, `Channel`, `Error`, `TESTED_OCX` | Result with `path`, `version`, `source`, `into_ocx`. Own error enum. Constant `"0.7.0"`. | `bootstrap/mod.rs:29-34`, `bootstrap/found.rs:56-77` |

Bootstrap internals are 8 modules, about 3,500 lines with tests: `archive`, `cache`, `discover`, `ensure`, `error`, `http`, `manifest`, `options` (`bootstrap/mod.rs:3-18`).
Its dependencies are `ureq`, `sha2`, `zip`, `tar`, `flate2`, behind the feature (`Cargo.toml:21-27`). Python replaces these with the standard library.

Shape rules to copy to Python, from ADR D2 and D7:

- Report types accept new fields without a break: `#[non_exhaustive]` in Rust, so a frozen dataclass with unknown-property capture in Python (inferred).
- Required arguments are constructor parameters. Optional ones are setters.
- `retry.run` returns the same error type it wraps, so wrapping changes no types (`adr_...:403-416`).
- The session takes generated name constants, not strings (`session.rs:26`, `generated/env.rs:23`).

## (c) The Rust SDK repo wiring

### Record: `Cargo.toml` `[package.metadata.ocx-sdk]`

- `sdkgen` is the image ref with tag and index digest: `ghcr.io/ocx-sh/ocx/sdkgen:0.7.0-canary_20261217191837@sha256:ee4496ba...` (`../ocx-sdk-rust/Cargo.toml:53`).
- `minimum-ocx = "0.7.0"` and `tested-ocx = "0.7.0"` (`Cargo.toml:54-55`).
- Python equivalent recommended: one `[tool.ocx-sdk]` table in `pyproject.toml` (`.agents/discussions/sdk-family-rebuild.md:306-309`).

### `ocx.toml` bindings (`../ocx-sdk-rust/ocx.toml`)

| Binding | Group | Ref | Purpose |
|---|---|---|---|
| `task` | default | `ocx.sh/go-task/task:3.53.1` (line 8) | Runs every gate. |
| `sdkgen` | lint | `ghcr.io/ocx-sh/ocx/sdkgen:0.7.0-canary_20261217191837` (line 18) | Generator and corpus. The tag must equal the `Cargo.toml` record. |
| `ocx` | test | `ocx.sh/ocx/cli:0.7.0-canary_20261215193821` (line 25) | The binary the integration suite is accepted against. |
| `ocx-previous` | test | `ocx.sh/ocx/cli:0.6.8_20261115222333` (line 26) | Newest 0.6.x. The suite expects refusal (SDK-VER-01). |
| others | lint, test, docs, release | prek, gitleaks, actionlint, grim, uv, cargo-deny, cargo-nextest, node, pnpm, git-cliff (lines 11-34) | Toolchain. |

The comment at `ocx.toml:23-24` says the suite runs once per `ocx.sh/ocx/cli` binding.
The accept or refuse verdict is decided by comparing the binding's core version with `tested-ocx` (`../ocx-sdk-rust/scripts/binding_plan.py:2-6`).

### Taskfile targets

Root `../ocx-sdk-rust/taskfile.yml:8-19` includes `rust`, `sdkgen`, `test`, `docs`, `release`, `family`, `tools`, `scripts` and a flattened `baseline`.

| Target | What it runs | Source |
|---|---|---|
| `sdkgen:generate` | Regenerates `src/generated/` from the record. | `taskfiles/sdkgen.taskfile.yml:4-7` |
| `sdkgen:check` | Regenerates into an empty dir and diffs bytes and file sets. | `sdkgen.taskfile.yml:8-11` |
| `sdkgen:corpus-check` | Vendored corpus against `PROVENANCE` and the generator's corpus. | `sdkgen.taskfile.yml:12-15` |
| `sdkgen:additive-proof` | Proves an additive contract change stays semver-clean. Rust specific. | `sdkgen.taskfile.yml:16-20` |
| `family:check` | `scripts/family_check.py`. | `taskfiles/family.taskfile.yml:4-7` |
| `test:binary` | Resolves a binding's `ocx` path from `ocx.toml`. | `taskfiles/test.taskfile.yml:4-28` |
| `test:conformance` | Corpus tests. | `test.taskfile.yml:47-50` |
| `test:integration` | Starts `registry:2` pinned by digest, then runs `scripts/run_bindings.py`. | `test.taskfile.yml:62-102` |
| `test:integration-free` | Same without a registry. Used by the deep tier. | `test.taskfile.yml:104-107` |
| `test:windows` | Windows host run from WSL, skipped when `OCX_WINTEST_DIR` is unset. | `test.taskfile.yml:32-40` |
| `scripts:test`, `scripts:records` | Unit tests of the scripts. Records agreement check. | `taskfiles/scripts.taskfile.yml:4-12` |
| `tools:install` | Pinned `cargo-semver-checks` and `cargo-shear` with sha256. | `taskfiles/tools.taskfile.yml:4-7` |
| `docs:check`, `docs:examples`, `docs:build`, `docs:a11y` | Docs gate. | `taskfiles/docs.taskfile.yml:6-42` |

Gate order in `ci:lint` (`../ocx-sdk-rust/taskfile.yml:41-56`): scripts tests, records, fmt, clippy, doc, deny, semver, package, publish dry run, shear, `family:check`, `sdkgen:check`, `sdkgen:corpus-check`.
`ci:test` (`taskfile.yml:58-70`) runs build, tests, compile-fail, conformance, bootstrap, docs, MSRV, MSRV unlocked and integration.
`ci:deep` (`taskfile.yml:86-93`) adds `test:deep`, the additive proof and cargo-deny advisories.

### Scripts in `../ocx-sdk-rust/scripts`

"Neutral" means the logic does not depend on Rust. It may still need a path or name edit.

| Script | Purpose | Language neutral |
|---|---|---|
| `sdkgen_check.py` | Regenerate and diff. Reads the record, checks the `ocx.lock` digest, supports a git record and `SDKGEN_SOURCE`. Header `sdkgen_check.py:1-9`, command line at lines 88-98 per the earlier Rust map. | Mostly. Needs the record location (`Cargo.toml`) and the `--lang` value changed. |
| `corpus_check.py` | Vendored corpus against `PROVENANCE` and the package's `SDKGEN_CORPUS`. Header lines 1-11. | Mostly. Reads the record from `Cargo.toml` (line 128). |
| `version_records.py` | Fails unless tested `ocx` and generator records agree across Cargo.toml, bootstrap constant, `ocx.toml`, README, docs, PROVENANCE. Header lines 1-13. | Shape yes, file list is Rust specific. |
| `binding_plan.py` | Lists `ocx` bindings with accept or refuse. Header lines 1-6. | Mostly. Reads `tested-ocx` from `Cargo.toml`. |
| `run_bindings.py` | Runs the integration suite once per binding. Sets `OCX_SDK_TEST_BINARY`, `OCX_SDK_TEST_EXPECT`, `OCX_SDK_TEST_CORE`. Header lines 1-14. | Shape yes. Calls nextest. |
| `family_check.py` | Source and dependency rules: no `Command::new`, no `.message`, only `serde`, no machine writes in bootstrap. Lines 14-69. | Rules yes, regexes and the `cargo tree` call are Rust specific. |
| `doc_examples_rs.py` | Adds the `.rs` row to the installed `doc_examples.py`. Header lines 1-8. | No. A `.py` row already exists in the installed script (inferred from "adds the `.rs` row"). |
| `additive_contract.py` | Additive contract proof with `cargo semver-checks`. Header lines 1-11. | No. |
| `semver_baseline.py` | Baseline revision for `cargo semver-checks`. Header lines 1-9. | No. |
| `install_tool.py` | Installs pinned `cargo-semver-checks` and `cargo-shear` with sha256. | No. |
| `nextest_run.py` | Wraps nextest, copies JUnit to `target/reports/junit/`. Header lines 1-10. | No. |
| `clippy_ratchet.py` | Per-code clippy warning ratchet with a `generated:` key. Header lines 1-9. | No. The idea transfers to a ruff or pyright ratchet. |
| `compile_fail_check.py` | Checks every `compile_fail` doctest fails with its pinned code. | No. |
| `msrv_unlocked.sh` | MSRV build without `Cargo.lock`. | No. |
| `wintest.sh` | Windows run from WSL. Header lines 1-14. | Shape yes. |
| `tests/` | 13 unit-test files for the scripts (`ls scripts/tests`). | Per script. |

### CI workflows (`../ocx-sdk-rust/.github/workflows`)

| File | Trigger | Jobs |
|---|---|---|
| `verify-basic.yml` | PR, push, dispatch (lines 4-9) | `lint` (18), `test` (38), `docs` (67), `basic-gate` (90). Each runs the matching `task ci:*`. |
| `verify-deep.yml` | Nightly cron `33 3 * * *`, dispatch, labelled PR (lines 4-15) | `deep` on ubuntu, macos, windows (21-39), then `nightly-red` (55). Runs `task ci:deep`. |
| `release.yml` | `workflow_dispatch` with a `version` input (lines 5-10) | `verify` (29), `publish` (65). A dry run is the default. |
| `deploy-site.yml` | push, dispatch (lines 6-16) | `deploy` (21). Runs `task ci:docs`. |
| `claude.yml`, `issues.yml` | Template-owned | Review and Discord ping. |

The Python repo has the same set, so the wiring is not the gap (see (d)).

### Test tiers

- Unit: lib tests plus `tests/api.rs`, bootstrap test binaries and the docs binary (`../ocx-sdk-rust/taskfiles/test.taskfile.yml:42-45`).
- Conformance: in-crate module `conformance` (`src/conformance_tests.rs`, 294 lines; `lib.rs:20-24`). It consumes the vendored corpus in `tests/conformance/` with a sha256 `PROVENANCE` (`tests/conformance/PROVENANCE:1-6`). Spawn cases are under `tests/conformance/spawn`.
- Bootstrap: fixture TLS server, no registry (`test.taskfile.yml:52-55`).
- Docs: `tests/docs.rs` and `tests/docs/*.rs` (`test.taskfile.yml:57-60`).
- Integration: four files `child`, `discover`, `pin`, `roundtrip` in `tests/integration/`, run once per binding (`test.taskfile.yml:62-102`).
- Deep: unit, conformance, bootstrap and registry-free integration on three operating systems (`test.taskfile.yml:109-115`).

### Docs example binding

- `tests/docs.rs:1-5` states the rule. A `rust-run` fence starts with `// doc: <slug>`. Its body equals the region of `tests/docs/<slug>.rs` between `// doc-begin` and `// doc-end`. The file declares the same key in its first ten lines.
- `scripts/doc_examples_rs.py` hooks into the installed `doc_examples.py` of `docs-quality-reference` (`taskfiles/docs.taskfile.yml:17-18`).
- 10 example modules exist: `bootstrap_discover`, `ci_lock`, `errors_branch`, `quickstart`, `retry_permanent`, `retry_transient`, `session_offline`, `session_remove`, `session_secret`, `stderr_handler` (`ls tests/docs`).
- Examples that need a binary run in a `live` module under the `integration` profile (`tests/docs.rs:5-6`).

### Deviation rule

- Source: `../ocx-sdk-rust/agentic/rules/rust-library.md`. It is a path source of `grimoire.toml`, installed to `.claude/rules/rust-library.md` (`../ocx-sdk-rust/AGENTS.md:45`).
- Format: a table of rule ID, deviation and reason, with `paths:` frontmatter (`rust-library.md:1-9,17-31`). 14 rows, for example `ERR-01` hand-written errors, `ASYNC-04` timeout default `None`, `LINT-07` `unsafe_code = "deny"`, `ureq` replaces `reqwest`.
- It also holds a section "What the published crate carries" (line 33).
- Python equivalent decided by the discussion: one repo-owned rule under `agentic/rules/` (`.agents/discussions/sdk-family-rebuild.md:109-110`). `agentic/` does not exist in this repo (`ls` of the root).

### ADR summary: `../ocx-sdk-rust/.agents/adrs/adr_ocx_sdk_rust_architecture.md` (status Proposed, line 5)

1. Context: the crate is work package X4 of the interface-contract plan. Ten facts from discovery corrected the first discussion (lines 18-31).
2. Chosen option o1: embed generator output and fix the generator upstream first (lines 132-136).
3. D1 layout: one crate, private generated module, glob re-export, so the generator owns the public surface (lines 182-206).
4. D2 additive-safe generated API: `#[non_exhaustive]` report types, argument objects with constructor and setters (lines 207-233).
5. D3 session: `var` and `secret` over generated name constants, no value parsing (lines 287-300).
6. D4 timeout and cancel: generated `Limits::timeout`, expiry follows the cancel path (lines 319-330).
7. D5 retry: `retry::run(&policy, closure)`, classify on the error's command, opt in for mutating calls (lines 341-352).
8. D6 bootstrap: feature flag, adoption means contract compatibility, atomic install, single-member archive read, TLS to the dist origin is the trust root (lines 371-385).
9. D7 errors: per-module types, retry returns the generated `Error`, no `thiserror` (lines 403-416).
10. D8 stability: semver-checks, MSRV floor job, one-minor deprecation (lines 417-425).
11. D9 tests: task resolves each binding and passes `OCX_SDK_TEST_BINARY` at run time (lines 438-446).
12. D10 family mapping: a table of clause to check in the repo, plus the `www-setup` parity file (lines 464-475).
13. The deviation table becomes a repo-local rule (lines 491-500).
14. Open item at the time: sdkgen had no 0.7.0 build, so the first regeneration ran from a pinned `../ocx` commit (line 29).
15. Python lesson: the generator, corpus and retry classes are the shared part. Bootstrap, session and docs wiring are the per-language part.

## (d) Present state of this repository

Branch `hex/sdk-family-rebuild`. Recent commits: baseline v0.3.8 adopted (`40d0217`), family rule installed (`16cdde4`), hex memory repointed (`988b475`), via `git log` (ran).
`.copier-answers.yml:2` records `_commit: v0.3.8`. It sets `languages` python and typescript, `profile: full`, `site.path: /integrations/python` (`.copier-answers.yml:5-27`).

Verdict key: REPLACE means rewrite for the generated layer. KEEP means unchanged. DELETE means remove.

### Build and task wiring

| Path | Today | Verdict |
|---|---|---|
| `taskfile.yml` | Single file, no `includes` beyond `baseline` (lines 5-8). Tasks `ci:lint` (31-36), `ci:test` (38-46), `ci:docs` (53-59), `ci:deep` (61-69), `test:contract` (120-127), `test:acceptance` (129-134), `lint:links`, `build`, `changelog`. | REPLACE. Add `sdkgen`, `family`, `scripts` and `test:integration` namespaces like Rust. Keep the `ci:*` entry-point names, they are the baseline contract (`taskfile.yml:29`). |
| `taskfiles/baseline.taskfile.yml` | Template-owned, refreshed in `40d0217`. | KEEP. |
| `ocx.toml` | Five groups. `test` has `uv` only (lines 14-15). No `ocx`, no `ocx-previous`, no `sdkgen`. | REPLACE. Add the three bindings and `ocx-sdkgen` source. Add a Python runtime group per interpreter. |
| `ocx.lock` | Tracked, 8.7K. No 0.7.0 refs (grep for `0.7`, `sdkgen` returned nothing). | REPLACE after the bindings change (`ocx lock`). |
| `pyproject.toml` | `dependencies = []` (22). Dev extras: coverage, pyright, pytest, pytest-asyncio, ruff, sybil (33-40). `fail_under = 100` (97). Strict pyright on `src` (76). Version 0.2.0 (3). | KEEP the toolchain. Add `[tool.ocx-sdk]`. Drop `pytest-asyncio` and `asyncio_mode` (86) if the SDK stays blocking. Add `griffe` for API diff if chosen. Coverage must exclude the generated tree (`.agents/discussions/sdk-family-rebuild.md:293-296`). |
| `conftest.py` (root) | Sybil net over `docs/**/*.md`, `README.md` and `src/**/*.py` docstrings. Four fence languages: `python`, `python-contract`, `python-acceptance`, `python-no-run` (lines 63-69). | REPLACE. The discussion binds each example to a file under a tested tree via `# doc: <slug>` (`.agents/discussions/sdk-family-rebuild.md:322-326`). Drop `python-acceptance`. |
| `tests/conftest.py` | Seam `ocx_exe` via `bootstrap.ensure()` and `OCX_TEST_VERSIONS` (lines 1-58). | REPLACE with per-binding resolution from `OCX_SDK_TEST_BINARY`, like `run_bindings.py`. |
| `docker/compose.yml`, `docker/auth`, `docker/certs` | Acceptance registry stack. | DELETE if the registry tier is replaced by a task-started `registry:2` (`.agents/discussions/sdk-family-rebuild.md:318-321`). Keep a second registry only if a clause needs auth. |
| `agent-config/` (12 files) | Old house rules, `grimoire.toml:15-26`. `.claude/rules/architecture.md:162-167` records the 100% coverage Linux-only deviation. | DELETE where a bundle covers the rule. Move Python deviations into `agentic/rules/` (`.agents/discussions/sdk-family-rebuild.md:109`). |
| `grimoire.toml` | Six bundles including `ocx-sdk-essentials` (lines 5-11). | KEEP. |

### Source

All under `src/ocx_sdk/`, hand-written, line counts from `wc -l` (ran):

| File | Lines | Verdict |
|---|---|---|
| `_client.py` | 3741 | REPLACE with generated client. Today 106 `async def` or `def` hits for `Ocx`, `Project`, namespaces (grep ran). |
| `_results.py` | 3039 | REPLACE with generated report types. |
| `_process.py` | 844 | REPLACE with the generated spawn layer. Today it has sync and async runners (lines 14-16). |
| `_bootstrap.py`, `_dist.py`, `bootstrap.py` | 874, 935, 29 | KEEP in shape, re-check against `OCX_INSTALL_*` and the 0.7.0 handshake. Rewrite on the standard library. |
| `_errors.py` | 391 | REPLACE with generated errors plus a thin hand layer. |
| `_retry.py` | 174 | KEEP, adapt to classify on the error's command against generated classes. |
| `_config.py` | 262 | REPLACE with a `Session` typed over generated name constants. |
| `_envmodel.py`, `_env.py` | 264, 490 | KEEP only the two carve-outs, the `[env]` merge and `_registry_slug`, if 0.7.0 has no equal command. |
| `_types.py`, `__init__.py` | 299, 315 | REPLACE. `__init__.py` is the curated re-export list. |

The current client is sync with an async twin in `_process.py` (`src/ocx_sdk/_process.py:14-16,105`).
`docs/guide/async.md` documents it. The discussion recommends blocking only (`.agents/discussions/sdk-family-rebuild.md:271-273`).

### Tests (`tests/`)

| Tier | Files | Verdict |
|---|---|---|
| `tests/unit` (13 files: `test_bootstrap`, `test_client`, `test_config`, `test_dist`, `test_env`, `test_envmodel`, `test_errors`, `test_process`, `test_public_surface`, `test_results`, `test_retry`, `test_types`, `test_wire_contract`) | Hand-layer tests under a 100% gate. | KEEP those for retained hand code (`bootstrap`, `retry`, carve-outs, public surface). DELETE those for replaced code. |
| `tests/contract` (6 files incl. `_helpers.py`) | Run against a pinned binary through `bootstrap.ensure()`. | REPLACE with the per-binding integration tier. |
| `tests/acceptance` (4 tests plus conftest) | Compose stack. `test_schema_drift.py` compares the vendored contract with the published URL. | DELETE with the compose stack. Drift is covered by `sdkgen:check`. |
| `tests/fixtures/cli` | Verbatim `--help` and JSON captures (`taskfile.yml:190-192`). | DELETE. The shared corpus replaces them. |
| `tests/fixtures/results`, `contract/reports.v1.json` (6039 lines), `slug_fixtures.json`, `tls` | Hand-made report samples and a vendored contract. | DELETE except TLS fixtures needed for bootstrap tests. |
| New: `tests/conformance/` | Absent. | ADD the vendored corpus with `PROVENANCE` and a Python harness for decode and spawn cases. |

Coverage and policy: `.claude/rules/architecture.md:160-167`.

### CI workflows (`.github/workflows`)

| File | Jobs | Verdict |
|---|---|---|
| `verify-basic.yml` | `lint` (18), `test` (38), `docs` (67), `basic-gate` (90). Calls `task ci:*`. | KEEP. The tasks change, not the workflow. |
| `verify-deep.yml` | `deep` over ubuntu, macos, windows (lines 29-30), cron `16 3 * * *` (7), `nightly-red` (55). | KEEP. The deep task gains integration-free. |
| `release.yml` | `build` (15), `publish-pypi` (61), triggered on a tag push (line 4). Uses `ocx-sh/setup-ocx` (35). | KEEP. The rebuild does not dispatch a release (`.agents/discussions/sdk-family-rebuild.md:98-99`). |
| `deploy-site.yml` | `deploy` (21) with the website action (45). | KEEP. |
| `claude.yml`, `issues.yml` | Template-owned. | KEEP. |

Note the difference: Python releases on a tag push, Rust on `workflow_dispatch` (`../ocx-sdk-rust/.github/workflows/release.yml:9-10`).

### Site (`site/`)

| Path | Today | Verdict |
|---|---|---|
| `site/package.json` | `@ocx-sh/theme` 0.5.0 (line 14), Starlight 0.42.4, Astro 7.3.5, `starlight-pydocs` 0.3.0, Lighthouse 12.6.1. Scripts `gen`, `build`, `check`, `lighthouse`, `test` (6-11). | KEEP. Bump the theme only if the bundle requires it. |
| `site/astro.config.mjs` | Base `/integrations/python/` (12), `starlightPydocs` over `GROUPS` (30-36), Shiki alias for three fence languages (24). | REPLACE the alias list and `GROUPS` when the public surface changes. |
| `site/reference-groups.mjs` (148 lines), `site/scripts/check-reference.mjs` | Hand list of public symbols grouped into reference pages. | REPLACE. The generated surface has about 280 types, so grouping needs a new rule. |
| `site/scripts/gen-content.mjs` | Copies `docs/` and `CHANGELOG.md` into Starlight, splits pages over budget (lines 1-40). | KEEP. Edit the `SPLITS` table (line 28) as pages change. |
| `site/lighthouse.budgets.mjs` | HTML 14,200 bytes, scripts 11 KB, total 147 KB, DOM 800 (lines 17-26). All four categories at 1 (36). | KEEP. |
| `site/scripts/lighthouse.mjs`, `*.test.mjs` | Audit runner and offline tests. | KEEP. |

Rust uses an accessibility gate in place of Lighthouse (`../ocx-sdk-rust/taskfile.yml:80`). Python keeps Lighthouse (`taskfile.yml:166-173`).
Generated 280 types may exceed the 800-element DOM budget on an index page (inferred, test during the rebuild).

### Docs (`docs/`, 26 pages, 3,100 lines)

- `docs/index.md` (44), `docs/changelog.md` (3).
- `docs/contributing/`: `docs`, `index`, `releasing`, `setup`. KEEP and edit `setup` and `releasing` for the new gates.
- `docs/guide/`: `async` (83), `authoring` (206), `bootstrap` (181), `cross-platform`, `from-subprocess`, `hermetic-ci`, `projects`, `pytest-fixture`, `quickstart`, `reproducible-ci`, `run-pinned-tools`, `troubleshooting`, `vendoring`.
- `docs/guide/concepts/`: `compatibility`, `concurrency`, `errors-and-security`, `why-a-wrapper`.
- `docs/reference/`: `api` (23, generated), `command-map` (147), `compatibility-checklist` (37), `environment` (194).
- Verdicts: DELETE `async` if blocking only. REWRITE every page whose example uses removed names. DELETE `command-map` if the generated reference covers it. KEEP `environment` if it is generated from `env::PUBLIC`.
- An earlier inventory is `.agents/research/docs-use-cases.md` (94 lines).
- Doc gate scripts of the Rust repo (`docs:check` sequence, `../ocx-sdk-rust/taskfiles/docs.taskfile.yml:10-26`) are not in this repo's taskfile today. `.claude/skills/docs-quality-reference/checks` is installed, so the Python taskfile can call the same scripts (inferred, not run).

## (e) Published binaries (ran today)

- `ocx --version` fails: `error: unexpected argument '--version' found`. The subcommand is `ocx version`.
- `ocx version` and `ocx --format json version` report 0.6.8, channel `release`, commit `720f08a6`, built 2026-11-15, target `x86_64-unknown-linux-musl`. Binary: `/home/mherwig/.ocx/symlinks/ocx.sh/ocx/cli/current/content/bin/ocx`.
- The local binary is below the Rust tested version 0.7.0, so it would be refused by a 0.7.0 SDK. Use a bound canary for tests.

`ocx index list ocx.sh/ocx/cli` (ran) returns these tags:

| Series | Tags |
|---|---|
| 0.5 | `0`, `0.5`, `0.5.0` to `0.5.8`, each with a timestamped twin |
| 0.6 | `0.6`, `0.6.0` to `0.6.8`, each with a timestamped twin. Newest `0.6.8_20261115222333` |
| 0.7 | `0.7.0-canary`, `0.7.0-canary_20261215193821`, `0.7.0-canary_20261216233348`, `0.7.0-canary_20261217002756` |
| floating | `latest` |

- No `0.7.0` final tag and no `0.7` tag exist.
- With `--platforms`, `0.7.0-canary_20261217002756` and `latest` each list linux, darwin and windows on amd64 and arm64.
- I did not resolve which version `latest` points to. Decision: the bound canary tag, not `latest`, is the test record.

`ocx index list ghcr.io/ocx-sh/ocx/sdkgen` (ran) returns two tags:

- `0.7.0-canary_20261215193821`
- `0.7.0-canary_20261217191837`

`0.7.0-canary_20261217191837` has linux amd64 and arm64, darwin amd64 and arm64, and windows amd64. There is no windows arm64 build. There is no `latest`, `0.7.0` or floating canary tag.
That is the tag the Rust SDK pins (`../ocx-sdk-rust/Cargo.toml:53`, `../ocx-sdk-rust/ocx.toml:18`).
`ocx-sdkgen 0.7.0` accepts `--lang rust` only (`.agents/research/research_rust_sdk_reference_map.md:50-60`). So nothing published resolves a Python backend today.

The Rust SDK binds `ocx` at `0.7.0-canary_20261215193821`, which is older than the newest canary `..._20261217002756` (`../ocx-sdk-rust/ocx.toml:25`).
A Python repo that binds the newest canary and the Rust repo that binds an older one test different binaries (inferred). The architect should pick one record and say why.

## Surprises and decisions

- `ocx --version` is not a valid command. Use `ocx version`. Decision: the report uses `ocx version`.
- `ocx inspect` of a registry ref failed with "binding not found in the selected groups". `ocx index list --platforms` was the working read-only check instead.
- Python `ocx.toml` has no 0.7.0 binding at all, so the Python repo cannot run any 0.7.0 test today.
- The Python taskfile defines `ci:*` entry points that the workflows call. The Rust repo keeps the same names. Keeping them means no workflow edit is needed (`.github/workflows/verify-basic.yml:30,51,78`).
- `docs/reference/api.md` is 23 lines because the site generates the reference from docstrings (`AGENTS.md`, section Public API). A generated 280-type surface needs the same path.
- The contract-tier task already pins the tested version in a way the Rust SDK handles through bindings (`taskfile.yml:120-127`). The rebuild replaces it.
- No Python script exists for any of: sdkgen check, corpus check, records check, family check, binding plan, run bindings. The Rust ones are the template. Five of them need only path and field edits (see the neutral column in (c)).
