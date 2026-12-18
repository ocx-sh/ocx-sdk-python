# Research: sdkgen backend map
Date: 2026-12-18
Expires: 2027-03-18
Triggered by: hex-architect, Python SDK rebuild

Scope: what a second language backend of `ocx-sdkgen` must implement. All paths are under `../ocx` unless stated.
Examined commit of `../ocx`: 06ee5d39177f05f2b205b9c2fa4c00f3879de4a3. The crate is `crates/ocx_sdkgen`, shortened to `S/` below.
Decision recorded: the "what to build" list in section 6 follows the Rust backend one to one. The architect may cut it.

## 1 Generator pipeline

Data flow: three JSON documents, then `ir::load`, then one backend function, then files written to `--out`.

| Stage | Where | Notes |
|---|---|---|
| Documents | `S/src/lib.rs:86-95` | `reports`, `errors`, `cli`, optional `vendor_manifest` (the vendor manifest is read for its version only, `S/src/versions.rs:48-53`). |
| Read | `S/src/lib.rs:117-136`, `S/src/main.rs:13-15,53-58` | `--contract <dir>` reads `reports.json`, `errors.json`, `cli.json`. Default is three `include_str!` copies of `crates/ocx_schema/tests/golden/*.json`. |
| Lower | `S/src/ir.rs:261-282` | `ir::load` returns the language-neutral `Ir`. It refuses anything outside the representation subset, so a backend never sees one. |
| Dispatch | `S/src/lib.rs:155-158,177-192` | `enum Lang { Rust }`, then `match lang { Lang::Rust => rust::generate(&ir) }`, then `fs::write` per file. Files not emitted any more are left alone. |
| CLI | `S/src/main.rs:18-30` | clap `--lang` (ValueEnum on `Lang`), `--out`, `--contract`. A new variant appears in `--help` with no CLI edit. |

Input model (`S/src/ir.rs`):

| Type | Line | Content |
|---|---|---|
| `Ir` | 19-38 | `types`, `roots`, `globals`, `commands`, `exit_codes`, `categories`, `details`, `env`, `versions`. |
| `TypeDef` / `Shape` | 42-60 | `Struct(Vec<Field>)`, `ScalarEnum{base,entries}`, `Union(Vec<Variant>)`, `Alias(TypeRef)`. |
| `Field` | 64-71 | wire name, description, `TypeRef`, `required`. |
| `Variant` | 75-81 | `type` tag, description, fields (shared, then referenced struct, then own; `type` removed). |
| `TypeRef` | 85-96 | `Named`, `String`, `Integer`, `Number`, `Boolean`, `Array`, `Map` (string keys), `Opaque` (raw JSON). |
| `EnumEntry` | 107-117 | wire value (string or int), generated name, description, optional `category`, optional `exit_code`. |
| `Root` | 121-127 | report name, payload type name, `schema_version`. The error document is the last root, `ErrorDocument`. |
| `Command` / `Arg` | 131-163 | path words, version, summary, args (inherited `global` args first), `Vec<Output>`. Arg flags: `long`, `position`, `multiple`, `after_terminator`, `terminated`, `allow_hyphen_values`, `stdin_secret`. |
| `ValueKind` | 167-177 | `Switch`, `String`, `Path`, `Identifier`, `Platform`, `Integer`, `Choice(Vec<String>)`. |
| `Output` | 181-191 | `Report`, `ReportThenFail`, `Empty`, `Passthrough`, `ShellStream`, `RawDocument`. |
| `EnvVar` | 194-202 | name (may hold one `{PLACEHOLDER}`), value kind, summary, `secret`. Only `visibility == "public"` survives (`S/src/ir.rs:788-798`). |
| `Versions` | `S/src/versions.rs:15-26` | errors version, per-report versions, optional vendor manifest version, per-command versions. |

Neutral helpers already in `ir.rs`:
- `pascal` (`S/src/ir.rs:228-244`) and `variant_name` (247-254). The catch-all name is `Unknown`; a known value spelled `unknown` becomes `UnknownValue`.
- Duplicate checks: two tags that map to one variant name are refused (`ir.rs:488-491`).
- Inline scalar enums become types named `<Owner><Field>` (`ir.rs:397-406`).

