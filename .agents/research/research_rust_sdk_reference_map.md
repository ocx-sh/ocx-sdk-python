# Research: Rust SDK reference map for the Python rebuild

## Metadata

**Date:** 2026-12-17
**Domain:** packaging
**Triggered by:** discussion `.agents/discussions/sdk-family-rebuild.md` (rebuild of ocx-sdk-python on the SDK family contract and ocx 0.7.0)
**Expires:** 2027-03-17

## Direct Answer

- `../ocx-sdk-rust` is the crate `ocx-sdk` 0.1.1 (minimum ocx 0.7.0, tested 0.7.0, Rust 1.88). It wraps the `ocx` CLI as typed calls.
- `src/generated/` (9 files, about 25.6k lines) is emitted by `ocx-sdkgen` and never hand-edited. `sdkgen:check` regenerates and diffs it.
- Hand-written code is `session.rs`, `retry.rs`, `bootstrap/` (feature-gated) and the test and doctest modules. `src/lib.rs` reaches the generated layer through `#[path = "generated/lib.rs"] mod generated; pub use generated::*;`.
- `ocx-sdkgen` 0.7.0 supports `--lang rust` only. There is no Python backend and no subcommand.
- The generator package ships the binary plus the conformance corpus and spawn cases (`share/conformance`, exported as `SDKGEN_CORPUS`). The Rust repo vendors the corpus into `tests/conformance/` with a sha256 `PROVENANCE`, and the contract JSON into `tests/fixtures/contract/`.
- The repo follows the `ocx-sh/conventions` baseline (copier, `_commit: v0.3.8`). Gates are Taskfile tasks driven through `ocx exec`.
- Verified means read or run in this session. Inferred items are marked "inferred".

## 1. The generator

**Tasks** (`../ocx-sdk-rust/taskfiles/sdkgen.taskfile.yml`, each a wrapper around a Python script):
- `sdkgen:generate` runs `{{.PYTHON}} scripts/sdkgen_check.py generate`. It does `rmtree(src/generated)` then `copytree` from a temp dir.
- `sdkgen:check` runs `scripts/sdkgen_check.py check`. It regenerates into an empty temp dir and diffs file sets and bytes against `src/generated/`.
- `sdkgen:corpus-check` runs `scripts/corpus_check.py`.
- `sdkgen:additive-proof` runs `scripts/additive_contract.py`, with `deps: [':tools:install']`.

**Record.** `../ocx-sdk-rust/Cargo.toml` `[package.metadata.ocx-sdk]`:
```
sdkgen = "ghcr.io/ocx-sh/ocx/sdkgen:0.7.0-canary_20261217191837@sha256:ee4496ba6939bbd23978c69bdb416567e18941304e94bf838e5564d7120fed34"
minimum-ocx = "0.7.0"
tested-ocx = "0.7.0"
```
- The same ref is `sdkgen` in the `lint` group of `ocx.toml`.
- The digest names the image index. `check_lock()` (`scripts/sdkgen_check.py`) requires the index's platform digests to equal the `ocx.lock` entry for that ref.
- A `git+<https url>@<40-hex sha>` record is also parsed. It runs `cargo install --git <repo> --rev <sha> --locked --root target/sdkgen ocx_sdkgen`.
- `SDKGEN_SOURCE=<ocx checkout>` overrides both. It runs `cargo run --locked -p ocx_sdkgen -- --lang rust --out <dir>` in that checkout.

**Command line** (`scripts/sdkgen_check.py:88-98`):
```
ocx package exec <ref>@<digest> -- ocx-sdkgen --lang rust --out <tmp>/generated
```

**`--help`**, from `ocx exec -g lint -- ocx-sdkgen --help`, verbatim:
```
Generate an OCX SDK from the published machine-interface documents

Usage: ocx-sdkgen [OPTIONS] --lang <LANG> --out <OUT>

Options:
      --lang <LANG>          Language of the generated SDK [possible values: rust]
      --out <OUT>            Directory the generated sources are written to; created if absent
      --contract <CONTRACT>  Read `reports.json`, `errors.json` and `cli.json` from this directory instead of the embedded copies
  -h, --help                 Print help
  -V, --version              Print version
```
`ocx-sdkgen --version` prints `ocx-sdkgen 0.7.0`.

**Package content** (`../ocx-sdk-rust/.ocx/toolchain/links/lint/sdkgen/content/`):
- `bin/ocx-sdkgen` (2.6M), `LICENSE`, `LICENSE-THIRD-PARTY.md`.
- `share/conformance/` has 25 `captured_*` and 10 `synthetic_*` case dirs, each with `instance.json` and `expect.json`. It also has `spawn/cases.json` and `README.md`.
- `ocx exec -g lint` exports `SDKGEN_CORPUS=…/share/conformance`.
- The contract schemas (`reports.json`, `errors.json`, `cli.json`) are embedded in the binary. Their sources are `crates/ocx_schema/tests/golden/{reports,errors,cli}.json` upstream.

