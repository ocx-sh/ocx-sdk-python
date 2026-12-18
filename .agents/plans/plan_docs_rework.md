# Plan: Docs rework under the docs rule set, with captured usage examples (stage S9)

## Status

- State:   done
- Feature-branch: hex/sdk-family-rebuild
- Tier:    high
- Tier-grammar: 5
- Updated: 2026-12-18
- Next:    the owner merges https://github.com/ocx-sh/ocx-sdk-python/pull/42
- Approved: owner goal text of 2026-12-18, which approves every gate of this mode in advance
- Docs-base: f8d5c37860ff258ff9bfd62971ec0c781861cce2 (the tip the old pages are read from with `git show`)
- Finalize: 2026-12-18, release gate `task verify` green on the tree the series is recomposed from; the ledger is in the pull request

---

## Overview

**Status:** Approved
**Author:** /hex-plan (sub-orchestrator of the unattended rebuild run)
**Date:** 2026-12-18
**Issue/Ticket:** N/A
**Related PRD:** [mandate](../discussions/sdk-family-rebuild.md), Requirements on docs and the docs Verification lines
**Related ADR:** [adr_python_sdk_rebuild.md](../adrs/adr_python_sdk_rebuild.md), Docs architecture, decision A8, stage S9
**Related Spec:** [docs-plan.md](../discovery/docs-plan.md) and [use-cases.yaml](../discovery/use-cases.yaml)
**Sibling plans:** [plan_python_sdk_rebuild.md](plan_python_sdk_rebuild.md) (stages S5 to S8, S10), [plan_sdkgen_python_backend.md](plan_sdkgen_python_backend.md)

Classification: scope medium (1 to 2 weeks of agent work), reversibility two-way. Every page, task and site file can be reverted.
The ADR settles the design, so Design ran inline and no architect, research or adversary worker ran.
Research: skipped, covered by the discovery artifact and the ADR's Docs architecture.

## Objective

Rewrite every published page from the discovery inventory under `.claude/rules/docs-quality.md`.
Bind every runnable example to a file in `tests/docs/examples/`, run it against the tested `ocx` binding, and show its captured output.
Wire the docs gate into `task verify` over an explicit file list, rebuild the site on `@ocx-sh/theme` 0.7.0, and close with `docs-review`.

## Scope

### In Scope

- The example harness: example tree, binding test, runner, registry seeding, `scripts/doc_capture.py`, planted-change proof.
- Every page row of the inventory, `README.md`, and the delete and merged-away lists.
- The three bound reference tests (command map, environment, exit codes).
- The generated API reference: packing rule, DOM calibration, strict coverage check, compact-table fallback.
- The site: theme 0.7.0, sidebar, `gen-content.mjs`, Lighthouse budgets unchanged, built-link check.
- `docs-instrument` (gate wiring) and `docs-review` (at most 2 review and fix rounds).
- The declaration line of `CHANGELOG.md`, emitted by `cliff.toml`.
- Paste-ready issue text for the check script defects (text only, in Notes).

### Out of Scope

- Any file the rebuild plan owns and this plan does not list (see File ownership).
- `.github/workflows/*`: the template workflows already run `ci:docs` and `ci:test`, so no edit is needed.
- `AGENTS.md`: rebuild P14 rewrites it. Its Docs section names the tasks this plan adds.
- `docs-instrument` step 7 (reader signals, signal manifest, issue template): no telemetry exists and the ADR scope lists checks only. Listed as a remainder.
- Vale (tier 1, optional), terminal casts, `Terminal` and `ShellSession` players (ADR decision 8).
- `pyproject.toml` `[tool.docs] product-shape`: no shipped check reads it (grep over `checks/*.py` found no reader).
- Opening the grimoire-lore issue: the run may not open issues.

## Research

**Research artifact:** N/A. Covered by `.agents/discovery/docs-plan.md` and the ADR.

Discover ran 4 read-only workers (1 architecture explorer, 3 explorers). Facts used below:

- `src/ocx_sdk/` holds only `__init__.py` today. No `tests/docs/`, no Sybil, no root `conftest.py`.
- `site/package.json` pins theme 0.5.0, astro 7.3.5, starlight 0.42.4. The Rust SDK site runs theme 0.7.0 with astro 7.5.1.
- Theme 0.6.0 and 0.7.0 carry no BREAKING entry in the theme changelog.
- `gen-content.mjs` throws on an `api.md#ocx_sdk.<Name>` link whose name sits on no group page (line 103).
- `test:integration` starts `registry:2` by digest, with a shortcut comment asking to split the block when a second consumer appears.
- `doc_examples.py` run in a scratch tree: `python-run` fences bind by `# doc: <slug>`, one slug cited by two pages passes, a directory argument crashes.
- `doc_examples.py` reads a key only from the first 3 fence lines or the line before a fence.
- `markdownlint.jsonc` MD040 allows `python-norun` and `bash-norun`, not `python-no-run`.
- `page_type.py` counts any fence as the first command for DOC-DISC-16, so `python-run` qualifies.
- `page_type.py` has no parity-table check, although the DOC-DISC-24 row names it.

## Technical Approach

### Architecture Changes

```mermaid
flowchart LR
  accTitle: Example capture flow
  accDescr: An example file runs against the tested ocx binding and the local registry, its stdout becomes a capture, and doc_capture compares or rewrites the page fence.
  Ex["tests/docs/examples/slug.py"] -->|"region equals fence"| Bind["tests/docs/test_binding.py (unit tier)"]
  Page["page: run fence, marker, output"] --> Bind
  Ex -->|"subprocess, own asserts"| Run["tests/docs/test_examples.py"]
  Run -->|"spawns"| Ocx["ocx binding from task test:binary"]
  Ocx --> Reg["registry:2 on localhost:5000, seeded"]
  Run -->|"raw stdout"| Cap["target/docs/captures/slug.txt"]
  Cap --> Tool["doc_capture.py --check, --write"]
  Tool -->|"compare or rewrite"| Page
```

The runner (pytest) runs each example and its own assertions, and never edits a page.
`doc_capture.py` normalizes and compares or rewrites, and never runs an example.
So no single tool both rewrites a page and is the example's only check (DOC-EX-23).

### Key Decisions

| Decision | Rationale |
|---|---|
| Examples live in `tests/docs/examples/<slug>.py`, reference tests in `tests/docs/reference/` | `doc_examples.py --tests tests/docs/examples` then sees only example keys. A fence-less reference key would read as an orphan there. |
| No-run fences use `<lang>-norun` inside `<!-- doc-norun: <reason> -->` and `<!-- /doc-norun -->` | The shipped markdownlint config allows `python-norun` and `bash-norun`. `doc_examples.py` accepts both spellings. |
| Output shows as a `text title="Output"` fence directly after `<!-- output: <slug> -->` | Starlight is not MkDocs, so a space-separated attribute is allowed (DOC-EX-21). Pages stay plain Markdown. |
| No `ShellSession`, no `Terminal`, no cast | ADR decision 8. The shown code is Python, not a shell session. |
| Docs runs pin `REGISTRY_PORT=5000`; pages show `localhost:5000` literally | A reader starting `registry:2` on port 5000 runs the shown program unchanged. The normalizer maps any other port to 5000. |
| `test:integration` delegates its registry block to an internal `test:registry-run` | The block's own shortcut comment asks for this split once a second consumer exists. The image digest stays in one place. |
| `seed.py` pushes the fixture package with the `ocx` CLI, not the SDK | Test plumbing may spawn the binary. Seeding then works before the SDK exists. |
| Docs gate tasks move to `taskfiles/docs.taskfile.yml` | Same shape as the Rust SDK. Task names `docs:build`, `docs:serve`, `docs:clean` do not change. |
| The gate runs at error over the whole published set | Every page is rewritten here, so no backfill window is needed. |
| `nav_depth.py` is not wired | It does not read a Starlight sidebar. DOC-NAV-01 to 03 stay `unverified: reading heuristic`. |
| Site and API reference are one pipeline (P13) | Every green build needs both the new sidebar and the new reference groups. |

### ADR gaps the page writers would hit, decided

Authority: the ADR, then the rule set. Numbers follow `docs-plan.md` section "What the ADR leaves undecided".

