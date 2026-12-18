---
summary: The SDK family contract. Eleven clauses every OCX SDK keeps, each with its ID and the check that enforces it
keywords: sdk,ocx,wrapper,generated-code,conformance,corpus,spawn,retry,bootstrap,provision,semver,idiom,family-contract
license: Apache-2.0
repository: https://github.com/ocx-sh/grimoire-lore
metadata:
  grim.requires.skills.ocx-sdk-reference: "./ocx-sdk-reference:0"
---

# SDK family contract

Every OCX SDK wraps the `ocx` binary and keeps the same eleven clauses. This
holds for the Rust SDK, the Python SDK and the Java SDK that follows. Each
clause either names a check you can run, or says `unverified: reading
heuristic` and states what a reviewer looks for.

This rule has no `paths:` and loads on every turn. An SDK change can land in any
file, so no glob fits. The rule therefore stays short. Rationale, per-language
notes and exact commands live in the `ocx-sdk-reference` skill this rule
requires. Load it before you change a clause or add a check.

Contents: [Non-negotiables](#non-negotiables) · [The gate](#the-gate) ·
[Where the depth is](#where-the-depth-is) · [Severity](#severity) ·
[Siblings](#siblings)

## Non-negotiables

Each row blocks a merge, except where it says `unverified`. A check is named by
its job. The reference skill gives the command for each language.

| # | Rule | Check | ID |
|---|---|---|---|
| 1 | Drive the `ocx` binary and hold no OCX logic of your own. | unverified: reading heuristic. A reviewer looks for code that parses a reference, computes a path, a slug or a digest, or merges `ocx` state. | SDK-WRAP-01 |
| 2 | Never edit the generated wire and process layer by hand: types, commands, exit tables, spawn and the handshake. The Python SDK is exempt until the generator has a Python backend. | The regenerate-and-diff task is red on any edit (`sdkgen:check` in the Rust SDK). | SDK-GEN-01 |
| 3 | Decode by the corpus. Keep unknown enum and union values, ignore unknown properties, leave optional fields unset, keep integers exact to 2^53-1, refuse a schema-version mismatch. | The decode conformance tests over the shared corpus. | SDK-DEC-01 |
| 4 | Spawn by the table. Use no shell, build the environment as the spawn cases say, pass secrets on stdin, bound output, support cancellation. | The spawn conformance tests over the shared spawn cases. | SDK-SPAWN-01 |
| 5 | Refuse before spawn when the contract version differs or the binary is below the generated minimum. | An integration test against an older binary that expects refusal. Rust only today. | SDK-VER-01 |
| 6 | Keep two surfaces. Provision and session config are separate APIs. Session settings are typed at the name level over generated name constants and pass values through unparsed. | A test that every session name is a public variable of the generated environment manifest, and that provision reads only its own variables. | SDK-SURF-01 |
| 7 | Provision adopts an existing binary first and downloads only on an explicit call. Verify sha256, use https only, honour the `OCX_INSTALL_*` grammar, and never run `ocx self setup` or edit PATH or a profile. | The provision tests, and the parity test against the `www-setup` knob list. | SDK-PROV-01 |
| 8 | Branch on the exit code and the detail slug, never on the message. Tolerate unknown codes and slugs. | The corpus error cases, plus a grep for reads of the message field outside the generated layer. | SDK-ERR-01 |
| 9 | Retry only an error the wire marks `retryable`. Never retry a mutating command by default, and never retry a child run through exec or spawn. Classify on the error's own command against the generated command classes. Share the default schedule. | none yet for the shared cases; each SDK's own retry unit tests. unverified: reading heuristic for the shared schedule. | SDK-RETRY-01 |
| 10 | Keep the idiom layer thin. Hand-written code holds cross-cutting behaviour only and calls the generated public API. Add no third-party runtime dependency to the default build beyond the language's serialization libraries, listed in the SDK repository's own deviation rule. | The dependency gate on the default-features build. | SDK-IDIOM-01 |
| 11 | Keep the API stable. A contract change the `ocx` ledger calls additive is a non-breaking release, and a ledgered break is major. Required arguments are constructor parameters and optional ones are setters. | The API-diff gate against the last release (Rust). unverified: reading heuristic where no tool is chosen yet (Python, Java). | SDK-API-01 |

## The gate

Run each gate from the repository root. Every one of them is a task or test name
in the SDK repository. The reference skill maps each name to its command.

- Regenerate and diff, for SDK-GEN-01.
- The conformance tests, for SDK-DEC-01, SDK-SPAWN-01 and SDK-ERR-01.
- The integration run against every pinned binary, for SDK-VER-01.
- The dependency gate and the API-diff gate, for SDK-IDIOM-01 and SDK-API-01.

A gate that cannot run in your language says so in the repository's own
rule. It does not drop the clause.

## Where the depth is

Read the file for the work you are about to do. Depth files and check commands
ship in the `ocx-sdk-reference` skill this rule requires.

| Doing | Read |
|---|---|
| Changing or adding a clause | `contract.md` |
| Working in one language | `languages.md` |
| Running or wiring a check | `gates.md` |

## Severity

MUST = block, fix before it lands. A row marked `unverified: reading heuristic`
has no runnable check. It names what a reviewer looks for instead, and it never
blocks. SDK-RETRY-01 and SDK-VER-01 have a shared check planned upstream and
gain a gate when it ships.

## Siblings

- **`rust-quality`**, **`rust-cargo`** and **`python-quality`** govern the code
  of one SDK. This rule governs what all SDKs share.
- **`code-docs`** owns comments in the SDK source.
- **`docs-quality`** owns the SDK's published pages.
