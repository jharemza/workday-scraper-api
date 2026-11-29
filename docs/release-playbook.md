# Release Playbook

This playbook describes the two-stage release flow and the recovery steps
operators should follow when `pyproject.toml`, Git tags, `CHANGELOG.md`, and
GitHub Releases are out of sync.

## Release trigger model

Release preparation is manually dispatched. Publication is tag-driven:

- an operator runs **Prepare Release Version**, supplying `MAJOR.MINOR.PATCH`;
- the resulting `release/version-MAJOR.MINOR.PATCH` pull request is reviewed
  and merged into `main`;
- a `vMAJOR.MINOR.PATCH` tag is deliberately pushed to that merged commit; or
- an operator runs **Release Changelog** manually with an existing tag for
  recovery.

`pyproject.toml` is the authoritative project-version field. The preparation
workflow validates exact `MAJOR.MINOR.PATCH` input, requires it to be greater
than the current project version, rejects existing tags or GitHub Releases, and
creates or updates one release-preparation PR. It never commits to `main`,
creates a tag, merges a PR, or creates a GitHub Release.

## Normal release flow

1. Confirm `main` contains the intended changes and CI is green.
2. In **Actions** → **Prepare Release Version**, run the workflow from `main`
   with the approved version, for example `0.7.0`.
3. Review and merge the generated `chore: prepare release v0.7.0` PR. Do not
   edit `main` directly to bypass this gate.
4. Confirm merged `main` contains `version = "0.7.0"` in `pyproject.toml` and
   all required CI checks passed.
5. Create an annotated tag at that merged commit and push it:

   ```bash
   git checkout main
   git pull --ff-only
   git tag -a v0.7.0 -m "Release v0.7.0"
   git push origin v0.7.0
   ```

6. GitHub Actions runs `Release Changelog` for the pushed tag. It validates that
   the tag is reachable from `main` and that its tagged `pyproject.toml` version
   matches the tag before it can generate notes or create a release.
7. If `CHANGELOG.md` already has a section for the tag, the workflow reuses that
   section. Otherwise, it runs `git-changelog`, preserves earlier entries, and
   commits the new section to `main`.
8. The workflow writes the tag-specific changelog section to `LATEST_CHANGELOG.md`.
9. If a GitHub Release for the tag already exists, the workflow reuses it.
   Otherwise, it creates `Release vMAJOR.MINOR.PATCH` with the generated notes.

## Expected artifacts

A completed release should have these artifacts aligned on the same version:

- a Git tag on GitHub named `vMAJOR.MINOR.PATCH`;
- matching `project.version` metadata at that tag;
- a `CHANGELOG.md` section headed by that tag;
- a GitHub Release attached to that tag; and
- when the changelog was newly generated, a `docs: update changelog for vMAJOR.MINOR.PATCH` commit on `main`.

## Recovery playbook

Use the manual `workflow_dispatch` path for recovery. Always identify the intended release tag first, then make the repository state match that tag before rerunning the workflow.

### Version-preparation workflow rejects the request

- Correct malformed or non-incrementing input; prereleases and build metadata
  are intentionally outside this repository's release policy.
- If the tag or GitHub Release already exists, do not reuse the preparation
  workflow. Use the release recovery procedure for that existing tag instead.
- If an existing `release/version-X.Y.Z` branch has a conflicting project
  version, investigate and resolve it manually rather than overwriting it.

### Tag exists, changelog section exists, GitHub Release is missing

1. Open **Actions** → **Release Changelog** → **Run workflow**.
2. Enter the existing tag, for example `v0.6.0`.
3. Run the workflow. It will reuse the existing changelog section and create the missing GitHub Release.

### Tag exists, GitHub Release exists, changelog section is missing

Do not rely on a manual rerun to regenerate an older missing changelog section after
`main` has advanced. The release workflow checks out `main` and runs `git-changelog`
from the current branch state when the requested section is absent, so it is only a
safe automatic recovery path when `main` still represents the intended release state.

1. Compare the release tag commit with current `main` and decide whether `main` still
   matches the release state that should be documented.
2. If `main` still matches that state, run the release workflow manually with the
   existing tag and verify the generated section before treating recovery as complete.
3. If `main` has advanced, manually reconstruct the missing `CHANGELOG.md` section
   from the tag's commits or create a corrective patch release instead of depending on
   the workflow to generate historical notes.
4. If the existing GitHub Release notes differ from the corrected changelog section,
   update the GitHub Release notes manually to match.

### Changelog section exists, tag is missing

1. Verify that the changelog section represents a real release that should exist.
2. Create the missing tag on the intended commit and push it:

   ```bash
   git tag v0.6.0 <commit-sha>
   git push origin v0.6.0
   ```

3. The tag push should trigger the release workflow. If it does not, run the workflow manually with the same tag.

### Tag points to the wrong commit

Do not move a published tag unless maintainers agree that rewriting release history is acceptable.

- If the release was not consumed externally, delete and recreate the tag on the intended commit, then rerun the workflow manually.
- If the release was consumed externally, create a new patch release tag instead and document the correction in `CHANGELOG.md`.

### Workflow fails before creating a GitHub Release

1. Inspect the failed step in the workflow logs.
2. Fix the repository state described by the error, such as a malformed tag or missing tag on `origin`.
3. Rerun the workflow manually with the same existing tag.

## Operator checks

Use these checks when validating a release:

```bash
git fetch --tags origin
git tag --list 'v*.*.*' --sort=-version:refname | head
grep -n '^version = "0.7.0"' pyproject.toml
grep -n '^## \[v0.7.0\]' CHANGELOG.md
```

Then confirm the matching GitHub Release exists in the repository Releases page.
