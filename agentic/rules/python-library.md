---
paths:
  - "src/**/*.py"
  - "tests/**/*.py"
  - "pyproject.toml"
  - "taskfile.yml"
  - "taskfiles/**"
  - "scripts/**"
---

# Python SDK deviations

The family contract in `ocx-sdk.md` and the house rules in `python-quality.md` and `python-packaging.md` apply unchanged, except where this file says otherwise.
Each deviation names the task or test file that holds it.

## Family clause coverage

| Clause | Contract section | Gate | Unverified or vacuous part |
|---|---|---|---|
| SDK-WRAP-01 | The two carve-outs | `family:check` (carve-out list, process calls) | unverified: reading heuristic. A reviewer looks for hand code that parses a reference or computes a path, slug or digest. |
| SDK-GEN-01 | Generator CLI and output | `sdkgen:check`, `sdkgen:digest-check` | none |
| SDK-DEC-01 | Generated shapes | `tests/conformance/test_decode.py` | none |
| SDK-SPAWN-01 | Spawn rules | `tests/conformance/test_spawn.py`; `family:check` process scan | none |
| SDK-VER-01 | Exception hierarchy | `test:integration` refuse binding (`tests/integration/test_refuse.py`) | none |
| SDK-SURF-01 | Session config | `tests/unit/test_surfaces.py` | none |
| SDK-PROV-01 | Provision API | `test:bootstrap`, `tests/bootstrap/test_parity.py` | none |
| SDK-ERR-01 | Exception hierarchy | corpus error cases; `family:check` `.message` scan | none |
| SDK-RETRY-01 | Retry classification | `tests/unit/test_retry.py` | unverified: reading heuristic. A reviewer compares the default schedule with the Rust defaults. |
| SDK-IDIOM-01 | Hand-written layer | `family:check` import scan and empty dependency list; `uv lock --check` | none |
| SDK-API-01 | Interface changes | `api:check`, `sdkgen:additive-proof` | `api:check` prints SKIPPED for the whole 0.3.0 cycle, since no tag holds the generated tree. Return and attribute types are unverified: reading heuristic. |

## Deviations

| Rule | Deviation | Reason |
|---|---|---|
| Optional arguments (SDK-API-01) | Optional arguments are keyword-only parameters with defaults, not setters. `griffe` does not see return or attribute types. | Python has no builder idiom; `griffe` is the API-diff tool. |
| Serialization (SDK-IDIOM-01) | The serialization library is the standard library `json`. No row lists a third-party runtime package. | The default build stays dependency-free. |
| Carve-outs (SDK-WRAP-01) | Two carve-outs of hand-written logic: `envmodel.compose`, pinned by `tests/fixtures/envmodel/cases.json` (captured from the tested binding), and `session.registry_slug`, pinned by `tests/fixtures/slug/pairs.json`. | The `ocx` binary exposes neither as a command. A pin fixture catches drift from the binary. |
| PY-SEC-03 | Session secrets reach the child environment. They are redacted in every `repr`. | The environment is the `ocx` auth carrier. |
| PY-PROC-03 | The generated spawn reads stdout and stderr with two bounded reader threads. | `communicate()` has no output cap. |
| Coverage | The generated tree is omitted (`[tool.coverage.run] omit`). Conformance and the upstream golden tests stand in. The `sys.platform` guards are excluded and run in the deep tier. | The generated tree is not hand-written, and the guards run on one platform each. |
| Docs | Example output is committed and compared (`docs:capture-check`). | A site deploy needs no registry. |

## Measured facts

Measured at the first generation of the committed tree, with `python -X importtime -c "import ocx_sdk._generated.types"`: the cumulative import time of `ocx_sdk._generated.types` was 218071 us (three runs: 200447, 218071 and 294720 us).
`ocx_sdk.types` re-exports it, so a first import of the types facade pays that cost.
