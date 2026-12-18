# ADR: Rebuilt Python SDK on the family contract, and the Python backend of `ocx-sdkgen`

## Metadata

**Status:** Proposed
**Status note:** Written by the architect worker of the unattended rebuild run. The owner accepts or rejects it.
**Date:** 2026-12-18
**Deciders:** repository owner
**Tier:** high
**Conventions:** deviates (recorded in `agentic/rules/python-library.md`, see Repository contracts)
**Domain tags:** api, integration, security, devops, docs
**Related:** [mandate](../discussions/sdk-family-rebuild.md) · [Rust precedent](../../../ocx-sdk-rust/.agents/adrs/adr_ocx_sdk_rust_architecture.md)
**Supersedes:** none

One-way door: medium. The 0.3.0 publish fixes the module paths and the argument-object shape. The generator emit and the hand layer stay two-way doors behind the regenerate gate.

## Context

This repository publishes `ocx-sdk` (import `ocx_sdk`), a Python wrapper of the `ocx` CLI.
Today it is 11,657 hand-written lines over 13 modules, pinned to `ocx` 0.6.2 (`.agents/research/research_python_sdk_state_inventory.md` section 1).
The mandate rebuilds it for `ocx` 0.7.0 only, version 0.3.0, with no trace of earlier designs.
The family contract `.claude/rules/ocx-sdk.md` binds it, and SDK-GEN-01 now applies to Python too.

The generator `ocx-sdkgen` has one backend: `pub enum Lang { Rust }` (`../ocx/crates/ocx_sdkgen/src/lib.rs:155-158`).
Its pipeline is three JSON goldens, then `ir::load`, then `rust::generate` (`../ocx/crates/ocx_sdkgen/src/lib.rs:177-192`).
`rust::generate` returns nine files: three verbatim templates and six model-built ones (`../ocx/crates/ocx_sdkgen/src/rust.rs:191-206`).
Neutral rules still live inside `rust.rs`: `MINIMUM_OCX`, `OWNED_GLOBALS` and `SUCCESS_STATUSES` (`rust.rs:28-41`), `classify` and `Mode` (`rust.rs:1220-1258`), `ERROR_ROOT` (`rust.rs:1192`).
`command_traits.rs` owns `MUTATING` and `RETRYABLE`; only `MUTATING` and `PASSTHROUGH` reach the generated contract (`../ocx-sdk-rust/src/generated/contract.rs:114-167`).

The Rust SDK is the shape to follow (mandate, Decisions).
It is blocking only, generated except `session`, `retry` and `bootstrap`, and records its generator in `[package.metadata.ocx-sdk]` (`../ocx-sdk-rust/Cargo.toml:50-55`).

Facts read from the code that correct the mandate's assumptions:

1. `ocx env` returns entries, not a composed environment. `EnvVars.items` holds typed `EnvEntry` rows with `key`, `value`, `kind` and `separator` (`../ocx-sdk-rust/src/generated/types.rs:3313-3330,3535-3550`). The `[env]` merge carve-out therefore still has no `ocx` equivalent in JSON.
2. `ocx` 0.7.0 still owns `to_slug` (`../ocx/crates/ocx_util/src/string_ext.rs:54`). No command prints a slug, and the generated `EnvPattern.fill` takes the slug verbatim (`../ocx-sdk-rust/src/generated/env.rs:62`).
3. The generated `GlobalOptions` carries `project` and `config` (`../ocx-sdk-rust/src/generated/commands.rs:23-60`). No hand project layer is needed.
4. The deploy workflow installs the groups `default,docs` (`.github/workflows/deploy-site.yml:38-40`). Groups live in the repo-owned `ocx.toml`, so a docs-group `ocx` binding needs no template edit. The real blocker for a build-time capture is the registry the examples need.
5. `ocx` CI already runs a Rust floor job, `sdk-floor` (`../ocx/.github/workflows/basic-repo.yml:109-131`). A Python floor job can mirror it.
6. `MINIMUM_OCX` (0.6.4) is the oldest release that publishes the contract. The handshake never compares against it (`../ocx-sdk-rust/.agents/adrs/adr_ocx_sdk_rust_architecture.md:32`).
7. The installed `doc_examples.py` already has a `.py` runner row and the `# doc: <slug>` key (`.claude/skills/docs-quality-reference/checks/doc_examples.py:42-56`).

## Decision drivers

- SDK-WRAP-01: no OCX logic in the SDK beyond the two carve-outs `languages.md` names.
- SDK-GEN-01: the wire and process layer is generated, committed and never edited by hand.
- SDK-IDIOM-01: zero third-party runtime dependencies. The standard library is the serialization library.
- Python 3.12 or newer, `pyright` strict and `ruff` clean, generated output included. Every family clause with a Rust check gets a Python check of the same job (mandate, Requirements).
- One pull request in `ocx-sh/ocx`, merged once. Generator defects found later cost a second pull request.
- This repository's CI binds no Rust toolchain through `ocx`. GitHub-hosted images ship `cargo`, but building `ocx_sdkgen` from git there is unmeasured. The `../ocx` workspace patches three crates to git submodules (`../ocx/Cargo.toml:23-26`).
- Owner direction: blocking only is the default, and the public shape follows the Rust SDK.

## Considered options

Scores run from 1 to 5. The weighted total is the sum of weight times score.

### A1. Shape of the generator backend

- **A1a. Model walk plus verbatim templates.** A `python.rs` beside `rust.rs`, reading the same `Ir`. `wire.py`, `spawn.py` and `runtime.py` are `include_str!` templates. Neutral rules move to a shared `shape.rs` first.
- **A1b. IR export plus a Python renderer.** `--lang ir` writes the `Ir` as JSON. A Python script renders the package.
- **A1c. Template engine.** A crate such as `minijinja` renders every Python file from templates.

| Criterion | Weight | A1a | A1b | A1c |
|---|---|---|---|---|
| Consistent with the existing generator | 0.30 | 5 | 2 | 2 |
| One source for neutral rules | 0.25 | 4 | 3 | 4 |
| Cost in `../ocx` | 0.20 | 3 | 3 | 2 |
| Reviewable, deterministic output | 0.25 | 4 | 3 | 4 |
| **Weighted** | | **4.10** | 2.70 | 3.00 |

Risks: A1a doubles string-building code in Rust. A1b adds a second generator and a second runtime to the release. A1c adds a dependency and splits style between backends.
Reversibility: A1a is internal to the crate; a later move to templates changes no generated byte.
**Recommendation: A1a.** It is the shape the Rust backend proved, and the lift to `shape.rs` keeps both backends on one rule set.

### A2. Generated layout and module names

- **A2a. Private package plus facades.** The generator writes `src/ocx_sdk/_generated/`. The root re-exports its `__all__`. Three one-line facades make `ocx_sdk.types`, `ocx_sdk.env` and `ocx_sdk.contract` real modules.
- **A2b. Generated files inside `src/ocx_sdk/`,** mixed with hand modules.
- **A2c. Public `ocx_sdk.generated`** with no re-exports.

| Criterion | Weight | A2a | A2b | A2c |
|---|---|---|---|---|
| Regenerate-and-diff over one directory | 0.30 | 5 | 2 | 5 |
| Generator owns the surface | 0.30 | 4 | 5 | 5 |
| User import paths | 0.25 | 5 | 4 | 2 |
| Hand and generated code stay apart | 0.15 | 5 | 2 | 5 |
| **Weighted** | | **4.70** | 3.40 | 4.25 |

Risks: a facade could drift from its generated module. A test asserts each facade's `__all__` equals the generated one.
Reversibility: two-way until 0.3.0 ships; then a path move is a breaking release.
**Recommendation: A2a.** It mirrors the Rust private module with a glob re-export (`../ocx-sdk-rust/src/lib.rs:5-8`).

### A3. Type model

- **A3a. Frozen, slotted, keyword-only dataclasses** with an emitted `_decode` and `to_json` per type. Open enums are `Enum | Unknown[T]`. Open unions are one dataclass per arm plus `UnknownVariant`.
- **A3b. `TypedDict` views** over the parsed JSON, with no classes.
- **A3c. Dataclasses with one reflective decoder** in `wire.py` that walks type hints at run time.
- Rejected without scoring: `pydantic`, `msgspec` and `attrs`. Each is a runtime dependency and breaks SDK-IDIOM-01.

| Criterion | Weight | A3a | A3b | A3c |
|---|---|---|---|---|
| SDK-DEC-01 fidelity (unknowns, absent, ints, bool not int) | 0.30 | 5 | 2 | 4 |
| `pyright` strict can verify the codec | 0.25 | 5 | 3 | 2 |
| Standard library only | 0.20 | 5 | 5 | 5 |
| Immutable, safe to share across threads | 0.10 | 5 | 1 | 5 |
| Generated size | 0.15 | 2 | 5 | 4 |
| **Weighted** | | **4.55** | 3.20 | 3.80 |

Risks: import time of a module with about 300 classes. S6 measures it with `python -X importtime` and records the figure.
Reversibility: the codec is private; the dataclass fields are public and keep their names.
**Recommendation: A3a.** Emitted code is what the Rust backend does, and strict typing checks it.

### A4. Sync or async public API

- **A4a. Blocking only.** Async callers use `asyncio.to_thread` and a `CancelToken`.
- **A4b. Blocking plus a generated asyncio twin** of the client and spawn.
- **A4c. Async first,** with a sync wrapper.