| # | Gap | Decision |
|---|---|---|
| 1 | Parity table tier enum (DOC-DISC-24) | `typed`, `outcome`, `raw`, `passthrough`, as D11. The bound test derives each row's tier from the generated method's return type and `contract.PASSTHROUGH`. |
| 2 | Who seeds the capture registry, plain-http, host placeholder | `tests/docs/seed.py` pushes `localhost:5000/docs/hello:1.0.0` once per session. `OCX_INSECURE_REGISTRIES` comes from the task and is a stated page precondition. |
| 3 | One slug on two pages | Allowed. Proven in a scratch run of `doc_examples.py`. The binding test checks every citing fence against the region. |
| 4 | Paired no-run marker syntax | `<!-- doc-norun: <reason> -->`, a `<lang>-norun` fence, `<!-- /doc-norun -->`. The reason is mandatory. |
| 5 | `ocx` version in output and prose | The normalizer strips a canary suffix to the core version, which `version_records.py` ties to `tested-ocx`. Prose names no version except the two pinned lines. |
| 6 | Setup and the shown region | The runner gives each example a fresh empty working directory. Nothing executable sits above `# doc-begin`, so the region is a complete program. Assertions follow `# doc-end`. |
| 7 | Markers through `gen-content.mjs` | `gen-content.mjs` strips `output`, `doc`, `doc-norun` and `/doc-norun` comments. The `# doc:` line stays in published fences, as in the Rust site. |
| 8 | Docstrings of generated types, `griffe` behaviour | P13.2 runs `griffe dump` first. A missing keyword-only field or `__all__` extension stops the step as infeasible. A bare signature for an undocumented generated type is accepted. |
| 9 | `CHANGELOG.md` declaration | Corrected in execution run 3. `cliff.toml` is template-owned (ocx-sh/conventions) and stays byte for byte the template. The repo-owned `changelog` task and the `release:validate` hook of `release:prepare` add `<!-- doc_type: changelog -->` as line 1 after git-cliff runs. `docs:check` keeps `CHANGELOG.md` under `doc_declaration.py`, `landing_check.py`, `doc_examples.py`, and scopes it off `prose.py`, `page_type.py` and markdownlint in one variable (`HAND_PAGES`), per DOC-TYPE-31. Never edited by hand. |
| 10 | Checks over an explicit list | `git ls-files -co --exclude-standard` over `docs/*.md`, `README.md` and `CHANGELOG.md`, passed as file arguments. `doc_examples.py` gets `--tests tests/docs/examples`. `links_raw.py` gets `--root docs` and file paths. |
| 11 | Command for `errors-outcome` | The writer picks the first `Outcome[...]` method of the generated tree that needs no registry, else the first with the seeded registry. |
| 12 | Platform-specific output | Captures run on Linux only. Examples print no path or host value. The normalizer maps the temp directory to `<tmp>`. P14 greps output fences for `/home/`, `/tmp/` and `C:\`. |
| 13 | Where the parity table sits | On `docs/reference/command-map.md`. First-steps pages link to it in their next-reading section. |

## Component Contracts

- **C-001** Example file `tests/docs/examples/<slug>.py`: lines 1 to 10 hold `# doc: <slug>`, optional `# registry: true` and `# runner: pytest`. The shown region sits between `# doc-begin` and `# doc-end`. Only header comments and blank lines sit above `# doc-begin`. Assertions sit after `# doc-end`. Stdout carries only what the page shows. File name equals the slug.
- **C-002** Page markup: a runnable fence is ```` ```python-run ```` whose first line is `# doc: <slug>`, then the region. A captured output is the line `<!-- output: <slug> -->`, then a ```` ```text title="Output" ```` fence. A no-run snippet is a `<lang>-norun` fence inside the paired `doc-norun` marker with a reason. A reference page cites its bound test with `<!-- doc: ref-<page> -->`.
- **C-003** `tests/docs/test_binding.py`, unit tier, reads every published page from the filesystem: `docs/**/*.md`, `README.md`, `CHANGELOG.md`. Untracked pages count. Each failure names page and line. It fails when any of these holds:
  - A `python-run` fence names a slug with no example file.
  - A fence body minus its `# doc:` line differs from the region, both trimmed.
  - An example file is cited by no page.
  - An output marker has no example file, or no `text` fence right after it.
  - A `text` fence follows a `python-run` fence with no marker between them.
  - A code line sits above `# doc-begin`.
  - A `ref-` key on a page has no test in `tests/docs/reference/` declaring it, or the reverse.
- **C-004** `tests/docs/test_examples.py` with `tests/docs/conftest.py`: one always-collected static test plus one parametrized test per example. Example files are `tests/docs/examples/*.py` whose name does not start with `_`.
  - Each run spawns `python <file>`, or `python -m pytest -q <file>` for `# runner: pytest`, in a fresh temp directory with a 120 s timeout.
  - Env: `PATH` led by the binding directory, `OCX_BINARY_PIN`, `OCX_HOME` in a session temp dir, and the registry variables.
  - A `# registry: true` example carries the `registry` mark, which `pyproject.toml` already registers.
  - The binary check lives in a fixture that only `test_examples.py` uses. A missing `OCX_SDK_TEST_BINARY` fails those tests, naming `task docs:capture-check`. `test_binding.py` runs with the variable unset.
  - Exit 0 is required. A failure names every page citing the slug and the last stderr line (DOC-EX-07).
  - Raw stdout goes to `target/docs/captures/<slug>.txt`. `target/` is in `.gitignore`, so captures are never committed.
- **C-005** `scripts/doc_capture.py (--check | --write) [--captures DIR] PAGE...`, default `--captures target/docs/captures`.
  - `markers(page_text)` returns one `Marker(slug, marker_line, fence_start, fence_end, body)` per `<!-- output: <slug> -->` line. Line numbers are 1-based. `body` is the text between the fence lines.
  - `normalize(text, tmp_root)` applies five rules in this order:
    - the temp root path to `<tmp>`, as in `/tmp/pytest-of-u/p0/x` to `<tmp>/x`.
    - `sha256:` plus 64 hex digits to `sha256:<digest>`.
    - a duration matching `\b\d+(\.\d+)?\s?(ms|s)\b` to `<duration>`, as in `took 1.42s` to `took <duration>`.
    - a version matching `\b(\d+\.\d+\.\d+)-canary[\w.]*` to its first group, as in `0.7.0-canary_20261215193821` to `0.7.0`.
    - `localhost` or `127.0.0.1` with any port to `localhost:5000`.
  - `--check` exits 1 when a marked fence body differs from the normalized capture. It prints `page:line`, the slug and a unified diff. A marker without a capture file also exits 1.
  - `--write` replaces only the fence body after each marker. A second `--write` changes nothing.
  - Exit 2 on a usage error or a missing page.
- **C-006** `tests/docs/seed.py`: `seed(registry: str, binary: str) -> str` pushes a one-file package to `<registry>/docs/hello:1.0.0` with the `ocx` CLI and returns that identifier. It is idempotent. It raises with the failing command and its stderr on any CLI error.
- **C-007** Tasks: `docs:examples` runs C-004 under `test:registry-run` with the `ocx` binding. `docs:capture` and `docs:capture-check` run `docs:examples`, then C-005 `--write` or `--check` over the page list. `docs:check` runs `doc_declaration.py`, `prose.py`, `page_type.py`, `landing_check.py`, `doc_examples.py`, `links_raw.py` and `markdownlint-cli2` over explicit files. `ci:test` gains `docs:capture-check`. `ci:docs` runs `docs:check`, `docs:build`, `site:lighthouse`. `test:unit` adds `tests/docs` without `test_examples.py`.
- **C-008** Page contract, every inventory page: the declaration lines of the seeded table inside the first 12 lines. No sentence over 25 words, no em dash, en dash, semicolon or curly quote in prose. No placeholder, no first person in reference prose, one H1, no skipped level. No version number of an older `ocx` or SDK release, checked by the `RESIDUE` grep defined under Implementation Steps. First-steps pages also meet DOC-DISC-16: at most 100 words and no callout before the first fence. They meet DOC-DISC-25: a precondition sentence before the first fence. How-to pages state the goal before the first `##` and end with a next-reading heading.
- **C-009** Bound reference tests. `tests/docs/reference/test_command_map.py` (`# doc: ref-command-map`) proves the table's commands equal `contract.COMMANDS`. It proves each row's method and tier match the generated layer, and every tier is in the gap 1 enum. `test_environment.py` (`ref-environment`) proves rows equal `env.PUBLIC` and the secret column matches. `test_exit_codes.py` (`ref-exit-codes`) proves rows equal `types.ExitCode` and the class column matches the generated exit table.
- **C-010** API reference packing in `site/reference-groups.mjs`.
  - `pack(entries, dom)` takes `entries` as `{ path, kind, members: [{ name, kind }] }` in `__all__` order: root, then `types`, `env`, `contract`, then `bootstrap`, `session`, `retry`, `envmodel`. `kind` is `class`, `function`, `constant` or `module`.
  - `dom` is `site/reference-dom.json`: `{ threshold: 700, pageBase, costs: { class, function, constant, method, field }, source }`. `source` names the built page used for calibration.
  - The cost of an entry is its own kind cost plus the sum of its member costs. A page closes before its running total passes `threshold - pageBase`.
  - A class costing more than one page splits at a member boundary. Each later part uses the existing `cont` pattern.
  - Every public name lands on exactly one page, and the same input gives the same output. The export shape `{ API_BASE, GROUPS, locate }` stays.
  - `check-reference.mjs` fails when a public name or public member is on no built page.
- **C-011** Site: `@ocx-sh/theme` 0.7.0, astro 7.5.1, starlight 0.42.4. `langAlias` maps `python-run` and `python-norun` to python. The sidebar's slug set equals the IA plan list of `docs-plan.md`, a test in `gen-content.test.mjs`. `ci:docs` depends on no `ocx` binding, registry or example run. `gen-content.mjs` strips C-002 markers and keeps the declaration strip. Budgets in `site/lighthouse.budgets.mjs` do not change. `pnpm check` (`ocx-site check` plus `check-reference.mjs`) passes on built output.
- **C-012** `<!-- doc_type: changelog -->` is the first line of `CHANGELOG.md`, written by the repo-owned `changelog` task after git-cliff (gap decision 9, corrected in run 3).

## User-Experience Scenarios

