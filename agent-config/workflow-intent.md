# Work-Type Router

Global rule. Classifies every task, routes to correct workflow.

## Before Starting Any Task

1. **Classify** work type via table below
2. **Check GitHub context** — scan open issues + PRs for related work:
   ```
   mcp__github__list_issues (state: "open") or gh issue list --state open --json number,title,labels
   mcp__github__list_pull_requests (state: "open") or gh pr list --json number,title,labels
   ```
   Look for: duplicate work, related context, blocking deps, acceptance criteria to reuse.
3. **Follow workflow** for classified type

## Work-Type Classification

| Signal | Type | Workflow | Plan |
|--------|------|----------|------|
| "Something broken", error report, unexpected behavior | **Bug Fix** | [workflow-bugfix.md](./workflow-bugfix.md) | `/hex-plan` when non-trivial |
| New capability, user-facing change, "add support for X" | **Feature** | [workflow-feature.md](./workflow-feature.md) | `/hex-plan` |
| Restructure, rename, extract, simplify, "clean up" | **Refactoring** | [workflow-refactor.md](./workflow-refactor.md) | `/hex-plan` |

Type ambiguous? Ask user. Mixed tasks (e.g., "fix bug + refactor nearby code") split into separate commits — bug fix first, refactor second.

## Shared Gates (All Work Types)

- **Start**: GitHub context check (above), branch confirm (never commit on `main`)
- **End**: `task verify` passes, changes committed per [workflow-git.md](./workflow-git.md)
- **Planning artifacts**: plans in `.agents/plans/` (written by `/hex-plan`), research in `.agents/research/`

## Scope Escalation

| Scope | Action |
|-------|--------|
| Trivial (< 1 hour, ≤ 3 files) | Follow workflow inline, no plan artifact |
| Small–Medium (1 hour – 2 weeks) | Write a plan with `/hex-plan` |
| Large (2+ weeks) | Write a plan with `/hex-plan`, high tier |