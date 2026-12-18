# Research: State inventory of ocx-sdk-python before the family rebuild

## Metadata

**Date:** 2026-12-17
**Domain:** packaging
**Triggered by:** discussion `.agents/discussions/sdk-family-rebuild.md` (rebuild of ocx-sdk-python on the SDK family contract and ocx 0.7.0)
**Expires:** 2027-03-17

## Direct Answer

- The hand-written SDK is 11,657 lines in 13 files under `src/ocx_sdk/`. `src/ocx_sdk/_client.py` (3741) and `src/ocx_sdk/_results.py` (3039) are 58% of it. `dependencies = []` in `pyproject.toml`.
- `main` (`48f9af3`) pins ocx 0.6.2: `src/ocx_sdk/_types.py:30,33` set `TESTED_OCX_VERSION` and `MIN_SUPPORTED` to `"0.6.2"`. Branch `chore/ocx-0-7-0` (worktree, no PR, 5 commits ahead of `origin/main`) already sets both to `"0.7.0"`.
- Old-version residue concentrates in: `src/ocx_sdk/_client.py` (39 hits, rename tables at 130-158, compat gate at 201-857), `src/ocx_sdk/_results.py`, `tests/unit/test_results.py` (57), `tests/unit/test_client.py` (47), `tests/fixtures/contract/reports.v1.json` (41), `.claude/artifacts/*` (8 design and plan files, 1604-line 0.6 plan), and plan-ID tags (`WP`, `S-`, `C-`, `D`) in about 56-107 lines per category in `tests/`.
- Releases `0.1.0` and `0.2.0` are published (tags, GitHub releases, `release.yml` ran green, `publish-pypi` ran). `AGENTS.md` "Not published yet" is stale.
- Open work: PR #35 (spawn spec, open, mergeable), issue #27 (exit-code collapse, open), six open dependabot PRs (#21-#26), the unmerged `chore/ocx-0-7-0` branch, and four stale feature branches.
- Wrap-contract gaps: no generator backend, no corpus conformance tests, no handshake, no `sdkgen`/`ocx` tool entry in `ocx.toml`.

## 1. Module map

`src/ocx_sdk/`, 11,657 lines in total.

| File | Lines | Responsibility | Public symbols (all in `__all__`) |
|---|---|---|---|
| `src/ocx_sdk/__init__.py` | 315 | Curated re-exports, `__version__` | the full `__all__` list |
| `src/ocx_sdk/bootstrap.py` | 29 | Public submodule | `ensure`, `DistSource` |
| `src/ocx_sdk/_client.py` | 3741 | `Ocx`, `_Runner`, `Project` (861), `PackageCommands` (1471), `ConfigCommands` (3371), `PatchCommands` (3461); argv helpers (3494+); version-compat gate | `Ocx`, `Project`, `PackageCommands`, `ConfigCommands`, `PatchCommands`, `UNSET`, `LazyMode`, `Forge`, `Transport`, `Resolve`, `MaybeRetry`, `MaybeTimeout` |
| `src/ocx_sdk/_results.py` | 3039 | 64 frozen result classes, parsers, `error_envelope`, `partial_report`, `tolerated_report` | about 60 result structs plus the three functions |
| `src/ocx_sdk/_bootstrap.py` | 874 | `ensure`, `discover`, `uname_to_triple`, verified cache, archive extraction | `ensure` |
| `src/ocx_sdk/_dist.py` | 935 | `dist.json` manifest, https-only fetch, redirect policy, digest checks | `DistSource` |
| `src/ocx_sdk/_process.py` | 844 | Spawn lifecycle (`run_command`, `spawn`, async variants), timeouts, kill ladder, SIGINT forwarding | none (internal) |
| `src/ocx_sdk/_errors.py` | 391 | `ExitCode`, the exception tree, `_EXIT_CODE_ERRORS` at line 373 | `ExitCode`, `OcxError` and 25 subclasses, including `VersionCompatError` |
| `src/ocx_sdk/_env.py` | 490 | Spawn-env assembly, `OCX_AUTH_*` building, `_registry_slug`, redaction | none |
| `src/ocx_sdk/_envmodel.py` | 264 | `[env]` merge (`merge`, `ComposedEnv`) | `ComposedEnv` |
| `src/ocx_sdk/_types.py` | 299 | `TESTED_OCX_VERSION`, `MIN_SUPPORTED`, `HostEnv`, `ConstVar`/`PathVar`/`ListVar`, `PackageRef`, `RetryPolicy`, auth types | all of those |
| `src/ocx_sdk/_config.py` | 262 | `OcxConfig`, `ConfigOverrides` | both |
| `src/ocx_sdk/_retry.py` | 174 | `run_with_retry`, `run_with_retry_async` | none |

`__all__` was not diffed symbol by symbol. The `_client`, `_results`, `_errors` and `_types` names above all appear in the `src/ocx_sdk/__init__.py` import blocks.

Working-tree check (verified): `git status --short` filtered for anything outside `.claude/`, `.agents/skills/`, `.opencode/`, `grimoire.*` and `.serena/` returns nothing.

