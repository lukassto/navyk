# 0002: TOML for configuration and messages

Status: Accepted

Related: Follows [0001](0001-python-standard-library-runtime.md).

## Context

The project keeps configuration and user-visible text out of the code. The usual format would be YAML, but the Python standard library has no YAML parser, and a runtime dependency is not allowed.

## Decision

- Configuration lives in `plugin/navyk/config/defaults.toml` and the message catalog in `plugin/navyk/messages/en.toml`. Both are read with `tomllib`.
- Limits, algorithm constants and regexes that are not an operator choice stay in code.
- Code does not hold URLs, hosts, ports or colours as literals. `scripts/check_standards.py` fails on them in `plugin/` and `scripts/`.

## Consequences

- One format for configuration, messages and `pyproject.toml`.
- `tomllib` is read-only, so the plugin never writes TOML. Files it writes use JSON or plain text.