**Vendoring.**
- `../ocx-sdk-rust/tests/conformance/` is the corpus plus `spawn/cases.json` and `README.md`.
- `tests/conformance/PROVENANCE` has the header lines `commit: ed31c216211b7c622c5f22ea5a46c0091e51788b`, `generator: <the Cargo.toml record>`, `repo: https://github.com/ocx-sh/ocx` and `source: crates/ocx_schema/contract/conformance`. It then lists `<sha256>  <relative path>`.
- `tests/fixtures/contract/{reports,errors,cli}.json` plus its own `PROVENANCE`. `source: crates/ocx_schema/tests/golden/{reports,errors,cli}.json`.
- `scripts/corpus_check.py` checks that `PROVENANCE` and the vendored file set match exactly with no extras, and that every sha256 matches. For a git record the `commit:` line must equal the pinned commit.
- It then checks each vendored file byte-for-byte against the `SDKGEN_CORPUS` dir of the recorded package (via `ocx --format json package env <record>`). An inherited `SDKGEN_CORPUS` is ignored.
- `scripts/version_records.py` (task `scripts:records`) fails unless the `generator:` line of both `PROVENANCE` files equals the `Cargo.toml` record. It also checks that tested-ocx agrees across `Cargo.toml`, the `TESTED_OCX` constant in `src/bootstrap/mod.rs`, `ocx.toml`, `README.md` and `docs/reference/api.md`.
- `scripts/additive_contract.py` copies the vendored contract, adds an optional `--quiet` to `ocx clean` and an optional `note` to the `Clean` report, and runs `ocx-sdkgen --contract`. It then runs `cargo semver-checks` and expects no break. A negative control adds a required positional `target` and must be red.

**Decision on vendoring** (goal D22): the vendored corpus stays so `cargo test` needs no network. `corpus-check` compares it with the package.

## 2. Layout

Line counts are from `wc -l`.

**Generated** (`../ocx-sdk-rust/src/generated/`, SPDX header on each file):

| File | Lines | Content |
|---|---|---|
| `lib.rs` | 20 | module list; `pub use commands::*; pub use runtime::{CancelToken, Error, Handshake, Limits, Ocx, Outcome, Raw}; pub use wire::{Secret, Unknowns}` |
| `commands.rs` | 7937 | one `Ocx` method per command; `*Args` structs |
| `types.rs` | 15430 | report types, `ExitCode`, `ErrorCategory`, `ErrorDetail`, `ErrorDocument`, `ContractVersions` |
| `contract.rs` | 364 | `MINIMUM_OCX = "0.6.4"`, `ERRORS`, `COMMANDS`, report version tables, sealed `Decoded`, `decode_root` |
| `env.rs` | 557 | env manifest: `EnvVar`, `EnvName`, `EnvPattern`, `is_secret` |
| `exit.rs` | 681 | `ExitCode::is_success`/`category`, `ErrorDetail::exit_code`, fail-closed status predicates |
| `runtime.rs` | 718 | `Ocx`, `Error`, `Outcome`, `Raw`, `Limits`, `CancelToken`, `Handshake`, version gating |
| `spawn.rs` | 478 | process spawn: no shell, bounded output, deadline, cancel, process-tree kill (item-level `allow(unsafe_code)` FFI) |
| `wire.rs` | 316 | `Unknowns` walker (sealed), `Argv` builder, `Secret` |

**Hand-written:**
- `src/lib.rs` (28 lines) holds the `#[path]` bridge shown above. It also declares `pub mod retry; pub mod session;` and `#[cfg(feature="bootstrap")] pub mod bootstrap;`. Under `cfg(test)` it adds `conformance` (`src/conformance_tests.rs`, 294 lines). Under `cfg(doctest)` it adds `surface` (`src/surface.rs`, 507 lines).
- `src/surface.rs` holds the compile-pass doctests ("enum stays open") and the `compile_fail,E####` doctests that pin the public API.
- `src/session.rs` (71 lines, tests in `src/session/tests.rs`, 174 lines) is `Session` with `var`, `secret` and `apply(Ocx) -> Ocx`. It keeps insertion order, the last write wins, and `Debug` redacts secrets.
- `src/retry.rs` (208 lines, tests in `src/retry/tests.rs`, 464 lines) is `RetryPolicy` plus `run`, `should_retry`, `delay` and `is_retryable`.
- `src/bootstrap/` (about 6.5k lines including 3.4k of tests, feature `bootstrap`). Module roles come from the module names and `mod.rs`, so the per-file roles are inferred:
  - `mod.rs` (52): `discover`, `ensure`, `TESTED_OCX = "0.7.0"`.
  - `options.rs` (203): `Options`, `Channel`.
  - `discover.rs` (247), `ensure.rs` (189), `cache.rs` (802), `http.rs` (265), `manifest.rs` (620), `archive.rs` (539).
  - `error.rs` (218), `found.rs` (83), `seam.rs` (68), `target.rs` (34), `version.rs` (19).
  - `tests_local.rs` (2320), `tests_net.rs` (1126).

## 3. Public API shape

```rust
// Provision (feature "bootstrap")
ocx_sdk::bootstrap::{discover(&Options)->Result<Found,Error>, ensure(&Options)->Result<Found,Error>}
Options::new().with_version/channel/dist_url/mirror_url/ca_bundle/min_version/cache_dir/force/environment(..)

// Session config
Session::new().var(env::NAME, v).secret(env::NAME, v).apply(ocx) -> Ocx   // name-typed, values unparsed

// Client
Ocx::new(path)? | Ocx::discover()?              // discover: OCX_BINARY_PIN, then PATH (ocx / ocx.exe)
  .with_env/.with_secret_env/.without_env/.with_globals/.with_limits(Limits)/.with_cancel(CancelToken)/.with_stderr_handler(..)
ocx.handshake()? -> Handshake{version, contract: ContractVersions}   // OnceLock-cached
ocx.package_pull(&PackagePullArgs::new(["pkg"]).with_…()) -> Result<Paths,Error>
```