| ID | Action | Expected outcome | Error cases |
|---|---|---|---|
| S-001 | A reader copies the quickstart region and runs it with an `ocx` binary on PATH | The output equals the page's output fence, with the tested core version | No binary: the page's precondition sentence names the fix; the error text matches the troubleshooting entry |
| S-002 | A contributor changes an example's `print` and runs `task docs:capture-check` | Exit 1, naming page, line and slug, with a diff; `task docs:capture` then `--check` turns it green | Missing capture file: exit 1 naming the slug |
| S-003 | A contributor adds a `python-run` fence with no example file | `test_binding.py` and `docs:check` (`doc_examples.py`) both fail, naming the slug | Fence with no `# doc:` line: DOC-EX-01 finding |
| S-004 | A contributor types an output block by hand after a runnable fence | `test_binding.py` fails: text fence with no output marker | Marker with no example: fails naming the marker line |
| S-005 | A new public name appears in `__all__` | The packer places it; a name on no built page fails `check-reference.mjs` | Packer cannot place a member: build stops naming it |
| S-006 | A contributor runs `task docs:check` | Only the published list is checked; `.agents/`, `.opencode/` and worktrees are never read | A page with no declaration: DOC-TYPE-01 finding |
| S-007 | `deploy-site` runs `task ci:docs` | Builds with no `ocx` binding and no registry, because captures are committed | A Lighthouse budget miss fails the deploy before upload |

## Interface changes

New task targets and one script CLI for contributors. No public SDK surface changes.

