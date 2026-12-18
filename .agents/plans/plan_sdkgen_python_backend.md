# Plan: Python backend of `ocx-sdkgen` (ADR stages S1 to S4)

## Status

- State:   done
- Tier:    high
- Tier-grammar: 5
- Updated: 2026-12-18
- Approved: owner goal text of 2026-12-18, which invokes `/hex-plan` and approves each gate at the proposed tier and spawn set
- Next:    the owner merges https://github.com/ocx-sh/ocx-sdk-python/pull/42
- Run: contract wave, P1, P3, P2 and I.1 to I.5 done on `hex/sdkgen-python` at `5314910a0`; P4 is the main session's
- Execution: by hand, the hex spine resolves the feature branch in this repository and cannot drive a tree in `ocx-sh/ocx`; worktree `/home/mherwig/dev/ocx-sh/ocx/.agents/worktrees/sdkgen-python` on `hex/sdkgen-python` from `origin/main` `06ee5d391`
- Finalize: 2026-12-18, release gate `task verify` green on the tree the series is recomposed from; the ledger is in the pull request

---

## Overview

**Status:** Approved
**Author:** hex-plan sub-orchestrator of the unattended rebuild run
**Date:** 2026-12-18
**Issue/Ticket:** N/A
**Related ADR:** [adr_python_sdk_rebuild.md](../adrs/adr_python_sdk_rebuild.md)
**Related mandate:** [sdk-family-rebuild.md](../discussions/sdk-family-rebuild.md)
**Sibling plan:** `.agents/plans/plan_python_sdk_rebuild.md` (this repository, stages S5 to S11; not touched here)

### Classification

- Scope: medium (one to two weeks of agent work, one crate in a sibling repository)
- Reversibility: one-way (medium). The `ocx-sdkgen --lang python` output layout is an interface of `ocx-sh/ocx` once merged.
- Tier: high, set by the owner's brief
- Overlays: architect=inline (the ADR covers every design decision), research=skip (covered by `research_sdkgen_backend_map.md`), adversary=off (user flag)
- Required artifacts: this plan only. The ADR and research exist.

### Execution location

The code of this plan lives in `ocx-sh/ocx`, not in this repository.
Every path in the Parallelization table and the steps is relative to an `ocx-sh/ocx` worktree.

| Item | Value | Convention it follows |
|---|---|---|
| Repository | `/home/mherwig/dev/ocx-sh/ocx`, trunk `main`, base `origin/main` at `06ee5d391` or newer | ADR "Work in `../ocx`" (line 768) |
| Feature branch | `hex/sdkgen-python` | `hex/<slug>` for hex runs (`../ocx/.agents/memory/hex.md`, `git worktree list`) |
| Feature worktree | `/home/mherwig/dev/ocx-sh/ocx/.agents/worktrees/sdkgen-python` | `.agents/worktrees/<slug>`, gitignored (`../ocx/.claude/rules/workflow-workers.md:155`) |
| Pipeline branches | `hex/sdkgen-python--shape`, `hex/sdkgen-python--harness`, `hex/sdkgen-python--backend` | hex chain naming `hex/<plan-slug>--<pipeline-slug>` |
| Pipeline worktrees | `/home/mherwig/dev/ocx-sh/ocx/.agents/worktrees/sdkgen-python--<pipeline-slug>` | one worktree per work package (`workflow-workers.md:156-157`) |
| Commit path | the main session commits; workers edit files only | mandate assumption on writes in `../ocx` (discussion line 162-167) |

Rules of `ocx-sh/ocx` every worker and the main session follow:

- Conventional Commits, lowercase imperative subject of at most 72 characters, no `Co-Authored-By` (`../ocx/.claude/rules/workflow-git.md:23,42-47`).
- Commits are signed. `--no-verify` is allowed only because `hex/*` branches are hex-owned (`../ocx/AGENTS.md` principle 2).
- `CHANGELOG.md` is never edited; the commit subject becomes the release note (`../ocx/AGENTS.md`).
- The pull request branch is squashed to one commit before it opens, since the ruleset is rebase-only (`../ocx/.agents/memory/hex.md:80-83`).
- `bazel` always runs as `ocx exec bazel -- bazel ...`. `cargo`, `task` and `uvx` run bare in an activated shell, else with `ocx exec --`.
- No full `task verify` locally; CI runs it sharded (`../ocx/AGENTS.md` "Build & Development").
- Lints use `#[expect(lint, reason = "...")]`, never `#[allow]`; no crate-local `clippy.toml` (`../ocx/.claude/rules/rust-quality.md:64`).
- Before the first edit, each worker reads `../ocx/AGENTS.md`, `../ocx/CLAUDE.md` and `../ocx/.agents/memory/hex.md`, because ambient context covers this repository only.

## Objective

Add `--lang python` to `ocx-sdkgen` as the ADR decides (Decision 1, line 206; option A1a, lines 57-73).
Land it in `ocx-sh/ocx` through one branch and one pull request, merged under the owner's grant.
The result is a committed Python golden that passes this repository's `ruff` and strict `pyright`, and conformance tests that run in `ocx` CI.

## Scope

### In Scope

- S1: lift the language-neutral rules out of `rust.rs` into `shape.rs`, with the Rust golden byte-identical.
- S2: `python.rs`, the three templates `wire.py`, `spawn.py`, `runtime.py`, and the nine-file Python golden.
- S3: the Python test runner over the shared corpus and spawn cases, and the Rust test that drives it.
  S3 also adds the Bazel target, the CI job, crate docs and rule text, and the pull request.
- S4: squash, merge and canary wait, done by the main session.

### Out of Scope

- Everything in this repository (stages S0 and S5 to S11); the sibling plan owns it.
- Dispatching a release workflow; the mandate forbids it (discussion line 94).
- The `ocx-sh/grimoire-lore` issues; the sibling plan's final report carries them (ADR line 807).
- An asyncio surface, provision, retry or session code; they are hand-written in this repository (research map section 6).

## Research

**Research artifact:** `.agents/research/research_sdkgen_backend_map.md` (examined commit `06ee5d391`).
Research was skipped in this run. The Discover phase re-verified every anchor at `06ee5d391`; corrections are folded into the steps.

Corrections found in Discover:

- `the_committed_golden_is_what_the_generator_emits` ends at `rust.rs:1808`, not 1812.
- The conformance tests read the corpus from `CARGO_MANIFEST_DIR/../ocx_schema/contract/conformance`; no environment variable exists.
- The corpus holds 35 report cases and 14 spawn cases.
- `.bazelrc` sets no `env_inherit`, `action_env` or `test_env`. CI passes `--test_env=PATH` on the unit lane (`basic-repo.yml:226-229`).
- The macOS and Windows unit lanes run a cross-built bundle through `scripts/test_bundle.py`, which inherits `os.environ` (lines 251-265). Their Python is 3.14.
- `.licenserc.toml` checks `crates/**/*.rs` only. Python files carry the same two SPDX lines by convention.
- This repository's `pyproject.toml` sets `ruff` 0.16.6 and `pyright` 1.1.411 in `uv.lock`, `select = [E, W, F, I, B, UP, ANN, RUF, D]`, Google docstrings, line length 120, target `py312`, and `strict = ["src"]`.

## Technical Approach

### Architecture Changes

```mermaid
flowchart LR
  accTitle: Generator after this plan
  accDescr: Both backends read one Ir and one shape module; the Python backend emits six model files and three verbatim templates; a Rust test drives a stdlib Python runner over the corpus.
  Docs["reports, errors, cli.json"] --> Ir["ir::load"]
  Ir --> Shape["shape.rs neutral rules"]
  Shape --> Rust["rust.rs"]
  Shape --> Py["python.rs"]
  Tpl["templates/python wire, spawn, runtime"] --> Py
  Py --> Golden["tests/golden/python, nine files"]
  Golden --> Runner["tests/python/run.py, unittest"]
  Corpus["contract/conformance"] --> Runner
  Drv["tests/sdk_python.rs"] --> Runner
  Floor["CI job sdk-floor-python"] --> Golden
```

### Key Decisions

