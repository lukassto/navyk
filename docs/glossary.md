# Glossary

One term per concept across the docs. Each entry has one sentence and a link to the page that owns the fact.

**Archive.** The place a skill goes instead of being deleted, so every state stays recoverable. See [why a deterministic writer](explanation/why-a-deterministic-writer.md).

**Curator.** The weekly review of the whole skill library that proposes consolidations of stale or overlapping skills, through the same writer path as any proposal. See [how learning works](explanation/how-learning-works.md).

**Draft.** One JSON file that the reviewer or the curator writes into a drafts folder, which the writer reads as untrusted input and either applies, stages or refuses. See [why](explanation/design-choices.md#the-reviewer-writes-drafts-the-writer-reads-them).

**Evidence.** The part of a session, quoted in a proposal, that shows why a change is justified and that a risky claim really ran. See [how learning works](explanation/how-learning-works.md#what-does-the-writer-check).

**Evidence span.** One quote or tool call that a proposal cites, at least `evidence.min_chars` long, which must occur in the session. See [how learning works](explanation/how-learning-works.md#what-does-the-writer-check).

**Grounded.** Said of a URL or command in a proposal that the owner wrote or that a tool call ran in the session. See [how learning works](explanation/how-learning-works.md#what-does-the-writer-check).

**Ledger.** The append-only record of every change the writer made, with its evidence and its snapshot. See [how learning works](explanation/how-learning-works.md).

**Proposal.** A suggested change to a skill, returned by the background review as data and never applied by the review itself. See [how learning works](explanation/how-learning-works.md).

**Provenance.** The record of where a change came from: tainted or clean, and the session. See [why](explanation/design-choices.md#taint-has-two-tiers).

**Restore.** Copying the newest archived version of a skill back into the project's skills, through the writer. See [restore an archived skill](how-to/restore-a-skill.md).

**Recall.** The opt-in local full-text search over the text of past sessions, in `recall.db` below the navyk home, whose results are quotes and data. See [search past sessions](how-to/search-past-sessions.md).

**Review.** The background model call after a non-trivial session that reads a digest of the session and returns proposals. See [how learning works](explanation/how-learning-works.md).

**Skill.** A folder with a `SKILL.md` that teaches Claude Code a procedure. See [plugin layout](reference/plugin-layout.md).

**Snapshot.** A copy of a skill taken by the writer before it changes anything, so the change can be undone. See [how learning works](explanation/how-learning-works.md).

**Staged proposal.** A proposal that waits for the owner's approval together with its diff. Only with `policy.approval` set to `tainted` or `on`, or when the scan holds the text. See [why](explanation/design-choices.md#staged-approval) and [why](explanation/design-choices.md#taint-has-two-tiers).

**Taint.** The mark on a session that read outside content, which restricts what its proposals may contain. Reading a local file near the project is mild: recorded as `local:<kind>`, no taint. See [why](explanation/design-choices.md#taint-has-two-tiers) and [why](explanation/design-choices.md#taint-has-two-tiers).

**Writer.** The deterministic script that is the only thing allowed to change skills and memory. See [why](explanation/design-choices.md#the-reviewer-writes-drafts-the-writer-reads-them).
