# 0039: Adopting hand-written skills is an owner decision through the writer

Status: Accepted

## Context

navyk changes only skills with `origin: navyk` ([ADR 0006](0006-deterministic-skill-writer.md)). Hand-written skills are read-only, which protects the owner's work but leaves them out of the review: a skill that is wrong or thin can only be fixed by hand. Marking a skill as managed is a one-line edit of its frontmatter, and the owner can do it by hand, but then there is no snapshot, no ledger entry and no check of what is being taken in.

## Options

- **a. Edit `origin` by hand.** Nothing records it, and nothing checks the text.
- **b. A command that marks a skill through the writer, with the owner code.** The change is a plan like any other: snapshot, write, ledger.
- **c. Let the review adopt skills it finds useful.** The model would widen its own reach. Rejected.

## Decision

Option b.

- `navyk adopt <skill>` and `navyk unadopt <skill>` need the owner code, like the other deciding commands ([ADR 0033](0033-owner-code-for-deciding-commands.md)).
- Adoption refuses a pinned or locked skill, a skill with any `origin` key, a skill folder or `SKILL.md` that is a symbolic link, and a text with hidden characters, a secret-like string or a lint error. A later patch is linted whole, so a skill that fails lint now would fail every patch.
- Phrases that look like injection do not stop adoption: the owner wrote the text, and later patches are scanned for what they add ([ADR 0029](0029-review-guards-read-before-write-baselines-strict-memory.md)).
- The plan sets `origin: navyk`, `provenance: clean`, `adopted: <date>` and `created` when missing. `adopted` is a protected key, so a patch cannot forge or clear it.
- The action is `adopt` or `unadopt` in the ledger, with a snapshot, so `navyk rollback` restores the exact text.
- `unadopt` works only on a skill with an `adopted` key, so it cannot strip a skill that navyk made itself.

## Consequences

- An adopted skill is shown to the reviewer and may be patched with evidence, and the curator may archive it when idle. The how-to guide says so and tells the owner to pin a skill that must stay.
- Pinned and locked skills stay untouched in every case.
- Releasing does not undo patches. Rollback does, one entry at a time.