| Criterion | Weight | A4a | A4b | A4c |
|---|---|---|---|---|
| Family parity, one runtime template to port | 0.30 | 5 | 3 | 2 |
| Correct cancel and process-tree kill | 0.25 | 5 | 3 | 3 |
| Cost in the generator | 0.25 | 5 | 2 | 2 |
| Service to async callers | 0.20 | 3 | 5 | 5 |
| **Weighted** | | **4.60** | 3.15 | 2.85 |

Risks: an asyncio caller blocks a worker thread per call. That is the documented route, as in Rust (`adr_ocx_sdk_rust_architecture.md:337`).
Reversibility: an async layer is additive later.
**Recommendation: A4a,** the mandate's default. The contract names no async clause.

### A5. Where the version records live

- **A5a. `[tool.ocx-sdk]` in `pyproject.toml`** with `sdkgen`, `minimum-ocx` and `tested-ocx`.
- **A5b. A separate `sdkgen.toml`.**
- **A5c. `ocx.toml` plus a constant** in `bootstrap`.

| Criterion | Weight | A5a | A5b | A5c |
|---|---|---|---|---|
| Travels inside the sdist | 0.30 | 5 | 3 | 2 |
| One file every gate script reads | 0.30 | 5 | 4 | 2 |
| Parity with the Rust metadata record | 0.25 | 5 | 2 | 2 |
| Edit friction | 0.15 | 4 | 5 | 4 |
| **Weighted** | | **4.85** | 3.35 | 2.30 |

Reversibility: two-way; the records check names every file that repeats the values.
**Recommendation: A5a.**

### A6. Pinning the generator before and after the canary

- **A6a. Git record, then OCI pin.** Until a canary carries the backend, the record is `git+https://github.com/ocx-sh/ocx@<40 hex>`. `SDKGEN_SOURCE` regenerates from a local checkout. In CI a git record skips regeneration with a printed line, and a plain-Python tree digest check runs instead. The pin moves to `ghcr.io/ocx-sh/ocx/sdkgen:<tag>@sha256:<index>` once the canary exists.
- **A6b. Build the generator from git in this repository's CI** with the runner's `cargo` on every run.
- **A6c. Hold the rebuild** until the canary publishes.

| Criterion | Weight | A6a | A6b | A6c |
|---|---|---|---|---|
| SDK-GEN-01 strength in CI | 0.30 | 2 | 5 | 5 |
| CI cost and complexity | 0.25 | 5 | 2 | 5 |
| Progress when the canary is late | 0.25 | 5 | 5 | 1 |
| Reversibility | 0.20 | 5 | 3 | 5 |
| **Weighted** | | **4.10** | 3.85 | 4.00 |

Risks: while the record is a git commit, CI proves only that the tree matches its recorded digest. A hand edit that also rewrites the digest passes CI; local `task verify` regenerates and catches it.
Reversibility: the pin move is one record edit plus `ocx.lock`.
**Recommendation: A6a.** The matrix alone does not decide it, since A6c is within 0.1. The mandate decides: the owner ruled out a hold and a stand-in wire layer, and A6b's uncached submodule-patched build is unmeasured.

### A7. Test tiers and the coverage policy for generated code

- **A7a. Conformance here, coverage on hand code.** A pytest harness runs the vendored corpus. Coverage omits `src/ocx_sdk/_generated/`. Conformance, integration and the upstream golden tests stand in for coverage there.
- **A7b. 100 percent coverage over everything,** generated code included.
- **A7c. Conformance upstream only,** nothing here beyond integration.
- **A7d. Measure generated code, gate hand code.** Coverage reports the generated tree but `fail_under` applies to hand code only.

| Criterion | Weight | A7a | A7b | A7c | A7d |
|---|---|---|---|---|---|
| Clause evidence in this repository | 0.35 | 5 | 5 | 1 | 5 |
| No exemption kept by hand across regenerations | 0.25 | 5 | 3 | 5 | 5 |
| Cost | 0.20 | 4 | 1 | 5 | 3 |
| Signal quality | 0.20 | 4 | 3 | 2 | 4 |
| **Weighted** | | **4.60** | 3.30 | 3.00 | 4.40 |

Risks: an untested generated branch hides until a user hits it. The upstream fake-child tests and the corpus cover the runtime paths.
Hand code with a Windows or macOS branch cannot reach 100 percent on the Ubuntu job. `exclude_also` therefore gains `if sys.platform == "win32":` and `if sys.platform == "darwin":`. The deep tier runs those branches as tests.
Reversibility: coverage `omit` is one line.
**Recommendation: A7a.** The generator could emit its own `# pragma: no cover`, so A7b is possible, but a 100 percent gate there only reports gaps fixable upstream. A7d adds a second report nobody gates on.

### A8. Capturing the shown output of usage examples

- **A8a. Committed output, compared in the gate.** The page holds the output fence. `task docs:capture` rewrites it. `task docs:capture-check` reruns every example and fails on a difference.
- **A8b. Regenerated by the site build,** never committed.
- **A8c. Terminal casts** recorded with `../ocx/test/recordings/cast_recorder.py`.

| Criterion | Weight | A8a | A8b | A8c |
|---|---|---|---|---|
| Deploy needs no registry or package push | 0.30 | 5 | 2 | 2 |
| A planted output change turns the gate red | 0.25 | 5 | 2 | 3 |
| Deterministic output | 0.20 | 4 | 3 | 3 |
| Page weight and accessibility | 0.25 | 5 | 5 | 2 |
| **Weighted** | | **4.80** | 2.95 | 2.45 |

Risks: an example that prints a digest, a temp path, the `ocx` version or the registry port differs per run or per binding bump. The capture script applies a fixed normalizer list over all four.
Reversibility: moving captures into the build later deletes fences, nothing else.
**Recommendation: A8a.** This departs from the mandate's default. A build-time capture would make every site deploy start a registry and push packages, so a registry fault blocks the site. A8a catches the same staleness in `task verify`.

## Decision

1. `ocx-sdkgen` gains `--lang python` as a model walk plus three verbatim templates, `wire.py`, `spawn.py` and `runtime.py` (A1a), after neutral rules move to `shape.rs`.
2. Generated code lives in `src/ocx_sdk/_generated/`, re-exported at the root and through three facades (A2a).
3. Types are frozen, slotted, keyword-only dataclasses with emitted codecs and open enums and unions (A3a).
4. The public API is blocking only (A4a).
5. `[tool.ocx-sdk]` in `pyproject.toml` records `sdkgen`, `minimum-ocx = "0.7.0"` and `tested-ocx = "0.7.0"` (A5a).
6. The generator is recorded by git commit until a canary carries the backend, then by OCI tag and index digest (A6a). CI checks a recorded tree digest meanwhile.
7. Conformance and integration run here. Coverage gates hand code at 100 percent and omits the generated tree (A7a).
8. Example output is committed in the page and compared by a gate that reruns the example (A8a). No casts.
9. Both carve-outs stay: `envmodel.compose` and `session.registry_slug`.
10. Argument objects take required arguments as constructor parameters. Optional arguments are keyword-only parameters with defaults, which is the Python reading of SDK-API-01.

## Component contracts

### C4 context

```mermaid
flowchart LR
  accTitle: C4 context of the Python SDK
  accDescr: A Python program uses ocx-sdk, which spawns the ocx binary and downloads it from the dist origin only on an explicit call.
  Dev["Python program [caller]"] -->|"typed calls"| Sdk["ocx-sdk [Python library]"]
  Sdk -->|"spawn, no shell, JSON on stdout"| Ocx["ocx binary [CLI 0.7.0]"]
  Sdk -->|"https, bootstrap.ensure only"| Dist["setup.ocx.sh or mirror [dist.json]"]
  Ocx -->|"OCI"| Reg["OCI registries"]
```

### C4 container

```mermaid
flowchart LR
  accTitle: C4 containers of the rebuild
  accDescr: The generator in ocx emits the generated package; the hand layer calls only its public API; gates compare the committed tree with a fresh generation.
  Gen["ocx-sdkgen [Rust binary, ../ocx]"] -->|"--lang python"| G["ocx_sdk._generated [committed Python]"]
  Corpus["SDKGEN_CORPUS [conformance cases]"] -->|"vendored with PROVENANCE"| T["tests/conformance [pytest]"]
  H["Hand layer [4 modules]"] -->|"public generated API"| G
  T -->|"decode and spawn cases"| G
  Gate["task sdkgen:check [script]"] -->|"regenerate and diff"| G
  Site["site [Starlight, @ocx-sh/theme]"] -->|"reads docs/ and docstrings"| H
```

The component level is the two module tables below: the generated output and the hand layer.

### Generator CLI and output for `--lang python`

```text
ocx-sdkgen --lang python --out <dir> [--contract <dir>]
```

`--out` receives exactly these files. The generator writes no other file and deletes none.

| File | Source | Content |
|---|---|---|
| `__init__.py` | model | Relative imports and a literal `__all__` list of the root names below. |
| `commands.py` | model | `GlobalOptions`, one `<Path>Args` per command with arguments, `class Ocx(_Client)` with one method per command. |
| `contract.py` | model | `MINIMUM_OCX`, `ERRORS`, `COMMANDS`, `REPORTS`, `PASSTHROUGH`, `MUTATING`, lookups, `Decoded`, `decode_root`. |
| `env.py` | model | `EnvName`, `EnvPattern`, `EnvVar`, `PUBLIC`, one constant per public variable, `is_secret`. |
| `exit.py` | model | One `CommandError` subclass per non-zero `ExitCode`, `error_class`, `category`, `detail_exit_code`, `is_success`. |
| `runtime.py` | template | `_Client`, `OcxError` tree, `Outcome`, `Raw`, `Limits`, `CancelToken`, `Handshake`, version refusal. |
| `spawn.py` | template | `child_environment`, bounded run, cancel, deadline, process-tree kill. |
| `types.py` | model | Every report, `ExitCode`, `ErrorCategory`, `ErrorDetail`, `ErrorDocument`, `ContractVersions`. |
| `wire.py` | template | `Argv`, `Secret`, `Unknown`, `UnknownVariant`, `JsonValue`, decode helpers, pointer escaping. |