## 2. Old-version residue

### Pins of the ocx binary (verified)

| Where | Value |
|---|---|
| `src/ocx_sdk/_types.py:30,33` | `TESTED_OCX_VERSION` and `MIN_SUPPORTED` both `"0.6.2"` on `main`. Branch `chore/ocx-0-7-0` sets both to `"0.7.0"`. |
| `taskfile.yml:121-134` | Contract and acceptance tiers read `TESTED_OCX_VERSION` and export it as `OCX_INSTALL_VERSION` and `OCX_TEST_VERSIONS`. |
| `taskfile.yml:81` | Scheduled nightly canary runs `OCX_TEST_VERSIONS=latest`. |
| `ocx.toml` | No `ocx` entry. `ocx.lock:5` says `generated_by = "ocx 0.6.5"`. |
| `.github/workflows/` | Only `setup-ocx` use is `release.yml:35`. `verify-*` and `deploy-site.yml` use `ocx-sh/conventions/.github/actions/setup@723b544`. |
| `docs/guide/bootstrap.md:63`, `docs/guide/reproducible-ci.md:24,43`, `docs/guide/hermetic-ci.md:54`, `src/ocx_sdk/bootstrap.py:14` | Examples hard-code `ensure(version="0.6.2")`. |
| `docs/guide/quickstart.md:30` | "for example `0.6.5`". |
| `docs/guide/vendoring.md:28` | `0.6.0` in a manifest sample. |
| `tests/fixtures/contract/README.md:17` | `reports.v1.json` generated 2026-09-13 from ocx `main` at `c17b6058`, "0.6.2 content, not tagged yet". |
| `tests/unit/test_types.py:398-399` | Asserts both constants equal 0.6.2. |
| `tests/unit/test_bootstrap.py`, `tests/unit/test_dist.py` | Fixture versions `0.5.8`, `0.5.7`, `0.6.0`. |

### Hits by classification

Totals come from a case-insensitive grep over the whole tree. They include `.claude/rules` and `.claude/artifacts`, because `--exclude-dir=skills` did not exclude `.claude/skills`. `S-0\d` has 363 hits in 57 files, mostly plan artifacts and skill text.

Raw pattern totals (lines / files): `0\.5` 298/51, `0\.6` 215/46, `legacy` 61/35, `compat` 135/53, `deprecat` 71/37, `formerly` 0/0, `previously` 31/24, `no longer` 60/45, `used to` 53/41, `older` 105/54, `before ocx` 4/4, `since ocx` 1/1, `as of` 32/24, `migrat` 77/48, `fallback` 88/48, `shim` 73/34, `ocx#\d+` 13/8, `walking skeleton` 2/2, `v0\.1` 98/34, `S-0\d` 363/57.