| Decision | Rationale |
|---|---|
| One pipeline per ADR stage, S1 to S4 | The owner's brief asks for it; each stage has an ADR stop point (lines 816-819). |
| The S3 test harness is written in wave 1, before the S2 backend | The tests derive from the ADR's public names, not from code. S2 steps then use them as their failing tests. |
| A small contract wave owns `lib.rs` | P1 and P2 both need `lib.rs`. The wave commits its final shape once, with a stub `python.rs` and the `GeneratedFile` move to `shape.rs`. No generated code is stubbed. |
| The ADR name tables are the contract of the generated package | The brief forbids a hand-written stand-in for generated code. P3 commits the contract tests for it before P2 starts. |
| The Python golden is a hub file, regenerated once at integration | Pipelines never commit goldens (hex decomposition rule). P2 checks its output in a scratch directory. |
| The `ruff` fallback config is written at integration, not by P2 | It edits P3's `tests/python/pyproject.toml`. P2 proves it with command-line overrides first. |
| `run.py` takes `--sdk <dir>` | P2 runs the harness against a scratch generation before any golden is committed. |
| Load-time import order `wire`, `runtime`, `types`, `contract`/`env`/`exit`, `spawn`, `commands` | No load-time cycle. `runtime.py` reaches later modules inside functions or under `TYPE_CHECKING`; `wire.py` raises private errors that later modules convert. |
| Every step leaves an importable package | `__init__.py` lists only names that exist, so the harness runs after each step. |
| `pyright` strict checks scratch output through a generated `pyrightconfig.json` | A plain `-p` on the test config would check scratch files in standard mode. |
| P3 test modules split by the Rust modules of `sdk_rust.rs` | Each fits one worker; the 1100 Rust lines are too many for one step. |
| Pipeline review after each pipeline, bounded to 2 rounds | The owner's mandate (discussion lines 116-121); every pipeline carries the `review` mark for that reason. |

## Component Contracts

ADR lines are cited as `ADR:<line>`. A worker reads only the cited lines.

- **C-001** `crates/ocx_sdkgen/src/shape.rs`: holds `Mode`, `classify`, `is_passthrough`, `SUCCESS_STATUSES`, `OWNED_GLOBALS`, `MINIMUM_OCX`, `ERROR_ROOT` and `args_name` (ADR:774). `rust.rs` uses them and keeps no copy. `cargo run -p ocx_sdkgen -- --lang rust` output is byte-identical to `tests/golden/rust/` (ADR:816). `classify` maps outputs to Report, Outcome (Report plus ReportThenFail with one root), Empty, or Raw for everything else.
- **C-002** CLI `ocx-sdkgen --lang python --out <dir> [--contract <dir>]` writes exactly `__init__.py`, `commands.py`, `contract.py`, `env.py`, `exit.py`, `runtime.py`, `spawn.py`, `types.py`, `wire.py` (ADR:249-265). It writes no other file and deletes none. Two runs are byte-identical. An out path that cannot be a directory fails with an error naming the path.
- **C-003** Emission rules (ADR:267-275). Imports are relative only. Code uses Python 3.12 syntax and the standard library only. Each file starts with the two SPDX lines and `Generated by ocx-sdkgen. Do not edit.`. Types are `PascalCase`; fields and methods are `snake_case`. A keyword, `type` or a used builtin gets a trailing `_`. A client method that collides with a `_Client` name gets `_command`. Output is clean under `ruff check`, stable under `ruff format`, and clean under `pyright` strict on Linux, Windows and Darwin.
- **C-004** `types.py` (ADR:282, 290-312, 275, 370): every report type, `ExitCode`, `ErrorCategory`, `ErrorDetail`, `ErrorDocument`, `ErrorBody`, `ContractVersions` as frozen, slotted, keyword-only dataclasses. An absent optional is `None` and never written. Unknown properties are ignored. A `bool` never decodes as an integer. Integers stay exact to 2^53-1. An open enum is `Enum | Unknown[T]`. A union reads `type` first; an unknown tag is `UnknownVariant`; a known tag with a malformed payload is a `DecodeError` naming the tag. `to_json()` uses wire names. `unknowns()` returns sorted RFC 6901 pointers.
- **C-005** `contract.py` (ADR:259, 284, 329-342): `MINIMUM_OCX == "0.6.4"`, `ERRORS`, `COMMANDS`, `REPORTS`, `PASSTHROUGH`, `MUTATING`, `command_version` and `report_version` (0 for an unknown name), `Decoded`, `decode_root`. `decode_root` returns `None` for an unpublished root and raises `ContractMismatchError` on another `schema_version`, else `DecodeError` on a bad document.
- **C-006** `env.py` (ADR:260, 283): `EnvName`, `EnvPattern` with `fill(segment)`, `EnvVar`, `PUBLIC` (57 entries), one constant per public variable, `is_secret`.
- **C-007** `exit.py` and the error tree (ADR:261, 462-487): one `CommandError` subclass per non-zero `ExitCode`, named `<Name>` when the name ends in `Error`, else `<Name>Error`. `error_class(code)` picks it; an unknown code gives the base `CommandError` with `exit_code` of `Unknown[int]`. `detail` is `ErrorDetail | Unknown[str] | None`. `str(error)` shows command, exit code, slug and stderr cut at 2000 bytes. Also `category`, `detail_exit_code`, `is_success`.
- **C-008** `commands.py` (ADR:258, 313-327, 351-377; research map section 2.2): `GlobalOptions` has one defaulted field per owned global flag. Each command gets one `<Path>Args`. Required arguments are constructor parameters; optional ones are keyword-only with defaults. `class Ocx(_Client)` has one method per command. Return type by `classify`: payload, `Outcome[T]`, `None`, or `Raw`. Argument binding follows `rust.rs:1618-1688`. A value flag is one `--long=value` token per value, and `--long=` for an empty value. Choices are checked before spawn. A leading `-` is refused unless allowed. Operands follow `--`, and secrets go to stdin. A refusal raises `InvalidArgumentError(arg, reason)` before any spawn.
- **C-009** `wire.py` (ADR:265, 301-302): `Argv`, `Secret` (`repr` is `<redacted>`), `Unknown`, `UnknownVariant`, `JsonValue`, decode helpers and pointer escaping (`~0`, `~1`). It imports nothing from `runtime.py`.
- **C-010** `spawn.py` (ADR:263, 344-349, 489-495, 764): `child_environment(parent, caller, binary)` returns the parent snapshot, then caller pairs (`None` removes), then `OCX_BINARY_PIN` last, replacing any letter case. Names compare case-insensitively on Windows only. The child gets exactly that list through `Popen(env=...)`, never a shell. A stdin secret is written by a writer thread. Two reader threads cap output by `Limits`. Deadline, cancel and grace cover writer and readers. The process tree ends by process group on POSIX and a kill-on-close Job Object on Windows.
- **C-011** `runtime.py` (ADR:262, 351-377, 466-487): `_Client`, the `OcxError` tree, `Outcome`, `Success`, `Failed`, `Raw`, `Limits`, `CancelToken`, `Handshake`. `Ocx.discover` tries `OCX_BINARY_PIN`, then `PATH`, else `BinaryNotFoundError` naming both. `with_*` returns a new client sharing one lock-guarded handshake cell. The handshake runs `ocx --format=json version` once. A version document without `contract` raises `UnsupportedBinaryError(found, minimum)`. A command, report or error-document version mismatch raises `ContractMismatchError(subject, expected, found)` before the command spawns. A failure with an error document raises the `exit.error_class` subclass; otherwise `ExitedError`, with `status=None` for a signal death.
- **C-012** `crates/ocx_sdkgen/tests/python/run.py` (ADR:780, 788, 699-701, 709): standard library only, `unittest`. Options `--sdk <dir>` (default `../golden/python`), `--corpus <dir>` (default the in-repo corpus), `--ocx <path>`, `--module <name>` (repeatable), `--exclude <group>` (repeatable). It loads the SDK as the package `ocx_sdk_golden`. It fails, never skips, on an interpreter older than 3.12, a missing SDK directory, or an unmet case floor (35 decode, 8 spawn). It checks all three before it imports the SDK.
- **C-013** `crates/ocx_sdkgen/tests/sdk_python.rs` and the Bazel target `//crates/ocx_sdkgen:sdk_python` (ADR:781-784, 788-791): the interpreter probe order is `SDKGEN_TEST_PYTHON`, then `python3`, `python`, `py -3` on the inherited `PATH`. The first one at 3.12 or newer wins. No fit is a failure naming the probe. One `#[test]` per Python test module: `test_conformance`, `test_spawn_conformance`, `test_sdk_argv`, `test_sdk_spawn`, `test_sdk_outcomes`, `test_sdk_real`. Bazel data: the Python golden, the runner, `//crates/ocx_schema:contract`, `//crates/ocx_cli:ocx`; `env_inherit = ["SDKGEN_TEST_PYTHON", "PATH"]`. A `TEST_TARGET_MAP.toml` row and a `RAW_ENV_RESIDUE` row land with it.
- **C-014** CI job `sdk-floor-python` in `.github/workflows/basic-repo.yml` (ADR:786, 792). It runs Python 3.12 with `ruff` 0.16.6 and `pyright` 1.1.411 pinned. It runs `ruff check`, `ruff format --check` and `pyright` on three platforms over the golden. Then it runs `run.py` without the real-binary group.
- **C-015** Docs (ADR:785): `crates/ocx_sdkgen/README.md` describes the generator and both languages with both regenerate commands. The `ocx_sdkgen` row of `../ocx/.claude/rules/arch-principles.md:41` names the generator for Rust and Python.

