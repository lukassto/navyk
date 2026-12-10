# Supply chain

How navyk reaches you, what you can check and what that does not protect against. The release process is described in [how releases work](../how-to/release.md).

## What is installed?

Claude Code installs the folder `plugin/` of the repository and nothing else, as defined by the marketplace file `.claude-plugin/marketplace.json`. See [install navyk](../how-to/install.md).

## What does a plugin install actually run?

An install copies files. The plugin declares no install script and no build step, and it has no dependencies to fetch.

Code runs later, on five Claude Code events, as `python3 -B -I` on a script under `plugin/bin/`:

| Event | Script |
| --- | --- |
| SessionStart | `session_start.py` |
| SessionEnd | `session_end.py` |
| Stop | `checkpoint.py` |
| PreCompact | `checkpoint.py` |
| UserPromptSubmit | `prompt_submit.py` |

`review.py` starts a background review or curator pass, and `navyk_cli.py` is the command line that the skills call. The scripts hold no logic and call into `navyk.entry`. The hooks are listed in the [hooks reference](../reference/hooks.md). The `-I` flag runs Python in isolated mode: no user site packages and no environment paths. The code opens no network connections of its own. The only outside process it starts is the `claude` command for the review, and `git` to find a project's root.

## How is the code kept small?

- **No runtime dependencies.** The package imports the standard library and itself. `tests/navyk/test_stdlib_only.py` fails otherwise, and CI imports the package with `python3 -I`. A dependency needs a documented reason ([why](design-choices.md#standard-library-only-at-runtime)).
- **Development tools are pinned.** ruff, mypy, pytest, vulture, import-linter and poethepoet are in the `dev` group of `pyproject.toml`, and `uv.lock` pins their versions. CI runs `uv sync --locked` and `uv lock --check`. None of them ships in the plugin.
- **Actions are pinned by SHA.** Each GitHub Actions step in `.github/workflows/` names a commit, with the version in a comment. Renovate proposes updates, and only after a version is seven days old.
- **Checks on every change.** CodeQL, zizmor, gitleaks, the dependency review, OSV scanner and the OpenSSF scorecard run in CI.
- **Release by hand.** A maintainer promotes `next` to `main` and merges the release pull request that release-please opens. There is no automated publish. The default token cannot start checks on pull requests it opens and the project holds no long-lived token, so a release stays a deliberate act, see [design choices](design-choices.md#two-long-lived-branches-and-releases-by-hand).

## How do I check what I installed?

The version is in `plugin/.claude-plugin/plugin.json`, and `navyk doctor` prints it. To compare the installed files with a release, check out the tag in a clone and compare it with the plugin folder that Claude Code installed. navyk publishes no signature, no provenance statement and no SBOM. The lockfile lists the development tools, and the plugin has nothing else to list.

## How do updates arrive?

Only through the marketplace, when you ask. See [upgrading](upgrading.md).

## What does this not protect against?

- The checks show how the repository is built, not that the code is good. Read it: it is small.
- A look-alike plugin under a similar name. The official places are listed in the [security policy](../../SECURITY.md).
- A compromise of GitHub, of the marketplace mechanism of Claude Code or of the machine itself. See [what we do not stop](what-we-do-not-stop.md).
