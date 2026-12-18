# Languages

What each SDK does for each clause today. Rust is built and gated. Python and Java are not yet gated, and this file says what is missing instead of naming commands that do not exist.

Contents: [Rust](#rust) · [Python](#python) · [Java](#java)

## Rust

Run the commands from the repository root.

| Clause | Mechanism in the crate | Runnable check |
|---|---|---|
| SDK-WRAP-01 | Hand code calls `Ocx` methods only. Bootstrap runs only `ocx --format json version`. | `task family:check`; the signal `grep -rn 'Command::new' src --exclude-dir=generated --exclude='tests.rs' --exclude='tests_*.rs'` is empty |
| SDK-GEN-01 | `src/generated/` is committed byte for byte. | `task sdkgen:check` |
| SDK-DEC-01 | An in-crate harness runs the corpus. | `cargo nextest run -E 'test(conformance::decode)'` |
| SDK-SPAWN-01 | An in-crate harness runs `spawn/cases.json`. | `cargo nextest run -E 'test(conformance::spawn)'` |
| SDK-VER-01 | The generated handshake; an older-binary binding expects refusal. | `task test:integration` |
| SDK-SURF-01 | `session` writes only generated manifest names. `bootstrap` reads only its own variables. | `session_names_are_public_env_vars`, `bootstrap_reads_only_its_variables` |
| SDK-PROV-01 | The `bootstrap` feature. | `cargo nextest run --features bootstrap -E 'binary(~bootstrap)'`; the `www-setup` knob parity test |
| SDK-ERR-01 | `Error::Ocx` carries exit code and detail. Hand code never reads `message`. | corpus error cases; `task family:check`; the signal `grep -rn '\.message' src --exclude-dir=generated --exclude='tests.rs' --exclude='tests_*.rs'` is empty |
| SDK-RETRY-01 | Classified on the error's command against the generated command classes. | `retry_mutating_needs_opt_in`; shared cases: none yet |
| SDK-IDIOM-01 | The default build has two direct dependencies. | `cargo tree -e normal --no-default-features --depth 1` lists `serde` and `serde_json` |
| SDK-API-01 | Required arguments go in `new`; optional ones are setters. | `task rust:semver` |

The Rust surface for these clauses:

- Session: `Session::new().var(env::NAME, value).secret(env::NAME, value)`, then `apply`. A secret is redacted in `Debug` of the session and of the applied `Ocx` (`Ocx::with_secret_env`), not in the stderr of `Error::Exited`.
- Surface: every generated item has one public path. `Ocx`, `Error`, `Outcome`, `Limits`, `CancelToken` and the argument structs sit at the crate root; reports, environment names and contract tables sit in `types`, `env` and `contract`. Enums are `#[non_exhaustive]`, and `Unknowns` and `contract::Decoded` are sealed.
- Retry: `retry::run(&policy, || call)` with a `RetryPolicy`. `with_mutating(true)` opts in to retrying mutating commands.
- Provision: `bootstrap::discover` and `bootstrap::ensure`, behind the `bootstrap` feature.

Rust deviations from the house rust rules are in the repository's own `agentic/rules/rust-library.md`. They are not part of this contract.

## Python

The Python SDK is being reworked onto this contract. Not yet built:

- No generator backend exists, so SDK-GEN-01 does not apply. Hand-written wire code is allowed until one does.
- No conformance harness consumes the shared corpus, so SDK-DEC-01, SDK-SPAWN-01 and SDK-ERR-01 are unverified: reading heuristic.
- SDK-VER-01 has a version floor only, with no handshake and no test against a binary below the minimum.
- SDK-API-01 has no chosen API-diff tool.
- SDK-IDIOM-01 can be checked by reading the dependency list in `pyproject.toml`, which should be empty. No task runs this.

Two carve-outs stay in hand-written code until the generator covers them: the `[env]` merge and the registry slug. SDK-WRAP-01 allows them.

## Java

The Java SDK follows the Rust and Python SDKs and is not built. No clause has a command, and none is named here. Every clause is unverified: reading heuristic until the repository exists. The first Java step picks its build tool, corpus runner, dependency gate and API-diff tool. It then replaces this section with a table like the Rust one.