| Class | Where | Count |
|---|---|---|
| (a) Runtime branch on binary version or capability | The compat gate: `src/ocx_sdk/_client.py` `_CompatCell` (201), `_Runner` probe (814-857), `_core()` (3734), `VersionCompatError` (`src/ocx_sdk/_errors.py:354-368`). It raises below `MIN_SUPPORTED` and logs at debug above `TESTED_OCX_VERSION`. `src/ocx_sdk/_bootstrap.py:631-649` `_version_key` is a second version comparison, used to pick a release. | 3 sites |
| (a) Rename shims | `src/ocx_sdk/_client.py:130-158`: `_RESERVED` and `_PROJECT_RESERVED` hold messages for removed names (`run` to `exec`, "ocx 0.6", "v0.1 SDK"). | 2 tables |
| (b) Comments and docstrings narrating history | About 120 lines in `src/`: `v0.1 C-0xx` module headers on `_client`, `_config`, `_env`, `_process`, `_results`. `C-0xx` 56 times, `D\d` 87. Examples: `src/ocx_sdk/_client.py:1516-1518` and `2015-2017` ("0.6 verifies... call against a 0.5.x binary succeeded"); `src/ocx_sdk/_results.py:343-350`, `1483`, `2549-2550` (0.6.1/0.6.2 schema history, `ocx-sh/ocx#460`); `src/ocx_sdk/_errors.py:243-279` (exits 82-86); `src/ocx_sdk/_process.py:343-350` ("unsupported in v0.1"); `src/ocx_sdk/_client.py:602,1347,1739` ("v0.1 refuses"). | ~120 lines |
| (c) Tests and fixtures for old shapes | `tests/unit/test_results.py` (57 hits; provenance docstring at 11-60 about 0.5.8/0.6.0/0.6.1 captures), `tests/unit/test_client.py` (47; 568-590 test a 0.5.8 floor), `tests/unit/test_dist.py` (27), `tests/unit/test_bootstrap.py` (21), `tests/unit/test_errors.py` (20), `tests/unit/test_process.py` (15), `tests/unit/test_types.py` (14), `tests/unit/test_env.py` (9). `tests/fixtures/slug_fixtures.json:7` (ocx 0.5.8). `tests/fixtures/cli/about.json`, `tests/fixtures/cli/status.json` (0.5.8). `tests/fixtures/cli/author_flow.sh:3,69`. `tests/fixtures/contract/reports.v1.json` (41). `tests/contract/test_exit_codes_contract.py:165,274-276` (0.5.3, 0.6.0, 0.6.1). Plan-ID tags in tests: `WP\d+` 107 lines, `C-0xx` 72, `\bD\d+\b` 64, `S-0xx` 56, `v0\.1` 24, `design §` 17. In `src/`: `C-0xx` 56, `D\d` 87, `v0\.1` 16, `design §` 3, `WP` 2, `S-0xx` 1. In fixtures: `C-0xx` 60. In docs: `v0\.1` 4. | 400+ lines |
| (c) Config | `.gitleaks.toml:4` ("live ocx 0.6.0 captures") and an allowlist entry. `codecov.yml` comment says "local fail_under=80" while `pyproject.toml` has 100. `pyproject.toml:82` and `conftest.py:4` say "S-007". | 4 |
| (d) Docs | `docs/guide/concepts/compatibility.md` (9 hits; the page is about supported ranges), `docs/reference/compatibility-checklist.md` (6; "ship in v0.1", "re-verified against 0.6.2 on 2026-09-13"), `docs/guide/concepts/errors-and-security.md:45,80,84-88` ("Since 0.6.1", "used to pass", "this SDK's 0.2.0 floor bump"), `docs/guide/concepts/concurrency.md:31,121` ("in v0.1"), `docs/reference/command-map.md:19` ("before ocx 0.6"), `README.md:83-84`, `docs/index.md:18`. | ~35 lines |
| (e) Planning artifacts | `.claude/artifacts/plan-0.2.0-ocx-0.6-adoption.md` (89 hits, 1604 lines), `.claude/artifacts/sdk-design.md` (38), `.claude/artifacts/sdk-v01-plan.md` (22), `.claude/artifacts/research-ocx-cli-contracts.md` (13), `.claude/artifacts/research-scaffold-state.md` (4), `.agents/memory/hex.md` (8), `.agents/research/docs-use-cases.md` (9). | 7 files |
| (f) False positives | `site/pnpm-lock.yaml` (227), `uv.lock`, `src/ocx_sdk/_dist.py:118` (`v0.5.8` docstring example), `src/ocx_sdk/_bootstrap.py:183` ("older than the caller allows"), "shim" as the ocx shim kind (`src/ocx_sdk/_results.py:1102`), `ocx.toml:7` (`prek 0.5.5`), `site/package.json` (`@ocx-sh/theme 0.5.0`), `.serena/project.yml` (12). | many |

`walking skeleton` appears in `AGENTS.md` and `.claude/artifacts/sdk-v01-plan.md`.

Worst offenders by hits (excluding lockfiles and agent skill text): `.claude/artifacts/plan-0.2.0-ocx-0.6-adoption.md` (89), `tests/unit/test_results.py` (57), `tests/unit/test_client.py` (47), `tests/fixtures/contract/reports.v1.json` (41), `src/ocx_sdk/_client.py` (39), `.claude/artifacts/sdk-design.md` (38), `tests/unit/test_dist.py` (27).

## 3. Wrap violations (SDK-WRAP-01)

| File:function (lines) | What it reimplements | Would a generated layer replace it? (inferred) |
|---|---|---|
| `src/ocx_sdk/_envmodel.py` `merge` (141), `_reconcile_separators` (190), `_move_to_front` (236), `_append_unique` (247), `ComposedEnv` (61) | The `[env]` merge. | No. `.claude/skills/ocx-sdk-reference/languages.md` carves it out for Python. |
| `src/ocx_sdk/_env.py` `_registry_slug` (450), `_NON_ALNUM` (91) | ocx `to_slug`, to build `OCX_AUTH_<SLUG>_*` names. | No (second carve-out). |
| `src/ocx_sdk/_env.py` `serialize_env_value` (387), `_VALID_ENV_KEY` (97), `_NEUTRALIZED_KEYS` (53-60), `_AUTH_SUFFIXES` (76), `_FORGE_SECRETS` (79) | Env var names and value grammar. | Spawn table, so yes. |
| `src/ocx_sdk/_env.py` `build_spawn_env` (132), `_apply_config` (222), `_apply_auth` (320), `_clear_claimed_triples` (360) | How the child environment is built. | Yes. PR #35 rewrites it to the spawn spec `spawn/cases.json`. |
| `src/ocx_sdk/_bootstrap.py` `uname_to_triple` (106) | uname to cargo-dist target triple. | No. Provisioning (SDK-PROV-01). |
| `src/ocx_sdk/_bootstrap.py` `_version_key` (631) and `src/ocx_sdk/_client.py` `_core` (3734) | Two separate ocx version comparisons. | Idiom layer. The `_core` gate stands in for the SDK-VER-01 handshake. |
| `src/ocx_sdk/_client.py` `_digest_without_tag` (3700) | A partial identifier-shape check. Docstring says "not a second identifier parser". | A reading-heuristic WRAP-01 hit. |
| `src/ocx_sdk/_client.py` argv helpers (3494-3700): `_flag`, `_switch`, `_toggle`, `_repeated`, `_records_flags`, `_forge_flags`, `_env_flags`, `_sweep`, `_signing_guards`, `_identity_guards`, `_read_side_format`, `_no_rekor_upload_needs_key` | Hand-built argv and client-side refusal guards that mirror ocx clap rules. | Yes (commands layer). |
| `src/ocx_sdk/_client.py` per-command methods (about 3,000 lines) | One hand-written method per ocx command. | Yes (commands layer). |
| `src/ocx_sdk/_process.py` `compose_argv` (157) | Argv composition. | Yes (process layer). |
| `src/ocx_sdk/_errors.py` `ExitCode` (28-52) and `_EXIT_CODE_ERRORS` (373) | Exit-code table. | Yes (exit tables). |
| `src/ocx_sdk/_results.py` 64 classes and parsers, `_need`/`_object`/`_decode`, `_envelope` (295), `_is_envelope` (319), `error_envelope` (380) | Wire types and the error envelope. | Yes (types and decode, SDK-DEC-01). |
| `src/ocx_sdk/_types.py` `PackageRef` (218) | Carries an identifier verbatim, no parsing. | Compliant. |

