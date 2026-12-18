# Research: Prior art for a generated, dependency-free Python SDK

## Metadata
**Date:** 2026-12-17
**Domain:** packaging
**Triggered by:** discussion `.agents/discussions/sdk-family-rebuild.md` (Python backend for the SDK generator and the hand-written layer above it)
**Expires:** 2027-06-17

Scope note: findings only, no recommendation. Evidence came from web search snippets and a few page fetches. Items marked `[unverified]` rest on a single search snippet or a mirror, and a claim marked `[old]` is older than about 18 months (before 2025-06). Several searches returned nothing on the exact question; those gaps are listed under Negative.

## Direct Answer

Option space per axis, evidence-weighted, no pick.

1. **Data model.** Stdlib-only generators are rare. Smithy Python emits keyword-only dataclasses ([smithy-python shapes design](https://jonathan343.github.io/smithy-python/designs/shapes)). protobuf emits `_pb2.py` that imports the `google.protobuf` runtime, so it is not dependency-free ([protobuf.dev](https://protobuf.dev/reference/python/python-generated/)). botocore keeps service JSON models as data and has only third-party generated stubs ([mypy_boto3_builder via search](https://pypi.org/project/boto3-stubs)). Dependency-carrying generators dominate: pydantic (Stainless-based SDKs, `datamodel-code-generator` default), attrs (`openapi-python-client`), httpx plus Kiota packages ([Kiota deps](https://learn.microsoft.com/openapi/kiota/dependencies)). `datamodel-code-generator` can also emit `dataclasses`, `TypedDict` and `msgspec.Struct` ([PyPI](https://pypi.org/project/datamodel-code-generator)).
2. **Decoder style.** Hand-emitted `from_json` per class: no runtime reflection, more generated lines. Generic walker over type hints: less generated code, a reflection cost per decode. Both are used by third-party libs (mashumaro compiles per-class code; dataclass-wizard uses mixins) ([mashumaro](https://pypi.python.org/pypi/mashumaro)). No stdlib-only prior art for either was found.
3. **Forward compatibility.** Four patterns in the wild: `Literal` plus passthrough (Stainless, [docs](https://www.stainless.com/docs/sdks/python/)); `str` annotation plus a `StrEnum` for discovery, and an `Unknown` dataclass arm with a `tag: str` for unions (Smithy Python design); `Enum | str` union opt-in per enum (Speakeasy, [docs](https://www.speakeasy.com/docs/sdks/manage/forward-compatibility)); catch-all member `UNKNOWN_TO_SDK_VERSION` (rejected by Smithy for needing accessors).
4. **API stability.** Smithy Python chose `@dataclass(kw_only=True)` so added members never break positional callers. Griffe flags a new required parameter, a positional-to-keyword-only change, a removed parameter or object ([griffe checking](https://mkdocstrings.github.io/griffe/guide/users/checking/)). Griffe does not check return or attribute types, and dataclass fields are not mentioned in its breakage list. Griffe 2.4.1 was released 2026-10-22 with one maintainer ([PyPI](https://pypi.org/project/griffe/)). `pidiff` and `aexpy` show no confirmed recent activity.
5. **Sync and async.** Three prior-art routes: unasync-style codegen (elasticsearch-py, psycopg), library-level dual implementations, and sync-only. elasticsearch-py regenerates `_sync` from `_async` and diffs a `_sync_check` copy ([run-unasync.py](https://sources.debian.org/data/main/p/python-elasticsearch/9.1.0-2/utils/run-unasync.py)). psycopg ships a `tools/async_to_sync.py` with a check mode (inferred from a snippet only, `[unverified]`). No source describing a `to_thread` wrapper for a child-process SDK was found.
6. **Process tree kill.** POSIX: `start_new_session=True` then `os.killpg` ([Zaharia](https://alexandra-zaharia.github.io/posts/kill-subprocess-and-its-children-on-timeout-python)). Windows: a job object with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` is the only no-psutil route that kills a tree; `CREATE_NEW_PROCESS_GROUP` only scopes Ctrl+Break ([bpo msg](https://go.mail-archive.com/python-bugs-list@python.org/msg479476.html)). Stdlib `ctypes` is the route; a gist uses pywin32 `[old]` (2015).
7. **Honest generated tree.** Committed output plus regenerate-and-diff is the norm (elasticsearch-py, psycopg). Type-check and lint exclusion of generated trees is common (azure pylintrc skips `_generated`); pyright strictness on generated code is opt-in per package in azure-sdk-for-python.
8. **Dependency gates.** `deptry` (0.25.1, 2026-03) checks imports against declared dependencies ([deptry](https://github.com/osprey-oss/deptry)); `import-linter` layers contracts enforce direction between packages ([docs](https://import-linter.readthedocs.io/en/stable/contract_types/layers/)). No source shows a project asserting an empty `dependencies` list in CI; that is a few lines of `tomllib` and was not found as a named tool.

## Technology Landscape

### Trending
| Tool | Role | Evidence |
|---|---|---|
| Pyrefly 1.x (Meta) | type checker, stable | 1.0.0 released 2026-05-12 ([pyrefly blog](https://pyrefly.org/blog/v1.0/)) |
| ty (Astral) | type checker, pre-1.0 | beta Dec 2025, 0.0.37 in May 2026 per one article `[unverified]` ([byteiota](https://byteiota.com/?p=14656)) |
| griffe 2.x | API diff and docs model | 2.4.1 on 2026-10-22 ([PyPI](https://pypi.org/project/griffe/)) |
| Open enums in SDK generators | forward-compat | Speakeasy added Go/Python/TS 2024-05 ([blog](https://speakeasy.com/blog/open-enums)) `[old]` |
| Kubernetes Python client regen on newer OpenAPI Generator | generated-tree modernisation | Google OSS blog 2026-11, from search snippet only `[unverified]` ([blog](https://opensource.googleblog.com/2026/11/kubernetes-python-client-modern-overhaul-ai-ml.html)) |

### Established
| Tool | Role | Evidence |
|---|---|---|
| `dataclasses` (`kw_only`, `slots`, `frozen`) | stdlib model | ([docs](https://docs.python.org/3.12/library/dataclasses.html)) |
| pydantic v2 | validation models in Stainless-style SDKs | OpenAI and Anthropic SDK `_models.py` ([OpenAI mirror](https://sources.debian.org/data/main/p/python-openai/2.10.0-1/src/openai/_models.py)) |
| attrs via openapi-python-client | generated models | ([PyPI](https://pypi.org/pypi/openapi-python-client)) |
| unasync / unasyncd | async-to-sync codegen | unasync 0.6.0 (2024-05) ([CERN mirror](https://simple-repository.app.cern.ch/project/unasync)) `[old]` |
| import-linter | layering contracts | ([docs](https://import-linter.readthedocs.io/en/stable/contract_types/layers/)) |
| deptry | dependency hygiene | 0.25.1 ([mirror](https://simple-repository.app.cern.ch/project/deptry)) |
| mypy `stubtest` | stub vs runtime | ([docs](https://mypy.readthedocs.io/en/latest/stubtest.html)) |
| protobuf `_pb2.py` | generated code with a runtime package | ([protobuf.dev](https://protobuf.dev/reference/python/python-generated/)) |

### Emerging
| Tool | Role | Evidence |
|---|---|---|
| msgspec `Struct` | fast JSON decode, one extension dependency | ~0.4 us per Struct vs 0.7 us per dataclass decode, author benchmark ([msgspec benchmarks](https://jcristharif.com/msgspec/benchmarks.html)) |
| Smithy Python | AWS generator, dataclass-based | design docs only; maturity not checked ([smithy-python](https://github.com/smithy-lang/smithy-python)) |
| TypeSpec http-client-python (Azure) | `_generated` subdir with customization layer | ([emitter lib.ts](https://cdn.jsdelivr.net/npm/@typespec/http-client-python@0.35.0/emitter/src/lib.ts)) |

### Declining
| Tool | Signal |
|---|---|
| layer-linter | deprecated for import-linter ([layer-linter](https://pypi.python.org/pypi/layer-linter/)) `[old]` |
| aexpy | last push about 2 years ago per an undated snapshot ([Socket](https://socket.dev/pypi/package/aexpy)) `[unverified]` |
| OpenAPI Generator python-legacy | k8s client on v4.3.0 through k8s 1.35, migration under way ([Google OSS blog](https://opensource.googleblog.com/2026/11/kubernetes-python-client-modern-overhaul-ai-ml.html)) `[unverified]` |
| unasync library | no release since 2024-05 ([CERN mirror](https://simple-repository.app.cern.ch/project/unasync)); elasticsearch-py runs its own script around it |

## Design Patterns Worth Considering

- **Kw-only dataclass structs plus an `Unknown` union arm.** Smithy Python: `@dataclass(kw_only=True)`, immutable defaults assigned directly, `field(default_factory=...)` for lists and maps, `field(repr=False)` for sensitive members, union arms as separate dataclasses with an `Unknown` arm holding `tag: str` ([design](https://jonathan343.github.io/smithy-python/designs/shapes)).
- **String field plus a discovery enum.** Smithy types enum members as `str` and also emits a `StrEnum` for discoverability (same page).
- **`Literal` passthrough.** Stainless maps enums to `Literal`, so an unseen value passes through ([Stainless Python docs](https://www.stainless.com/docs/sdks/python/)).
- **Per-enum opt-in open enum.** Speakeasy `x-speakeasy-unknown-values: allow` gives `Status | str` ([forward-compat docs](https://www.speakeasy.com/docs/sdks/manage/forward-compatibility)).
- **Extra-field retention.** Pydantic `extra="allow"` keeps unknown keys on the instance in OpenAI and Anthropic SDKs; openapi-python-client keeps them in `additional_properties` ([issue 961](https://github.com/openapi-generators/openapi-python-client/issues/961)).
- **Generated/hand-written split directory.** TypeSpec Python `generation-subdir: _generated` keeps regenerated code apart from customizations; Azure policy forbids hand edits in generated files ([Azure CONTRIBUTING](https://github.com/Azure/azure-sdk-for-python/blob/main/CONTRIBUTING.md), [emitter](https://cdn.jsdelivr.net/npm/@typespec/http-client-python@0.35.0/emitter/src/lib.ts)).
- **Regenerate-and-diff with a scratch copy.** elasticsearch-py regenerates into `_sync_check` and diffs against `_sync` ([script](https://sources.debian.org/data/main/p/python-elasticsearch/9.1.0-2/utils/run-unasync.py)).
- **Runtime/gencode version handshake.** protobuf generated code calls `ValidateProtobufRuntimeVersion` on import ([protobuf tutorial](https://protobuf.dev/getting-started/pythontutorial/)); relevant to refusing a contract-version mismatch.
- **Exact big integers via `parse_int`.** `json.loads(parse_int=...)` receives the digit string of each integer; the default is `int(num_str)` ([json docs](https://docs.python.org/3.15/library/json.html)). Python ints are arbitrary precision, so the 2^53-1 limit is a range check, not a precision problem ([chain.link note](https://docs.chain.link/ccip/tools/sdk/guides/json-integer-precision)).
- **Job object kill-on-close.** `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`, job created, child assigned before it runs (suspended start), nested jobs allowed on Windows 8+ ([processkit Windows backend, Rust](https://docs.rs/crate/processkit/0.10.0/source/src/sys/windows.rs)).
- **Exclude-list built from `ruff format --check`.** Zephyr generates a format exclude list from check output ([gen_format_exclude.py](https://pigweed.googlesource.com/third_party/github/zephyrproject-rtos/zephyr/+/0f0bb7e6e9c2bc4d42902967445c29e7d6bc10ed/scripts/ruff/gen_format_exclude.py)).
- **Re-export aliasing for pyright.** kubernetes-client PR 1973 aliases re-exports in generated `__init__.py` so pyright treats them as public ([PR 1973](https://github.com/kubernetes-client/python/pull/1973)).

## Key Findings

### Axis 1: data model and decoders
1. Smithy Python generates structures as keyword-only dataclasses and notes it avoids hand-writing `__repr__` and `__eq__`; `slots` is not mentioned on the page. [design](https://jonathan343.github.io/smithy-python/designs/shapes)
2. `datamodel-code-generator` outputs pydantic v1/v2, dataclasses, TypedDict or msgspec Struct, pydantic BaseModel by default; `--frozen-dataclasses` applies to dataclass output only. [PyPI](https://pypi.org/project/datamodel-code-generator)
3. msgspec's own benchmark: decoding a Struct 0.4 us, a dataclass 0.7 us (1.6x); author-run, so an upper bound. A critique argues most pydantic-vs-msgspec benchmarks skip validation on the non-pydantic side and finds 6.8x with validation on. [msgspec benchmarks](https://jcristharif.com/msgspec/benchmarks.html), [danilchenko.dev](https://www.danilchenko.dev/posts/msgspec-vs-pydantic/)
4. Plain dataclasses do not validate, so a decode-speed comparison to validating libraries is not like for like. A maintainer gist shows attrs slightly ahead of dataclasses for construction. [msgspec benchmark index](https://jcristharif.com/msgspec/benchmarks.html)
5. `slots=True` and `kw_only=True` are applied by the decorator at class-body time, so import cost scales with class count, not flags. No measurement of that cost was found; `python -X importtime` is the suggested check. [dataclasses docs](https://docs.python.org/3.12/library/dataclasses.html)
6. `slots=True` returns a new class and breaks no-arg `super()`; `kw_only` fields are left out of `__match_args__`. [dataclasses docs](https://docs.python.org/3.12/library/dataclasses.html)
7. Kiota Python needs `microsoft-kiota-abstractions` and, at runtime, `microsoft-kiota-http` (httpx) plus serialization packages, so it is not dependency-free. [Kiota dependencies](https://learn.microsoft.com/openapi/kiota/dependencies)
8. protobuf Python gencode needs the `google.protobuf` package and checks gencode vs runtime version. [protobuf.dev](https://protobuf.dev/reference/python/python-generated/), [runtime_version.py](https://fuchsia.googlesource.com/third_party/protobuf/+/07cf37ec6f4d1bfedb47c2eade77d23c71d5e38f/python/google/protobuf/runtime_version.py)
9. boto3-stubs generate TypedDict response types from botocore's JSON schemas; botocore itself stays data-driven. The runtime-dict claim was not confirmed directly. [boto3-stubs](https://pypi.org/project/boto3-stubs), [botocore-stubs](https://pypi.org/project/botocore-stubs)
10. Third-party dict conversion libs (mashumaro, dataclass-wizard, typed-json-dataclass) add `from_dict` to dataclasses; all are dependencies. [mashumaro](https://pypi.python.org/pypi/mashumaro), [dataclass-wizard](https://simple-repository.app.cern.ch/project/dataclass-wizard)

### Axis 2: forward compatibility
11. Stainless: enums become `Literal` so new server values pass through. [Stainless Python](https://www.stainless.com/docs/sdks/python/)
12. Stainless-based OpenAI and Anthropic SDKs use a pydantic base model with extra fields allowed; this comes from mirrored source, `[unverified]` as docs. [OpenAI `_models.py`](https://sources.debian.org/data/main/p/python-openai/2.10.0-1/src/openai/_models.py)
13. Smithy Python: enum members typed `str` plus a `StrEnum`; an `UNKNOWN_TO_SDK_VERSION` variant was rejected because every structure needed getters and setters, and int enums have no placeholder. Unknown union arm is a dataclass with `tag: str`; an inheritance design with `value=None` was criticised as misleading. [design](https://jonathan343.github.io/smithy-python/designs/shapes)
14. Speakeasy: per-enum `x-speakeasy-unknown-values: allow`; Python shows unknown values as raw strings in a `Status | str` union. Announced 2024-05-15. [blog](https://speakeasy.com/blog/open-enums), [docs](https://www.speakeasy.com/docs/sdks/manage/forward-compatibility) `[old]`
15. smithy4s uses an `alloy#openEnum` trait adding `$Unknown`. [smithy4s docs](https://disneystreaming.github.io/smithy4s/docs/codegen/customisation/open-enums) (adjacent, Scala)
16. openapi-python-client stores unknown keys in `additional_properties`, and an open issue shows `from_dict(dict())` differing from `__init__` on defaults (v0.13.4, v0.17.2). [issue 961](https://github.com/openapi-generators/openapi-python-client/issues/961)
17. Absent vs null: Smithy uses `field(default_factory=...)` for collections; no source found describing an `UNSET` sentinel in Python generators beyond the openapi-python-client issue above. [design](https://jonathan343.github.io/smithy-python/designs/shapes)
18. Python `json.loads` keeps arbitrary-size ints exact; `parse_int` gets the digit string. A python.org thread asks whether very large ints should become floats, with no documented size limit. [json docs](https://docs.python.org/3.15/library/json.html), [discuss.python.org](https://discuss.python.org/t/should-python-json-decoders-silently-convert-oversized-integers-to-float/109278)
19. protobuf gencode refuses a runtime older than the gencode, and warns when gencode is one major behind: a version-refusal precedent. [runtime_version.py](https://fuchsia.googlesource.com/third_party/protobuf/+/2d4414f384dc499af113b5991ce3eaa9df6dd931/python/google/protobuf/runtime_version.py)

### Axis 3: API stability and diff tools
20. Smithy states its reason for keyword-only: positional arguments break when later updates add members. [design](https://jonathan343.github.io/smithy-python/designs/shapes)
21. `griffe check` compares against the latest git tag by default or against `name==version` from PyPI; needs tags fetched in CI. [checking guide](https://mkdocstrings.github.io/griffe/guide/users/checking/)
22. Griffe breakage kinds: parameter moved, removed, kind changed (incl. to/from keyword-only), default changed, required changed, required added; object removed or kind changed; base class removed. Return-type and attribute-type changes are "not yet supported". [checking guide](https://mkdocstrings.github.io/griffe/guide/users/checking/)
23. Griffe's "attribute value changed" check was removed in 2.4.1 for false positives; docs warn that non-standard public-API markers can give false positives or misses. [checking guide](https://mkdocstrings.github.io/griffe/guide/users/checking/)
24. Griffe 2.4.1 (2026-10-22): Production/Stable, Python 3.11 to 3.15, one maintainer; 2.3.1 and 2.3.2 yanked. [PyPI](https://pypi.org/project/griffe/)
25. Griffe states "your public API is what you say it is", with underscore prefixes as private markers; how it treats `__all__` and dataclass fields was not confirmed on the fetched page. [checking guide](https://mkdocstrings.github.io/griffe/guide/users/checking/), [public APIs recommendations](https://mkdocstrings.github.io/griffe/guide/users/recommendations/public-apis)
26. `stubtest` checks stubs against runtime by importing the package; it is not a version-to-version check. [mypy docs](https://mypy.readthedocs.io/en/latest/stubtest.html)
27. `pidiff` supports pure-Python modules only; maintenance date not confirmed. `aexpy` (ISSRE 2022 paper) has an undated "about 2 years since last push" snapshot. [pidiff guide](https://rohanpm.github.io/pidiff/user-guide.html), [Socket](https://socket.dev/pypi/package/aexpy) `[old]` `[unverified]`
28. `pyrefly` 1.0.0 stable 2026-05-12; `ty` pre-1.0. No source found for either having an API-diff feature. [pyrefly v1.0](https://pyrefly.org/blog/v1.0/)
29. A 2026 arXiv paper on Python API breaking changes appeared in results; not read. [arXiv 2603.27524](https://arxiv.org/html/2603.27524v1)

### Axis 4: sync/async and child processes
30. elasticsearch-py generates `_sync` from `_async` with `unasync.Rule`, a rename table (`AsyncTransport` to `Transport`), and a diff against `_sync_check`; it works around `typing.Awaitable[...]` not being handled. [run-unasync.py](https://sources.debian.org/data/main/p/python-elasticsearch/9.1.0-2/utils/run-unasync.py)
31. unasync originated with urllib3; 0.6.0 (2024-05) requires Python 3.8+. `unasyncd` is a separate AST-based tool "largely inspired" by it. [PyPI unasync](https://pypi.org/project/unasync/0.5.0/), [unasyncd](https://pypi.org/project/unasyncd/)
32. psycopg3 packages a `tools/async_to_sync.py` that fails when committed sync files differ; whether it wraps unasync is unconfirmed. [Debian source](https://sources.debian.org/src/psycopg3/3.3.2-1/tools/async_to_sync.py) `[unverified]` (direct fetch returned 404)
33. asyncio docs: `Process.wait()` and `communicate()` have no timeout parameter, so wrap in `asyncio.wait_for()`; cancelling `communicate()` loses no already-read output. [asyncio subprocess](https://docs.python.org/3.13/library/asyncio-subprocess.html)
34. A `shell=True` timeout kills only the shell and leaves the child, which hung a second `communicate()` (CPython issue 26534); fix direction is group kill. [bug report](https://www.python.org/pipermail/new-bugs-announce/2016-March/025342.html) `[old]`
35. POSIX recipe: `start_new_session=True`, `os.killpg` after `TimeoutExpired`; replaces `preexec_fn=os.setsid`; POSIX only. [Zaharia](https://alexandra-zaharia.github.io/posts/kill-subprocess-and-its-children-on-timeout-python)
36. Windows has no process tree; kill-on-close job objects are the mechanism; `CREATE_NEW_PROCESS_GROUP` plus Ctrl+Break is a polite stop for console programs only. [Microsoft blog](https://learn.microsoft.com/zh-cn/archive/blogs/reiley/process-and-job-objects) `[old]`, [bpo msg](https://go.mail-archive.com/python-bugs-list@python.org/msg479476.html)
37. Nested jobs need Windows 8+; Python 3.9+ already requires it, which matters when the parent sits in a CI runner job. [bpo msg](https://go.mail-archive.com/python-bugs-list@python.org/msg479476.html)
38. Extra keyword args to `asyncio.create_subprocess_exec` reach `Popen`; `start_new_session` there was stated from general knowledge, not a cited source. [asyncio docs](https://docs.python.org/3.13/library/asyncio-subprocess.html) `[unverified]`

### Axis 5: generated code in the repo
39. Azure: "regenerate with the latest generator" first when generated code has typing errors; PRs against generated files are not accepted. [static_type_checking.md](https://sources.debian.org/src/python-azure/20251118%2Bgit-1/doc/dev/static_type_checking.md), [CONTRIBUTING](https://www.github.com/Azure/azure-sdk-for-python/blob/main/CONTRIBUTING.md)
40. Azure pylintrc skips `_vendor|_generated|_restclient|samples|examples|test|tests|doc`; pyright is enabled per package via `[tool.azure-sdk-build]`, and one package has it off with a TODO. [pylintrc](https://sources.debian.org/src/python-azure/20251202%2Bgit-1/pylintrc), [pyproject](https://sources.debian.org/src/python-azure/20251118%2Bgit-1/sdk/projects/azure-projects/pyproject.toml)
41. kubernetes-client/python generated about 400,000 lines of API and model code with OpenAPI Generator v4.3.0 through k8s 1.35; its generated `__init__.py` header says to fix upstream. [Google OSS blog](https://opensource.googleblog.com/2026/11/kubernetes-python-client-modern-overhaul-ai-ml.html), [PR 1973](https://github.com/kubernetes-client/python/pull/1973) `[unverified]`
42. Ruff: `exclude` scoped under `[tool.ruff.format]` or `[tool.ruff.lint]` limits an exclusion to one tool; `force-exclude` is needed when files are passed explicitly. Nothing found on formatter idempotency over generated output. [Ruff configuration](https://docs.astral.sh/ruff/configuration)
43. A pyright discussion reports pyright follows the field specifier's `kw_only` default rather than the decorator's, per PEP 681 text; separate threads say derived dataclasses do not inherit `kw_only`. [discuss.python.org](https://discuss.python.org/t/dataclass-transform-how-to-treat-kw-only-parameter-defaults-of-field-specifiers/59215), [PEP 681](https://peps.python.org/pep-681/)
44. No source found for `py.typed` in a `src/` wheel with generated subpackages, or for coverage `omit` of generated trees.

### Axis 6: dependency and layering gates
45. deptry reports unused, missing and transitive dependencies from pyproject (PEP 621, Poetry, PDM, uv, setuptools); it skips DEP002 on dev dependencies; docs advise pinning it in CI. [deptry](https://github.com/osprey-oss/deptry)
46. import-linter `layers` contracts forbid lower layers importing higher ones, including indirect imports; `containers` scopes them; `|` marks independent siblings. [docs](https://import-linter.readthedocs.io/en/stable/contract_types/layers/)
47. layer-linter is the deprecated predecessor. [PyPI](https://pypi.python.org/pypi/layer_linter) `[old]`
48. No source found showing a named tool asserting "zero runtime dependencies" in CI; deptry on an empty list was explicitly not documented. [deptry](https://github.com/osprey-oss/deptry)

## Negative

- Smithy Python's released generator behaviour for open enums was not confirmed; only the design doc was read, and it describes proposals and rejected alternatives.
- The Speakeasy open-enums blog fetch has TypeScript only; Python detail came from a separate search snippet.
- No stdlib-only generator for a JSON-contract CLI wrapper was found; every prior-art generator found either carries a runtime package or is a data-driven library.
- quicktype's Python output could not be characterized; the search returned unrelated libs.
- No benchmark of import time for many `slots=True, kw_only=True` dataclasses was found.
- No source shows `ruff format` idempotence or stability on generated code.
- pidiff and aexpy maintenance could not be confirmed; PyPI pages showed no dates.
- psycopg3 `async_to_sync.py` fetch returned 404; the use of unasync there is unconfirmed.
- Stainless request-side TypedDict use was not confirmed.
- The kubernetes Google blog could not be fetched (redirect to a bot check); its claims rest on the search snippet.
- unasync has had no release since 2024-05, so the library itself may not be a safe dependency.
- Windows tree kill: the only pure-Python reference found is a 2015 gist with Python 2 shims; a stdlib `ctypes` example for current Python was not located.

## Leads

- `cattrs` and `mashumaro` internals: both generate per-class decode code at import, a design analogue for hand-emitted decoders.
- Griffe `__all__` and dataclass-field handling: read griffe source or issues to confirm what counts as a break for kw-only dataclass additions.
- psycopg `async_to_sync.py` upstream repo (psycopg/psycopg): confirm its AST approach and check mode.
- Smithy Python released generator (`smithy-python` codegen source): confirm enum and union runtime behaviour.
- Fern Python SDK generator changelog: appeared in results and covers unknown-value handling and a possible dependency policy.
- Python 3.14 deferred annotation evaluation (PEP 649/749): affects a type-hint-walking decoder and import-time cost.
- `ctypes` job-object recipes in CPython test suite or `asyncio` issues: a current stdlib-only Windows kill-on-close example.
- `pyrefly` or `ty` public-API diff features: no result found, worth a direct check of their issue trackers.
- Pyright `strict` per-directory overrides (`executionEnvironments`): relevant to type-checking generated and hand-written trees at different strictness.
- Hatchling or uv_build wheel handling of `py.typed` with multiple subpackages in a `src/` layout: not covered by search.

## Sources

| URL | Type | Date | Covers |
|---|---|---|---|
| https://jonathan343.github.io/smithy-python/designs/shapes | design doc | undated | Smithy dataclasses, enum and union unknown handling |
| https://github.com/smithy-lang/smithy-python | repo | undated | Smithy Python home |
| https://pypi.org/project/datamodel-code-generator | package page | current | output model types |
| https://jcristharif.com/msgspec/benchmarks.html | vendor benchmark | undated | msgspec vs dataclasses and pydantic |
| https://www.danilchenko.dev/posts/msgspec-vs-pydantic/ | blog | undated | fairness critique of benchmarks |
| https://docs.python.org/3.12/library/dataclasses.html | official docs | current | slots, kw_only semantics |
| https://learn.microsoft.com/openapi/kiota/dependencies | official docs | undated | Kiota runtime dependencies |
| https://protobuf.dev/reference/python/python-generated/ | official docs | undated | protobuf gencode and runtime |
| https://fuchsia.googlesource.com/third_party/protobuf/+/07cf37ec6f4d1bfedb47c2eade77d23c71d5e38f/python/google/protobuf/runtime_version.py | source | undated | gencode/runtime version check |
| https://pypi.org/project/boto3-stubs | package page | current | generated TypedDict stubs from botocore schemas |
| https://www.stainless.com/docs/sdks/python/ | vendor docs | undated | Literal enums |
| https://sources.debian.org/data/main/p/python-openai/2.10.0-1/src/openai/_models.py | source mirror | 2.10.0 | pydantic extra fields |
| https://speakeasy.com/blog/open-enums | vendor blog | 2024-05-15 `[old]` | open enum announcement |
| https://www.speakeasy.com/docs/sdks/manage/forward-compatibility | vendor docs | undated | `Status | str` open enums |
| https://disneystreaming.github.io/smithy4s/docs/codegen/customisation/open-enums | docs | undated | smithy4s `$Unknown` |
| https://github.com/openapi-generators/openapi-python-client/issues/961 | issue | 2024-era `[old]` | additional_properties, from_dict default mismatch |
| https://mkdocstrings.github.io/griffe/guide/users/checking/ | official docs | griffe 2.4.1 era | breakage kinds, limits |
| https://pypi.org/project/griffe/ | package page | 2026-10-22 | version, maintainer, status |
| https://mkdocstrings.github.io/griffe/guide/users/recommendations/public-apis | official docs | undated | public API conventions |
| https://mypy.readthedocs.io/en/latest/stubtest.html | official docs | current | stubtest scope |
| https://rohanpm.github.io/pidiff/user-guide.html | docs | undated | pidiff scope |
| https://socket.dev/pypi/package/aexpy | registry page | undated | aexpy activity |
| https://arxiv.org/html/2603.27524v1 | paper | 2026-03 | Python API breaking-change research (not read) |
| https://pyrefly.org/blog/v1.0/ | vendor blog | 2026-05 | pyrefly stable |
| https://byteiota.com/?p=14656 | news | 2026 | ty beta status |
| https://sources.debian.org/data/main/p/python-elasticsearch/9.1.0-2/utils/run-unasync.py | source mirror | 9.1.0 | unasync rules and diff check |
| https://pypi.org/project/unasync/0.5.0/ | package page | 2024 `[old]` | unasync |
| https://simple-repository.app.cern.ch/project/unasync | mirror | 2024-05 `[old]` | latest release |
| https://pypi.org/project/unasyncd/ | package page | current | unasyncd |
| https://sources.debian.org/src/psycopg3/3.3.2-1/tools/async_to_sync.py | source mirror | 3.3.2 | psycopg codegen (fetch 404) |
| https://docs.python.org/3.13/library/asyncio-subprocess.html | official docs | current | asyncio subprocess timeouts, cancel |
| https://alexandra-zaharia.github.io/posts/kill-subprocess-and-its-children-on-timeout-python | blog | undated | start_new_session, killpg |
| https://www.python.org/pipermail/new-bugs-announce/2016-March/025342.html | bug tracker | 2016 `[old]` | shell=True timeout leaves child |
| https://go.mail-archive.com/python-bugs-list@python.org/msg479476.html | bug tracker | 2022 `[old]` | CREATE_NEW_PROCESS_GROUP, nested jobs |
| https://learn.microsoft.com/zh-cn/archive/blogs/reiley/process-and-job-objects | archived blog | old `[old]` | no process tree on Windows |
| https://docs.rs/crate/processkit/0.10.0/source/src/sys/windows.rs | source | undated | kill-on-close job design (Rust) |
| https://github.com/Azure/azure-sdk-for-python/blob/main/CONTRIBUTING.md | repo doc | undated | generated-file policy |
| https://sources.debian.org/src/python-azure/20251118%2Bgit-1/doc/dev/static_type_checking.md | source mirror | 2025-11 | regenerate before filing typing errors |
| https://sources.debian.org/src/python-azure/20251202%2Bgit-1/pylintrc | source mirror | 2025-12 | `_generated` lint skip |
| https://sources.debian.org/src/python-azure/20251118%2Bgit-1/sdk/projects/azure-projects/pyproject.toml | source mirror | 2025-11 | per-package pyright toggle |
| https://cdn.jsdelivr.net/npm/@typespec/http-client-python@0.35.0/emitter/src/lib.ts | source | undated | generation-subdir |
| https://opensource.googleblog.com/2026/11/kubernetes-python-client-modern-overhaul-ai-ml.html | vendor blog | 2026-11 | k8s client generator (snippet only) |
| https://github.com/kubernetes-client/python/pull/1973 | PR | undated | pyright re-export aliasing |
| https://docs.astral.sh/ruff/configuration | official docs | current | exclude scoping |
| https://pigweed.googlesource.com/third_party/github/zephyrproject-rtos/zephyr/+/0f0bb7e6e9c2bc4d42902967445c29e7d6bc10ed/scripts/ruff/gen_format_exclude.py | source | undated | format exclude generation |
| https://discuss.python.org/t/dataclass-transform-how-to-treat-kw-only-parameter-defaults-of-field-specifiers/59215 | forum | 2024 `[old]` | pyright kw_only default |
| https://peps.python.org/pep-681/ | PEP | 2022 `[old]` | dataclass_transform |
| https://docs.python.org/3.15/library/json.html | official docs | current | parse_int |
| https://discuss.python.org/t/should-python-json-decoders-silently-convert-oversized-integers-to-float/109278 | forum | undated | oversized int behaviour |
| https://docs.chain.link/ccip/tools/sdk/guides/json-integer-precision | vendor docs | undated | 2^53 is a JavaScript limit |
| https://github.com/osprey-oss/deptry | repo | 0.25.1, 2026-03 | dependency checks |
| https://import-linter.readthedocs.io/en/stable/contract_types/layers/ | official docs | current | layers contract |
| https://pypi.python.org/pypi/layer_linter | package page | old `[old]` | deprecated predecessor |
| https://pypi.python.org/pypi/mashumaro | package page | current | dict/JSON dataclass mixins |
| https://simple-repository.app.cern.ch/project/dataclass-wizard | mirror | 1.0.0 | dataclass-wizard |
