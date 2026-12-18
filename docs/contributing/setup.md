<!-- doc_type: how-to -->
<!-- doc_tier: everyday -->

# Setup

This page installs OCX, clones the repo, and runs the full gate once. This repo
manages its own toolchain through OCX, so every command runs through `ocx exec`.

You need a Unix shell and `curl`. The full gate also needs a running docker
daemon, because the docs examples run against a local registry.

## Install and verify

<!-- doc-norun: installs a toolchain and runs the whole gate -->

```bash-norun
curl -sSL https://setup.ocx.sh | sh
git clone https://github.com/ocx-sh/ocx-sdk-python
cd ocx-sdk-python
ocx exec -- task verify
```

<!-- /doc-norun -->

`ocx.toml` pins the tools in groups. The default group holds `task`. The
`lint`, `test` and `docs` groups hold `uv`, and `docs` also holds Node and
pnpm. The `release` group holds `git-cliff`. Each task activates the group it
needs.

`uv` provisions at least Python 3.12 and installs the `dev` dependency group
from `pyproject.toml` on demand.

## Drop the `ocx exec --` prefix

Two ways end at the bare `task <name>` that CI runs. There,
`ocx-sh/setup-ocx` does the same activation.

`ocx shell allow` needs no extra tooling. The installer already wired
`$OCX_HOME/env.sh` into your shell profile. The command records the consent
stamp that lets a new prompt activate this project's toolchain:

```bash
ocx shell allow
task verify
```

Consent is per project and per source set. Adding a tool from a registry the
stamp does not cover invalidates it, so run the command again. `ocx shell state`
says why the integration is inert, and `ocx shell revoke` withdraws the stamp.

To activate one shell by hand, with no stamp and no daemon:

```bash
eval "$(ocx env --shell=sh)"
task verify
```

## Tasks

| Task | Purpose |
| --- | --- |
| `task verify` | Full gate: lint, types, tests, docs, lock, baseline, secrets |
| `task test:unit` | Unit tier under coverage |
| `task lint` and `task types` | ruff and pyright alone |
| `task format` | Apply the ruff formatter |
| `task docs:serve` | Preview the docs site |
| `task docs:check` | Run the docs-quality checks |
| `task sdkgen:check` | Diff the generated layer against a fresh generation |
| `task changelog` | Regenerate `CHANGELOG.md` from git history |

## Next reading

- [Writing docs](docs.md) covers the docs tasks.
- [Regenerate the generated layer](generated-layer.md) covers the `sdkgen` tasks.
- [Releasing](releasing.md) covers the tag flow.
