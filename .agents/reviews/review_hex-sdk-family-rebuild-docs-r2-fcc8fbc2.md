# Review: closing review round 2 of the rebuilt Python SDK, docs, site and release track

## Black-box review

- Base: `0fd09f1bdc82`
- Head: `fcc8fbc26b60`

The docs, the site and the release configuration of the rebuilt SDK were read against the mandate, the docs rule set and the code at the head.

:::evidence[Docs gates green at the head]{#ev-docs-gates level=integration source=ran result=pass at=fcc8fbc}
Cmd: ocx exec -- task docs:check; ocx exec -- task docs:build; ocx exec -- task docs:capture-check
`docs:check` exits 0 (markdownlint: 0 issues in 33 files). `docs:build` exits 0 (522 pages, `ocx-site check` and `check-reference.mjs` pass). `docs:capture-check` exits 0 (36 example tests passed against a local registry, then `doc_capture.py --check` clean).
:::

:::evidence[Capture gate turns red on a planted change]{#ev-planted level=unit source=ran result=pass at=fcc8fbc}
Cmd: copy of docs/guide/quickstart.md in a scratch directory, `ocx 0.7.0` changed to `ocx 9.9.9`, then python3 scripts/doc_capture.py --check --captures target/docs/captures <copy>
The clean copy exits 0. The planted copy exits 1 with `quickstart.md:35: quickstart: fence differs from capture` and a unified diff.
:::

:::evidence[Baseline, lock and types green]{#ev-other-gates level=unit source=ran result=pass at=fcc8fbc}
Cmd: ocx exec -- task baseline:check lock:check types
Each exits 0. Round 1's red `types` and `baseline:check` are fixed.
:::

:::not-verified{#nv-2}
- `site:lighthouse` did not run: no Chrome on this machine.
- `task verify` was not run whole, and the deep tier was not dispatched.
- `release.yml` and `deploy-site.yml` were read, not dispatched.
:::

## Code Review: main...hex/sdk-family-rebuild (docs, site and release track)

### Summary

Verdict: Needs Work (5 high, 9 warn, 2 suggest; ledger `hex/sdk-family-rebuild/closing-r2` call 1 round 1). Tier high, panel (no finder configured), range `0fd09f1bdc82..fcc8fbc26b60`. Scope: `docs/`, `README.md`, `CHANGELOG.md`, `cliff.toml`, `site/`, `tests/docs/`, the docs scripts and tasks, and the workflows. Six seats (three truth seats split by page group, examples and capture, docs rules and site, release and CI), each dimension checked by one refuting verifier. Gate findings: none in this round's paths.

### Stage 1 - Correctness

- high, functional: `site/scripts/gen-content.mjs:46`. The command-map split names its third part `index`. That writes `reference/command-map/index.md`, which shares a slug with `reference/command-map.md`. The build keeps only part 3 at `/reference/command-map/`, so part 1 (the intro and the top-level command table) is missing from the site. The sidebar opens part 3, and its back link is `href="/"`, which is outside the `/integrations/python/` base. Rename the part slug, fix the back link, and add a unique-slug test.
- high, functional: `README.md:51` and `docs/guide/quickstart.md:42`. Both say every command returns one typed result. 24 methods return `Raw`, for example `lock` at `_generated/commands.py:2951`, and some return `None`. Say "most" and name `Raw`.
- high, functional: `README.md:7`. The CI and Docs badges point at `ci.yml` and `deploy.yml`, which exist on neither branch. Point them at `verify-basic.yml` and `deploy-site.yml`.
- high, functional: `docs/contributing/generated-layer.md:10`. The page says the check needs `cargo`. The record is an OCI tag plus digest run through `ocx package exec` (`scripts/sdkgen_check.py:137-162`).
- warn, functional: `docs/contributing/generated-layer.md:29` and `:66`. The page treats the git-commit record as the main case and omits the `ocx.toml` and `ocx.lock` cross-check. `repin IMAGE=` leaves both files alone, so its own check fails on a new tag.
- warn, functional: `docs/guide/check-ocx-version.md:62`. A rejected `OCX_BINARY_PIN` raises `PinRejectedError` and is not skipped (`bootstrap.py:297-303`).
- warn, functional: `docs/guide/check-ocx-version.md:39`. `minimum` is `0.6.4`, the first release that reports a contract. It is not the oldest release the SDK accepts.
- warn, functional: `docs/reference/api.md:21`. "Kept on `__cause__`" is false for the `from None` wraps at `_generated/runtime.py:346,386`.
- warn, functional: `docs/guide/concepts/why-a-wrapper.md:52`. The page names a "contract tier", but no such tier exists.

### Stage 2 - Quality / Docs / CI

- warn, functional: `.github/workflows/verify-basic.yml:84`. Lighthouse reports go to `site/.lighthouseci`, which is not uploaded.
- warn, functional: `taskfile.yml:77`. `site:test` runs in neither `verify` nor CI.
- warn, functional: `site/scripts/check-reference.mjs:13`. The check tests presence only, takes its expected set from the packer, and `ocx_sdk.session` has no `__all__`. There is no live gap: 571 names, none missing.
- suggest: `.github/workflows/deploy-site.yml:41`. Deploy does not wait for `verify-basic`.
- suggest, style: `docs/guide/provide-ocx.md:51`. "`force=False` never does" reads as "never downloads".

Docs rules: the 18 non-negotiables are met, with 11 and 12 not checkable on a branch. The sidebar matches the IA plan, and every planned page exists. The budgets are byte-identical to main, and the theme is `@ocx-sh/theme` 0.7.0. No placeholder, chatbot or older-version residue was found.

Refuted by a verifier: the untiered bash fences in `docs/contributing/` (exempt by DOC-EX-01); the landing page linking every tier (no MUST); the stale-capture false pass (examples delete the capture before each run); `api:check` comparing against `v0.2.0` (no old tag holds the generated tree, so it prints SKIPPED).

### Convergence

Not run: the review does not trace to an active plan pointer.

### Fold-Back

Not performed: the caller asked for a review without fold-back.

### Cross-Model Adversarial

Cross-model review skipped: no adversary configured.

### Root-Cause Analysis

The truth highs share one root: pages were written against the code's shape, not checked against it after later code changes (`Raw` results, the OCI generator record). The systemic fix is a test that ties these claims to the code, as the reference tables already have. The site high has its own root: `gen-content.mjs` has no test for unique output slugs, and Astro only warns on a duplicate slug.

### Deferred Findings (human judgment required)

None.
