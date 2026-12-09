# 0016: Python 3.12 is the runtime floor, and old interpreters get a clear message

Status: Accepted. Supersedes the Python 3.13 wording of [ADR 0001](0001-python-standard-library-runtime.md).

## Context

The hooks call `python3 -I`, so the interpreter is whatever `python3` is on the user's `PATH`. macOS ships `/usr/bin/python3` as 3.9. Measured: the plugin imports on 3.12, fails with a `SyntaxError` on 3.11 (the `type` statement) and with an `ImportError` on 3.9 (`StrEnum`). On such a machine a hook fails with a traceback that nobody sees, and navyk silently does nothing.

Nothing in the code needs 3.13. Raising the floor to 3.13 would exclude more machines for no gain, and lowering it below 3.12 would mean giving up the `type` statement and `StrEnum` for little gain.

## Decision

- The runtime floor is Python 3.12. `requires-python`, the ruff `target-version` and the mypy `python_version` say 3.12, so the code can only use what 3.12 has. The development toolchain may stay on a newer Python through `.python-version`.
- The floor is one line in `plugin/python-floor.txt`. The package reads it through the file system port, and the entry guard reads it by name. A test checks that `pyproject.toml` and the install guide agree with it.
- Every script in `plugin/bin/` imports `_guard.py` first and calls `_guard.require()` before it imports the package. The guard is valid Python 3.6: no f-strings, no walrus, no `match` and no type hints except comments. Below the floor it writes one plain line to stderr. The hook scripts exit with status 0, so a hook never breaks a session. `navyk_cli.py` and `review.py` call `_guard.require(status=1)`, so a script or an agent that runs them sees the failure. If the floor file is unreadable it lets the script run, and the package reports its own problem.
- The guard keeps its own copy of the message because the message catalog cannot load on an old interpreter. A test fails when the guard and the `doctor.python_old` entry of the catalog differ.
- `navyk doctor` prints the Python version and the same warning below the floor.
- CI has a job `floor` that imports the package and runs the unit tests on Python 3.12, and the `gate` job needs it. A unit test runs every entry script under the system `python3` when that is older than the floor, and runs the CLI under 3.12 through uv.

## Consequences

- A user on an old interpreter sees one line that says what to do, instead of a traceback.
- The guard is the only code in the plugin that must stay in old syntax. The architecture test checks that each entry script calls it before importing the package.
- Raising the floor later is a one-line change in `python-floor.txt`, plus `pyproject.toml`, and the tests say what else must change.
