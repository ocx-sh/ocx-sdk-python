# Docs plan: ocx-sdk 0.3.0 (the rebuilt SDK, ocx 0.7.0 only)

Output of the `docs-plan` skill, step 1 of the docs rework (ADR `adr_python_sdk_rebuild.md`, Docs architecture).
Task rows with the three need clauses live in [use-cases.yaml](use-cases.yaml). Friction logs: [friction-logs/](friction-logs/).
This directory sits outside `docs/` on purpose, because `site/scripts/gen-content.mjs` publishes everything under `docs/`.
No page prose is written here. `docs/`, `site/`, `README.md` were not touched.

- `product_shape: library`, sub-shape wrapper over a CLI. Every first-steps page owes a precondition sentence above its first fence (DOC-DISC-25), and the reference owes a parity table (DOC-DISC-24).
- `signal: friction-log-severity`. No telemetry or search log exists. The tracker holds 9 issues, 5 of them the nightly-red bot, so issue frequency cannot rank anything.
- Source of the surface: the ADR's public names, the README headings, issues 9, 13, 14, 27 and the changelog. No existing docs page title was used as a source.
- Counts: 31 tasks. first-steps 3, everyday 21, integration 7.

## Defaults taken where the skill would ask

| # | Question | Default taken |
|---|---|---|
| D1 | Product shape, none declared in a docs config | `library`, wrapper. To be written as `product-shape = "library"` under a `[tool.docs]` table in `pyproject.toml` by the page-writing stage (this run may not edit it). |
| D2 | Where the artifact lives | `.agents/discovery/docs-plan.md` (the ADR's path) plus `use-cases.yaml` (schema rows) and `friction-logs/`. |
| D3 | Ranking signal | `friction-log-severity`, the fallback the skill names for projects with no traffic. `rank` is reading order within the plan (logged tasks first, then dependency order), not a measured severity. |
| D4 | Friction log by a subagent with no repository access | Not done. The run is unattended and the rebuilt SDK has no runnable surface, so two logs were run by this agent against the wrapped binary (T02, T06). Both say so in Context. |
| D5 | Tutorial or how-to for the first-steps page | `how-to` (DOC-DISC-19: one concept, no two interacting ones). Zero tutorials, the correct count for a library of this shape. |
| D6 | `rewrite` is not in the action enum | Action `write` covers a new page and a full rewrite of an existing path. The inventory column `change` says `new`, `rewritten` or `kept`. |
| D7 | Which old pages count as deleted | A page is on the delete list only on both signals. A page whose content moves to another page is listed as `merged away`, not deleted. |
| D8 | Contributing pages | Typed as the skill says: task pages are `how-to`, the hub is `landing`, the release procedure is `runbook`. |
| D9 | Tier for contributor tasks | `everyday` for repeated contributor work, `integration` for the release runbook. |
| D10 | Sidebar generator | Starlight (`site/astro.config.mjs`), nav groups as objects with `label` and `items`. |
| D11 | Support-tier enum of the parity table | Proposed here, the ADR leaves it open: `typed` (returns a report or `None`), `outcome` (returns `Outcome[T]`), `raw` (returns `Raw`), `passthrough` (runs a child, never retried). It follows the generated `classify` modes and `contract.PASSTHROUGH`. |

## Evidence limits

- Two friction logs for 31 tasks. The rebuilt SDK does not exist yet, so a task that needs it cannot be run. Each such task carries `friction_log: none (reason)`.
- The logs ran against the binary on this machine, which is older than the tested `ocx`. They prove the failure shapes and the missing-binary path only.
- `nav_depth.py --root .` prints `not applicable: no docs-site generator config found (DOC-NAV-01)`. It does not read a Starlight config, so DOC-DISC-21 (nav break) and DOC-NAV-02 to 03 stay `unverified: reading heuristic` for this site. Add it to the grimoire-lore defect issue the ADR already plans.

## Page inventory

`doc_tier` only on `tutorial`, `how-to` and `landing`. `change`: new, rewritten, kept. Words are prose words from `strip_prose.py` for present pages, 0 for a new path.
Type source for present pages: nav label (Start, Guides, Concepts, Reference, Contributing, Changelog), then content read where the nav label was mixed.

| Path | Words | doc_type | doc_tier | change | Serves | Generated |
|---|---|---|---|---|---|---|
| README.md | 388 raw | readme | none | rewritten | T01, T03 | no |
| CHANGELOG.md | n/a | changelog | none | kept | T21 | git-cliff; needs the declaration in the `cliff.toml` header, never by hand |
| docs/index.md | 239 | landing | first-steps | rewritten | T03 | no |
| docs/guide/quickstart.md | 238 | how-to | first-steps | rewritten | T01 | no |
| docs/guide/provide-ocx.md | 0 | how-to | first-steps | new | T02 | no |
| docs/guide/projects.md | 477 | how-to | everyday | rewritten | T04 | no |
| docs/guide/run-pinned-tools.md | 245 | how-to | everyday | rewritten | T05 | no |
| docs/guide/project-environment.md | 0 | how-to | everyday | new | T06 | no |
| docs/guide/handle-errors.md | 0 | how-to | everyday | new | T07 | no |
| docs/guide/retry-calls.md | 0 | how-to | everyday | new | T09 | no |
| docs/guide/session-config.md | 0 | how-to | everyday | new | T10, T11 | no |
| docs/guide/async-and-cancel.md | 0 | how-to | everyday | new (replaces async.md) | T12 | no |
| docs/guide/pytest-fixture.md | 166 | how-to | everyday | rewritten | T13 | no |
| docs/guide/cross-platform.md | 181 | how-to | everyday | rewritten | T14 | no |
| docs/guide/from-subprocess.md | 135 | how-to | everyday | rewritten | T15 | no |
| docs/guide/publish-a-package.md | 0 | how-to | everyday | new (replaces authoring.md) | T16 | no |
| docs/guide/troubleshooting.md | 140 | troubleshooting | none | rewritten, retyped from how-to | T08 | no |
| docs/guide/reproducible-ci.md | 235 | how-to | integration | rewritten | T25 | no |
| docs/guide/hermetic-ci.md | 655 | how-to | integration | rewritten | T26 | no |
| docs/guide/mirror-and-offline.md | 0 | how-to | integration | new (absorbs vendoring.md and the mirror half of bootstrap.md) | T27 | no |
| docs/guide/check-ocx-version.md | 0 | how-to | integration | new (absorbs concepts/compatibility.md) | T28 | no |
| docs/guide/concepts/why-a-wrapper.md | 244 | explanation | none | rewritten, also carries the layering story | T03 | no |
| docs/guide/concepts/concurrency.md | 955 | explanation | none | rewritten | T30 | no |
| docs/guide/concepts/security.md | 0 | explanation | none | new (replaces errors-and-security.md) | T29 | no |
| docs/reference/api.md | 106 | reference | none | rewritten framing | T20 | yes: index page, the group pages below it come from docstrings |
| docs/reference/api/\<group\>/ (site only) | n/a | reference | none | new | T20 | yes: starlight-pydocs, one page per packed group, never a file in `docs/` |
| docs/reference/command-map.md | 307 | reference | none | rewritten, parity table | T17 | no, item set derived from `contract.COMMANDS` and proved by a bound test |
| docs/reference/environment.md | 761 | reference | none | rewritten | T18 | no, item set from `env.PUBLIC`, bound test |
| docs/reference/exit-codes.md | 0 | reference | none | new | T19 | no, item set from `types.ExitCode` and the `exit` error classes, bound test |
| docs/changelog.md | 4 | changelog | none | kept (include of CHANGELOG.md, exempt from the stub test) | T21 | include |
| docs/contributing/index.md | 74 | landing | everyday | rewritten | T22, T23, T24, T31 (routes) | no |
| docs/contributing/setup.md | 177 | how-to | everyday | rewritten | T22 | no |
| docs/contributing/docs.md | 373 | how-to | everyday | rewritten | T23 | no |
| docs/contributing/generated-layer.md | 0 | how-to | everyday | new | T24 | no |
| docs/contributing/releasing.md | 201 | runbook | none | kept | T31 | no |

Present pages with no row above: see Delete list and Merged away. 27 present docs pages: 20 are rewritten or kept in place, 6 merge or rename into new paths, 1 is deleted.

## Coverage table

| Task | Page | Verdict |
|---|---|---|
| T01 first call | docs/guide/quickstart.md, README.md | write |
| T02 provide a binary | docs/guide/provide-ocx.md (present: bootstrap.md) | write |
| T03 fit judgement | docs/index.md, docs/guide/concepts/why-a-wrapper.md | write |
| T04 declare a toolchain | docs/guide/projects.md | write |
| T05 run a pinned tool | docs/guide/run-pinned-tools.md | write |
| T06 environment as a dict | docs/guide/project-environment.md | write (missing today) |
| T07 handle a failed call | docs/guide/handle-errors.md | write (missing today) |
| T08 diagnose a message | docs/guide/troubleshooting.md | write (stub today, 140 words) |
| T09 retry | docs/guide/retry-calls.md | write (missing today) |
| T10 session settings | docs/guide/session-config.md | write (missing today) |
| T11 secrets | docs/guide/session-config.md | write (same page as T10) |
| T12 asyncio, deadline, cancel | docs/guide/async-and-cancel.md | write (present: async.md) |
| T13 pytest | docs/guide/pytest-fixture.md | write |
| T14 other platform | docs/guide/cross-platform.md | write |
| T15 replace a process wrapper | docs/guide/from-subprocess.md | write (stub today, 135 words) |
| T16 publish a package | docs/guide/publish-a-package.md | write (present: authoring.md) |
| T17 command to call | docs/reference/command-map.md | write |
| T18 setting names | docs/reference/environment.md | write |
| T19 exit status to class | docs/reference/exit-codes.md | write (missing today) |
| T20 public name lookup | docs/reference/api.md and generated pages | write |
| T21 release changes | docs/changelog.md, CHANGELOG.md | keep |
| T22 contributor setup | docs/contributing/setup.md, index.md | write |
| T23 tested example in docs | docs/contributing/docs.md | write |
| T24 regenerate the layer | docs/contributing/generated-layer.md | write (missing today) |
| T25 reproducible CI | docs/guide/reproducible-ci.md | write |
| T26 hardened environment | docs/guide/hermetic-ci.md | write |
| T27 mirror, offline | docs/guide/mirror-and-offline.md | merge (vendoring.md, bootstrap.md) |
| T28 refuse unsupported binary | docs/guide/check-ocx-version.md | merge (concepts/compatibility.md) |
| T29 security review | docs/guide/concepts/security.md | write (present: errors-and-security.md) |
| T30 shared use across threads | docs/guide/concepts/concurrency.md | write |
| T31 release | docs/contributing/releasing.md | keep |

Present pages that map to no surviving need: `docs/reference/compatibility-checklist.md` only. Every other present page maps to a task above.

## Delete list

| Page | Signal 1: no surviving need | Signal 2: stub or duplicate | Exempt? |
|---|---|---|---|
| docs/reference/compatibility-checklist.md | Maps to none of T01 to T31. It is a checklist of test names for an `ocx` window the rebuild replaces; the family clause table in the deviation rule (ADR Deviation rule item 1) takes the contributor-facing part. | 120 prose words, under the 150-word cut. No generator directive, no `# doc:` success marker. | No |

One row. The deletion is not applied: the skill withholds it until the maintainer says so.

### Merged away (not deletions)

The path goes away, the content moves, so each page fails the delete test on signal 1.

| Present page | Goes to |
|---|---|
| docs/guide/async.md | docs/guide/async-and-cancel.md |
| docs/guide/authoring.md | docs/guide/publish-a-package.md |
| docs/guide/bootstrap.md | docs/guide/provide-ocx.md and docs/guide/mirror-and-offline.md |
| docs/guide/vendoring.md | docs/guide/mirror-and-offline.md |
| docs/guide/concepts/compatibility.md | docs/guide/check-ocx-version.md |
| docs/guide/concepts/errors-and-security.md | docs/guide/concepts/security.md, docs/guide/handle-errors.md, docs/reference/exit-codes.md |

Also removed by the ADR's Existing files table and relevant to the docs: `.agents/research/docs-use-cases.md` (superseded by this artifact), `docs/guide/concepts/*` links into `reference/api.md#ocx_sdk.<Name>` anchors for names that no longer exist.

## IA plan for the sidebar

Generator: Starlight, `site/astro.config.mjs` `sidebar`. The generated API group pages stay hidden from the sidebar (`createPydocsSidebarGroup`) and are reached from `reference/api`. Nav break (DOC-DISC-21): first-steps pages sit in `Start`, the everyday hub in `Guides`.

```text
Home                          docs/index.md (landing, first-steps)
Start            [first-steps] guide/quickstart, guide/provide-ocx
Guides           [everyday]
  Run tools                   projects, run-pinned-tools, project-environment, pytest-fixture,
                              cross-platform, from-subprocess, publish-a-package
  Calls and errors            handle-errors, retry-calls, session-config, async-and-cancel, troubleshooting
Integrate        [integration] reproducible-ci, hermetic-ci, mirror-and-offline, check-ocx-version
Concepts                      why-a-wrapper, concurrency, security
Reference                     api (index of generated pages), command-map, environment, exit-codes
Contributing                  index, setup, docs, generated-layer, releasing
Changelog                     changelog
```

Depth is 2 levels at most (Guides has two sub-groups). Actions per file:

- `site/astro.config.mjs`: new `sidebar`, and `expressiveCode.shiki.langAlias` gains `python-run`; it has `python-contract` and `python-no-run` today, and the ADR names the tier `python-run`.
- `site/scripts/gen-content.mjs`: the `SPLITS` table names pages that go away (`authoring`, `bootstrap`, `errors-and-security`, `pytest-fixture` split, `hermetic-ci` split, `command-map`, `environment`). Rebuild it after the pages exist; it also needs to keep or strip the `<!-- output: <slug> -->` markers.
- `site/reference-groups.mjs`: generated from `__all__` by the packing rule below, replacing the present hand list of old names.
- `docs/index.md` links to every Start and Guides page by task, and carries the precondition sentence.

## Usage examples per page

`run` = runnable against the tested `ocx` binding (a local `registry:2` where `registry` is yes), a bound `tests/docs/<slug>.py` with a `# doc: <slug>` key, fence tier `python-run`. `no-run` = paired marker with the stated reason (DOC-EX-06), fence tier `python-no-run`. `output` = a captured output fence follows the example, rewritten by `task docs:capture`, compared by `docs:capture-check`. Every runnable example also asserts its own result in its test (DOC-EX-23).
Rows with fence `none` are bound set-equality tests of reference pages (DOC-TYPE-18). They show no example fence.

| slug | page | run | registry | output | reason (no-run) or what the example shows |
|---|---|---|---|---|---|
| home-install | docs/index.md | no-run | no | no | shell install command needs network and a package index |
| quickstart | docs/guide/quickstart.md, README.md | run | no | yes | discover the binary, call `about`, print the version (normalized) |
| provide-discover | docs/guide/provide-ocx.md | run | no | yes | `bootstrap.discover()` prints the source and version of an adopted binary |
| provide-ensure | docs/guide/provide-ocx.md | no-run | no | no | downloads from the https dist origin; the provision tests cover it against a local TLS server |
| project-init-add | docs/guide/projects.md | run | yes | yes | init a project, add a tool, print the declared bindings |
| project-lock | docs/guide/projects.md | run | yes | yes | lock the project, print the report |
| pinned-pull | docs/guide/run-pinned-tools.md | run | yes | yes | pull the toolchain |
| pinned-exec | docs/guide/run-pinned-tools.md | run | yes | yes | run a pinned tool, print its stdout |
| env-entries | docs/guide/project-environment.md | run | yes | yes | read the entry rows of the environment |
| env-compose | docs/guide/project-environment.md | run | yes | yes | `envmodel.compose(entries, base)` to a dict (carve-out) |
| errors-branch | docs/guide/handle-errors.md | run | no | yes | offline pull of an unpinned reference: catch the error, print command, exit code, category, detail (real run: 81, permission_denied, index_resolution_blocked) |
| errors-outcome | docs/guide/handle-errors.md | run | yes | yes | a command whose failure still carries a report: read `Outcome` (command chosen from the generated `Outcome[...]` methods) |
| errors-unknown-detail | docs/guide/handle-errors.md | run | no | yes | decode a document with a slug the SDK does not know: the detail is `Unknown` and the call still branches |
| retry-delays | docs/guide/retry-calls.md | run | no | yes | print `policy.delay(n)` for n=1 to 4 with `jitter=False` |
| retry-run | docs/guide/retry-calls.md | no-run | no | no | needs a real transient failure; `tests/unit/test_retry.py` covers the schedule |
| session-offline | docs/guide/session-config.md | run | no | yes | `Session` with offline and frozen set, apply to a client, print the result of a call |
| session-secret | docs/guide/session-config.md | run | no | yes | `Session.secret` value prints as `<redacted>` in `repr` |
| session-slug | docs/guide/session-config.md | run | no | yes | `registry_slug` plus `EnvPattern.fill` builds an auth variable name (carve-out) |
| async-gather | docs/guide/async-and-cancel.md | run | no | yes | `asyncio.to_thread` over two calls, gathered |
| async-cancel | docs/guide/async-and-cancel.md | run | no | yes | a fired `CancelToken` raises `CallCancelledError` |
| async-timeout | docs/guide/async-and-cancel.md | no-run | no | no | needs a child that outlives the deadline; the spawn conformance cases cover it |
| pytest-fixture | docs/guide/pytest-fixture.md | run | yes | yes | a conftest fixture and a test, run by pytest; output is the normalized pass line |
| platform-lock | docs/guide/cross-platform.md | run | yes | yes | lock for a platform other than the host |
| subprocess-before | docs/guide/from-subprocess.md | no-run | no | no | the hand-written wrapper being replaced, shown for contrast |
| subprocess-after | docs/guide/from-subprocess.md | run | no | yes | the typed replacement prints the same fact |
| publish-push | docs/guide/publish-a-package.md | run | yes | yes | create a package and push it to the local registry, print the normalized identifier |
| publish-sign | docs/guide/publish-a-package.md | no-run | no | no | needs an OIDC identity token and the Sigstore services |
| trouble-messages | docs/guide/troubleshooting.md | run | no | yes | prints `str(error)` for a missing binary and an offline refusal, the texts the entries quote |
| ci-lock-check | docs/guide/reproducible-ci.md | run | yes | yes | check-only lock against a drifted project fails, print the error |
| ci-workflow | docs/guide/reproducible-ci.md | no-run | no | no | a GitHub Actions workflow file needs a GitHub runner |
| hermetic-env | docs/guide/hermetic-ci.md | run | no | yes | `without_env` and `with_env` shape the child's variables, shown through `child_environment` |
| hermetic-frozen | docs/guide/hermetic-ci.md | run | no | yes | frozen and offline globals on a status call |
| mirror-ensure | docs/guide/mirror-and-offline.md | no-run | no | no | needs a mirror origin and a CA bundle; the provision tests cover it |
| mirror-dist-json | docs/guide/mirror-and-offline.md | no-run | no | no | a `dist.json` data shape, not code |
| version-handshake | docs/guide/check-ocx-version.md | run | no | yes | `Ocx.handshake()` prints the minimum and the found version (normalized) |
| version-refuse | docs/guide/check-ocx-version.md | no-run | no | no | needs a binary below the minimum; the refuse binding of the integration tier covers it, and the page must not name that older release |
| setup-verify | docs/contributing/setup.md | no-run | no | no | installs a toolchain and runs the whole gate |
| docs-binding | docs/contributing/docs.md | no-run | no | no | shows the `# doc:` markup itself |
| sdkgen-check | docs/contributing/generated-layer.md | no-run | no | no | needs the generator source or a built generator |
| ref-command-map | docs/reference/command-map.md | run | no | no | fence none: set equality of table rows and `contract.COMMANDS`, plus the tier enum |
| ref-environment | docs/reference/environment.md | run | no | no | fence none: set equality of rows and `env.PUBLIC` |
| ref-exit-codes | docs/reference/exit-codes.md | run | no | no | fence none: set equality of rows and the generated error classes |

Pages with no example: why-a-wrapper, concurrency, security (explanation, prose and tables), api (generated), changelog, releasing, contributing/index.

Tally (from the table): 42 rows. 39 shown as fences, 3 fence-less bound tests. Runnable 29 (26 fenced, 3 fence-less). No-run 13. With captured output 26. Of the 29 runnable, 11 need the registry and 18 do not.

## Reference: what the API pages need

Pages the generated reference produces from docstrings: `docs/reference/api.md` (index and framing, 106 prose words today, never a stub: DOC-TYPE-20 needs framing prose around the directive) and every `reference/api/<group>/` page. Nothing else is generated.

Surface size (counted on the Rust SDK's generated tree, the same contract): about 280 report and enum types, 76 argument objects, about 75 `Ocx` methods, 54 to 57 env constants, about 25 error classes. More than 490 public names. Single-page generation breaks the 800-element DOM budget by an order of magnitude, as the present site's 31 thousand nodes on one page did.

Needs, in the ADR's order (Docs architecture, Site needs):

1. Packing rule in `site/reference-groups.mjs`, generated from the `__all__` lists, not hand-edited: members fill a page in `__all__` order until a DOM estimate reaches 700 elements, then a new page starts. A class split over pages keeps the `cont` pattern.
2. The per-member DOM estimate calibrated once from one built page (stage S9) and stored beside the rule. The ADR gives no figure.
3. `check-reference.mjs` fails when a public name or public member is on no page.
4. Fallback if `site:lighthouse` still fails after packing (HTML 14,200 bytes, scripts 11 KB, total 147 KB, DOM 800, four categories at 1): `<Path>Args` classes and `env` constants render as compact tables of name, type and default, with no per-member section. Plan for that now: 76 argument objects and 57 constants are the bulk and have uniform shape.
5. One public path per object (facades `types`, `env`, `contract`): the group pages must document an object under its canonical path, or the links from guides break.
6. Docstrings. Hand modules need Google-style docstrings with `Raises:`. Whether the generated types carry docstrings is not stated by the ADR, and ruff `D` is the rule the ADR's fallback would waive for the generated tree. Check the first emitted tree: a type with no docstring renders as a bare signature.
7. `griffe` handling of keyword-only dataclass fields and of `__all__ +=` is unconfirmed (ADR not-verified item). Run `griffe` on the first generated tree before writing any link to `api.md#...`.

## Seeded declarations

Comment lines, directly below any front matter, never as YAML. `doc_tier` only on tutorial, how-to and landing. The page-writing stage adds them with each rewrite. `docs/changelog.md` and README already carry a type. `CHANGELOG.md` gets its line from the `cliff.toml` header.

| Path | Lines |
|---|---|
| README.md | `<!-- doc_type: readme -->` |
| docs/index.md | `<!-- doc_type: landing -->` `<!-- doc_tier: first-steps -->` |
| docs/guide/quickstart.md, provide-ocx.md | `<!-- doc_type: how-to -->` `<!-- doc_tier: first-steps -->` |
| docs/guide/ projects, run-pinned-tools, project-environment, handle-errors, retry-calls, session-config, async-and-cancel, pytest-fixture, cross-platform, from-subprocess, publish-a-package | `<!-- doc_type: how-to -->` `<!-- doc_tier: everyday -->` |
| docs/guide/troubleshooting.md | `<!-- doc_type: troubleshooting -->` |
| docs/guide/ reproducible-ci, hermetic-ci, mirror-and-offline, check-ocx-version | `<!-- doc_type: how-to -->` `<!-- doc_tier: integration -->` |
| docs/guide/concepts/ why-a-wrapper, concurrency, security | `<!-- doc_type: explanation -->` |
| docs/reference/ api, command-map, environment, exit-codes | `<!-- doc_type: reference -->` |
| docs/changelog.md, CHANGELOG.md | `<!-- doc_type: changelog -->` |
| docs/contributing/index.md | `<!-- doc_type: landing -->` `<!-- doc_tier: everyday -->` |
| docs/contributing/ setup, docs, generated-layer | `<!-- doc_type: how-to -->` `<!-- doc_tier: everyday -->` |
| docs/contributing/releasing.md | `<!-- doc_type: runbook -->` |

Present state: all 27 present docs pages already declare a type and 17 declare a tier, so the retrofit cost is the 12 new paths plus the type changes (troubleshooting from how-to, contributing/index from how-to to landing, quickstart from tutorial to how-to). CHANGELOG.md has none.

## What the ADR leaves undecided, that page writers will hit

1. The parity table's support-tier enum (DOC-DISC-24). Default D11 above; confirm before writing `command-map.md`.
2. How the capture registry gets a package. The ADR names a task-started `registry:2` and a normalizer for the port, but not who publishes the fixture package, how `ocx` is told the plain-http registry is allowed, or what placeholder the page shows for host and port (for example `localhost:<port>`).
3. Whether one slug may be cited by two pages. `quickstart` is shown on the quickstart page and in the README. `doc_examples.py` behaviour with a doubly cited key is unproven.
4. The paired no-run marker's exact syntax. DOC-EX-06 wants a `: <reason>` suffix and a close marker; the ADR only names the fence tier `python-no-run`.
5. The exact normalizer token for the `ocx` version string in shown output, and whether prose may state `0.7.0` (the records check pins it in README and `api.md`; other pages are unpinned).
6. How the shown `region` handles setup. A runnable example needs a temp project directory; the ADR's `# doc-begin` and `# doc-end` markers decide what the reader sees. Shown code must stay a working program for the page.
7. The output marker `<!-- output: <slug> -->` must survive `gen-content.mjs` or be stripped in a defined way, and the captured fence must render as a plain `text` fence. The site is on theme 0.5.0, which has no `ShellSession` frame; the ADR asks for 0.7.0 or newer, so the plain pair is the safe default.
8. Whether the generated types carry docstrings, and the `griffe` behaviour (reference section, items 6 and 7).
9. How `CHANGELOG.md` gets its declaration. It is git-cliff output, never hand-edited, so the `cliff.toml` header must emit the comment.
10. The shipped checks the gate passes by explicit file list (ADR: `doc_examples.py` lacks `--changed-only` and `--bindings`, its runnable tiers match none of `python-run`; `nav_depth.py` does not read Starlight). The first-steps budget (more than 4 fences from the example heading) is checked by `page_type.py` only if it reads `python-run` as a command fence.
11. Which command demonstrates `Outcome` in `errors-outcome`. The ADR gives the mode names, not a command; pick it from the first generated tree and keep it free of a registry if one exists.
12. Windows and macOS: output is captured on Linux only. A page example must not print a path or a host-specific value.

## Checks run for this artifact

```text
grep -cE "^    user_need:|^    tier:" use-cases.yaml            -> 31 and 31
fabricated number grep (percent, votes, respondents)           -> no output
friction logs: 3 level-2 headings each, prompt lines present, no fix section, persona phrase present
nav_depth.py --root .                                          -> not applicable (no recognized generator config)
```