## User-Experience Scenarios

| ID | Action | Expected outcome | Error cases |
|---|---|---|---|
| S-001 | A maintainer runs `cargo run -p ocx_sdkgen -- --lang python --out <dir>` | Nine files appear, byte-identical to `tests/golden/python/` | An out path that is a file fails with an error naming it |
| S-002 | A maintainer changes a contract document and runs `cargo test -p ocx_sdkgen` | The Python golden identity test fails and names the regenerate command with `--lang python` | A golden file the generator no longer emits is listed as extra |
| S-003 | This repository regenerates with `SDKGEN_SOURCE=<worktree>` and runs its own `ruff` and `pyright` | Same bytes; both gates are clean | A lint failure is fixed upstream, or the bounded fallback config fires |
| S-004 | A pull request to `ocx-sh/ocx` runs CI | `sdk_python`, `sdk-floor-python`, `conformance`, `spawn_conformance` and both golden identity tests pass | No interpreter at 3.12 or newer fails the test; it never skips |
| S-005 | The Windows unit lane runs `sdk_python` | Decode, spawn-table and golden checks pass; fake-child cases report a skip with the reason | A missing reason string fails review |
| S-006 | The main session merges the pull request | The merged `main` commit is recorded; the canary tag is found within 90 minutes, or the fallback is recorded | A refused merge stops at a green pull request with the command listed |

## Interface changes

Two surfaces of `ocx-sh/ocx` are added. Neither changes an existing one.

