# Plan: Rebuild of the Python SDK on the generated layer (stages S5 to S8 and S10)

## Status

- State:   done
- Feature-branch: hex/sdk-family-rebuild
- Tier:    high
- Tier-grammar: 5
- Updated: 2026-12-18
- Next:    the owner merges https://github.com/ocx-sh/ocx-sdk-python/pull/42
- Approved: owner goal text of 2026-12-18, which approves every gate of this mode in advance
- Finalize: 2026-12-18, release gate `task verify` green on the tree the series is recomposed from; the ledger is in the pull request

---

## Overview

**Status:** Approved
**Author:** /hex-plan (sub-orchestrator of the unattended rebuild run)
**Date:** 2026-12-18
**Issue/Ticket:** N/A
**Related PRD:** [mandate](../discussions/sdk-family-rebuild.md)
**Related ADR:** [adr_python_sdk_rebuild.md](../adrs/adr_python_sdk_rebuild.md)
**Related Spec:** N/A

Classification:

- Scope: large in lines, medium in decisions. The ADR settles every design question, so this plan decomposes only.
- Reversibility: one-way (medium). Module paths and the argument-object shape become fixed at the 0.3.0 publish. Everything else is two-way.
- Tier: high, named by the invoking brief.
- Overlays: architect inline (plan built from the ADR), research skip (five research artifacts cover every axis), adversary off (user flag).
- Research: skipped, covered by `.agents/research/research_python_rebuild_residual_map.md`, `research_python_sdk_state_inventory.md`, `research_rust_sdk_reference_map.md`, `research_sdkgen_backend_map.md` and `research_python_generated_sdk_prior_art.md`.

## Objective

Turn this repository into the 0.3.0 SDK the ADR describes. A generated wire and process layer in `src/ocx_sdk/_generated/`, a thin hand layer, and the full Python gate set mirror the Rust SDK by job.
Stages S5 to S8 and S10 of the ADR build stages (ADR lines 809 to 826) are in scope.

## Scope

### In Scope

- S5: the Existing files table applied, records, bindings, task graph, gate scripts, vendored corpus and fixtures, the first generation.
- S6: facades, root re-exports, session, retry, bootstrap and provision, the two carve-outs, the generated error tree in use.
- S7: integration tier per binding, the refusal test, the API gate, the additive proof, typing negatives.
- S8: the deviation rule, `grimoire.toml`, `agent-config/` cleanup, `AGENTS.md`, stale hex memory.
- S10: the pin move, the residue greps, the full `task verify`, one deep-tier run.

### Out of Scope

- S1 to S4: the generator backend in `../ocx`, planned in `.agents/plans/plan_sdkgen_python_backend.md` by another sub-orchestrator. This plan never edits a file in `../ocx`.
- S9: the docs rework, pages, `docs:capture`, `docs:capture-check`, `scripts/doc_capture.py`, `tests/docs/`, `site/`, `.agents/research/docs-use-cases.md`.
- S11: closing acts and the final report.
- Edits to template-owned workflows. ADR line 656 keeps them as the baseline renders them.

## Research

**Research artifact:** none new. The five files named in Overview cover the ground.

Discover ran four read-only workers this session. Facts they added beyond the research files:

- The shared corpus lives at `../ocx/crates/ocx_schema/contract/conformance/`: 35 case directories plus `spawn/cases.json` with 14 cases.
- The contract goldens the additive proof needs live at `../ocx/crates/ocx_schema/tests/golden/{reports,errors,cli}.json`.
- `to_slug` tests upstream pin two pairs only: `hello world` to `hello_world` and `foo-bar.baz` to `foo_bar_baz`.
- `https://setup.ocx.sh/dist.json` carries `x86_64-unknown-linux-gnu` rows, so the Rust target table ports unchanged.
- `ModifierKind` (a declaration kind in package metadata) has four values: `path`, `constant`, `list`, `default`. The env rows `ocx --format json env` emits carry only three kinds: `path`, `constant`, `list`. `value_kind` in `../ocx/crates/ocx_package/src/metadata/env/apply.rs` (lines 205 to 211) maps `Constant | Default` to the row kind `Constant`.
- The Rust gate scripts run under `python -m unittest`, so they need no package environment.
- `plan lint` rejects any file shared by two pipelines, even along a dependency edge.

## Technical Approach

### Architecture Changes

The ADR's C4 context and container diagrams hold (ADR lines 219 to 245). The call path a user sees:

```mermaid
sequenceDiagram
  accTitle: One command call through the rebuilt SDK
  accDescr: A caller uses a session and the generated client; the client runs the handshake once, then spawns ocx for the command and decodes the report.
  participant C as Caller
  participant S as session.Session
  participant O as Ocx (generated)
  participant X as ocx binary 0.7.0
  C->>S: var(env.OCX_OFFLINE, "1")
  S->>O: apply(ocx) returns a new Ocx
  C->>O: about()
  O->>X: version (once per lineage)
  X-->>O: version document with contract map
  O->>O: refuse on contract mismatch
  O->>X: ocx --format=json about
  X-->>O: report JSON on stdout
  O-->>C: types.About
```

### Key Decisions

| Decision | Rationale |
|----------|-----------|
| The ADR is the design. This plan adds only the five decisions below, all two-way. | Plans from an ADR run no architect (hex-plan caps). |
| Provision internals live in a private package `src/ocx_sdk/_provision/` (stdlib only). `bootstrap.py` holds `discover`, `ensure`, `Found`, `Source`, `TESTED_OCX` and re-exports `Options`, `Channel` and the error tree. | The internals need no generated name, so they start before the generator exists. Rust splits the same code into eight submodules. Hand-layer internals are two-way (ADR line 919). |
| Hand modules take root-level generated names from `ocx_sdk._generated` and module names from the facades `ocx_sdk.types`, `ocx_sdk.env`, `ocx_sdk.contract`. | Importing `Ocx` from the root while the root imports the hand modules is an import cycle. `_generated/__init__.py` is the generated public surface, so no private generated module is touched. |
| `bootstrap` error mapping for Rust variants without an ADR slot: no release row and an unsupported platform raise `ManifestError`; an unsupported archive format and a size cap raise `ArchiveError`; a proxy fault raises `DownloadError`. | The ADR tree (lines 438 to 442) stays exactly as written. Each message names the row, platform, cap or variable. |
| `envmodel.compose` handles the three row kinds the wire carries (`path`, `constant`, `list`), holds no `default` branch, and raises `ComposeError` naming the key and the kind for any other kind. | A silently wrong child environment is worse than a refusal. The open enum still decodes. `default` is a declaration kind only (Notes, P10 decision). |
| S10 runs as this plan's integration section, not as a pipeline. | It depends on S9 of another plan and rewrites records that the generation pipeline owns. Its edits come from `task sdkgen:repin` and `ocx lock`, which regenerate records. |

## Component Contracts

Every contract cites the ADR lines it restates. Test names in code must never carry a contract ID, because the residue grep bans that pattern (ADR line 859).