Idiom layer (stays hand-written, inferred):
- `src/ocx_sdk/_retry.py` (SDK-RETRY-01) and `RetryPolicy` in `src/ocx_sdk/_types.py`.
- `src/ocx_sdk/_config.py` and `src/ocx_sdk/_env.py` redaction (session config, SDK-SURF-01).
- `src/ocx_sdk/_bootstrap.py` and `src/ocx_sdk/_dist.py` (provision).
- `src/ocx_sdk/_process.py` lifecycle: timeouts, kill ladder, stdin, `on_log`.

`dependencies = []` in `pyproject.toml`, so SDK-IDIOM-01 holds by reading. `.claude/skills/ocx-sdk-reference/languages.md` says: no generator backend, no corpus conformance harness, no handshake or older-binary test, no API-diff tool for Python.

## 4. Tests

Coverage gate: `[tool.coverage.report] fail_under = 100`, branch coverage on, source `ocx_sdk` (`pyproject.toml`), enforced by `task cov:report` inside `ci:test`.

Counts are `def test_` lines; a parametrized test counts once. The pytest-collected item count was not measured.

Unit tier (`tests/unit/`, 633 tests):

| File | Tests | Lines |
|---|---|---|
| `tests/unit/test_client.py` | 131 | 2686 |
| `tests/unit/test_results.py` | 110 | 2715 |
| `tests/unit/test_process.py` | 75 | 1168 |
| `tests/unit/test_dist.py` | 69 | 953 |
| `tests/unit/test_env.py` | 61 | 915 |
| `tests/unit/test_bootstrap.py` | 60 | 910 |
| `tests/unit/test_types.py` | 44 | 403 |
| `tests/unit/test_errors.py` | 36 | 517 |
| `tests/unit/test_retry.py` | 29 | 391 |
| `tests/unit/test_envmodel.py` | 28 | 301 |
| `tests/unit/test_config.py` | 14 | 175 |
| `tests/unit/test_public_surface.py` | 10 | 172 |
| `tests/unit/test_wire_contract.py` | 5 | 218 |

`tests/test_version.py`: 3 tests.

Contract tier (`tests/contract/`, 34 tests, armed by `OCX_SDK_CONTRACT=1`): `test_surface_contract.py` 11, `test_env_contract.py` 7, `test_exit_codes_contract.py` 6, `test_process_contract.py` 6, `test_bootstrap_contract.py` 4. Plus `conftest.py` and `_helpers.py`.

Acceptance tier (`tests/acceptance/`, 11 tests, armed by `OCX_SDK_ACCEPTANCE=1`, needs docker): `test_author_consumer_flow.py` 7, `test_env_activation_flow.py` 2, `test_cascade_flow.py` 1, `test_schema_drift.py` 1 (compares `tests/fixtures/contract/reports.v1.json` to the published URL; network).

Sybil doc tests: the root `conftest.py` collects `docs/**/*.md` and `README.md` with five fence kinds, and `src` docstrings separately.

| Fence | Behaviour |
|---|---|
| `python` | Runs. |
| `python-contract` | Gated on `OCX_SDK_CONTRACT`. |
| `python-acceptance` | Gated on `OCX_SDK_ACCEPTANCE`. |
| `python-no-run` | Compile-only. |
| `>>>` doctests | Run. |

Docstring `python` fences are compile-only. `testpaths` in `pyproject.toml`: `tests`, `docs`, `README.md`, `src`.

Fixtures under `tests/fixtures/`:

