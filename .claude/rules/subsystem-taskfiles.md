---
paths:
  - taskfile.yml
  - taskfiles/**/*.yml
---

# Taskfile Conventions

[Taskfile](https://taskfile.dev) v3 is the project task runner. The root `taskfile.yml` holds the entry points and the Python tool tasks. It includes `taskfiles/baseline.taskfile.yml` (flat, template-owned) and the namespaces `sdkgen`, `family`, `scripts`, `test` and `docs`.

## OCX Conventions

1. **`verify` is the contract.** `task verify` is the gate that must pass before commit. It runs `ci:lint`, `ci:test`, `ci:docs`, `lock:check`, `baseline:check` and `secrets`, the sequence CI runs.
2. **Composite tasks aggregate subtasks.** Each tool (lint, format, types, test) gets its own task so it's independently runnable. `verify` references composite tasks only: the `ci:*` entry points. CI workflows call the same `ci:*` tasks.
3. **`default` runs `verify`.** Bare `task` does the right thing.

## Taskfile features in use

| Feature | Purpose |
|---|---|
| `deps:` | Sequential dependency (task A runs before task B) |
| `desc:` | One-line description shown by `task --list` |
| Variable overrides | `VAR=…` on the CLI overrides a taskfile default |
| `sources:` + `status:` | Cache generated output by source file hash |

## Caching contract

When adding tasks with expensive outputs, follow the standard pattern:

```yaml
generate:
  cmds: [uv run some-generator --input {{.INPUT}} --output build/generated.py]
  sources: ['{{.INPUT}}']
  status: ['test build/generated.py -nt {{.INPUT}}']
```

- `sources:` — fingerprinted; change triggers re-run.
- `status:` — load-bearing skip; exit 0 means already done.
- `generates:` — documentation only (not load-bearing per [go-task #2181](https://github.com/go-task/task/issues/2181)).
- `.task/` cache directory must be in `.gitignore`.

## Includes and `dir:` scoping

Included taskfiles live in `taskfiles/`. Inside one of them:

| Variable | Resolves to |
|---|---|
| `{{.ROOT_DIR}}` | Directory of the root (entry-point) taskfile |
| `{{.TASKFILE_DIR}}` | Directory of the currently executing taskfile |
| `{{.USER_WORKING_DIR}}` | Directory from which `task` was invoked |

## Preconditions vs status

| Field | Use | Semantics |
|---|---|---|
| `preconditions:` + `msg:` | Guard — abort if not ready | Failure aborts; downstream tasks don't run |
| `status:` | Cache — skip if done | Exit 0 = up-to-date, skip silently |

## Sources

- [Taskfile schema reference](https://taskfile.dev/docs/reference/schema)
- [Taskfile usage](https://taskfile.dev/usage/) — sources/status/method, run modes, env, preconditions
- [go-task #2181](https://github.com/go-task/task/issues/2181) — `generates:` globs not fingerprinted