- **Two surfaces.** Provision is `bootstrap::{discover, ensure}` with `Options`. Session config is `session::Session`. They are separate APIs. The parity test is `tests/bootstrap_parity.rs` against `tests/fixtures/www-setup-knobs.toml`.
- **Commands.** There is one `Ocx` method per command (`src/generated/commands.rs`). A required argument is a constructor parameter and an optional one is a `with_<field>` setter (goal D3a).
- **Outcome and Raw.** A command that can print a report and still fail returns `Outcome<R>` (`Success(R)` or `Failed{report, exit_code}`). A command that runs another program returns `Raw{exit_code, stdout, stderr, command}`, which has `decode(root)` and `into_outcome(root)`.
- **Error** is `#[non_exhaustive]` and has 11 variants:
  - `BinaryNotFound`
  - `Spawn(io::Error)`
  - `Ocx(Box<ErrorDocument>)`, the typed failure with exit code, category and detail
  - `Exited{status, stderr, command}`
  - `ContractMismatch{subject, expected, found}`
  - `Unsupported{found, minimum}`
  - `InvalidArgument{arg, reason}`
  - `Decode(serde_json::Error)`
  - `OutputTooLarge{stream, limit}`
  - `Cancelled`
  - `TimedOut{..}`
- **Unknown values.** `ExitCode`, `ErrorDetail` and report enums carry an `Unknown` arm. `ExitCode::category()` returns `None` for an unknown code.
- **Retry.**
  - `RetryPolicy` defaults: 3 attempts, 1 s initial delay, 30 s max, full jitter, `mutating=false`, no cancel token.
  - Setters: `with_attempts`, `with_initial_delay`, `with_max_delay`, `with_jitter`, `with_mutating`, `with_cancel`, `with_sleep`.
  - `TEMP_FAIL = 75`. Waits are sliced at 10 ms so a cancel ends one quickly.
  - `is_retryable` reads the wire `retryable` flag.
  - A child run through exec or spawn is never retried (family rule SDK-RETRY-01).
- **Limits and cancellation.**
  - `Limits` bounds stdout and stderr. `Limits::timeout` defaults to `None`.
  - `CancelToken` is an `Arc<AtomicBool>` (`new`, `cancel`, `is_cancelled`).
  - The process tree is killed when a call is cut short (`spawn.rs`).
- **Handshake and refusal.**
  - Every command first runs `Ocx::verify`, which calls `handshake()`, i.e. `ocx --format json version`.
  - `verify` compares the error-document version, the command version and each report root against `contract::{ERRORS, COMMANDS, reports}`. A difference gives `ContractMismatch`.
  - A `version` document with no `contract` key gives `Unsupported{minimum: contract::MINIMUM_OCX}`.
  - The generated floor is 0.6.4 and the supported floor in `Cargo.toml` is 0.7.0 (goal D13).
- **Paths.** Each generated item has one public path. `types`, `env` and `contract` are modules. `session`, `retry` and `bootstrap` are not re-exported at the crate root.
- **Spawn environment** (`tests/conformance/spawn/cases.json`, description line): the child gets the parent env, then the caller pairs (a caller key replaces, `null` removes), then `OCX_BINARY_PIN` written last (replacing any case variant). Secrets go over stdin via `Secret`.

## 4. Tests

**Tiers.** All nextest runs go through `scripts/nextest_run.py`. It adds `--locked --all-features --no-tests=fail` and copies JUnit XML to `target/reports/junit/<label>.xml`.
1. `scripts:test`: Python tests in `scripts/tests/test_*.py` (13 files).
2. `test:unit`: `nextest_run.py unit default -E 'not (test(/^conformance::/) | binary(docs))'`. `rust:test` runs this and then `cargo test --doc --locked --all-features`.
3. `rust:compile-fail`: `scripts/compile_fail_check.py` runs each `compile_fail,E####` doctest on stable. It fails unless every error carries the pinned code.
4. `test:conformance`: filter `test(/^conformance::/)`. The module is `src/conformance_tests.rs`, with tests named `conformance::decode` and `conformance::spawn`. It reads the vendored `tests/conformance/`.
5. `test:bootstrap`: `binary(bootstrap)` under the `integration` profile. It uses a fixture TLS server (`tests/support/server.rs`) with certificates generated per test run by `rcgen`.
6. `test:docs`: `binary(docs)`, the compiled examples in `tests/docs/`. `scripts/doc_examples_rs.py` binds each `rust-run` fence to a module.
7. `rust:msrv` (Rust 1.88, `--all-features --locked`) and `rust:msrv-unlocked` (`scripts/msrv_unlocked.sh`).
8. `tests/api.rs` is the positive public-surface test. `tests/error_pages.rs` also exists, purpose inferred from its name (the troubleshooting pages).
9. `test:integration`. See below.
10. Deep tier: `test:deep` runs `unit`, `conformance`, `bootstrap` and `integration-free`. `ci:deep` adds `sdkgen:additive-proof` and `cargo-deny check advisories`. Nightly, on 3 OS.

**Corpus layout** (vendored, read by `conformance_tests.rs`):
- `tests/conformance/<case>/{instance.json,expect.json}` and `tests/conformance/spawn/cases.json`.
- `expect.json` keys: `root`, `exit_code`, `decode` (`ok`|`refused`), `error` (`contract_mismatch`), `outcome` (`success`|`failed_with_report`|`error_document`), `unknown` (JSON pointers to `Unknown` arms), `fields`, `absent`.
- The 10 synthetic cases cover an unknown enum value, an unknown union tag, an unknown property, an omitted optional, a size of 2^53-1, a schema-version mismatch, a report then failure with exit 88, an unknown error detail, an error without detail, and an index-list result with no match.
- Spawn case fields: `name`, `parent`, `caller`, `binary`, `child`.