| Path | Contents and source |
|---|---|
| `tests/fixtures/cli/` | 70 files, 336K: `--help` text and JSON captures. Per `.agents/memory/hex.md`, provenance only, loaded by no test. `lychee` excludes it. |
| `tests/fixtures/results/` | 51 JSON files plus `partial/` (4): the specification for `tests/unit/test_results.py`. Mostly live captures at 0.5.8/0.6.0/0.6.1. |
| `tests/fixtures/contract/reports.v1.json` | 276K. Generated by `cargo run -p ocx_schema -- reports`, never edited. Pinned by `tests/unit/test_wire_contract.py`. |
| `tests/fixtures/slug_fixtures.json` | Extracted from the ocx source at tag v0.5.8. |
| `tests/fixtures/tls/test-ca.pem` | Throwaway public cert, no private key. Used by `tests/unit/test_dist.py` `ca_bundle_opener`. |

Docker: `docker/compose.yml` runs two `registry:2` containers: `plain` on 127.0.0.1:5010 (plaintext HTTP) and `authed` on 127.0.0.1:5011 (htpasswd behind self-signed TLS). `docker/auth/htpasswd` is tracked (bcrypt, user `testuser`). `docker/certs/generate.sh` is tracked and writes the TLS material at test time. The password `acceptance-only-not-a-secret` is in `tests/acceptance/conftest.py`.

Contract-tier binary selection:
- `tests/conftest.py` defines the `ocx_exe` fixture, which reads `OCX_TEST_VERSIONS`.
- A comma-separated list provisions each version through `bootstrap.ensure(version=..., cache_dir=tmp)`. `latest` means the stable channel.
- Unset means the discovered `Ocx().exe`.
- `task test:contract` sets `OCX_TEST_VERSIONS` and `OCX_INSTALL_VERSION` to `TESTED_OCX_VERSION`.

## 5. Build and CI

`taskfile.yml`:
- `verify` runs `ci:lint`, `ci:test`, `lock:check`, `baseline:check`, `secrets`.
- `ci:test` runs unit tests under coverage, then the coverage report, then `test:contract` (`tests/contract docs README.md`).
- `ci:docs` builds the site and runs Lighthouse.
- `ci:deep` runs unit tests on Python 3.12/3.13/3.14, then on Linux the acceptance tier, the `latest` canary (non-blocking, schedule only) and `lint:links`.
- Others: `format`, `lint`, `types`, `docs:*`, `site:*`, `build`, `changelog`.

`taskfiles/baseline.taskfile.yml` (246 lines, template-owned): `setup`, `hooks:install`, `hooks:commit-msg`, `hooks:repo-pre-commit`, `lock:check`, `grim:check`, `secrets`, `workflows:lint`, `baseline:check`, `release:prepare`, `release:run`, `copier:update`.

`.taskrc.yml`: `interactive: true`, `failfast: true`.

`.pre-commit-config.yaml`: three local hooks: gitleaks on staged changes, a conventional-commit check, optional `hooks:repo-pre-commit`.

Workflows (`.github/workflows/`):

| Workflow | What it runs |
|---|---|
| `verify-basic.yml` | `lint` job (`ci:lint`, `lock:check`, `baseline:check`, `secrets`, `workflows:lint`), `test` job (`ci:test`, JUnit report), `docs` job (`ci:docs`), `basic-gate`. |
| `verify-deep.yml` | Matrix ubuntu, macos, windows running `ci:deep`. On a schedule or the `run-deep` label. Plus `nightly-red`. |
| `release.yml` | `build` job: tag-to-pyproject check, `task verify`, `task build`. `publish-pypi` job on a tag, `pypi` environment, OIDC. |
| `deploy-site.yml` | `task ci:docs`, then `ocx-sh/website` deploy action v0.3.0, environment `ocx.sh`. |
| `claude.yml` | PR review plus `@claude` handlers. |
| `issues.yml` | Discord ping for outsider issues. |

All except `release.yml` carry the "ocx-baseline: template-owned" header.

Other config:
- `codecov.yml`: comment says "fail_under=80" (stale versus 100).
- `lychee.toml`: excludes ocx.sh/integrations/python and self-links.
- `renovate.json`: extends `ocx-sh/conventions//renovate/default#723b544...`.
- `.copier-answers.yml`: `_commit: v0.3.1-1-g723b544` (differs from the v0.1.0-18 stated in the brief), `_src_path` `ocx-sh/conventions`, languages python, `deep_os` ubuntu/macos/windows.

`ocx.toml` pins:

| Group | Tools |
|---|---|
| default | task 3.53.1 |
| lint | prek 0.5.5, uv 0.13.0, actionlint 1.7.12, lychee 0.24.2, gitleaks 8.30.1, grim 0.14.3 |
| test | uv 0.13.0 |
| release | git-cliff 2.14.2 |
| docs | uv 0.13.0, node 24.21.0, pnpm 11.28.5 |

No `sdkgen`, `ocx` or `ocx-previous` entry (verified).

## 6. Agent config

