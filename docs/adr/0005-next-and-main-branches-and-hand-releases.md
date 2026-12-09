# 0005: Two long-lived branches and releases by hand

Status: Accepted

## Context

Every change needs review and CI, partial work must be testable together before a release, and release-please needs one commit per feature on the released branch to build the changelog and count commit types. The release pull request opened with the default token starts no workflows, and the project has no long-lived token.

## Decision

- Nobody pushes to `main` or `next`. Every change is a pull request.
- Partial pull requests target `next` and are squash-merged. The PR title is a Conventional Commit and becomes the commit.
- Testing and rehearsal happen on `next`. `main` holds the last release.
- When the release criteria are met, one pull request moves `next` into `main` with a rebase merge. `main` gets one commit per feature, which release-please reads.
- release-please runs on every push to `main` with the default `GITHUB_TOKEN` and opens the release pull request. A second job pushes the matching `uv.lock` commit. The maintainer closes and reopens the pull request to start the checks, and merges it.
- Rulesets in `.github/rulesets/` hold the branch and tag rules. `scripts/apply_rulesets.py` applies them.
- The promotion pull request is exempt from the PR title check, because a rebase merge keeps the feature commits and drops the title.

## Consequences

- Fast, small pull requests, and a release that is a deliberate act.
- A rebase merge gives the promoted commits new SHAs, so `next` and `main` diverge in history after each release. After a release, `next` is reset to `main`, see [how releases work](../how-to/release.md#after-the-release).
- There is no publish step yet. A release is a tag, a GitHub release and the version in `plugin.json`.