**Integration** (`../ocx-sdk-rust/taskfiles/test.taskfile.yml`, `scripts/run_bindings.py`, `tests/integration.rs`):
- `test:integration` needs docker. It starts a `registry:2` image pinned by digest on `127.0.0.1:${REGISTRY_PORT:-5000}`. It waits up to 30 s, exports `OCX_SDK_TEST_REGISTRY` and `OCX_INSECURE_REGISTRIES`, then runs `python scripts/run_bindings.py --task <task>`.
- The bindings are the `ocx.sh/ocx/cli` entries of `[group.test.tools]`: `ocx` (0.7.0 canary `0.7.0-canary_20261215193821`) and `ocx-previous` (`0.6.8_20261115222333`).
- `scripts/binding_plan.py` assigns the expectation. By name and purpose, `ocx` is `accept` and `ocx-previous` is `refuse` (inferred; the file was not read).
- For each binding, `run_bindings.py` runs `task test:binary BINDING=<name>` and sets `OCX_SDK_TEST_BINARY`, `OCX_SDK_TEST_EXPECT` (`accept`|`refuse`) and `OCX_SDK_TEST_CORE` (the `tested-ocx` value).
- For `accept` it also prepends the binary's dir to `PATH` and sets `OCX_BINARY_PIN`. The nextest filter is `binary(integration) | binary(bootstrap) | binary(docs)`. For `refuse` it is `binary(integration)`.
- `--registry-free` excludes `roundtrip::` and `child::`.
- `tests/integration.rs` includes `integration/{discover (feature bootstrap), roundtrip, child (unix), pin}.rs`.

**Refused case** (`tests/integration.rs`, `older_binding_is_refused`):
- It runs only when `OCX_SDK_TEST_EXPECT=refuse`.
- It builds `Ocx::new(binary())`, then makes five probes: `handshake()`, `about()`, `index_list(&IndexListArgs::new(["localhost:1/never:1"]))`, `package_pull(&PackagePullArgs::new([...]))` and `package_inspect(&PackageInspectArgs::new([...]))`.
- Each must return `Err(Error::ContractMismatch{..} | Error::Unsupported{..})`.
- Accepted case: `discover_runs_a_command` runs `ocx.about()`, and `handshake().version` must start with the tested core version.
- Other tests: `a_missing_variable_panics_naming_the_task` and `a_binary_that_does_not_exist_is_a_spawn_error_not_a_panic`.

## 5. Gates

`verify` runs `ci:lint`, `lock:check`, `baseline:check`, `secrets`, `workflows:lint`, `ci:test`, `ci:docs`. This is the same sequence `verify-basic` runs.

| Task | Purpose |
|---|---|
| `ci:lint` | `scripts:test`, `scripts:records`, `rust:fmt`, `rust:clippy`, `rust:doc`, `rust:deny`, `rust:semver`, `rust:package`, `rust:publish-dry-run`, `rust:shear`, `family:check`, `sdkgen:check`, `sdkgen:corpus-check` |
| `ci:test` | `rust:build`, `rust:test`, `rust:compile-fail`, `test:conformance`, `test:bootstrap`, `test:docs`, `rust:msrv`, `rust:msrv-unlocked`, `test:integration` |
| `ci:build` | `rust:build` |
| `ci:docs` | prints that `docs:a11y` replaces the Lighthouse budget, then `docs:check`, `docs:build`, `docs:a11y` |
| `ci:deep` | `test:deep`, `sdkgen:additive-proof`, `cargo-deny check advisories` |
| `rust:fmt` | `cargo fmt --all -- --check` |
| `rust:clippy` | `cargo clippy --all-targets --all-features --locked -- -D warnings`, then `clippy_ratchet.py --baseline clippy-warn-baseline.json` |
| `rust:doc` | `cargo doc --no-deps` with all features and with none; any warning fails |
| `rust:deny` | `ocx exec -g lint cargo-deny -- cargo-deny check bans licenses sources` |
| `rust:semver` | `cargo semver-checks check-release --all-features --baseline-rev $(scripts/semver_baseline.py)`; baseline is the newest `vX.Y.Z` tag before HEAD, else the first crate commit on `origin/main`, else a loud skip |
| `rust:package` | `cargo package --locked` then `cargo publish --dry-run --locked` |
| `rust:publish-dry-run` | `cargo publish --dry-run --locked` |
| `rust:shear` | `cargo shear` (unused dependencies) |
| `rust:test` | `test:unit` then `cargo test --doc --locked --all-features` |
| `rust:build` | `cargo build --locked`, then `--all-features`, then `family:check` |
| `family:check` | `scripts/family_check.py`: fails on `Command::new` or a `.message` read outside `src/generated/`, a default direct dependency other than serde and serde_json, or a `self setup` or PATH or profile write in `src/bootstrap/` |
| `tools:install` | installs pinned cargo-semver-checks and cargo-shear into `target/tools/` (sha256 checked, `scripts/install_tool.py`) |
| `scripts:test`, `scripts:records` | gate-script unit tests; version and generator record agreement |
| `docs:check` | docs-quality scripts, markdownlint-cli2 and `docs:build`, then `pnpm --dir site check` (`ocx-site check`) |
| `docs:examples`, `docs:build`, `docs:a11y` | bind and run examples; build `site/dist` (base `/integrations/rust/`); `site/a11y/run.sh` |
| `release:bump-files`, `release:validate`, `release:verify`, `release:dry-run`, `release:publish` | bump `Cargo.toml` and `Cargo.lock`; check VERSION; gate plus publish rehearsal; rehearsal; real publish (`--locked --no-verify`, `release.yml` only) |
| `test:windows`, `test:binary`, `test:unit`, `test:conformance`, `test:bootstrap`, `test:docs`, `test:integration`, `test:integration-free`, `test:deep` | see section 4 |
| baseline | `setup`, `hooks:install`, `hooks:commit-msg`, `hooks:repo-pre-commit`, `lock:check`, `grim:check`, `secrets`, `workflows:lint`, `baseline:check`, `release:prepare`, `release:run`, `release:apply`, `copier:update` |

- The `release:run` and `release:apply` bodies were not read.

