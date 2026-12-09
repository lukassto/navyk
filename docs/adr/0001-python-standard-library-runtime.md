# 0001: Python with the standard library only at runtime

Status: Accepted. The Python version named here is superseded by [ADR 0016](0016-python-floor-and-guard.md): the runtime floor is 3.12.

## Context

The plugin runs inside Claude Code hooks and from entry scripts, on machines that have a system Python and nothing else. A hook that needs a virtual environment or a package install is slow, breaks when the environment drifts, and is a supply chain risk for a tool whose purpose is to change what an agent trusts.

## Decision

navyk is written in Python, with the version floor set in [ADR 0016](0016-python-floor-and-guard.md), and imports only the standard library and itself at runtime. The entry scripts work from a plain `python3 -I` call: isolated mode, no site packages, no user paths. `tests/navyk/test_stdlib_only.py` fails when `plugin/navyk` imports anything else. Development tools (ruff, mypy, pytest, vulture) live in the `dev` dependency group and are never needed to run the plugin.

## Consequences

- Nothing to install for users beyond a Python at or above the floor, and no dependency to audit at runtime.
- No YAML, no HTTP client library and no schema library. See [0002](0002-toml-instead-of-yaml.md) for configuration.
- A runtime dependency needs a new ADR and a strong reason.
