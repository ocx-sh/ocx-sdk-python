# AGENTS.md

Guide for coding agents working in this repo.

## What this is

`ocx-sdk` is the Python SDK for [OCX](https://github.com/ocx-sh/ocx), the
OCI-registry-backed binary package manager. It wraps the `ocx` binary: it holds
no OCX logic of its own beyond two named carve-outs. A generated layer
(`src/ocx_sdk/_generated/`, written by `ocx-sdkgen`) carries the wire types,
one method per command, the exit-code table, the spawn and the contract
handshake. A thin hand-written layer adds provisioning (`bootstrap`), session
configuration (`session`), retry (`retry`) and the `[env]` compose
(`envmodel`). The SDK targets `ocx` 0.7.0, supports Python 3.12 to 3.14, and has
no runtime dependency outside the standard library.

The repo name carries the language (`ocx-sdk-python`) so the Rust and Java SDKs
sit beside it. The PyPI distribution is `ocx-sdk`, the import is `ocx_sdk`.
This SDK follows the family contract in `.claude/rules/ocx-sdk.md`; its
deviations are in `agentic/rules/python-library.md`.

## Public API

The full surface is [docs/reference/api.md](docs/reference/api.md). This table
is an orientation map. The only guaranteed import path is the re-export list
in `src/ocx_sdk/__init__.py`; anything behind an underscore is private.

| Symbol group | Purpose |
|---|---|
| `Ocx`, `*Args` structs, `GlobalOptions` | Typed client: one method per `ocx` command, one argument object per command |
| `Success`, `Failed`, `Outcome`, `Raw`, result structs | What a command returns, decoded from the wire |
| `OcxError` and its subclasses (`CommandError`, `ExitedError`, `ContractMismatchError`, `UnsupportedBinaryError`, ...) | Exit-code-mapped errors |
| `CancelToken`, `Limits`, `Secret`, `StrPath` | Cancellation, output bounds, secret values, path type |
| `bootstrap` | `discover` an existing `ocx`, or `ensure` one: download, verify sha256, cache |
| `session` | `Session` over the public `OCX_*` names; `registry_slug` |
| `retry` | `RetryPolicy`, `is_retryable`, `run` |
| `envmodel` | `compose`: merge `ocx env` entries over a base environment |
| `types`, `env`, `contract` | Facades over the generated types, environment names and contract constants |
| `__version__` | Installed package version, from `importlib.metadata` |

## Generated layer

`src/ocx_sdk/_generated/` is generated output. Never edit it by hand.
`[tool.ocx-sdk]` in `pyproject.toml` records the generator (`sdkgen`, an OCI
tag and digest of the generator package, bound in `ocx.toml`), the tree digest
(`generated-sha256`), and the minimum and tested `ocx` versions.

| Task | Job |
|---|---|
| `task sdkgen:check` | Regenerate into an empty directory and diff against the tree |
| `task sdkgen:digest-check` | Hash the tree against `generated-sha256`; needs no generator |
| `task sdkgen:generate` | Rewrite the tree and `generated-sha256` (`SDKGEN_SOURCE=<ocx checkout>` builds from a local tree) |
| `task sdkgen:repin IMAGE=<ref>:<tag>@sha256:<64 hex>` | Move the generator record, then prove a byte-identical regeneration |
| `task sdkgen:corpus-check` | Compare the vendored conformance corpus with its `PROVENANCE` files |
| `task sdkgen:additive-proof` | Prove an optional addition is no break and a required one is |

Steps and the digest rules: [docs/contributing/generated-layer.md](docs/contributing/generated-layer.md).

## Toolchain bootstrap (OCX dogfood)

This repo manages its own toolchain through OCX. Install OCX once:

```bash
curl -sSL https://setup.ocx.sh | sh
```

`ocx.toml` pins `task` in the default group, and `prek`, `uv`, `actionlint`,
`lychee`, `gitleaks`, `grim` and the SDK generator package `sdkgen` in `lint`,
`uv`, the pinned `ocx` binaries in
`test`, `git-cliff` in `release`, and `uv`, Node and pnpm in `docs`. Run every
command through `ocx exec`:

```bash
ocx exec -- task setup     # pull tools, install grim client files, arm git hooks
ocx exec -- task verify    # the full gate
ocx exec -- task --list-all
```

Python tooling (`ruff`, `pyright`, `pytest`, `coverage`, `griffe`, `trustme`)
is in the `dev` dependency group of `pyproject.toml`; `uv` installs it on demand.

Optional: `ocx shell allow` records the consent stamp that lets a new prompt
activate the project, or `eval "$(ocx env --shell=sh)"` activates the current
shell once. Then `task verify` works bare. CI reaches the same state through
`ocx-sh/setup-ocx`, so its steps run `task <name>` with no wrapper.

## Build and dev commands

| Task | Purpose |
|---|---|
| `task verify` | Full gate before commit: `ci:lint`, `ci:test`, `ci:docs`, `lock:check`, `baseline:check`, `secrets` |
| `task ci:lint` | Format check, lint, types, gate-script tests, version records, family rules, API diff, generated-layer checks |
| `task ci:test` | Unit, conformance, bootstrap and integration tiers, docs capture check, then the coverage gate |
| `task ci:docs` | Docs checks, site build and layout check, Lighthouse |
| `task format` / `task format:check` | Apply or check ruff formatting |
| `task lint`, `task types` | ruff check; pyright strict on Linux, Windows and Darwin |
| `task family:check` | Process spawns outside the generated tree, `.message` reads, dependencies, machine changes in `bootstrap` |
| `task api:check` | griffe check against the newest release tag that holds the generated tree |
| `task scripts:test`, `task scripts:records` | Unit tests of `scripts/`; version and record agreement across the repo |
| `task lock:check`, `task grim:check` | `ocx.lock` and `grimoire.lock` fresh, grim client files in sync |
| `task baseline:check` | No hand edit of a template-owned file |
| `task secrets`, `task workflows:lint` | gitleaks over history; actionlint and zizmor |
| `task docs:serve`, `task docs:build`, `task docs:check` | Preview, build, and check the docs |
| `task site:lighthouse`, `task site:test` | Lighthouse audit of the built site on `LH_SHARDS` lanes (default 3) with a result cache in `site/.tmp/lhci-cache` (`LH_NO_CACHE=1` audits all); offline test of its budgets and runner helpers |
| `task changelog`, `task release:prepare` | Regenerate `CHANGELOG.md`; prepare a release |

## Tests

| Tier | Task | Where |
|---|---|---|
| Unit | `task test:unit` | `tests/unit/`, `tests/docs/`, `tests/typing/` pinned by pyright; coverage gate 100 percent branch |
| Conformance | `task test:conformance` | `tests/conformance/`: decode and spawn corpus vendored from `ocx` |
| Bootstrap | `task test:bootstrap` | `tests/bootstrap/`: provisioning against a local TLS server, no registry |
| Integration | `task test:integration` | `tests/integration/`: once per `ocx` binding of `[group.test.tools]`, against a local registry (needs docker) |
| Deep | `task ci:deep` | Nightly: unit, conformance and bootstrap on Python 3.12 to 3.14, then the registry-free integration tests |

`task test:binary BINDING=ocx` prints the path of a pinned binary.

## Docs

Astro Starlight with the shared `@ocx-sh/theme`, in `site/`, served at
<https://ocx.sh/integrations/python/>. `docs/` is the source of truth;
`site/scripts/gen-content.mjs` generates the Starlight pages from it into
`site/src/content/docs/` (ignored, never edit it), and `starlight-pydocs`
renders the API reference from the docstrings. A runnable example on a page is
a file under `tests/docs/examples/` bound by its `# doc: <slug>` key;
`task docs:examples` runs them against a local registry, `task docs:capture`
rewrites the captured-output fences, and `task docs:capture-check` fails on a
difference. Steps: [docs/contributing/docs.md](docs/contributing/docs.md).
Docs rules live in `.claude/rules/docs-quality.md`, installed by grim.

## Distribution

`.github/workflows/release.yml` runs on a `v*` tag. It validates the tag
against `pyproject.toml`, runs `task verify`, builds the wheel and sdist with
`task build`, uploads both to the GitHub Release, and publishes to PyPI through
Trusted Publishing (OIDC, GitHub environment `pypi`, no stored token).
`.github/workflows/deploy-site.yml` publishes the site to ocx.sh on a push to
`main` that touches the site inputs. `verify-basic.yml` runs the gate on push
and pull request; `verify-deep.yml` runs `task ci:deep` nightly.

Release flow: `ocx exec -- task release:prepare` (interactive menu, or
`BUMP=auto|patch|minor|major`, or `VERSION=x.y.z`). It computes the next version
from conventional commits with git-cliff, bumps `pyproject.toml`, regenerates
`CHANGELOG.md`, and runs `task verify`. Review, commit `chore(release): vX.Y.Z`,
tag, `git push --atomic origin main vX.Y.Z`. One-time PyPI setup and the full
flow: [docs/contributing/releasing.md](docs/contributing/releasing.md).

`CHANGELOG.md` is git-cliff-generated (`cliff.toml`): never edit it by hand.

## Agent configuration

`grimoire.toml` declares the bundles, skills and rules; `grim` installs them.
`.claude/`, `.agents/skills/` and `.opencode/` are generated: never edit them
by hand, change the source and run `ocx exec -- task setup`. Repo-owned
sources are `agent-config/` (workflow and quality rules, the `commit` skill)
and `agentic/rules/` (the SDK deviation rule).

## Stability

Pre-1.0. Breaking changes ship without migration shims. No deprecation
warnings, no compatibility layers.

## Rule catalog

Under `.claude/rules/`:

- `ocx-sdk.md`: the SDK family contract, eleven clauses (loads on every turn)
- `python-library.md`: this SDK's deviations from the family contract and the Python rules (source `agentic/rules/python-library.md`)
- `python-quality.md`, `python-packaging.md`: Python 3.12+ quality and packaging
- `typescript-quality.md`, `typescript-packaging.md`: for `site/`
- `code-docs.md`: comments in source
- `docs-quality.md`: published pages
- `quality-core.md`: design principles (SOLID, DRY, KISS, YAGNI)
- `quality-security.md`: security-sensitive change checklist
- `subsystem-ci.md`, `subsystem-taskfiles.md`: GitHub Actions and Taskfile conventions
- `workflow-intent.md`: work-type router (start every task here)
- `workflow-{feature,bugfix,refactor,git}.md`: workflow recipes

## Core principles

1. **Understand first**: read before write, grep before create.
2. **Prove it works**: failing test before fix; `task verify` green before commit.
3. **Keep it safe**: no secrets in code; validate external input at boundaries.
4. **Keep it simple**: small functions, single responsibility, delete dead code.
5. **Don't repeat yourself**: extract only when duplication is real, not incidental.
6. **Ship it**: work on branches, never push to main without review.
7. **Leave a trail**: name things so the next person understands.
8. **Learn and adapt**: turn recurring feedback into rule updates.