Emission rules every backend test pins:

- Only relative imports, so the tree imports under any package name.
- Python 3.12 syntax and standard library only. PEP 695 `type` aliases are allowed.
- Output is stable under `ruff format` and clean under `ruff check` and `pyright` strict with this repository's settings. `pyright` runs with `--pythonplatform` Linux, Windows and Darwin, so the platform branches are type-checked.
- Fallback, bounded: if the golden still fails `ruff` after three fix attempts in S2, `pyproject.toml` gains per-file ignores for `src/ocx_sdk/_generated/*` (`D`, `RUF022`) and a format exclude. Regeneration cannot erase config lines, and the deviation rule lists them. `pyright` strict has no fallback.
- Each file starts with the SPDX header and `Generated by ocx-sdkgen. Do not edit.`
- Naming: types `PascalCase`, fields and methods `snake_case`. A Python keyword, `type`, or a builtin the emitted code uses gets a trailing `_`. A client method that collides with a `_Client` name gets `_command`, as in `rust.rs:1441-1448`.
- Decode semantics follow `rust.rs`. An absent optional is `None` and is never written. Unknown properties are ignored. A `bool` never decodes as an integer. A union reads `type` first.

### Generated package tree and public names

| Module | Public names |
|---|---|
| `_generated/__init__.py` | `Ocx`, `GlobalOptions`, every `<Path>Args`, `Outcome`, `Success`, `Failed`, `Raw`, `Limits`, `CancelToken`, `Handshake`, `Secret`, and every error class below |
| `_generated/types.py` | every report type, `ExitCode`, `ErrorCategory`, `ErrorDetail`, `ErrorDocument`, `ErrorBody`, `ContractVersions`, `Unknown`, `UnknownVariant`, `JsonValue` |
| `_generated/env.py` | `EnvName`, `EnvPattern`, `EnvVar`, `PUBLIC`, `is_secret`, one constant per public variable (57 today) |
| `_generated/contract.py` | `MINIMUM_OCX`, `ERRORS`, `COMMANDS`, `REPORTS`, `PASSTHROUGH`, `MUTATING`, `command_version`, `report_version`, `decode_root`, `Decoded` |
| `_generated/exit.py`, `runtime.py`, `spawn.py`, `wire.py` | private; their public names surface through `__init__` and `types` |

Generated shapes, as stubs:

```python
# Every dataclass below is frozen and slotted.
@dataclass(frozen=True, slots=True, kw_only=True)
class Limits:
    max_stdout: int = 64 * 1024 * 1024
    max_stderr: int = 4 * 1024 * 1024
    cancel_grace: float = 5.0
    timeout: float | None = None
class CancelToken:
    def cancel(self) -> None: ...
    @property
    def is_cancelled(self) -> bool: ...
class Unknown[T: (str, int)]: value: T
class UnknownVariant: tag: str; raw: Mapping[str, JsonValue]
class Success[R]: report: R
class Failed[R]: report: R; exit_code: ExitCode | Unknown[int]
type Outcome[R] = Success[R] | Failed[R]
class Raw:
    exit_code: ExitCode | Unknown[int]
    stdout: bytes
    stderr: bytes
    command: str
    def decode[R: Decoded](self, root: type[R]) -> R: ...
    def outcome[R: Decoded](self, root: type[R]) -> Outcome[R]: ...
class PackageAttestArgs:
    predicate: str | os.PathLike[str]
    predicate_type: str
    identifier: str
    _: KW_ONLY
    platform: str | None = None
    tags: Sequence[str] = ()
    identity_token_stdin: Secret | None = None
    no_tty: bool = False
@dataclass(frozen=True, slots=True, kw_only=True)
class GlobalOptions:   # one defaulted field per owned global flag, as commands.rs:23-60
    config: StrPath | None = None; project: StrPath | None = None; index: StrPath | None = None
    blob_cache_dir: StrPath | None = None; blob_dir: Sequence[StrPath] = ()   # StrPath = str | os.PathLike[str]
    global_: bool = False; remote: bool = False; offline: bool = False; frozen: bool = False
    jobs: int | None = None; log_level: str | None = None; color: str | None = None

# contract.py
MINIMUM_OCX: Final = "0.6.4"
ERRORS: Final[int]                        # version of the errors document, as contract.rs:29
COMMANDS: Final[Mapping[str, int]]        # command path to its contract version
REPORTS: Final[Mapping[str, int]]         # report root to its schema version
PASSTHROUGH: Final[frozenset[str]]
MUTATING: Final[frozenset[str]]
def command_version(command: str) -> int: ...      # KeyError never escapes: 0 for an unknown name
def report_version(root: str) -> int: ...
class Decoded(Protocol):
    def to_json(self) -> JsonValue: ...    # wire names; an unset optional is absent
    def unknowns(self) -> list[str]: ...   # sorted JSON pointers of every Unknown arm
def decode_root(root: str, document: JsonValue) -> Decoded | None: ...
    # None: root not published. Raises ContractMismatchError on another schema_version, DecodeError otherwise.

# spawn.py
def child_environment(
    parent: Iterable[tuple[str, str]],
    caller: Sequence[tuple[str, str | None]],
    binary: str | os.PathLike[str],
) -> list[tuple[str, str]]: ...

class Ocx(_Client):
    def __init__(self, binary: str | os.PathLike[str]) -> None: ...
    @classmethod
    def discover(cls) -> Ocx: ...          # OCX_BINARY_PIN, then PATH; else BinaryNotFoundError naming both
    @property
    def binary(self) -> Path: ...
    def with_env(self, name: str, value: str) -> Ocx: ...
    def with_secret_env(self, name: str, value: str) -> Ocx: ...
    def without_env(self, name: str) -> Ocx: ...
    def with_globals(self, options: GlobalOptions) -> Ocx: ...
    def with_limits(self, limits: Limits) -> Ocx: ...
    def with_cancel(self, cancel: CancelToken) -> Ocx: ...
    def with_stderr_handler(self, handler: Callable[[str, bytes], None]) -> Ocx: ...
    def handshake(self) -> Handshake: ...
    def about(self) -> types.About: ...                                  # Mode Report
    def package_attest(self, args: PackageAttestArgs, /) -> Raw: ...     # Mode Raw
    def update(self, args: UpdateArgs, /) -> Outcome[types.UpdateReport]: ...  # Mode Outcome
```

The conformance harness compares corpus pointers such as `/size` against `to_json()` output, so wire names apply and no field-name mapping exists.
A spawn case maps one to one: `parent` pairs, `caller` pairs where `null` removes the variable, and `binary` as the pin target.
`Ocx.discover` opens no connection and reads no cache; the cache belongs to `bootstrap`.

`with_*` methods return a new `Ocx`. Copies share one lock-guarded handshake cell, so a derived client never reruns `ocx version`.
Argument kinds map as `rust.rs:1618-1687` maps them. A switch is `bool` and a path is `str | os.PathLike[str]`. A repeated argument is `Sequence[str]` and a stdin secret is `Secret`.
A choice is `str`, checked before spawn against the contract list.
Return types come from the lifted `classify`: Report returns the payload, Outcome returns `Outcome[T]`, Empty returns `None`, everything else returns `Raw`.

### Hand-written layer

Every hand module imports only `ocx_sdk` public names and the standard library.

```python
# src/ocx_sdk/types.py, env.py, contract.py: facades, one shape each
from ocx_sdk._generated import types as _types
from ocx_sdk._generated.types import *  # noqa: F403
__all__: list[str] = []
__all__ += _types.__all__
```

```python
# src/ocx_sdk/session.py
class Session:
    def __init__(self) -> None: ...
    def var(self, name: EnvName, value: str) -> Session: ...
    def secret(self, name: EnvName, value: str) -> Session: ...
    def apply(self, ocx: Ocx) -> Ocx: ...
    def __repr__(self) -> str: ...      # values of secret() and of env.is_secret names print as <redacted>
def registry_slug(registry: str) -> str: ...   # carve-out: ocx_util StringExt::to_slug
# src/ocx_sdk/retry.py
TEMP_FAIL: Final = 75
@dataclass(frozen=True, slots=True, kw_only=True)
class RetryPolicy:
    attempts: int = 3
    initial_delay: float = 1.0
    max_delay: float = 30.0
    jitter: bool = True
    mutating: bool = False
    cancel: CancelToken | None = None
    sleep: Callable[[float], None] | None = None
    def should_retry(self, error: BaseException) -> bool: ...
    def delay(self, retry: int) -> float: ...
def is_retryable(error: BaseException) -> bool: ...
def run[T](policy: RetryPolicy, call: Callable[[], T]) -> T: ...
# src/ocx_sdk/bootstrap.py
TESTED_OCX: Final = "0.7.0"
class Channel(StrEnum): STABLE = "stable"; NEXT = "next"
class Source(StrEnum): PIN = "pin"; PATH = "path"; CACHE = "cache"; DOWNLOAD = "download"
@dataclass(frozen=True, slots=True, kw_only=True)
class Options:
    version: str | None = None
    channel: Channel | None = None
    dist_url: str | None = None
    mirror_url: str | None = None
    ca_bundle: str | os.PathLike[str] | None = None
    min_version: str | None = None
    cache_dir: str | os.PathLike[str] | None = None
    force: bool | None = None   # None defers to OCX_INSTALL_FORCE
    environment: Mapping[str, str] | None = None   # None snapshots os.environ once per call
@dataclass(frozen=True, slots=True)
class Found:
    path: Path
    version: str
    source: Source
    def into_ocx(self) -> Ocx: ...
def discover(options: Options | None = None) -> Found: ...
def ensure(options: Options | None = None) -> Found: ...
class BootstrapError(Exception): ...
# Subclasses, each `(BootstrapError)`: NoCandidateError (lists each reason), PinRejectedError,
# IncompatibleError (__cause__ is the OcxError), InsecureUrlError (not https, or URL credentials),
# CaBundleError, DownloadError (transport, proxy, HTTP status), ManifestError (bad dist.json, no row),
# ChecksumMismatchError, ArchiveError (format, member missing, cap reached), CacheError.
# src/ocx_sdk/envmodel.py: carve-out, the [env] merge of ocx env output
class ComposeError(ValueError): ...
def compose(entries: Iterable[EnvEntry], base: Mapping[str, str]) -> dict[str, str]: ...
```

