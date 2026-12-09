# 0017: Restore an archived skill through the writer

Status: Accepted

## Context

Nothing is deleted, only archived ([ADR 0006](0006-deterministic-skill-writer.md)). A rollback brings back an archive action from its snapshot, but the snapshot is pruned beyond `snapshots.keep`, and a skill archived by the curator weeks ago has no snapshot to use. The owner needs a way back that does not depend on one.

## Decision

- `navyk restore <name>` copies `.claude/skills-archive/<date>/<name>` to `.claude/skills/<name>`. The archive copy stays.
- It is a plan like any other and goes through `commit`: the action is `restore`, the source is `owner`, a ledger entry records it, and the created folder makes it rollbackable (the rollback shelves it in the archive again, under a free name when the same day already holds the old copy).
- It never overwrites: an existing skill of that name gives `E_RESTORE_EXISTS`. A missing name or folder without `SKILL.md` gives `E_RESTORE_MISSING`.
- Several dates may hold the name. The newest wins and the command says which dates exist. Only the exact name counts, because `name-2` is also a valid skill name.
- Every file is read and scanned for hidden characters and injection phrasing, whatever `scan.on_injection` says. A hit gives `E_RESTORE_UNSAFE` before anything is written. The owner asked for the restore, so there is no staging, and the refusal is the safe default.
- The restored skill keeps its own provenance. The ledger entry carries `tainted` for a tainted skill.

## Consequences

- No snapshot is taken, because nothing existed under the name. The undo is the rollback of the created folder.
- A restored skill is not linted again: it was valid when it was archived, and a lint rule that changed since only warns on the next change.
