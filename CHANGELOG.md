<!-- doc_type: changelog -->

# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Exit 86, consent refused by default, forge tokens redacted *(errors)*
- Error_envelope, ErrorEnvelope and the tolerated_report guard *(results)*
- Type announce, claim, cascade, clean and the build receipt *(results)*
- Cascade_check and cascade_repair, report-then-fail *(package)*
- Announce and claim, with the forge credential rung on OcxConfig *(package)*
- 0.6.1 flags, Ocx.clean and package.receipt *(client)*
- Read the build receipt through ocx package receipt *(package)*
- Branch claim's idempotent steady state on the envelope detail slug *(errors)*
- Starlight site on the ocx.sh theme with generated content *(site)*
- Add the generated wire and process layer *(generated)*
- Add the types, env and contract facades *(types)*
- Add typed session settings over the generated env names *(session)*
- Compose ocx env rows onto a base environment *(envmodel)*
- Retry only errors the wire marks retryable *(retry)*
- Add the bootstrap errors, options and release targets *(provision)*
- Parse the release manifest and download over https *(provision)*
- Extract the ocx binary into the bootstrap cache *(provision)*
- Adopt an existing ocx binary or ensure a pinned one *(bootstrap)*
- Re-export the generated client and the module facades *(root)*
- Generate the sidebar and the API reference from the docs *(site)*

### Changed

- Remove the hand-written client and the tiers it replaced **BREAKING**
- Audit Lighthouse pages on lanes with a result cache *(site)*

### Documentation

- Announce, claim, cascade, clean, receipt and the forge identity ladder
- Rewrite guides as use-case pages and add troubleshooting
- Settle the SDK family rebuild and hand off to a loop *(discuss)*
- Add the docs rework, the goal and the review loop bounds *(discuss)*
- Propose the architecture of the rebuilt SDK *(adr)*
- Plan the rebuild, the generator backend and the docs rework *(plan)*
- Rewrite the landing page, quickstart and README *(guide)*
- Write the task pages with captured output *(guide)*
- Rewrite the concept pages for the rebuilt SDK *(concepts)*
- Bind the command, environment and exit-code tables *(reference)*
- Add the generated-layer page, rewrite the rest *(contributing)*
- Record the closing review rounds *(review)*
- Record the execution runs and the closing report *(plan)*

### Fixed

- Adopt ocx 0.6.1 as the tested window *(compat)*
- Adopt ocx 0.6.2 as the tested window *(compat)*
- Restore uv for the docs build and the full deploy trigger paths
- Follow ocx 0.6.2 cascade repair wire names
- Cite moved agent-config rules and skills by name, not cross-kind links
- Deploy under the full nav.json claim /integrations/python/ (#33) *(ci)*
- Pin the contract tier's bootstrap to the tested ocx (#38) *(ci)*

## [0.2.0] - 2026-09-01

### Added

- Map the ocx 0.6.0 exit codes and keep a failed run's report *(errors)* **BREAKING**
- Neutralize ocx 0.6.0's kill switches and match ambient names by case *(env)* **BREAKING**
- Carry a failed run's stdout without ever printing it *(process)*
- Parse the ocx 0.6.0 report shapes and pin every presence rule *(results)* **BREAKING**
- Rename run to exec and bind the six new package commands *(client)* **BREAKING**
- Export the 0.2.0 API and pin it against the real binary *(surface)* **BREAKING**
- Honor OCX_INSTALL_CA_BUNDLE *(bootstrap)*

### Documentation

- Retarget the guide and reference at the ocx 0.6.0 surface
- Name every OCX_INSTALL_* variable where a reader looks *(bootstrap)*

## [0.1.0] - 2026-08-21

### Added

- Error taxonomy, retry policy, and the shared type vocabulary
- Hardened bootstrap — dist manifest, verified cache, binary discovery
- Spawn-env composition with secret redaction and the [env] merge
- Process lifecycle — one-shots, live handles, timeouts, stdin
- Typed client — Ocx, Project, and the package/config/patch namespaces

### Documentation

- Guide and reference site with executable snippets
[unreleased]: https://github.com/ocx-sh/ocx-sdk-python/compare/v0.2.0..HEAD
[0.2.0]: https://github.com/ocx-sh/ocx-sdk-python/compare/v0.1.0..v0.2.0
[0.1.0]: https://github.com/ocx-sh/ocx-sdk-python/tree/v0.1.0