**Dependency gate.**
- `deny.toml` has `[graph] all-features = true`, a licence allow-list, `wildcards = "deny"` and denied unknown registries and git sources.
- `family:check` is the default-features gate (serde and serde_json only).
- `cargo-shear` finds unused dependencies.

**API-diff gate.** `rust:semver` uses cargo-semver-checks. `sdkgen:additive-proof` proves the additive and breaking cases.

**Workflows** (`../ocx-sdk-rust/.github/workflows/`):
- `verify-basic.yml` runs on PR, push and dispatch. Its `lint` job runs `task ci:lint`, `lock:check`, `baseline:check`, `secrets` and `workflows:lint`. Its `test` job runs `task ci:test` plus a JUnit report. Its `docs` job runs `task ci:docs`.
- `verify-deep.yml` runs on a nightly cron `33 3 * * *`, on dispatch, on `workflow_call`, and on the PR label `run-deep`. It runs `task ci:deep` on ubuntu, macos and windows, uploads artifacts, and has a `nightly-red` job.
- `release.yml` is dispatch only (inputs `version` and `dry_run`, default true) and main only. The `verify` job checks the version and the `v<version>` tag and runs `task release:verify`. The `publish` job uses `rust-lang/crates-io-auth-action` (trusted publishing) and `task release:publish`.
- `deploy-site.yml` runs on push to main and dispatch. It runs `task ci:docs`, then `ocx-sh/website/.github/actions/deploy@v0.8.0`.
- `claude.yml` runs on PR, issue comment and review comment, with `review`, `respond` and `issue` jobs.
- `issues.yml` runs on issues and dispatch, with a `ping` job.
- Except for `release.yml`, each carries the baseline marker. `release.yml` pins the conventions setup action at v0.3.7 and the others at v0.3.8.

## 6. Conventions baseline

`../ocx-sdk-rust/.copier-answers.yml`:
```
_commit: v0.3.8
_src_path: https://github.com/ocx-sh/conventions.git
bazel: false
deep_os: [ubuntu-latest, macos-latest, windows-latest]
languages: [rust]
maintainers: [michael-herwig]
profile: full
repo_name: ocx-sdk-rust
repo_owner: ocx-sh
repo_workflows: false
site: {deploy: true, dir: site, dist: site/dist, path: /integrations/rust, paths: [docs/**, src/**, CHANGELOG.md]}
submodules: false
theme_bundle: true
zizmor_ignore: []
```
Its first line reads "Changes here will be overwritten by Copier; NEVER EDIT MANUALLY".

- **Marked `# ocx-baseline: template-owned file`:** `taskfiles/baseline.taskfile.yml`, `.pre-commit-config.yaml`, `cliff.toml`, `renovate.json`, `CLAUDE.md`, `.github/workflows/{claude,deploy-site,issues,verify-basic,verify-deep}.yml`, `.github/zizmor.yml`, `.github/ISSUE_TEMPLATE/{config,report}.yml`, and the `.gitattributes` files under `.agents/skills`, `.claude/rules`, `.claude/skills`, `.opencode/rules` and `.opencode/skills`.
- **Seeded once, repo-owned afterwards:** `taskfile.yml` and `ocx.toml`. Their headers say "Seeded once by ocx-sh/conventions".
- `renovate.json` extends `github>ocx-sh/conventions//renovate/default#v0.3.8` and `local>ocx-sh/ocx-sdk-rust//.github/renovate-local`.
- `.gitleaks.toml`, `rust-toolchain.toml`, `clippy.toml` and `deny.toml` carry no marker.
- **Update path:** `task copier:update` runs `ocx exec -g lint -- uvx --from copier==9.18.2 copier update --defaults {{.CLI_ARGS}}`. `task baseline:check` clones `_src_path`, checks out `_commit` and runs the template's `scripts/baseline_check.py --template … --repo . --task …`. It fails on a hand-edited template-owned file or a missing root task name.
- **Documented in:** `../ocx-sdk-rust/AGENTS.md` ("Baseline" section) and `../ocx-sdk-rust/.agents/research/discover_conventions_render.md`.
- `taskfile.yml` root includes `baseline` (flat), `rust`, `sdkgen`, `test`, `docs`, `release`, `family`, `tools`, `scripts`. It defines `PYTHON` as `python` on Windows and `python3` elsewhere, and sets env `PYTHONUTF8=1`.

## 7. Agent docs

- **`AGENTS.md`** (about 4 KB): purpose, setup (`ocx exec -- task setup`), verify (`ocx exec -- task verify`), the task inventory, layout and baseline. Its layout section says `src/generated/` is never edited by hand and is fixed with `task sdkgen:check`.
- **`CLAUDE.md`** is a template-owned one-liner, `@AGENTS.md`.
- **`agentic/rules/rust-library.md`** is the only repo-local rule and is wired in `grimoire.toml` `[rules]`.
  - It holds the deviation table from the house Rust rules: TOOL-02 (an MSRV floor), REL-01 to REL-05, CI-10, LINT-16, ERR-01 (hand-written `Display` instead of `thiserror`), ASYNC-04 (timeout `None`), LINT-07 (`unsafe_code = "deny"`), and crate substitutions (`ureq`, a hand-written jittered retry, a per-OS cache lookup, `OCX_INSTALL_CA_BUNDLE`).
  - It also holds the `bootstrap` feature dependency exception.
  - Its closing paragraph says the published package ships `src/**` (including `cfg(test)` sources) and no `tests/`.