::::interface-change[ocx-sdkgen --lang python]{#ic-sdkgen-lang-python surface=ocx-sdkgen-cli kind=added compat=compatible}
| Flag | Values | Default |
|---|---|---|
| `--lang` | `rust`, `python` | none, required |

:::example[Generate the Python SDK]{#ex-sdkgen-python mode=pseudo shape=cli}
```console
$ ocx-sdkgen --lang python --out <dir>
<nine files in <dir>, nothing else written or deleted>
```
:::
::::

:::evidence[Generator writes the nine files]{#ev-sdkgen-python level=unit source=planned result=not-run covers=ic-sdkgen-lang-python step=P2.1}
Test: emits_exactly_the_nine_files_sorted
Step P2.1 writes it.
:::

::::interface-change[Generated Python package layout]{#ic-python-golden-layout surface=ocx-sdkgen-output kind=added compat=compatible}
The nine modules and their public names follow ADR lines 277-285.

:::example[Import the generated package]{#ex-golden-import mode=pseudo shape=code}
```pseudo
from <generated package> import Ocx, GlobalOptions, Outcome, Raw, Limits, CancelToken
from <generated package>.contract import MINIMUM_OCX, decode_root
```
:::
::::

:::evidence[Corpus decodes through the generated package]{#ev-golden-conformance level=contract source=planned result=not-run covers=ic-python-golden-layout step=P3.2}
Test: test_conformance
Step P3.2 writes it; P2.7 makes it pass.
:::

:::not-verified{#nv-1}
- No Python emit has run; every shape above is the ADR's sketch (ADR line 558).
- Whether Bazel `env_inherit` of `PATH` reaches a 3.12 interpreter on the macOS and Windows bundles is unmeasured (ADR line 559).
- The Windows Job Object assignment window under `subprocess.Popen` is unmeasured (ADR line 560).
- Whether GitHub accepts `gh pr merge --rebase --admin` under the signed-commit ruleset is untested.
:::

## Parallelization

| Pipeline | Scope | Expected Files | Wave | Depends on | Marks | Status |
|----------|-------|----------------|------|------------|-------|--------|
| P1 | S1 shape lift. Covers C-001 | `crates/ocx_sdkgen/src/shape.rs`, `crates/ocx_sdkgen/src/rust.rs` | 1 | none | review | merged |
| P3 | S3 harness and wiring. Covers C-012, C-013, C-014, C-015, S-004, S-005 | `crates/ocx_sdkgen/tests/python/**`, `crates/ocx_sdkgen/tests/sdk_python.rs`, `crates/ocx_sdkgen/BUILD.bazel`, `crates/TEST_TARGET_MAP.toml`, `crates/ocx_test_support/tests/workspace_structure.rs`, `.github/workflows/basic-repo.yml`, `crates/ocx_sdkgen/README.md`, `.claude/rules/arch-principles.md` (render of `agentic/rules/arch-principles.md`; also `.opencode/rules/arch-principles.md`, `grimoire.lock`, `tests/python/helpers.py`) | 1 | none | review | merged |
| P2 | S2 Python backend. Covers C-002, C-003, C-004, C-005, C-006, C-007, C-008, C-009, C-010, C-011, S-001, S-002, S-003 | `crates/ocx_sdkgen/src/python.rs`, `crates/ocx_sdkgen/templates/python/wire.py`, `crates/ocx_sdkgen/templates/python/spawn.py`, `crates/ocx_sdkgen/templates/python/runtime.py` | 2 | P1, P3 | hard, review | merged |
| P4 | S4 land, main session only. Covers S-006 | none (git and `gh` acts only) | 3 | P2 | | merged |

```mermaid
graph TD
    accTitle: Pipeline waves of the sdkgen Python backend
    accDescr: The contract wave fixes lib.rs first; P1 shape lift and P3 harness then run in parallel in wave 1; P2 backend waits for both; P4 landing waits for P2 and is a main-session act.
    WV[wave: lib.rs and stubs]
    subgraph W1["Wave 1, parallel"]
        P1[P1 S1 shape lift]
        P3[P3 S3 harness and wiring]
    end
    subgraph W2["Wave 2"]
        P2[P2 S2 Python backend]
    end
    subgraph W3["Wave 3, main session"]
        P4[P4 S4 land and canary]
    end
    WV --> P1
    WV --> P3
    P1 --> P2
    P3 --> P2
    P2 --> P4
```

**Critical path:** wave → P3 → P2 → integration → P4. P2 is the longest chain (13 steps).

**Shippable after wave:** 1. The `shape.rs` lift and the test harness stand alone as a green refactor plus red-by-design tests; nothing ships to users until P4.

**Parallelization justification:** P2 cannot split further. Its templates and emitters import each other's names, and nothing runs until all nine modules import, so file-disjoint halves could not be tested apart.

**Hub file:** `crates/ocx_sdkgen/tests/golden/python/**` belongs to no pipeline. Step I.1 generates and commits it once.

**Concurrency limit:** at most two pipelines at once. Each pipeline worktree builds its own `cargo` target; `../ocx/.cargo/config.toml` sets `jobs = 4`. Bazel runs only in the feature worktree, at integration.

## Implementation Steps

> **Contract-first TDD:** each step writes or names its failing test first, then the code that makes it pass.
> Step feedback is the narrowest command the step lists. The full local gate runs once, at integration.

Common to every step. Each worker pastes these lines into its shell first:

```bash
WT=<the step's pipeline worktree>; FWT=/home/mherwig/dev/ocx-sh/ocx/.agents/worktrees/sdkgen-python
SCRATCH="$WT/target/sdkgen-python-scratch"
RUFF="uvx ruff@0.16.6"; PYRIGHT="uvx pyright@1.1.411"
PYCFG="$WT/crates/ocx_sdkgen/tests/python/pyproject.toml"
regen() { rm -rf "$SCRATCH" && cargo run -p ocx_sdkgen --locked -- --lang python --out "$SCRATCH"; }
strict_scratch() { printf '%s' '{"include":["sdkgen-python-scratch"],"strict":["sdkgen-python-scratch"],"pythonVersion":"3.12"}' > "$WT/target/pyrightconfig.json" && $PYRIGHT -p "$WT/target/pyrightconfig.json" --pythonplatform "${1:-Linux}"; }
UNIT="cargo test -p ocx_sdkgen --locked --lib -- --skip committed_golden --skip python_sdk_written_to_disk"
```

- `strict_scratch` runs `pyright` strict over the scratch package. A plain `-p` on `PYCFG` would check scratch files in standard mode.
- `UNIT` runs the crate's unit tests without the two golden identity tests and without `sdk_python.rs`, which stay red until I.1.
- A worker edits only its step's files and may `chmod +x` a script it adds. It never commits, and returns each command it ran with its exit code.

### Contract wave

One chain, `wave`, run by one worker in `FWT` on `hex/sdkgen-python` before any pipeline starts. It fixes the files P1 and P2 would both touch.
It stubs no generated code; the ADR's name tables (ADR lines 247-377) stay the contract of the generated package, and P3 writes its tests.

- [x] **Step W.1:** (committed `eb0be46eb` on `hex/sdkgen-python`) Final `lib.rs`, the `GeneratedFile` move and a stub `python.rs`.
  - ADR: lines 777 (`lib.rs` row), 249-253; research map section 6 seams table.
  - Files: `crates/ocx_sdkgen/src/lib.rs`, `crates/ocx_sdkgen/src/shape.rs` (new), `crates/ocx_sdkgen/src/python.rs` (new), `crates/ocx_sdkgen/src/rust.rs` (import line only).
  - `lib.rs`: add `pub mod shape;` and `pub mod python;` beside line 80, `Python` in `enum Lang` (156-158), and `Lang::Python => python::generate(&ir)` in the match (179-181).
  - `lib.rs` tests: split `the_sdk_written_to_disk_is_the_committed_golden` (213-229) into `the_rust_sdk_written_to_disk_is_the_committed_golden` and `the_python_sdk_written_to_disk_is_the_committed_golden`. Run the out-path test (231) for both languages.
  - `shape.rs`: module doc plus `GeneratedFile`, moved from `rust.rs` (about line 184). `rust.rs` imports it from `crate::shape`.
  - `python.rs`: module doc and `pub fn generate(_ir: &Ir) -> Vec<GeneratedFile>` returning an empty list, so `--lang python` writes nothing yet.
  - Failing test first: `the_python_sdk_written_to_disk_is_the_committed_golden`; it stays red until I.1, by design.
  - Covers: C-002, S-001, S-002 (as contract tests).
  - Verify: `cargo test -p ocx_sdkgen --locked --lib -- --skip python_sdk_written_to_disk`; expected exit 0.
  - Verify: `cargo run -p ocx_sdkgen --locked -- --lang rust --out "$FWT/target/rust-scratch" && diff -r "$FWT/target/rust-scratch" crates/ocx_sdkgen/tests/golden/rust`; expected no output.
  - Commit: `feat(sdkgen): accept --lang python ahead of its backend`.

### Pipeline P1: S1 shape lift (worktree `sdkgen-python--shape`)

- [x] **Step P1.1:** (`92bb970bb`) Move the neutral rules into `shape.rs` and make `rust.rs` use them.
  - ADR: line 774 (`shape.rs` row), line 775, line 816 (stop point); research map section 6 "Shared helpers".
  - Files: `crates/ocx_sdkgen/src/shape.rs` (created by W.1), `crates/ocx_sdkgen/src/rust.rs`.
  - Move from `rust.rs`: `MINIMUM_OCX` (28), `OWNED_GLOBALS` (31), `SUCCESS_STATUSES` (34-41), `ERROR_ROOT` (1192), `Mode` (1220-1231), `is_passthrough` (1233), `classify` (1237-1258), `args_name` (1430-1439). Leave `function_name`, `OCX_METHODS`, `CRATE_ROOT` and every naming table in `rust.rs`; they are Rust-specific.
  - Failing tests first, in `shape.rs`: `classify_gives_report_outcome_empty_or_raw`, `outcome_needs_report_and_report_then_fail_on_one_root`, `passthrough_commands_classify_as_raw`, `args_name_is_the_pascal_path_plus_args`, `success_statuses_name_six_status_types`. They fail to compile before the move.
  - Covers: C-001.
  - Verify: `cargo test -p ocx_sdkgen --locked`; expected exit 0 with every existing test still passing.
  - Verify: `cargo run -p ocx_sdkgen --locked -- --lang rust --out "$WT/target/rust-scratch" && diff -r "$WT/target/rust-scratch" crates/ocx_sdkgen/tests/golden/rust`; expected no output and exit 0.
  - Verify: `cargo fmt --all -- --check`; expected exit 0.
  - Commit: `refactor(sdkgen): lift the language-neutral command rules into shape`.
- [x] **Review P1:** (orchestrator read of the 140-line diff; no blocking finding; one Suggest: `args_name_is_the_pascal_path_plus_args` restates the implementation) one `reviewer` (focus `quality`) over the P1 diff; at most 2 fix rounds, then merge and carry open findings.

### Pipeline P3: S3 harness and wiring (worktree `sdkgen-python--harness`)

The tests here are written from the ADR, not from code. They stay red until P2 and I.1 land, except the self-tests each step names.
Test modules split by the Rust modules of `tests/sdk_rust.rs`: `argv_and_refusals` 59-181, `discovery` 182-265, `child_environment` 266-309, `secret_names` 310-386, `fake_child` 387-1074 (POSIX only), `decoding` 1075-1096, `real_binary` 1097-1169.

- [x] **Step P3.1:** Runner, config and spawn-case conformance.
  - ADR: lines 780, 788, 700, 709; research map section 7.2; `tests/spawn_conformance.rs` lines 31-35 and 66-86 as the algorithm.
  - Files: `crates/ocx_sdkgen/tests/python/run.py`, `pyproject.toml`, `test_spawn_conformance.py`, `test_run.py`, all under `crates/ocx_sdkgen/tests/python/`.
  - `run.py` implements C-012. It inserts its own directory into `sys.path`, so `python3 -I` works. It checks the interpreter, the SDK directory and the case floors before it imports the SDK.
  - `pyproject.toml` copies this repository's `[tool.ruff]`, `[tool.ruff.lint]` and `[tool.ruff.lint.pydocstyle]` tables verbatim. Its `[tool.pyright]` has `include` and `strict` both `["../golden/python"]` and `pythonVersion = "3.12"`. Test files are linted by `ruff` only.
  - `test_spawn_conformance.py` reads `child_environment` with `getattr` on the SDK's `spawn` module, so a missing name fails by name.
  - Failing test first: `test_run.py` runs `run.py` as a subprocess with `sys.executable`. With a stub SDK directory and an empty corpus it expects a non-zero exit naming the floor. With a missing SDK directory it expects a non-zero exit naming the directory.
  - Covers: C-012, S-004.
  - Verify: `python3 -I crates/ocx_sdkgen/tests/python/test_run.py`; expected exit 0.
  - Verify: `python3 -I crates/ocx_sdkgen/tests/python/run.py --module test_spawn_conformance`; expected exit 1 naming the missing `tests/golden/python` (red until I.1).
  - Verify: `$RUFF check --config "$PYCFG" crates/ocx_sdkgen/tests/python`; expected exit 0.
- [x] **Step P3.2:** Decode conformance and the error cases.
  - ADR: lines 699, 701, 709, 370; research map section 7.1 (five-step check); `tests/conformance.rs` lines 59-131.
  - Files: `crates/ocx_sdkgen/tests/python/test_conformance.py`, `crates/ocx_sdkgen/tests/python/test_run.py`.
  - One subtest per case directory with `expect.json`: `decode_root`, `unknowns()`, `fields` and `absent` over `to_json()`, then `Raw(...).outcome(...)` with the case's exit code. `refused` cases expect `ContractMismatchError` from both paths. Error cases select the class by exit code and keep an unknown slug as `Unknown[str]`.
  - Failing test first: `test_run.py` gains a case with a stub SDK and 34 stub case directories. It expects the 35-case floor message.
  - Covers: C-004, C-005, C-007 (as tests), S-004.
  - Verify: `python3 -I crates/ocx_sdkgen/tests/python/test_run.py`; expected exit 0. The decode evidence arrives at P2.7.
- [x] **Step P3.3:** Fake child and its smoke test.
  - ADR: lines 780, 791; `tests/fixtures/fake_ocx.sh` (95 lines) as the mode list.
  - Files: `crates/ocx_sdkgen/tests/python/fake_ocx.py`, `crates/ocx_sdkgen/tests/python/test_fake_ocx.py`.
  - `fake_ocx.py` starts with `#!/usr/bin/env python3` and is executable. It implements the handshake and the modes `stdin`, `env`, `flood`, `graceful`, `daemon`, `pgrp`, `selfkill`, `sleep`, `tree`, `stubborn`. `FAKE_MODE` or the first argument selects the mode, as in the shell script.
  - Failing test first: `test_fake_ocx.py` runs each mode directly with `subprocess` on POSIX and checks its observable effect.
  - Covers: C-010 (as a fixture), S-005.
  - Verify: `python3 -I crates/ocx_sdkgen/tests/python/test_fake_ocx.py`; expected exit 0 on Linux.
- [x] **Step P3.4:** Argv, refusal, discovery, environment and secret-name tests.
  - ADR: lines 313-327, 351-377, 484-487, 491-492; `tests/sdk_rust.rs` modules `argv_and_refusals`, `discovery`, `child_environment`, `secret_names` (lines 59-386).
  - Files: `crates/ocx_sdkgen/tests/python/test_sdk_argv.py`.
  - Port each Rust test to one Python test of the same name and meaning, against the public names of ADR lines 277-377.
  - Covers: C-006, C-008, C-009, C-011 (as tests).
  - Verify: `$RUFF check --config "$PYCFG" crates/ocx_sdkgen/tests/python`; expected exit 0. Red or green evidence arrives at P2.10 and P2.12.
- [x] **Step P3.5:** Spawn, cancel and deadline tests on the fake child.
  - ADR: lines 489-495, 764, 791; `tests/sdk_rust.rs` module `fake_child`, lines 387-868 (version refusal, child environment, stdin, limits, cancel, grandchild, timeout, process tree).
  - Files: `crates/ocx_sdkgen/tests/python/test_sdk_spawn.py`.
  - The module is skipped on Windows with `@unittest.skipIf(sys.platform == "win32", "the fake child is a POSIX script; Windows has no fake-child harness yet")` (reworded at I.4: the first text pointed at a record outside `ocx-sh/ocx`).
  - Covers: C-010, C-011 (as tests), S-005.
  - Verify: `$RUFF check --config "$PYCFG" crates/ocx_sdkgen/tests/python`; expected exit 0. Evidence arrives at P2.12.
- [x] **Step P3.6:** Outcome, decoding and real-binary tests.
  - ADR: lines 303-312, 466-487; `tests/sdk_rust.rs` `fake_child` lines 869-1074 (outcomes), `decoding` 1075-1096, `real_binary` 1097-1169.
  - Files: `crates/ocx_sdkgen/tests/python/test_sdk_outcomes.py`, `crates/ocx_sdkgen/tests/python/test_sdk_real.py`.
  - The fake-child outcome tests carry the same Windows skip. `test_sdk_real.py` needs `--ocx`; without it the tests fail, unless `run.py --exclude real_binary` drops the module.
  - Covers: C-007, C-011 (as tests), S-004.
  - Verify: `$RUFF check --config "$PYCFG" crates/ocx_sdkgen/tests/python`; expected exit 0.
- [x] **Step P3.7:** The Rust driver test.
  - ADR: lines 781, 788-791.
  - Files: `crates/ocx_sdkgen/tests/sdk_python.rs`, `crates/ocx_test_support/tests/workspace_structure.rs`.
  - One `#[test]` per Python module: `test_conformance`, `test_spawn_conformance`, `test_sdk_argv`, `test_sdk_spawn`, `test_sdk_outcomes`, `test_sdk_real`. Add `the_probe_names_every_candidate_when_none_fits`.
  - Paths come from `env!("CARGO_MANIFEST_DIR")`, and the binary from `option_env!("SDK_TEST_OCX_BINARY")`, as `sdk_rust.rs:40` does. Only `SDKGEN_TEST_PYTHON` is read at run time; `Command` resolves `PATH` itself.
  - Item-level `#[expect(clippy::disallowed_types, reason = "...")]` on `std::process::Command`, and `#[expect(clippy::disallowed_methods, reason = "...")]` on the `var_os` read.
  - `RAW_ENV_RESIDUE` (line 1139) counts raw `std::env` calls, not macros. If the file has any, add `("crates/ocx_sdkgen/tests/sdk_python.rs", <count>),` in sorted order; else add nothing.
  - Failing test first: the module tests fail naming the missing golden.
  - Covers: C-013.
  - Verify: `cargo test -p ocx_sdkgen --test sdk_python --locked -- the_probe`; expected exit 0.
  - Verify: `cargo test -p ocx_test_support --test workspace_structure --locked -- raw_env`; expected exit 0.
- [x] **Step P3.8:** Bazel target and test map row.
  - ADR: lines 783-784; `crates/ocx_sdkgen/BUILD.bazel` targets `sdk_rust` (147-169) and `golden_rust` (109-112) as patterns.
  - Files: `crates/ocx_sdkgen/BUILD.bazel`, `crates/TEST_TARGET_MAP.toml`.
  - Add `filegroup golden_python` with `glob(["tests/golden/python/**"], allow_empty = True)`. Add `rust_test sdk_python` with `crate_root = "tests/sdk_python.rs"` and data of the golden, `glob(["tests/python/**"])`, `//crates/ocx_schema:contract` and `//crates/ocx_cli:ocx`.
  - Its `rustc_env` sets `CARGO_MANIFEST_DIR` to `crates/ocx_sdkgen` and `SDK_TEST_OCX_BINARY` to `$(rootpath //crates/ocx_cli:ocx)`, as `sdk_rust` does at lines 159-162. Add `env_inherit = ["SDKGEN_TEST_PYTHON", "PATH"]`.
  - Add the map row after `sdk_rust` with `cases` equal to the number of `#[test]` functions in `sdk_python.rs`.
  - Covers: C-013.
  - Verify: `ocx exec bazel -- bazel build --nobuild //crates/ocx_sdkgen:sdk_python`; expected exit 0. The real build runs at I.3.
  - Verify: `task bazel:build:drift`; expected exit 0.
- [x] **Step P3.9:** CI job `sdk-floor-python`.
  - ADR: lines 786, 792; `basic-repo.yml` job `sdk-floor` (lines 109-125) as the pattern.
  - Files: `.github/workflows/basic-repo.yml`.
  - New job after `sdk-floor`: `ubuntu-latest`, `timeout-minutes: 15`, `permissions: contents: read`, checkout with `persist-credentials: false`.
  - Pin `actions/setup-python` to the SHA of line 364 with `python-version: '3.12'`, and `astral-sh/setup-uv` to the SHA of line 285.
  - Steps: `uvx ruff@0.16.6 check` and `format --check` with `--config crates/ocx_sdkgen/tests/python/pyproject.toml` over `crates/ocx_sdkgen/tests/golden/python`.
  - Then `uvx pyright@1.1.411 -p crates/ocx_sdkgen/tests/python --pythonplatform <p>` for `Linux`, `Windows` and `Darwin`, then `python3 -I crates/ocx_sdkgen/tests/python/run.py --exclude real_binary`.
  - Covers: C-014, S-004.
  - Verify: `task baseline:workflows:lint`; expected exit 0.
- [x] **Step P3.10:** Crate docs and rule text.
  - ADR: line 785; research map section 6 "README" row.
  - Files: `crates/ocx_sdkgen/README.md`, `.claude/rules/arch-principles.md`.
  - The README gains a "Generator" section: both `--lang` values, the nine-file layouts, both regenerate commands, the test targets, and the Windows fake-child skip. The `ocx_sdkgen` row at `arch-principles.md:41` adds the generator for Rust and Python.
  - Covers: C-015.
  - Verify: `git grep -n -- '--lang python' crates/ocx_sdkgen/README.md`; expected at least one hit.
- [x] **Review P3:** (round 1: 2 Block missing ports, 1 Warn Windows-skipped argv tests, fixed in `f3d54e9bc`; CI runs ruff on Linux only since ruff output does not vary by platform; round 2 skipped, the P2 runs exercise every module) one `reviewer` (focus `spec`) checks the tests against ADR lines 693-711 and C-012 to C-014; at most 2 fix rounds.

### Pipeline P2: S2 Python backend (worktree `sdkgen-python--backend`, branches from the tips of P1 and P3)

Load-time import order of the generated package: `wire`, `runtime`, `types`, then `contract`, `env`, `exit`, then `spawn`, `commands`, `__init__`.
`runtime.py` reaches the later modules only inside functions or under `TYPE_CHECKING`. `DecodeError` and `ContractMismatchError` live in `runtime.py`.
`__init__.py` lists only the names that exist at each step, so the package imports after every step. The template part of that list is a constant in `python.rs` that each template step extends.

- [x] **Step P2.1:** (`5c6117048`) Skeleton emitter and emission tests.
  - ADR: lines 247-275, 779; research map section 6 seams table.
  - Files: `crates/ocx_sdkgen/src/python.rs`, and the three templates as files holding only a module docstring.
  - `python.rs` holds `CRATE_ROOT = "__init__.py"`, the SPDX and "Do not edit" header, and the Python keyword and builtin table.
  - It also holds the `_Client` method table for the `_command` rule, `include_str!` of the three templates, and the nine sorted files. Model modules start as a header and a docstring.
  - Failing tests first, in `python.rs`: `emits_exactly_the_nine_files_sorted`, `two_runs_are_byte_identical`, `every_file_starts_with_the_header`, `imports_are_relative_only`, `a_keyword_or_builtin_gets_a_trailing_underscore`, `a_command_colliding_with_a_client_method_gets_command`.
  - Also `the_committed_golden_is_what_the_generator_emits`, with the hint `cargo run -p ocx_sdkgen -- --lang python --out crates/ocx_sdkgen/tests/golden/python`; it stays red until I.1.
  - Covers: C-002, C-003, S-001, S-002.
  - Verify: `$UNIT`; expected exit 0.
  - Verify: `regen && python3 -I crates/ocx_sdkgen/tests/python/run.py --sdk "$SCRATCH" --module test_spawn_conformance`; expected exit 1 naming the missing `child_environment`, not a package import error.
- [x] **Step P2.2:** (`5c6117048`; the private `_Malformed`, `_Refused` are public `Malformed`, `Refused`: pyright strict reports a private name imported across modules) Template `wire.py`.
  - ADR: lines 265, 301-302, 375; `templates/rust/wire.rs` (walker 16-110, payload 112-116, `Secret` 118-138, `Presence` and `Hyphen` 140-156, `Invocation` 158-175, `Argv` 177-316).
  - Files: `crates/ocx_sdkgen/templates/python/wire.py`, `crates/ocx_sdkgen/src/python.rs` (the `__init__` name constant).
  - No import from `runtime.py`. `Argv.finish()` raises a private `_Refused(arg, reason)` that `runtime.py` converts later. Decode helpers reject `bool` for integers and raise a private `_Malformed` that `types.py` turns into `DecodeError`.
  - Failing test first: a `python3 -I -c` import of `Unknown`, `UnknownVariant`, `Secret` and `Argv` from the scratch package. It fails before the step.
  - Covers: C-009.
  - Verify: `regen && $RUFF check --config "$PYCFG" "$SCRATCH/wire.py" && strict_scratch Linux`; expected exit 0 and `0 errors`.
- [x] **Step P2.3:** (`5c6117048`) Template `runtime.py`, part one: errors and results.
  - ADR: lines 262, 301-312, 466-487; `templates/rust/runtime.rs` 28-276 (errors, `STDERR_SHOWN`, `Outcome`, `Raw`, `Limits`, `CancelToken`) and 632-698 (error document detection, version gating).
  - Files: `crates/ocx_sdkgen/templates/python/runtime.py`, `crates/ocx_sdkgen/src/python.rs` (the `__init__` name constant).
  - The full `OcxError` tree of ADR lines 466-482, `Success`, `Failed`, `Outcome`, `Raw.decode`, `Raw.outcome`, `Limits`, `CancelToken`, `Handshake`. `Raw` imports `contract` and `exit` inside its methods.
  - Failing test first: `test_conformance` reaches `Raw` and fails on the missing `contract.decode_root`.
  - Covers: C-007, C-011.
  - Verify: `regen && $RUFF check --config "$PYCFG" "$SCRATCH" && strict_scratch Linux`; expected exit 0 and `0 errors`.
- [x] **Step P2.4:** (`33a1ac74f`) Struct, scalar enum and alias emission in `types.py`.
  - ADR: lines 264, 282, 290-302, 275; research map section 2.1 bullets 1-2 and 5; `rust.rs` `type_def` and `types` (232-293), `struct_type` (294), `scalar_enum` (464-547).
  - Files: `crates/ocx_sdkgen/src/python.rs`.
  - Frozen, slotted, keyword-only dataclasses with an emitted `_decode` and `to_json` per type. Forward references use string annotations, with no `from __future__` import.
  - Failing tests first, unit tests on emitted text of a fixture type: `an_optional_field_defaults_to_none_and_is_not_written`, `an_integer_field_rejects_a_bool`, `an_enum_keeps_an_unknown_value`.
  - Covers: C-004.
  - Verify: `$UNIT && regen && strict_scratch Linux`; expected exit 0 and `0 errors`.
- [x] **Step P2.5:** (`33a1ac74f`) Union emission and the unknown-pointer walk.
  - ADR: lines 275, 282, 302, 339-340; research map section 2.1 union and pointer bullets; `rust.rs` `union_type` (318-440), `struct_walk` to `bindings` (597-692).
  - Files: `crates/ocx_sdkgen/src/python.rs`.
  - One dataclass per arm plus `UnknownVariant`. Decode reads `type` first; a missing or non-string `type` is a `DecodeError`. A known tag with a bad payload is a `DecodeError` naming the tag. Known arms serialise `type` first.
  - `unknowns()` returns sorted, escaped pointers; a union's pointer addresses the whole object.
  - Failing tests first: `an_unknown_tag_becomes_unknown_variant`, `a_known_tag_with_a_bad_payload_names_the_tag`, `pointers_escape_tilde_and_slash`.
  - Covers: C-004.
  - Verify: `$UNIT && regen && strict_scratch Linux`; expected exit 0 and `0 errors`.
- [x] **Step P2.6:** (`33a1ac74f`) `contract.py`, `env.py` and `exit.py`.
  - ADR: lines 259-261, 283-284, 329-342, 462-487; `rust.rs` `contract` (1110-1188), `env` (1012-1033, 1194-1210), `exit` (1035-1103); the `shape.rs` constants from P1.
  - Files: `crates/ocx_sdkgen/src/python.rs`.
  - `exit.py` subclasses `runtime.CommandError` with the naming rule of ADR line 484. `MUTATING` comes from `command_traits::is_mutating`.
  - Failing tests first: `minimum_ocx_is_the_shape_constant`, `every_nonzero_exit_code_has_one_class`, `public_env_has_57_constants`, `success_statuses_are_closed_over_zero`.
  - Covers: C-005, C-006, C-007.
  - Verify: `$UNIT && regen && strict_scratch Linux`; expected exit 0 and `0 errors`.
- [x] **Step P2.7:** (`33a1ac74f`, 35 of 35 decode cases) Decode conformance green.
  - ADR: lines 699, 701, 709.
  - Files: `crates/ocx_sdkgen/src/python.rs`, `crates/ocx_sdkgen/templates/python/runtime.py`, fixes only.
  - Failing test first: `test_conformance`, red after P2.6 on any decode mismatch.
  - Covers: C-004, C-005, C-007.
  - Verify: `regen && python3 -I crates/ocx_sdkgen/tests/python/run.py --sdk "$SCRATCH" --module test_conformance`; expected exit 0 with at least 35 cases.
- [x] **Step P2.8:** (`0973aaedb`, 14 of 14 spawn cases) Template `spawn.py`, environment.
  - ADR: lines 263, 344-349, 491-492; `templates/rust/spawn.rs` 39-87 (`parent_environment`, `child_environment`, `same_variable`); research map section 7.2.
  - Files: `crates/ocx_sdkgen/templates/python/spawn.py`, `crates/ocx_sdkgen/src/python.rs` (the `__init__` name constant).
  - Names compare case-insensitively on Windows only. `OCX_BINARY_PIN` is replaced in any letter case on every platform.
  - Failing test first: `test_spawn_conformance`.
  - Covers: C-010.
  - Verify: `regen && python3 -I crates/ocx_sdkgen/tests/python/run.py --sdk "$SCRATCH" --module test_spawn_conformance`; expected exit 0 with 14 cases.
- [x] **Step P2.9:** (`0973aaedb`) Template `spawn.py`, bounded run on POSIX.
  - ADR: lines 489-495, 764; `templates/rust/spawn.rs` 89-353 (`run`, readers, drain, terminate, POSIX tree).
  - Files: `crates/ocx_sdkgen/templates/python/spawn.py`.
  - `Popen` with a list argv, `shell=False` and `env=` the computed list. `start_new_session=True` when a deadline or cancel is set, and `os.killpg` for the tree.
  - Daemon reader threads with an `Event`, a 5 ms poll and a 1 s drain floor. A writer thread for a stdin secret. Guard a huge timeout against overflow.
  - Failing test first: `test_sdk_spawn` stays red until P2.12 adds the client methods. The red check here is `strict_scratch Linux` on the new `run` signature.
  - Covers: C-010.
  - Verify: `regen && $RUFF check --config "$PYCFG" "$SCRATCH" && strict_scratch Linux && strict_scratch Darwin`; expected exit 0 and `0 errors` twice.
- [x] **Step P2.10:** (`0973aaedb`, type-checked only; native run is P4.3) Template `spawn.py`, Windows process tree.
  - ADR: lines 764, 913, 560; `templates/rust/spawn.rs` 355-478 (`Tree`, `JobLimits`, Win32 calls, `Job`, `Drop`).
  - Files: `crates/ocx_sdkgen/templates/python/spawn.py`.
  - `ctypes.WinDLL("kernel32", use_last_error=True)` with explicit `argtypes` and `restype`. A kill-on-close Job Object is assigned before the first output read. `CREATE_NEW_PROCESS_GROUP` and `CTRL_BREAK_EVENT` serve as the interrupt. Branches sit under `if sys.platform == "win32":`.
  - Failing test first: `grep -c CreateJobObjectW "$SCRATCH/spawn.py"` prints 0 before the step.
  - Covers: C-010, S-005.
  - Verify: `regen && strict_scratch Windows`; expected `0 errors`. The native run happens in P4.3.
- [x] **Step P2.11:** (`4d2db91c3`; base client is public `Client`, pyright strict reports a private base imported across modules) Template `runtime.py`, part two: the client.
  - ADR: lines 351-377, 372-374, 489-492; `templates/rust/runtime.rs` 278-630 (`Ocx` state, builders, handshake, `verify`, `execute`, `call*`) and `locate` 700-718.
  - Files: `crates/ocx_sdkgen/templates/python/runtime.py`, `crates/ocx_sdkgen/src/python.rs` (the `__init__` name constant).
  - `_Client` gets `__init__`, `discover`, `binary`, the seven `with_*` builders and a lock-guarded shared handshake cell.
  - It refuses before spawn, puts `--format=json` first, and calls the stderr handler inside `try`. It converts `wire._Refused` to `InvalidArgumentError`.
  - Call helpers: `_call`, `_call_outcome`, `_call_empty`, `_call_raw`, `_call_passthrough`.
  - Failing test first: `test_sdk_argv` discovery tests (`the_pin_wins_over_path`, `the_first_path_entry_wins`), red until `Ocx` exists in P2.12.
  - Covers: C-011.
  - Verify: `regen && $RUFF check --config "$PYCFG" "$SCRATCH" && strict_scratch Linux`; expected exit 0 and `0 errors`.
- [x] **Step P2.12:** (`4d2db91c3`; 58 harness tests green against a cargo-built `ocx`) `commands.py` emission.
  - ADR: lines 258, 313-327, 351-377; research map section 2.2; `rust.rs` `commands` (1261-1332), `command_function` (1351-1412), `options_struct` (1483-1561), `bind` (1618-1688); `shape::classify` and `shape::args_name`.
  - Files: `crates/ocx_sdkgen/src/python.rs`.
  - `GlobalOptions`, one `<Path>Args` per command with a `KW_ONLY` marker before optional fields, and `class Ocx(_Client)` with one method per command. `StrPath` is `str | os.PathLike[str]`.
  - Failing tests first: unit test `required_arguments_come_before_kw_only`, then the modules `test_sdk_argv`, `test_sdk_spawn`, `test_sdk_outcomes` and `test_sdk_real`.
  - Covers: C-008, C-011, S-001.
  - Verify: `cargo build -p ocx --locked && regen && python3 -I crates/ocx_sdkgen/tests/python/run.py --sdk "$SCRATCH" --ocx "$WT/target/debug/ocx"`; expected exit 0 for every module.
- [x] **Step P2.13:** (no fix needed after P2.12: ruff check and format clean, pyright strict 0 errors on Linux, Windows, Darwin; no fallback) Lint and type closure, with the bounded fallback.
  - ADR: lines 271-272, 817, 909-911.
  - Files: `crates/ocx_sdkgen/src/python.rs`, `crates/ocx_sdkgen/templates/python/*.py`.
  - Run the gates below on `SCRATCH`. Fix the emitter, regenerate, and rerun. Count each full pass as one attempt.
  - Fallback: if `ruff` still fails after three attempts, add `--extend-per-file-ignores '*:D,RUF022'` to `check` and `--config 'format.exclude = ["*"]'` to `format --check`. Report the fallback in the step result for I.2.
  - `pyright` strict has no fallback. A fourth `pyright` failure escalates the step to `opus`.
  - Covers: C-003, S-003.
  - Verify: `regen && $RUFF check --config "$PYCFG" "$SCRATCH"`; expected `All checks passed!`.
  - Verify: `$RUFF format --check --config "$PYCFG" "$SCRATCH"`; expected `9 files already formatted`.
  - Verify: `for p in Linux Windows Darwin; do strict_scratch "$p" || exit 1; done`; expected `0 errors` three times.
  - Verify: `$UNIT`; expected exit 0.
- [x] **Review P2:** (round 1: quality 8 Warn, security 8 Warn, no Block; 17 fixed in `d835510e9`; round 2 folded into the I.4 integration review) one `reviewer` (focus `quality`) and one `reviewer` (focus `security`). Security reads spawn and secrets (ADR lines 489-495, 759). At most 2 fix rounds.

### Integration and review (main session, in `FWT`)

- [x] **I.1** (P1, P3, P2 fast-forwarded in that order; golden `b4d916cee`) `wave` is already the base of the feature branch. Merge P1, P3, then P2 in that order. Rebase each pipeline branch onto the feature tip and fast-forward, so the branch stays linear. Then generate the golden with `cargo run -p ocx_sdkgen --locked -- --lang python --out crates/ocx_sdkgen/tests/golden/python` and commit it as `test(sdkgen): commit the python golden`.
- [x] **I.2** (no fallback fired; nothing to add) If P2.13 reported the fallback, add `[tool.ruff.lint.per-file-ignores]` for the golden (`D`, `RUF022`) and the format exclude to `crates/ocx_sdkgen/tests/python/pyproject.toml`. Hand the same lines to the sibling plan for this repository's `pyproject.toml` and deviation rule item 10 (ADR line 689).
- [x] **I.3** (green at `5314910a0` after 2 fix passes: `d2665ef24` Bazel probe, golden data, gate-proof counts; `35343740d`, `8c3b31e52` code-docs cap and spawn-firewall row) Local gate, all from `FWT`; each line expects exit 0:

  ```bash
  cargo fmt --all -- --check
  cargo test -p ocx_sdkgen --locked
  cargo test -p ocx_test_support --test workspace_structure --locked
  uvx ruff@0.16.6 check --config crates/ocx_sdkgen/tests/python/pyproject.toml crates/ocx_sdkgen/tests/golden/python
  uvx ruff@0.16.6 format --check --config crates/ocx_sdkgen/tests/python/pyproject.toml crates/ocx_sdkgen/tests/golden/python
  for p in Linux Windows Darwin; do uvx pyright@1.1.411 -p crates/ocx_sdkgen/tests/python --pythonplatform "$p" || exit 1; done
  task rust:clippy:check
  task rust:license:check
  task rust:license:deps
  ocx exec bazel -- bazel test //crates/ocx_sdkgen/...
  task bazel:build:drift
  task baseline:workflows:lint
  task verify:scoped --force
  task verify:mark
  ```

- [x] **I.4** (spec: no Block; quality: no Block; Warns fixed in `d2665ef24`; carried: `ident`/`wrap`/one-line helpers duplicated in `python.rs` and `rust.rs` belong in `shape.rs`, long `contract()`/`exit()`/`commands()` emitters, ADR text still says `_Client` and one `test_sdk.py`) Integration review over `origin/main..hex/sdkgen-python`: one `reviewer` (focus `spec`, ADR lines 766-819) and one `reviewer` (focus `quality`).
  At most 2 fix rounds. Open findings go to the final report.
- [x] **I.5** (fresh generation equals the golden; sibling defect fixed in `5314910a0`: `Unknown`, `UnknownVariant`, `JsonValue` now only in `types`) Prove S-003, then hand `SDKGEN_SOURCE=/home/mherwig/dev/ocx-sh/ocx/.agents/worktrees/sdkgen-python` to the sibling plan's S5 (ADR line 820).
  - Covers: S-003.
  - Verify: `T=$(mktemp -d) && cargo run -p ocx_sdkgen --locked -- --lang python --out "$T" && diff -r "$T" crates/ocx_sdkgen/tests/golden/python`; expected no output.

### Pipeline P4: S4 land (main session only, never a worker)

- [ ] **P4.1** Fetch, rebase `hex/sdkgen-python` onto `origin/main`, rerun the first six I.3 lines, then squash to one signed commit: `git reset --soft "$(git merge-base origin/main HEAD)" && git commit -S`. Subject: `feat(sdkgen): generate a python sdk with --lang python`. The body lists the shape lift, the backend, the harness, the CI job, the Windows fake-child skip and the fallback if it fired.
- [ ] **P4.2** `git push -u origin hex/sdkgen-python`.
- [ ] **P4.3** Windows local check, per the global rule "Windows checks run locally".
  Clone the pushed branch with submodules into `C:\Users\ecom\ocx-wintest` with Windows git.
  Then run `cargo test -p ocx_sdkgen --locked` through `cmd.exe /c` from a `C:` cwd. Expected: all pass; fake-child cases report skipped with the reason. A red result gets at most 2 fix rounds.
- [ ] **P4.4** Open the pull request: `gh pr create --repo ocx-sh/ocx --base main --head hex/sdkgen-python --title "feat(sdkgen): generate a python sdk with --lang python" --body-file <file>`. The body holds `## Summary` (3 bullets), `## Test plan` with the I.3 lines, the Windows skip, and one line stating that an AI agent drafted the change. The owner's goal text is the approval `workflow-github.md:158-162` asks for.
- [ ] **P4.5** Watch CI: `gh pr checks <n> --repo ocx-sh/ocx --watch --fail-fast`. The required check is `basic-gate`; read `sdk_python`, `sdk-floor-python`, `conformance` and `spawn_conformance` in its jobs. An infrastructure failure gets one `gh run rerun <id> --failed`. A real failure gets at most 2 fix rounds, each an amended squash commit and `git push --force-with-lease`.
- [ ] **P4.6** Dispatch the deep tier, as `../ocx/.agents/memory/hex.md:90-97` requires before landing: `gh workflow run verify-deep.yml --repo ocx-sh/ocx --ref hex/sdkgen-python`. Watch it fail-fast; a red leg gets at most 2 fix rounds or a recorded reason.
- [ ] **P4.7** Merge only with every required check green. The grant is the goal text sentence the ADR quotes at line 926. Command: `gh pr merge <n> --repo ocx-sh/ocx --rebase --admin --delete-branch`. A refusal stops here: the pull request stays green and the merge command is listed for the owner. Covers: S-006.
- [ ] **P4.8** Read the merged commit from `main`, never from the branch: `git fetch origin main && git log origin/main -1 --format=%H --grep 'generate a python sdk with --lang python'`. Hand the 40-hex SHA to the sibling plan as the git record. Covers: S-006.
- [ ] **P4.9** Canary wait, at most 90 minutes after the merge, polling every 10 minutes.
  Poll `gh run list --repo ocx-sh/ocx --workflow canary.yml --branch main --limit 3`, then the `release.yml` dev run it dispatched.
  Then look for a `0.7.0-canary_<UTC>` tag: `gh api /orgs/ocx-sh/packages/container/ocx%2Fsdkgen/versions --jq '.[0].metadata.container.tags'`. Found: hand tag and index digest to the sibling plan. Not found, failed or never started: the record stays the `main` commit. Dispatch and rerun nothing. List the pin move as a follow-up (ADR lines 799-805). Covers: S-006.
- [ ] **P4.10** Clean up: remove each pipeline worktree with `git worktree remove --force` and `git branch -D` once merged into the feature branch. Detach the feature worktree at the merged `main` commit and keep it as `SDKGEN_SOURCE` until the sibling plan's S10 pin move. The goal's closing acts remove it then.

## Dependencies

### Code Dependencies

| Package | Version | Purpose |
|---|---|---|
| none new in Rust | | `python.rs` uses the crate's existing `serde_json`, `clap`, `thiserror`, `toml` |
| `ruff` | 0.16.6 (this repository's `uv.lock`) | golden lint and format gate, run through `uvx` |
| `pyright` | 1.1.411 (this repository's `uv.lock`) | golden strict type gate, run through `uvx` |
| Python | 3.12 or newer | runner and generated code; CI floor job pins 3.12 |

### Service Dependencies

| Service | Status | Notes |
|---|---|---|
| GitHub `ocx-sh/ocx` | available | push, pull request, CI, admin-bypass merge under the grant |
| `canary.yml` and `release.yml` dev mode | triggered by a green `main` | never dispatched by this run |
| Windows host through WSL | available | P4.3 local check |

## Rollback Plan

1. Before the merge: close the pull request and delete `hex/sdkgen-python`; nothing reached `main`.
2. After the merge: open a revert pull request of the one squashed commit. The Rust golden is unchanged by design, so the Rust SDK is unaffected.
3. Verify: `cargo test -p ocx_sdkgen --locked` on the revert branch, and `basic-gate` green.

## Risks

| Risk | Mitigation and fallback |
|---|---|
| The emitter cannot produce `ruff`-clean, format-stable output | P2.13 gives three attempts, then the ADR fallback (per-file ignores `D`, `RUF022` and a format exclude), persisted at I.2. `pyright` strict has no fallback; a fourth failure escalates P2.13 to `opus`. |
| Process-tree, cancel and Windows Job Object code misbehaves | Fake-child tests run on POSIX in P2 and CI. Windows skips them with a named reason (ADR line 791); P2.10 type-checks the Windows branch; P4.3 runs the crate tests natively. |
| The merge is refused or the canary never appears | P4.7 stops at a green pull request and lists the command. P4.9 keeps the `main` commit as record after 90 minutes and lists the pin move. |
| `sdk_python` finds no 3.12 interpreter on a CI lane | The probe order of C-013 and `env_inherit` of `PATH`. The unit lane passes `--test_env=PATH`; the native lanes inherit 3.14 through `test_bundle.py`. A miss is a failure, fixed in P4.5. |
| The real-binary tests need `//crates/ocx_cli:ocx`, a heavy Bazel build | Bazel runs only at I.3 in the feature worktree; P2.12 uses `cargo build -p ocx`. |
| Two pipeline worktrees exhaust memory with parallel cargo builds | At most two pipelines at once; `jobs = 4` per build. |
| `classify` moves and the Rust golden changes | P1.1 diffs a fresh Rust generation against the committed golden. |

## Open Questions

None. Every open point has a recorded default:

- The brief's ADR is `Proposed`, not accepted. The owner's goal text approves its decomposition, so the plan treats its decisions as fixed.
- The ocx pull request rule asks the human to approve title and summary. The goal text's merge grant is taken as that approval.

## Checklist

### Before Starting

- [ ] Read `../ocx/AGENTS.md`, `../ocx/CLAUDE.md`, `../ocx/.agents/memory/hex.md`
- [ ] Sweep `../ocx/.agents/worktrees/` for landed worktrees, per the global worktree rule
- [ ] Create `hex/sdkgen-python` from `origin/main` and the feature worktree

### Before PR

- [ ] I.3 gate green; I.4 review done or findings recorded
- [ ] P4.3 Windows local check green

### Before Merge

- [ ] `basic-gate` green; deep tier green or reasons recorded
- [ ] The grant sentence quoted in the merge record

## Notes

- The S1 change is a refactor and the S2 and S3 changes are a feature. They land as one squashed `feat` commit, because the ocx ruleset is rebase-only and the owner prefers one commit per pull request.
- The golden adds an estimated 12,000 to 20,000 lines (research map section 6). Reviewers read the emitter and templates, not the golden.

## Landing record

- Pull request https://github.com/ocx-sh/ocx/pull/866 was rebase-merged on 2026-12-18. `main` holds it as `04566707a` and `2cd61caab`.
- The canary `ghcr.io/ocx-sh/ocx/sdkgen:0.7.0-canary_20261218035023` carries the backend. The SDK records it by tag and digest.
- The worktree and the branch `hex/sdkgen-python` are removed.