What is language-neutral versus inside `rust.rs`:
- Neutral: everything in `ir.rs`, `versions.rs`, `subset.rs`, `command_traits.rs`, `lint.rs`, `compat.rs`.
- Inside `S/src/rust.rs` and not shared yet:
  - `classify` and `Mode` (`rust.rs:1220-1258`): turns a command's `outputs` into Report, Outcome, Empty or Raw. The rule is language-neutral and a Python backend must match it.
  - `is_passthrough` (`rust.rs:1233`) and `args_name` (1430-1439).
  - `SUCCESS_STATUSES` (`rust.rs:34-41`): six status enums with their success values. Fail-closed policy, so it is contract, not syntax.
  - `OWNED_GLOBALS` (`rust.rs:31`): `format`, `json`, `quiet`. The SDK owns these.
  - `MINIMUM_OCX = "0.6.4"` (`rust.rs:28`) and `ERROR_ROOT` (`rust.rs:1192`).
  - `boxed_fields` cycle detection (`rust.rs:795-839`): a Rust-only need.
  - Naming tables `RESERVED_TYPES`, `KEYWORDS`, `NO_RAW`, `OCX_METHODS` (`rust.rs:44-89`), `type_name`, `ident` (762-792): all Rust-specific.
  - Doc and wrap helpers (`rust.rs:844-943`): Rust doc-comment style, capped at 4 lines (`DOC_LINES`).

## 2 Output inventory of the Rust backend

`rust::generate` (`S/src/rust.rs:191-206`) returns nine files sorted by path. The goldens live in `S/tests/golden/rust/` (line counts from the committed files).

| File | Lines | Source in generator | Template or model |
|---|---|---|---|
| `lib.rs` | 20 | `Generator::root`, `rust.rs:1003-1010` | Fixed string. Module list plus `pub use`. |
| `types.rs` | 15430 | `types`, `rust.rs:246-292` | Model. 298 items: structs, scalar enums, tagged unions, aliases. Imports computed by scanning the body text. |
| `commands.rs` | 7937 | `commands`, `rust.rs:1261-1332` | Model. `GlobalOptions`, one `<Path>Args` struct per command with args, and `impl Ocx` with one method per command (78 versioned commands; golden has 590 `pub fn` incl. setters). |
| `contract.rs` | 364 | `contract`, `rust.rs:1110-1188` | Model plus fixed text. `MINIMUM_OCX`, `ERRORS`, `COMMANDS`, `PASSTHROUGH`, `MUTATING`, `REPORTS`, version lookups, `Decoded` trait, `decode_root` by name. |
| `env.rs` | 557 | `env`, `rust.rs:1012-1033` | Model plus fixed text. `PUBLIC` table (57 variables), one typed constant each, `EnvName`, `EnvPattern` (placeholder fill), `is_secret` with pattern matcher. |
| `exit.rs` | 681 | `exit`, `rust.rs:1035-1094` | Model. `ExitCode::is_success`, `ExitCode::category`, `ErrorDetail::exit_code`, and `is_success` for the six status enums. |
| `wire.rs` | 316 | `include_str!("../templates/rust/wire.rs")`, `rust.rs:175` | Verbatim template. `Unknowns` walker, `Secret`, `Argv` builder, `Invocation`. |
| `spawn.rs` | 478 | `templates/rust/spawn.rs` | Verbatim template. Child environment, bounded run, cancel, timeout, process tree kill (Unix group, Windows Job Object). |
| `runtime.rs` | 718 | `templates/rust/runtime.rs` | Verbatim template. `Error`, `Outcome`, `Raw`, `Limits`, `CancelToken`, `Handshake`, `Ocx` client, `call*` helpers, `locate`. |

The golden total is about 26,000 lines, of which `types.rs` and `commands.rs` are 90 percent.

### 2.1 Type emission (the decode semantics a backend must reproduce)

- Struct (`rust.rs:294-316`): required field plain, optional field absent from the wire when unset, never `null` (`serde_attribute`, `rust.rs:733-747`). Unknown properties are ignored. Types carry `#[non_exhaustive]`.
- Scalar enum (`rust.rs:464-547`): known entries plus `Unknown(value)` keeping the sent value. `from_value` and `value()`/`as_str()` round trip. Integer enums use `i64`.
- Union (`rust.rs:318-440`): the decoder reads `type` first.
  - A missing or non-string `type` is an error (`rust.rs:403-405`).
  - A known tag with a malformed payload is an error naming the tag, not an `Unknown` (`wire.rs:112-114`).
  - An unknown tag becomes `Unknown(whole object)`; it serializes back as sent (`rust.rs:388`).
  - Known arms serialize with `type` first, then required fields, then set optionals (`rust.rs:346-397`).
- Unknown pointers (`rust.rs:597-692`, `wire.rs:20-105`): every type implements `collect_unknowns`. Pointers are RFC 6901 escaped (`~0`, `~1`), sorted, and a union's pointer addresses the whole object.
- Integers are `i64`, so 2^53-1 stays exact. Number is `f64`. `Opaque` is raw JSON. Map keys are strings.
- Cyclic types get a `Box` (`rust.rs:795-839`). Python needs nothing here, but must support forward references.

### 2.2 Command emission

- Per command (`rust.rs:1351-1410`): the function name is the path joined by `_`, with `_command` appended if it collides with an `Ocx` method (`rust.rs:1441-1448`). The body builds argv, calls `arguments.push(&mut argv)`, then one `call*` helper.
- Return type from `classify`:
  - `Report` returns the payload type through `call`.
  - `Outcome` (Report plus ReportThenFail, same root) returns `Outcome<T>` through `call_outcome`.
  - `Empty` returns unit through `call_empty`.
  - Anything else returns `Raw` through `call_raw`, or `call_passthrough` when the command has `Passthrough`.
