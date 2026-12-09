# 0018: A read-only skills listing that shares the archive pass rules

Status: Accepted

## Context

The curator archives and reports skills by rules in `navyk.core.curate`. An owner could not see which skills were close to that, or why a hand-written one was only reported. A second copy of the thresholds in a display command would drift from the pass.

## Decision

- `navyk skills` lists the project's skills, and `navyk skills --json` prints the same data for scripts. Neither writes a file or a ledger entry.
- The status of a skill comes from `core.curate.decide`, the function the archive pass uses, and the reason a stale skill is kept comes from `core.curate.archive_blocker`, which `decide` uses to choose between archiving and reporting. The thresholds are read once, by `curator_rules`, from `curator.*` in the configuration. Usage comes from `with_usage`, the same transcript reading as the curator.
- Statuses are `active`, `stale` and `archive-next`. A tool that reads the JSON keys can rely on them. A skill without a use or creation date has no idle values and is `active`. Flat `.md` files are not skills Claude Code discovers and are not listed.

## Consequences

- Changing a threshold or a rule of the archive pass changes the listing at once. A test runs the pass and compares it with the listing.
- The command is safe for an agent to run, so `docs/agents/safety.md` lists it as read-only.
