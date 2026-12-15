# Glossary

One term per concept across the docs. Each entry has one sentence and a link to the page that owns the fact.

**Archive.** The place a skill goes instead of being deleted, so every state stays recoverable. See [why a deterministic writer](explanation/why-a-deterministic-writer.md).

**Curator.** The weekly pass over the whole skill library: a deterministic step archives agent-made skills that went unused, and a model step proposes merges of overlapping ones through the same writer path as any proposal. See [the curator](how-to/curator.md).

**Draft.** One JSON file that the reviewer or the curator writes into a drafts folder, which the writer reads as untrusted input and either applies, stages or refuses. See [why](explanation/design-choices.md#the-reviewer-writes-drafts-the-writer-reads-them).

**Drafts folder.** The folder outside any `.claude` folder where the reviewer writes its drafts, by default `~/.local/state/navyk/drafts`. See [why](explanation/design-choices.md#drafts-live-outside-the-claude-folder) and [configure navyk](how-to/configure.md#where-do-the-drafts-go-and-can-i-move-them).

**Evidence.** The part of a session, quoted in a proposal, that shows why a change is justified and that a risky claim really ran. See [how learning works](explanation/how-learning-works.md#what-does-the-writer-check).

**Evidence span.** One quote or tool call that a proposal cites, at least `evidence.min_chars` long, which must occur in the session. See [how learning works](explanation/how-learning-works.md#what-does-the-writer-check).

**Grounded.** Said of a URL or command in a proposal that the owner wrote or that a tool call ran in the session. See [how learning works](explanation/how-learning-works.md#what-does-the-writer-check).

**Ledger.** The append-only record of every change the writer made, with its evidence and its snapshot. See [how learning works](explanation/how-learning-works.md).

**Mod.** The part of the plugin that colours the tool lines of skill events and shows a line under the answer, a status line, a toast and a chime for background events. See [plugin options](how-to/plugin-options.md).

**Owner code.** The short-lived code, shown only to the person, that every command which approves, rejects or undoes needs, so that an agent cannot approve its own change. See [the owner code](how-to/owner-code.md).

**Probation.** The period in which a new agent-made skill is re-scanned and counted for harm signals, and archived at once on clear harm. See [skill probation](how-to/skill-probation.md).

**Proposal.** A suggested change to a skill, returned by the background review as data and never applied by the review itself. See [how learning works](explanation/how-learning-works.md).

**Provenance.** The record of where a change came from: tainted or clean, and the session. See [why](explanation/design-choices.md#taint-has-two-tiers).

**Recall.** The opt-in local full-text search over the text of past sessions, in `recall.db` below the navyk home, whose results are quotes and data. See [search past sessions](how-to/search-past-sessions.md).

**Restore.** Copying the newest archived version of a skill back into the project's skills, through the writer. See [restore an archived skill](how-to/restore-a-skill.md).

**Review.** The background model call after a non-trivial session that reads a digest of the session and returns proposals. See [how learning works](explanation/how-learning-works.md).

**Skill.** A folder with a `SKILL.md` that teaches Claude Code a procedure. See [plugin layout](reference/plugin-layout.md).

**Snapshot.** A copy of a skill taken by the writer before it changes anything, so the change can be undone. See [how learning works](explanation/how-learning-works.md).

**Staged proposal.** A proposal that waits for the owner's approval together with its diff. Only with `policy.approval` set to `tainted` or `on`, or when the scan holds the text. See [why](explanation/design-choices.md#staged-approval) and [taint tiers](explanation/design-choices.md#taint-has-two-tiers).

**Taint.** The mark on a session that read outside content, which restricts what its proposals may contain. Strict sources (web, MCP, downloads, subagents that fetched) taint a session. Mild sources (a local file near the project, an install of the project's own dependencies) are recorded as `local:<kind>` and do not. See [why](explanation/design-choices.md#taint-has-two-tiers).

**Writer.** The deterministic script that is the only thing allowed to change skills and memory. See [why](explanation/design-choices.md#the-reviewer-writes-drafts-the-writer-reads-them).
