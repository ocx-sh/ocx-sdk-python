---
paths:
  - "src/**"
  - "tests/**"
  - "pyproject.toml"
---

# Feature Development Workflow

Plan with `/hex-plan`, build contract-first with `/hex-execute`, review with `/hex-review`. Plans live in `.agents/plans/`, research in `.agents/research/`, ADRs in `.agents/adrs/`. Referenced from [workflow-intent.md](./workflow-intent.md) when work classified as feature.

## Planning Phase

1. **Plan** — Human describes the feature. Run `/hex-plan`. An architecture decision or a one-way door goes through `/hex-architect` first.
2. **Research** — Persist findings as `.agents/research/research_[topic].md`.
3. **Design** — The plan reads the subsystem rules, the code and the research. It must carry testable component contracts and usage scenarios.
4. **Review** — Human reviews and approves the plan.

## Execution Phase (Contract-First TDD)

Run `/hex-execute` on the approved plan.

5. **Stub** — Type signatures and function shells that raise `NotImplementedError`. Gate: `task types` passes.
6. **Verify architecture** — Check the stubs against the plan. Optional for features touching 3 files or fewer.
7. **Specify** — Write unit and conformance tests from the plan. They fail against the stubs.
8. **Implement** — Fill the stubs until the tests pass. Gate: the tier of the changed area (`task test:unit`, `task test:conformance`, `task test:bootstrap`, `task test:integration`).
9. **Review-fix loop** — Run `/hex-review` on the diff, fix actionable findings, re-run until none remain. Deferred findings go into the commit summary.
10. **Commit** — Conventional commits on the feature branch, via `/commit`.
11. **Land** — `/hex-finalize` tidies the series. Human decides when to push (CI cost is real).

## Quality Gates

Run `task verify`. It runs the CI sequence: format, lint, types, gate-script tests, family rules, generated-layer checks, the test tiers, the docs checks, the lock and secret scans. See `quality-core.md` for the design checklist.