- `AGENTS.md` is the repo guide; `CLAUDE.md` is only `@AGENTS.md`. `AGENTS.md` describes a "full v0.1 walking skeleton", says "Not published yet" (stale, see section 8), and lists `architecture.md` in its rule catalog but not the installed `ocx-sdk.md` rule.
- `grimoire.toml`: six bundles from `ghcr.io/ocx-sh/lore/*:latest` (code-docs-essentials, docs-essentials, ocx-theme, python-essentials, typescript-essentials, ocx-sdk-essentials). Clients: claude, codex, opencode.
- Repo-owned under `agent-config/` (skills `commit`; rules architecture, quality-core, quality-python, quality-security, quality-tests, subsystem-ci, subsystem-taskfiles, workflow-bugfix, workflow-feature, workflow-git, workflow-intent, workflow-refactor). Everything else under `.claude/skills` and `.agents/skills` is installed from bundles, including `ocx-sdk-reference` (4 files, 213 lines).

`agent-config/*`:

| File | Lines | Summary |
|---|---|---|
| `agent-config/architecture.md` | 191 | ocx-sdk architecture invariants, the governing design doc |
| `agent-config/quality-core.md` | 169 | Code quality standards (SOLID, DRY, KISS) |
| `agent-config/quality-python.md` | 113 | Python quality |
| `agent-config/quality-security.md` | 63 | Security standards |
| `agent-config/quality-tests.md` | 302 | Test quality |
| `agent-config/subsystem-ci.md` | 126 | CI conventions |
| `agent-config/subsystem-taskfiles.md` | 63 | Taskfile conventions |
| `agent-config/workflow-bugfix.md` | 142 | Bug-fix workflow |
| `agent-config/workflow-feature.md` | 64 | Feature workflow |
| `agent-config/workflow-git.md` | 84 | Git and commit workflow |
| `agent-config/workflow-intent.md` | 37 | Work-type router |
| `agent-config/workflow-refactor.md` | 132 | Refactoring workflow |
| `agent-config/commit/SKILL.md`, `commit_reference.md` | n/a | The commit skill |

`.agents/memory/hex.md` (quote): "Created by `/hex-plan` on 2026-08-31. Run `/hex-init` to instantiate the full model matrix, preferences, and pointer set; this file currently carries only what the first planning run discovered." It says "no `/hex-init` run yet". Its Pointers name `.claude/artifacts/` as the plan/artifact home and an active plan `.claude/artifacts/plan-0.2.0-ocx-0.6-adoption.md` ("Not pushed, not merged to `main`"). `hex status` (reported by the coordinator): no edit lock, no open plans, discussions home `.agents/discussions`, research home `.agents/research`, plans home `.agents/plans` by default, so `hex.md` Pointers disagree with the hex defaults. `hex.md` also records the coverage gate (`fail_under = 100`), the upstream source at `/home/mherwig/dev/ocx`, and durable facts: two JSON root shapes (enveloped and bare), `_need` versus `.get`, fixtures must come from the binary, and doc fences are enforced.

`.agents/` contents: `discussions/`, `handover/ocx-site.md` (ocx.sh site handover), `memory/hex.md`, `research/docs-use-cases.md` (9 history hits), `skills/`, `worktrees/ocx-0-7-0`.

`.claude/artifacts/` (all describe old-version designs):

| File | Lines | Summary |
|---|---|---|
| `.claude/artifacts/plan-0.2.0-ocx-0.6-adoption.md` | 1604 | 0.2.0 adoption of ocx 0.6.0 |
| `.claude/artifacts/sdk-design.md` | 988 | Original design, adversarially reviewed |
| `.claude/artifacts/sdk-v01-plan.md` | 287 | v0.1 walking-skeleton plan |
| `.claude/artifacts/research-ocx-cli-contracts.md` | 314 | v0.1 command-set research |
| `.claude/artifacts/research-ci-tooling.md` | 93 | CI tooling, 2026-08-21 |
| `.claude/artifacts/research-docs-tooling.md` | 85 | Docs tooling, 2026-08-21 |
| `.claude/artifacts/research-release-pipeline.md` | 37 | Release pipeline reference |
| `.claude/artifacts/research-scaffold-state.md` | 50 | Pre-v0.1 scaffold state |

`rec-home/`: one tracked file, `rec-home/state/host/capabilities.json` (a cached libc-loader probe, 24h TTL), added in commit `759a5c5`; not in `.gitignore`. Looks like stray tool state (inferred).

`.claude/settings.json`: tracked, working tree contains only `{ }`, no hooks. `.ocx/` is gitignored; `.agents/worktrees/` is gitignored; `.tmp/` is not in `.gitignore`.

## 7. Open work