- Arg struct (`rust.rs:1483-1560`): required non-switch args are constructor parameters, the rest are `with_*` setters. This is SDK-API-01 clause 11 in `.claude/rules/ocx-sdk.md`.
- Arg binding (`rust.rs:1618-1687`):

| Arg kind | Argv call | Behaviour |
|---|---|---|
| switch | `switch(long, bool)` | `--long` when true. |
| value flag | `flag(long, values, presence, choices)` | One `--long=value` token per value. Empty value is `--long=`. Choice values are checked before spawn. |
| stdin secret | `secret(long, Option<Secret>)` | Flag in argv, value on stdin, one secret per call. |
| positional | `positional(id, values, presence, hyphen)` | Empty or leading `-` refused unless `allow_hyphen_values`. |
| after `--` | `operand(id, values, presence)` | Leading `-` is data. |
| terminated positional | `terminator()` | Emits `--` between a terminated positional and the next one (`rust.rs:1505-1510`). |

- Integer values are rendered with `to_string`. Paths are `PathBuf`. Identifier, Platform, Choice are strings.
- Refusals are collected and the first one surfaces from `finish` as `Error::InvalidArgument{arg, reason}` (`wire.rs:286-316`).

### 2.3 What the generated runtime does (the part a Python template must port)

- `Ocx::new` makes the binary absolute and checks it is a file. `discover` reads `OCX_BINARY_PIN`, then the first absolute `PATH` entry containing `ocx` (`runtime.rs:334-362,700-718`).
- Env builder: `with_env`, `with_secret_env`, `without_env`, `with_globals`, `with_limits`, `with_cancel`, `with_stderr_handler` (`runtime.rs:370-436`).
- Handshake (`runtime.rs:448-486`): runs `ocx --format=json version`, cached once. No `contract` key means `Error::Unsupported{found, minimum}`. Then the `VersionData` report is version-checked and decoded.
- Refusal before spawn (`runtime.rs:501-524`): compares the binary's error-document version, the command version and every output root version with the generated tables. Mismatch is `Error::ContractMismatch`. This is SDK-VER-01.
- `execute` (`runtime.rs:526-556`): builds argv with `--format=json` first, spawns, passes stderr to the handler, maps a signal death (no status) to `Error::Exited{status: None}`.
- Failure mapping (`runtime.rs:632-665`): stdout that has `command`, `exit_code`, `error` keys and a matching version is an `ErrorDocument` (`Error::Ocx`); otherwise `Error::Exited` with stderr.
- Error set (`runtime.rs:28-72`): `BinaryNotFound`, `Spawn`, `Ocx`, `Exited`, `ContractMismatch`, `Unsupported`, `InvalidArgument`, `Decode`, `OutputTooLarge`, `Cancelled`, `TimedOut`. Stderr shown in `Display` is cut at 2000 bytes (`runtime.rs:75`).
- Spawn (`spawn.rs:89-188`): no shell, `env_clear` then the computed environment, stdin null unless a secret exists, stdout and stderr capped (`Limits`), poll loop for cancel and deadline, interrupt then kill after `cancel_grace`, whole process tree ended (Unix process group, Windows Job Object), `DRAIN_FLOOR` of 1 s.
- Child environment (`spawn.rs:48-72`): parent, then caller pairs (a `None` value removes, Windows compares case-insensitively), then `OCX_BINARY_PIN` written last, replacing any case variant.
- The generated SDK holds no provision (download) code and no retry. Both are hand-written in each SDK repository. `contract.rs` only publishes the `MUTATING` and `PASSTHROUGH` lists (`rust.rs:1124-1137`). The `RETRYABLE` list in `S/src/command_traits.rs:58-98` is not emitted.

## 3 Contract inputs

Everything the generator reads is in `crates/ocx_schema`. The generator itself reads only three files.

