# Plan: regenerate for the new `ocx-sdkgen` argument shapes

## Status

- State:   done
- Tier:    low
- Tier-grammar: 5
- Updated: 2026-12-22
- Approved: owner goal text of 2026-12-22, which invokes `/hex-plan low` and answers every gate
- Next:     none
- Reviewed: 0d0155b5c5d989400dfbeea3af29f61b8852d13a
- Feature-branch: hex/sdkgen-argument-shapes

---

## Overview

**Issue/Ticket:** [ocx-sh/ocx#876](https://github.com/ocx-sh/ocx/issues/876)
**Generator change:** [ocx-sh/ocx#878](https://github.com/ocx-sh/ocx/pull/878), merged 2026-12-21
**Related ADR:** [adr_python_sdk_rebuild.md](../adrs/adr_python_sdk_rebuild.md)

- Scope: small. The tier is the owner's; the change is mechanical but touches more than the one file `low` names.
- Reversibility: two-way before the release. The removed fields never shipped in a tag that holds the generated tree.
- Research: skipped, two-way door. Architect: inline. Adversary: off.

## Objective

Move the generator pin and the tested `ocx` binding to one canary that carries the new argument shapes, regenerate, and move every hand-written call site, test and page.

## Scope

### In Scope

- Both pins, the lock, the generator record and both `PROVENANCE` files.
- The generated tree, regenerated only.
- The vendored contract documents in `tests/fixtures/contract/`, which `sdkgen:additive-proof` regenerates from.
- The environment fixture `tests/fixtures/envmodel/`, which records the tested binding.
- The call sites, typing negatives and pages the work order names.

### Out of Scope

- `site/`, `CHANGELOG.md`, the `ocx-previous` binding, any CI or settings change.
- A new example page for typed choices or bare flags. The generated docstrings and the API reference carry them.

## Technical Approach

### Key Decisions

| Decision | Rationale |
|----------|-----------|
| The pins move first, both to the same canary `0.7.0-canary_20261222000357`. | The owner's goal text overrides the order in the work order. |
| Steps run in the main checkout on the feature branch. | The goal text forbids an extra worktree; one pipeline gains nothing from one. |
| The contract documents move to ocx commit `3f0fa3686b8a341321dfe00ba2c8d3bef4a8c921`, the commit of the canary. | `cli.json` gained `--vendor-patches`. With the old document the additive proof regenerates a `VendorArgs` without that field and reports a break. |

## Component Contracts

- **C-001** Pins: `ocx.toml`, `ocx.lock`, `[tool.ocx-sdk] sdkgen` and both `PROVENANCE` files name one canary. `sdkgen:check`, `sdkgen:digest-check`, `sdkgen:corpus-check`, `sdkgen:additive-proof` and `scripts:records` exit 0 with no `SDKGEN_SOURCE`.
- **C-002** Flag pair: `LockArgs(pull=True)` sends `--pull`, `LockArgs(pull=False)` sends `--no-pull`, `LockArgs()` sends neither. `LockArgs(no_pull=True)` is a `TypeError` and a type error.
- **C-003** Choice flag: `EnvArgs(lazy_mode="never")` sends `--lazy-mode=never`. `EnvArgs(lazy_mode="nevr")` is a type error.

## User-Experience Scenarios

| ID | Action | Expected outcome | Error cases |
|---|---|---|---|
| S-001 | A reader copies the lock example from the hermetic or the reproducible CI guide. | The example uses `LockArgs(pull=False)` and prints the captured output. | An example that differs from its fence fails `tests/docs/test_binding.py`. |
| S-002 | A reader looks up how to skip signature verification. | The security page names `verify=False` and the three cases true, false and unset. | None. |

## Interface changes

::::interface-change[A flag pair is one optional boolean]{id=ic-flag-pair kind=changed compat=breaking surface=args}
:::example[Before]{mode=pseudo shape=code side=before}
```python
LockArgs(no_pull=True)
```
:::
:::example[After]{mode=pseudo shape=code side=after}
```python
LockArgs(pull=False)
```
:::
:::evidence{id=ev-flag-pair level=static source=planned result=not-run step=P1.2}
Test: removed_negative_field
:::
::::

::::interface-change[A choice flag takes a closed set of values]{id=ic-choice kind=changed compat=breaking surface=args}
:::example[Before]{mode=pseudo shape=code side=before}
```python
EnvArgs(lazy_mode="nevr")  # accepted by the type checker
```
:::
:::example[After]{mode=pseudo shape=code side=after}
```python
EnvArgs(lazy_mode="nevr")  # refused by the type checker
```
:::
:::evidence{id=ev-choice level=static source=planned result=not-run step=P1.2}
Test: value_outside_the_choice_set
:::
::::

:::not-verified{#nv-1}
- An optional-value flag sent bare, such as `EnvArgs(ci=True)`, has no hand-written call site here. The argv tests of the generator in `ocx-sh/ocx` cover it.
:::

## Parallelization

| Pipeline | Scope | Expected Files | Wave | Depends on | Marks | Status |
|----------|-------|----------------|------|------------|-------|--------|
| P1 | C-001, C-002, C-003, S-001, S-002 | `ocx.toml`, `ocx.lock`, `pyproject.toml`, `src/ocx_sdk/_generated/`, `tests/conformance/PROVENANCE`, `tests/fixtures/contract/`, `tests/fixtures/envmodel/`, `tests/docs/examples/ci-lock-check.py`, `tests/docs/examples/hermetic-frozen.py`, `tests/integration/test_accept.py`, `tests/typing/negatives.py`, `docs/guide/hermetic-ci.md`, `docs/guide/reproducible-ci.md`, `docs/guide/concepts/security.md`, `docs/reference/api.md`, `docs/reference/environment.md` | 1 | — | | merged |

**Critical path:** P1

## Implementation Steps

- [x] **Step P1.1:** Move both pins, lock, repin, re-vendor the contract documents, regenerate.
  - Files: `ocx.toml`, `ocx.lock`, `pyproject.toml`, `src/ocx_sdk/_generated/`, `tests/conformance/PROVENANCE`, `tests/fixtures/contract/`, `tests/fixtures/envmodel/`
  - Covers: C-001
  - Test: `ocx exec -- task sdkgen:check`, `sdkgen:digest-check`, `sdkgen:corpus-check`, `sdkgen:additive-proof`, `scripts:records`
- [x] **Step P1.2:** Add the typing negatives, then move the call sites, the two examples with their fences, and the prose.
  - Files: `tests/typing/negatives.py`, `tests/docs/examples/ci-lock-check.py`, `tests/docs/examples/hermetic-frozen.py`, `tests/integration/test_accept.py`, `docs/guide/hermetic-ci.md`, `docs/guide/reproducible-ci.md`, `docs/guide/concepts/security.md`, `docs/reference/api.md`, `docs/reference/environment.md`
  - Covers: C-002, C-003, S-001, S-002
  - Test: `ocx exec -- task types`, `test:unit`, `test:integration`, `docs:capture-check`, `docs:check`

### Integration and review

- [x] Integration gate `ocx exec -- task verify`, beside the review
- [x] `/hex-review` over the branch
- [x] `ocx exec -- task api:check` prints SKIPPED, no release tag holds the generated tree; the pull request reports it

## Notes

The pull request closes the issue. The merge is the owner's.
