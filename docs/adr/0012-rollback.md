# 0012: Rollback from snapshots

Status: Accepted

## Context

Every change takes a snapshot first, so every change can be undone. Undoing must not destroy the record of what happened.

## Decision

- `navyk rollback <ledger id>` restores the snapshot taken for that ledger entry and appends a `rollback` entry that names the original.
- A change that created files (a new skill, a new memory fact) has nothing to restore. Its created paths are moved into the archive instead: `skills-archive/<date>/` for skills, `memory-archive/<date>/` next to the memory folder for facts.
- An archive action is rolled back from its snapshot, which puts the skill folder back. The archived copy stays, so the skill then exists twice: live and in the archive. That is deliberate, because nothing is ever deleted.
- Each ledger entry of a change records a hash of every file the change wrote (`written`). A rollback compares the files as they are now with those hashes and refuses with `E_ROLLBACK_CHANGED` when one differs, because the snapshot would overwrite a later edit or a later change. `navyk rollback <id> --force` restores the snapshot anyway. Entries from before the record have no hashes and are rolled back without the check.
- A snapshot is never replaced: when two changes would give the same snapshot name, the second gets a numbered suffix. A symbolic link inside a skill folder is left out of the snapshot, because the `data` filter would refuse to restore it.
- The ledger and the archive are never rolled back, rewritten or deleted. A change that was rolled back once cannot be rolled back again (`E_ROLLBACK_DONE`). Snapshots are pruned beyond `snapshots.keep`, and a rollback whose snapshot is gone says so (`E_ROLLBACK_NO_SNAPSHOT`).
- Restoring extracts with the tar `data` filter, which refuses absolute paths, parent references and links.

## Consequences

- A rollback overwrites the files of the snapshot. Without `--force` it first checks that the files still hold what the change wrote, so edits made after the change are not lost by accident. The command is an owner decision and never a background step.