### Public re-export list of `ocx_sdk/__init__.py`

```python
from ocx_sdk import _generated, bootstrap, contract, env, envmodel, retry, session, types
from ocx_sdk._generated import *  # noqa: F403

__version__: str   # importlib.metadata, with the package's own error when the distribution is absent
__all__ = ["__version__", "bootstrap", "contract", "env", "envmodel", "retry", "session", "types"]
__all__ += _generated.__all__
```

Hand types stay in their modules, as in Rust (`adr_ocx_sdk_rust_architecture.md:198`).
A test asserts four things. Generated root names are disjoint from hand module names, and each public object has one public path. Each facade's `__all__` equals its generated module's. `import ocx_sdk` works from the built wheel alone.

### Exception hierarchy

The tree is generated. `runtime.py` holds the fixed part; `exit.py` emits one class per non-zero `ExitCode` entry of `errors.json`.

```text
OcxError(Exception)
├── BinaryNotFoundError
├── SpawnError                      __cause__ is the OSError
├── ContractMismatchError           subject, expected, found
├── UnsupportedBinaryError          found, minimum  (version document without a contract)
├── InvalidArgumentError            arg, reason
├── DecodeError
├── OutputTooLargeError             stream, limit
├── CallCancelledError
├── TimedOutError
├── ExitedError                     status: int | None, stderr: bytes, command: str
└── CommandError                    document, command, exit_code, category, detail, retryable
    ├── FailureError, UsageError, DataError, UnavailableError, IoError, TempFailError
    ├── PermissionDeniedError, ConfigError, NotFoundError, AuthError
    └── PolicyBlockedError, UnsupportedError, PendingWorkError
```

- A class is named `<ExitCode name>` when that name ends in `Error`, and `<ExitCode name>Error` otherwise.
- `exit.error_class(code)` picks the subclass. An exit code outside the table raises the base `CommandError`, whose `exit_code` is `Unknown[int]`.
- The detail slug is the attribute `detail: ErrorDetail | Unknown[str] | None`. No class exists per slug, because 586 slugs would make every new slug a new public class.
- `str(error)` shows the command, the exit code, the slug and stderr cut at 2000 bytes, as `runtime.rs:75` does.

### Spawn rules

- The child gets exactly `child_environment(parent, caller, binary)` through `Popen(env=...)`, never the inherited block. That list is the parent snapshot, then the caller's pairs, then `OCX_BINARY_PIN` last, replacing any spelling of it (`../ocx-sdk-rust/src/generated/spawn.rs:43-62`).
- The SDK owns `OCX_BINARY_PIN`; `without_env` cannot remove it.
- A stdin secret is written by a dedicated writer thread, which then closes stdin. A child that exits without reading it raises no error; its exit status reports it.
- Two reader threads drain stdout and stderr under the `Limits` caps. The deadline and the cancel token cover the writer and both readers.
- No hand code reads `ErrorBody.message`. The family check enforces it.

### Retry classification

- `is_retryable` is true exactly for a `CommandError` with `retryable` true, and for an `ExitedError` with status 75. It never reads a message.
- `should_retry` also needs the error's own `command` to pass the class test. A command in `contract.PASSTHROUGH` is never retried. A command in `contract.MUTATING` is retried only when `mutating` is true. A command outside `contract.COMMANDS`, or an empty one, is never retried.
- `run` calls at most `attempts` times, with `max(attempts, 1)`. It returns the first value, including a `Failed` outcome or a `Raw` of any exit code. It re-raises the last error unchanged.
- `delay(n)` is uniform in `[0, min(max_delay, initial_delay * 2 ** (n - 1))]` with jitter, and that bound without. A fired `cancel` during a wait raises `CallCancelledError` within 50 ms.
- The defaults equal the Rust defaults (`../ocx-sdk-rust/.agents/adrs/adr_ocx_sdk_rust_architecture.md:720`), which is the shared schedule SDK-RETRY-01 asks for.

### Provision API

The contract mirrors Rust C-015 to C-024 and C-039 to C-041, on the standard library.

- `discover` tries `OCX_BINARY_PIN`, then the first `ocx` on `PATH`, then the cache, newest first. It opens no connection. A pin ending in `.bat` or `.cmd` is rejected without a spawn.
- A candidate is accepted when its handshake succeeds and its contract map matches the generated `contract` tables. A `PATH` or cache binary that fails this is skipped with a reason.
- `ensure` runs `discover` unless `force`. It downloads only on `NoCandidateError` or `force`. The version is the explicit one, else the channel's latest row, else `TESTED_OCX`.
- Download uses `urllib.request` with an explicit `ssl` context, an explicit proxy from the snapshot, a timeout on every request, and an `https`-only redirect handler.
- The archive must hash to the `dist.json` sha256 (`hashlib`). `tarfile` and `zipfile` read the single `ocx` member only, with a byte cap. `extractall` is never called.
- Trust boundary: `dist.json` and the archive come from one origin, so the checksum detects corruption, not a hostile origin. https to that origin is the trust anchor.
- The cache is `<root>/ocx-sdk/v1/<version>/<target>/` with `source.json`, the Rust layout, so both SDKs reuse one install.
- Install is the Rust C-041 rule: extract into a `.tmp-<random>` sibling, fsync, smoke-test, then one rename. No lock file: a lost race validates the winner by hash and handshake and reuses it.
- A cache hit re-hashes the binary against `source.json` before its handshake; a mismatch skips it.
- Values resolve as explicit field, then `OCX_INSTALL_*` from the snapshot, then the default. The ignored knobs of `www-setup` are accepted and ignored.
- It writes only below the cache root, sets no process variable, and never runs `ocx self setup` or edits PATH or a profile.
- Resolution order is the explicit value, then the environment, then the default; `force=False` overrides `OCX_INSTALL_FORCE=1`. An `https://` proxy is supported as well as `http://`: CONNECT over a verified TLS connection to the proxy, then TLS to the origin inside the tunnel, with the same trust settings on both hops.

### Session config typed at the name level

- `Session.var` and `Session.secret` accept only `EnvName`. An `EnvName` comes from a generated constant or from `EnvPattern.fill(segment)`.
- Values pass through as `str`, unparsed. `apply` calls `with_env` or `with_secret_env` once per pair, in insertion order; the last write wins.
- Environment is the carrier because `ocx` forwards `OCX_*` to child `ocx` processes and flags do not reach them.
- A session never touches provision variables, and provision never reads session names.

### The two carve-outs

| Carve-out | Module | Why `ocx` 0.7.0 does not cover it | Pin |
|---|---|---|---|
| `[env]` merge | `envmodel.compose` | `ocx env` JSON returns ordered `EnvEntry` rows. Composition exists only as shell text (`--shell`) or inside `ocx exec`. | Fixture cases generated from `ocx env` and `ocx exec -- env` of the tested binding, compared row for row. |
| Registry slug | `session.registry_slug` | `to_slug` lives in `../ocx/crates/ocx_util/src/string_ext.rs:54` and no command prints it. `EnvPattern.fill` takes it verbatim. | A fixture of input and output pairs extracted from the `to_slug` tests at the recorded commit, with PROVENANCE. |

Each carve-out is listed in the deviation rule. A third one fails the family check.

## Interface changes

What the 0.2.0 public API loses, renames and gains. No shim, alias or deprecation path exists.

