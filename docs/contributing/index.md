<!-- doc_type: landing -->
<!-- doc_tier: everyday -->

# Contributing

Set up the toolchain, then run the gate before every commit:

```bash
ocx exec -- task verify
```

- [Setup](setup.md) installs OCX and the toolchain this repo pins.
- [Writing docs](docs.md) previews the site and binds examples to tests.
- [Regenerate the generated layer](generated-layer.md) rebuilds `src/ocx_sdk/_generated/`.
- [Releasing](releasing.md) cuts a tag and registers the PyPI publisher.

Read the project rules before you change non-trivial code:

- [`quality-core.md`](https://github.com/ocx-sh/ocx-sdk-python/blob/main/.claude/rules/quality-core.md)
  covers SOLID, DRY, KISS and YAGNI.
- [`python-quality.md`](https://github.com/ocx-sh/ocx-sdk-python/blob/main/.claude/rules/python-quality.md)
  covers Python 3.12, tests and the other quality rules.
- [`workflow-git.md`](https://github.com/ocx-sh/ocx-sdk-python/blob/main/.claude/rules/workflow-git.md)
  covers branches and conventional commits.
