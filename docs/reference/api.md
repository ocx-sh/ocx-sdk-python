<!-- doc_type: reference -->

# API reference

This page lists every public name of the `ocx_sdk` package, generated from
the docstrings when the site builds.

Tested ocx: 0.7.0

Minimum ocx: 0.7.0

## Conventions

- The public names are the ones exported from the top-level `ocx_sdk` package.
  The submodules `types`, `env`, `contract`, `bootstrap`, `session`, `retry`
  and `envmodel` are public too.
- Every other module path is package-private. It can change without notice,
  because breaking changes ship without shims before 1.0.
- Docstrings follow [Google style](https://google.github.io/styleguide/pyguide.html#383-functions-and-methods).
- A `Raises:` section lists every exception a method raises from the SDK's own
  hierarchy. `SpawnError` keeps the `OSError` or `ValueError` on `__cause__`.
  A `DecodeError` for output that is not JSON keeps the `ValueError`. Other
  client errors state the reason in their message and set no cause.
- Each command method of `Ocx` mirrors one ocx command. The
  [command map](command-map.md) gives the full correspondence.
  [Environment variables](environment.md) and [exit codes](exit-codes.md)
  explain the wire-level detail behind the typed surface.

<!-- api-index -->
