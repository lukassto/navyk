# 0004: ruff with all rules, and mypy in strict mode

Status: Accepted

## Context

The code is security-relevant and will be changed by agents as well as people, so style and type errors should fail early. One linter and one type checker keep the setup small.

## Decision

- ruff does linting and formatting. All rules are selected, and each ignore in `pyproject.toml` carries a reason. Relative imports are banned.
- mypy runs with `strict = true` over `plugin/`, `scripts/` and `tests/`. It is chosen over pyright because it is a plain Python package installed by uv, with no Node runtime, and its strict mode is enough for a standard-library codebase.
- vulture finds dead code, as knip does in a Node project, and counts tests as use.
- `scripts/check_standards.py` adds what ruff cannot: file size of 300 lines (450 for tests), function size of 80 lines, no `todo` or `hack` comments and no hardcoded URLs, hosts, ports or colours.

## Consequences

- A new ruff release can add findings, which a Renovate pull request then shows.
- A `noqa` or `type: ignore` needs a reason in the same comment.