| Input | Path | Format | Drives |
|---|---|---|---|
| `reports.json` | `crates/ocx_schema/tests/golden/reports.json` | JSON Schema subset, `reports` map of 62 roots plus 358 `$defs` | Types, roots, report versions (`schema_version` const of each `<Payload>Root` wrapper, `S/src/versions.rs:84-100`). |
| `errors.json` | `crates/ocx_schema/tests/golden/errors.json` | JSON Schema, `$id` ends `/errors/v2.json` | `ErrorDocument` type and its version (`versions.rs:73-82`). Registries `ExitCode` (14 entries), `ErrorCategory` (11), `ErrorDetail` (586 slugs) are `$defs` with `x-ocx-enum` (`ir.rs:666-671`). |
| `cli.json` | `crates/ocx_schema/tests/golden/cli.json` | Command tree `root`, plus `env`, `retired`, `removed` | Commands (88 nodes, 78 versioned and visible), args, output modes, public env manifest (57 of 154), command versions (`ir.rs:674-780`). |
| `vendor-manifest.json` | same directory | JSON Schema | Version only. `--contract` reads it when present; the embedded default does not (`main.rs:56`, `lib.rs:130-134`). |
| Exit code table | `ExitCode` `$def` in `errors.json` | `x-ocx-enum` entries with `value`, `name`, `description`, `category` | `ExitCode`, `category()`, `is_success` (value 0). |
| Slug to exit code | `ErrorDetail` entries with `exit_code` | same | `ErrorDetail::exit_code()`. |
| Command classes | `S/src/command_traits.rs:14-153` | Rust constants, not JSON | `MUTATING` (about 39 words, emitted, lines 14-54), `RETRYABLE` (about 39 words, not emitted, lines 58-98). A unit test checks each names a published command (`command_traits.rs:106-153`). |
| Environment manifest | `env` array of `cli.json` | `{name, value, visibility, summary, secret}` | `env.rs`. Names with `{X}` become patterns. |
| Contract ledger | `crates/ocx_schema/contract/ledger.toml` (2856 lines), `exemptions.toml`, `waivers/`, `baseline/{cli,errors,reports}.json`, `baseline/RELEASE` | TOML and JSON | The compat gate and lint only. The generator does not read them. |
| Conformance corpus | `crates/ocx_schema/contract/conformance/` | See section 7 | Decode and spawn conformance in every SDK. |
| Contract class table | `crates/ocx_schema/contract/contract.toml` | TOML | Document classes for `test/lint/test_contract_baseline.py`. Not generator input. |

The representation subset is `S/src/subset.rs`: keyword allowlist (`:12-40`), `x-ocx-enum`, `x-ocx-unknown-variant`, `x-ocx-opaque` markers (`:45-51`), vocabulary names (`:54-69`), `date-time` becomes alias `Timestamp` (`:69`).

Open point for the architect: the contract has no machine-readable "success statuses" table. `SUCCESS_STATUSES` (`rust.rs:34-41`) is a Rust constant. A Python backend should share it, not copy it.

## 4 Tests and gates of the crate

Crate tests (Bazel targets in `S/BUILD.bazel`, rows in `crates/TEST_TARGET_MAP.toml:278-306`):

| Target | File | What it does | Toolchain |
|---|---|---|---|
| `ocx_sdkgen_test` | unit tests in `src/*.rs` (75 cases) | Includes golden identity: `the_committed_golden_is_what_the_generator_emits` (`rust.rs:1781-1812`) and `the_sdk_written_to_disk_is_the_committed_golden` (`lib.rs:213-228`). Both hard-code `tests/golden/rust`. | Rust only. |
| `contract_lint` | `tests/contract_lint.rs` | Lint of the three documents against waivers and exemptions. | Rust only. |
| `compat_gate` | `tests/compat_gate.rs`, corpus `tests/compat_corpus/` (about 60 mutation cases) | Differ against `contract/baseline/` and the ledger. | Rust only. |
| `conformance` | `tests/conformance.rs` | Compiles `tests/golden/rust/lib.rs` as a module (`#[path]`, `:18-19`) and decodes every corpus case. | Rust compiler on the golden. |
| `spawn_conformance` | `tests/spawn_conformance.rs` | Calls `sdk::spawn::child_environment` for every case of `spawn/cases.json`. | Rust compiler on the golden. |
| `sdk_rust` | `tests/sdk_rust.rs` (53 tests) | Golden against `tests/fixtures/fake_ocx.sh` (POSIX sh, modes `stdin`, `env`, `flood`, `graceful`, `stubborn`, `daemon`, `selfkill`, `sleep`, `pgrp`, `tree`) and against the Bazel-built `ocx` (`SDK_TEST_OCX_BINARY`, `:36`). | Rust plus a built `ocx`. |
| `ocx_sdk_consumer` (other crate) | `crates/ocx_sdk_consumer/` | Compiles the golden as a dependent crate would, with the downstream lint set (`src/lib.rs:12-33`). | Rust. |

How the conformance tests run generated code: the Rust golden is pulled into the test crate as a source module, so no separate build step exists. A Python equivalent has no such shortcut. It needs a Python interpreter, the generated package on `sys.path`, and a runner that walks the same corpus.

Decode check (`S/tests/conformance.rs:57-132`, per case): decode by root name, compare unknown pointers, re-serialize and compare `fields` and `absent`, then run the outcome path with the given exit code. `CASE_FLOOR` is 35 (`:35`). Spawn check: `CASE_FLOOR` 8 (`S/tests/spawn_conformance.rs:31`), compares sorted pairs.

