# 0041: A weekly train that only opens the promotion pull request

Status: Accepted

## Context

[ADR 0005](0005-next-and-main-branches-and-hand-releases.md) makes a release a deliberate act, but nothing reminds the maintainer to promote `next`, so work can sit there for weeks. A bot that merges would remove the review step. The default token cannot start checks on pull requests it opens, and the project has no long-lived token.

## Options

- **a. Nothing.** Rejected: promotion depends on memory.
- **b. A workflow that promotes and merges.** Rejected: the criteria need a human, and auto-merge would skip them.
- **c. A workflow that only opens the pull request.**

## Decision

Option c. `.github/workflows/promote.yml` runs every Tuesday at 07:00 UTC and on `workflow_dispatch`. It opens one pull request from `next` into `main`, titled `chore: release next`, with the promotion template, a generated commit list and the commit types counted. It does so only when `next` is ahead of `main` and no pull request for the pair is open. A draft pull request counts as open: the workflow opens nothing and says so in the job summary.

- The workflow level has `permissions: {}`. The one job has `contents: read` and `pull-requests: write`, and uses `gh` with the default token.
- It never merges, enables auto-merge, approves or pushes to a branch.
- Checks, the rebase merge and the release pull request stay manual.
- A hotfix is a merge into `next` followed by a manual run of the workflow.

## Consequences

- A promotion is proposed every week without anyone remembering it, and skipping a week is closing one pull request.
- The pull request starts no checks, so the maintainer closes and reopens it, as for the release pull request. A token or app would remove that step and add a secret to guard, which is not worth it for one click.
- The setting that lets Actions create pull requests must stay on, see [repository settings](../how-to/repository-settings.md).
