# How releases work and how to set them up

This page explains the release flow, why it uses release-please, and the one-time repository settings that cannot live in the repository. There is no package index publishing yet: a release is a tag, a GitHub release and the version in the plugin manifest.

## When do releases happen?

There is a weekly release train. Every Tuesday at 07:00 UTC the `promote` workflow opens the pull request that moves `next` into `main`, when `next` has commits that `main` lacks and no pull request for that pair is open. The title is `chore: release next`, and the body is the promotion template with a generated list of the commits and their Conventional Commit types counted. If a draft pull request from `next` into `main` exists, the workflow opens nothing and says so in the job summary.

It only opens the pull request. It never merges, enables auto-merge, approves or pushes. The criteria stay unchecked, because they need a human: the rehearsal on a real install and a real session cannot run in CI. The rationale is in [design choices](../explanation/design-choices.md#a-weekly-train-that-only-opens-the-promotion).

- **Skip a week.** Close the pull request, or convert it to a draft. The next Tuesday opens a new one if nothing is open.
- **Hotfix.** Merge the `fix:` pull request into `next`, then run `gh workflow run promote.yml --ref main` (or Run workflow in the Actions tab) and continue as below.
- **No checks on the pull request.** It is opened with the default token, so it starts no workflows and the required `gate` check stays pending. Close and reopen it as yourself, the same step as for the release pull request below. A personal token or app would avoid this, and the project deliberately has none.

## What is the flow?

The reasoning is in [design choices](../explanation/design-choices.md#two-long-lived-branches-and-releases-by-hand). Nobody pushes to `main` or `next`.

1. Every change is a pull request into `next`, squash-merged. The PR title is a [Conventional Commit](https://www.conventionalcommits.org/) and becomes the commit. The `pr-title` workflow checks it.
2. Testing and rehearsal happen on `next`. `main` holds the last release.
3. When the release criteria are met, one pull request moves `next` into `main`, see [promote next to main](#promote-next-to-main).
4. On every push to `main`, `release.yml` runs release-please with the default token. It opens or updates one release pull request that bumps the version and the changelog.
5. The `uv-lock` job of the same workflow runs `uv lock` on the release branch and pushes a commit `chore: update uv.lock for <version>` when `uv.lock` changed.
6. You close and reopen the release pull request, merge it, and the merge creates the tag and a GitHub release.

release-please keeps `pyproject.toml` and `plugin/.claude-plugin/plugin.json` in step (the plugin manifest through `extra-files`). It cannot edit `uv.lock`: its TOML updater matches nothing there. So the `uv-lock` job in `release.yml` runs `uv lock` on the release branch, with the pinned `setup-uv`, and pushes the one-line version change as its own commit. It runs only when release-please reports that it created or updated a pull request, and has `contents: write` for that job only. Before 1.0, `feat` bumps the minor version and `fix` the patch (`bump-minor-pre-major`). A `!` or a `BREAKING CHANGE` footer marks a breaking change.

## Promote next to main

1. Rehearse on `next`: `uv run poe check` passes, the `gate` check is green, and the plugin works when run from the checkout for one session, see [try the next version](try-next.md). Also run `navyk explain` by hand on at least one real long session and read its verdict, see [explain a session](explain-a-session.md). No CI job can do this, because it needs a real transcript.
2. Use the pull request that the `promote` workflow opened on Tuesday, or run it by hand, and close and reopen it so the checks start. To open it yourself, append `?template=promote.md` to the compare URL, which loads the promotion template. The title is free, for example `chore: release next`. The `pr-title` check skips this pull request because the title never becomes a commit.
3. Merge it with Rebase and merge, never Squash. `main` then holds one commit per feature, and release-please builds the changelog and counts the commit types from them.

## Cut the release

release-please opens the release pull request with the default token, and pull requests created that way start no workflows. The required `gate` check would stay pending, so:

The `uv.lock` commit is automatic, and it is pushed with the default token too, so it starts no workflows either. Closing and reopening is still needed.

1. Wait for the `uv-lock` job to finish, so the pull request contains the `uv.lock` commit. Then close the release pull request and reopen it as yourself. The checks start.
2. When `gate` is green, merge it (rebase merge, the only method `main` allows). release-please creates the tag and the GitHub release.

## What version is the first release?

The first release is 0.1.0. `.release-please-manifest.json` holds `0.0.0`, which release-please reads as "nothing released yet", and `initial-version` in `release-please-config.json` is `0.1.0`, so the first release pull request proposes 0.1.0 whatever the commit types are. Do not set the manifest to `0.1.0` before that release: release-please would then treat 0.1.0 as released and propose 0.1.1 or 0.2.0. It writes the real version into the manifest in the release pull request.

## After the release

The rebase merge gives the promoted commits new SHAs, and the release commit exists only on `main`. Bring `next` back to `main` so the next promotion contains only new work:

1. In Settings, then Rules, set the ruleset `next` to disabled.
2. Run `git push --force-with-lease origin main:next`.
3. Set the ruleset back to active (`uv run python -m scripts.apply_rulesets --repo lukassto/navyk --apply`).
4. Pull requests into `next` that were open need a rebase onto the new `next`.

## Why release-please and not semantic-release?

- **A review step.** release-please puts the version and changelog into a pull request first. A human sees what will be released and can edit the changelog.
- **Manifest mode.** The manifest records the last released version in a file, so the state is visible in git.
- **Less to maintain around it.** The release pull request approach fits the squash-merge and Conventional Commit rules the project uses anyway.

## One-time setup

Follow the [maintainer checklist](repository-settings.md). Enable "Allow GitHub Actions to create and approve pull requests" in Settings, then Actions, then General, so release-please can open the release pull request.

## What if a release fails?

- The release pull request shows no checks: that is expected, because it was opened with the default token. Close and reopen it.
- The release pull request fails `uv lock --check` or `uv sync --locked`: the `uv-lock` job did not run or failed. Check its log, or run `uv lock` on the release branch and push the change.
- release-please cannot open the pull request: enable the Actions setting above.
- A bad release cannot be replaced. Do not delete the tag or the GitHub release, the tag ruleset blocks it. Fix forward: merge a `fix` into `next`, promote and release the next patch version.
