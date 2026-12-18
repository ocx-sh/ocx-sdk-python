# The Contract

Why each clause exists and how to verify it. Each section is named by its rule ID. The commands for Rust are in `gates.md`. The per-language state is in `languages.md`.

Contents: [SDK-WRAP-01](#sdk-wrap-01) · [SDK-GEN-01](#sdk-gen-01) · [SDK-DEC-01](#sdk-dec-01) · [SDK-SPAWN-01](#sdk-spawn-01) · [SDK-VER-01](#sdk-ver-01) · [SDK-SURF-01](#sdk-surf-01) · [SDK-PROV-01](#sdk-prov-01) · [SDK-ERR-01](#sdk-err-01) · [SDK-RETRY-01](#sdk-retry-01) · [SDK-IDIOM-01](#sdk-idiom-01) · [SDK-API-01](#sdk-api-01)

## SDK-WRAP-01

Rule: drive the `ocx` binary and hold no OCX logic of your own.

Rationale: `ocx` owns reference parsing, path layout, digests and state merging. A second copy in an SDK drifts from the binary and breaks on the next release. The SDK passes arguments in and decodes the report out.

Verification: unverified: reading heuristic. A reviewer looks for code that parses a reference, builds a content path, a slug or a digest, or merges `ocx` state. In Rust, `Command::new` outside the generated layer and the test sources is a cheap signal, see `gates.md`.

## SDK-GEN-01

Rule: never edit the generated wire and process layer by hand.

Rationale: the generator reads the `ocx` contract. A hand edit is lost on the next regeneration and hides a drift between the SDK and the binary. The Python SDK is exempt until the generator has a Python backend.

Verification: regenerate into an empty directory and diff against the committed layer. Any difference fails. Rust: `task sdkgen:check`.

## SDK-DEC-01

Rule: decode by the shared corpus. Keep unknown enum and union values, ignore unknown properties, leave optional fields unset, keep integers exact to 2^53-1, refuse a schema-version mismatch.

Rationale: the binary adds fields and values in minor releases. An SDK that rejects them breaks on a binary that adds them. One corpus makes every language decode the same bytes the same way.

Verification: run the decode cases of the corpus. Rust: the nextest filter `test(conformance::decode)`.

## SDK-SPAWN-01

Rule: spawn by the table. Use no shell, build the environment as the spawn cases say, pass secrets on stdin, bound output, support cancellation.

Rationale: a shell reopens quoting and injection. A secret in the environment or in arguments is visible to other processes. Unbounded output and missing cancellation hang a caller.

Verification: run the spawn cases. Rust: the nextest filter `test(conformance::spawn)`.

## SDK-VER-01

Rule: refuse before spawn when the contract version differs or the binary is below the generated minimum.

Rationale: a mismatched binary decodes wrongly and fails late, with a confusing error. The handshake turns the failure into one early, named refusal.

Verification: an integration run against a binary below the generated minimum, which must be refused. Rust: `task test:integration`. Python has a version floor only and Java is not built, see `languages.md`.

## SDK-SURF-01

Rule: keep two surfaces. Provision and session config are separate APIs. Session settings are typed at the name level over generated name constants and pass values through unparsed.

Rationale: the SDK must not interpret `ocx` settings, or it drifts from the binary. Provision knobs and session variables answer different questions and must not leak into each other.

Verification: a test that every session name is a public variable of the generated environment manifest, and that provision reads only its own variables. Rust: `session_names_are_public_env_vars` and `bootstrap_reads_only_its_variables`.

## SDK-PROV-01

Rule: provision adopts an existing binary first and downloads only on an explicit call. Verify sha256, use https only, honour the `OCX_INSTALL_*` grammar, and never run `ocx self setup` or edit PATH or a profile.

Rationale: a library that changes the host machine surprises its caller. Download is a side effect, so it needs an explicit call. The `OCX_INSTALL_*` grammar keeps the SDK and the install script in step.

Verification: the provision tests and the parity test against the `www-setup` knob list. Rust: the `bootstrap` test binaries, see `gates.md`.

## SDK-ERR-01

Rule: branch on the exit code and the detail slug, never on the message. Tolerate unknown codes and slugs.

Rationale: messages are prose for people and change freely. Codes and slugs are the contract. An unknown value must degrade to a generic error, not a crash.

Verification: the error cases of the corpus, plus a grep for reads of the message field outside the generated layer. Rust: both, see `gates.md`.

## SDK-RETRY-01

Rule: retry only an error the wire marks `retryable`. Never retry a mutating command by default, and never retry a child run through exec or spawn. Classify on the error's own command against the generated command classes. Share the default schedule.

Rationale: a retry of a mutating command can repeat a side effect. A child run has already done its work when it fails. The wire knows which errors are transient.

Verification: none yet for the shared cases. Language-neutral retry cases are planned upstream in the `ocx` repository. Each SDK has its own unit tests. Rust: `retry_mutating_needs_opt_in`. The shared default schedule is unverified: reading heuristic.

## SDK-IDIOM-01

Rule: keep the idiom layer thin. Hand-written code holds cross-cutting behaviour only and calls the generated public API. Add no third-party runtime dependency to the default build beyond the language's serialization libraries, listed in the SDK repository's own deviation rule.

Rationale: every dependency is a supply-chain and version risk for each consumer of a library. Logic that belongs in the generator should not be written twice.

Verification: the dependency gate on the default-features build. Rust: `cargo tree -e normal --no-default-features --depth 1` lists only `serde` and `serde_json`, and `task family:check` enforces it.

## SDK-API-01

Rule: keep the API stable. A contract change the `ocx` ledger calls additive is a non-breaking release, and a ledgered break is major. Required arguments are constructor parameters and optional ones are setters.

Rationale: consumers pin the SDK, not the binary. If an additive contract change breaks the SDK's public types, every additive release becomes a major one. Constructors and setters let fields grow without a break.

Verification: the API-diff gate against the last release. Rust: `task rust:semver`, and `task sdkgen:additive-proof` for the additive case. Python and Java: unverified: reading heuristic until a tool is chosen.