| 0.2.0 name or behaviour | 0.3.0 | Kind |
|---|---|---|
| `Ocx` with hand methods, `Project`, `PackageCommands`, `ConfigCommands`, `PatchCommands` | generated `Ocx`, one method per command; the project root is `GlobalOptions(project=...)` | renamed and reshaped |
| Keyword arguments on each method, `UNSET`, `MaybeRetry`, `MaybeTimeout` | one `<Path>Args` object per command; `Limits.timeout`; `retry.run` | renamed |
| async methods (`*_async`) and the async spawn | none; `asyncio.to_thread` | lost |
| About 64 hand result classes (`AboutInfo`, `EnvReport`, `StatusReport`, ...) | generated report types in `ocx_sdk.types` | renamed |
| `error_envelope`, `partial_report`, `tolerated_report` | `CommandError.document`, `Outcome`, `Raw.decode` | lost |
| `ExitCode` (hand), `OcxError` and 25 subclasses, `VersionCompatError` | generated `types.ExitCode`, the generated tree above, `ContractMismatchError` and `UnsupportedBinaryError` | renamed |
| `TESTED_OCX_VERSION`, `MIN_SUPPORTED` | `bootstrap.TESTED_OCX`; `[tool.ocx-sdk]` records | renamed |
| `HostEnv`, `OcxConfig`, `ConfigOverrides`, auth types, `Forge`, `Transport`, `Resolve`, `LazyMode` | `session.Session` over `env` constants; generated enums in `types` | renamed |
| `ConstVar`, `PathVar`, `ListVar`, `ComposedEnv` | generated `EnvEntry` and `ModifierKind`; `envmodel.compose` | renamed |
| `RetryPolicy` at the root | `retry.RetryPolicy`, `retry.run`, `retry.is_retryable` | moved |
| `bootstrap.ensure(version=...)`, `DistSource` | `bootstrap.ensure(Options(...))`, `bootstrap.discover`, `Found` | reshaped |
| `PackageRef` | plain `str` identifiers, passed verbatim | lost |
| none | `ocx_sdk.contract`, `ocx_sdk.env`, `Outcome`, `Raw`, `Limits`, `CancelToken`, `Handshake`, `Secret`, `Ocx.handshake` | gained |