- **`grimoire.toml`:** `clients = ["claude","opencode","codex"]`. Bundles (all `ghcr.io/ocx-sh/lore/<name>:latest`): `rust-essentials`, `code-docs-essentials`, `ci-essentials`, `docs-essentials`, `ux-essentials`, `ocx-theme`, `ocx-sdk-essentials`.
- **grim-installed content:**
  - `.claude/rules/ocx-sdk.md` is the 11-clause family contract (SDK-WRAP-01, SDK-GEN-01, SDK-DEC-01, SDK-SPAWN-01, SDK-VER-01, SDK-SURF-01, SDK-PROV-01, SDK-ERR-01, SDK-RETRY-01, SDK-IDIOM-01, SDK-API-01).
  - `.claude/skills/ocx-sdk-reference/{SKILL.md,contract.md,languages.md,gates.md}` holds the depth files.
  - The Rust-quality, Rust-cargo, docs and UX reference skills are installed there too.
- **`.agents/memory/` does not exist** in the Rust repo, so there is no `hex.md`.

**Hex records** (`../ocx-sdk-rust/.agents/`):
- `adrs/adr_ocx_sdk_rust_architecture.md` (834 lines): Status Proposed, 2026-12-15, tier high, "Conventions: deviates". The architecture ADR for work package X4 (contract C-038).
  - It fixes one crate, committed `ocx-sdkgen` output, a hand layer for bootstrap, session and retry only, cargo only, a blocking API and 0.x.
  - It numbers decisions D1 to D10, clauses C-001 to C-041, and scenarios S-001 and up.
- `plans/plan_ocx_sdk_rust.md` (1113 lines): State done, branch `hex/sdk-family-contract`, tier xhigh. A contract-first TDD plan for this repo only. Cross-repo work is in an "External acts" section.
- `discussions/sdk-family-contract.md` (162 lines): handed off to the loop, 60 settled and 0 open. Non-goals include rebuilding the Python SDK, a Python or Java backend in `ocx-sdkgen`, and a Java SDK.
- `goals/sdk-family-contract.md` (249 lines) and `goals/would-be-issues-sdk-family.md` (214 lines): 11 paste-ready issue drafts for other repos.
- `drafts/ocx-website-integration-rust.mdx` (58 lines).
- `reviews/` has 3 plan reviews. `retro/inbox/` has `consumed/` and `rejected/`. `notes/` is empty.
- `research/` has 12 files. The most relevant here are `research_python_sdk_inventory.md`, `research_sdkgen_and_contract.md`, `discover_sdkgen_release.md`, `discover_generated_crate.md`, `research_bootstrap_surface.md` and `research_sdk_family_prior_art.md`. They were not read in full.

