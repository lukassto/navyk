# 0031: Skills can be written to the user scope, only with approval

Status: Accepted

## Context

A skill in a project's `.claude/skills` holds for that project. Some lessons hold everywhere, such as how the owner wants commits written. Claude Code loads personal skills from `~/.claude/skills` in every project ([skills documentation](https://code.claude.com/docs/en/skills)). A skill there also reaches projects that navyk never reviewed, so a bad lesson spreads further.

## Decision

- `skills.scope` is `project` by default. With `user`, the writer plans creates, patches, support files, archives and restores below the home folder, in `.claude/skills` and `.claude/skills-archive`. Nothing else changes. The snapshot root is the home folder, so rollback works as before.
- Every guard stays: name rules, confinement, the scan, lint, evidence, risky claims, hand-written protection, pinned and locked skills, snapshots and the ledger. A hand-written skill in the user folder is never patched.
- With `skills.scope = "user"`, a skill proposal is refused with `E_SCOPE_APPROVAL` unless `policy.approval` is `on`. A tainted proposal would wait for approval anyway, and an untainted one would be applied unseen. Both are refused instead, because the cost of a bad write is every project. With approval on, every proposal waits for `navyk approve`, tainted ones included. Memory writes are not affected.
- Taint and approval rules are unchanged: a tainted session may still only create and patch, and its proposals wait.
- The first-run folder check creates the folder of the active scope.

## Consequences

- Class-level lessons can live in the user scope, and the owner sees each one before it lands.
- A name in the user scope and in a project collides in Claude Code, where the personal skill wins ([skills documentation](https://code.claude.com/docs/en/skills)). navyk does not check for it.
- The curator and the usage counts read the folder of the active scope. Switching the scope does not move existing skills.