:::not-verified{#nv-1}
- No Python emit has run; every stub above is a sketch of the generated shape.
- Bazel `env_inherit` of `PATH` for `sdk_python` and the macOS interpreter path are unread in `../ocx/.bazelrc`.
- The Windows Job Object assignment window under `subprocess.Popen` is unmeasured.
- `griffe` handling of keyword-only dataclass fields and of `__all__ +=` is unconfirmed, and so is a `starlight-pydocs` split of one module over pages.
- Whether `cargo install --git` of `ocx_sdkgen` resolves the submodule `[patch.crates-io]` entries is untested.
:::

## Repository contracts

### `ocx.toml` bindings

| Binding | Group | Value |
|---|---|---|
| `sdkgen` | `lint` | `ghcr.io/ocx-sh/ocx/sdkgen:<canary tag>` once the canary exists; absent while the record is a git commit |
| `ocx` | `test` | the tested canary; `ocx.sh/ocx/cli:0.7.0-canary_20261215193821` first, the Rust SDK's binding |
| `ocx-previous` | `test` | `ocx.sh/ocx/cli:0.6.8_20261115222333`, refused by the suite |
| `uv`, `node`, `pnpm` and the rest | as today | unchanged |

Rule for the tested binding: the newest `ocx` canary whose handshake matches the generated contract tables.
If the Rust SDK's binding fails that test, the binding becomes the `ocx` canary built in the same run as the sdkgen canary.

### `pyproject.toml`

```toml
[tool.ocx-sdk]
sdkgen = "git+https://github.com/ocx-sh/ocx@<40 hex>"   # later: "ghcr.io/ocx-sh/ocx/sdkgen:<tag>@sha256:<64 hex>"
generated-sha256 = "<64 hex>"   # digest of src/ocx_sdk/_generated/, written by sdkgen:generate
minimum-ocx = "0.7.0"
tested-ocx = "0.7.0"
```

- `generated-sha256` is the sha256 over the sorted relative paths and bytes of the generated tree. Only `sdkgen:generate` and `sdkgen:repin` write it.
- `[project] dependencies = []`. Development tools move to `[dependency-groups] dev` (PY-PKG-07): `coverage`, `pytest`, `pyright`, `ruff`, `griffe`, `trustme`.
- `version` stays `0.2.0` until `task release:prepare`. Classifiers list 3.12, 3.13 and 3.14, the tested matrix.
- `[tool.coverage.run] omit = ["src/ocx_sdk/_generated/*"]`, `fail_under = 100` with branch coverage. `exclude_also` adds the two `sys.platform` guards of A7.
- `pyright` strict covers all of `src`, generated tree included. `reportUnnecessaryTypeIgnoreComment = "error"` covers `tests/typing`.
- `ruff` covers all of `src` with no per-file ignore for `_generated`, unless the bounded fallback of the emission rules fires.
- `pytest-asyncio`, `sybil` and `asyncio_mode` leave.

### Taskfile targets

The `ci:*` entry points keep their names, so the template-owned workflows need no edit.

| Target | Runs |
|---|---|
| `sdkgen:generate` | `scripts/sdkgen_check.py generate`: replaces `src/ocx_sdk/_generated/` and writes `generated-sha256` |
| `sdkgen:check` | `scripts/sdkgen_check.py check`: regenerates into an empty directory, fails on a missing, extra or changed file |
| `sdkgen:digest-check` | `scripts/sdkgen_check.py digest`: plain Python, no cargo; the tree must hash to `generated-sha256` |
| `sdkgen:repin` | `SHA=<40 hex>`: rewrites the record and both PROVENANCE `generator:` lines, then proves a byte-identical regeneration |
| `sdkgen:corpus-check` | `scripts/corpus_check.py`: vendored corpus against PROVENANCE and the recorded generator |
| `sdkgen:additive-proof` | `scripts/additive_contract.py`: optional flag and field regenerate with no `griffe` break; a required positional is a break |
| `family:check` | `scripts/family_check.py` |
| `api:check` | `scripts/api_check.py`: `griffe check` against the baseline tag |
| `scripts:test`, `scripts:records` | gate-script unit tests; `scripts/version_records.py` |
| `test:unit` | pytest over `tests/unit` and `tests/docs` binding tests, under coverage |
| `test:conformance` | pytest over `tests/conformance` |
| `test:bootstrap` | provision tests against the local TLS server |
| `test:integration` | `registry:2` pinned by digest, then `scripts/run_bindings.py` once per binding |
| `test:integration-free` | the same without a registry, for the deep tier |
| `docs:capture`, `docs:capture-check` | rewrite or compare the output fences |
| `docs:check`, `docs:build`, `site:lighthouse` | docs gate, Starlight build, budgets |
| `types` | `pyright` strict three times, with `--pythonplatform` Linux, Windows and Darwin |
| `ci:lint` | format check, lint, types, `scripts:test`, `scripts:records`, `family:check`, `api:check`, `sdkgen:digest-check`, `sdkgen:check`, `sdkgen:corpus-check`, `sdkgen:additive-proof` |
| `ci:test` | unit, conformance, bootstrap, integration, `docs:capture-check`, coverage report |
| `ci:docs` | `docs:check`, `docs:build`, `site:lighthouse` |
| `ci:deep` | unit, conformance and bootstrap on 3.12 to 3.14, `test:integration-free` |
| `verify` | `ci:lint`, `ci:test`, `ci:docs`, `lock:check`, `baseline:check`, `secrets` |

In CI, `CI=true` makes the three generator gates (`sdkgen:check`, `sdkgen:corpus-check`, `sdkgen:additive-proof`) key on the record form, not on `cargo`. A git record prints one SKIPPED line naming the record and exits 0. An OCI record runs them through `ocx package exec`.
`sdkgen:digest-check` always runs, so CI still catches a hand edit that leaves the digest alone.
`task verify` locally sets no such switch and runs all generator gates. It needs `SDKGEN_SOURCE` or a buildable git record, and `site:lighthouse` needs Chrome. A missing tool fails with the command that installs it.

### Gate scripts

| Script | Checks | Origin |
|---|---|---|
| `scripts/sdkgen_check.py` | record forms, `ocx.lock` digest for an OCI record, regenerate and diff, tree digest, repin | `../ocx-sdk-rust/scripts/sdkgen_check.py`, with a `pyproject.toml` reader, `--lang python` and the output path changed |
| `scripts/corpus_check.py` | PROVENANCE completeness and hashes; byte equality with `SDKGEN_CORPUS` or the git source | Rust copy, record reader changed |
| `scripts/version_records.py` | the `sdkgen` record equals both PROVENANCE `generator:` lines; `tested-ocx` equals `bootstrap.TESTED_OCX`, the `ocx` binding's core version, `README.md` and `docs/reference/api.md` | Rust shape, Python file list |
| `scripts/binding_plan.py` | each `ocx.sh/ocx/cli` binding with `accept` or `refuse` by core version against `tested-ocx` | Rust copy, record reader changed |
| `scripts/run_bindings.py` | runs pytest once per binding with `OCX_SDK_TEST_BINARY`, `OCX_SDK_TEST_EXPECT`, `OCX_SDK_TEST_CORE` | Rust shape, pytest for nextest |
| `scripts/family_check.py` | see below | new, same job as the Rust one |
| `scripts/api_check.py` | `griffe check`; baseline is the newest `vX.Y.Z` tag whose tree holds `src/ocx_sdk/_generated/`; none means a printed SKIPPED; a break passes only when the version's minor exceeds the baseline's | new |
| `scripts/additive_contract.py` | the additive-contract proof of the Rust ADR, with `griffe` | new, Rust logic |
| `scripts/doc_capture.py` | runs bound examples, normalizes temp paths, digests and durations, rewrites or compares output fences | new |
| `scripts/tests/` | one unit-test file per script | new |

`family_check.py` fails on any of these:

- `subprocess`, `os.system`, `os.exec*`, `os.spawn*` or `os.popen` outside `src/ocx_sdk/_generated/`.
- An attribute read of `.message` outside the generated tree.
- An import in `src/ocx_sdk` that is neither standard library (`sys.stdlib_module_names`) nor `ocx_sdk`.
- A non-empty `[project] dependencies` or any `[project.optional-dependencies]` entry.
- `self setup`, a PATH write, or a profile path in `bootstrap.py`.
- A facade that holds anything beyond its re-export, or a carve-out function outside the two listed.

### CI jobs

The workflows stay as the baseline v0.3.8 renders them. `verify-basic` runs `ci:lint`, `ci:test` and `ci:docs`. `verify-deep` runs `ci:deep` on Ubuntu, macOS and Windows. `deploy-site` runs `ci:docs`, which needs no `ocx` binding because captures are committed. `release.yml` is not touched and not dispatched.
The integration tier needs docker on the Ubuntu runner; macOS and Windows run `test:integration-free`.

### Family clause coverage

| Clause | Contract section | Gate | Unverified or vacuous part |
|---|---|---|---|
| SDK-WRAP-01 | The two carve-outs | `family:check` (carve-out list, process calls) | unverified: reading heuristic. A reviewer looks for hand code that parses a reference or computes a path, slug or digest. |
| SDK-GEN-01 | Generator CLI and output | `sdkgen:check` locally; `sdkgen:digest-check` in CI | CI regeneration is vacuous while the record is a git commit. |
| SDK-DEC-01 | Generated shapes | `tests/conformance/test_decode.py` | none |
| SDK-SPAWN-01 | Spawn rules | `tests/conformance/test_spawn.py`; `family:check` process scan | none |
| SDK-VER-01 | Exception hierarchy | `test:integration` refuse binding | none |
| SDK-SURF-01 | Session config | `tests/unit/test_surfaces.py` | none |
| SDK-PROV-01 | Provision API | `test:bootstrap`, `tests/bootstrap/test_parity.py` | none |
| SDK-ERR-01 | Exception hierarchy | corpus error cases; `family:check` `.message` scan | none |
| SDK-RETRY-01 | Retry classification | `tests/unit/test_retry.py` | unverified: reading heuristic. A reviewer compares the default schedule with the Rust defaults. |
| SDK-IDIOM-01 | Hand-written layer | `family:check` import scan and empty dependency list; `uv lock --check` | none |
| SDK-API-01 | Interface changes | `api:check`, `sdkgen:additive-proof` | `api:check` prints SKIPPED for the whole 0.3.0 cycle, since no tag holds the generated tree. The additive proof skips in CI on a git record. Return and attribute types are unverified: reading heuristic. |

### Deviation rule

Path: `agentic/rules/python-library.md`, wired in `grimoire.toml` `[rules]` as `python-library`, as `../ocx-sdk-rust/grimoire.toml:15-16` does.
It must list:

1. The Family clause coverage table above, row for row.
2. SDK-API-01, Python reading: optional arguments are keyword-only parameters with defaults, not setters. `griffe` does not see return or attribute types.
3. SDK-IDIOM-01: the serialization library is the standard library `json`; no row lists a third-party runtime package.
4. The two carve-outs with their pins.
5. PY-SEC-03: session secrets reach the child environment, because that is the `ocx` auth carrier. They are redacted in every `repr`.
6. PY-PROC-03: the generated spawn reads stdout and stderr with two bounded reader threads, because `communicate()` has no output cap.
7. Coverage: the generated tree is omitted; conformance and the upstream golden tests stand in. The `sys.platform` guards are excluded and run in the deep tier.
8. Docs: example output is committed and compared, so a site deploy needs no registry.
9. SDK-GEN-01 in CI: regeneration skipped with a printed reason while the record is a git commit; the tree digest check runs.
10. The `ruff` per-file ignores for the generated tree, only if the emission fallback fired.

Removed in the same change: every `agent-config/` rule a bundle covers, `agent-config/architecture.md`, the `[rules]` rows that named them, and `.claude/artifacts/`.

## Test strategy

| Tier | What | Where | Gate |
|---|---|---|---|
| Unit | `session`, `retry`, `bootstrap` internals, `envmodel`, `registry_slug`, root surface, facades | `tests/unit/` | 100 percent branch coverage of hand code |
| Typing | negative call sites pinned by `# pyright: ignore[...]` with unnecessary-ignore as an error: a missing required argument, assignment to a frozen field, `Session.var` with a `str` name | `tests/typing/` | `task types` |
| Conformance, decode | every corpus case: `decode_root`, `unknowns`, `fields`, `absent`, outcome path; floor 35 | `tests/conformance/test_decode.py` | `test:conformance` |
| Conformance, spawn | every case of `spawn/cases.json` through `child_environment`; floor 8 | `tests/conformance/test_spawn.py` | `test:conformance` |
| Error cases | the corpus error documents select the class by exit code and keep an unknown slug | part of decode | `test:conformance` |
| Two surfaces | every `Session` name is in `env.PUBLIC`; `bootstrap` reads only its variables from the snapshot | `tests/unit/test_surfaces.py` | `test:unit` |
| Provision | discover order, contract-map adoption, https refusal, checksum mismatch, single-member read, concurrent install, cache permissions; `trustme` CA per session | `tests/bootstrap/` | `test:bootstrap` |
| Parity | vendored `www-setup-knobs.toml` against `Options` resolution | `tests/bootstrap/test_parity.py` | `test:bootstrap` |
| Retry | classification, mutating opt-in, passthrough never, delay bounds, cancel during wait | `tests/unit/test_retry.py` | `test:unit` |
| Integration | `accept`: discover, round trip against the registry, child exit, pin; `refuse`: `handshake`, `about`, `index_list`, `package_pull`, `package_inspect` each raise `ContractMismatchError` or `UnsupportedBinaryError` before running | `tests/integration/` | `test:integration` per binding |
| Docs examples | binding of fence to file; each example's own assertions; capture compare | `tests/docs/` | `test:unit`, `test:integration`, `docs:capture-check` |

- The corpus root is `$SDKGEN_CORPUS` when set, else the vendored `tests/conformance/`. A run that selects no case fails.
- A missing `OCX_SDK_TEST_BINARY` in the integration tier fails, naming the task to run.
- Every new gate is shown red once against a broken copy before it lands (PY-CORE-07).

## Docs architecture

Order: `docs-plan`, then pages, then `docs-instrument`, then `docs-review`.

1. `docs-plan` writes `.agents/discovery/docs-plan.md`: tasks in three tiers, the page inventory with `doc_type` and `doc_tier`, a coverage table and a delete list. It lives outside `docs/`, because `site/scripts/gen-content.mjs` publishes everything under `docs/`.
2. Pages are written from that inventory. The first-steps pages state the precondition (an `ocx` binary, or network for `bootstrap.ensure`) and carry the parity table (DOC-DISC-24, DOC-DISC-25).
3. `docs-instrument` wires `doc_declaration.py`, `prose.py`, `page_type.py`, `landing_check.py`, `doc_examples.py` and `links_raw.py` over an explicit file list into `docs:check`, plus `markdownlint-cli2`.
4. `docs-review` grades every page. The closing loop ends at a clean report or a listed remainder.

Example tree with declared keys:

```text
tests/docs/
  conftest.py                 # binding test: fence body equals the region; every example has a fence
  <slug>.py                   # line 1 to 10 holds "# doc: <slug>"; the shown region sits between "# doc-begin" and "# doc-end"
docs/guide/<page>.md
  ```python-run
  # doc: <slug>
  ...region...
  ```
  <!-- output: <slug> -->
  ```text
  ...captured output...
  ```
```

- The `# doc: <slug>` line stays in the fence, because `doc_examples.py` binds by it. The binding test drops that line before it compares the fence body with the region.
- `doc_capture.py --write` runs each example against the tested `ocx` binding and the task-started registry. It normalizes temp paths, digests, durations, the `ocx` version string and the registry port, then rewrites the fence after its marker.
- `doc_capture.py --check` does the same run and fails on any difference. A planted change to an example's print turns it red.
- Each example file also asserts its own result in its test, so the rewriting runner is never the only check (DOC-EX-23).
- An output fence without a marker and a bound example fails the binding test. No typed transcript remains.
- No cast and no `Terminal` player. The recorder lives in `../ocx/test/recordings/` and this repository's CI cannot run it.

Site needs:

- `@ocx-sh/theme` 0.7.0 or the newest release at build time, as `../ocx-sdk-rust/site/package.json:13` uses; Starlight 0.42.x; `starlight-pydocs` for the API reference.
- `site/reference-groups.mjs` is generated from the `__all__` lists by a packing rule. Members fill a page in `__all__` order until a DOM estimate reaches 700 elements, then a new page starts. A class split over pages keeps the existing `cont` pattern.
- The DOM estimate per member is calibrated once in S9 from one built page and stored beside the rule.
- `check-reference.mjs` fails when a public name or a public member appears on no page.
- Fallback if Lighthouse budgets still fail after the packing rule: `<Path>Args` classes and `env` constants render as compact tables of name, type and default, with no per-member section.
- Budgets stay: HTML 14,200 bytes, scripts 11 KB, total 147 KB, DOM 800, all four Lighthouse categories at 1.

## NFR coverage

| Axis | Coverage |
|---|---|
| Security | No shell: `Popen` with a list argv and `shell=False`. Child environment and stdin as in Spawn rules. A `stdin_secret` argument travels on stdin only. `Secret` and secret session values print as `<redacted>`. Bootstrap: https only including redirects, sha256 from `dist.json`, size caps, single-member read, owner-only cache directories, `.bat` and `.cmd` pins refused. |
| Operability | No machine change. One cache directory. Every error names the command, the exit code or the path, and the next step. `logging.getLogger(__name__)` only (PY-OBS-01). |
| Latency | One `ocx --format=json version` per client lineage, cached and shared by copies. Then one process per call. Retry adds at most 30 s per wait by default. Import time of `types` is measured once and recorded. |
| Availability | Retry covers retryable documents and exit 75 only. Bootstrap retries transport errors three times. |
| Cost | Zero runtime dependencies. Development tools live in `[dependency-groups]`. The generated tree adds an estimated 12,000 to 20,000 lines (`.agents/research/research_sdkgen_backend_map.md` section 6). |
| Portability | Windows: case-insensitive environment names in `child_environment`; process-tree kill through a kill-on-close Job Object over `ctypes`; `CTRL_BREAK_EVENT` as the interrupt. |

## Work in `../ocx`

One branch and one pull request from a worktree of `../ocx`. The run reads `../ocx/AGENTS.md`, `../ocx/CLAUDE.md` and `../ocx/.agents/memory/hex.md` before the first edit.

Files added or changed:

| Path | Change |
|---|---|
| `crates/ocx_sdkgen/src/shape.rs` | new: `Mode`, `classify`, `is_passthrough`, `SUCCESS_STATUSES`, `OWNED_GLOBALS`, `MINIMUM_OCX`, `ERROR_ROOT`, the `<Path>Args` naming rule |
| `crates/ocx_sdkgen/src/rust.rs` | uses `shape.rs`; the Rust golden stays byte-identical |
| `crates/ocx_sdkgen/src/python.rs` | new backend, with unit tests and its golden identity test |
| `crates/ocx_sdkgen/src/lib.rs` | `Lang::Python`, `pub mod python; pub mod shape;`, the on-disk golden test parameterised by language |
| `crates/ocx_sdkgen/templates/python/{wire,spawn,runtime}.py` | new templates |
| `crates/ocx_sdkgen/tests/golden/python/` | the nine committed files |
| `crates/ocx_sdkgen/tests/python/` | `run.py`, `test_conformance.py`, `test_spawn_conformance.py`, `test_sdk.py`, `fake_ocx.py`, `pyproject.toml` with this repository's `ruff` and `pyright` settings |
| `crates/ocx_sdkgen/tests/sdk_python.rs` | new `rust_test`: spawns the interpreter on each Python module, fails when none of 3.12 or newer is found. Item-level `#[expect(clippy::disallowed_types)]` on `std::process::Command` and `#[expect(clippy::disallowed_methods)]` on the `SDKGEN_TEST_PYTHON` and `PATH` reads, each with a reason, as `sdk_rust.rs` does |
| `crates/ocx_test_support/tests/workspace_structure.rs` | one `RAW_ENV_RESIDUE` row for `crates/ocx_sdkgen/tests/sdk_python.rs`; rows for `templates/python/spawn.py` and the golden are not needed, since the table scans Rust |
| `crates/ocx_sdkgen/BUILD.bazel` | `golden_python` filegroup; `sdk_python` target with the golden, runner, corpus and `//crates/ocx_cli:ocx` as data; `env_inherit` for `SDKGEN_TEST_PYTHON` and `PATH` |
| `crates/TEST_TARGET_MAP.toml` | one row for `sdk_python` |
| `crates/ocx_sdkgen/README.md` | describes the generator and both languages |
| `.github/workflows/basic-repo.yml` | new job `sdk-floor-python` beside `sdk-floor`: Python 3.12, pinned `ruff` and `pyright` over the golden, then `run.py` |

The Python runner uses `unittest` from the standard library, so the crate's tests need no package index.
The interpreter probe order is `SDKGEN_TEST_PYTHON`, then `python3`, `python` and `py -3` on the inherited `PATH`. The first one at 3.12 or newer wins. A missing or older interpreter is a failure, never a skip.
`sdk_python` also runs natively on the macOS and Windows unit lanes (`../ocx/.github/workflows/basic-repo.yml:343-380`), which set up Python 3.14.
The fake child `fake_ocx.py` runs on POSIX only, through a `#!/usr/bin/env python3` line, as `sdk_rust.rs` gates `fake_ocx.sh` on `cfg(unix)`. On Windows, the fake-child process-tree cases are the one platform-gated skip. The pull request text names it. Decode, spawn-table conformance and the golden checks still run there.
`ruff` and `pyright` versions in `sdk-floor-python` equal this repository's `uv.lock`.

Sequence:

1. Push the branch and open the pull request. Its CI must show `sdk_python`, `sdk-floor-python`, `conformance`, `spawn_conformance` and the golden identity tests green.
2. Merge with `gh pr merge --rebase --admin` only where the owner's goal text grants it, and never over a red required check. Without the grant the run stops at a green pull request and lists the merge.
3. Read the merged commit from `main`, never from the branch, because a rebase merge rewrites ids.
4. A green `verify-basic` on `main` triggers `canary.yml`, which dispatches `release.yml` in dev mode. Its `post-sdkgen` job publishes `ghcr.io/ocx-sh/ocx/sdkgen:0.7.0-canary_<UTC>`.
5. When the tag appears, move the record to tag plus index digest, bind `sdkgen` in `ocx.toml`, refresh `ocx.lock`, and prove a byte-identical regeneration.

Wait budget: the run waits at most 90 minutes after the merge for the tag. The run does other stages meanwhile and never polls in a tight loop.
Fallback, when the budget runs out, the canary run fails, or it never starts: the record stays the `main` commit. The run dispatches no release workflow and reruns none. The pin move is a listed follow-up with its exact commands.
Without a merge grant, the interim record is the pull request head commit. The final report then gives the owner this hand-over: merge the pull request, then run `task sdkgen:repin SHA=<main commit>`.
`sdkgen:repin` exists because the rebase merge rewrites that commit id.

Two paste-ready issues for `ocx-sh/grimoire-lore` go into the final report. The first carries the bundle text that changes when the backend merges: the SDK-GEN-01 exemption, the Python section of `languages.md`, and the Python block of `gates.md`. The second lists the defects of the shipped docs checks: `doc_examples.py` lacks `--changed-only` and `--bindings`, its runnable tiers match no fence tier here, two checks fail on a directory argument, `links_raw.py` fails at its documented arguments, and a bare `--root .` scans agent directories.

## Build stages

Each stage stops at a committed, verifiable state.

| # | Stage | Depends on | Stop point and what is verifiable |
|---|---|---|---|
| S0 | Grim artifacts and baseline v0.3.8 | none | Done in `16cdde4` and `40d0217`. `task lock:check` and `task baseline:check` exit 0. |
| S1 | Lift neutral rules to `shape.rs` in the `../ocx` worktree | S0 | `cargo test -p ocx_sdkgen` green, Rust golden unchanged byte for byte. |
| S2 | Python backend: emit, templates, golden | S1 | Golden identity test green. The golden passes this repository's `ruff`, `ruff format --check` and `pyright` strict on all three platforms, run locally. |
| S3 | Python runner, Bazel target, `sdk-floor-python`, pull request | S2 | `bazel test //crates/ocx_sdkgen:sdk_python` green locally; pull request CI green. |
| S4 | Merge and canary | S3, the grant | Pull request MERGED; `main` commit recorded; canary tag found or fallback recorded. |
| S5 | Repository skeleton here: apply the Existing files table, records, bindings, taskfiles, gate scripts, vendored corpus and fixtures, first generation | S2 (with `SDKGEN_SOURCE`), record final after S4 | `sdkgen:check`, `sdkgen:digest-check`, `sdkgen:corpus-check`, `scripts:records`, `scripts:test` green; `import ocx_sdk` works. |
| S6 | Hand layer: facades, root, session, retry, bootstrap, envmodel | S5 | Unit tier at 100 percent, conformance green, `family:check`, `types`, `lint`, `format:check` green. |
| S7 | Integration tier, refusal, API gate, additive proof, typing negatives | S6 | `test:integration` accepts `ocx` and is refused by `ocx-previous`; `api:check` prints its baseline or SKIPPED; `task verify` green except docs. |
| S8 | Agent configuration: deviation rule, `grimoire.toml`, `AGENTS.md`, hex memory | S7 | `task lock:check` and `grim:check` green; `agent-config/` holds no bundle-covered rule. |
| S9 | Docs: plan, pages, instrument, review, examples and captures, site | S7 | `ci:docs` green; `docs:capture-check` green; `docs-review` clean or listed. |
| S10 | Pin move and closing checks | S4 canary or its fallback, S9 | Residue greps clean; `task verify` green; one deep-tier run recorded. |
| S11 | Closing acts and final report | S10 | Every row of Closing acts is done under its grant or listed with its command. The final report exists as below. |

### Closing acts

Each act needs its own sentence in the owner's goal text. Without it, the final report lists the command instead.

| Act | Command |
|---|---|
| Record the tip of `chore/ocx-0-7-0` (`8103922`) in the final report | none; always done first |
| Close pull request 35 as superseded | `gh pr close 35 --comment "Superseded by the 0.3.0 rebuild."` |
| Delete its remote branch | `git push origin --delete hex/exec-env-model-lockstep` |
| Close issue 27 as superseded | `gh issue close 27 --reason "not planned" --comment "Superseded by the 0.3.0 rebuild."` |
| Remove the worktree | `git worktree remove --force .agents/worktrees/ocx-0-7-0` |
| Delete the local branch | `git branch -D chore/ocx-0-7-0` |

Dependabot pull requests 21 to 26 stay untouched. For each, S11 runs `git merge-tree --write-tree` of its head against the goal branch. A conflict, or a change to a file the rebuild deleted, puts it on the conflict list.

The final report holds: the Closing acts status, the dependabot conflict list, the Existing files table as applied, both paste-ready `ocx-sh/grimoire-lore` issues, the deep-tier run link with any red leg, and the review findings left open.

## Residue rules

A trace of an older version is any of these in the working tree:

- A mention of an `ocx` release below 0.7.0 or of an SDK version below 0.3.0.
- A plan or work-package id of an earlier design (`C-0xx`, `WP<n>`, `S-0xx`, `D<n>` as a decision tag), `v0.1`, or "walking skeleton".
- History words in prose or comments: legacy, formerly, previously, no longer, migration from, deprecated name.
- A fixture captured from an older `ocx`, a rename table, a version branch, or a compatibility shim.

Allowed and listed with a reason: the `ocx-previous` binding, its refusal test, third-party pins, `CHANGELOG.md` and lockfiles. Also allowed: the generated tree, which carries `MINIMUM_OCX = "0.6.4"`, and vendored copies under `tests/conformance/` and `tests/fixtures/` that a PROVENANCE file names.

The two greps that prove absence, run over tracked files only:

```bash
git grep -nE '\bC-0[0-9]{2}\b|\bWP[0-9]+\b|\bS-0[0-9]{2}\b|ocx#[0-9]+|\bv0\.1\b|walking skeleton|legacy|formerly|previously|no longer' \
  -- src tests docs README.md AGENTS.md agentic taskfile.yml taskfiles pyproject.toml .github site/src site/scripts \
  ':!src/ocx_sdk/_generated' ':!tests/conformance' ':!tests/fixtures'
git grep -nE '0\.[56]\.[0-9]' \
  -- src tests docs README.md AGENTS.md agentic taskfile.yml taskfiles pyproject.toml .github site/src site/scripts \
  ':!src/ocx_sdk/_generated' ':!tests/conformance' ':!tests/fixtures'
```

The first prints nothing. The second prints only the refusal test's reads of the older binding and third-party pins. `git grep` keeps the ignored `site/src/content/docs/` out of scope.

### Existing files

Files the requirements do not name, decided one by one in S5 (S9 for docs inputs):

| Path | Decision | Reason |
|---|---|---|
| `rec-home/` | delete | Stray tool state. |
| `docker/`, `tests/acceptance/` | delete | The per-binding integration tier replaces them. |
| `tests/fixtures/cli/`, `results/`, `contract/` | delete | Captures of an older `ocx` and hand result fixtures; the vendored corpus and contract fixtures replace them. |
| `tests/fixtures/tls/` | delete | `trustme` makes a CA per test session. |
| `tests/fixtures/slug_fixtures.json` | replace | By the `to_slug` pair fixture with PROVENANCE. |
| `.gitleaks.toml` | keep, reword | `task secrets` scans git history, which still holds the allowlisted key hint. The comment loses its version number. |
| `codecov.yml` | delete, with its `README.md` mention | No workflow uploads coverage, and its comment names a wrong threshold. |
| `lychee.toml` | keep, fix comment | It names `deploy.yml`; the workflow is `deploy-site.yml`. |
| `conftest.py` | delete | The Sybil harness leaves; `tests/docs/` binds examples. |
| `.agents/handover/ocx-site.md` | delete | The site move it hands over is done. |
| `.agents/research/docs-use-cases.md` | delete in S9 | `docs-plan` reads it, then `.agents/discovery/docs-plan.md` supersedes it. |
| `Development Status` classifier | keep `3 - Alpha` | The SDK is pre-1.0. |
| `typescript-essentials` bundle | keep | `site/` holds TypeScript. |

## Consequences

Positive:

- The wire and process layer comes from the contract, so a contract change is a regeneration diff.
- Every family clause has a named Python check or an explicit unverified line.
- The hand layer shrinks from about 11,600 lines to session, retry, bootstrap and two carve-outs.
- The Python and Rust SDKs share one corpus, one retry schedule and one cache layout.

Negative:

- Every 0.2.0 caller must rewrite its calls; no migration note exists, by mandate.
- A generator defect found after S4 needs a second pull request in `ocx-sh/ocx`.
- While the record is a git commit, CI checks only the tree digest for SDK-GEN-01, and `api:check` stays vacuous until a tag holds the generated tree.
- Async callers pay one thread per call.

Risks and mitigations:

| Risk | Mitigation |
|---|---|
| The golden fails this repository's lint or type gate after the merge. | S2 stop point runs this repository's configuration on the golden; `sdk-floor-python` keeps it green upstream. |
| Bazel tests see no 3.12 interpreter on macOS or Windows. | The probe order of Work in `../ocx`; the native lanes set up 3.14; the floor job proves 3.12 on Linux. |
| The Rust string builder cannot match `ruff` output. | The bounded per-file-ignore fallback of the emission rules. |
| Reference pages exceed the DOM budget. | The packing rule, then the compact-table fallback. |
| A grandchild starts before the Job Object holds the child on Windows. | Assign the job before the first output read; record the window in the deviation rule if the deep tier shows it. |
| The canary release run fails, never starts or exceeds 90 minutes. | Git record fallback; no release dispatch; `sdkgen:repin` for the later move. |
| The tested canary disagrees with the merged goldens. | The binding rule picks the canary that passes the handshake match. |
| `griffe` misses a return-type break. | Named as unverified in the deviation rule; the additive proof covers the contract cases. |
| `types` import time is large. | Measured in S6; a split of `types` is a generator change, not a hand change. |

Reversibility: one-way for module paths and the argument-object shape after the 0.3.0 publish. Two-way for the hand layer internals and every gate.

## Open questions

None. One question was open at the draft and is answered.

- Does the goal text grant the admin-bypass rebase merge of the `ocx-sh/ocx` pull request? Yes. The goal text of
  2026-12-18 says: "You may merge that one ocx pull request into ocx main with my admin bypass after its checks are
  green, and nothing else in ocx."

## Settled questions

| Question from the record | Answer | Evidence |
|---|---|---|
| Async surface? | Blocking only. Async callers use `asyncio.to_thread` and `CancelToken`. | No async in `../ocx-sdk-rust/src/generated/runtime.rs`; no async clause in `.claude/rules/ocx-sdk.md`. |
| Do the `[env]` merge and the registry slug stay? | Both stay, as `envmodel.compose` and `session.registry_slug`, each pinned and listed in the deviation rule. | `EnvVars` rows are uncomposed (`../ocx-sdk-rust/src/generated/types.rs:3313-3330,3535-3550`); `to_slug` at `../ocx/crates/ocx_util/src/string_ext.rs:54`; `EnvPattern.fill` takes the slug verbatim (`../ocx-sdk-rust/src/generated/env.rs:62`). |
| API-diff tool? | `griffe check` in `api:check`; baseline rule in Repository contracts; return and attribute types are unverified. | Prior-art research axis 3, findings 21 to 25. |
| Coverage, `pyright` strict and `ruff` on the generated tree? | Lint, format and strict types apply unchanged; coverage omits the tree, replaced by conformance and upstream tests. | Default kept; `pyproject.toml` has `fail_under = 100` and strict `src` today. |
| Replacements for `cargo-semver-checks`, `cargo-deny`, compile-fail doctests? | `api:check` plus `sdkgen:additive-proof`; the stdlib import scan and empty dependency list in `family:check` plus `uv lock --check`; pinned negative typing cases in `tests/typing/`. | `languages.md` Rust table; `pyproject.toml:22`. |
| How does the backend pull request reach `main`? | Rebase merge with admin bypass after green checks, where granted; otherwise stop at green. | Mandate assumption on the ruleset; default kept. |
| Generator record before the package? | Git commit on `main` after the merge, `SDKGEN_SOURCE` locally, CI SKIPPED line plus tree digest check, then tag plus digest. | `../ocx-sdk-rust/scripts/sdkgen_check.py` record forms; the git form needs an uncached `cargo install`. |
| Interpreter and type checker for generated Python in `ocx-sh/ocx`? | `unittest` runner under any 3.12 or newer in Bazel; a `sdk-floor-python` job runs 3.12 with pinned `ruff` and `pyright`. | Corrected from an `ocx.toml` binding: the Rust floor precedent is a CI job (`../ocx/.github/workflows/basic-repo.yml:109-131`), and `../ocx/ocx.toml:14` pins 3.14 only. |
| Where does generated code live; which paths are public? | `src/ocx_sdk/_generated/`; root plus `types`, `env`, `contract` facades; one path per item, tested over `__all__`. | Rust precedent `../ocx-sdk-rust/src/lib.rs:5-8`. |
| Where are the records; Python matrix? | `[tool.ocx-sdk]` in `pyproject.toml`; 3.12 minimum, 3.12 to 3.14 tested. | `pyproject.toml:8,15-17`. |
| Does `bootstrap` stay; does a project layer survive? | `bootstrap` stays, stdlib only. No project layer: `GlobalOptions(project=...)` covers it. | `../ocx-sdk-rust/src/generated/commands.rs:23-60`. |
| Does the docker acceptance tier survive? | No. The task-started `registry:2` pinned by digest replaces it; no clause needs an authenticated registry. | `../ocx-sdk-rust/taskfiles/test.taskfile.yml:62-102`. |
| How is example output captured and kept fresh? | Bound `tests/docs/<slug>.py` files; output fences committed; `docs:capture-check` reruns and compares. No casts. | A build-time capture would need a registry in every deploy (A8); the recorder sits in `../ocx/test/recordings/`. |
| Where does the `docs-plan` artifact live? | `.agents/discovery/docs-plan.md`. | `site/scripts/gen-content.mjs` publishes `docs/`. |
| Is a capture committed or regenerated? | Committed, with a regenerate-and-compare gate, recorded in the deviation rule. | Departs from the record's default: the binary could be bound in the docs group, but the registry could not run at deploy without risk (A8). |
| What if a grant is missing? | The criterion reads not met; the run goes as far as its grants reach and lists the exact commands left. | Default kept. |