What a Python equivalent needs:
- A Python test target that runs the same two walks over `contract/conformance/`, plus a fake-child test set if the spawn runtime is ported.
- A golden for `tests/golden/python/` and a golden identity test parameterised by `Lang`.
- A way to run Python under Bazel. The repo has no `rules_python` and no `py_test` (grep of `MODULE.bazel` and `crates/*/BUILD.bazel` found none). The existing pattern is `sh_test` over a binary (`crates/ocx_cli/BUILD.bazel:205`, `crates/ocx_test_support/isolated.bzl:55`, acceptance suite `test/BUILD.bazel:4`). Choice for the architect: an `sh_test` that runs `python3 -I -m pytest`, or a Rust `#[test]` that spawns `python3`.

Is Python or uv available in ocx CI today? Yes, in four places:

| Job | Workflow lines | What is provided |
|---|---|---|
| `shard` (acceptance) | `.github/workflows/acceptance.yml:181-182` | `astral-sh/setup-uv`. |
| same | `acceptance.yml:195-198` | `actions/setup-python`, version 3.14, non-Linux runners only. Linux images ship `python3` (comment at `:185-188`). |
| `smoke-acceptance` | `.github/workflows/basic-repo.yml:285` | `astral-sh/setup-uv`. |
| `unit-native` | `.github/workflows/basic-repo.yml:364-367` | `actions/setup-python`, 3.14. |
| `unit-live-shells` | `.github/workflows/basic-repo.yml:197-199` (comment) | `ocx-sh/setup-ocx` with the project toolchain; `bazel:test:unit` runs `uv run`. |

The project toolchain pins `uv` 0.12.5 and `python-build-standalone` 3.14.7 (`ocx.toml:12-14`). The Bazel unit lane is `task bazel:test:unit`, called at `basic-repo.yml:228`; it runs `bazel test //crates/...`.

Version caution: `../ocx/ocx.toml:12-14` pins Python 3.14, while this repository's support floor is set in `pyproject.toml` (not read here). A backend that emits Python for 3.12 must not rely on 3.14 syntax.

Consumer-side gates this repo must mirror (from `../ocx-sdk-rust`): see section 7.

## 5 Build and release wiring

Cargo:
- `S/Cargo.toml:1-31`: package `ocx_sdkgen`, `[[bin]] name = "ocx-sdkgen"`, `publish = false`, dependencies `clap`, `serde`, `serde_json` with `preserve_order`, `thiserror`, `toml`. The `preserve_order` comment (`:16-18`) matters: field order in the output follows document order, and a `-p ocx_sdkgen` build must match the Bazel build.
- `include_str!` paths for templates are crate-relative (`rust.rs:175-177`).

Bazel (`S/BUILD.bazel`):
- Library: `compile_data = glob(["templates/**"])` (`:22`). A `templates/python/` directory is picked up with no edit.
- Binary `ocx_sdkgen_bin` (`:35-47`): `compile_data = ["//crates/ocx_schema:golden"]` for the three embedded documents, `stamp = 0`.
- `ocx_sdkgen_test` data: `glob(["tests/golden/**"])` (`:56-59`). A `tests/golden/python/` directory is picked up with no edit.
- Rust-specific wiring that has no Python twin yet: `golden_rust` filegroup (`:114-117`), `conformance`, `spawn_conformance`, `sdk_rust` srcs globs of `tests/golden/rust/**/*.rs` (`:141-143,167-170,189-192`).
- `crates/TEST_TARGET_MAP.toml` needs one row per new `rust_test` or `sh_test` target, with a case count that only rises (header lines 1-20).
- `crates/ocx_test_support/tests/workspace_structure.rs:1144-1145` lists raw `std::env` use in `templates/rust/spawn.rs` and the golden. A Python template is not a `.rs` file, so no row is needed.

Package layout (`packaging/sdkgen/metadata.json`): a `bundle` with `PATH=${installPath}/bin` and `SDKGEN_CORPUS=${installPath}/share/conformance` (constant, public). Binary list: `ocx-sdkgen`.
- `taskfiles/release.taskfile.yml:90-140` (`sdkgen:package`): builds or takes a binary, installs it to `content/bin/`, copies `LICENSE` and `LICENSE-THIRD-PARTY.md`, copies `crates/ocx_schema/contract/conformance` to `content/share/conformance`, then `ocx package create`. It fails when `share/conformance/` is missing from the archive (`:136-139`).
- The corpus is the whole `conformance/` directory, so `spawn/cases.json` and `README.md` ride along. The vendored copy in `../ocx-sdk-rust/tests/conformance/` has the same layout.
- A new corpus file added under that directory ships automatically. A Python-only fixture should live elsewhere or be added there on purpose.
- `taskfiles/release.taskfile.yml:148-209` (`sdkgen:check`) asserts the signer identity, the `id-token: write` split and the repository guard.

