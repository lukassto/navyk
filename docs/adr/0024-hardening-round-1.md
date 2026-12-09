# 0024: Hardening round 1, what was done and what was not

Status: Accepted

## Context

A review of the code against current Python practice for small hexagonal tools ranked twelve improvements. The architecture itself (ports, results, layers, fakes) needed no change. The gaps were in the write path, the scanner and the tests.

## Decision

Done, each with its own ADR where it was a design decision:

- The scan folds text before matching ([0019](0019-scan-folds-before-matching.md)).
- Atomic writes, an exclusive lock and a cross-device move ([0020](0020-atomic-writes-and-an-exclusive-lock.md)).
- A failed hook leaves a log line ([0021](0021-a-failed-hook-leaves-a-log-line.md)).
- Property tests ([0022](0022-property-tests-with-hypothesis.md)) and links at the write boundary ([0023](0023-links-at-the-write-boundary.md)).
- A contract against import cycles among the modules of `navyk.app` and `navyk.core`, and a ban of `os.system` and `time.sleep` in the plugin (ruff `TID251`).

Not done, with the reason:

- **An interpreter guard in the entry scripts.** It already exists ([0016](0016-python-floor-and-guard.md)).
- **Independence contracts between adapter modules.** The ledger and the queue use the JSON Lines helper, and the file system uses the atomic helper, on purpose. The contract would fail for good reasons.
- **Killing the process group on a timeout.** It changes how child processes are started and needs a process test. Medium risk, left for its own change.
- **`kw_only` and `slots` on wide dataclasses.** It touches every construction site for no behaviour change.
- **A mutation run on `core/`.** It needs an extra tool and a long run. It is a one-off job and not part of `poe check`.
- **Stateful property tests that compare the real and the in-memory file system.** The fake is simple, and the real adapter has its own tests on a real folder.
- **Confusable letters from other scripts.** No table in the standard library, see [0019](0019-scan-folds-before-matching.md).
- **Windows path handling.** `core/paths.py` uses POSIX path arithmetic. Windows is not a supported platform for the hooks. Newline handling is fixed by `newline=""`.
- **Resolving every file again on restore and rollback.** The folder is checked, and the files come from navyk's own snapshot.
- **Logging a failure of the configuration load.** The log folder comes from the configuration, see [0021](0021-a-failed-hook-leaves-a-log-line.md).
- **Any runtime dependency** (pydantic, attrs, a container, structlog, filelock). They break [0001](0001-python-standard-library-runtime.md) and give nothing the standard library cannot do here.

## Consequences

- The remaining items are small and independent, so a later round can take any of them without touching the others.
