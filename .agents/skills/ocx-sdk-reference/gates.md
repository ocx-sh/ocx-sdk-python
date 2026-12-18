# Verification Blocks

Copy-ready commands behind each clause, grouped by language. Run a block from the repository root. A command that fails or does not exist leaves its clause unchecked, so report it as unchecked.

Contents: [Rust](#rust) · [Python](#python) · [Java](#java)

## Rust

```sh
# SDK-WRAP-01 (signal only; the clause itself is a review)
grep -rn 'Command::new' src --exclude-dir=generated --exclude='tests.rs' --exclude='tests_*.rs'
task family:check
# SDK-GEN-01
task sdkgen:check
# SDK-DEC-01
cargo nextest run -E 'test(conformance::decode)'
# SDK-SPAWN-01
cargo nextest run -E 'test(conformance::spawn)'
# SDK-VER-01
task test:integration    # sets OCX_SDK_TEST_EXPECT per binding
# SDK-SURF-01
cargo nextest run -E 'test(session_names_are_public_env_vars)'
cargo nextest run --features bootstrap -E 'test(bootstrap_reads_only_its_variables)'
# SDK-PROV-01
cargo nextest run --features bootstrap -E 'binary(~bootstrap)'
# SDK-ERR-01
cargo nextest run -E 'test(conformance::decode)'
grep -rn '\.message' src --exclude-dir=generated --exclude='tests.rs' --exclude='tests_*.rs'
# SDK-RETRY-01
cargo nextest run -E 'test(retry_mutating_needs_opt_in)'
# SDK-IDIOM-01
cargo tree -e normal --no-default-features --depth 1
task rust:deny
# SDK-API-01
task rust:semver
task sdkgen:additive-proof
```

Reading the output:

- The two `grep` commands are a signal. They skip test sources, files named `tests.rs` or `tests_*.rs`, and print nothing when the clause holds. `task family:check` is the authoritative check.
- `cargo tree` passes when the only direct dependencies are `serde` and `serde_json`.
- The `conformance` filters match the module `conformance` in `src/conformance_tests.rs`. A run that selects no test is a failure, not a pass.

## Python

Not yet built. No Python command is named here. See `languages.md` for what is missing.

## Java

Not yet built. No Java command is named here. See `languages.md`.