- **C-001** `pyproject.toml` records: `[tool.ocx-sdk]` holds `sdkgen`, `generated-sha256`, `minimum-ocx = "0.7.0"`, `tested-ocx = "0.7.0"`. `[project] dependencies = []`, no `[project.optional-dependencies]`, dev tools in `[dependency-groups] dev`: `coverage`, `pytest`, `pyright`, `ruff`, `griffe`, `trustme`. Coverage omits `src/ocx_sdk/_generated/*`, `fail_under = 100`, branch on, `exclude_also` adds `if sys.platform == "win32":` and `if sys.platform == "darwin":`. Pytest `testpaths = ["tests"]`, marker `registry` registered, no `asyncio_mode`. Classifiers list 3.12, 3.13, 3.14 and keep `Development Status :: 3 - Alpha`. `pyright` has an `executionEnvironments` entry for `tests/typing` with `reportUnnecessaryTypeIgnoreComment = "error"`. Version stays `0.2.0`. (ADR 579 to 595)
- **C-002** `ocx.toml` bindings: `[group.test.tools]` has `ocx = "ocx.sh/ocx/cli:0.7.0-canary_20261215193821"` and `ocx-previous = "ocx.sh/ocx/cli:0.6.8_20261115222333"`. `[group.lint.tools]` gains `sdkgen` only when the record is an OCI ref. `ocx.lock` matches. (ADR 567 to 577)
- **C-003** `scripts/sdkgen_check.py {generate|check|digest|repin}`: record forms `git+https://github.com/ocx-sh/ocx@<40 hex>` and `<ref>:<tag>@sha256:<64 hex>`, else exit 1 naming the expected form. `SDKGEN_SOURCE=<ocx checkout>` overrides the record and runs `cargo run -p ocx_sdkgen -- --lang python --out <dir>` there. `generate` replaces `src/ocx_sdk/_generated/` and writes `generated-sha256`. `check` regenerates into an empty temp dir and prints one `missing`, `extra` or `differs` line per path, exit 1 on any. `digest` recomputes the tree digest with no generator and exits 1 on a mismatch. `repin` takes `--sha <40 hex>` or `--image <ref>:<tag>@sha256:<64 hex>`, rewrites the record and both PROVENANCE `generator:` lines, then runs `check`. With `CI=true` and a git record, `check` prints one line starting `sdkgen: SKIPPED` that names the record, and exits 0. An OCI record runs through `ocx package exec` and its index digests must equal the `ocx.lock` entry. Tree digest: sha256 over the files sorted by POSIX relative path, feeding `relpath + b"\0" + sha256(bytes).digest()` per file, `__pycache__` excluded. (ADR 589, 603 to 606, 626 to 628, 634)
- **C-004** `scripts/corpus_check.py`: PROVENANCE of `tests/conformance/` and `tests/fixtures/contract/` lists exactly the files on disk, every sha256 matches, `commit:` is 40 hex; byte equality with `$SDKGEN_CORPUS`, the OCI package's corpus, or the git source at the recorded commit. `CI=true` with a git record skips the source comparison with one `SKIPPED` line and still runs the self-check. Success prints `corpus-check: <N> vendored files match`. (ADR 607, 635)
- **C-005** `scripts/version_records.py`: the `sdkgen` record equals both PROVENANCE `generator:` lines; `tested-ocx` equals `bootstrap.TESTED_OCX`, the `ocx` binding's core version, the line `Tested with ocx 0.7.0.` in `README.md`, and the line `Tested ocx: 0.7.0` in `docs/reference/api.md`; `minimum-ocx` equals the line `Minimum ocx: 0.7.0` in `docs/reference/api.md`. Exit 1 with one `version_records:` line per disagreement. (ADR 611, 636)
- **C-006** `scripts/binding_plan.py` prints `<binding> accept|refuse` per `ocx.sh/ocx/cli` binding by core version against `tested-ocx`, exit 1 when none. `scripts/run_bindings.py [--registry-free]` runs `uv run pytest tests/integration` once per binding with `OCX_SDK_TEST_BINARY`, `OCX_SDK_TEST_EXPECT`, `OCX_SDK_TEST_CORE`; `--registry-free` adds `-m "not registry"`; for `accept` it prepends the binary dir to `PATH` and sets `OCX_BINARY_PIN`. Exit 1 if any run fails or selects no test. (ADR 615, 637 to 638)
- **C-007** `scripts/family_check.py` fails, one `path:line: reason` per finding, on: `subprocess`, `os.system`, `os.exec*`, `os.spawn*`, `os.popen` outside `src/ocx_sdk/_generated/`; a `.message` attribute read outside the generated tree; an import in `src/ocx_sdk` that is neither in `sys.stdlib_module_names` nor `ocx_sdk`; a non-empty `[project] dependencies` or any optional-dependency entry; `self setup`, a PATH write or a profile path in `bootstrap.py` or `src/ocx_sdk/_provision/`; a facade holding more than its re-export; a carve-out function other than `envmodel.compose` and `session.registry_slug`. (ADR 609, 645 to 652)
- **C-008** `scripts/api_check.py`: baseline is the newest `vX.Y.Z` tag whose tree holds `src/ocx_sdk/_generated/`; none prints one `api-check: SKIPPED` line and exits 0; otherwise `griffe check ocx_sdk -a <tag>`, and a break passes only when the version's minor exceeds the baseline's. (ADR 610, 640)
- **C-009** `scripts/additive_contract.py`: copies the vendored contract goldens, adds an optional flag and an optional report field, regenerates with `--contract`, and requires `griffe check` green against the committed tree. A required positional argument is the negative control and must be red. Same `CI=true` git-record skip as C-003. (ADR 608, 641)
- **C-010** Task graph. These targets exist: `sdkgen:generate`, `sdkgen:check`, `sdkgen:digest-check`, `sdkgen:repin`, `sdkgen:corpus-check`, `sdkgen:additive-proof`, `family:check`, `api:check`, `scripts:test`, `scripts:records`, `test:unit`, `test:conformance`, `test:bootstrap`, `test:integration`, `test:integration-free`, `test:binary`, `types`, `ci:lint`, `ci:test`, `ci:deep`, `verify`. Their composition is that of ADR lines 601 to 624, minus the S9 docs targets. `ci:*` names stay. `test:binary BINDING=<name>` pulls the `test` group and prints the absolute path of that binding's `ocx` executable. `types` runs `pyright` three times with `--pythonplatform` Linux, Windows, Darwin. `test:integration` starts `registry@sha256:a3d8aaa63ed8681a604f1dea0aa03f100d5895b6a58ace528858a7b332415373` on `127.0.0.1:${REGISTRY_PORT:-5000}`, exports `OCX_SDK_TEST_REGISTRY` and `OCX_INSECURE_REGISTRIES`, removes the container on exit. A missing tool fails naming its install command. (ADR 597 to 628)
- **C-011** Generated tree. `src/ocx_sdk/_generated/` holds exactly `__init__.py`, `commands.py`, `contract.py`, `env.py`, `exit.py`, `runtime.py`, `spawn.py`, `types.py`, `wire.py` (ADR lines 255 to 265). It regenerates byte for byte, hashes to `generated-sha256`, and passes `ruff format --check`, `ruff check` and `pyright` strict on three platforms. (ADR 247 to 285)
- **C-012** Vendored inputs: `tests/conformance/` is a byte copy of the upstream corpus plus `PROVENANCE`; `tests/fixtures/contract/{cli,errors,reports}.json` plus `PROVENANCE`; both `generator:` lines equal the record. (ADR 238, 634 to 635, 854)
- **C-013** Decode conformance: every corpus case with `expect.json`; `refused` cases raise `ContractMismatchError` from `decode_root` and from `Raw.outcome`; `ok` cases decode, `unknowns()` equals `unknown`, each `fields` pointer of `to_json()` equals its value, each `absent` pointer is missing; outcome `success` gives `Success`, `failed_with_report` gives `Failed` with the exit code, `error_document` raises the `CommandError` subclass `exit.error_class` picks, keeping an unknown detail slug as `Unknown[str]`. Floor 35 cases; the corpus root is `$SDKGEN_CORPUS` when set. (ADR 699 to 701, 709)
- **C-014** Spawn conformance: every case of `spawn/cases.json` through `child_environment(parent, caller, binary)`, compared without order; floor 8. (ADR 345 to 349, 371, 700)
- **C-015** Facades: `ocx_sdk.types`, `ocx_sdk.env`, `ocx_sdk.contract` hold only the re-export of their generated module, and each `__all__` equals the generated one. (ADR 383 to 389, 460)
- **C-016** Root: `ocx_sdk.__all__` is `["__version__", "bootstrap", "contract", "env", "envmodel", "retry", "session", "types"]` plus `_generated.__all__`; generated root names are disjoint from hand module names; each public object has one public path. The test walks the `__all__` of `ocx_sdk` and of every public submodule. It counts the (module, name) pairs per object identity; `__version__` comes from `importlib.metadata`; `import ocx_sdk` works from the built wheel alone. (ADR 448 to 460)
- **C-017** Session: `Session()`, `var(EnvName, str)`, `secret(EnvName, str)`, `apply(Ocx) -> Ocx` calling `with_env` or `with_secret_env` once per pair in insertion order, last write wins, values unparsed; `repr` prints `<redacted>` for `secret()` values and for `env.is_secret` names. `registry_slug(s)` replaces each non-ASCII-alphanumeric character with `_`, one for one. (ADR 391 to 399, 521 to 526, 533)
- **C-018** Retry: `TEMP_FAIL = 75`; `RetryPolicy` defaults `attempts=3`, `initial_delay=1.0`, `max_delay=30.0`, `jitter=True`, `mutating=False`, `cancel=None`, `sleep=None`; `is_retryable` true only for a `CommandError` with `retryable` and an `ExitedError` with status 75; `should_retry` adds the command class test (passthrough never, mutating only when opted in, unknown or empty never); `run` calls at most `max(attempts, 1)` times, returns the first value, re-raises the last error unchanged; `delay(n)` is uniform in `[0, min(max_delay, initial_delay * 2 ** (n - 1))]` with jitter, the bound without, no `OverflowError` for any `n`; a fired cancel during a wait raises `CallCancelledError` within 50 ms. (ADR 400 to 414, 497 to 503)
- **C-019** `envmodel.compose(entries, base) -> dict[str, str]`: applies rows in order; `path` prepends with `os.pathsep` and moves an equal segment to the front; `list` appends with the row's separator and moves an equal item to the back; `constant` replaces; no `default` branch, because the wire carries no `default` row kind (SDK-WRAP-01); any other kind, a separator conflict for one key, an empty separator or one holding `=`, `\n`, `\r` raise `ComposeError` naming the key. The result equals `ocx exec -- env` for every captured case, the `declares_default` cases included. (ADR 443 to 445, 532)
- **C-020** Provision options: `Options` fields of ADR lines 420 to 429; a value resolves as explicit field, then `OCX_INSTALL_*` read from the snapshot (last entry, empty means unset), then default; `force` is truthy for exactly `1`, `true`, `yes`, `TRUE`, `YES`, `True`, `Yes`; `environment=None` snapshots `os.environ` once per call; the ignored `www-setup` knobs change nothing. (ADR 518, Rust C-015)
- **C-021** Manifest and download: `dist.json` schema 1, row fields `version`, `tag`, `target`, `filename`, `sha256`, `url`; selectors exact version, `latest`, `latest-next`; host target then its `-msvc` form for `-gnullvm`; mirror rewrites to `<mirror>/<tag>/<filename>`; a dist URL ending in `<64 hex>.json` must hash to that name; https only including redirects; URL credentials refused and never echoed; explicit CA bundle; proxy from the snapshot only (`https_proxy`, `HTTPS_PROXY`, `all_proxy`, `ALL_PROXY`, `NO_PROXY` suffixes, `*`), socks refused naming the variable, `HTTP_PROXY` never read; timeout on every request; three attempts waiting 1 s then 2 s on transport errors, 408, 429, 5xx; manifest cap 1 MiB, archive cap 256 MiB. (ADR 512 to 514, Rust C-019, C-040)
- **C-022** Archive: `.tar.gz` member `ocx`, `.zip` member `ocx.exe`; exactly one regular matching member or `ArchiveError`; read with a 512 MiB cap; `extractall` never called; mode 0755 on POSIX. (ADR 513, Rust C-020)
- **C-023** Cache and install: `<root>/ocx-sdk/v1/<version>/<target>/` with `source.json` (`archive_sha256`, `binary_sha256`, `url` without userinfo or query); per-OS root (`LOCALAPPDATA`, `~/Library/Caches`, `$XDG_CACHE_HOME` or `~/.cache`); directories 0700, no symlink, owned by the caller, not group or world writable; version charset `[0-9A-Za-z.+-]`; install into `.tmp-<random>`, fsync, validate through a caller callback, one rename; a lost race validates the winner by hash and callback and reuses it; leftovers older than one hour are swept; a cache hit re-hashes against `source.json` first. (ADR 515 to 517, Rust C-021, C-041)
- **C-024** Public bootstrap. `discover(options)` tries `OCX_BINARY_PIN`, then the first `ocx` on `PATH`, then cache entries newest first. It opens no connection and rejects a `.bat` or `.cmd` pin without a spawn. It accepts a candidate whose handshake succeeds and whose contract map matches the generated `contract` tables. Otherwise it raises `NoCandidateError` listing each reason; `ensure(options)` runs `discover` unless `force`, downloads only on `NoCandidateError` or `force`, version is explicit, else channel latest, else `TESTED_OCX = "0.7.0"`; `Found.into_ocx()` returns an `Ocx` for the path, adding `OCX_EXTRA_CA_CERTS` only when a CA bundle was used and the snapshot lacks it; every error names its URL or path and a next action. (ADR 415 to 442, 505 to 519)
- **C-025** Two surfaces: every name `Session` accepts is in `env.PUBLIC`; `bootstrap` reads only its own variables from the snapshot and never changes `os.environ` or runs `self setup`. (ADR 526, 668, 702)
- **C-026** Knob parity: the vendored `tests/fixtures/www-setup-knobs.toml` maps every knob to `honoured`, `ignored` or `session`; an honoured name appears in the provision sources, an ignored one appears nowhere there, a session name is in `env.PUBLIC`. (ADR 669, 704)
- **C-027** Integration per binding: `accept` runs discover, a command, a child exit, the pin rule, session application and a registry round trip; `refuse` makes `handshake`, `about`, `index_list`, `package_pull`, `package_inspect` each raise `ContractMismatchError` or `UnsupportedBinaryError` before the command spawns; a missing `OCX_SDK_TEST_BINARY` fails naming `task test:integration`. (ADR 706, 710)
- **C-028** Typing negatives: pinned `# pyright: ignore[...]` lines with unnecessary-ignore as an error for a missing required argument, an assignment to a frozen field, and `Session.var` with a `str` name. (ADR 593, 698)
- **C-029** Agent configuration: `agentic/rules/python-library.md` lists the ten items of ADR lines 678 to 689, wired in `grimoire.toml` `[rules]`; bundle-covered `agent-config/` rules, `agent-config/architecture.md` and `.claude/artifacts/` are gone; `AGENTS.md` keeps these headings: What this is, Public API, Toolchain bootstrap, Build & dev commands, Distribution, Docs, Stability, Rule catalog, Core principles. It names no deleted symbol (`Project`, `DistSource`, `HostEnv`, `sdk-design`, walking skeleton). (ADR 675 to 691, 823)
- **C-030** Residue absence: the two greps of ADR lines 858 to 865 print nothing, and only listed exceptions, respectively. (ADR 845 to 867)
- **C-031** Env compose fixture. Per case, `tests/fixtures/envmodel/cases.json` holds the `ocx --format json env` rows, the base environment and the `ocx exec -- env` result. The tested binding produced them. `PROVENANCE` names the binding and the capture script. (ADR 532)
- **C-032** Slug fixture. `tests/fixtures/slug/pairs.json` holds the two upstream `to_slug` pairs. It adds pairs of its own: empty string, `é`, `localhost:5000`, `ghcr.io`. `PROVENANCE` names the upstream file and commit and marks the added pairs. (ADR 533, 879)

## User-Experience Scenarios

| ID | Action | Expected outcome | Error cases |
|---|---|---|---|
| S-001 | A caller runs `Ocx.discover().about()` with `ocx` 0.7.0 on `PATH`. | A `types.About` report; one `version` call for the client lineage. | No binary: `BinaryNotFoundError` naming `OCX_BINARY_PIN` and `PATH`. Spawn fault: `SpawnError` with the `OSError` as cause. |
| S-002 | A caller points `Ocx` at `ocx` 0.6.8 and calls any command. | `ContractMismatchError` or `UnsupportedBinaryError` before the command spawns. | None beyond the refusal; the message names the found and expected versions. |
| S-003 | A caller with no `ocx` runs `bootstrap.ensure(Options())`. | Download over https, sha256 verified, installed under the cache, `Found` with `source=DOWNLOAD`; a second call returns `source=CACHE`. | http URL: `InsecureUrlError`. Digest mismatch: `ChecksumMismatchError`, nothing installed. No row: `ManifestError`. |
| S-004 | A caller applies `Session().secret(env.OCX_AUTH_REGISTRY_TOKEN.fill(registry_slug("ghcr.io")), tok)`. | The child sees the variable; `repr` of the session and the applied `Ocx` show `<redacted>`. | A `str` name fails the type check (C-028). |
| S-005 | A caller wraps a call in `retry.run(RetryPolicy(), call)`. | A retryable document or exit 75 is retried up to three calls; a mutating command is not retried unless `mutating=True`. | The last error is re-raised unchanged; cancel during a wait raises `CallCancelledError`. |
| S-006 | A maintainer hand-edits a file under `src/ocx_sdk/_generated/`. | `task sdkgen:check` prints a `differs` line and exits 1; `task sdkgen:digest-check` exits 1. | None. |
| S-007 | CI runs `task ci:lint` while the record is a git commit. | `sdkgen:check`, `sdkgen:corpus-check` and `sdkgen:additive-proof` each print one `SKIPPED` line; `sdkgen:digest-check` runs and passes. | A tree that does not match the digest fails the job. |
| S-008 | A caller composes `ocx env` rows over a base with `envmodel.compose`. | The dict equals what `ocx exec -- env` gives the child. | Unknown kind or separator conflict: `ComposeError` naming the key. |

## Interface changes

The public API of `ocx-sdk` is replaced as a whole. The full rename table is ADR lines 541 to 555 and is not repeated here.

