# Review: closing review round 1 of the rebuilt Python SDK, code track

## Black-box review

- Base: `0fd09f1bdc82`
- Head: `6ac1d91e46ae`

The SDK is rebuilt on the generated wire and process layer with a hand layer of provision, session config, retry and two carve-outs, and every family clause now has a Python gate.

::::interface-change[Python package ocx_sdk, public surface]{#ic-public-api surface=python-api kind=changed compat=breaking}
| Surface | Before | After |
|---|---|---|
| Client | hand `Ocx`, `Project` and namespaces | generated `Ocx`, one method per command, one `<Path>Args` per command |
| Provision | `bootstrap.ensure(version=...)`, `DistSource` | `bootstrap.discover` and `bootstrap.ensure(Options(...))` returning `Found` |
| Config | `HostEnv`, `OcxConfig` | `session.Session` over `env` name constants |
| Retry | `RetryPolicy` at the root | `retry.RetryPolicy`, `retry.run`, `retry.is_retryable` |

:::example[Provision then call]{#ex-api-after mode=pseudo side=after shape=code}
```python
from ocx_sdk import bootstrap
ocx = bootstrap.ensure(bootstrap.Options()).into_ocx()
print(ocx.about())
```
Answer: an `About` report from the adopted or downloaded binary.
:::
::::

:::evidence[Hand-layer gates green at the head]{#ev-gates level=unit source=ran result=pass covers=ic-public-api at=6ac1d91}
Cmd: ocx exec -- task format:check lint scripts:test family:check sdkgen:digest-check test:unit test:conformance test:bootstrap cov:report lock:check
Each exited 0: 247 unit passed with 1 strict xfail, 59 conformance, 360 bootstrap, coverage 100 percent of 1343 statements and 328 branches.
:::

:::evidence[Types and baseline red on docs-track files only]{#ev-red level=unit source=ran result=fail covers=ic-public-api at=6ac1d91}
Cmd: ocx exec -- task types baseline:check
`types` exits 201 with 4 errors, all under `tests/docs/`, on Linux, Windows and Darwin. `baseline:check` exits 201 on `cliff.toml` only.
:::

:::not-verified{#nv-1}
- `task verify` was not run whole; `test:integration`, `docs:*` and `site:lighthouse` did not run in this round.
- `sdkgen:check` regeneration was not run (needs cargo); only the tree digest was checked.
- No Windows or macOS run; the deep tier was not dispatched.
- `release.yml` was read, not dispatched.
:::

## Code Review: main...hex/sdk-family-rebuild (code track)

### Summary

Verdict: Needs Work (3 high, ledger `hex/sdk-family-rebuild/closing` call 1 round 1). Tier high, panel (no finder configured), range `0fd09f1bdc82..6ac1d91e46ae`, 1340 files. Scope: everything but `docs/`, `site/`, `tests/docs/`, `README.md`, `CHANGELOG.md`, `cliff.toml`. Four seats (spec, security, tests and gates, residue and agent config), each checked by one refuting verifier.

### Stage 1 - Correctness

- high, functional: `src/ocx_sdk/_provision/cache.py:303`. A forced install on Windows while the cached `ocx.exe` runs raises `CacheError`. The Rust in-place replace, its Windows flag and the `.trash-` file sweep are not ported, and the ADR adopts that Rust install rule. Port them with tests.
- high, functional: `taskfiles/scripts.taskfile.yml:7`. `scripts:test` runs `unittest discover`, so the 27 pytest-style tests in `scripts/tests/test_doc_capture.py` never run. Run `pytest scripts/tests` instead.
- high, functional: `taskfile.yml:133` and `pyproject.toml:81`. `scripts/` is outside ruff format, ruff check and pyright, which breaks PY-CORE-06 and is not in the deviation rule. Ruff reports 436 findings (79 without ANN and D), 15 files are unformatted and pyright reports 18 errors. Bring `scripts` into the three tasks and pyright, ignore ANN and D for `scripts/tests/*` as for `tests/*`, and fix the rest.
- warn, functional: `src/ocx_sdk/_provision/http.py:149`. An `https://` proxy is refused, but the Rust SDK accepts it. Support it, or record the narrower set as an owner-approved deviation.
- warn, functional: `src/ocx_sdk/_provision/options.py:98`. `Options(force=False)` cannot override `OCX_INSTALL_FORCE=1`. Make it `bool | None = None` and resolve the explicit value first.
- warn, functional: `AGENTS.md:68`. The file claims a tracked `.envrc`, names `deploy.yml`, says Sybil runs the fences and lists the wrong tools. Rewrite those lines.
- suggest, functional: `scripts/api_check.py:58`. On a release tag the baseline is HEAD's own tag, so the check compares the tree with itself. Exclude tags that point at HEAD.

### Stage 2 - Quality / Security

Security passes: https only including redirects, sha256 checked before extraction, single regular member with byte caps, owner-only cache directories, `.bat` and `.cmd` pins refused, no shell. Style findings: `C-005` in `scripts/tests/test_doc_capture.py:1`; stale swarm references in `agent-config/workflow-*.md`; `.gitleaks.toml:4` comment; module-wide win32 skips in `tests/bootstrap/test_{found,discover,ensure}.py`; carve-out scan misses public classes; `LEFTOVER_AGE` untied to the download bound; missing `shortcut:` notes; the PROVENANCE hash label; the xfail reason without a link; the retry sleep seam note.

Refuted by a verifier: the `OCX_EXTRA_CA_CERTS` hand-off, which Rust does too; unbounded `dist.json`, which is capped at 1 MiB; the stamp race; the sweep deleting live staging; the extra coverage excludes, which predate the branch.

### Convergence

Not run: this review does not trace to an active plan pointer.

### Fold-Back

Not performed: the caller asked for a review without fold-back.

### Cross-Model Adversarial

Cross-model review skipped: no adversary configured.

### Root-Cause Analysis

The three high findings share a root. The gate scripts and the provision port each had a test, but nothing checked those tests against the Rust contract or against the gate's own runner. The systemic fix is a planted-red run for each new gate (PY-CORE-07) and a Rust-to-Python parity checklist for C-041.

### Deferred Findings (human judgment required)

None. The https proxy gap can be fixed, or it can be kept as a recorded deviation. Either way the finding stays open.