PR [#35](https://github.com/ocx-sh/ocx-sdk-python/pull/35) (open, mergeable, +471/-242, `hex/exec-env-model-lockstep` into `main`):
- Pins the running binary and builds the child environment by the ocx spawn spec ([ocx-sh/ocx#681](https://github.com/ocx-sh/ocx/issues/681), spec in [ocx-sh/ocx#688](https://github.com/ocx-sh/ocx/pull/688)).
- Touches `src/ocx_sdk/_env.py`, `_config.py`, `_client.py`, docs, `site/` Lighthouse scripts and `grimoire.lock`.
- Adds `tests/fixtures/contract/spawn/cases.json` (vendored, with a drift test) and `tests/unit/test_spawn_conformance.py`.
- Written against the 0.6.2 `main`, so it would conflict with the 0.7.0 branch (inferred).

Issue [#27](https://github.com/ocx-sh/ocx-sdk-python/issues/27) (open, "Follow ocx's exit-code collapse (ocx#580)"): drop exit codes 83-87, rename 82 to `UNSUPPORTED`, dirty shell profile becomes 81, error document `errors/v2.json` with 11 `error.kind` values, treat unknown codes and kinds as failure. Commit `8d2b30f` on `chore/ocx-0-7-0` covers this scope (inferred, not diffed).

Other PRs: [#21](https://github.com/ocx-sh/ocx-sdk-python/pull/21) to [#26](https://github.com/ocx-sh/ocx-sdk-python/pull/26), six open dependabot PRs. Merged recently: #28, #29, #31, #32, #33, #34, #37, #38.

Local branches: `main` (`48f9af3`), `chore/ocx-0-7-0` (`8103922`, worktree).

Remote branches (`git --no-pager branch -r`, counts from `git rev-list --left-right --count origin/main...<branch>`):

| Branch | Behind | Ahead |
|---|---|---|
| `origin/chore/theme-0.5.0` | 2 | 1 |
| `origin/chore/update-lock` | 2 | 1 |
| `origin/dependabot/github_actions/github-actions-d3de8aeb1a` | 20 | 1 |
| `origin/dependabot/npm_and_yarn/site/astro-7.3.6` | 20 | 1 |
| `origin/dependabot/npm_and_yarn/site/astrojs/starlight-0.42.5` | 20 | 1 |
| `origin/dependabot/npm_and_yarn/site/chrome-launcher-1.2.2` | 21 | 1 |
| `origin/dependabot/npm_and_yarn/site/lighthouse-13.5.0` | 21 | 1 |
| `origin/dependabot/uv/dev-dependencies-e54bdcfc08` | 20 | 1 |
| `origin/feat/ocx-0.6.1-author-surface` | 42 | 9 |
| `origin/feat/ocx-0.6.2-upstream-interfaces` | 31 | 4 |
| `origin/feat/sdk-first-draft` | 76 | 9 |
| `origin/hex/0.2.0-ocx-0.6-adoption` | 48 | 0 |
| `origin/hex/exec-env-model-lockstep` | 2 | 6 |

`chore/theme-0.5.0` and `chore/update-lock` are the heads of merged PRs #37 and #38 (squash merges leave them "ahead").

Worktrees: `main` and `.agents/worktrees/ocx-0-7-0` (the only entry in `.agents/worktrees/`, gitignored).
- Branch `chore/ocx-0-7-0` at `8103922`: 5 commits ahead of `origin/main`, 0 behind, not an ancestor of `origin/main`, no PR (`gh pr list --head` returned `[]`), no uncommitted tracked changes, untracked `.tmp/` only.
- Commits, oldest first: `ae3c5a1` (read the ocx 0.7.0 report shapes, refuse a root of another `schema_version`), `8d2b30f` (map the 0.7.0 exit codes, read `error.retryable`, raise the floor to 0.7.0), `1d93b91` (contract tier with a local ocx build, pin exit 88), `613ea5f` (cascade check or repair exits 88, return the report), `8103922` (docs: `error_envelope` example reads the detail slug).
- 88 files changed (+13771/-6718), mainly `src/ocx_sdk/_results.py`, `tests/unit/test_results.py`, `tests/unit/test_client.py`, `tests/unit/test_errors.py`, fixtures, docs.

## 8. Docs, site, release

`docs/` pages:

| Section | Pages |
|---|---|
| top | `docs/index.md` (44), `docs/changelog.md` (3) |
| `docs/contributing/` | `docs.md` (75), `index.md` (18), `releasing.md` (52), `setup.md` (70) |
| `docs/guide/` | `async.md` (83), `authoring.md` (206), `bootstrap.md` (181), `cross-platform.md` (60), `from-subprocess.md` (73), `hermetic-ci.md` (155), `projects.md` (127), `pytest-fixture.md` (90), `quickstart.md` (72), `reproducible-ci.md` (99), `run-pinned-tools.md` (87), `troubleshooting.md` (62), `vendoring.md` (65) |
| `docs/guide/concepts/` | `compatibility.md` (65), `concurrency.md` (133), `errors-and-security.md` (198), `why-a-wrapper.md` (44) |
| `docs/reference/` | `api.md` (23, generated from docstrings), `command-map.md` (147), `compatibility-checklist.md` (37), `environment.md` (194) |

`site/`: Astro Starlight with `@ocx-sh/theme 0.5.0`. `site/scripts/gen-content.mjs` (160 lines) generates `site/src/content/docs/` from `docs/` (generated and ignored). Other: `site/scripts/check-reference.mjs`, `lighthouse.mjs`, `lighthouse.test.mjs`, `reference-groups.test.mjs`, `site/reference-groups.mjs`, `site/plugins/group-titles*`, `site/components/{ClassDoc,ModuleDoc,Signature}.astro`, `site/lighthouse.budgets.mjs`.

`README.md` states no supported ocx version. Lines 83-84: "Pre-1.0. Breaking changes ship without migration shims — no deprecation warnings, no compatibility layers. Pin an exact version." The supported range is on `docs/guide/concepts/compatibility.md`.

`CHANGELOG.md`: Keep-a-Changelog, git-cliff generated (`cliff.toml`, baseline-owned). Two sections: 0.2.0 (2026-09-01; six `**BREAKING**` entries on the ocx 0.6.0 adoption) and 0.1.0 (2026-08-21).

Release (verified, per coordinator): tags `v0.1.0` and `v0.2.0`, GitHub releases for both (`v0.2.0` Latest), `release.yml` ran green on both tag pushes (2026-08-21, 2026-09-01) so `publish-pypi` ran. `AGENTS.md` "Not published yet" is stale. `release.yml` flow: tag-to-pyproject check, `task verify`, `task build`, upload, `pypi` environment OIDC publish. `pyproject.toml` version is `0.2.0`.

## 9. Surprises

- Generated, never hand-edit: `tests/fixtures/contract/reports.v1.json`, `site/src/content/docs/`, `CHANGELOG.md`, `uv.lock`, `site/pnpm-lock.yaml`, `ocx.lock`, `grimoire.lock`. Template-owned files with the "ocx-baseline" header: workflows except `release.yml`, `cliff.toml`, `taskfiles/baseline.taskfile.yml`, `.pre-commit-config.yaml`, `.copier-answers.yml`. Agent tooling under `.claude/`, `.agents/skills/`, `.opencode/`.
- Network or docker tests: contract tier (binary download through `bootstrap.ensure`), acceptance (docker daemon, `registry:2` image), `tests/acceptance/test_schema_drift.py` (network), `task lint:links` (network). The `latest` canary is non-blocking.
- TLS, secrets, binaries: `tests/fixtures/tls/test-ca.pem` is a public cert with no key; `docker/auth/htpasswd` holds a bcrypt hash. No committed binaries or tarballs; the only `.tar.xz` files are in the worktree's untracked `.tmp/`.
- Secrets scanner: `.gitleaks.toml` has one allowlist, an exact-value regex for a cosign public-key hint in the sign fixtures. Regenerating those fixtures at 0.7.0 changes the value and may trip the scan (inferred).
- Plan IDs in module headers (`contract v0.1 C-0xx`) and tests (`WP`, `S-`, `C-`, `D`); `docs/reference/api.md` is generated from docstrings.
- `src/ocx_sdk/_client.py` (3741) and `_results.py` (3039) are the two large files.
- A unit run needs no binary; docs fences run in the unit tier (`task test` collects `tests`, `docs`, `README.md`, `src`).
- Not checked: the `.opencode` and `.serena` trees, `.claude/skills` text beyond `ocx-sdk-reference`, whether `ocx.toml` tool pins resolve today, the pytest-collected item count, PyPI directly.

## Sources

Commands (all read-only): `git status --short | grep -v <agent paths>`, `wc -l src/ocx_sdk/*.py`, `git tag -l`, `git worktree list`, `git branch -a -vv`, `git --no-pager branch -r`, `git rev-list --left-right --count origin/main...<branch>`, `git log --oneline origin/main..chore/ocx-0-7-0`, `git diff --stat origin/main...chore/ocx-0-7-0`, `git merge-base --is-ancestor`, `git show chore/ocx-0-7-0:src/ocx_sdk/_types.py`, `git ls-files`, `git check-ignore`, `gh pr view 35 --json ...`, `gh issue view 27 --json ...`, `gh pr list --state all`, `gh pr list --head chore/ocx-0-7-0`, `gh release list`, `grep -rniE <pattern list>` with exclusions, `grep -nE '^(def|class)'` over `src/ocx_sdk/*.py`, `grep -cE '^\s*(async )?def test_'` over `tests/`.

Files read: `src/ocx_sdk/__init__.py`, `bootstrap.py`, `_client.py` (excerpts), `_env.py` (excerpts), `_errors.py`, `_types.py` (excerpts), `.claude/rules/ocx-sdk.md`, `.claude/skills/ocx-sdk-reference/{SKILL,languages,gates}.md`, `taskfile.yml`, `taskfiles/baseline.taskfile.yml` (task names), `.github/workflows/*.yml`, `codecov.yml`, `lychee.toml`, `renovate.json`, `.taskrc.yml`, `.pre-commit-config.yaml`, `.gitleaks.toml`, `.copier-answers.yml`, `ocx.toml`, `ocx.lock`, `pyproject.toml`, `grimoire.toml`, `conftest.py`, `tests/conftest.py`, `tests/contract/conftest.py`, `tests/acceptance/conftest.py`, `tests/fixtures/contract/README.md`, `tests/fixtures/tls/README.md`, `docker/compose.yml`, `.agents/memory/hex.md`, `README.md`, `CHANGELOG.md`, `cliff.toml`, `docs/**/*.md` (grep), `rec-home/state/host/capabilities.json`.