::::interface-change[ocx_sdk public API, 0.3.0]{#ic-public-api surface=python-api kind=changed compat=breaking}
| Surface | Before | After |
|---|---|---|
| Client | `Ocx`, `Project`, namespaces, keyword arguments | generated `Ocx`, one `<Path>Args` object per command |
| Results | hand result classes | generated reports in `ocx_sdk.types` |
| Errors | hand `OcxError` tree | generated tree keyed by exit code and detail slug |
| Config | `HostEnv`, `OcxConfig` | `session.Session` over `ocx_sdk.env` names |
| Provision | `bootstrap.ensure(version=...)` | `bootstrap.discover(Options)`, `bootstrap.ensure(Options)` returning `Found` |

:::example[Run a command]{#ex-api-after mode=pseudo side=after shape=code}
```pseudo
ocx = bootstrap.ensure(bootstrap.Options()).into_ocx()
ocx = Session().var(env.OCX_OFFLINE, "1").apply(ocx)
report = retry.run(RetryPolicy(), lambda: ocx.about())
# report is types.About; a refusal raises ContractMismatchError
```
:::

:::example[Run a command before]{#ex-api-before mode=pseudo side=before shape=code}
```pseudo
ocx = Ocx(bootstrap.ensure(version="<pinned>"))
info = ocx.about()
# info is a hand result class
```
:::
::::

:::evidence[Root surface is the documented list]{#ev-root level=contract source=planned result=not-run covers=ic-public-api step=P12.1}
Test: test_root_all_is_hand_modules_plus_generated
Step P12.1 writes it.
:::

:::evidence[Older binary refused before spawn]{#ev-refuse level=real-env source=planned result=not-run covers=ic-public-api step=P13.2}
Test: test_older_binding_is_refused_before_any_command
Step P13.2 writes it.
:::

::::interface-change[task targets]{#ic-tasks surface=task-cli kind=added compat=compatible}
| Target | Job |
|---|---|
| `sdkgen:generate`, `sdkgen:check`, `sdkgen:digest-check`, `sdkgen:repin`, `sdkgen:corpus-check`, `sdkgen:additive-proof` | generator record and regenerate-and-diff |
| `family:check`, `api:check`, `scripts:test`, `scripts:records` | family clauses and records |
| `test:unit`, `test:conformance`, `test:bootstrap`, `test:integration`, `test:integration-free`, `test:binary` | test tiers |

:::example[Hand edit caught]{#ex-task-check mode=pseudo shape=cli}
```console
$ ocx exec -- task sdkgen:check
sdkgen: differs commands.py
```
:::
::::

:::evidence[Regenerate and diff names a changed file]{#ev-check level=unit source=planned result=not-run covers=ic-tasks step=P1.1}
Test: test_check_reports_a_changed_file
Step P1.1 writes it.
:::

:::not-verified{#nv-1}
- No Python emit has run; the generated shapes are the ADR's sketch until P6.2.
- `griffe` handling of keyword-only dataclass fields and of `__all__ +=` is unconfirmed until P12.3 runs it on the full API.
- The Windows Job Object window under `subprocess.Popen` is unmeasured; the deep tier in I.4 is the first run.
- The 0.7.0 canary's handshake against the generated contract tables is unchecked until P13.1.
:::

## Parallelization

| Pipeline | Scope | Expected Files | Wave | Depends on | Marks | Status |
|----------|-------|----------------|------|------------|-------|--------|
| P1 | Generator gate scripts. Covers C-003, C-004, C-005, C-006, S-006, S-007 | `scripts/sdkgen_check.py`, `scripts/corpus_check.py`, `scripts/version_records.py`, `scripts/binding_plan.py`, `scripts/run_bindings.py`, `scripts/tests/test_sdkgen_check.py`, `scripts/tests/test_corpus_check.py`, `scripts/tests/test_version_records.py`, `scripts/tests/test_binding_plan.py`, `scripts/tests/test_run_bindings.py` | 1 | none | review | merged |
| P2 | Family and API gate scripts. Covers C-007, C-008, C-009 | `scripts/family_check.py`, `scripts/api_check.py`, `scripts/additive_contract.py`, `scripts/tests/test_family_check.py`, `scripts/tests/test_api_check.py`, `scripts/tests/test_additive_contract.py` | 1 | none | review | merged |
| P3 | Task graph. Covers C-010, S-007 | `taskfile.yml`, `taskfiles/sdkgen.taskfile.yml`, `taskfiles/test.taskfile.yml`, `taskfiles/family.taskfile.yml`, `taskfiles/scripts.taskfile.yml`, `scripts/tests/test_taskfile.py` | 1 | none | review | merged |
| P4 | Carve-out and parity fixtures. Covers C-031, C-032, C-026 | `tests/fixtures/slug/*`, `tests/fixtures/envmodel/*`, `tests/fixtures/www-setup-knobs.toml`, `tests/fixtures/www-setup-knobs.PROVENANCE`, `scripts/capture_env_cases.py` | 1 | none | review | merged |
| P5 | Provision internals, stdlib only. Covers C-020, C-021, C-022, C-023, S-003 | `src/ocx_sdk/_provision/*`, `tests/bootstrap/conftest.py`, `tests/bootstrap/test_options.py`, `tests/bootstrap/test_manifest.py`, `tests/bootstrap/test_http.py`, `tests/bootstrap/test_archive.py`, `tests/bootstrap/test_cache.py` | 1 | none | hard, review | merged |
| P6 | Generated layer, its record and vendored inputs, facades. Covers C-001, C-011, C-012, C-015, S-006 | `pyproject.toml`, `src/ocx_sdk/_generated/*`, `src/ocx_sdk/types.py`, `src/ocx_sdk/env.py`, `src/ocx_sdk/contract.py`, `tests/conformance/PROVENANCE`, `tests/conformance/README.md`, `tests/conformance/spawn/*`, `tests/conformance/captured_*/*`, `tests/conformance/synthetic_*/*`, `tests/fixtures/contract/*` | 2 | P1 | review | merged |
| P7 | Conformance tier. Covers C-013, C-014 | `tests/conformance/conftest.py`, `tests/conformance/_corpus.py`, `tests/conformance/test_provenance.py`, `tests/conformance/test_decode.py`, `tests/conformance/test_spawn.py` | 3 | P6 | review | merged |
| P8 | Session and the slug carve-out. Covers C-017, S-004 | `src/ocx_sdk/session.py`, `tests/unit/test_session.py`, `tests/unit/test_registry_slug.py` | 3 | P6, P4 | review | merged |
| P9 | Retry. Covers C-018, S-005 | `src/ocx_sdk/retry.py`, `tests/unit/test_retry.py` | 3 | P6 | review | merged |
| P10 | Env merge carve-out. Covers C-019, S-008 | `src/ocx_sdk/envmodel.py`, `tests/unit/test_envmodel.py` | 3 | P6, P4 | review | merged |
| P11 | Public bootstrap. Covers C-024, C-026, S-003 | `src/ocx_sdk/bootstrap.py`, `tests/bootstrap/test_discover.py`, `tests/bootstrap/test_ensure.py`, `tests/bootstrap/test_found.py`, `tests/bootstrap/test_parity.py`, `tests/bootstrap/_fakes.py` | 3 | P5, P6, P4 | hard, review | merged |
| P12 | Root surface, two surfaces, wheel, typing negatives, first griffe run. Covers C-016, C-025, C-028, C-008, C-009, S-001 | `src/ocx_sdk/__init__.py`, `tests/unit/test_root.py`, `tests/unit/test_surfaces.py`, `tests/unit/test_wheel.py`, `tests/typing/negatives.py` | 4 | P8, P9, P10, P11, P2, P3 | review | merged |
| P13 | Integration tier per binding. Covers C-027, S-001, S-002 | `tests/integration/conftest.py`, `tests/integration/test_accept.py`, `tests/integration/test_refuse.py`, `tests/integration/test_roundtrip.py` | 5 | P12, P1, P3 | review | merged |
| P14 | Agent configuration. Covers C-029 | `agentic/rules/python-library.md`, `grimoire.toml`, `grimoire.lock`, `agent-config/*`, `agent-config/commit/*`, `.claude/rules/*`, `.claude/artifacts/*`, `.opencode/*`, `AGENTS.md`, `.agents/memory/hex.md` | 6 | P13, P2, P7 | review | merged |

```mermaid
graph TD
    accTitle: Pipeline waves of the Python SDK rebuild
    accDescr: The contract wave and wave 1 need no generator. P6 needs the generator through SDKGEN_SOURCE; every later pipeline needs only P6's committed tree.
    CW[Contract wave: the frame]
    subgraph W1["Wave 1, parallel, no generator"]
        P1[P1 generator gate scripts]
        P2[P2 family and API scripts]
        P3[P3 task graph]
        P4[P4 fixtures]
        P5[P5 provision internals]
    end
    subgraph W2["Wave 2, needs the generator"]
        P6[P6 generated layer]
    end
    subgraph W3["Wave 3, parallel"]
        P7[P7 conformance]
        P8[P8 session]
        P9[P9 retry]
        P10[P10 envmodel]
        P11[P11 bootstrap]
    end
    subgraph W4["Wave 4"]
        P12[P12 root surface]
    end
    subgraph W5["Wave 5"]
        P13[P13 integration]
    end
    subgraph W6["Wave 6"]
        P14[P14 agent config]
    end
    CW --> P1
    CW --> P2
    CW --> P3
    CW --> P4
    CW --> P5
    P1 --> P6
    P6 --> P7
    P6 --> P8
    P6 --> P9
    P6 --> P10
    P6 --> P11
    P4 --> P8
    P4 --> P10
    P4 --> P11
    P5 --> P11
    P8 --> P12
    P9 --> P12
    P10 --> P12
    P11 --> P12
    P12 --> P13
    P1 --> P13
    P3 --> P13
    P2 --> P12
    P3 --> P12
    P13 --> P14
    P2 --> P14
    P7 --> P14
```

**Critical path:** P1 → P6 → P11 → P12 → P13 → P14 (bounds wall-clock time; P6 also waits on S2 of the generator plan)

**Shippable after wave:** 4: the full public API imports and passes the unit, conformance and bootstrap tiers. Waves 5 and 6 add the integration tier and the agent configuration.

**Contracts outside the table.** The contract wave owns C-002 and part of C-001 and C-030. Integration steps I.1 and I.2 own the rest of C-030.

**Generator boundary.** The contract wave and P1 to P5 need no generator and start at once, in parallel with the generator work. P6 is the only pipeline that runs the generator, through `SDKGEN_SOURCE`. P7 to P14 need only P6's committed tree. P12.3 runs the generator once more for the first real additive proof. Integration step I.1 runs it for the pin move. The local `task verify` of I.3 runs every generator gate.

**File ownership.** The table is the ownership map: no file appears in two pipelines, and `hex plan lint` enforces it. The contract wave commits its files once before any pipeline: `pyproject.toml`, `uv.lock`, `ocx.toml`, `ocx.lock`, `.gitignore`, `.gitleaks.toml`, `lychee.toml`, `README.md`, `docs/reference/api.md`, `src/ocx_sdk/__init__.py`. After that, only P6 edits `pyproject.toml` and only P12 edits `src/ocx_sdk/__init__.py`. `uv.lock`, `ocx.lock` and `grimoire.lock` are hub files: a pipeline regenerates one only inside its own step, never by hand.

**Review loop.** Every pipeline carries `review`: it lands only after a review and fix loop of at most two rounds, by the owner's rule of 2026-12-18. Open findings after round two are recorded in the review record and the run continues.

## Implementation Steps

> **Contract-first TDD:** inside each step the work is Specify (the failing test named in the step) then Implement. **Step feedback** is the only inner check: the step runs its own narrow command once. The two full gates are integration step I.3 and `/hex-finalize`.

Conventions every step follows:

- Run commands from the repository root through `ocx exec --` (or bare in an activated shell).
- Read deleted code from git when a step reuses it: `git show 8d773cd:<path>`.
- Write no contract ID, plan step ID or older `ocx` version into a tracked file outside `.agents/`. The same holds for the words legacy, formerly, previously and "no longer" (ADR lines 845 to 867).
- No hand-written stand-in for a generated name, no compatibility shim, no alias. Never edit `src/ocx_sdk/_generated/` by hand.
- Python 3.12 syntax, standard library only in `src/`, `pyright` strict and `ruff` clean.
- A step that cannot pass without changing a file it does not own returns `infeasible` and names the file.
- Every new gate or check is shown red once against a broken copy before it lands (ADR line 711). The step's commit body names the planted break.
- Test files build their own temporary trees; no pipeline adds a fixture directory under `scripts/tests/`.

### Contract wave

The frame every pipeline builds in. Hand-layer stubs are not part of it, because they would name generated types before the generator exists, which is a hand-written stand-in. Each pipeline after P6 writes its own failing tests first instead.

- [ ] **Step CW.1: apply the Existing files table and empty the package**
  - Files: delete `src/ocx_sdk/` except `py.typed`, all of `tests/`, `docker/`, `rec-home/`, root `conftest.py`, `codecov.yml`, `.agents/handover/ocx-site.md`; write `src/ocx_sdk/__init__.py`; edit `.gitleaks.toml`, `lychee.toml`, `.gitignore`, `README.md`, `docs/reference/api.md`.
  - Covers: C-001 (partial), C-030 (partial).
  - Test first: `git ls-files rec-home docker tests/acceptance tests/fixtures/cli conftest.py codecov.yml` prints paths today; after `git rm -r` of each path it must print nothing.
  - Do: `__init__.py` holds only `__version__` from `importlib.metadata` with a clear error when the distribution is absent, and `__all__ = ["__version__"]`. `.gitleaks.toml` comment loses its version number. `lychee.toml` comment names `deploy-site.yml`. `.gitignore` drops the `docker/certs` lines and adds `target/`. `README.md` drops the `codecov` mention and gains the line `Tested with ocx 0.7.0.`. `docs/reference/api.md` gains the lines `Tested ocx: 0.7.0` and `Minimum ocx: 0.7.0`. S9 owns the rest of those two pages and keeps these lines.
  - Verify: the `git ls-files` command above prints nothing; `ocx exec -- uv run python -c "import ocx_sdk; print(ocx_sdk.__version__)"` prints `0.2.0`.
  - ADR: 869 to 887, 454.
- [ ] **Step CW.2: rewrite `pyproject.toml` and the lock**
  - Files: `pyproject.toml`, `uv.lock`.
  - Covers: C-001.
  - Test first: `ocx exec -- uv run python -c "import tomllib;d=tomllib.load(open('pyproject.toml','rb'));assert d['tool']['ocx-sdk']['tested-ocx']=='0.7.0' and 'optional-dependencies' not in d['project'] and 'trustme' in str(d['dependency-groups'])"` fails today.
  - Do: everything C-001 lists except `sdkgen` and `generated-sha256`, which P6 writes. That includes the `Development Status :: 3 - Alpha` classifier and the `tests/typing` execution environment. `pyright` strict covers all of `src`; `include = ["src", "tests"]`. `ruff` covers all of `src` with no ignore for `_generated`. Drop `pytest-asyncio`, `sybil`, `asyncio_mode`. Run `ocx exec -- uv lock`.
  - Verify: the assertion command exits 0; `ocx exec -- uv lock --check` exits 0.
  - ADR: 579 to 595.
- [ ] **Step CW.3: bind the tested and the older `ocx`**
  - Files: `ocx.toml`, `ocx.lock`.
  - Covers: C-002.
  - Test first: `grep -c 'ocx.sh/ocx/cli' ocx.toml` prints `0` today.
  - Do: add the two `[group.test.tools]` entries of C-002, then `ocx lock`. No `sdkgen` binding while the record is a git commit.
  - Verify: `grep -c 'ocx.sh/ocx/cli' ocx.toml` prints `2`; `ocx exec -- task lock:check` exits 0; `ocx pull -g test` exits 0.
  - ADR: 567 to 577.

Check: `ocx exec -- uv run python -c "import ocx_sdk"` exits 0 and `ocx exec -- task lock:check` exits 0.

### Pipeline steps

#### P1: generator gate scripts (no generator needed)

Port from `../ocx-sdk-rust/scripts/` by job. Swap the `Cargo.toml` reader for `pyproject.toml` `[tool.ocx-sdk]`. Every script is stdlib only and runs under `python3`; its tests use `unittest` with an injected runner, as the Rust tests do.

- [ ] **Step P1.1: `sdkgen_check.py`**
  - Files: `scripts/sdkgen_check.py`, `scripts/tests/test_sdkgen_check.py`.
  - Covers: C-003, S-006, S-007.
  - Test first: tests `test_parse_record_accepts_git_and_oci_forms`, `test_parse_record_rejects_other_forms`, `test_check_reports_a_changed_file`, `test_check_reports_missing_and_extra_files`, `test_digest_detects_a_hand_edit`, `test_digest_ignores_pycache`, `test_ci_git_record_check_prints_skipped_and_exits_zero`, `test_oci_record_requires_matching_lock_digests`, `test_repin_rewrites_record_and_both_provenance_lines`, `test_sdkgen_source_overrides_the_record`. They fail with an import error first.
  - Do: port `../ocx-sdk-rust/scripts/sdkgen_check.py` (147 lines). Set `GENERATED = src/ocx_sdk/_generated` and `--lang python`. Add a `pyproject.toml` reader and writer that rewrites only the two record lines. Add the `digest` and `repin` subcommands and the CI skip. A git record builds into `target/sdkgen` with `cargo install --git`.
  - Verify: `python3 -m unittest discover -s scripts/tests -p 'test_sdkgen_check.py'` prints `OK`.
  - ADR: 589, 603 to 606, 626 to 628, 634.
- [ ] **Step P1.2: `corpus_check.py`**
  - Files: `scripts/corpus_check.py`, `scripts/tests/test_corpus_check.py`.
  - Covers: C-004.
  - Test first: `test_provenance_lists_exactly_the_files_on_disk`, `test_a_changed_file_fails_its_digest`, `test_commit_must_be_forty_hex`, `test_source_comparison_reports_a_byte_difference`, `test_sdkgen_corpus_env_is_the_reference_when_set`, `test_ci_git_record_skips_the_source_comparison_only`.
  - Do: port `../ocx-sdk-rust/scripts/corpus_check.py` (154 lines); check both vendored dirs; git source is `crates/ocx_schema/contract/conformance` and `crates/ocx_schema/tests/golden/` at the commit.
  - Verify: `python3 -m unittest discover -s scripts/tests -p 'test_corpus_check.py'` prints `OK`.
  - ADR: 607, 635.
- [ ] **Step P1.3: `version_records.py` and `binding_plan.py`**
  - Files: `scripts/version_records.py`, `scripts/binding_plan.py`, `scripts/tests/test_version_records.py`, `scripts/tests/test_binding_plan.py`.
  - Covers: C-005, C-006.
  - Test first: `test_records_agree_passes`, `test_tested_version_mismatch_in_readme_fails`, `test_bootstrap_constant_mismatch_fails`, `test_provenance_generator_must_equal_record`, `test_binding_with_tested_core_is_accept`, `test_older_binding_is_refuse`, `test_no_binding_exits_one`. Each builds a temp tree.
  - Do: port both Rust scripts. `TESTED_OCX` is read with a regex from `src/ocx_sdk/bootstrap.py`.
  - Verify: `python3 -m unittest discover -s scripts/tests -p 'test_[vb]*.py'` prints `OK`.
  - ADR: 611, 636 to 637.
- [ ] **Step P1.4: `run_bindings.py`**
  - Files: `scripts/run_bindings.py`, `scripts/tests/test_run_bindings.py`.
  - Covers: C-006.
  - Test first: `test_each_binding_runs_pytest_with_the_three_variables`, `test_accept_prepends_path_and_sets_the_pin`, `test_registry_free_deselects_registry_tests`, `test_any_failed_binding_exits_one`, `test_no_tests_selected_is_a_failure`.
  - Do: port the Rust shape; resolve each binary with `task test:binary BINDING=<n>`; run `uv run pytest tests/integration --junitxml target/reports/junit/integration-<binding>.xml`; pytest exit 5 counts as a failure.
  - Verify: `python3 -m unittest discover -s scripts/tests -p 'test_run_bindings.py'` prints `OK`.
  - ADR: 615, 638.

#### P2: family and API gate scripts (no generator needed)

- [ ] **Step P2.1: `family_check.py`**
  - Files: `scripts/family_check.py`, `scripts/tests/test_family_check.py`.
  - Covers: C-007.
  - Test first: one test per rule of C-007, each planting a violation in a temp tree, plus `test_clean_tree_passes` and `test_generated_tree_is_exempt_from_process_and_message_rules`.
  - Do: parse with `ast`, not regex, for imports, attribute reads and calls; read `pyproject.toml` with `tomllib`; the carve-out list is exactly `envmodel.compose` and `session.registry_slug`.
  - Verify: `python3 -m unittest discover -s scripts/tests -p 'test_family_check.py'` prints `OK`.
  - ADR: 609, 645 to 652.
- [ ] **Step P2.2: `api_check.py`**
  - Files: `scripts/api_check.py`, `scripts/tests/test_api_check.py`.
  - Covers: C-008.
  - Test first: `test_no_tag_with_generated_tree_prints_skipped`, `test_newest_qualifying_tag_is_the_baseline`, `test_break_passes_when_minor_increased`, `test_break_fails_within_the_same_minor`, `test_griffe_missing_names_the_install_command`.
  - Do: tag selection by `git tag --list 'v*'` and `git cat-file -e <tag>:src/ocx_sdk/_generated`; run `uv run griffe check ocx_sdk -s src -a <tag>`; inject the runner for tests.
  - Verify: `python3 -m unittest discover -s scripts/tests -p 'test_api_check.py'` prints `OK`; `ocx exec -- uv run python scripts/api_check.py` prints `api-check: SKIPPED` and exits 0.
  - ADR: 610, 640.
- [ ] **Step P2.3: `additive_contract.py`**
  - Files: `scripts/additive_contract.py`, `scripts/tests/test_additive_contract.py`.
  - Covers: C-009.
  - Test first: `test_additive_contract_adds_an_optional_flag_and_field`, `test_negative_contract_adds_a_required_positional`, `test_additive_case_must_be_green`, `test_negative_case_must_be_red`, `test_ci_git_record_prints_skipped`.
  - Do: port the contract mutation of `../ocx-sdk-rust/scripts/additive_contract.py` (lines 46 to 67) unchanged; replace `cargo semver-checks` with `griffe check` between the committed tree and the regenerated copy; carry its own short generator call (`SDKGEN_SOURCE`, or `ocx package exec` of an OCI record) and import nothing from P1's scripts.
  - Verify: `python3 -m unittest discover -s scripts/tests -p 'test_additive_contract.py'` prints `OK`. The real run waits for I.3.
  - ADR: 608, 641.

#### P3: task graph (no generator needed)

- [ ] **Step P3.1: namespaces `sdkgen`, `family`, `scripts`, `api`**
  - Files: `taskfiles/sdkgen.taskfile.yml`, `taskfiles/family.taskfile.yml`, `taskfiles/scripts.taskfile.yml`, `taskfile.yml`, `scripts/tests/test_taskfile.py`.
  - Covers: C-010.
  - Test first: `scripts/tests/test_taskfile.py` gets `test_sdkgen_family_scripts_and_api_targets_exist`, which runs `task --list-all --json` and asserts the `sdkgen:*`, `family:check`, `api:check`, `scripts:*` names. It fails today.
  - Do: one task per script call as ADR lines 603 to 611 say; `PYTHON` is `python` on Windows and `python3` elsewhere; `scripts:test` is `{{.PYTHON}} -m unittest discover -s scripts/tests -p 'test_*.py'`; `sdkgen:repin` takes `SHA` or `IMAGE`.
  - Verify: `ocx exec -- python3 -m unittest discover -s scripts/tests -p 'test_taskfile.py'` prints `OK`.
  - ADR: 601 to 611.
- [ ] **Step P3.2: namespace `test`**
  - Files: `taskfiles/test.taskfile.yml`, `taskfile.yml`, `scripts/tests/test_taskfile.py`.
  - Covers: C-010.
  - Test first: add `test_test_targets_exist` for the six `test:*` names. Add `test_integration_task_pins_the_registry`, which reads `taskfiles/test.taskfile.yml` as text. It asserts the registry digest, `OCX_SDK_TEST_REGISTRY`, `OCX_INSECURE_REGISTRIES` and a `docker rm -f` exit trap.
  - Do: copy `../ocx-sdk-rust/taskfiles/test.taskfile.yml` lines 4 to 28 and 62 to 107 for `binary` and `integration`, container name `ocx-sdk-python-test-registry-$$`. `unit` runs `coverage run -p -m pytest tests/unit`; `bootstrap` runs `coverage run -p -m pytest tests/bootstrap`; `conformance` runs `pytest tests/conformance`. JUnit goes to `target/reports/junit/`.
  - Verify: `ocx exec -- python3 -m unittest discover -s scripts/tests -p 'test_taskfile.py'` prints `OK`; `ocx exec -- task --dry test:integration` exits 0.
  - ADR: 612 to 616.
- [ ] **Step P3.3: `ci:*`, `types`, `verify` composition**
  - Files: `taskfile.yml`, `scripts/tests/test_taskfile.py`.
  - Covers: C-010, S-007.
  - Test first: `test_ci_composition` asserts that `task --dry ci:lint` names each sub-task of ADR line 620 in order. Likewise `ci:test` for line 621 without `docs:capture-check`, `ci:deep` for line 623, `verify` for line 624. `test_types_runs_three_platforms` asserts the three `--pythonplatform` values in `taskfile.yml`.
  - Do: `types` runs `uv run pyright --pythonplatform {Linux,Windows,Darwin}` in three commands; `cov:report` runs `coverage combine` then `coverage report`; drop `test:contract`, `test:acceptance`, `deep:linux`; `ci:deep` runs unit, conformance and bootstrap per `PY_VERSIONS`, then `test:integration-free`. S9 adds `docs:capture-check` and the docs targets.
  - Verify: `ocx exec -- python3 -m unittest discover -s scripts/tests -p 'test_taskfile.py'` prints `OK`; `ocx exec -- task workflows:lint` exits 0.
  - ADR: 617 to 628, 656 to 657.

#### P4: carve-out and parity fixtures (no generator needed)

- [ ] **Step P4.1: slug pair fixture**
  - Files: `tests/fixtures/slug/pairs.json`, `tests/fixtures/slug/PROVENANCE`.
  - Covers: C-032.
  - Test first: `python3 -c "import json;p=json.load(open('tests/fixtures/slug/pairs.json'));assert {'hello world','foo-bar.baz'}<=set(p['upstream'])"` fails today.
  - Do: `upstream` holds the pairs pinned at `../ocx/crates/ocx_util/src/string_ext.rs` (tests near line 86); `added` holds `""`, `"é"`, `"localhost:5000"`, `"ghcr.io"` with outputs per the regex `[^a-zA-Z0-9]` to `_`. PROVENANCE names the upstream file, the `../ocx` commit and the sha256 of `pairs.json`.
  - Verify: the assertion exits 0.
  - ADR: 533, 879.
- [ ] **Step P4.2: knob list**
  - Files: `tests/fixtures/www-setup-knobs.toml`, `tests/fixtures/www-setup-knobs.PROVENANCE`.
  - Covers: C-026.
  - Test first: `python3 -c "import tomllib;k=tomllib.load(open('tests/fixtures/www-setup-knobs.toml','rb'))['knob'];assert len(k)==39 and {x['class'] for x in k}=={'honoured','ignored','session'}"` fails today.
  - Do: copy `../ocx-sdk-rust/tests/fixtures/www-setup-knobs.toml`; rewrite each `note` for this SDK (`Options` fields, `urllib`); keep names, origins and classes. PROVENANCE names the source file and commit.
  - Verify: the assertion exits 0.
  - ADR: 669, 704.
- [ ] **Step P4.3: env compose capture script**
  - Files: `scripts/capture_env_cases.py`.
  - Covers: C-031.
  - Needs: docker and the `ocx` binding of CW.3. No generator.
  - Test first: `ocx exec -- python3 scripts/capture_env_cases.py --dry-run` fails today (no script); after, it prints the case plan and exits 0.
  - Do: start `registry@sha256:a3d8aaa63ed8681a604f1dea0aa03f100d5895b6a58ace528858a7b332415373` on a free local port, export `OCX_INSECURE_REGISTRIES`. For each case, write `metadata.json` with an `env` section in the shape `../ocx/crates/ocx_schema` defines for `ModifierKind`. Then run `ocx package create`, `ocx package push` and `ocx package pull`, as `../ocx-sdk-rust/tests/integration/roundtrip.rs` lines 27 to 53 do. Cases: each kind alone, two packages on one key per kind, a list separator, a `default` after a `constant`. Record `ocx --format json env` rows and `ocx exec -- env` output over a fixed base; check `ocx env --help` of the binding for the target form. Header comment: `shortcut: capture is manual, rerun it when the tested binding moves`.
  - Verify: `--dry-run` exits 0 and lists at least six cases.
  - ADR: 532.
- [ ] **Step P4.4: captured env compose fixture**
  - Files: `tests/fixtures/envmodel/cases.json`, `tests/fixtures/envmodel/PROVENANCE`.
  - Covers: C-031.
  - Needs: docker and the `ocx` binding of CW.3.
  - Test first: `python3 -c "import json;c=json.load(open('tests/fixtures/envmodel/cases.json'));assert {r['kind'] for x in c['cases'] for r in x['rows']}=={'path','constant','list'} and any(x.get('declares_default') for x in c['cases'])"` fails today.
  - Do: run `ocx exec -- python3 scripts/capture_env_cases.py`; PROVENANCE names the binding ref, the script and the sha256 of `cases.json`.
  - Verify: the assertion exits 0; a second capture run leaves `git diff --stat tests/fixtures/envmodel` empty.
  - ADR: 532.

#### P5: provision internals (no generator needed, mark `hard`)

Every module is stdlib only and imports no generated name. Reuse the deleted `_bootstrap.py` and `_dist.py` through `git show 8d773cd:src/ocx_sdk/<file>`: hashing, single-member extraction, `_HttpsOnlyRedirectHandler`, directory checks. Rust test names in `../ocx-sdk-rust/src/bootstrap/tests_local.rs` and `tests_net.rs` are the checklist; port each name to `snake_case` pytest.

- [ ] **Step P5.1: errors, options, target**
  - Files: `src/ocx_sdk/_provision/__init__.py`, `src/ocx_sdk/_provision/errors.py`, `src/ocx_sdk/_provision/options.py`, `src/ocx_sdk/_provision/target.py`, `tests/bootstrap/test_options.py`.
  - Covers: C-020.
  - Test first: `test_explicit_field_beats_the_variable`, `test_variable_beats_the_default`, `test_empty_variable_is_unset`, `test_last_snapshot_entry_wins`, `test_force_truthy_set_is_exact`, `test_none_environment_snapshots_os_environ_once`, `test_ignored_knobs_change_nothing`, `test_repr_lists_variable_names_only`, `test_target_table_matches_the_release_targets`, `test_unsupported_platform_is_a_manifest_error`.
  - Do: the error tree of ADR lines 438 to 442 with the mapping of Key Decisions; `Channel` and `Options` of ADR lines 417 to 429; the target table of `../ocx-sdk-rust/src/bootstrap/target.rs`.
  - Verify: `ocx exec -- uv run pytest tests/bootstrap/test_options.py -q` passes.
  - ADR: 417 to 442, 518.
- [ ] **Step P5.2: manifest**
  - Files: `src/ocx_sdk/_provision/manifest.py`, `tests/bootstrap/test_manifest.py`.
  - Covers: C-021.
  - Test first: the C-019 manifest names of the Rust map: `test_fetch_row_selects_the_row_of_the_version_and_target`, `test_gnullvm_falls_back_to_msvc`, `test_missing_row_is_a_manifest_error`, `test_mirror_rewrites_the_url`, `test_latest_sentinels_select_each_channels_newest_row`, `test_unsupported_filename_is_an_archive_error`, `test_manifest_over_one_mebibyte_is_refused`, `test_digest_named_snapshot_must_hash_to_its_name`, `test_http_row_url_is_refused`.
  - Do: pure parsing and selection over bytes; no network here.
  - Verify: `ocx exec -- uv run pytest tests/bootstrap/test_manifest.py -q` passes.
  - ADR: 511 to 514.
- [ ] **Step P5.3: https client, CA bundle, retries, caps**
  - Files: `src/ocx_sdk/_provision/http.py`, `tests/bootstrap/conftest.py`, `tests/bootstrap/test_http.py`.
  - Covers: C-021, S-003.
  - Test first: `conftest.py` gives a `trustme` CA per session and a threaded TLS `http.server` with ok, status, redirect and stall routes. Tests: `test_http_url_fails_before_any_connection`, `test_redirect_to_http_is_refused`, `test_url_with_credentials_is_refused_and_never_echoed`, `test_ca_bundle_replaces_the_trust_store`, `test_missing_or_non_pem_ca_bundle_has_its_own_error`, `test_server_errors_are_retried_three_times`, `test_client_error_other_than_408_and_429_is_not_retried`, `test_archive_over_the_cap_is_refused_after_one_request`, `test_every_request_has_a_timeout`.
  - Do: `urllib.request` with an explicit `ssl` context, `ProxyHandler({})` for now, the https-only redirect handler, waits 1 s then 2 s through an injectable sleep.
  - Verify: `ocx exec -- uv run pytest tests/bootstrap/test_http.py -q` passes.
  - ADR: 512, 514.
- [ ] **Step P5.4: proxy from the snapshot**
  - Files: `src/ocx_sdk/_provision/http.py`, `tests/bootstrap/conftest.py`, `tests/bootstrap/test_http.py`.
  - Covers: C-021.
  - Test first: `conftest.py` adds a CONNECT proxy fixture. Tests: `test_https_proxy_routes_through_the_proxy`, `test_lower_case_proxy_wins_and_https_beats_all`, `test_all_proxy_applies_when_https_proxy_is_unset`, `test_http_proxy_is_not_read`, `test_no_proxy_suffixes_and_star`, `test_socks_proxy_is_refused_naming_the_variable`, `test_unparsable_proxy_is_reported_without_credentials`.
  - Do: build the `ProxyHandler` from the snapshot only, never from `os.environ`; apply `NO_PROXY` by hand on label boundaries.
  - Verify: `ocx exec -- uv run pytest tests/bootstrap/test_http.py -q` passes.
  - ADR: 512.
- [ ] **Step P5.5: archive**
  - Files: `src/ocx_sdk/_provision/archive.py`, `tests/bootstrap/test_archive.py`.
  - Covers: C-022.
  - Test first: `test_single_ocx_member_is_written_with_mode_0755`, `test_symlinks_and_other_members_are_ignored`, `test_no_regular_ocx_member_is_an_archive_error`, `test_two_matching_members_is_an_archive_error`, `test_member_past_the_cap_is_refused`, `test_zip_member_is_ocx_exe`, `test_extractall_is_never_called`.
  - Do: archives are built in the test with `tarfile` and `zipfile`; the cap is a parameter so the test uses a small one.
  - Verify: `ocx exec -- uv run pytest tests/bootstrap/test_archive.py -q` passes.
  - ADR: 513.
- [ ] **Step P5.6: cache and install**
  - Files: `src/ocx_sdk/_provision/cache.py`, `tests/bootstrap/test_cache.py`.
  - Covers: C-023, S-003.
  - Test first: every C-021 and C-041 test of `../ocx-sdk-rust/src/bootstrap/tests_local.rs` that needs neither `discover` nor `ensure`, ported by name. They include `test_version_with_a_path_character_is_refused`, `test_install_lands_binary_and_source_json_in_one_directory`, `test_source_json_records_the_url_without_userinfo_or_query`, `test_entry_whose_binary_differs_from_source_json_is_dropped`, `test_symlinked_sdk_directory_is_refused`, `test_group_or_world_writable_sdk_directory_is_refused`, `test_lost_race_reuses_the_winner`, `test_lost_race_to_a_broken_winner_replaces_it`, `test_failing_validation_leaves_no_staging_directory`, `test_leftovers_older_than_an_hour_are_swept`, `test_eight_threads_installing_leave_one_directory`, `test_cache_root_follows_the_platform_rules`.
  - Do: validation of a staged binary is a callback argument, so this module never spawns. POSIX permission checks sit under `if sys.platform != "win32":`; Windows-only code sits under `if sys.platform == "win32":` and is excluded from coverage per C-001.
  - Verify: `ocx exec -- uv run pytest tests/bootstrap -q` passes; `ocx exec -- uv run coverage run -m pytest tests/bootstrap -q && ocx exec -- uv run coverage report --include='src/ocx_sdk/_provision/*' --fail-under=100` exits 0.
  - ADR: 515 to 517, 519.

#### P6: generated layer (needs the generator)

Needs S2 of `.agents/plans/plan_sdkgen_python_backend.md` committed in its `../ocx` worktree. `SDKGEN_SOURCE` is that worktree's absolute path.

- [ ] **Step P6.1: record and vendored inputs**
  - Files: `pyproject.toml`, `tests/conformance/PROVENANCE`, `tests/conformance/README.md`, `tests/conformance/spawn/*`, `tests/conformance/captured_*/*`, `tests/conformance/synthetic_*/*`, `tests/fixtures/contract/*`.
  - Covers: C-001, C-012.
  - Test first: `python3 scripts/corpus_check.py` exits 1 today (no vendored corpus).
  - Do: set `sdkgen = "git+https://github.com/ocx-sh/ocx@$(git -C $SDKGEN_SOURCE rev-parse HEAD)"`; byte-copy `crates/ocx_schema/contract/conformance/` and `crates/ocx_schema/tests/golden/{reports,errors,cli}.json` from `SDKGEN_SOURCE`; write both PROVENANCE files in the format of `../ocx-sdk-rust/tests/conformance/PROVENANCE`, `generator:` equal to the record. Check that every top-level entry of `tests/conformance/` matches one of P6's globs; a new upstream name returns `infeasible` for a plan edit.
  - Verify: `SDKGEN_SOURCE=<worktree> python3 scripts/corpus_check.py` prints `corpus-check: N vendored files match` and exits 0.
  - ADR: 583 to 589, 634 to 635.
- [ ] **Step P6.2: first generation and digest**
  - Files: `src/ocx_sdk/_generated/*`, `pyproject.toml`.
  - Covers: C-011, S-006.
  - Test first: `python3 scripts/sdkgen_check.py digest` exits 1 today (no tree, no digest).
  - Do: `SDKGEN_SOURCE=<worktree> python3 scripts/sdkgen_check.py generate`. Commit the tree untouched.
  - Verify: `SDKGEN_SOURCE=<worktree> python3 scripts/sdkgen_check.py check` exits 0; `python3 scripts/sdkgen_check.py digest` exits 0; after a planted one-byte edit in `commands.py`, both exit 1, then `git checkout` the file.
  - ADR: 206 to 207, 247 to 285, 603 to 605.
- [ ] **Step P6.3: lint, format, types and import time on the generated tree**
  - Files: `pyproject.toml` (only if the bounded fallback fires).
  - Covers: C-011.
  - Test first: none new; the gates are the checks.
  - Do: run `ruff format --check`, `ruff check`, and `pyright` with each `--pythonplatform` over `src/ocx_sdk/_generated`. A `ruff` failure that S2's three attempts did not fix gets the per-file ignores `D` and `RUF022` and a format exclude. ADR line 272 bounds this fallback. A `pyright` failure has no fallback: report it as a generator defect to the generator plan and stop this pipeline. Measure `python -X importtime -c "import ocx_sdk._generated.types"` and put the cumulative figure in the commit body.
  - Verify: `ocx exec -- uv run ruff check src/ocx_sdk/_generated && ocx exec -- uv run ruff format --check src/ocx_sdk/_generated` exit 0; `ocx exec -- uv run pyright --pythonplatform Windows src/ocx_sdk/_generated` reports `0 errors`, and the same for Linux and Darwin.
  - ADR: 109, 268 to 272.
- [ ] **Step P6.4: facades**
  - Files: `src/ocx_sdk/types.py`, `src/ocx_sdk/env.py`, `src/ocx_sdk/contract.py`.
  - Covers: C-015.
  - Test first: `ocx exec -- uv run python -c "import ocx_sdk.types as t, ocx_sdk._generated.types as g; assert t.__all__ == g.__all__"` fails today.
  - Do: each file is the five-line shape of ADR lines 384 to 389 and nothing else.
  - Verify: the assertion exits 0 for all three facades.
  - ADR: 383 to 389.

#### P7: conformance tier

- [ ] **Step P7.1: corpus root and provenance tests**
  - Files: `tests/conformance/conftest.py`, `tests/conformance/test_provenance.py`.
  - Covers: C-012, C-013.
  - Test first: `test_provenance_names_the_commit_and_a_digest_per_file`, `test_vendored_files_match_their_provenance_digests`, `test_provenance_generator_equals_the_recorded_generator`.
  - Do: `conftest.py` resolves the corpus root as `$SDKGEN_CORPUS`, else this directory, and fails when a run selects no case. Show red once by pointing `SDKGEN_CORPUS` at a copy with one changed byte.
  - Verify: `ocx exec -- uv run pytest tests/conformance/test_provenance.py -q` passes.
  - ADR: 709.
- [ ] **Step P7.2: decode cases**
  - Files: `tests/conformance/test_decode.py`.
  - Covers: C-013.
  - Test first: one parametrized `test_case_decodes_to_its_expectation` per case directory, plus `test_case_count_meets_the_floor` with floor 35. Error documents assert the class `exit.error_class` picks and an unknown slug kept as `Unknown`.
  - Do: use only `ocx_sdk.contract.decode_root`, `ocx_sdk._generated.Raw` and the decoded object's `to_json` and `unknowns`; pointer lookup is a small RFC 6901 helper in the test file.
  - Verify: `ocx exec -- uv run pytest tests/conformance/test_decode.py -q` reports at least 36 passed.
  - ADR: 699, 701.
- [ ] **Step P7.3: spawn cases**
  - Files: `tests/conformance/test_spawn.py`.
  - Covers: C-014.
  - Test first: parametrized `test_child_environment_matches_the_case` per case, plus `test_spawn_case_count_meets_the_floor` with floor 8.
  - Do: call `child_environment` from the generated spawn module through its public export; compare sorted pairs; on Windows compare keys case-insensitively, as the corpus README says.
  - Verify: `ocx exec -- uv run pytest tests/conformance/test_spawn.py -q` reports at least 9 passed.
  - ADR: 700.

#### P8: session and the slug carve-out

- [ ] **Step P8.1: `Session`**
  - Files: `src/ocx_sdk/session.py`, `tests/unit/test_session.py`.
  - Covers: C-017, S-004.
  - Test first: every test of `../ocx-sdk-rust/src/session/tests.rs` ported by name, except the clone case, which has no Python counterpart. They include `test_apply_sets_offline_and_frozen`, `test_apply_keeps_insertion_order`, `test_later_pair_for_the_same_name_replaces_the_earlier`, `test_apply_passes_values_unchanged`, `test_apply_leaves_the_session_reusable`, `test_secret_is_hidden_in_the_session_repr`, `test_secret_is_hidden_in_the_applied_ocx_repr`, `test_repr_redacts_secret_names_written_by_var`.
  - Do: per ADR lines 391 to 398 and 521 to 526.
  - Verify: `ocx exec -- uv run pytest tests/unit/test_session.py -q` passes.
  - ADR: 391 to 398, 521 to 526.
- [ ] **Step P8.2: `registry_slug`**
  - Files: `src/ocx_sdk/session.py`, `tests/unit/test_registry_slug.py`.
  - Covers: C-017.
  - Test first: `test_every_fixture_pair_maps` over `tests/fixtures/slug/pairs.json`, `test_fill_with_the_slug_names_the_auth_variable`.
  - Do: one-for-one replacement with `re.sub(r"[^a-zA-Z0-9]", "_", s)`; this is the only slug code in the SDK.
  - Verify: `ocx exec -- uv run pytest tests/unit/test_registry_slug.py tests/unit/test_session.py -q` passes; coverage of `session.py` is 100 percent.
  - ADR: 399, 533.

#### P9: retry

- [ ] **Step P9.1: classification and policy**
  - Files: `src/ocx_sdk/retry.py`, `tests/unit/test_retry.py`.
  - Covers: C-018, S-005.
  - Test first: `test_classification_is_true_for_a_retryable_document_and_exit_75`, `test_classification_is_false_for_everything_else`, `test_classification_never_reads_the_message`, `test_timed_out_is_not_retryable`, `test_mutating_needs_opt_in`, `test_never_retries_passthrough`, `test_never_retries_an_unknown_or_empty_command`, `test_command_sets_are_inside_the_command_list`, `test_every_command_follows_its_set`, `test_policy_defaults_match_the_contract`.
  - Do: classify on the error's own `command` against `contract.COMMANDS`, `PASSTHROUGH`, `MUTATING`.
  - Verify: `ocx exec -- uv run pytest tests/unit/test_retry.py -q` passes.
  - ADR: 400 to 413, 497 to 500.
- [ ] **Step P9.2: delay, wait and `run`**
  - Files: `src/ocx_sdk/retry.py`, `tests/unit/test_retry.py`.
  - Covers: C-018, S-005.
  - Test first: `test_retries_retryable_until_success`, `test_returns_a_non_retryable_error_at_once`, `test_returns_the_last_error_unchanged`, `test_attempts_are_the_total_and_zero_counts_as_one`, `test_failed_outcome_and_raw_are_returned_not_retried`, `test_delay_without_jitter_is_the_exact_bound` (100, 200, 400, 500, 500 ms with initial 0.1 s and max 0.5 s), `test_delay_with_jitter_stays_inside_the_bound`, `test_extreme_retry_numbers_saturate`, `test_cancel_during_the_wait_ends_it_within_50_ms`.
  - Do: wait in 10 ms slices checking `cancel`, or call the injected `sleep`; cap the exponent so no `OverflowError` occurs.
  - Verify: `ocx exec -- uv run pytest tests/unit/test_retry.py -q` passes; `retry.py` coverage is 100 percent.
  - ADR: 414, 501 to 503.

#### P10: env merge carve-out

- [ ] **Step P10.1: `compose`**
  - Files: `src/ocx_sdk/envmodel.py`, `tests/unit/test_envmodel.py`.
  - Covers: C-019, S-008.
  - Test first: `test_every_captured_case_matches_ocx_exec` over `tests/fixtures/envmodel/cases.json` (rows decoded through the generated `EnvEntry`), plus `test_unknown_kind_raises_compose_error`, `test_separator_conflict_raises_compose_error`, `test_invalid_separator_raises_compose_error`. A `declares_default` case that does not equal the captured output stays an expected failure naming the case and is reported upstream.
  - Do: port the algorithm of `git show 8d773cd:src/ocx_sdk/_envmodel.py` (lines 141 to 264) onto `EnvEntry` rows; no `default` branch.
  - Verify: `ocx exec -- uv run pytest tests/unit/test_envmodel.py -q` passes; `envmodel.py` coverage is 100 percent.
  - ADR: 443 to 445, 532.

#### P11: public bootstrap (mark `hard`)

- [ ] **Step P11.1: `discover`**
  - Files: `src/ocx_sdk/bootstrap.py`, `tests/bootstrap/test_discover.py`.
  - Covers: C-024.
  - Test first: every C-016, C-018 and C-039 test of `../ocx-sdk-rust/src/bootstrap/tests_local.rs` ported by name. They include `test_prefers_the_pin_over_path_over_the_cache`, `test_cache_entries_newest_version_first`, `test_returns_an_absolute_path`, `test_bat_or_cmd_pin_is_rejected_without_a_spawn`, `test_rejected_pin_returns_at_once`, `test_rejected_path_candidate_is_skipped_for_the_cache`, `test_no_candidate_lists_each_reason`, `test_contract_mismatch_rejects_the_candidate_and_lists_each_mismatch`, `test_contract_map_with_extra_entries_is_accepted`, `test_core_version_ignores_pre_release_and_build`, `test_discover_never_opens_a_connection`. Fake candidates are small `#!/usr/bin/env python3` scripts that print a version document, POSIX only, skipped on Windows with a reason.
  - Do: `TESTED_OCX`, `Source`, `Found`, `discover`; the handshake runs through the generated `Ocx(path).handshake()`; re-export `Options`, `Channel` and the error tree from `_provision`.
  - Verify: `ocx exec -- uv run pytest tests/bootstrap/test_discover.py -q` passes.
  - ADR: 415 to 418, 436, 509 to 510.
- [ ] **Step P11.2: `ensure` and `Found.into_ocx`**
  - Files: `src/ocx_sdk/bootstrap.py`, `tests/bootstrap/test_ensure.py`, `tests/bootstrap/test_found.py`.
  - Covers: C-024, S-003.
  - Test first: `test_ensure_returns_a_discovered_binary_without_a_connection`, `test_download_version_is_explicit_then_channel_then_tested`, `test_ensure_downloads_and_caches`, `test_checksum_mismatch_installs_nothing`, `test_force_installs_beside_the_old_entry`, `test_concurrent_ensure_shares_one_install`, `test_into_ocx_reuses_the_handshake`, `test_ca_bundle_reaches_the_child_unless_the_caller_set_one`, `test_every_error_names_its_url_or_path_and_a_next_action`.
  - Do: the archive served by the P5 TLS fixture contains the fake `ocx` script; the cache install's validation callback is the handshake.
  - Verify: `ocx exec -- uv run pytest tests/bootstrap -q` passes.
  - ADR: 435, 437, 511, 519.
- [ ] **Step P11.3: parity and isolation**
  - Files: `tests/bootstrap/test_parity.py`.
  - Covers: C-026, C-025 (provision half).
  - Test first: `test_every_knob_maps_to_a_class_that_holds`, `test_every_installer_knob_is_listed`, `test_honoured_dist_url_variable_reaches_the_download`, `test_ignored_knob_changes_nothing`, `test_bootstrap_never_changes_the_process_environment_or_runs_setup`.
  - Do: the sources the parity test scans are `bootstrap.py` and `src/ocx_sdk/_provision/*.py`. Show red once by planting an ignored knob name in a temp copy of the sources.
  - Verify: `ocx exec -- uv run coverage run -m pytest tests/bootstrap -q && ocx exec -- uv run coverage report --include='src/ocx_sdk/bootstrap.py,src/ocx_sdk/_provision/*' --fail-under=100` exits 0.
  - ADR: 669, 702 to 704.

#### P12: root surface, two surfaces, wheel, typing negatives

- [ ] **Step P12.1: root re-exports**
  - Files: `src/ocx_sdk/__init__.py`, `tests/unit/test_root.py`.
  - Covers: C-016, C-015, S-001.
  - Test first: `test_root_all_is_hand_modules_plus_generated`, `test_generated_root_names_are_disjoint_from_hand_module_names`, `test_each_public_object_has_one_public_path`, `test_each_facade_all_equals_its_generated_module`, `test_version_comes_from_the_distribution`.
  - Do: import `_generated` names first, then the hand modules, as ADR lines 451 to 456 show.
  - Verify: `ocx exec -- uv run pytest tests/unit/test_root.py -q` passes.
  - ADR: 448 to 460.
- [ ] **Step P12.2: two surfaces**
  - Files: `tests/unit/test_surfaces.py`.
  - Covers: C-025.
  - Test first: `test_session_names_are_public_env_vars` (loops over `OCX_OFFLINE`, `OCX_FROZEN`, `OCX_HOME`, `OCX_IDENTITY_TOKEN`, `OCX_BINARY_PIN` and a filled `OCX_AUTH_REGISTRY_TOKEN`), `test_bootstrap_reads_only_its_variables`.
  - Do: the bootstrap half records every key `Options` resolution reads from a snapshot mapping and compares the set with the honoured knobs. Show red once with a session name outside `env.PUBLIC`.
  - Verify: `ocx exec -- uv run pytest tests/unit/test_surfaces.py -q` passes.
  - ADR: 526, 668, 702.
- [ ] **Step P12.3: wheel import and typing negatives**
  - Files: `tests/unit/test_wheel.py`, `tests/typing/negatives.py`.
  - Covers: C-016, C-028, C-008, C-009.
  - Test first: `test_import_works_from_the_built_wheel_alone` builds with `uv build --wheel` into a temp dir, installs into a fresh `uv venv` with no index, and runs `python -I -c "import ocx_sdk"`. `negatives.py` holds the three pinned negative lines of C-028 under `# pyright: strict, reportUnnecessaryTypeIgnoreComment=true`.
  - Do: `negatives.py` is not collected by pytest (no `test_` prefix). Show red once by deleting one ignore comment. Then run the first real `griffe` gates on the full API: `ocx exec -- uv run python scripts/api_check.py` and `SDKGEN_SOURCE=<worktree> ocx exec -- uv run python scripts/additive_contract.py`.
  - Verify: `ocx exec -- uv run pytest tests/unit/test_wheel.py -q` passes; `ocx exec -- task types` reports `0 errors` three times; `api_check.py` prints `api-check: SKIPPED`; `additive_contract.py` exits 0.
  - ADR: 460, 593, 698.

#### P13: integration tier per binding

- [ ] **Step P13.1: harness and accept cases**
  - Files: `tests/integration/conftest.py`, `tests/integration/test_accept.py`.
  - Covers: C-027, S-001.
  - Test first: `test_missing_variable_fails_naming_the_task`, `test_discover_runs_a_command`, `test_session_apply_sets_offline_and_frozen`, `test_session_secret_reaches_the_child_and_stays_out_of_repr`, `test_one_version_call_serves_every_copy`, `test_stdin_secret_never_reaches_argv`, `test_child_exit_is_reported`, `test_pin_wins_over_an_empty_path`, `test_missing_binary_is_a_spawn_error`.
  - Do: `conftest.py` reads `OCX_SDK_TEST_BINARY`, `OCX_SDK_TEST_EXPECT`, `OCX_SDK_TEST_CORE` and fails naming `task test:integration` when one is missing; accept-only tests skip with the reason `binding expected to be refused`.
  - Verify: `ocx exec -- task test:integration-free` reports the accept binding green and exits 0.
  - ADR: 706, 710.
- [ ] **Step P13.2: refusal and registry round trip**
  - Files: `tests/integration/test_refuse.py`, `tests/integration/test_roundtrip.py`.
  - Covers: C-027, S-002.
  - Test first: `test_older_binding_is_refused_before_any_command` parametrized over `handshake`, `about`, `index_list`, `package_pull`, `package_inspect`, asserting `ContractMismatchError` or `UnsupportedBinaryError`; `test_package_round_trips_through_the_registry` marked `registry`.
  - Do: the refusal test reads the older core version from `OCX_SDK_TEST_CORE` only, never a literal.
  - Verify: `ocx exec -- task test:integration` exits 0 with both bindings green: accept for `ocx`, refuse for `ocx-previous`.
  - ADR: 706, 657.

#### P14: agent configuration

- [ ] **Step P14.1: deviation rule**
  - Files: `agentic/rules/python-library.md`, `grimoire.toml`, `grimoire.lock`, `.claude/rules/*`, `.opencode/*`.
  - Covers: C-029.
  - Test first: `grep -c '^| SDK-' agentic/rules/python-library.md` fails today (no file); it must print `11`.
  - Do: write the ten items of ADR lines 678 to 689 in the shape of `../ocx-sdk-rust/agentic/rules/rust-library.md`. Name each clause's gate as the real task or test file; the `types` import-time figure from the P6.3 commit body; item 10 only if P6.3 used the fallback. Add `python-library = "./agentic/rules/python-library.md"` to `[rules]`; run `grim` install so `.claude/rules/python-library.md` appears.
  - Verify: the grep prints `11`; `ocx exec -- task grim:check` and `ocx exec -- task lock:check` exit 0.
  - ADR: 675 to 690.
- [ ] **Step P14.2: remove covered and stale configuration**
  - Files: `agent-config/*`, `agent-config/commit/*`, `grimoire.toml`, `grimoire.lock`, `.claude/rules/*`, `.claude/artifacts/*`, `.opencode/*`.
  - Covers: C-029.
  - Test first: `git ls-files agent-config/architecture.md .claude/artifacts` prints paths today.
  - Do: delete `architecture.md` (ADR line 691), `quality-python.md` (covered by the bundle rule `python-quality`) and `quality-tests.md` (covered by `python-quality-reference/testing.md`), each with its `grimoire.toml` row. For `quality-core`, `quality-security`, `subsystem-ci`, `subsystem-taskfiles`, the five `workflow-*` rules and the `commit` skill, search the installed bundle rules and skills for the same job; delete on a match, else keep and list it in the commit body. Delete `.claude/artifacts/`. Re-run grim so installed copies follow.
  - Verify: the `git ls-files` command prints nothing; `ocx exec -- task grim:check` and `ocx exec -- task lock:check` exit 0.
  - ADR: 691, 823.
- [ ] **Step P14.3: `AGENTS.md` and hex memory**
  - Files: `AGENTS.md`, `.agents/memory/hex.md`.
  - Covers: C-029.
  - Test first: `grep -nE 'walking skeleton|Project|DistSource|sdk-design' AGENTS.md` prints lines today.
  - Do: rewrite "What this is", "Public API", the build table and the rule catalog for the rebuilt tree; keep toolchain, distribution and stability text that still holds. In hex memory, remove Memory bullets that name a removed artifact; keep Pointers and every active-plan pointer.
  - Verify: the grep prints nothing; `git grep -nE 'legacy|formerly|previously|no longer' -- AGENTS.md agentic` prints nothing.
  - ADR: 823, mandate Requirements bullet on agent configuration.

### Integration and review

S10 of the ADR. It runs after every pipeline has merged and after S9 has landed.

- [ ] **I.1 Pin move.** After S4: when the canary tag exists, `ocx exec -- task sdkgen:repin IMAGE=ghcr.io/ocx-sh/ocx/sdkgen:<tag>@sha256:<index>`, add `sdkgen` to `[group.lint.tools]`, `ocx lock`. Without a canary inside the ADR's 90-minute budget, `task sdkgen:repin SHA=<main commit>`. Verify: `ocx exec -- task sdkgen:check` and `ocx exec -- task scripts:records` exit 0 and `git diff --stat src/ocx_sdk/_generated` is empty. ADR 795 to 805.
- [ ] **I.2 Residue greps.** Run the two greps of ADR lines 858 to 865. Expected: the first prints nothing; the second prints only third-party pins. Fix any hit in the file that holds it. Covers C-030.
- [ ] **I.3 Full gate.** `ocx exec -- task verify` exits 0 locally with `SDKGEN_SOURCE` unset under an OCI record, or set under a git record. `site:lighthouse` needs Chrome. ADR 624, 628.
- [ ] **I.4 Deep tier.** Dispatch `verify-deep.yml` on the goal branch and watch it. Record each leg as passed, or one line with the failing test and run link. Reproduce a Windows failure locally from WSL first. ADR 656 to 657, 825.
- [ ] **I.5 Review.** `/hex-review` over the plan's range, at most two rounds. The closing loop over the whole branch belongs to S11: at most five rounds, ending at the first round with no functional finding.

## Requirements coverage

The mandate's Requirements are the done criteria. Each one this plan serves maps to its steps.

| Requirement (first sentence) | Steps |
|---|---|
| No file refers to an older `ocx` release or an earlier design; one minimum and one tested version recorded. | CW.1, CW.2, P1.3, P6.1, P14.3, I.2 |
| The public API carries no backwards compatibility. | CW.1, P8 to P12 |
| The wire and process layer is generated, committed, and a regenerate-and-diff task fails on a hand edit. | P1.1, P3.1, P6.2, I.1, I.3 |
| `ocx-sdkgen` has a Python backend (recording part only: git commit, then the published package). | P6.1, I.1 |
| Every family clause with a runnable Rust check has a Python check wired into `task verify`. | P1, P2, P3.3, P5, P7, P9, P11.3, P12.2, P12.3, P13 |
| The integration tier runs per `ocx` binding; records check keeps the records equal. | CW.3, P1.3, P1.4, P3.2, P13, I.1 |
| Hand-written code holds cross-cutting behaviour only; no third-party runtime dependency. | CW.2, P2.1, P5, P8, P9, P10, P11 |
| Repo-owned agent configuration holds only what the bundles lack. | P14 |
| `task verify` passes on the goal branch, and each deep-tier leg passes or has a recorded reason. | I.3, I.4 (with S9) |

Requirements no step here serves:

- Baseline v0.3.8 and the grim artifacts commit: done in S0 (`16cdde4`, `40d0217`).
- The generator backend itself in `ocx-sh/ocx`: the generator plan, S1 to S4.
- Docs and site, and the docs rework with captured examples: S9.
- Closing pull request 35, issue 27, the branch and worktree; the paste-ready `ocx-sh/grimoire-lore` issue: S11.

## Dependencies

### Code Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| `griffe` | latest at `uv lock` | `api:check` and the additive proof, dev group only |
| `trustme` | latest at `uv lock` | test CA for the provision TLS server, dev group only |
| `coverage`, `pytest`, `pyright`, `ruff` | latest at `uv lock` | existing dev tools, moved to `[dependency-groups]` |

### Service Dependencies

| Service | Status | Notes |
|---------|--------|-------|
| Generator with `--lang python` | Needed by P6 | S2 of the generator plan; reached through `SDKGEN_SOURCE` |
| `ocx.sh/ocx/cli:0.7.0-canary_20261215193821` | Available | tested binding |
| `ocx.sh/ocx/cli:0.6.8_20261115222333` | Available | refused binding |
| Docker with `registry:2` | Needed by P4.3, P4.4, P13.2, I.3 | pinned by digest |
| `ghcr.io/ocx-sh/ocx/sdkgen` canary with the backend | Needed by I.1 | fallback is the git record |

## Rollback Plan

1. Each pipeline lands as one merge commit on `hex/sdk-family-rebuild`; `git revert -m 1 <merge>` removes one.
2. The contract wave is one commit series; reverting it restores the 0.2.0 tree, which nothing on `main` depends on.
3. Verification after any revert: `ocx exec -- task lock:check` and the narrow commands of the remaining steps.

## Risks

| Risk | Mitigation |
|------|------------|
| The generator is late, or its output fails this repository's `pyright`. Everything from P6 on blocks. | The contract wave and wave 1 finish without it. `ruff` has the bounded per-file fallback. A `pyright` failure goes back to the generator plan as a defect; this plan stops at P6 with wave 1 landed and lists what P6 needs. |
| P5 and P11 are large: cache security, concurrency, TLS and proxy on the standard library. A step overruns or its review loop ends with open findings. | Marked `hard`, split into nine steps, with the Rust test names as a checklist. Platform branches are excluded from coverage and run in the deep tier. Open findings after two rounds are recorded and the run continues. |
| The tested canary's handshake does not match the generated contract tables, or docker is absent. P4.3, P13 and I.3 fail. | The ADR binding rule (lines 576 to 577) switches to the canary built with the sdkgen canary. `test:integration-free` still proves accept and refuse without a registry. P4.3 needs docker once. |
| The `default` kind or separator rules of `ocx exec` differ from the deleted algorithm. | P10 tests only against the captured cases of P4.3, never against the deleted code's own tests. |
| `release.yml` runs `task verify` on a tag, which now needs docker, Chrome and generator gates. | Not edited, by ADR line 656. Listed as a deferred finding for the owner. |

## Open Questions

None. The ADR answers every design question, and the five two-way choices above are recorded as Key Decisions.

## Checklist

### Before Starting

- [ ] Spec/ADR approved (the owner's goal text of 2026-12-18 approves the gates of this run)
- [ ] Dependencies available: the two `ocx` bindings now; the generator before P6
- [ ] Feature branch resolved: `hex/sdk-family-rebuild`

### Before PR

- [ ] All tests passing
- [ ] No linting errors
- [ ] Documentation updated (S9)
- [ ] Self-review complete

### Before Merge

- [ ] Code review approved
- [ ] The integration gate passes
- [ ] The release gate passes
- [ ] No merge conflicts

## Notes

- Deferred finding for the owner: `release.yml` is repo-owned but stays untouched by ADR line 656, and its `task verify` now needs docker, Chrome and the generator gates.
- `ci:docs` stays red from CW.1 until S9 lands, because the site's reference groups name deleted symbols. ADR S7 accepts "green except docs".
- Plan review, one round, `reviewer` focus spec: 3 Block, 18 Warn, 4 Suggest. All Block and Warn findings are fixed in this file. The three Block fixes were re-checked inline: P12 depends on P2 and P3, P2.3 carries its own generator call, and script tests build temporary trees.
- Gate approval: the owner's goal text of 2026-12-18 approves this mode's gates and the recommended options. No question was put to the owner.

### Execution run 1 (2026-12-18): contract wave and wave 1

Scope of the run: the contract wave and P1 to P5, each merged onto `hex/sdk-family-rebuild` after a review and fix loop of two rounds. The run stopped before P6 because the generator backend does not exist yet. State stays `executing`; `hex next` resumes at P6.

Resume: `SDKGEN_SOURCE=/home/mherwig/dev/ocx-sh/ocx/.agents/worktrees/sdkgen-python /hex-execute .agents/plans/plan_python_sdk_rebuild.md`, once S2 of the generator plan is committed in that worktree.

Open findings after round 2, carried to the next run:

- P10 decision (main session, 2026-12-18, from the code of `ocx` 0.7.0, binding): `default` is not a wire kind of env rows. `value_kind` in `../ocx/crates/ocx_package/src/metadata/env/apply.rs` lines 205 to 211 maps the declaration kinds `Constant | Default` to the row kind `Constant`, and the apply step at line 51 of that file sets both the same way; `default` exists only as a declaration kind in package metadata. C-019 therefore reads: `envmodel.compose` handles the row kinds the wire carries (`path`, `constant`, `list`), holds no `default` branch (SDK-WRAP-01), and raises `ComposeError` on any other kind; the result equals `ocx exec -- env` for every captured case, the `declares_default` cases included. The P4.4 assertion requires the three row kinds plus at least one `declares_default` case. A `declares_default` case that does not match stays an expected failure naming the case and is reported as an upstream finding.
- `Options.force` is `bool = False` as the ADR writes it, so an explicit `False` cannot override a truthy `OCX_INSTALL_FORCE` (Rust uses an option).
- `scripts/run_bindings.py` still ends in a traceback on a binding tag with no `X.Y.Z` core, through `binding_plan.plan()`.
- `scripts/additive_contract.py` treats the negative control as red only when griffe names `target` and `added as required`. Confirm against the first real generator run (P12.3, I.3).
- `scripts/family_check.py` does not track `import os.path as p` or a rebound `o = os` (Suggest).
- `src/ocx_sdk/_provision/http.py`: the default TLS context lets OpenSSL read `SSL_CERT_FILE` and `SSL_CERT_DIR` from the process environment; a comment names it.
- `src/ocx_sdk/_provision/archive.py` overrides the private `TarInfo._proc_member` to cap tar metadata headers (checked on Python 3.12, 3.13, 3.14). A rename in a later Python drops the cap silently; `test_a_tar_header_past_the_metadata_cap_is_refused_before_it_is_read` is the only guard.
- `test:binary` has no behavioural test (Suggest). `test:unit` does not run `tests/docs`; S9 owns it.
- The contract-wave merge commit `7461bc8` has the subject `merge: ...`, which the commit-msg regex refuses; `/hex-finalize` tidies the series.

Deviations from the plan in run 1:

- P5 ran as three sequential agents in one worktree (P5.1 and P5.2, P5.3 and P5.4, P5.5 and P5.6), because one agent context does not hold six steps.
- `scripts/api_check.py` runs griffe as `sys.executable -m griffe`, not `uv run griffe`, so it behaves the same as the additive proof, which runs in a throwaway repository.
- Integration fix `b4f8ec4`: every task resolves `uv` from `PATH`, else through `ocx exec -g lint -- uv`. `ocx exec -g test` refuses the group, because `[group.test.tools]` binds two `ocx.sh/ocx/cli` versions (C-002).
- `manifest.read_capped` was removed; the download caps inside its chunk loop and the archive reader carries its own caps.
- Not ported from the Rust cache: the Windows in-place replace under `force`, the `.trash-*` sweep, the ETXTBSY retry (it belongs in the spawning validate callback), and the owner probe file (`os.geteuid` serves).
- Proxies: only `http://` proxy URLs are accepted; socks and `https://` proxies are refused naming the variable.

### Execution run 2 (2026-12-18): P6 to P14

Scope: P6 to P14, each merged onto `hex/sdk-family-rebuild` after a review and fix loop of at most two rounds. The run stopped before I.1 to I.5, which wait on the docs plan and on the generator merge in `ocx`. State stays `executing`.

Generator provenance:

- P6 generated from `ocx` `4d2db91c30d9246c9b879deb27e8c6677ee81d15` (worktree `sdkgen-python--backend`).
- The closing regeneration `f155bee` moved the record to `35343740d09c538f6c74659a25cfe201b608e0a4` (worktree `sdkgen-python`). It changed `runtime.py`, `spawn.py` and `wire.py`; the vendored corpus is byte-identical at both commits. `sdkgen_check.py check` against the later `8c3b31e52` reports no difference.
- Neither commit is on `ocx` `main` yet; I.1 repins.
- Import time of `ocx_sdk._generated.types`, cumulative, at the first generation: 218071 us.

Gates on `e80edbe` (`SDKGEN_SOURCE` set, `REGISTRY_PORT=5123`): `format:check`, `lint`, `scripts:test`, `scripts:records`, `family:check`, `api:check` (SKIPPED, no tag), `sdkgen:digest-check`, `sdkgen:check`, `sdkgen:corpus-check`, `sdkgen:additive-proof`, `test:unit` (145 passed, 2 xfailed), `test:conformance` (59 passed), `test:bootstrap` (360 passed), `test:integration` (accept 11 passed, refuse 8 passed), `cov:report` (100 percent, 1337 statements, 328 branches), `lock:check`, `secrets` exit 0. Red, owned by the docs plan: `types` (`tests/docs/test_examples.py:66` possibly unbound `done`), `baseline:check` (`cliff.toml` differs from conventions v0.3.8).

Findings for the generator track (upstream):

- `crates/ocx_sdkgen/src/python.rs:165` puts `JsonValue`, `StrPath`, `Unknown` and `UnknownVariant` in the root export list. ADR lines 281 to 282 place `Unknown`, `UnknownVariant` and `JsonValue` in `types` only, so two classes get two public paths. `tests/unit/test_root.py::test_each_public_class_or_function_has_one_public_path` is a strict expected failure naming this; any other collision fails it outright.
- `ocx env` reports a `default` declaration as a `constant` row, so `default-set` (base value kept by `ocx exec`, row says replace) cannot be composed from the rows. `tests/unit/test_envmodel.py` keeps that case as a strict expected failure.

Open findings after round 2:

- `src/ocx_sdk/bootstrap.py:203`: `_Stamp.of(installed)` is taken after `cache.install` returns, not inside the install step as Rust does (`cache.rs:353`). A swap in that window reads as ours. The fix needs `Installed` to carry the stamp from `src/ocx_sdk/_provision/cache.py`.
- `src/ocx_sdk/bootstrap.py`: the cache sweep runs at the start of a download, not before discovery as Rust does (`ensure.rs:50-52`), so a call that finds a binary never touches the cache root. Deliberate; the ADR is silent on sweep timing.
- `tests/unit/test_surfaces.py`: the bootstrap half compares behaviour over a quiet and a noisy snapshot, since `Options.resolve` copies the whole mapping; it was not shown red against a planted read.
- `scripts/` is outside the `ruff` gate (`lint` and `format:check` cover `src tests`); `ruff check scripts` reports 436 findings (PY-CORE-06).
- `envmodel` on Windows: two base keys that fold to one name keep upstream iteration order unexamined.
- Run 1 findings closed here: the ETXTBSY retry lives in the handshake validation callback; the four Rust tests for concurrent forcing installers are ported with the three-round loop. Still recorded with reason: the Windows in-place replace and `.trash-*` sweep (the ADR's install rule is one rename beside the old entry), the owner probe (`os.geteuid` serves), `https://` and socks proxies refused (C-021 names the refusal), `Options.force` as `bool` (the ADR's shape).

Deviations from the plan in run 2:

- `pyproject.toml` gained `venvPath`/`venv` for `pyright` (`63134c6`): under `ocx exec`, pyright resolved the `ocx`-provided interpreter and reported `pytest` unresolved in every test file.
- P7 adds `tests/conformance/_corpus.py`; P11 adds `tests/bootstrap/_fakes.py`. Both are in the table.
- The provenance test checks `commit:` as the corpus source, not equal to the generator record; `corpus_check.py` leaves the harness files of `tests/conformance/` out of the vendored set (`581f32f`, `a9b84fd`).
- `sdkgen:additive-proof` and `api:check` run through `uv run` (`5a3623f`); the bare interpreter has no `griffe`.
- P11 ran as two agents in one worktree (P11.1, then P11.2 and P11.3); the second could not use the brief, since the worktree already held a commit.
- P14.3 left `.agents/memory/hex.md` untouched by the owner's instruction for this run.
- The P13 refusal test asserts the contract version the error names, because the refused binary's message names contract versions, not a core version.

## Closing report material

Input for the final report of the rebuild (ADR "Closing acts"). Facts are read from the branch `hex/sdk-family-rebuild` at the commit that adds this section. The second `ocx-sh/grimoire-lore` issue (the docs check scripts) and the conventions `cliff.toml` note are in `.agents/plans/plan_docs_rework.md` under its Notes; they are not copied here.

Contents: [Issue for ocx-sh/grimoire-lore](#issue-for-ocx-shgrimoire-lore) · [Dependabot conflict list](#dependabot-conflict-list) · [Existing files as applied](#existing-files-as-applied) · [Open findings carried](#open-findings-carried)

### Issue for ocx-sh/grimoire-lore

Title: `ocx-sdk-essentials: the Python SDK now has a generator backend; update SDK-GEN-01, languages.md and gates.md`

Body, paste unchanged:

`````markdown
`ocx-sdkgen --lang python` is merged (ocx-sh/ocx pull request 866, main commits 04566707a and 2cd61caab). `ocx-sh/ocx-sdk-python` generates its wire and process layer from it, and gates all eleven clauses of the family contract. The `ocx-sdk-essentials` bundle still calls the Python SDK hand-written, exempt and ungated. Three files need new text. Each current passage is quoted by its first and last words, with the line in the copy installed in `ocx-sdk-python`.

Facts behind the text, all from `ocx-sdk-python`:

- Record: `pyproject.toml` `[tool.ocx-sdk]` holds `sdkgen` (an OCI tag plus digest), `generated-sha256`, `minimum-ocx` and `tested-ocx`.
- Generated tree: `src/ocx_sdk/_generated/`, committed. `task sdkgen:check` regenerates it into an empty directory and reports every missing, extra or differing file.
- Deviation rule: `agentic/rules/python-library.md`.
- Standard library only. `[project] dependencies` is empty.
- Blocking API only. Async callers use `asyncio.to_thread` and `CancelToken`.

## 1. `rules/ocx-sdk.md`

### Row 2 (SDK-GEN-01), line 34

Current: `| 2 | Never edit the generated wire ... (`sdkgen:check` in the Rust SDK). | SDK-GEN-01 |`. It says the Python SDK is exempt, and its check cell names the Rust task only.

Replace the whole row with:

```markdown
| 2 | Never edit the generated wire and process layer by hand: types, commands, exit tables, spawn and the handshake. | The regenerate-and-diff task is red on any edit (`sdkgen:check` in the Rust and Python SDKs). The Python SDK also checks the tree digest (`sdkgen:digest-check`) and the vendored corpus (`sdkgen:corpus-check`). | SDK-GEN-01 |
```

### Row 5 (SDK-VER-01), line 37

Current check cell: `An integration test against an older binary that expects refusal. Rust only today.`

Replace the check cell with:

```markdown
An integration test against an older binary that expects refusal. Rust and Python.
```

### Row 11 (SDK-API-01), line 43

Current check cell: `The API-diff gate against the last release (Rust). unverified: reading heuristic where no tool is chosen yet (Python, Java).`

Replace the check cell with:

```markdown
The API-diff gate against the last release (Rust: `rust:semver`; Python: `api:check` with `griffe`). unverified: reading heuristic where no tool is chosen yet (Java).
```

### Row 9 (SDK-RETRY-01), line 41

No change. The Python SDK has its own retry unit tests (`tests/unit/test_retry.py`) and no shared case exists yet.

## 2. `skills/ocx-sdk-reference/contract.md`

### SDK-GEN-01, line 19

Current: `Rationale: the generator reads ... a Python backend.`

Replace the Rationale line with:

```markdown
Rationale: the generator reads the `ocx` contract. A hand edit is lost on the next regeneration and hides a drift between the SDK and the binary.
```

The Verification line below it (`Rust: task sdkgen:check`) becomes:

```markdown
Verification: regenerate into an empty directory and diff against the committed layer. Any difference fails. Rust and Python: `task sdkgen:check`.
```

### SDK-VER-01, line 45

Current: `Verification: an integration run ... see languages.md.`

Replace with:

```markdown
Verification: an integration run against a binary below the generated minimum, which must be refused. Rust and Python: `task test:integration`. Java is not built, see `languages.md`.
```

### SDK-API-01, line 93

Current: `Verification: the API-diff gate ... until a tool is chosen.`

Replace with:

```markdown
Verification: the API-diff gate against the last release. Rust: `task rust:semver`. Python: `task api:check`, which runs `griffe check` against the newest release tag that holds the generated tree and prints SKIPPED when none does. Both use `task sdkgen:additive-proof` for the additive case. Java: unverified: reading heuristic until a tool is chosen.
```

## 3. `skills/ocx-sdk-reference/languages.md`

### Opening paragraph, line 3

Current: `What each SDK does ... that do not exist.`

Replace with:

```markdown
What each SDK does for each clause today. Rust and Python are built and gated. Java is not yet gated, and this file says what is missing instead of naming commands that do not exist.
```

### Python section, lines 34 to 44

Current: from `## Python` ("The Python SDK is being reworked onto this contract.") to "SDK-WRAP-01 allows them."

Replace the whole section with:

````markdown
## Python

Run the commands from the repository root. The generated wire and process layer is `src/ocx_sdk/_generated/`, produced by `ocx-sdkgen --lang python` from the record in `pyproject.toml` `[tool.ocx-sdk]` (an OCI tag plus digest). The hand-written layer is the session settings, the retry policy, the `[env]` compose carve-out and provision. The SDK has no third-party runtime dependency.

| Clause | Mechanism in the package | Runnable check |
|---|---|---|
| SDK-WRAP-01 | Hand code calls the generated `Ocx` methods only. Two carve-outs exist: `envmodel.compose` and `session.registry_slug`, each pinned by a fixture captured from the tested binding. | `task family:check` (process spawns, carve-out list); the rest is unverified: reading heuristic |
| SDK-GEN-01 | `src/ocx_sdk/_generated/` is committed byte for byte. The record holds the generator image and the tree digest. | `task sdkgen:check`, `task sdkgen:digest-check`, `task sdkgen:corpus-check` |
| SDK-DEC-01 | A harness runs the vendored corpus in `tests/conformance/`. | `task test:conformance`; `tests/conformance/test_decode.py` |
| SDK-SPAWN-01 | A harness runs `tests/conformance/spawn/cases.json`. | `task test:conformance`; `tests/conformance/test_spawn.py`; the process scan of `task family:check` |
| SDK-VER-01 | The generated handshake raises `ContractMismatchError` or `UnsupportedBinaryError` before any command. The `ocx-previous` binding must be refused. | `task test:integration`; `tests/integration/test_refuse.py` |
| SDK-SURF-01 | `session` writes only generated name constants. Provision reads only its own variables. | `tests/unit/test_surfaces.py` |
| SDK-PROV-01 | `ocx_sdk.bootstrap`: `discover` and `ensure`, with the `OCX_INSTALL_*` grammar. | `task test:bootstrap`; `tests/bootstrap/test_parity.py` (the `www-setup` knob list) |
| SDK-ERR-01 | The generated exceptions carry the exit code and the detail slug. Hand code never reads `.message`. | corpus error cases in `task test:conformance`; the `.message` scan of `task family:check` |
| SDK-RETRY-01 | `ocx_sdk.retry` classifies on the error's command against the generated command sets. | `tests/unit/test_retry.py`; shared cases: none yet |
| SDK-IDIOM-01 | Standard library only. `[project] dependencies` is empty. | `task family:check` (import scan, empty dependency list); `uv lock --check` |
| SDK-API-01 | Optional arguments are keyword-only parameters with defaults. | `task api:check`; `task sdkgen:additive-proof` |

The Python surface for these clauses:

- Session: `ocx_sdk.session` types the settings over the generated name constants and passes values through unparsed. A secret is redacted in every `repr`.
- Surface: the package root holds `Ocx`, the argument structs and the exceptions. `types`, `env` and `contract` are facades over the generated modules. A path through an underscored module is private.
- Retry: `retry.run(policy, call)` with a `RetryPolicy`. A mutating command needs an explicit opt-in.
- Provision: `bootstrap.discover` and `bootstrap.ensure`. Nothing downloads unless the caller calls `ensure`.
- Blocking only. Async callers use `asyncio.to_thread` and `CancelToken`.

`SDK-API-01` has two limits. `api:check` prints SKIPPED while no release tag holds the generated tree. `griffe` does not see return or attribute types, so those are unverified: reading heuristic. `SDK-RETRY-01` compares the default schedule with the Rust one by reading.

Python deviations from the house python rules are in the repository's own `agentic/rules/python-library.md`. They are not part of this contract.
````

## 4. `skills/ocx-sdk-reference/gates.md`

### Python block, lines 45 to 47

Current: `## Python` ("Not yet built. No Python command is named here.") to "what is missing."

Replace with:

````markdown
## Python

```sh
# SDK-WRAP-01 (the process scan is a signal; the clause itself is a review)
task family:check
# SDK-GEN-01
task sdkgen:check          # needs the generator image through ocx, or SDKGEN_SOURCE=<ocx checkout>
task sdkgen:digest-check   # plain Python, no generator
task sdkgen:corpus-check
# SDK-DEC-01
task test:conformance      # tests/conformance/test_decode.py
# SDK-SPAWN-01
task test:conformance      # tests/conformance/test_spawn.py
# SDK-VER-01
task test:integration      # needs docker; the refuse binding runs tests/integration/test_refuse.py
# SDK-SURF-01
uv run pytest tests/unit/test_surfaces.py
# SDK-PROV-01
task test:bootstrap        # includes tests/bootstrap/test_parity.py
# SDK-ERR-01
task test:conformance
task family:check          # the .message scan
# SDK-RETRY-01
uv run pytest tests/unit/test_retry.py
# SDK-IDIOM-01
task family:check          # import scan and empty dependency list
uv lock --check
# SDK-API-01
task api:check
task sdkgen:additive-proof
```

Reading the output:

- `task family:check` prints one `path:line: reason` per finding and exits 1. It is the authoritative check for the process, `.message`, dependency and carve-out rules.
- `task api:check` prints one `api-check: SKIPPED` line and exits 0 while no release tag holds `src/ocx_sdk/_generated/`. That is not a pass of the API gate.
- `task sdkgen:digest-check` proves the tree matches `generated-sha256`. It does not prove the tree matches the generator; `task sdkgen:check` does.
- A conformance or test run that selects no test is a failure, not a pass.
````
`````

### Dependabot conflict list

Run: `git merge-tree --write-tree --name-only hex/sdk-family-rebuild FETCH_HEAD` per pull request head, nothing else touched. The rebuild deleted 193 files (`git diff --name-only --diff-filter=D main...hex/sdk-family-rebuild`).

| PR | Title | Result | Conflicting paths | Touches a deleted file | Owner action after the rebuild merges |
|---|---|---|---|---|---|
| 21 | bump the github-actions group, 2 updates | conflict (modify/delete) | `.github/workflows/ci.yml` | yes: `ci.yml` is gone (replaced by `verify-basic.yml`) | close; Dependabot proposes the bumps again against the current workflows |
| 22 | bump the dev-dependencies group, 3 updates | clean | none | no (`uv.lock` only) | `@dependabot rebase`, then merge once `uv lock --check` passes against the new `pyproject.toml` |
| 23 | bump lighthouse 12.6.1 to 13.5.0 in `/site` | conflict | `site/pnpm-lock.yaml` | no | `@dependabot rebase`; `site:lighthouse` must stay at 100 x4 before merge (major bump) |
| 24 | bump `@astrojs/starlight` 0.42.4 to 0.42.5 in `/site` | conflict | `site/package.json`, `site/pnpm-lock.yaml` | no | `@dependabot rebase` |
| 25 | bump chrome-launcher 1.2.1 to 1.2.2 in `/site` | clean | none | no | merge, or rebase first if 23, 24 or 26 land before it |
| 26 | bump astro 7.3.5 to 7.3.6 in `/site` | conflict | `site/package.json`, `site/pnpm-lock.yaml` | no | `@dependabot rebase` |

The four `site/` pull requests edit the same two files, so land them one at a time and rebase the rest after each. Pull request 35 (`hex/exec-env-model-lockstep`) is not Dependabot's and is covered by the Closing acts.

### Existing files as applied

Result read from `git diff --name-status -M main...hex/sdk-family-rebuild` and `git ls-files`. "Matches" means the branch did what the ADR row decides.

| Path (ADR row) | ADR decision | Applied | Matches |
|---|---|---|---|
| `rec-home/` | delete | deleted (1 file) | yes |
| `docker/`, `tests/acceptance/` | delete | deleted (3 and 5 files) | yes |
| `tests/fixtures/cli/`, `tests/fixtures/results/` | delete | deleted (69 and 51 files; one empty file became `tests/docs/examples/.gitkeep`) | yes |
| `tests/fixtures/contract/` | delete | the 2 old files deleted, then 4 vendored files added (`cli.json`, `errors.json`, `reports.json`, `PROVENANCE`) | no, by the letter: the directory exists again. Reason: the ADR row says the vendored contract fixtures replace the captures, and the vendored copy needs a place |
| `tests/fixtures/tls/` | delete | deleted (2 files) | yes |
| `tests/fixtures/slug_fixtures.json` | replace | deleted; `tests/fixtures/slug/pairs.json` and `PROVENANCE` added | yes |
| `.gitleaks.toml` | keep, reword | kept; comment reworded, no version number | yes |
| `codecov.yml` | delete, with its `README.md` mention | deleted; `README.md` has no `codecov` | yes |
| `lychee.toml` | keep, fix comment | kept; comment names `deploy-site.yml` | yes |
| `conftest.py` | delete | deleted; `tests/docs/` binds the examples | yes |
| `.agents/handover/ocx-site.md` | delete | deleted | yes |
| `.agents/research/docs-use-cases.md` | delete in S9 | deleted in `bacc142`; `.agents/discovery/docs-plan.md` exists | yes |
| `Development Status` classifier | keep `3 - Alpha` | `pyproject.toml:12` reads `3 - Alpha` | yes |
| `typescript-essentials` bundle | keep | `grimoire.toml:10` still lists it | yes |

Rows that differ from the ADR: 1 of 14 (`tests/fixtures/contract/`, by the letter only; the reason is recorded in the ADR row text). No row differs in substance.

### Open findings carried

What the two review records leave open after their fix rounds. Paths and lines are those of the record, re-checked against the branch head where noted.

- `src/ocx_sdk/_provision/cache.py`: Windows forced install over a running `ocx.exe` (review `8605585b`, high). The deep tier now ran: https://github.com/ocx-sh/ocx-sdk-python/actions/runs/50260043344 is green on Linux, macOS and Windows. On Windows the in-place tests ran with a reader that holds the file, and a refused rename is retried (`Cache._rename`). Still not proven: the replace while the binary is a running process, because the fake `ocx` is a shebang script and 88 bootstrap tests skip on Windows for it.
- `.github/workflows/deploy-site.yml:41`: deploy does not wait for `verify-basic` (suggest, docs review r2, `.agents/reviews/review_hex-sdk-family-rebuild-docs-r2-fcc8fbc2.md:54`); still open at the head, the job runs `task ci:docs` and deploys with no `needs`.
- `tests/unit/test_envmodel.py:17-30`: upstream `ocx` finding. `ocx env` reports a `default` declaration as a constant row, so the case `default-set` is held as a strict expected failure (`strict=True`, `raises=AssertionError`). The reason names no upstream issue link (style item of review `8605585b`, `:63`). File the upstream issue (text below), then link it in the reason.
- `src/ocx_sdk/_provision/cache.py:32`: `LEFTOVER_AGE` (one hour) is not tied to the download bound (style item, review `8605585b`, `:63`); still a plain constant.
- `docs/guide/provide-ocx.md:51`: the wording "never does" was changed to "Nothing downloads unless you call `ensure()`", so the style suggestion is applied. Listed so the owner can drop it.
- `scripts/api_check.py:34-45`: the baseline excludes tags at HEAD (`c409f73`), so the review's suggest is applied. `api:check` still prints SKIPPED until a release tag holds the generated tree.
- Style items of review `8605585b` (`:63`) not re-verified one by one here: module-wide `win32` skips in `tests/bootstrap/test_{found,discover,ensure}.py`, the carve-out scan on public classes, the PROVENANCE hash label and the retry sleep seam note. Items found gone at the head: `C-005` in `scripts/tests/test_doc_capture.py`, the `.gitleaks.toml:4` comment.
- Not proven without hosts: Windows and macOS behaviour of the process-group and Job Object handling (`src/ocx_sdk/_generated/spawn.py:260`, the `shortcut:` note on a grandchild that starts before the job holds it) and of `envmodel` base keys that fold to one name on Windows (plan notes, run 1).

### Paste-ready note for `ocx-sh/conventions`: Lighthouse result cache step

`site/scripts/lighthouse.mjs` keeps a content-addressed result store in `site/.tmp/lhci-cache/`. A CI run reuses it only if the docs job restores it. Add this step before `task ci:docs` in the docs job of `verify-basic.yml` and in `deploy-site.yml`. The SHA is the `actions/cache` v6.1.0 pin that `ocx-sh/grimoire-lore` uses. Neither `ocx-sh/website` nor `ocx-sh/ocx` caches Lighthouse results in CI. Entries are keyed by page content, so a stale store is harmless.

```yaml
      - name: Restore the Lighthouse result cache
        uses: actions/cache@55cc8345863c7cc4c66a329aec7e433d2d1c52a9 # v6.1.0
        with:
          path: site/.tmp/lhci-cache
          key: lhci-${{ runner.os }}-${{ hashFiles('site/pnpm-lock.yaml', 'site/lighthouse.budgets.mjs') }}
          restore-keys: lhci-${{ runner.os }}-
```

### Paste-ready issue for `ocx-sh/ocx`: a `default` declaration reads as `constant`

Title: `ocx env` reports a `default` environment declaration as a `constant` row

```markdown
`ocx exec` keeps the caller's value of a variable that a package declares as
`default`. `ocx env` reports the same declaration as a row of kind `constant`.
A consumer that folds the rows onto a base environment therefore replaces the
value, and its result differs from the child environment of `ocx exec`.

Case, captured with ocx 0.7.0 (the Python SDK keeps it as
`tests/fixtures/envmodel/cases.json`, case `default-set`):

- base environment: `K_DEF=base`
- declaration: `K_DEF` as `default` with value `d`
- `ocx env` row: `{"key": "K_DEF", "value": "d", "kind": "constant"}`
- `ocx exec -- env`: `K_DEF=base`
- fold of the row onto the base: `K_DEF=d`

Wanted: a row kind that says the declaration is a default, or no row when the
base already holds the key. Either is a contract change for the ledger. The SDKs
hold the case as a strict expected failure until then
(`tests/unit/test_envmodel.py` in `ocx-sdk-python`).
```
