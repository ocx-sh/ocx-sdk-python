<!-- doc_type: runbook -->

# Releasing

Releases are cut from `main` by tag. `.github/workflows/release.yml` builds,
verifies, and publishes on every push of a `vX.Y.Z` tag.

## One-time setup (owner, before the first tag)

PyPI's [Trusted Publishing](https://docs.pypi.org/trusted-publishers/) needs a
pending publisher registered before the first tag push. The workflow
authenticates through OIDC and stores no token:

1. Sign in at [pypi.org](https://pypi.org), then open your account and choose Publishing.
2. Add a new pending publisher with:
   - PyPI project name: `ocx-sdk`
   - Owner: `ocx-sh`
   - Repository name: `ocx-sdk-python`
   - Workflow name: `release.yml`
   - Environment name: `pypi`

Once the first tagged release publishes, PyPI converts the pending publisher
into a permanent one. No further action is needed.

## Release flow

```bash
ocx exec -- task release:prepare
```

The task needs `gh auth login` and a green `verify-deep` run on the default
branch. `task --force` skips that check.

The task is interactive by default. Pick `auto`, `patch`, `minor` or `major`.
Or force a level with `BUMP=<level>`, or pin a version with `VERSION=x.y.z`.
It computes the next version from conventional commits with git-cliff. It bumps
`pyproject.toml`, regenerates `CHANGELOG.md`, and runs `task verify`.

Then, by hand:

```bash
git add pyproject.toml uv.lock CHANGELOG.md
git commit -m "chore(release): vX.Y.Z"
git tag vX.Y.Z
git push --atomic origin main vX.Y.Z
```

The tag push triggers `release.yml`. It verifies, builds a wheel and an sdist
with `uv build`, attaches both to a GitHub Release, and publishes to PyPI.

## Dry-running the pipeline

`release.yml` also runs on a manual `workflow_dispatch`. That path builds and
verifies but never publishes, because the publish job runs only when
`github.ref_type == 'tag'`. Trigger it from the Actions tab to test the
pipeline without cutting a release.
