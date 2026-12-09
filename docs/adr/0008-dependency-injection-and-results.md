# 0008: Narrow ports for dependencies, and results for expected failures

Status: Accepted

## Context

The writer must be tested without a real file system, clock or process, and it must never fail halfway in a way that leaves a skill changed without a ledger entry. A DI container would be a runtime dependency and would hide the wiring.

## Decision

- Services take narrow ports (file system, clock, process runner, session source) as explicit arguments. The entry scripts in `plugin/bin/` are the composition roots and build the real ports. Domain code and services never touch `os`, `subprocess` or the clock directly. There are no containers and no global singletons.
- Functions that can fail in expected ways return a result value with a stable error code and a message from the catalog. Exceptions are for bugs. Errors from the OS or the standard library are wrapped at the port boundary.

## Consequences

- Tests pass fake ports and an injected clock, so they need no sleeps and no temporary global state.
- The command line output, the ledger and the hook output use the same error values.
