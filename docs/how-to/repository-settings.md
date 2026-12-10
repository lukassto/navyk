# Maintainer checklist for repository settings

This page lists the GitHub settings that the workflows and docs assume. The release-related ones are explained in [how releases work](release.md). The branch model is in [design choices](../explanation/design-choices.md#two-long-lived-branches-and-releases-by-hand).

| Area | Setting |
|---|---|
| Default branch | `main`. `next` is the integration branch for pull requests. |
| Merge | Allow squash merge and rebase merge, merge commits off. Default commit message for squash: pull request title. Delete branch on merge on, auto-merge allowed. The rulesets narrow the methods per branch. |
| Rulesets | `main`, `next` and `tags`, applied from `.github/rulesets/`, see below. |
| Security | Secret scanning with push protection, Dependabot alerts (Renovate opens the updates), private vulnerability reporting, code scanning through the `codeql` workflow, immutable releases when available. |
| Actions | Default token read-only, SHA pinning required, first-time contributor workflows need approval. "Allow GitHub Actions to create and approve pull requests" on, so release-please can open the release pull request and the `promote` workflow the promotion pull request. |
| General | Issues and Discussions on, wiki and projects off. |
| Description | A Claude Code plugin that lets the agent learn skills safely: reviewed proposals, a deterministic writer, evidence, snapshots and a ledger. |
| Topics | claude-code, claude-code-plugin, agent-skills, prompt-injection, python |

## Rulesets

| File | Applies to | Rules |
|---|---|---|
| `.github/rulesets/main.json` | `main` | Pull request required, rebase merge only, linear history, status checks `gate` and `attribution`, conversations resolved, no force push, no deletion. |
| `.github/rulesets/next.json` | `next` | Pull request required, squash merge only, status checks `gate` and `attribution`, conversations resolved, no force push, no deletion. |
| `.github/rulesets/tags.json` | tags `v*` and `*-v*` | No update, no deletion. |

The repository admin role can bypass the branch rulesets in `pull_request` mode only: it can merge a pull request despite a failing check, and it cannot push. Tag creation is not restricted, because release-please creates tags with the default token. The branch rulesets name the `gate` and `attribution` checks from GitHub Actions (integration id 15368).

Apply them with the script. It prints the calls and changes nothing without `--apply`. It updates a ruleset that already has the same name:

```sh
uv run python -m scripts.apply_rulesets --repo lukassto/navyk
uv run python -m scripts.apply_rulesets --repo lukassto/navyk --apply
```

It needs the `gh` CLI, signed in with admin rights on the repository. A test checks that the files have the required fields.
