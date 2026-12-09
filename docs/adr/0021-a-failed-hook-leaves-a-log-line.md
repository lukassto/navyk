# 0021: A failed hook exits 0 and leaves one log line

Status: Accepted

## Context

Every hook must exit 0, or Claude Code shows "hook failed" in the person's session. The runner caught every exception and said nothing, so a bug left no trace at all.

## Decision

- `run_hook` still returns 0 for every failure. Before it returns, it appends one line to `hooks.log` in the logs folder (`files.hook_log`): the time, the code `E_HOOK_FAILED`, the hook name and the exception type. The message of the exception and the payload are not written, because they can quote session text.
- The line is built from the catalog entry `log.hook_failed`. Writing the line is wrapped so that a full disk or any error in the logger cannot change the exit status.
- The dependencies are built before the payload is read, so a malformed payload is logged too. A failure while loading the configuration cannot be logged, because the log folder comes from the configuration. That case still exits 0, and `navyk doctor` reports the broken configuration.

- The same holds for an interpreter below the Python floor: the hook scripts exit 0 with one line on stderr and no log line, while `navyk_cli.py` and `review.py` exit 1, see [ADR 0016](0016-python-floor-and-guard.md).

## Consequences

- A person or an agent can see that a hook failed and which one, without a payload in the log.
- The file grows by one short line per failure. It is not rotated.
