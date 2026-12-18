<!-- doc_type: how-to -->
<!-- doc_tier: everyday -->

# Writing docs

This page shows how to preview the docs site and add a page. It also covers
binding a code example to a tested file and running the docs checks. The site is
[Astro Starlight](https://starlight.astro.build/) with the shared
`@ocx-sh/theme`, built from `site/`. The pages come from `docs/`.

You need the toolchain from [Setup](setup.md). Capturing example output also
needs a running docker daemon.

## Preview the site

```bash
ocx exec -- task docs:serve
```

Browse to <http://localhost:4321/integrations/python/>. Edits to `docs/` need a
restart of the task, because the pages are generated when it starts.

## Add a page

1. Create the Markdown file under `docs/`.
2. Put the `doc_type` and `doc_tier` comments inside its first 12 lines. Never
   use YAML front matter for them.
3. Write one `#` heading. It becomes the page title.
4. Add its slug to `SIDEBAR` in `site/sidebar.mjs`.
5. Run `task docs:build` to confirm the build and the link check pass.

Use `:::note[Title]` blocks for callouts and relative `.md` links between
pages. The generator rewrites those links to the site URLs.

## Bind an example to a tested file

A runnable example on a page is a real file under `tests/docs/examples/`. The
page shows a region of that file, and a test fails when the two differ. This
keeps every shown example runnable.

An example file is named `<slug>.py`. Its first 10 lines hold the slug and
optional flags. Only comments and blank lines sit above `# doc-begin`. The page
shows the lines between `# doc-begin` and `# doc-end`. Assertions go after
`# doc-end`, and stdout carries only what the page shows.

<!-- doc-norun: shows the markup itself, not a bound example -->

```python-norun
# tests/docs/examples/install-hello.py
# registry: true
# runner: pytest
# doc: install-hello

# doc-begin
from ocx_sdk import Ocx

ocx = Ocx.discover()
print(ocx.about().version)
# doc-end
assert ocx is not None
```

<!-- /doc-norun -->

Two header flags are optional. `# registry: true` starts the example against a
local registry. `# runner: pytest` runs the file through pytest and not through
`python`.

On the page, a runnable fence is tagged `python-run`. Its first line is the
comment `# doc: install-hello`, and the rest is the region copied unchanged. The
captured output follows the fence. It is a marker line, then a plain `text`
fence, which the site build titles `Output`. The marker line reads:

```html
<!-- output: install-hello -->
```

A snippet that cannot run, such as one that needs network access, uses a
`<lang>-norun` fence. Only `bash-norun` and `python-norun` pass the markdown
lint. Wrap the fence in a pair of comments that state why:

```html
<!-- doc-norun: needs a registry that CI does not provide -->
<!-- /doc-norun -->
```

A reference page cites its bound test with a `<!-- doc: ref-<page> -->` comment.
A test in `tests/docs/reference/` declares the same key.

## Capture the output

The captured text fences are written by a script, never by hand.

```bash
ocx exec -- task docs:capture
```

The task runs every example, then rewrites each fence that follows an output
marker. Add `PAGES="docs/a.md docs/b.md"` to rewrite only those pages. The
examples run against the pinned `ocx` binary and a local `registry:2` container.

The script normalizes the text so a rerun gives the same fence. It replaces the
temp directory with `<tmp>`, every digest with `sha256:<digest>`, and every
duration with `<duration>`. It cuts a canary suffix from a version, and it maps
any local registry address to `localhost:5000`.

CI runs the check form, which fails when a fence differs from a fresh run:

```bash
ocx exec -- task docs:capture-check
```

The unit test `tests/docs/test_binding.py` runs without a binary. It fails when:

- a fence names a slug with no example file,
- an example file is cited by no page,
- a marker has no `text` fence after it.

Each failure names the page and the line.

## Check the pages

```bash
ocx exec -- task docs:check
```

The task runs these checks in order, then markdownlint:

- `doc_declaration.py` reads the `doc_type` and `doc_tier` comments.
- `prose.py` caps sentence length and bans dashes and semicolons in prose.
- `page_type.py` and `landing_check.py` check the contract of each page type.
- `doc_examples.py` checks fence keys against the example files, both ways.
- `links_raw.py` requires explicit anchors on cross-file link targets.

Add `PAGES="docs/a.md docs/b.md"` to check only the pages you changed.

## Build like CI

```bash
ocx exec -- task docs:build
```

The task installs from the lockfile, builds the site, and runs `ocx-site check`
on `site/dist`. A broken internal link, a wrong layout or a Pagefind version
mismatch fails it. CI runs the same task.

The API reference comes from the docstrings through `starlight-pydocs`. To
change it, edit the docstring in `src/` and rebuild.

## Next reading

- [Setup](setup.md) installs the toolchain these tasks need.
- [Regenerate the generated layer](generated-layer.md) covers the other gate
  that blocks a merge.
- [Contributing](index.md) lists the other contributor pages.