::::interface-change[docs capture tasks]{#ic-docs-capture surface=taskfile kind=added compat=compatible}
| Task | Runs |
|---|---|
| `docs:capture` | examples against the `ocx` binding and the seeded registry, then rewrite output fences |
| `docs:capture-check` | the same run, then compare; part of `ci:test` |
| `docs:check` | the six docs checks and markdownlint over explicit files; part of `ci:docs` |

:::example[Planted change turns the gate red]{#ex-capture-red mode=pseudo shape=cli}
```console
$ task docs:capture-check
docs/guide/quickstart.md:<line>: capture for 'quickstart' differs
<unified diff>
exit 1
```
:::
::::

:::evidence[Check fails on a planted change]{#ev-capture-red level=unit source=planned result=not-run covers=ic-docs-capture step=P1.1}
Test: test_check_red_on_planted_change
The contract wave writes it, and step P1.1 makes it pass. Step P5.1 repeats the planted change against the real gate.
:::

::::interface-change[doc_capture.py CLI]{#ic-doc-capture-cli surface=scripts kind=added compat=compatible}
:::example[Rewrite then compare]{#ex-capture-cli mode=pseudo shape=cli}
```console
$ python3 scripts/doc_capture.py --write --captures target/docs/captures docs/guide/quickstart.md README.md
$ python3 scripts/doc_capture.py --check --captures target/docs/captures docs/guide/quickstart.md README.md
exit 0
```
:::
::::

:::evidence[Write is idempotent]{#ev-capture-idem level=unit source=planned result=not-run covers=ic-doc-capture-cli step=P1.1}
Test: test_write_is_idempotent
:::

::::interface-change[test registry wrapper]{#ic-registry-run surface=taskfile kind=changed compat=compatible}
`test:integration` keeps its name and behaviour and delegates to the new internal `test:registry-run`.

:::example[Integration still runs]{#ex-registry-run mode=pseudo shape=cli}
```console
$ task test:integration
== run_bindings: binding=ocx expect=accept binary=<path>
```
:::
::::

:::evidence[Delegation pinned]{#ev-registry-run level=static source=planned result=not-run covers=ic-registry-run step=P3.1}
Test: test_integration_delegates_to_registry_run
:::

:::not-verified{#nv-1}
- The exact `ocx` 0.7.0 CLI flags for package create and push used by `seed.py`. P1.3 reads `--help` of the bound binary.
- Whether theme 0.7.0 changes the DOM cost of a pydocs member. P13.4 calibrates on the built site.
- `griffe` handling of keyword-only dataclass fields and `__all__ +=` (ADR not-verified item). P13.2 probes it first.
:::

## File ownership and order against the rebuild plan

The rebuild plan stays untouched. For every file this plan edits that the rebuild plan also names:

| File | Rebuild plan owner | Order |
|---|---|---|
| `taskfile.yml`, `taskfiles/test.taskfile.yml`, `scripts/tests/test_taskfile.py` | rebuild P3 (merged) | Docs P3 starts when the goal branch shows no uncommitted change to them, and rebases on the tip. No pending rebuild pipeline declares them. Later rebuild integration steps run after this plan and rebase on it. |
| `README.md` | rebuild CW.1 (landed) | Docs P5 rewrites it and keeps the line `Tested with ocx 0.7.0.` that `version_records.py` checks. |
| `docs/reference/api.md` | rebuild CW.1 (landed) | Docs P13 rewrites the framing and keeps the `Tested ocx` and `Minimum ocx` lines. |
| `pyproject.toml`, `conftest.py`, `.github/workflows/*`, `AGENTS.md` | rebuild CW.2, CW.1, none, P14 | Not edited by this plan. |
| `tests/docs/**` | none (rebuild CW.1 deleted all of `tests/`) | New files, owned here only. |
| `site/**`, `docs/**`, `cliff.toml`, `CHANGELOG.md` | none | Owned here only. |

External prerequisites, read by the executor before a pipeline starts. A pipeline whose prerequisite is missing returns `infeasible` and waits.

| Docs pipeline | Needs merged on the goal branch | Why |
|---|---|---|
| P1, P2, P4 | nothing beyond today's tip (`task test:binary` and the `ocx` binding exist) | Pure tooling, theme, and prose against the ADR's names |
| P1, P3 (read-only) | the `registry` marker in `pyproject.toml` survives rebuild P6 | `test_examples.py` marks registry examples with it |
| P3, P12 | nothing beyond today's tip | Taskfile wiring and contributor pages |
| P11 | rebuild P12 (root surface, implies P6) | Its tests read `contract`, `env`, `types` and the `Ocx` method return types |
| P5 to P10 | rebuild P12 (root surface, implies P6 and P8 to P11) | Examples import and run the public API |
| P13 | rebuild P12 | The packer reads the final `__all__` |
| P14 | through P13 | Whole-gate and review pass |

Rebuild P13 (integration tier) is not a prerequisite. The docs harness uses `task test:binary` and the registry task directly.

## Parallelization

| Pipeline | Scope | Expected Files | Wave | Depends on | Marks | Status |
|---|---|---|---|---|---|---|
| P1 | Example harness. Covers C-001, C-003, C-004, C-005, C-006, S-002 | `scripts/doc_capture.py`, `tests/docs/seed.py`, `tests/docs/conftest.py`, `tests/docs/test_examples.py`, `scripts/tests/test_doc_capture.py` (review rounds 1 and 2 added cases) | 1 | none | review | merged |
| P2 | Theme update. Covers C-011 (versions) | `site/package.json`, `site/pnpm-lock.yaml`, `site/pnpm-workspace.yaml`, `site/patches/` | 1 | none | | merged |
| P3 | Gate wiring, docs-instrument. Covers C-007, S-006, S-007 | `taskfile.yml`, `taskfiles/test.taskfile.yml`, `taskfiles/docs.taskfile.yml`, `scripts/tests/test_taskfile.py` | 2 | P1 | | merged |
| P4 | Concept pages. Covers C-008 | `docs/guide/concepts/why-a-wrapper.md`, `docs/guide/concepts/concurrency.md`, `docs/guide/concepts/security.md`, `docs/guide/concepts/errors-and-security.md` | 1 | none | | merged |
| P5 | Start pages and README. Covers C-001, C-002, C-008, S-001, S-002 | `docs/index.md`, `docs/guide/quickstart.md`, `docs/guide/provide-ocx.md`, `docs/guide/bootstrap.md`, `README.md`, `tests/docs/examples/quickstart.py`, `tests/docs/examples/provide-discover.py` | 3 | P1, P3 | | merged |
| P6 | Run-tools pages. Covers C-001, C-002, C-008 | `docs/guide/projects.md`, `docs/guide/run-pinned-tools.md`, `docs/guide/project-environment.md`, `docs/guide/cross-platform.md`, `tests/docs/examples/project-init-add.py`, `tests/docs/examples/project-lock.py`, `tests/docs/examples/pinned-pull.py`, `tests/docs/examples/pinned-exec.py`, `tests/docs/examples/env-entries.py`, `tests/docs/examples/env-compose.py`, `tests/docs/examples/platform-lock.py` | 3 | P1, P3 | | merged |
| P7 | Workflow pages. Covers C-001, C-002, C-008 | `docs/guide/pytest-fixture.md`, `docs/guide/from-subprocess.md`, `docs/guide/publish-a-package.md`, `docs/guide/authoring.md`, `tests/docs/examples/pytest-fixture.py`, `tests/docs/examples/subprocess-after.py`, `tests/docs/examples/publish-push.py` | 3 | P1, P3 | | merged |
| P8 | Error and retry pages. Covers C-001, C-002, C-008, S-001 | `docs/guide/handle-errors.md`, `docs/guide/troubleshooting.md`, `docs/guide/retry-calls.md`, `tests/docs/examples/errors-branch.py`, `tests/docs/examples/errors-outcome.py`, `tests/docs/examples/errors-unknown-detail.py`, `tests/docs/examples/trouble-messages.py`, `tests/docs/examples/retry-delays.py` | 3 | P1, P3 | | merged |
| P9 | Session and async pages. Covers C-001, C-002, C-008 | `docs/guide/session-config.md`, `docs/guide/async-and-cancel.md`, `docs/guide/async.md`, `tests/docs/examples/session-offline.py`, `tests/docs/examples/session-secret.py`, `tests/docs/examples/session-slug.py`, `tests/docs/examples/async-gather.py`, `tests/docs/examples/async-cancel.py` | 3 | P1, P3 | | merged |
| P10 | Integration pages. Covers C-001, C-002, C-008 | `docs/guide/reproducible-ci.md`, `docs/guide/hermetic-ci.md`, `docs/guide/mirror-and-offline.md`, `docs/guide/check-ocx-version.md`, `docs/guide/vendoring.md`, `docs/guide/concepts/compatibility.md`, `tests/docs/examples/ci-lock-check.py`, `tests/docs/examples/hermetic-env.py`, `tests/docs/examples/hermetic-frozen.py`, `tests/docs/examples/version-handshake.py` | 3 | P1, P3 | | merged |
| P11 | Reference pages with bound tests. Covers C-002, C-008, C-009 | `docs/reference/command-map.md`, `docs/reference/environment.md`, `docs/reference/exit-codes.md`, `docs/reference/compatibility-checklist.md`, `tests/docs/reference/test_command_map.py`, `tests/docs/reference/test_environment.py`, `tests/docs/reference/test_exit_codes.py` | 2 | P1 | | merged |
| P12 | Contributing pages and changelog declaration. Covers C-008, C-012 | `docs/contributing/index.md`, `docs/contributing/setup.md`, `docs/contributing/docs.md`, `docs/contributing/generated-layer.md`, `docs/contributing/releasing.md`, `docs/changelog.md`, `cliff.toml`, `CHANGELOG.md` | 3 | P1, P3 | | merged |
| P13 | Site and generated API reference. Covers C-010, C-011, S-005, S-007 | `site/astro.config.mjs`, `site/scripts/gen-content.mjs`, `site/scripts/gen-content.test.mjs`, `site/reference-groups.mjs`, `site/reference-dom.json`, `site/scripts/reference-groups.test.mjs`, `site/scripts/check-reference.mjs`, `site/components/`, `site/lighthouse.budgets.mjs`, `docs/reference/api.md`, `site/sidebar.mjs` (sidebar moved out of the config), `site/src/styles/site.css` (output fence contrast) | 4 | P2, P4, P5, P6, P7, P8, P9, P10, P11, P12 | hard | merged |
| P14 | Whole gate and docs-review round 1. Covers C-003, C-008, S-003, S-004, S-006 | `.agents/reviews/docs-review-s9.md`, `.agents/research/docs-use-cases.md` | 5 | P3, P13 | review | merged |

```mermaid
graph TD
    accTitle: Pipeline waves of the docs rework
    accDescr: Wave 1 runs the harness, theme and concept pages. Wave 2 wires the gate and the reference pages. Wave 3 writes the example pages. Wave 4 builds the site and reference. Wave 5 runs the whole gate and docs-review.
    subgraph W1["Wave 1, starts now"]
        P1[P1 harness]
        P2[P2 theme]
        P4[P4 concepts]
    end
    subgraph W2["Wave 2"]
        P3[P3 gate wiring]
        P11[P11 reference pages]
    end
    subgraph W3["Wave 3, needs rebuild P12 except P12"]
        P5[P5 start]
        P6[P6 run tools]
        P7[P7 workflows]
        P8[P8 errors]
        P9[P9 session, async]
        P10[P10 integrate]
        P12[P12 contributing]
    end
    subgraph W4["Wave 4"]
        P13[P13 site and API reference]
    end
    subgraph W5["Wave 5"]
        P14[P14 gate and review]
    end
    P1 --> P3
    P1 --> P11
    P3 --> P5
    P3 --> P6
    P3 --> P7
    P3 --> P8
    P3 --> P9
    P3 --> P10
    P3 --> P12
    P2 --> P13
    P4 --> P13
    P5 --> P13
    P6 --> P13
    P7 --> P13
    P8 --> P13
    P9 --> P13
    P10 --> P13
    P11 --> P13
    P12 --> P13
    P13 --> P14
    P3 --> P14
```

**Critical path:** P1 → P3 → P6 → P13 → P14. Rebuild P12 gates P6 and P13 from outside.

**Shippable after wave:** 3. Every page, example, capture and the docs gate exist. The site build and the review pass remain.

**Parallelization justification:** P13 joins the site and the API reference, because a green build needs both the new sidebar and the new groups. Page fixes from the review run in the review-fix loop after every pipeline has merged, never inside P14.

## Implementation Steps

> **Contract-first TDD:** the contract wave commits stubs and contract tests. Inside each step the work is Specify, then Implement. **Step feedback** runs only the tests the step wrote or touched, with the narrowest command. The integration gate and the release gate are the run's two full gates.

Shorthand used below: `C=.claude/skills/docs-quality-reference/checks`. `PAGECHECK <files>` means this, run from the repository root, expected exit 0:

```bash
for s in doc_declaration prose page_type landing_check; do python3 $C/$s.py <files> || exit 1; done
```

`DOCS_BASE` is the `Docs-base:` commit of the Status block. `RESIDUE <files>` means `git grep -nE '0\.[0-6]\.[0-9]|\bv0\.[0-2]\b|walking skeleton|legacy|formerly|previously|no longer' -- <files>`, expected to print nothing.

### Contract wave

- [ ] **Stubs:** `scripts/doc_capture.py` with `normalize(text: str, tmp_root: str) -> str`, `markers(page_text: str) -> list[Marker]`, `check(pages, captures) -> int`, `write(pages, captures) -> int`, `main(argv) -> int`, each raising `NotImplementedError`. `tests/docs/seed.py` with `seed(registry: str, binary: str) -> str` raising `NotImplementedError`.
  - Files: `scripts/doc_capture.py`, `tests/docs/seed.py`, `tests/docs/examples/.gitkeep`
  - Public API: C-005 and C-006 signatures. The empty `.gitkeep` makes `--tests tests/docs/examples` resolve before the first example exists.
- [ ] **Contract tests:** `scripts/tests/test_doc_capture.py` pins C-005 with these cases:
  - one case per normalizer rule.
  - `test_check_red_on_planted_change`: a page and a capture differing in one line give exit 1 with page, line and slug.
  - `test_check_red_on_marker_without_capture`, `test_write_is_idempotent`, `test_write_touches_only_marked_fences`.
  - exit 2 on a missing page.

  `tests/docs/test_binding.py` implements C-003 in full. It holds one planted-violation case per clause, built in `tmp_path`.
  - Files: `scripts/tests/test_doc_capture.py`, `tests/docs/test_binding.py`
  - Covers: C-003, C-005, S-002, S-003, S-004

Owner: the contract-wave chain commits these six files. P1 later edits only the two stubs, which sit in its Expected Files.

Check: `uv run pytest tests/docs/test_binding.py -q` passes on today's tree (no `python-run` fence exists yet). `uv run pytest scripts/tests/test_doc_capture.py -q` collects and fails only with `NotImplementedError`.

### Pipeline steps

#### P1 Example harness (starts now)

- [ ] **Step P1.1:** Implement `doc_capture.py`.
  - Files: `scripts/doc_capture.py`
  - Covers: C-005, S-002
  - Failing first: the contract tests in `scripts/tests/test_doc_capture.py`.
  - Details: standard library only. Fence detection follows the `FENCE_RE` rule of `doc_examples.py`. Diff with `difflib.unified_diff`.
  - Verify: `uv run pytest scripts/tests/test_doc_capture.py -q`, all pass.
- [ ] **Step P1.2:** Write the runner, `tests/docs/conftest.py` and `tests/docs/test_examples.py` (C-004).
  - Files: `tests/docs/conftest.py`, `tests/docs/test_examples.py`
  - Covers: C-001, C-004
  - Failing first: write the self-tests first and run them red, since the runner helper does not exist yet. They use fake examples in `tmp_path`. One fails and its message names the citing page. One prints and leaves its capture file. One with `# runner: pytest` runs under pytest.
  - Verify: `OCX_SDK_TEST_BINARY=$(task test:binary BINDING=ocx) uv run pytest tests/docs/test_examples.py -q`, all pass, zero real examples.
- [ ] **Step P1.3:** Implement `seed.py` and the session fixture that seeds once when a `registry` example is selected.
  - Files: `tests/docs/seed.py`, `tests/docs/conftest.py`
  - Covers: C-006
  - Failing first: `test_seed_is_idempotent` (mark `registry`) in `test_examples.py`, run red against the contract-wave stub.
  - Details: read `<binary> package --help` and its subcommands to find create and push. Record the calls in a module docstring. Push for the host platform, and platform-neutral when the CLI offers it.
  - Verify: `docker run -d --rm --name docs-seed -p 127.0.0.1:5000:5000 registry@sha256:a3d8aaa63ed8681a604f1dea0aa03f100d5895b6a58ace528858a7b332415373`, then `OCX_SDK_TEST_REGISTRY=localhost:5000 OCX_INSECURE_REGISTRIES=localhost:5000 OCX_SDK_TEST_BINARY=$(task test:binary BINDING=ocx) uv run pytest tests/docs/test_examples.py -q -m registry`, pass, then `docker rm -f docs-seed`.

#### P2 Theme update (starts now)

- [ ] **Step P2.1:** Bump `@ocx-sh/theme` to 0.7.0 and astro to 7.5.1. Keep starlight 0.42.4. Read `../ocx-sdk-rust/site/patches/@ocx-sh__theme.patch` and copy it only if it fixes a defect this site renders.
  - Files: `site/package.json`, `site/pnpm-lock.yaml`, `site/pnpm-workspace.yaml`, `site/patches/`
  - Covers: C-011
  - Failing first: `grep -q '"@ocx-sh/theme": "0.7.0"' site/package.json` exits 1.
  - Verify: `ocx exec -g docs -- pnpm --dir site install` then `ocx exec -g docs -- pnpm --dir site install --frozen-lockfile && ocx exec -g docs -- pnpm --dir site test`, exit 0. `test -f site/node_modules/@ocx-sh/theme/package.json && grep -q '"version": "0.7.0"' site/node_modules/@ocx-sh/theme/package.json`. The full build stays red until P13, as it is today.

#### P3 Gate wiring, the `docs-instrument` pipeline (after P1)

Precondition: `git status --short taskfile.yml taskfiles scripts/tests/test_taskfile.py` prints nothing on the goal branch.

- [ ] **Step P3.1:** Move the registry block of `test:integration` into an internal `test:registry-run` with a `CMD` variable. `test:integration` calls it with `run_bindings.py`. Remove the shortcut comment, keep the digest comment.
  - Files: `taskfiles/test.taskfile.yml`, `scripts/tests/test_taskfile.py`
  - Covers: C-007
  - Failing first: `test_integration_delegates_to_registry_run` and `test_registry_digest_appears_once` in `scripts/tests/test_taskfile.py`.
  - Verify: `uv run pytest scripts/tests/test_taskfile.py -q` passes. `task --dry test:integration` prints the delegated command.
- [ ] **Step P3.2:** Create `taskfiles/docs.taskfile.yml`, included as `docs`. Move `docs:serve`, `docs:build`, `docs:clean` there unchanged. Add `docs:examples`, `docs:capture`, `docs:capture-check` and `docs:check` per C-007, with `REGISTRY_PORT` defaulting to 5000.
  - Files: `taskfile.yml`, `taskfiles/docs.taskfile.yml`, `scripts/tests/test_taskfile.py`
  - Covers: C-007, S-006
  - Details: `PAGES` defaults to `git ls-files -co --exclude-standard -- 'docs/*.md' 'docs/**/*.md' README.md CHANGELOG.md`, so an untracked new page counts. A caller may pass `PAGES=<files>`. Each check gets these files as arguments, never `--root .` and never a directory. `doc_examples.py --root . --tests tests/docs/examples`. `links_raw.py --root docs` with the `docs/` pages only. markdownlint runs `ocx exec -g docs -- npx --yes markdownlint-cli2@<the pin in ../ocx-sdk-rust/taskfiles/docs.taskfile.yml> --config $C/markdownlint.jsonc`. A comment states why `nav_depth.py` is absent.
  - Failing first: `test_taskfile.py` cases: the four tasks exist, no `--root .` in `docs.taskfile.yml`, every check line passes `{{.PAGES}}`, the old docs task names still resolve.
  - Verify: `uv run pytest scripts/tests/test_taskfile.py -q` passes. `task --list` shows the four new tasks. `task docs:capture-check` exits 0 (no marker exists yet).
- [ ] **Step P3.3:** Compose: `ci:test` runs `docs:capture-check` after `test:integration`. `ci:docs` runs `docs:check`, `docs:build`, `site:lighthouse`. `test:unit` adds `tests/docs --ignore=tests/docs/test_examples.py`.
  - Files: `taskfile.yml`, `taskfiles/test.taskfile.yml`, `scripts/tests/test_taskfile.py`
  - Covers: C-007, S-007
  - Failing first: `test_ci_test_runs_capture_check`, `test_ci_docs_order`, `test_unit_collects_docs_binding`, `test_ci_docs_needs_no_binding`.
  - Details: `test_ci_docs_needs_no_binding` asserts `ci:docs` reaches no `test:binary`, `test:registry-run` or `docs:examples`.
  - Verify: `uv run pytest scripts/tests/test_taskfile.py -q` passes. `for s in doc_declaration prose page_type landing_check doc_examples links_raw; do python3 $C/$s.py --self-test || exit 1; done` exits 0.
  - Precondition: `tests/docs/examples/.gitkeep` from the contract wave exists, so `doc_examples.py --tests tests/docs/examples` gets a real directory. Check with `test -f tests/docs/examples/.gitkeep`.
  - Planted reds, never committed: write a clean scratch page `docs/planted-check.md` (how-to, everyday, three short sentences, one `bash` fence). `task docs:check PAGES=docs/planted-check.md` exits 0.
  - Then plant six violations in it, one at a time. They are an em dash, a 30-word sentence, a removed declaration, a keyless `python-run` fence, a dead `#anchor`, an unknown fence language. Each makes `task docs:check PAGES=docs/planted-check.md` exit 1 naming its rule.
  - A typed `text` fence after a run fence in it makes `uv run pytest tests/docs/test_binding.py` fail. Delete the scratch page afterwards. `git status --short docs` then prints nothing.

#### P4 Concept pages (starts now)

- [ ] **Step P4.1:** Rewrite `why-a-wrapper.md` (also the layering story) and `concurrency.md` as `explanation` pages against the ADR's public names.
  - Files: `docs/guide/concepts/why-a-wrapper.md`, `docs/guide/concepts/concurrency.md`
  - Covers: C-008
  - Failing first: `PAGECHECK` on the two present pages exits 1 (baseline findings).
  - Verify: `PAGECHECK` and `RESIDUE` on both pages.
- [ ] **Step P4.2:** Write `security.md` (T29) and delete `errors-and-security.md`. Its error-class and exit-code content goes to P8.1 and P11.3, which read it with `git show $DOCS_BASE:docs/guide/concepts/errors-and-security.md`.
  - Files: `docs/guide/concepts/security.md`, `docs/guide/concepts/errors-and-security.md`
  - Covers: C-008
  - Failing first: `test -f docs/guide/concepts/security.md` exits 1.
  - Verify: `PAGECHECK` and `RESIDUE` on `security.md`. `git ls-files docs/guide/concepts/errors-and-security.md` prints nothing.

#### Page pipelines P5 to P10 (after P1 and P3, and rebuild P12)

Every page step below follows the same order, which is its failing test first:

1. Write each example file per C-001, with its own assertions after `# doc-end`. `uv run pytest tests/docs/test_binding.py -q` now fails: example cited by no page.
2. Write or rewrite the page per C-002 and C-008, with the seeded declaration lines and the examples of `docs-plan.md` "Usage examples per page".
3. `task docs:capture` fills the output fences. Never type output.
4. Verify: `uv run pytest tests/docs/test_binding.py -q` passes. `task docs:capture-check` exits 0. `PAGECHECK` and `RESIDUE` on the step's pages. `! python3 $C/doc_examples.py --root . --tests tests/docs/examples $(git ls-files -co --exclude-standard 'docs/*.md' 'docs/**/*.md' README.md) | grep -E '<the step slugs>'` exits 0.

#### P5 Start pages and README

- [ ] **Step P5.1:** `quickstart.md` (how-to, first-steps) and `README.md` (readme), both citing `quickstart`. The README keeps `Tested with ocx 0.7.0.`.
  - Files: `docs/guide/quickstart.md`, `README.md`, `tests/docs/examples/quickstart.py`
  - Covers: C-001, C-002, C-008, S-001, S-002
  - Details: DOC-DISC-25 precondition sentence before the first fence. DOC-DISC-16: at most 100 words from the heading to the first fence. Next-reading heading links the parity table.
  - Extra verify, the live planted change: change the `print` in `quickstart.py`. `task docs:capture-check` exits 1 naming both pages and the slug. Revert with `git checkout -- tests/docs/examples/quickstart.py`.
- [ ] **Step P5.2:** `provide-ocx.md` (how-to, first-steps) with `provide-discover` (run) and `provide-ensure` (norun). Delete `bootstrap.md`.
  - Files: `docs/guide/provide-ocx.md`, `docs/guide/bootstrap.md`, `tests/docs/examples/provide-discover.py`
  - Covers: C-001, C-002, C-008
- [ ] **Step P5.3:** `docs/index.md` (landing, first-steps): value claim, precondition sentence, a link menu by task to every Start and Guides page before word 150, `home-install` as a `bash-norun` fence.
  - Files: `docs/index.md`
  - Covers: C-008
  - Failing first: `python3 $C/page_type.py docs/index.md` and `python3 $C/landing_check.py docs/index.md` on the present page, findings recorded.
  - Verify: `PAGECHECK docs/index.md` and `RESIDUE docs/index.md`. Links to pages not yet merged are checked in P14.

#### P6 Run-tools pages (registry examples)

- [ ] **Step P6.1:** `projects.md` with `project-init-add` and `project-lock`.
  - Files: `docs/guide/projects.md`, `tests/docs/examples/project-init-add.py`, `tests/docs/examples/project-lock.py`
  - Covers: C-001, C-002, C-008
- [ ] **Step P6.2:** `run-pinned-tools.md` with `pinned-pull` and `pinned-exec`.
  - Files: `docs/guide/run-pinned-tools.md`, `tests/docs/examples/pinned-pull.py`, `tests/docs/examples/pinned-exec.py`
  - Covers: C-001, C-002, C-008
- [ ] **Step P6.3:** `project-environment.md` (new) with `env-entries` and `env-compose`.
  - Files: `docs/guide/project-environment.md`, `tests/docs/examples/env-entries.py`, `tests/docs/examples/env-compose.py`
  - Covers: C-001, C-002, C-008
- [ ] **Step P6.4:** `cross-platform.md` with `platform-lock`.
  - Files: `docs/guide/cross-platform.md`, `tests/docs/examples/platform-lock.py`
  - Covers: C-001, C-002, C-008

#### P7 Workflow pages

- [ ] **Step P7.1:** `pytest-fixture.md` with `pytest-fixture` (`# runner: pytest`, registry). The output shows the normalized pass line.
  - Files: `docs/guide/pytest-fixture.md`, `tests/docs/examples/pytest-fixture.py`
  - Covers: C-001, C-002, C-008
- [ ] **Step P7.2:** `from-subprocess.md` with `subprocess-before` (norun) and `subprocess-after` (run).
  - Files: `docs/guide/from-subprocess.md`, `tests/docs/examples/subprocess-after.py`
  - Covers: C-001, C-002, C-008
- [ ] **Step P7.3:** `publish-a-package.md` (new) with `publish-push` (registry) and `publish-sign` (norun). Delete `authoring.md`.
  - Files: `docs/guide/publish-a-package.md`, `docs/guide/authoring.md`, `tests/docs/examples/publish-push.py`
  - Covers: C-001, C-002, C-008

#### P8 Error and retry pages

- [ ] **Step P8.1:** `handle-errors.md` (new) with `errors-branch`, `errors-outcome` (command per gap 11) and `errors-unknown-detail`. Branch on exit code and detail slug, never on the message (SDK-ERR-01). Read the old error content with `git show $DOCS_BASE:docs/guide/concepts/errors-and-security.md`.
  - Files: `docs/guide/handle-errors.md`, `tests/docs/examples/errors-branch.py`, `tests/docs/examples/errors-outcome.py`, `tests/docs/examples/errors-unknown-detail.py`
  - Covers: C-001, C-002, C-008
- [ ] **Step P8.2:** `troubleshooting.md`, retyped to `troubleshooting`, with `trouble-messages`. Entry titles start `Error:`, each cause opens "This issue occurs when", entries quote the captured texts.
  - Files: `docs/guide/troubleshooting.md`, `tests/docs/examples/trouble-messages.py`
  - Covers: C-001, C-002, C-008, S-001
- [ ] **Step P8.3:** `retry-calls.md` (new) with `retry-delays` (run) and `retry-run` (norun).
  - Files: `docs/guide/retry-calls.md`, `tests/docs/examples/retry-delays.py`
  - Covers: C-001, C-002, C-008

#### P9 Session and async pages

- [ ] **Step P9.1:** `session-config.md` (new) with `session-offline`, `session-secret`, `session-slug`.
  - Files: `docs/guide/session-config.md`, `tests/docs/examples/session-offline.py`, `tests/docs/examples/session-secret.py`, `tests/docs/examples/session-slug.py`
  - Covers: C-001, C-002, C-008
- [ ] **Step P9.2:** `async-and-cancel.md` (new) with `async-gather`, `async-cancel` (run) and `async-timeout` (norun). Delete `async.md`.
  - Files: `docs/guide/async-and-cancel.md`, `docs/guide/async.md`, `tests/docs/examples/async-gather.py`, `tests/docs/examples/async-cancel.py`
  - Covers: C-001, C-002, C-008

#### P10 Integration pages

- [ ] **Step P10.1:** `reproducible-ci.md` with `ci-lock-check` (registry) and `ci-workflow` (`yaml-norun` is not in MD040, so a `yaml` fence inside the norun marker).
  - Files: `docs/guide/reproducible-ci.md`, `tests/docs/examples/ci-lock-check.py`
  - Covers: C-001, C-002, C-008
- [ ] **Step P10.2:** `hermetic-ci.md` with `hermetic-env` and `hermetic-frozen`.
  - Files: `docs/guide/hermetic-ci.md`, `tests/docs/examples/hermetic-env.py`, `tests/docs/examples/hermetic-frozen.py`
  - Covers: C-001, C-002, C-008
- [ ] **Step P10.3:** `mirror-and-offline.md` (new) from `vendoring.md` and the mirror half of `bootstrap.md` (read with `git show $DOCS_BASE:docs/guide/bootstrap.md`). `mirror-ensure` and `mirror-dist-json` are norun. Delete `vendoring.md`.
  - Files: `docs/guide/mirror-and-offline.md`, `docs/guide/vendoring.md`
  - Covers: C-002, C-008
- [ ] **Step P10.4:** `check-ocx-version.md` (new) with `version-handshake` (run) and `version-refuse` (norun, names no older release). Delete `concepts/compatibility.md`.
  - Files: `docs/guide/check-ocx-version.md`, `docs/guide/concepts/compatibility.md`, `tests/docs/examples/version-handshake.py`
  - Covers: C-001, C-002, C-008

#### P11 Reference pages with bound tests (after P1, and rebuild P6)

- [ ] **Step P11.1:** `command-map.md`: the parity table (DOC-DISC-24), one `##` per command family so the site can split it, `<!-- doc: ref-command-map -->`. Delete `compatibility-checklist.md` (approved by the owner's goal text).
  - Files: `docs/reference/command-map.md`, `docs/reference/compatibility-checklist.md`, `tests/docs/reference/test_command_map.py`
  - Covers: C-002, C-008, C-009
  - Failing first: `test_command_map.py` against the present page.
  - Verify: `uv run pytest tests/docs/reference/test_command_map.py tests/docs/test_binding.py -q` passes. `PAGECHECK` and `RESIDUE` on the page.
- [ ] **Step P11.2:** `environment.md` with `ref-environment`.
  - Files: `docs/reference/environment.md`, `tests/docs/reference/test_environment.py`
  - Covers: C-002, C-008, C-009
  - Verify: as P11.1 with `test_environment.py`.
- [ ] **Step P11.3:** `exit-codes.md` (new) with `ref-exit-codes`. Read the old exit-code content with `git show $DOCS_BASE:docs/guide/concepts/errors-and-security.md`.
  - Files: `docs/reference/exit-codes.md`, `tests/docs/reference/test_exit_codes.py`
  - Covers: C-002, C-008, C-009
  - Verify: as P11.1 with `test_exit_codes.py`.

#### P12 Contributing pages and changelog declaration (after P1 and P3)

- [ ] **Step P12.1:** `docs.md` (T23): the C-001 and C-002 markup, `task docs:capture`, `task docs:capture-check`, `task docs:check`. `docs-binding` is a norun fence.
  - Files: `docs/contributing/docs.md`
  - Covers: C-008
  - Failing first: `PAGECHECK docs/contributing/docs.md` exits 1 today.
  - Verify: `PAGECHECK` and `RESIDUE` on the page.
- [ ] **Step P12.2:** `index.md` (landing, everyday), `setup.md`, `generated-layer.md` (new, `sdkgen-check` norun), `releasing.md` (runbook, prose fixes only), `docs/changelog.md` (declaration kept).
  - Files: `docs/contributing/index.md`, `docs/contributing/setup.md`, `docs/contributing/generated-layer.md`, `docs/contributing/releasing.md`, `docs/changelog.md`
  - Covers: C-008
  - Verify: `PAGECHECK` and `RESIDUE` on the five pages.
- [ ] **Step P12.3:** `cliff.toml` header emits the declaration line. Regenerate `CHANGELOG.md` with `ocx exec -- task changelog`.
  - Files: `cliff.toml`, `CHANGELOG.md`
  - Covers: C-012
  - Failing first: `python3 $C/doc_declaration.py CHANGELOG.md` exits 1.
  - Verify: `head -1 CHANGELOG.md` prints `<!-- doc_type: changelog -->`. `python3 $C/doc_declaration.py CHANGELOG.md` exits 0. A second `task changelog` leaves `git diff --exit-code CHANGELOG.md` at 0.

#### P13 Site and generated API reference (after P2 and every page pipeline, and rebuild P12)

- [ ] **Step P13.1:** Export the page transform of `gen-content.mjs` for testing. Strip C-002 markers. Empty `SPLITS` (refilled in P13.5). `langAlias` for `python-run` and `python-norun`. Sidebar per the IA plan.
  - Files: `site/scripts/gen-content.mjs`, `site/scripts/gen-content.test.mjs`, `site/astro.config.mjs`
  - Covers: C-011
  - Failing first: `gen-content.test.mjs` cases: markers stripped, `# doc:` line kept, declaration stripped, the sidebar slug set equals the IA plan list and each slug matches a file under `docs/`.
  - Verify: `ocx exec -g docs -- pnpm --dir site test` exits 0.
- [ ] **Step P13.2:** Probe `uvx --from griffe==2.3.0 griffe dump ocx_sdk -s src` for keyword-only fields and the `__all__` extension. Then implement `pack()` per C-010. `gen-content.mjs` first writes the dump with `uvx --from griffe==2.3.0 griffe dump ocx_sdk -s ../src` to `site/node_modules/.cache/ocx-sdk-api.json`, and `reference-groups.mjs` reads that file.
  - Files: `site/reference-groups.mjs`, `site/reference-dom.json`, `site/scripts/reference-groups.test.mjs`, `site/scripts/gen-content.mjs`
  - Covers: C-010, S-005
  - Failing first: `reference-groups.test.mjs` cases. `__all__` order is kept, and a page closes before the threshold. An oversized class splits with `cont`. Every name lands on one page, and the same input gives the same output.
  - Details: if the probe misses a field or name, stop as infeasible with the dump excerpt.
  - Verify: `ocx exec -g docs -- pnpm --dir site test` exits 0.
- [ ] **Step P13.3:** `check-reference.mjs` also fails on a public member on no page.
  - Files: `site/scripts/check-reference.mjs`, `site/scripts/reference-groups.test.mjs`
  - Covers: C-010, S-005
  - Failing first: a test with a fixture dump whose member is absent from every page.
  - Verify: `ocx exec -g docs -- pnpm --dir site test` exits 0.
- [ ] **Step P13.4:** Rewrite the framing prose of `docs/reference/api.md` (DOC-TYPE-20), keeping both version lines. Build once, count elements per member kind on one built group page, store the figures and the source page in `reference-dom.json`, rebuild.
  - Files: `docs/reference/api.md`, `site/reference-dom.json`
  - Covers: C-010, C-008
  - Failing first: `PAGECHECK docs/reference/api.md` exits 1 on the present page.
  - Verify: `ocx exec -- task docs:build` exits 0, which includes `pnpm check`. `PAGECHECK docs/reference/api.md`. `uv run python scripts/version_records.py` exits 0.
- [ ] **Step P13.5:** Run `ocx exec -- task site:lighthouse`. A failing reference page gets the compact-table fallback for `<Path>Args` classes and `env` constants (name, type, default). If one still fails, lower `threshold` in `reference-dom.json` until it passes. A failing hand page gets a `SPLITS` entry at a `##` heading.
  - Files: `site/components/`, `site/reference-dom.json`, `site/scripts/gen-content.mjs`, `site/lighthouse.budgets.mjs`
  - Covers: C-010, C-011, S-007
  - Failing first: the first `site:lighthouse` run, its failing pages recorded in the commit body.
  - Verify: `ocx exec -- task site:lighthouse` exits 0 with budgets unchanged (`git diff <base> -- site/lighthouse.budgets.mjs` shows no number change). `ocx exec -- task docs:build` exits 0.

#### P14 Whole gate and docs-review round 1 (after P13)

P14 writes findings only. A pipeline may commit only its declared files, so page fixes run in the review-fix loop under Integration and review.

- [ ] **Step P14.1:** Run the whole docs gate and record every finding with its owning page or example in `.agents/reviews/docs-review-s9.md`.
  - Files: `.agents/reviews/docs-review-s9.md`
  - Covers: C-003, C-008, S-003, S-004, S-006
  - Failing first: none needed. The commands below are the existing gates, each run once.
  - Commands, each result recorded: `ocx exec -- task docs:check`, `ocx exec -- task docs:capture-check`, `ocx exec -- task test:unit`, `ocx exec -- task ci:docs`, the ADR's two residue greps over `docs` and `README.md`, and `grep -rnE '/home/|/tmp/|C:\\' docs README.md` for output fences.
  - Verify: the review file lists each command with its exit code and every finding as `path:line: rule: message`.
- [ ] **Step P14.2:** `docs-review` round 1 over every page of the `PAGES` list. Append its findings to `.agents/reviews/docs-review-s9.md`, grouped by page, MUST first.
  - Files: `.agents/reviews/docs-review-s9.md`
  - Covers: C-008
  - Details: include the reading-heuristic rows DOC-DISC-16, DOC-DISC-24 and DOC-DISC-25 for every first-steps page and the command map.
  - Verify: every page of `PAGES` appears in the file, as `clean` or with findings.
- [ ] **Step P14.3:** Delete `.agents/research/docs-use-cases.md` (ADR Existing files).
  - Files: `.agents/research/docs-use-cases.md`
  - Covers: C-008
  - Failing first: `git ls-files .agents/research/docs-use-cases.md` prints the path.
  - Verify: the same command prints nothing.

### Integration and review

- [ ] All pipelines merged. `site/pnpm-lock.yaml` comes only from P2.
- [ ] Docs review-fix loop, at most 2 rounds, on the feature branch after P14 merges:
  - Round 1: fix every finding of `.agents/reviews/docs-review-s9.md` in the page or example that owns it. Then `ocx exec -- task docs:capture` if an example changed.
  - Round 2 runs only if round 1 changed a file: `docs-review` again over `PAGES`, then fix. Stop after round 2.
  - Exit check, each exit 0: `ocx exec -- task docs:check`, `ocx exec -- task docs:capture-check`, `ocx exec -- task test:unit`, `ocx exec -- task ci:docs`. The residue and path greps print nothing.
  - A planted change to one example's `print` turns `docs:capture-check` red once more, then is reverted.
  - Every inventory path exists with its declared type, or is on the delete list: `head -12 <path> | grep -q 'doc_type: <type>'` for every row.
  - Any finding left after round 2 goes into the review file as a remainder line with its rule ID.
- [ ] Integration gate: `ocx exec -- task verify` green, except a part the rebuild plan still owns and lists as pending.
- [ ] `/hex-review` over the landed range.
- [ ] Hand the rebuild plan's S10 steps the green `ci:docs` and `docs:capture-check`.

## Dependencies

### Code Dependencies

| Package | Version | Purpose |
|---|---|---|
| `@ocx-sh/theme` | 0.7.0 | Site theme, as the Rust SDK site |
| `astro` | 7.5.1 | Paired with theme 0.7.0 in the Rust SDK site |
| `markdownlint-cli2` | the Rust SDK's pin, via `npx --yes` | MD040 and the rest of `markdownlint.jsonc` |
| `griffe` | 2.3.0 (present pin) | API dump for the packer and `check-reference.mjs` |

### Service Dependencies

| Service | Status | Notes |
|---|---|---|
| docker with `registry:2` by digest | Available locally and on the Ubuntu runner | `test:registry-run` |
| `ocx` test binding | Available (`ocx.toml` group `test`) | `task test:binary BINDING=ocx` |
| Chrome for Lighthouse | Installed by `site:lighthouse` | P13.5, P14.1 |

## Rollback Plan

1. Revert the merge commits of this plan on the goal branch, newest first.
2. `task test:integration` returns to its inline registry block with the revert of P3.
3. Verify with `ocx exec -- task ci:test`. `ci:docs` returns to its pre-plan red state.

## Risks

| Risk | Mitigation and fallback |
|---|---|
| Rebuild P12 slips, or the generated names differ from the ADR sketch. | P1 to P4, P11 and P12 proceed without it. A page step meeting a missing name returns infeasible with that name. P14 reconciles prose against the built reference. |
| Seeding or plain-http pulls fail against `registry:2`, so 11 registry examples cannot capture. | P1.3 records the CLI calls it tried. Fallback: those examples become `python-norun` with the reason "needs a registry", listed as a remainder of the review-fix loop. The 18 registry-free examples keep the capture gate. |
| The Lighthouse DOM budget fails after packing, or Chrome is missing. | Compact tables, then a lower `threshold` (converges at one member per page), then `SPLITS` for hand pages. A missing Chrome fails with the install command, and P13.5 stops as infeasible. |
| Page writers exceed 25-word sentences or use banned punctuation. | `PAGECHECK` in every page step, the whole gate in P14.1, and two review rounds. |
| A planted page edit in P3.3 or P5.1 gets committed. | Each planted edit is reverted with `git checkout --` in the same step. The step's verify runs after the revert. |

## Open Questions

None. Every ADR gap is decided above.

## Checklist

### Before Starting

- [x] Spec/ADR approved (ADR proposed, adopted as authority by the owner's goal text of 2026-12-18)
- [ ] Rebuild P12 merged before P5 to P11 and P13
- [x] Feature branch resolved: `hex/sdk-family-rebuild`

### Before PR

- [ ] All tests passing
- [ ] No linting errors
- [ ] Documentation updated
- [ ] Self-review complete

### Before Merge

- [ ] Code review approved
- [ ] The integration gate passes
- [ ] The release gate passes - `/hex-finalize`
- [ ] No merge conflicts

## Notes

### Paste-ready issue for `ocx-sh/grimoire-lore` (text only, the run opens no issue)

```markdown
Title: docs-quality-reference checks: flags, directory arguments and tier spellings disagree with the rule

Found while wiring the docs gate of ocx-sdk-python. Each item names the observed behaviour.

1. `doc_examples.py` has no `--changed-only` and no `--bindings` flag. The rule's gate block, `checks.md` and the DOC-EX-01 and DOC-EX-02 rows name both.
2. `doc_examples.py` hard-codes `RUNNABLE_TIERS = ("run", "runnable", "tested")`. A repository whose fences use other tier words gets no runnable fence checked, silently. There is no knob.
3. `doc_declaration.py` and `doc_examples.py` crash with `IsADirectoryError` on a directory argument. The exit is 1 with a traceback, not 2 with a usage message.
4. `links_raw.py --root docs docs` (the documented form) fails. Paths are not resolved against `--root`, and a directory argument fails.
5. A bare `--root .` scans `.agents/`, `.opencode/` and git worktrees, which DOC-TYPE-31 excludes.
6. `doc_examples.py` reports a page-side missing key as `.:1` instead of the page path and line.
7. A fence-less bound test, as DOC-TYPE-18 asks for a reference page, cannot be cited. Keys are read only from the first 3 lines of a fence or the line before one.
8. `markdownlint.jsonc` MD040 allows `python-norun` and `bash-norun`, while `doc_examples.py` also accepts `no-run`. A `python-no-run` fence passes one check and fails the other. No `-norun` spelling exists for `yaml` or `toml`.
9. The DOC-DISC-24 row names `page_type.py` as its check. `page_type.py` has no parity-table or tier-enum check.
10. `nav_depth.py` reads no Starlight sidebar (`astro.config.*`), although `docs-instrument` lists that file as a generator config. DOC-NAV-01 to 03 then report "not applicable".
```

### Pipeline counts

14 pipelines, 42 steps plus the contract wave: P1 3, P2 1, P3 3, P4 2, P5 3, P6 4, P7 3, P8 3, P9 2, P10 4, P11 3, P12 3, P13 5, P14 3.

### Execution run 1 (2026-12-18)

Scope: the contract wave, P1, P2, P4, P3, P12. P5 to P11, P13 and P14 wait on rebuild P12 and did not start.

Deviations:

- The spine reads the contract wave as merged, because its steps carry no step id. The orchestrator ran it by hand in `.agents/worktrees/wave` and merged it before P1.
- P12 ran in `.agents/worktrees/docs-p12`, not `p12`, because the rebuild plan's pipelines use the same `pN` worktree paths. Its commits carry `Hex-Step:` trailers.
- P12.3 needed a follow-up on `cliff.toml`: docs commits map to `Changed`, merge commits are skipped, and the em dash of older subjects becomes a colon. Without it `prose.py` (DOC-PLAIN-01) and `page_type.py` (DOC-TYPE-37) fail on `CHANGELOG.md`.
- P2 created no `site/patches/`: the Rust SDK theme patch fixes nothing this site renders.

Open findings, carried to the review-fix loop:

- `CHANGELOG.md` fails markdownlint in `docs:check`: MD024 on the repeated per-version category headings, plus MD013, MD034 and MD012 from older entries. MD024 cannot pass with Keep a Changelog headings under the shared `markdownlint.jsonc`. Needs `siblings_only` upstream or a project override.
- `cliff.toml` is marked template-owned (`ocx-sh/conventions`). A `task copier:update` reverts the declaration header and the category mapping until upstream carries them.
- `docs/guide/concepts/why-a-wrapper.md` and `concurrency.md` link `compatibility.md`, which P10.4 deletes. `security.md` links pages P5, P8, P10 and P11 write. P14 checks the links.
- `docs/contributing/releasing.md` does not mention the verify-deep gate that `release:prepare` applies (prose-only step, out of scope).
- `docs/contributing/setup.md` dropped the direnv section: `.envrc` is not tracked, although `AGENTS.md` says it is.
- P1 round 2: `seed()` probes `index list` before a push. A missing tag inside an existing repository was not probed.

### Execution run 3 (2026-12-18, resumed after the run-2 orchestrator stalled)

Rows P5 to P11 corrected from `pending` to `merged` from the merge commits; the spine agreed. P13 and P14 merged in this run.

Done:

- P13.4 and P13.5 on `hex/plan-docs-rework--p13` (rebased on the goal tip first), merged as 6d18c73. `docs:build` and `site:test` exit 0, budgets unchanged.
- Defects merged as f382cd9: `task types` (4 errors, examples fixed and recaptured), `cliff.toml` restored byte for byte to the template (40d0217), internal links of the concept pages, pages following the regenerated tree (BootstrapError, Secret pickling, types-only `Unknown`).
- docs-review rounds 1 and 2 over every page (8 merges), the provision `force` and https-proxy follow-up, the API framing fix and P14.3, merged up to fcc8fbc. Record: [docs-review-s9.md](../reviews/docs-review-s9.md).

Deviations:

- Gap decision 9 and C-012 corrected: the template `cliff.toml` carries no declaration, so the repo-owned `changelog` task and the `release:validate` hook add the line after git-cliff. `CHANGELOG.md` is scoped off `prose.py`, `page_type.py` and markdownlint in one variable (`HAND_PAGES`), per DOC-TYPE-31.
- P13 files outside its row (`site/sidebar.mjs`, `site/src/styles/site.css`) are now listed in the row. P13 also changed one line of `docs/contributing/docs.md` (P12's page) to name the moved sidebar module.
- P13.5: the plan's compact-table fallback for `env` constants became an ellipsis for constant values over 3000 characters of JSON (`env.PUBLIC` only). `SPLITS` split `handle-errors` and `command-map`; the API index splits into parts of at most 90 rows.
- `reference-dom.json` is calibrated from all 94 reference pages of one build, not one page: the five member kinds cannot be separated on a single page.
- The API index marker is the comment `<!-- api-index -->`, not `<Autodoc>`, so markdownlint MD033 passes on `api.md`.
- P14 ran as review-and-fix branches per page group, not as one findings-only pipeline, and its whole gate ran after both rounds.
- `/hex-review` over the landed range did not run: the run brief names `docs-review` as this run's review.

Closing review round 2 of the main session ([record](../reviews/review_hex-sdk-family-rebuild-docs-r2-fcc8fbc2.md)) found 11 defects; all fixed in run 3 after fcc8fbc:

- Command-map part 3 took the main page's slug (`index`); renamed `index-commands`, back link kept under the base, a unique-slug test and a built-page check added.
- Pages corrected against the code: `Raw` named where a command returns no report (README, quickstart), README badges, generator page (published image, `ocx.toml` and `ocx.lock` steps before `sdkgen:repin`, proved a no-op on the current tag), `check-ocx-version.md` (equal contract versions, `PinRejectedError`), `api.md` (which errors keep a cause), test tiers in `why-a-wrapper.md`, explicit `force` in `provide-ocx.md`.
- `check-reference.mjs` also fails on a rendered member that is not public; `src/ocx_sdk/session.py` gained `__all__` (another track's file, smallest edit, own commit).
- `site:test` runs in `ci:docs`, so in `verify` and the CI docs job.
- Deviation: the Lighthouse upload step could not go into `verify-basic.yml`, which is template-owned (`baseline:check` turns red). `site/scripts/lighthouse.mjs` writes its reports to `target/reports/lighthouse/` instead, which that workflow's existing `if: always()` step uploads.
- `AGENTS.md` lists the `sdkgen` package (another track's file, own commit).

Open findings:

- Final gate at 11d0b46: every command of the run brief exits 0, and Lighthouse passes 522 of 522 pages with budgets unchanged ([record](../reviews/docs-review-s9.md)).
- The site builds 522 pages, 487 of them API reference pages. A serial `task site:lighthouse` takes about 2 hours, so `ci:docs` in the deploy workflow will run that long.
- Chromium needs system libraries that this machine lacks. The local Lighthouse runs used libraries extracted into a scratch directory (`LD_LIBRARY_PATH`, `CHROME_PATH`).
- `docs/guide/concepts/security.md` states `ocx` behaviour this repository cannot check (DOC-ACC-01, reading heuristic).

### Paste-ready issue for `ocx-sh/conventions` (text only, the run opens no issue)

```markdown
# cliff.toml template output fails the docs-quality gate

The `cliff.toml` the baseline ships generates a `CHANGELOG.md` that fails the docs rule set. The adopter (ocx-sdk-python) adds the declaration line in its repo-owned `changelog` task and `release:validate` hook, and scopes `CHANGELOG.md` off the prose, page-type and markdownlint checks until the template changes. Findings from running each check on the generated file:

1. DOC-TYPE-01: the header has no `<!-- doc_type: changelog -->` line. Add it as the first header line, so adopters need no post-processing step.
2. MD013 (line length): subjects longer than 80 columns. Add `<!-- markdownlint-disable MD013 -->` to the header, or ship a `MD013` override for `CHANGELOG.md`.
3. MD034 (bare URLs) and MD054 (link style): the footer emits reference definitions with bare URLs, and a trailing blank pair trips MD012. Drop the `footer` block and use plain `## 1.2.3 - date` headings, or emit inline links.
4. MD012 (multiple blanks): the footer loop leaves two consecutive blank lines at the end. Fixed by dropping the footer, or by trimming it.
5. DOC-PLAIN-01: em dashes in older commit subjects. Add `commit_preprocessors = [{ pattern = " — ", replace = ": " }]`.
6. DOC-PLAIN-01 (semicolon) and DOC-PLAIN-11 (time-relative word such as "newest") come from commit subjects. A template cannot fix them. Either exempt the changelog from `prose.py` or document the exemption.
7. Documentation category: the `^doc` parser emits `### Documentation`, which Keep a Changelog 1.1.0 does not define (DOC-TYPE-37). Map it to `Changed`.
8. Merge commits: add `{ message = "(?i)^merge", skip = true }` so merge subjects do not enter the file.
```