**Goal file** (`../ocx-sdk-rust/.agents/goals/sdk-family-contract.md`, written 2026-12-15 by `/hex-loop`, PR https://github.com/ocx-sh/ocx-sdk-rust/pull/1). Read the file itself for the exact format. Summary:
- Section order: `## Definition of done` (checkboxes, each `"<quoted source criterion>" — evidence: …`, plus three `(DONE block only)` boxes for PR merge-ready, CI green per job, and deep verify), `## Autonomy`, `## Issue resolution`, `Open questions:`, `Decisions:` (D1-D22), `### Would-be issues`, `## Loop shape`, `## Rules`, `## Emphasis`, `## Context`, `Assumptions`.
- There is no `/goal` command text. Entry point (in `## Loop shape`): "Run the /hex-plan skill on …". Refinement rounds: 2.
- The 14 non-DONE criteria are ticked except the one on documentation built on the website template (open at write time).
- Decisions D1-D22 in summary:
  - D1: the plan covers this repo only; cross-repo work is listed.
  - D2: one `ocx` branch and PR for the sdkgen release counts as the granted merge.
  - D3: required arguments are constructor parameters and optionals are `with_` setters; the session is name-typed; the generator batch grows name constants, command classes, a timeout with tree kill and a minimum-toolchain job.
  - D4: the cache permission check applies to `<root>/ocx-sdk`.
  - D5: the corpus variable is `SDKGEN_CORPUS` (an `OCX_*` name is not allowed).
  - D6: a copy of the family rule is installed until the lore bundle is published.
  - D7: test TLS certificates are generated at test time.
  - D8: generated-layer defects were fixed in the generator before release.
  - D9: `OCX_INSTALL_*` and `OCX_BINARY_PIN` are kept as a trust boundary.
  - D10: Unix cache-root ownership and mode rules.
  - D11: on Windows the cache check refuses a reparse point and checks no ACL.
  - D12: in-place replace of a running `ocx.exe`.
  - D13: two minimum versions (0.7.0 support floor, 0.6.4 generated `MINIMUM_OCX`).
  - D14: the `PYTHON` task variable.
  - D15: `release:publish` passes `--locked --no-verify`.
  - D16: the `rust:semver` baseline rule.
  - D17: a forcing-caller race is resolved in at most 3 rounds.
  - D18: the a11y scan waits for transitions (baseline 336).
  - D19: the `ocx` PR carries the 0.6.8 bootstrap pin and the `setup-ocx` v1.4.1 pin.
  - D20: scenario S-011 wording amended (18 pages).
  - D21: 71 gate-detector warnings deferred.
  - D22: the vendored corpus stays and is compared byte for byte.
- Open questions at write time: lint carve-outs for the generated module, and where retry defaults and the mutating-command list live (recommended: family rule defaults from the Python SDK, 3 attempts, 1 s, factor 2, 30 s cap, full jitter).

## 8. Docs, site, release

- **`docs/`:** `index.md`, `concepts/layers.md`, `guide/{quickstart,bootstrap,errors-and-retry,reproducible-ci,session-config,troubleshooting}.md`, a `guide/troubleshooting/` directory of per-error pages (not listed; the goal says 18 pages in total), and `reference/api.md`. Every page has a `<!-- doc_type: … -->` declaration.
- **Reference docs:** `docs/reference/api.md` is hand-written (crate facts, feature flags, env vars, support policy, testing route). It defers the item-level API to docs.rs (`cargo doc --open --all-features`). `rust:doc` checks the rustdoc build. `scripts/version_records.py` checks its "Tested ocx" and "Minimum ocx" lines.
- **`site/`:** Astro Starlight with `@ocx-sh/theme` 0.7.0, `@astrojs/starlight` 0.42.4 and `astro` 7.5.1.
  - `site/scripts/gen-content.mjs` copies `docs/**/*.md` to `site/src/content/docs/`. It strips the `doc_type` comments and takes the title from the H1. `docs/` stays the source of truth.
  - `site/patches/@ocx-sh__theme.patch` patches the theme.
  - `site/a11y/run.sh` is the accessibility gate.
  - The base path is `/integrations/rust/`.
  - `deploy-site.yml` deploys on push to main.
- **Release:**
  - `cliff.toml` is template-owned (keepachangelog; `feat` is Added, `fix` is Fixed, `refactor` and `perf` are Changed, `doc` is Documentation; `chore`, `ci` and `style` are skipped).
  - `task release:prepare` bumps the version (using the repo's `release:bump-files`), regenerates `CHANGELOG.md` and runs the gate. It never tags or pushes. The human commits, tags `vX.Y.Z` and pushes.
  - Then `release.yml` is dispatched from main. The publish target is crates.io via trusted publishing. A comment says the first version needs a one-time token publish before the trusted publisher is registered.
  - The version is 0.1.1 (2026-12-17). 0.1.0 is dated 2026-12-16.
- **README claim:** "It needs at least Rust 1.88 and an installed `ocx` 0.7.0 or later. It was tested against `ocx` 0.7.0."
  - `Cargo.toml` has `minimum-ocx = "0.7.0"` and `tested-ocx = "0.7.0"`. The generated `MINIMUM_OCX` is 0.6.4.

## 9. Mentions of Python and multi-language plans

Outside `scripts/`, `taskfiles/` and `.github/`, where Python is only the task runner:
- `.claude/rules/ocx-sdk.md:13`: "holds for the Rust SDK, the Python SDK and the Java SDK that follows." The same text is under `.opencode/rules/` and `.agents/skills/`.
- `.claude/rules/ocx-sdk.md:34` (SDK-GEN-01): "The Python SDK is exempt until the generator has a Python backend."
- `.claude/skills/ocx-sdk-reference/languages.md:34-46` has a "## Python" section ("being reworked onto this contract. Not yet built:"):
  - no generator backend, so SDK-GEN-01 does not apply and hand-written wire code is allowed until one exists;
  - no conformance harness consumes the shared corpus, so SDK-DEC-01, SDK-SPAWN-01 and SDK-ERR-01 are "unverified: reading heuristic";
  - SDK-VER-01 has a version floor only, with no handshake and no test against an older binary;
  - SDK-API-01 has no API-diff tool chosen;
  - SDK-IDIOM-01 can be checked by reading the `pyproject.toml` dependency list, which should be empty, with no task running it;
  - the `[env]` merge and the registry slug stay hand-written (SDK-WRAP-01 allows them).
- The same file's "## Java" section says the Java SDK "follows the Rust and Python SDKs and is not built".
- `.claude/skills/ocx-sdk-reference/contract.md:19` repeats the Python exemption.
- `.agents/discussions/sdk-family-contract.md` non-goals: "Rebuilding the Python SDK, a Python or Java backend in `ocx-sdkgen`, or a Java SDK. All are follow-up plans."
- `.agents/research/research_python_sdk_inventory.md` (118 lines, expires 2027-06-14) is the Python recon.
- `.agents/goals/would-be-issues-sdk-family.md:53,121` mentions `repos.ocx-sdk-python` in `fleet.toml` and "as for the Python SDK" for the website page.
- `tests/fixtures/www-setup-knobs.toml` notes the Python SDK's gaps: force only as `OCX_INSTALL_FORCE`, no bundle hand-off to the child, and URLs from the manifest.
- `site/patches/@ocx-sh__theme.patch:26` has `{ "path": "/integrations/python/", "repo": "ocx-sh/ocx-sdk-python", "search": true }`.
- `ocx-theme-setup` and `ocx-theme-quality` skills list ocx-sdk-python as a theme consumer.
- `interface_leak.py --lang python|ts|rust` is an unrelated docs-lint flag.
- The Rust repo has no Python backend, no `--lang python` and no Python rebuild plan.

## Upstream generator facts

Verified by the coordinator at `../ocx` commit `06ee5d391` (origin/main); `git log -1` in `../ocx` still shows `06ee5d391`.
- `../ocx/crates/ocx_sdkgen/src/lib.rs:155-158` is `pub enum Lang { Rust }` (clap `ValueEnum`). There is one backend.
- Source sizes in `../ocx/crates/ocx_sdkgen/src/`: `rust.rs` 2715, `ir.rs` 1159, `compat.rs` 1576, `lint.rs` 1858, `versions.rs` 227, `subset.rs` 201, `command_traits.rs` 153, `lib.rs` 239, `main.rs` 60.
- `../ocx/crates/ocx_sdkgen/templates/rust/` holds `runtime.rs` (27K), `spawn.rs` (18K) and `wire.rs` (10K).
- Tests in `../ocx/crates/ocx_sdkgen/tests/`: `sdk_rust.rs`, `conformance.rs`, `spawn_conformance.rs`, `compat_gate.rs`, `contract_lint.rs`, plus `golden/` (with `golden/rust`), `fixtures/` and `compat_corpus/`.
- The package is defined in `../ocx/packaging/sdkgen/metadata.json` (read here). It is `type: bundle`, `version: 1`. It exports `PATH=${installPath}/bin` (path, required, public) and `SDKGEN_CORPUS=${installPath}/share/conformance` (constant, public). The binary is `ocx-sdkgen`. It is published by `../ocx/.github/workflows/sdkgen-publish.yml` (not read).

**How the Rust backend is structured** (read from `lib.rs`, `main.rs`, `ir.rs` and the head of `rust.rs`):
- `main.rs` embeds three documents with `include_str!`: `../../ocx_schema/tests/golden/{reports,errors,cli}.json`. `--contract <dir>` replaces them. The CLI args are `--lang` (value enum), `--out` and `--contract`.
- `lib.rs` `generate_sdk(lang, &Documents, out)` runs `ir::load(documents)`, then `match lang { Lang::Rust => rust::generate(&ir) }`. That returns a list of files, each with a `path` and `contents`.
- `generate_sdk` then does `create_dir_all(out)` and `fs::write` per file. A file the generator no longer emits is left alone. Errors are `GenerateError::{Ir, Write}`.
- `lib.rs` also holds the contract lint, the representation subset, and the differ against the last release. These are `lint.rs`, `subset.rs` and `compat.rs`. The module doc says the crate "operates on the documents as JSON only; it links no `ocx_*` crate".
- `ir.rs` is the "language-neutral model": "Every backend reads this and nothing else; anything outside the representation subset is refused here, so a backend never sees a construct it cannot emit."
  - The IR struct has `types`, `roots`, `globals`, `commands`, `exit_codes`, `categories`, `details`, `env` and `versions`.
  - `commands` holds every versioned, non-hidden, non-deprecated command, sorted by path.
  - `env` is the Public env manifest.
  - `versions` is what the SDK compares against the running `ocx` before it spawns.
  - `subset.rs` supplies `ALLOWLIST`, `X_ENUM`, `arm_tag`, `is_opaque`, `is_unknown_arm` and `ref_target`. `versions.rs` supplies the `Versions` type.
- `rust.rs` module doc: "Owned emission, not a schema-to-Rust tool." It emits:
  - structs with `Option` fields omitted when unset;
  - open scalar enums and tagged unions with an `Unknown` arm;
  - a union decoder that reads `type` first, so a known tag with a malformed payload is an error rather than an unknown variant;
  - one function per command;
  - the exit registry with fail-closed success predicates (`SUCCESS_STATUSES`);
  - the env manifest and the version table.
- `rust.rs` constants: `CRATE_ROOT = "lib.rs"`, `MINIMUM_OCX = "0.6.4"`, `OWNED_GLOBALS = ["format","json","quiet"]`. The SDK owns those globals because it always asks for JSON and needs the report on stdout.
- The runtime layer is fixed text. `rust.rs:175-177` has `const WIRE/SPAWN/RUNTIME = include_str!("../templates/rust/{wire,spawn,runtime}.rs")`, copied verbatim into the output. Generated files name each other as `super::module`, so the crate root can be a module of another crate. Only `serde` and `serde_json` are needed.
- `command_traits.rs` feeds `rust.rs`. Its role is inferred from the `use crate::command_traits` import, and it matches the goal's "generated command classes" for retry classification.
- Tests: `lib.rs` has a unit test `the_sdk_written_to_disk_is_the_committed_golden`. It generates into a temp dir with `ir::tests::documents()` and compares the file set and bytes with `tests/golden/rust/`. A backend added beside `rust.rs` would need a `Lang` variant, a `match` arm in `generate_sdk` and `templates/<lang>/` (inferred from this structure).
- The upstream tests `conformance.rs` and `spawn_conformance.rs` were not read. Presumably they check the corpus the package ships (inferred).

## Sources

Rust repo (`../ocx-sdk-rust/`):
- `ocx.toml`, `Cargo.toml`, `taskfile.yml`, `.copier-answers.yml`, `AGENTS.md`, `CLAUDE.md`, `README.md`, `cliff.toml`, `deny.toml`, `renovate.json`, `grimoire.toml`, `.gitattributes`, `CHANGELOG.md` (head).
- `taskfiles/{baseline,sdkgen,rust,test,docs,family,release,scripts,tools}.taskfile.yml` (desc lines for all; bodies for baseline, sdkgen, rust and test, in part).
- `scripts/{sdkgen_check,corpus_check,additive_contract,family_check,version_records,run_bindings}.py` (heads or docstrings; `sdkgen_check.py` mostly in full).
- `src/lib.rs`, `src/session.rs`, `src/retry.rs` (partial), `src/surface.rs` (head), `src/bootstrap/mod.rs`, `src/bootstrap/options.rs` (signatures), `src/generated/*.rs` (heads and `pub` signatures; `runtime.rs` and `contract.rs` in part).
- `tests/integration.rs`, `tests/conformance/{README.md,PROVENANCE,spawn/cases.json}`, `tests/fixtures/contract/PROVENANCE`, and directory listings of `tests/`, `tests/fixtures/` and `tests/support/`.
- `.github/workflows/*.yml` (key lines), `site/package.json`, `site/scripts/gen-content.mjs`, `docs/reference/api.md` (head), `agentic/rules/rust-library.md`.
- `.agents/goals/sdk-family-contract.md` (full), `.agents/goals/would-be-issues-sdk-family.md` (head), heads of the ADR, plan, discussion and `research_python_sdk_inventory.md`.
- `.claude/skills/ocx-sdk-reference/languages.md` (lines 25-60), grep hits for "python".
- `.ocx/toolchain/links/lint/sdkgen/content/` (listing), and the output of `ocx exec -g lint -- ocx-sdkgen --help` and `--version`.

Upstream (`../ocx/`, read-only):
- `crates/ocx_sdkgen/src/{lib.rs,main.rs,ir.rs,rust.rs}` (heads and the line ranges cited above), a listing of `crates/ocx_sdkgen/tests/` and `tests/golden`, and `packaging/sdkgen/metadata.json`.
