<!-- doc_type: how-to -->
<!-- doc_tier: everyday -->

# Regenerate the generated layer

This page shows how to check the generated layer against its generator, rebuild
it, and move the generator to a new pin. The layer is `src/ocx_sdk/_generated/`.
The `ocx-sdkgen` generator writes it, and nobody edits it by hand.

The check runs the published generator image through `ocx package exec`, so it
needs the `ocx` binary and network access to the registry. Set `SDKGEN_SOURCE`
to a checkout of [ocx](https://github.com/ocx-sh/ocx) to build from a local
tree instead. That path needs `cargo`.

## Check the layer

<!-- doc-norun: needs the generator image from the registry -->

```bash-norun
ocx exec -- task sdkgen:check
```

<!-- /doc-norun -->

The task regenerates into an empty directory. It prints one line for each
missing, extra or differing file, and exits 1 on any. The generator comes from
the `sdkgen` record under `[tool.ocx-sdk]` in `pyproject.toml`. The record is
an image tag plus digest. The task also requires that the platform digests in
that image equal the `sdkgen` entry in `ocx.lock`, and it fails when they differ.

The generator is a package from the OCI registry, so the task runs the same way
in CI. A git-commit record prints one `SKIPPED` line under
`CI=true` and exits 0.

## Check the digest without a generator

```bash
ocx exec -- task sdkgen:digest-check
```

The task hashes the generated tree and compares it with `generated-sha256` in
`pyproject.toml`. It needs no generator, so it catches a hand edit anywhere.

## Rebuild the layer

<!-- doc-norun: needs the generator source or a built generator -->

```bash-norun
ocx exec -- task sdkgen:generate
```

<!-- /doc-norun -->

The task replaces the generated tree and rewrites `generated-sha256`. Commit
both together.

## Move the generator pin

Three files hold the pin, so move it in this order. The check at the end of
`repin` fails until all three agree.

1. Set the `sdkgen` tool in `ocx.toml` to the new `<ref>:<tag>`.
2. Update the lock entry:

   ```bash-norun
   ocx lock
   ```

3. Rewrite the `sdkgen` record and the generator line of both `PROVENANCE`
   files, then run the check:

   <!-- doc-norun: needs the generator image from the registry -->

   ```bash-norun
   ocx exec -- task sdkgen:repin IMAGE=<ref>:<tag>@sha256:<64 hex digits>
   ```

   <!-- /doc-norun -->

The digest is the one of the image index. `SHA=<40 hex digits>` still pins a
git commit, which needs `cargo` and no `ocx.toml` change.

After a repin, run the two remaining generator gates:

```bash
ocx exec -- task sdkgen:corpus-check
ocx exec -- task sdkgen:additive-proof
```

`corpus-check` compares `tests/conformance/` and `tests/fixtures/contract/` with
their `PROVENANCE` files. `additive-proof` shows an optional flag regenerates
with no API break and a required positional is a break.

## Next reading

- [Setup](setup.md) installs the toolchain.
- [Releasing](releasing.md) covers the tag flow.
- [Contributing](index.md) lists the other contributor pages.
