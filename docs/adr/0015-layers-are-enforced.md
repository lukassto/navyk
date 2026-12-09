# 0015: Layers and dead code are enforced by tools

Status: Accepted

## Context

[ADR 0008](0008-dependency-injection-and-results.md) names the ports and the rule that services never touch the operating system. A rule that only a reviewer checks erodes.

## Decision

- The package has five layers: `core` (pure rules and models), `ports` (one `Protocol` per module), `app` (services that take a `Deps` object of ports), `adapters` (the real ports, the only code that imports `os`, `pathlib`, `subprocess`, `shutil`, `tarfile`, `tempfile` and `time`), and `entry` (hooks and the command line, the composition root).
- `import-linter` contracts in `pyproject.toml` fail `poe check` when a layer imports upward, when `adapters` and `app` import each other, when `core`, `ports` or `app` import an I/O module, or when anything below `entry` imports it. `tests/navyk/test_architecture.py` covers what imports cannot show: calls that read the clock or open files in the pure layers, and the thinness of the scripts in `plugin/bin/`.
- Every port has a fake in `tests/fakes/`, and services are tested with the fakes.
- Complexity is limited by ruff (mccabe 15, at most 6 arguments, 12 branches, 50 statements and 6 returns per function) on top of the size limits in `check_standards.py`.
- vulture runs at confidence 60 with a whitelist that holds only genuine dynamic uses, each with its reason. `scripts/check_keys.py` fails on a config or message key that no code uses and on code that names a key that does not exist.

## Consequences

- Splitting a function to fit the limits is the expected response, and so is a new small module over a long one.