Canary publish path:
1. A green `verify-basic` push run on `main` triggers `.github/workflows/canary.yml:3-4`, which dispatches `release.yml` in dev mode.
2. `release.yml:601-614` job `post-sdkgen` calls `.github/workflows/sdkgen-publish.yml` with a frozen `version_tag` (`<X.Y.Z>-canary_<UTC>` for a canary).
3. `sdkgen-publish.yml` has three jobs. `build` (`:46-103`) compiles five targets (linux musl x86_64 and aarch64 by `cargo zigbuild`, macOS x86_64 and aarch64, Windows MSVC) with `cargo build --release --locked -p ocx_sdkgen`. `publish` (`:105-168`) packages each with `task release:sdkgen:package` and pushes `ghcr.io/ocx-sh/ocx/sdkgen:<tag>` with `--cascade` per platform. `sign` (`:170-end`) signs the final index digest keylessly; it is the only job with `id-token: write`.
4. `release.yml:621-655` job `announce-sdkgen` announces the tags from the artifact `sdkgen-published-tags`.
5. `.github/workflows/prune.yml:108-126` keeps `CANARY_KEEP` canaries.
6. Trust policy for consumers: `packaging/sdkgen/trust-policy.toml` pins the workflow identity at `refs/heads/main`.

Consequence: a Python backend reaches a published package only through a merge to `main` of `ocx-sh/ocx` and a canary build. The build builds the binary only, so a backend with embedded templates ships with no extra packaging step. Python goldens and templates are compile-time embedded or not shipped at all.

## 6 Seams and costs for adding `Lang::Python`

Every place that names Rust or the single language:

| Place | Lines | Change |
|---|---|---|
| `enum Lang` | `S/src/lib.rs:155-158` | Add `Python`. clap derives `--lang python`. |
| `generate_sdk` match | `S/src/lib.rs:179-181` | Add `Lang::Python => python::generate(&ir)`. |
| `pub mod rust;` | `S/src/lib.rs:80` | Add `pub mod python;`. |
| Golden tests hard-coded to Rust | `S/src/lib.rs:216-217,233` | Parameterise by `Lang` and golden directory. |
| Golden identity test | `S/src/rust.rs:1781-1812` | A twin in `python.rs`, with the regenerate hint naming `--lang python`. |
| `CRATE_ROOT = "lib.rs"` | `S/src/rust.rs:25` | Python root is `__init__.py`; own constant. |
| CLI help text | `S/src/main.rs:21` | None needed; "Language of the generated SDK". |
| Test files | `S/tests/conformance.rs`, `spawn_conformance.rs`, `sdk_rust.rs` | Each is Rust-only by `#[path = "golden/rust/lib.rs"]`. Python needs its own runners. |
| Bazel `golden_rust` and test srcs | `S/BUILD.bazel:114-117,141,167,189` | Python needs its own groups; `glob(["tests/golden/**"])` already covers data. |
| `TEST_TARGET_MAP.toml` | rows `:278-306` | One row per new target. |
| README | `S/README.md:1-21` | Stale: it describes only the lint. Update when adding the backend. |

Shared helpers worth reusing, or lifting out of `rust.rs` first:
- `ir::pascal`, `variant_name`, `load` (already neutral).
- `classify`, `Mode`, `is_passthrough` (lift to `ir.rs` or a `shape.rs`; the Python backend needs the same rule).
- `SUCCESS_STATUSES`, `OWNED_GLOBALS`, `MINIMUM_OCX`, `ERROR_ROOT` (lift to a neutral module so both backends agree).
- `command_traits::is_mutating`.
- `args_name` and the `<Path>Args` naming (language-neutral naming rule; the reserved-word handling is not).
- The `x-ocx-enum` value rendering `literal` (`rust.rs:590-595`) is only Rust string quoting.

What to build for Python (mirrors section 2):

| Piece | Python shape | Size estimate (lines of generator) |
|---|---|---|
| `python.rs` generator | Types as frozen dataclasses with `slots`, scalar enums as classes holding value plus known-name table and `from_value`, unions as a tagged class set with an `Unknown` arm, `to_json` and `from_json` per type, unknown-pointer walk. | 900-1300 |
| Command emission | One method per command on a client class, args as dataclasses with required-in-constructor and chainable setters or keyword-only options. | 400-600 |
| `contract`, `env`, `exit` modules | Tables and lookup functions. | 250-400 |
| Names and keywords | Python keyword and builtin collision table, `snake_case` for fields, `PascalCase` for types. | 100-150 |
| Templates `templates/python/` | `wire.py` (Argv, Secret, unknown walker), `spawn.py` (subprocess, no shell, caps, cancel, tree kill, env), `runtime.py` (client, errors, handshake, version refusal). | 1000-1500 total |
| Tests in the crate | Golden identity, a pytest conformance runner, spawn conformance runner, fake-child tests, BUILD and map rows. | 600-1000 |
| Golden | `tests/golden/python/`. Types and commands dominate; dataclasses are denser than serde code. | 12,000-20,000 generated lines |

