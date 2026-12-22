# hex memory — ocx-sdk-python

## Pointers

- Plans: `.agents/plans/`
- ADRs: `.agents/adrs/`
- Research: `.agents/research/`
- Discussions: `.agents/discussions/`
- Reviews: `.agents/reviews/`
- Goals: `.agents/goals/`
- Worktrees: `.agents/worktrees/`
- Verification command: `ocx exec -- task verify` (bare `task verify` in an
  activated shell).
- Rule files: `.claude/rules/ocx-sdk.md` is the governing contract for SDK
  changes; `AGENTS.md` is the project guide.
- Upstream source of truth: `../ocx` (sibling checkout).

## Preferences

Not instantiated — no /hex-init run yet. Shipped defaults apply.

## Memory

- **Discussion handed off → loop (2026-12-18):**
  `.agents/discussions/sdk-family-rebuild.md` — rebuild of the SDK on the
  family contract and `ocx` 0.7.0, with a Python backend for `ocx-sdkgen`.
  26 items settled by the owner on 2026-12-17 and 2026-12-18.
  The goal ran in the session that settled it, on branch
  `hex/sdk-family-rebuild`. Its result is
  https://github.com/ocx-sh/ocx-sdk-python/pull/42, which the owner merges.
  Review records: `.agents/reviews/`.
  Research for it:
  `.agents/research/research_rust_sdk_reference_map.md`,
  `.agents/research/research_python_sdk_state_inventory.md`,
  `.agents/research/research_python_generated_sdk_prior_art.md`.
- **ADR proposed (2026-12-18):** `.agents/adrs/adr_python_sdk_rebuild.md` —
  architecture of the rebuilt SDK and of the Python backend of `ocx-sdkgen`
  (generated layer in `src/ocx_sdk/_generated/`, blocking API, stdlib only).
  Research for it: `.agents/research/research_sdkgen_backend_map.md`,
  `.agents/research/research_python_rebuild_residual_map.md`.
- **Plan done (2026-12-18):** `.agents/plans/plan_python_sdk_rebuild.md` —
  stages S5 to S8 and S10 of the rebuild ADR, 14 pipelines in 6 waves. The
  contract wave and P1 to P5 need no generator. Docs discovery for stage S9:
  `.agents/discovery/docs-plan.md`.
- **Plan done (2026-12-18):** `.agents/plans/plan_sdkgen_python_backend.md` —
  Python backend of `ocx-sdkgen`, stages S1 to S4 of the rebuild ADR. It landed
  as https://github.com/ocx-sh/ocx/pull/866; its worktree and branch are removed.
- **Plan done (2026-12-18):** `.agents/plans/plan_docs_rework.md` — stage S9
  of the rebuild ADR: example harness with committed captures, page rework,
  generated API reference, docs gate, `docs-review`.
- **Finalized (2026-12-18):** `hex/sdk-family-rebuild` — the series is recomposed, the
  release gate `task verify` is green, and
  https://github.com/ocx-sh/ocx-sdk-python/pull/42 carries the ledger. The merge is
  the owner's.
- **Plan done (2026-12-22):** `.agents/plans/plan_sdkgen_argument_shapes.md` —
  the SDK regenerated for the new `ocx-sdkgen` argument shapes, for
  https://github.com/ocx-sh/ocx/issues/876, on branch
  `hex/sdkgen-argument-shapes`. The ledger is in its pull request; the merge is
  the owner's.
