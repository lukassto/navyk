# Contributing

Thanks for helping. navyk changes the skills an agent relies on, so small, well-tested changes are preferred.

## Setup

This is the setup for working on navyk itself. To only use it, see [install navyk](docs/how-to/install.md).

```sh
uv sync                  # Python 3.13 and the development tools, from uv.lock (the plugin itself runs on 3.12 or newer)
uv run poe check
uvx pre-commit install --hook-type pre-commit --hook-type commit-msg   # or: prek install
```

## Branches and pull requests

1. Fork the repository, or create a branch if you have write access. Name the branch after the change.
2. Open the pull request against `next`, not `main`. Nobody pushes to `main` or `next` directly.
3. Give the pull request a [Conventional Commit](https://www.conventionalcommits.org/) title: `feat`, `fix`, `docs`, `test`, `refactor`, `perf`, `build`, `ci`, `chore`, for example `feat(writer): refuse a URL without evidence`. Mark breaking changes with `!`.
4. The pull request is squash-merged, so the title becomes the commit message. The `pr-title` check verifies it, and the pre-commit hook checks local commits. The `attribution` check fails a pull request whose body or commit messages carry a `Co-Authored-By` or `Signed-off-by` line or any attribution footer (a generated-by line, a link to a tool, an emoji).
5. The maintainer moves `next` into `main` and cuts releases. See [how releases work](docs/how-to/release.md).

CI runs on every pull request into `next` and `main`: the full check on Ubuntu and macOS, the docs checks, CodeQL, gitleaks, zizmor and the dependency review. The `gate` check collects the required ones.

## Licence

navyk is open source under the MIT License, and contributions come under the same licence. There is no CLA and no sign-off line. Contributions on behalf of an employer need the employer's permission: ask first.

## Checks

Run one step while you work and `uv run poe check` before you push:

```sh
uv run poe test        # unit tests and property tests (Hypothesis), with coverage
uv run poe lint        # ruff
uv run poe types       # mypy --strict
uv run poe dead        # vulture
uv run poe dashes      # no em dashes or spaced en dashes
uv run poe links       # relative links and anchors resolve
uv run poe standards   # file and function size, comments, hardcoded values
uv run poe check       # everything CI runs for one platform
```

CI adds spelling (typos), the prose rules (Vale) and the weekly check of external links.

## Rules

- New behaviour comes with tests. Pure logic stays in the domain layer and gets unit tests without file system or clock.
- Keep the docs in step with the code. A behaviour change updates the docs in the same pull request.
- Respect the layers and the ports, see [AGENTS.md](AGENTS.md#layout). The plugin imports only the standard library.
- No new runtime dependencies. Open an issue first if you think one is needed, it needs a documented reason in the pull request and in [design choices](docs/explanation/design-choices.md).
- Comments are code: keep them true and explain why, not what. The size limits, comment rules and the no-hardcoded-values rule are in [Code standards](AGENTS.md#code-standards).
- Docs use sentence-case headings, no em dashes and no spaced en dashes.
- New Python files start with `# SPDX-License-Identifier: MIT`. Do not copy code from projects under copyleft, source-available or unknown licences.

## Security issues

Do not open a public issue for vulnerabilities. See [SECURITY.md](SECURITY.md).