Total new hand-written code in `ocx-sh/ocx`: roughly 3,500 to 5,500 lines plus a golden. For comparison the Rust backend is 2715 lines of `rust.rs` (about 1700 without tests) plus 1512 lines of templates and 2800 lines of tests.

Design points that the contract forces on any backend, with the rule that carries them:
- Fail closed on success statuses (`exit.rs`) and unknown exit codes (`Unknown(i64)` keeps the code, `is_success` only for 0).
- Keep unknown enum values and unknown union tags, ignore unknown properties, keep optional fields unset, keep integers exact to 2^53-1, refuse a schema-version mismatch. These are SDK-DEC-01 in `.claude/rules/ocx-sdk.md`, checked by the corpus.
- Spawn by the table (SDK-SPAWN-01): no shell, environment as `cases.json` says, secrets on stdin, bounded output, cancellation.
- Refuse before spawn on contract mismatch or old binary (SDK-VER-01, `runtime.rs:501-524`).
- Python integer caveat: Python `int` is unbounded and `json` keeps big integers, so exactness is free, but `float` for `Number` loses nothing the corpus tests.
- Python `bool` is a subclass of `int`; the decoder must not accept `true` for an integer field.
- Secret redaction in `repr` (`wire.rs:132-136` equivalent) and in env `Debug` (`runtime.rs:303-326`).
- Windows: environment name comparison is case-insensitive and process-tree end needs a Job Object (`spawn.rs:356-480`). Python can use `subprocess.CREATE_NEW_PROCESS_GROUP` and `ctypes` job objects, or accept a weaker tree kill and record it.
- Zero runtime dependencies (SDK-IDIOM-01). The generated Python must use only the standard library: `dataclasses`, `json`, `subprocess`, `threading`, `enum`.

Not generated today, so stays hand-written in `ocx-sdk-python` (the family rule SDK-PROV-01, SDK-RETRY-01, SDK-SURF-01):
- Provision (`discover`, `ensure`, download and verify).
- Retry policy.
- The session settings surface typed at the name level over the generated `env` constants.

## 7 Corpus and spawn-case shape, and how a consumer drives them

### 7.1 Decode corpus

Directory: `../ocx/crates/ocx_schema/contract/conformance/`. Format spec: `conformance/README.md`.
- 35 case directories (counted with `ls`): 25 `captured_*` and 10 `synthetic_*`, plus `spawn/`. The vendored copy in `../ocx-sdk-rust/tests/conformance/` has the same names.
- A case is a directory with two files, `instance.json` (the document as `ocx --format json` printed it to stdout) and `expect.json`.
- A directory without `expect.json` is skipped by the walk (`S/tests/conformance.rs:140`). `spawn/` has no `expect.json` for that reason.

`expect.json` keys:

| Key | Type | Meaning |
|---|---|---|
| `root` | string | A key of `reports`, or `ErrorDocument`. Feeds `decode_root(root, instance)`. |
| `exit_code` | int | The process status to feed with the instance as stdout. |
| `decode` | `ok` or `refused` | `refused` means contract mismatch. |
| `error` | `contract_mismatch` | Only with `refused`. |
| `outcome` | `success`, `failed_with_report`, `error_document` | Only with `ok`. Checked through the outcome path with the exit code. |
| `unknown` | sorted list of JSON pointers | Values that must land in an `Unknown` arm. |
| `fields` | object pointer to exact value | Optional. Pins kept-verbatim values and 2^53-1 integers. |
| `absent` | list of pointers | Optional. Fields that must stay unset after re-serialising. |

Examples (verbatim files):
- `captured_about/expect.json`: root `About`, exit 0, `decode: ok`, `outcome: success`, `unknown: []`.
- `synthetic_unknown_union_tag/expect.json`: root `SelfUpdateData`, `unknown: ["/handoff"]`, `fields: {"/status": "installed"}`.
- `synthetic_report_then_fail/expect.json`: root `UpdateReport`, exit 88, `outcome: failed_with_report`.

Check per case, as the Rust runner does (`S/tests/conformance.rs:57-132`):
1. Read `instance.json` bytes and `expect.json`.
2. `refused`: both `decode_root` and the outcome path must raise the contract mismatch. Stop.
3. `ok`: `decode_root` must return a decoded value; its `unknowns()` must equal `unknown`.
4. Serialise the decoded value to JSON; for each `fields` pointer the value must equal; for each `absent` pointer nothing may exist.
5. Run the outcome path with the exit code and the instance bytes as stdout; the result kind must match `outcome` (`error_document` must carry the same exit code).

Case floor: the Rust runner requires at least 35 cases, so a wrong directory reds. A Python runner needs the same guard.

### 7.2 Spawn cases

File: `conformance/spawn/cases.json`. Top level: `description` (the rule in prose, 1 string) and `cases` (14 entries).
Each case: `name`, `parent` (list of `[key, value]`), `caller` (list of `[key, value]` where value may be `null` to remove), `binary` (absolute path string), `child` (expected list of `[key, value]`, compared without order).

Rules the cases pin (`spawn/cases.json`, descriptions in `name`):
- The parent environment passes through, including `OCX_*` and `__OCX_*` names, in any letter case.
- Caller pairs replace or add; `null` removes.
- `OCX_BINARY_PIN` is written last, equals `binary`, and replaces any letter-case variant from parent or caller.
- A caller `null` for the pin does not remove it.
- Names that only resemble the pin (`OCX_BINARY_PIN_OLD`, `XOCX_BINARY_PIN`, `OCX_BINARY`) are kept.

The Rust runner (`S/tests/spawn_conformance.rs:69-88`) calls `sdk::spawn::child_environment(parent, caller, binary)`, sorts both sides and compares. The Python runner needs a function with the same three inputs, so the template must expose one pure function for that. Windows-style keys in a case (`C:\...`, `Path`) must work on Linux too: the comparison is by exact key unless the platform is Windows (`spawn.rs:66-72`). The case `mixed_case_pin_is_replaced_not_duplicated` removes the pin in any case on every platform (`spawn.rs:60`).

### 7.3 How a consumer drives the generator and the corpus

Consumer: `../ocx-sdk-rust` (`scripts/sdkgen_check.py`, `scripts/corpus_check.py`, `taskfiles/sdkgen.taskfile.yml:7-15`).

Record. `Cargo.toml:50-55` holds `[package.metadata.ocx-sdk] sdkgen = "<ref>:<tag>@sha256:<index digest>"`, plus `minimum-ocx` and `tested-ocx`. `ocx.toml:17-18` binds the tag. For Python the same record goes in `pyproject.toml` under `[tool.ocx-sdk]` (the architect decides the table name; the record forms are fixed by the scripts).

`sdkgen_check.py` (`../ocx-sdk-rust/scripts/sdkgen_check.py`):
- Two record forms (`:3-8`): `git+<https url>@<40 hex>` built with `cargo install --git ... --root target/sdkgen`, or `<ref>:<tag>@sha256:<64 hex>` run through `ocx package exec`.
- `SDKGEN_SOURCE=<ocx checkout>` overrides both and runs `cargo run --locked -p ocx_sdkgen -- --lang rust --out <dir>` in that checkout (`:84-86`).
- For an OCI record it first checks `ocx.lock`: the platform digests of the pinned index (`ocx --format json package inspect`) must equal the lock entry for the declared ref (`:60-71,93-96`).
- Command: `ocx-sdkgen --lang rust --out <tmp>`, then `generate` replaces `src/generated/`, `check` diffs the trees file by file and reports `missing`, `extra`, `differs` (`:100-110,117-135`).
- Python needs the identical script with `--lang python`, `src/ocx_sdk/_generated/` (or similar) as the tree, and a `pyproject.toml` reader instead of `Cargo.toml`. All logic is language-neutral except two constants: the lang flag and the output directory. The script is stdlib only and about 140 lines; copy and adapt, or share it.

`corpus_check.py` (`../ocx-sdk-rust/scripts/corpus_check.py`):
- The vendored corpus `tests/conformance/` carries a `PROVENANCE` file: header lines `commit`, `generator`, `repo`, `source`, then `<sha256>  <relative path>` per file (`:41-56`, sample header in `../ocx-sdk-rust/tests/conformance/PROVENANCE:1-6`).
- Self check: every vendored file is listed and its hash matches; with a git record the PROVENANCE `commit` equals the pinned commit (`:75-92`).
- Reference compare: for an OCI record, run `ocx --format json package env <record>`, read the `SDKGEN_CORPUS` item, and byte-compare the directory (`:111-121`). For a git record use `SDKGEN_SOURCE` or a shallow fetch (`:140-148`).
- This is how the consumer reads `SDKGEN_CORPUS`. It is the only route; the corpus is not in the crate sources of a consumer.
- Python needs the same script unchanged except the record reader.

The run in a consumer's tests: the Rust SDK compiles its own `src/generated` and runs the same walks (in-crate module `conformance`, `../ocx-sdk-rust/taskfiles/test.taskfile.yml:48`). A Python SDK would run its own pytest over `tests/conformance/` and a spawn walk over `tests/conformance/spawn/cases.json`.

Gaps found:
- No shared consumer-side runner exists. Each SDK writes its decode and spawn walk. Section 7.1 step list is the spec.
- Nothing in `../ocx` checks that a golden of a second language and the corpus agree except that language's own tests.
- `../ocx/crates/ocx_sdkgen/README.md` and the rule `.claude/rules/ocx-sdk.md` (SDK-GEN-01) state that Python is exempt until the generator has a Python backend. That sentence changes when the backend merges.
